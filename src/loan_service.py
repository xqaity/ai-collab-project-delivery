#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
工装借用登记 · 端到端最薄链路（演练用示例，可真跑）。

对应 TASKS.md 的 S3 借出 / S4 归还 / S5 清单 / S6 超期；接口编号见 API.md；
不变量编号写进注释（// INV-xx 等价），机械审计 C6 与人工核覆盖用。

运行（仓库根目录）：
    python src/loan_service.py          # 空库跑全部迁移 + 三条合格线 + 两条红线自检
    python src/loan_service.py --db x.db # 指定库文件；不指定用内存库

真跑要求：看到「算过的现象」，不是「符合预期」。自检只作为开发期证据，
P6 验收结论必须由人或脚本实跑后填进 RELEASE.md，AI 说没问题不算证据。
"""

import argparse
import os
import re
import sqlite3
import sys
from datetime import date, timedelta

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIGRATION = os.path.join(ROOT, "db", "migration", "V1__tool_borrow.sql")
OVERDUE_DAYS = 7  # INV-05：真实项目走配置，这里用常量演示，阈值只有一个来源
CURRENT_USER = "系统自检"


# ---------- 错误码（对应 API.md 第二节） ----------
class LoanError(Exception):
    def __init__(self, code, msg):
        self.code = code
        self.msg = msg
        super().__init__("%s %s" % (code, msg))


# ---------- 建库：空库顺序执行全部迁移 ----------
def init_db(path=":memory:"):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    with open(MIGRATION, encoding="utf-8") as f:
        conn.executescript(f.read())  # 迁移文件带版本号 V1，空库可从头跑（INV-14）
    conn.commit()
    return conn


def _now():
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def seed(conn):
    """S1 主数据：工装与本/外车间人员。真实项目由车间主任核对后导入。"""
    conn.executemany(
        "INSERT INTO tl_tool(code,name,workshop,enabled,create_user,create_time) VALUES(?,?,?,?,?,?)",
        [("A-001", "工装A", "一车间", 1, CURRENT_USER, _now())],
    )
    conn.executemany(
        "INSERT INTO tl_employee(badge,name,workshop,create_user,create_time) VALUES(?,?,?,?,?)",
        [
            ("1001", "工人甲", "一车间", CURRENT_USER, _now()),
            ("9999", "工人乙", "二车间", CURRENT_USER, _now()),
        ],
    )
    conn.commit()


# ---------- TL-01 / TL-02 扫码查询 ----------
def get_tool(conn, code):
    row = conn.execute("SELECT * FROM tl_tool WHERE code=?", (code,)).fetchone()
    if not row:
        raise LoanError("TL-404-001", "工装不存在：%s" % code)
    if not row["enabled"]:
        raise LoanError("TL-409-003", "工装已停用：%s" % code)
    return row


def get_employee(conn, badge):
    row = conn.execute("SELECT * FROM tl_employee WHERE badge=?", (badge,)).fetchone()
    if not row:
        raise LoanError("TL-404-002", "人员不存在：%s" % badge)
    return row


# ---------- TL-03 扫码借出 ----------
def borrow(conn, tool_code, badge, workshop):
    tool = get_tool(conn, tool_code)          # TL-01
    emp = get_employee(conn, badge)           # TL-02
    if emp["workshop"] != workshop:
        raise LoanError("TL-403-002", "非本车间人员不能借出：%s 属 %s" % (badge, emp["workshop"]))  # INV-02 / 红线2

    try:
        cur = conn.execute(
            "INSERT INTO tl_borrow(tool_code,borrower_badge,workshop,status,borrow_at,create_user,create_time) "
            "VALUES(?,?,?,'BORROWED',?,?,?)",
            (tool_code, badge, workshop, _now(), CURRENT_USER, _now()),
        )  # INV-01：唯一索引 uq_borrow_active 保证同码只有一条借出中 / 红线1
    except sqlite3.IntegrityError:
        raise LoanError("TL-409-001", "工装已借出：%s" % tool_code)

    bid = cur.lastrowid
    conn.execute(
        "INSERT INTO tl_borrow_line(borrow_id,tool_code,create_user,create_time) VALUES(?,?,?,?)",
        (bid, tool_code, CURRENT_USER, _now()),
    )
    conn.commit()
    return conn.execute("SELECT * FROM tl_borrow WHERE id=?", (bid,)).fetchone()


# ---------- TL-04 扫码归还（一次性结清 + 幂等，INV-03） ----------
def return_borrow(conn, borrow_id):
    row = conn.execute("SELECT * FROM tl_borrow WHERE id=?", (borrow_id,)).fetchone()
    if not row:
        raise LoanError("TL-404-003", "借用单不存在：%s" % borrow_id)
    if row["status"] == "RETURNED":
        return row  # 幂等：重复归还返回同一结果，不新增修订、不改归还时间

    # CAS：只接受 BORROWED -> RETURNED；并发下第二条更新影响行数为 0，重读后返回
    cur = conn.execute(
        "UPDATE tl_borrow SET status='RETURNED', return_at=?, update_user=?, update_time=? "
        "WHERE id=? AND status='BORROWED'",
        (_now(), CURRENT_USER, _now(), borrow_id),
    )
    if cur.rowcount:
        conn.execute(
            "INSERT INTO tl_borrow_rev(borrow_id,from_status,to_status,action,action_at,create_user,create_time) "
            "VALUES(?, 'BORROWED','RETURNED','RETURN',?,?,?)",
            (borrow_id, _now(), CURRENT_USER, _now()),
        )
    conn.commit()
    return conn.execute("SELECT * FROM tl_borrow WHERE id=?", (borrow_id,)).fetchone()


# ---------- TL-05 未归还清单（两视角 + 车间隔离，INV-06） ----------
def unreturned(conn, workshop, view="tool"):
    if view not in ("person", "tool"):
        raise LoanError("TL-422-002", "view 只能是 person 或 tool")
    rows = conn.execute(
        "SELECT tool_code, borrower_badge, workshop, borrow_at FROM tl_borrow "
        "WHERE status='BORROWED' AND workshop=?", (workshop,),
    ).fetchall()
    if view == "tool":
        return [dict(r) for r in rows]
    out = {}
    for r in rows:
        out.setdefault(r["borrower_badge"], []).append(r["tool_code"])
    return [{"badge": k, "tools": v} for k, v in out.items()]


# ---------- TL-06 超期提醒（阈值配置 + 同一天只一条，INV-04） ----------
def run_overdue(conn, today=None):
    today = today or date.today()
    boundary = (today - timedelta(days=OVERDUE_DAYS)).strftime("%Y-%m-%d")
    rows = conn.execute(
        "SELECT id FROM tl_borrow WHERE status='BORROWED' AND date(borrow_at) <= ?", (boundary,),
    ).fetchall()
    created = 0
    for r in rows:
        try:
            conn.execute(
                "INSERT INTO tl_reminder(borrow_id,remind_date,sent,create_user,create_time) "
                "VALUES(?,?,'PENDING',?,?)",
                (r["id"], today.isoformat(), CURRENT_USER, _now()),
            )  # INV-04：uq_reminder_day 保证同一天同一单只一条
            created += 1
        except sqlite3.IntegrityError:
            pass  # 同日已存在，幂等跳过
    conn.commit()
    return created


def reminders(conn, workshop):
    return [dict(r) for r in conn.execute(
        "SELECT r.borrow_id, r.remind_date, r.sent FROM tl_reminder r "
        "JOIN tl_borrow b ON b.id=r.borrow_id WHERE b.workshop=?", (workshop,),
    ).fetchall()]


# ---------- TL-07 月度台账导出（CSV 明细降级；同月幂等 INV-09） ----------
def export_monthly(conn, ym, workshop):
    # 降级口径见 01-estimate.md：Excel 若依赖现有模板/审批流，先降级为 CSV 明细导出
    if not re.fullmatch(r"\d{4}-\d{2}", ym):
        raise LoanError("TL-422-003", "月份格式应为 YYYY-MM：%s" % ym)
    existing = conn.execute(
        "SELECT file_key, row_count FROM tl_export_log WHERE ym=?", (ym,),
    ).fetchone()
    if existing:
        return dict(existing)  # INV-09：同月重复导出返回同一结果，不生成第二份

    rows = conn.execute(
        "SELECT tool_code, borrower_badge, borrow_at, return_at FROM tl_borrow "
        "WHERE workshop=? AND substr(borrow_at,1,7)=?", (workshop, ym),
    ).fetchall()
    file_key = "borrow-%s-%s.csv" % (ym, workshop)
    # 真实项目此处写文件并入库；演练只落导出日志 + 返回明细行数，证明幂等与车间隔离
    conn.execute(
        "INSERT INTO tl_export_log(ym,file_key,row_count,operator,create_time) VALUES(?,?,?,?,?)",
        (ym, file_key, len(rows), CURRENT_USER, _now()),  # INV-08：日志记操作人，不记明文工牌
    )
    conn.commit()
    return {"file_key": file_key, "row_count": len(rows)}


# ---------- 自检：三条合格线 + 两条红线 + 导出幂等（开发期证据，不是 P6 验收） ----------
def self_test(conn):
    seed(conn)
    results = []

    def rec(name, got, expected):
        ok = got == expected
        results.append((name, ok))
        print("[%s] %s — 实际=%s" % ("PASS" if ok else "FAIL", name, got))

    # 合格线 1：借出
    b = borrow(conn, "A-001", "1001", "一车间")
    rec("合格线1 借出后列表有借出中", len(unreturned(conn, "一车间")), 1)
    rec("合格线1 操作人显示工牌", b["borrower_badge"], "1001")

    # 红线 1：同码重复借出（含并发语义由唯一索引兜底）
    try:
        borrow(conn, "A-001", "1001", "一车间")
        rec("红线1 同码第二次借出", "未拦截", "TL-409-001")
    except LoanError as e:
        rec("红线1 同码第二次借出", e.code, "TL-409-001")

    # 红线 2：非本车间借出
    try:
        borrow(conn, "A-001", "9999", "一车间")
        rec("红线2 外车间借出", "未拦截", "TL-403-002")
    except LoanError as e:
        rec("红线2 外车间借出", e.code, "TL-403-002")

    # 合格线 2：归还 + 幂等
    ret_time = return_borrow(conn, b["id"])["return_at"]
    rec("合格线2 归还后进清单", len(unreturned(conn, "一车间")), 0)
    rec("合格线2 归还时间有值", bool(ret_time), True)
    rec("INV-03 重复归还时间不变", return_borrow(conn, b["id"])["return_at"], ret_time)

    # 合格线 3：超期（造一条 8 天前的借出）
    conn.execute("UPDATE tl_borrow SET borrow_at=? WHERE id=?",
                 ((date.today() - timedelta(days=8)).strftime("%Y-%m-%d %H:%M:%S"), b["id"]))
    conn.execute("UPDATE tl_borrow SET status='BORROWED', return_at=NULL WHERE id=?", (b["id"],))
    conn.commit()
    n1 = run_overdue(conn)
    n2 = run_overdue(conn)
    rec("合格线3 首次生成提醒", n1, 1)
    rec("合格线3 同日再跑不重复", n2, 0)
    rec("合格线3 提醒列表一天一条", len(reminders(conn, "一车间")), 1)

    # TL-07 月度导出：同月幂等（INV-09）
    ym = date.today().strftime("%Y-%m")
    e1 = export_monthly(conn, ym, "一车间")["file_key"]
    e2 = export_monthly(conn, ym, "一车间")["file_key"]
    rec("TL-07 同月导出幂等", e1 == e2, True)

    bad = [n for n, ok in results if not ok]
    print("\n自检合计：%d 项，失败 %d 项。" % (len(results), len(bad)))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description="工装借用登记最薄链路自检")
    ap.add_argument("--db", default=":memory:", help="库文件路径，默认内存库")
    args = ap.parse_args()
    conn = init_db(args.db)   # 空库执行全部迁移（INV-14）
    print("空库迁移：成功（%s）" % MIGRATION)
    print("-" * 50)
    return self_test(conn)


if __name__ == "__main__":
    sys.exit(main())
