#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""项目阶段判定：扫仓库特征，告出「现在在哪一步、缺什么、下一步三件事」。

不看人怎么说，只看仓库里有什么。判据是文件与内容特征，不是主观判断。

用法
    python project_stage.py --repo <仓库路径>
    python project_stage.py --repo . --json          # 机器可读

退出码
    0 = 正常输出（不代表阶段合格）
    2 = 仓库路径不存在

设计约束
    - 只读，不写任何文件
    - 无第三方依赖
    - 跳过 .git / node_modules / target / dist / build / .idea / venv
"""

from __future__ import print_function

import argparse
import io
import json
import os
import re
import sys

SKIP_DIRS = {
    ".git", "node_modules", "target", "dist", "build", ".idea", ".vscode",
    "venv", ".venv", "__pycache__", ".next", "coverage", "logs",
}

MAX_DEPTH = 7
MAX_READ = 2 * 1024 * 1024  # 单文件最多读 2MB


def iter_files(repo):
    """遍历仓库文件，跳过黑名单与超深目录。"""
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        depth = root[len(repo):].count(os.sep)
        if depth >= MAX_DEPTH:
            dirs[:] = []
        for name in files:
            yield os.path.join(root, name)


def read_text(path):
    try:
        if os.path.getsize(path) > MAX_READ:
            return ""
        with io.open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception:
        return ""


def has_any(text, words):
    return any(w in text for w in words)


class Probe(object):
    def __init__(self, repo):
        self.repo = os.path.abspath(repo)
        self.md_files = []      # (abs_path, rel_path, text)
        self.names = {}         # basename(lower) -> [rel]
        self.all_files = []

        for path in iter_files(self.repo):
            rel = os.path.relpath(path, self.repo).replace("\\", "/")
            self.all_files.append(rel)
            base = os.path.basename(path).lower()
            self.names.setdefault(base, []).append(rel)
            if base.endswith((".md", ".markdown")):
                self.md_files.append((path, rel, read_text(path)))

    def find_md(self, *keywords):
        """按文件名关键字找 md（不区分大小写）。"""
        hits = []
        for _p, rel, _t in self.md_files:
            low = rel.lower()
            if all(k.lower() in low for k in keywords):
                hits.append(rel)
        return sorted(set(hits))

    def text_of(self, rels):
        out = []
        wanted = set(rels)
        for _p, rel, t in self.md_files:
            if rel in wanted:
                out.append(t)
        return "\n".join(out)

    def any_text_contains(self, words, scope=None):
        """任意 md 含关键词；scope 为 rel 列表时只在这些文件里找。"""
        if scope is not None:
            return has_any(self.text_of(scope), words)
        return any(has_any(t, words) for _p, _r, t in self.md_files)

    def find_by_ext(self, *exts):
        return [f for f in self.all_files if f.lower().endswith(exts)]


def evaluate(p):
    """逐阶段判通过/不通过，返回 [(阶段, 通过?, 依据, 缺口)]。"""
    rows = []

    # ---------- P0 立项：有价值 + 指标 + 替代方案（不限定文件名） ----------
    p0_docs = p.find_md("00-scope") + p.find_md("scope") + p.find_md("立项") + p.find_md("需求大纲")
    p0_ok = p.any_text_contains(["价值"]) and p.any_text_contains(["指标"]) and p.any_text_contains(
        ["替代方案", "不做", "不做的"])
    rows.append((
        "P0 立项", p0_ok,
        p0_docs[:3] or ["（未找到 scope/立项/需求文档）"],
        "" if p0_ok else "缺立项备忘：一句话价值、可量指标、不做的替代方案",
    ))

    # ---------- P1 范围：非目标 + 验收五样 ----------
    scope_docs = p0_docs + p.find_md("验收") + p.find_md("acceptance")
    p1_ok = bool(scope_docs) and p.any_text_contains(
        ["非目标", "不做什么", "本期不做"], scope=scope_docs) and p.any_text_contains(
        ["红线", "回滚", "人工卡点", "合格线"], scope=scope_docs)
    rows.append((
        "P1 范围", p1_ok,
        scope_docs[:3],
        "" if p1_ok else "缺非目标（≥3 条带理由）或验收五样（合格线/红线/人工卡点/回滚/一个数字）",
    ))

    # ---------- P2 评估：全仓某处写了人日 + 关键路径/串行链 ----------
    est_docs = p.find_md("评估") + p.find_md("estimate") + p.find_md("排期")
    p2_ok = p.any_text_contains(["人日"]) and p.any_text_contains(
        ["关键路径", "串行", "依赖链"])
    rows.append((
        "P2 评估", p2_ok,
        est_docs[:3] or ["（未找到评估/排期文档，已按全仓内容判定）"],
        "" if p2_ok else "缺人日表 + 关键路径 + 阻碍三分类 + 替补人选",
    ))

    # ---------- P3 方案：数据模型 + 接口清单 + 决策 ----------
    design_keys = [("data-model", "数据模型"), ("api", "接口"), ("decisions", "决策")]
    design_hits = []
    for kw_en, kw_cn in design_keys:
        design_hits += p.find_md(kw_en)
        design_hits += p.find_md(kw_cn.split(".")[0])
    design_hits = sorted(set(design_hits))
    inv_hits = p.find_md("invariant") + p.find_md("不变量")
    p3_ok = len(design_hits) >= 2 and bool(inv_hits)
    rows.append((
        "P3 方案", p3_ok,
        (design_hits + inv_hits)[:4],
        "" if p3_ok else "缺数据模型/接口清单/架构决策/不变量中的至少两项，且必须有不变量",
    ))

    # ---------- P4 冻结：任务卡 + 任务单 + 审计 + 生成物 ----------
    tasks_docs = p.find_md("tasks") + p.find_md("任务卡")
    person_plans = [f for f in p.find_md("任务单") if "任务单" in f]
    audit_tools = [f for f in p.all_files if re.search(r"mr_audit\.py$|audit.*\.py$", f.lower())]
    gen_tools = [f for f in p.all_files
                 if re.search(r"(build|gen|generate)[_-]?\w*\.py$", os.path.basename(f).lower())]
    p4_ok = bool(tasks_docs) and bool(person_plans) and bool(audit_tools)
    rows.append((
        "P4 冻结", p4_ok,
        (tasks_docs[:1] + person_plans[:2] + audit_tools[:1] + gen_tools[:1]),
        "" if p4_ok else "缺任务卡（带「不要做」）/ 按人任务单 / 机械审计脚本 / 生成链中的至少一项",
    ))

    # ---------- P5 开工：代码 + 迁移 + 变更台账 ----------
    codes = p.find_by_ext(".java", ".py", ".ts", ".tsx", ".vue", ".js", ".go")
    codes = [c for c in codes if "/tools/" not in c and "/scripts/" not in c]
    migrations = [f for f in p.all_files if re.search(r"(migration|db/migration).*\.sql$|V\d.*__.*\.sql$", f)]
    changelogs = p.find_md("changelog") + p.find_md("changes")
    p5_ok = bool(codes) and (bool(migrations) or bool(changelogs))
    rows.append((
        "P5 开工", p5_ok,
        ([migrations[0]] if migrations else []) + ([changelogs[0]] if changelogs else []) + ([codes[0]] if codes else []),
        "" if p5_ok else "还没有可跑的代码或迁移脚本，说明仍在冻结阶段",
    ))

    # ---------- P6 验收：验收记录 + 迁移/回滚演练 ----------
    accept_docs = p.find_md("验收") + p.find_md("acceptance")
    accept_text = p.text_of(accept_docs) + "\n" + p.text_of(changelogs)
    p6_ok = bool(accept_docs or changelogs) and has_any(
        accept_text, ["回滚", "演练", "空库"]) and has_any(
        accept_text, ["验收", "冒烟", "实测", "启动成功"])
    rows.append((
        "P6 验收", p6_ok,
        (accept_docs[:2] + changelogs[:1]),
        "" if p6_ok else "缺验收记录：三条路径实测 + 空库迁移演练 + 回滚演习",
    ))

    # ---------- P7 复盘：失效模式 + 估算回填 ----------
    retro_docs = p.find_md("复盘") + p.find_md("retro") + p.find_md("失效模式")
    retro_text = p.text_of(retro_docs)
    p7_ok = bool(retro_docs) and has_any(retro_text, ["实际", "偏差", "如果重来", "触发信号"])
    rows.append((
        "P7 复盘", p7_ok,
        retro_docs[:2] or ["（未找到复盘/失效模式文档）"],
        "" if p7_ok else "缺复盘：实际 vs 估算、失效模式入库（带触发信号）、制度修订",
    ))

    return rows


NEXT = {
    "P0 立项": [
        ("写立项备忘：一句话价值 + 可量指标 + 不做的替代方案", "负责人", "半页纸，能给不懂技术的人看懂"),
        ("确认三个硬前提：数据拿得到、有人验收、合规允许", "负责人", "任一不成立就停"),
        ("找 1 个同类项目问「最后悔的一件事」", "负责人", "避免重复别人的坑"),
    ],
    "P1 范围": [
        ("写范围 + 非目标（≥3 条，每条带理由）", "负责人", "非目标比目标更能防 AI 自作聪明"),
        ("定验收五样并落成验收单草案", "负责人 + 规格侧", "合格线要具体到点哪个菜单、看到什么"),
        ("把「不做什么」念给一个人听，问他会不会理解偏", "负责人", "听不懂就是没写清"),
    ],
    "P2 评估": [
        ("按任务卡累加人日（不按页面/接口拍）", "规格侧", "每张卡写人日、依赖、归属"),
        ("找关键路径，标出链上是谁", "规格侧", "若整条链是一个人，加别人也不缩短工期"),
        ("阻碍三分类，历史遗留类标「可砍」", "规格侧", "验证缺口最容易漏，验收时会爆炸"),
    ],
    "P3 方案": [
        ("写 ADR：选了什么、否了什么、为什么", "规格侧 + 各端", "否掉的方案写不出来就是没想清"),
        ("定数据模型（主对象+修订+结构行）与接口编号", "规格侧", "编号要能写进代码注解 name"),
        ("定 10~20 条不变量，每条四段（规则/为什么/怎么保证/怎么测）", "规格侧", "写不成测试的是口号"),
    ],
    "P4 冻结": [
        ("搭生成链并验证幂等（连跑两次 diff 为空）", "规格侧", "不幂等说明有生成物被手改"),
        ("拆任务卡（带「不要做」）+ 写按人任务单", "规格侧", "一张卡只归一个人，表不重叠"),
        ("开分支保护 + 上审计 C1~C3 + 接口空壳全挂 Swagger", "负责人 + 后端", "空壳是契约冻结的物理证据"),
    ],
    "P5 开工": [
        ("按依赖顺序开卡，不跳卡", "各端", "跳卡是最常见的返工原因"),
        ("每个 MR 先跑审计，人只看三处", "负责人", "业务该不该有 / 无编号迁移 / 验证真跑过"),
        ("改口径走 CX 编号，先申请再改", "各端 → 规格侧", "私下加字段比提申请糟一百倍"),
    ],
    "P6 验收": [
        ("真跑三条合格线路径，记录输入与实际输出", "测试 + 负责人", "不写「符合预期」，写看到了什么"),
        ("空库执行全部迁移 + 按回滚开关真退一次", "后端 + 测试", "有数据的库试不出顺序依赖"),
        ("红线逐条验，未通过项写原因与新日期", "负责人", "有未通过项就不算验收"),
    ],
    "P7 复盘": [
        ("对每张卡记计划 vs 实际人日，差最多的三张归因", "负责人", "归到可改的东西，不写「AI 不稳定」"),
        ("失效模式入库：现象 + 触发信号 + 哪一步能拦住", "负责人", "只写「沟通不够」下次还会犯"),
        ("改或删没起作用的制度，回填产物模板", "负责人", "留着不执行的规则等于没有"),
    ],
}


def current_stage(rows):
    """最远达到的阶段 + 之前哪些出口没闭合 + 下一阶段。

    不用「第一个不通过」当结论：早期产物常不在仓库里（范围写在文档库、评估写进治理文件），
    按连续通过法会把一个已经开工的项目误判成「还没立项」。
    """
    last_idx = -1
    for i, (_n, ok, _e, _g) in enumerate(rows):
        if ok:
            last_idx = i

    early_gaps = [rows[i][0] for i in range(last_idx) if not rows[i][1]]
    reached = rows[last_idx][0] if last_idx >= 0 else None
    nxt = rows[last_idx + 1][0] if last_idx + 1 < len(rows) else None
    return reached, early_gaps, nxt


def main():
    ap = argparse.ArgumentParser(description="扫仓库判断项目阶段并输出下一步")
    ap.add_argument("--repo", default=".", help="仓库路径")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    if not os.path.isdir(args.repo):
        print("仓库路径不存在：%s" % args.repo, file=sys.stderr)
        return 2

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    p = Probe(args.repo)
    rows = evaluate(p)
    reached, early_gaps, nxt = current_stage(rows)
    next_key = nxt or (reached or "P0 立项")

    if args.json:
        print(json.dumps({
            "repo": p.repo,
            "reached": reached,
            "early_gaps": early_gaps,
            "next_stage": nxt,
            "stages": [{"stage": n, "passed": ok, "evidence": e, "gap": g}
                       for n, ok, e, g in rows],
            "next": [{"action": a, "owner": o, "criterion": c}
                     for a, o, c in NEXT.get(next_key, [])],
        }, ensure_ascii=False, indent=2))
        return 0

    print("=" * 62)
    print("仓库：%s" % p.repo)
    print("=" * 62)
    for name, ok, evidence, gap in rows:
        mark = "通过" if ok else "未过"
        print("[%s] %s" % (mark, name))
        if evidence:
            seen = []
            for e in evidence:
                if e and e not in seen:
                    seen.append(e)
            for e in seen[:3]:
                print("       证据：%s" % e)
        if gap:
            print("       缺口：%s" % gap)

    print("-" * 62)
    if nxt is None:
        print("结论：八个阶段都有证据（最远到「%s」）。" % reached)
        print("      这不是「项目完成」，是提醒你核对证据真假：审计全绿 ≠ 代码能用。")
    else:
        print("结论：最远到「%s」，下一步是「%s」。" % (reached or "未开始", nxt))
    if early_gaps:
        print("早期缺口（不阻塞当前阶段，但建议后补）：%s" % "、".join(early_gaps))

    print()
    print("下一步三件事（%s）：" % next_key)
    for i, (action, owner, crit) in enumerate(NEXT.get(next_key, []), 1):
        print("  %d. %s" % (i, action))
        print("     谁做：%s" % owner)
        print("     算做完：%s" % crit)
    print()
    print("提示：阶段判定只看文件特征，不代表质量。审计全绿 ≠ 代码能用，验收必须真跑。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
