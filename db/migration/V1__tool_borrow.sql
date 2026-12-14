-- V1__tool_borrow.sql — 工装借用登记空库迁移（演练用示例）
-- 依据 DECISIONS.md D1（沿用现有框架）、DATA-MODEL.md 三层结构、INVARIANTS.md C-1~C-8
-- 判据：从空库顺序执行应全部成功；有数据的库试不出顺序依赖。
-- 注：本演练用 SQLite 演示，真实项目按所用 DB 调整语法（部分索引方案见 C-1 注释）。

CREATE TABLE tl_tool (
    code          TEXT PRIMARY KEY,          -- 工装编码，与实物一一对应 (INV-07 / C-3)
    name          TEXT NOT NULL,
    workshop      TEXT NOT NULL,             -- 所属车间
    enabled       INTEGER NOT NULL DEFAULT 1,-- 停用与删除分开，不提供删除接口 (INV-10)
    create_user   TEXT NOT NULL,
    create_time   TEXT NOT NULL,
    update_user   TEXT,
    update_time   TEXT
);

CREATE TABLE tl_employee (
    badge         TEXT PRIMARY KEY,          -- 工牌号（个人信息，仅本车间可见 INV-06/08）
    name          TEXT NOT NULL,
    workshop      TEXT NOT NULL,
    create_user   TEXT NOT NULL,
    create_time   TEXT NOT NULL,
    update_user   TEXT,
    update_time   TEXT
);

CREATE TABLE tl_borrow (                      -- 主对象：借用单，借出时刻落一条 (INV-01/02)
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    tool_code     TEXT NOT NULL,
    borrower_badge TEXT NOT NULL,
    workshop      TEXT NOT NULL,             -- 冗余借出时车间，便于清单隔离
    status        TEXT NOT NULL CHECK (status IN ('BORROWED','RETURNED')), -- INV-10 值域
    borrow_at     TEXT NOT NULL,
    return_at     TEXT,
    create_user   TEXT NOT NULL,
    create_time   TEXT NOT NULL,
    update_user   TEXT,
    update_time   TEXT,
    FOREIGN KEY (tool_code) REFERENCES tl_tool(code)
);

-- C-1 / INV-01：同一工装只能有一条“借出中”——部分唯一索引。
-- MySQL 8 无部分索引，用生成列方案：生成列 active_code = CASE WHEN status='BORROWED' THEN tool_code ELSE NULL END，
-- 对 (active_code) 建唯一索引；NULL 不参与唯一性，效果等价。移植时按 DB 选一种。
CREATE UNIQUE INDEX uq_borrow_active ON tl_borrow(tool_code) WHERE status = 'BORROWED';

CREATE TABLE tl_borrow_rev (                  -- 修订：状态变更留痕 (S4 归还、S6 超期)
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    borrow_id     INTEGER NOT NULL,
    from_status   TEXT NOT NULL,
    to_status     TEXT NOT NULL,
    action        TEXT NOT NULL,             -- RETURN / OVERDUE
    action_at     TEXT NOT NULL,
    create_user   TEXT NOT NULL,
    create_time   TEXT NOT NULL,
    FOREIGN KEY (borrow_id) REFERENCES tl_borrow(id)
);

CREATE TABLE tl_borrow_line (                 -- 结构行：一次可借多件；一期实际为 1 行
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    borrow_id     INTEGER NOT NULL,
    tool_code     TEXT NOT NULL,
    create_user   TEXT NOT NULL,
    create_time   TEXT NOT NULL,
    FOREIGN KEY (borrow_id) REFERENCES tl_borrow(id)
);

CREATE TABLE tl_reminder (                    -- 超期提醒：同一天只一条 (INV-04)
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    borrow_id     INTEGER NOT NULL,
    remind_date   TEXT NOT NULL,              -- YYYY-MM-DD
    sent          TEXT NOT NULL CHECK (sent IN ('PENDING','SENT','FAILED')), -- INV-10 流程状态
    sent_at       TEXT,
    create_user   TEXT NOT NULL,
    create_time   TEXT NOT NULL,
    FOREIGN KEY (borrow_id) REFERENCES tl_borrow(id)
);
CREATE UNIQUE INDEX uq_reminder_day ON tl_reminder(borrow_id, remind_date); -- C-5 / INV-04

CREATE TABLE tl_export_log (                  -- 月度导出日志 (INV-09)
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ym            TEXT NOT NULL,              -- YYYY-MM
    file_key      TEXT NOT NULL,              -- 同月重复导出返回同一 file_key
    row_count     INTEGER NOT NULL,
    operator      TEXT NOT NULL,
    create_time   TEXT NOT NULL
);
CREATE UNIQUE INDEX uq_export_ym ON tl_export_log(ym);
