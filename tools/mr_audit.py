#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MR 机械审计（可移植副本，源自工艺平台 dev/tools/mr_audit.py）

把「审批时容易忘」的检查项交给脚本，不靠人记：
忘了申请编号、忘了 CHANGELOG、忘了迁移说明、夹带了日志文件，直接红灯。

移植到新项目时改这几处即可（详见 references/audit-rules.md「移植清单」）：
    L0 / L1_PREFIX / PROJECTS / CODE_EXT / JUNK / FLYWAY / CX_NO / SPEC_TITLE / SELF_TEST_SECTIONS

用法
  本地（先 commit 再跑，暂存改动看不到、会给假绿灯）：
    python mr_audit.py --base origin/<目标分支> \
        --title "spec: CX-01 一句话" --desc-file mr.txt

  CI 里（自动读环境变量）：
    python mr_audit.py --base origin/$CI_MERGE_REQUEST_TARGET_BRANCH_NAME

退出码
  0 = 全通过或只有警告
  1 = 有失败项（CI 里会拦住合并）
"""

import argparse
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ---------- 规则配置 ----------

# 移植到「工装借用登记」演练项目：规格在根目录，代码在 src/ 与 web/。
# 移植清单见 references/audit-rules.md；真实项目按自己的目录改这几处。
L0 = {
    "GOVERNANCE.md",
    "00-scope.md",
    "README.md",
}
L1_SPEC_FILES = {
    "DECISIONS.md", "DATA-MODEL.md", "API.md", "INVARIANTS.md",
    "STATE-MACHINE.md", "FLOWS.md", "TASKS.md",
}
PROJECTS = ("src", "web")
CODE_EXT = (".java", ".py", ".vue", ".ts", ".js", ".sql", ".yml", ".yaml", ".scss", ".css")
JUNK = re.compile(r"\.log$|hs_err_pid|/target/|node_modules/|\.class$|\.idea/|\.DS_Store|\.iml$")
FLYWAY = re.compile(r"(^|/)V\d[\w.]*__.+\.sql$")
CX_NO = re.compile(r"CX-\d+")
SPEC_TITLE = re.compile(r"^\s*(spec|impl)\s*[:：]", re.I)

RESULTS = []


def ok(code, name, detail=""):
    RESULTS.append(("通过", code, name, detail))


def fail(code, name, detail, hint):
    RESULTS.append(("失败", code, name, detail + "\n     修法：" + hint))


def warn(code, name, detail):
    RESULTS.append(("警告", code, name, detail))


# ---------- Git ----------

def git(*args):
    r = subprocess.run(
        ["git", "-c", "core.quotepath=false"] + list(args),
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if r.returncode != 0:
        return None
    return r.stdout


def changed(base):
    """返回 [(状态, 路径)]，状态取 A/M/D/R。"""
    out = git("diff", "--name-status", base + "...HEAD")
    if out is None:
        out = git("diff", "--name-status", base)
    if out is None:
        return None
    items = []
    for line in out.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        st = parts[0][0].upper()
        path = parts[-1]
        items.append((st, path))
    return items


# ---------- 检查 ----------

def check_spec_layer(changes, title, desc):
    files = [p for st, p in changes]
    l0 = [f for f in files if os.path.basename(f) in L0]
    l1 = [f for f in files if os.path.basename(f) in L1_SPEC_FILES]
    if not l0 and not l1:
        return ok("C1", "规格层越权改动", "未触碰 L0/L1")
    touched = l0 + l1
    shown = "、".join(touched[:4]) + (" 等 %d 个" % len(touched) if len(touched) > 4 else "")
    if not SPEC_TITLE.search(title):
        return fail(
            "C1", "规格层越权改动",
            "改动了 %s，但标题不是 spec:/impl: 开头" % shown,
            '改规格用「spec: 一句话」，按已批规格落地用「impl: 一句话」，都要带 CX 编号',
        )
    if not CX_NO.search(title + " " + desc):
        return fail(
            "C1", "规格层越权改动",
            "改动了 %s，但标题和描述里都没有变更申请编号" % shown,
            "在描述里写「依据 CX-序号」，没有编号说明没走过申请",
        )
    return ok("C1", "规格层越权改动", "改动了 %s，带 spec:/impl: 与申请编号" % shown)


def check_migration(changes, desc):
    ms = [p for st, p in changes if st in "AMR" and FLYWAY.search(p)]
    if not ms:
        return ok("C2", "数据库迁移申请编号", "本次无新增迁移")
    if not CX_NO.search(desc):
        return fail(
            "C2", "数据库迁移申请编号",
            "新增迁移 %s，但描述里没有 CX- 编号" % ms[0],
            "表结构变更只能走变更申请：先提 CX，批准后再加迁移文件",
        )
    return ok("C2", "数据库迁移申请编号", "%d 个迁移，已带申请编号" % len(ms))


def check_changelog(changes):
    files = [p for st, p in changes]
    missing = []
    for proj in PROJECTS:
        code = [
            f for f in files
            if f.startswith(proj + "/")
            and f.endswith(CODE_EXT)
            and "/docs/" not in f
        ]
        # 演练项目用根目录单一 CHANGES.md 作变更台账，不分子项目。
        if code and "CHANGES.md" not in files:
            missing.append((proj, len(code)))
    if missing:
        detail = "；".join("%s 改了 %d 个代码文件但没更新变更台账" % (p, n) for p, n in missing)
        return fail(
            "C3", "CHANGELOG 同步", detail,
            "在同 MR 里追加根目录 CHANGES.md，写清功能、接口、数据结构变化",
        )
    return ok("C3", "CHANGELOG 同步", "代码改动都带了 CHANGELOG")


def check_junk(changes):
    hits = [p for st, p in changes if JUNK.search(p)]
    if hits:
        return fail(
            "C4", "禁入文件", "夹带了 %s" % "、".join(hits[:3]),
            "移除这些文件：日志、崩溃转储、构建产物、IDE 配置都不该进仓库",
        )
    return ok("C4", "禁入文件", "无日志、构建产物、IDE 配置")


def check_desc(desc):
    if not desc.strip():
        return warn("C5", "MR 描述完整性", "描述为空，无法核对修改内容与验证结果")
    need = {"修改内容": "修改内容", "验证结果": "验证结果", "回滚": "回滚"}
    miss = [v for k, v in need.items() if k not in desc]
    if miss:
        return warn("C5", "MR 描述完整性", "缺少小节：" + "、".join(miss))
    return ok("C5", "MR 描述完整性", "含修改内容、验证结果、回滚")


# 提交前四段：业务对应（这次实现的是哪一块）、执行流程、开发边界、自测了什么（输入→输出）。
# 缺任一段说明自己没讲清，审核人看不出来该不该合。
SELF_TEST_SECTIONS = (
    ("业务对应", ("业务对应", "业务需求", "对应需求", "对应文档")),
    ("执行流程", ("执行流程",)),
    ("开发边界", ("开发边界",)),
    ("自测", ("自测",)),
)
# 硬编码凭据：只扫新增行，且只扫代码与配置，避开文档里的示例。
# 三种写法都要认：Java 的 = "x"、JS 的 : 'x'、properties/yml 的不带引号。
SECRET_RE = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|token|api[_\-]?key|access[_\-]?key|"
    r"secret[_\-]?key|private[_\-]?key|appsecret)\b\s*[:=]\s*"
    r"(?:\"([^\"]{6,})\"|'([^']{6,})'|([^\s\"'#;,]{6,}))"
)
PEM_RE = re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")
# 占位值与环境变量读取不算泄露，否则模板、示例、正确写法会一直红。
PLACEHOLDER_RE = re.compile(
    r"(?i)^(x{3,}|\*{3,}|\.{3,}|-{3,}|your|change|example|placeholder|todo|none|null|"
    r"\$\{|\#\{|<|\{|\$env|process\.env|import\.meta|os\.environ|system\.getenv|"
    r"token|password|secret|pwd|key)"
)
SECRET_CODE_EXT = (".java", ".js", ".ts", ".vue", ".yml", ".yaml", ".properties", ".env", ".json")
# 测试替身与示例数据里的口令是造出来的，不是凭据。
SECRET_SKIP_DIRS = ("/mock/", "/test/", "/tests/", "/docs/", ".env.example", "/src/test/")


def check_self_test(changes, desc):
    """C7：代码改动必须写清业务对应、执行流程、开发边界、自测了什么（输入 → 输出）。"""
    code = [
        p for st, p in changes
        if (p.endswith(CODE_EXT) or p.endswith(".py")) and "/docs/" not in p and st != "D"
    ]
    if not code:
        return ok("C7", "提交前自测说明", "本次无代码改动，不适用")
    miss = [name for name, keys in SELF_TEST_SECTIONS if not any(k in desc for k in keys)]
    if miss:
        return fail(
            "C7", "提交前自测说明",
            "描述缺少：%s（做的是哪一块、干了什么、没做什么、点了什么看到什么）" % "、".join(miss),
            "照 CHANGES.md 里的 MR 四段模板补「业务对应」「执行流程」「开发边界」"
            "「自测了什么」四段，说明见 GOVERNANCE.md",
        )
    return ok("C7", "提交前自测说明", "四段齐全（业务对应 / 执行流程 / 开发边界 / 自测了什么）")


def check_secret(changes, base):
    """C8：扫新增行里的硬编码凭据与私钥。只查代码与配置，只看本次新增。"""
    out = git("diff", "--unified=0", base + "...HEAD")
    if out is None:
        out = git("diff", "--unified=0", base)
    if not out:
        return ok("C8", "硬编码凭据", "读不到差异，跳过")
    hits, cur = [], None
    for line in out.splitlines():
        if line.startswith("+++ b/"):
            cur = line[6:]
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        path = cur or ""
        if not path.endswith(SECRET_CODE_EXT):
            continue
        if any(s in path for s in SECRET_SKIP_DIRS):
            continue
        text = line[1:]
        if PEM_RE.search(text):
            hits.append((path, "私钥内容"))
            continue
        m = SECRET_RE.search(text)
        if m:
            value = m.group(2) or m.group(3) or m.group(4) or ""
            if not PLACEHOLDER_RE.match(value):
                hits.append((path, "%s=%s" % (m.group(1), value[:3] + "***")))
    if hits:
        shown = "；".join("%s 里写了 %s" % (p, k) for p, k in hits[:4])
        return fail(
            "C8", "硬编码凭据",
            "发现 %d 处疑似硬编码：%s" % (len(hits), shown),
            "改走环境变量或配置中心；本地调试用 .env（已被忽略），不要提交进代码",
        )
    return ok("C8", "硬编码凭据", "新增行里没有疑似凭据")


def check_invariants(changes):
    """可选：检查列出的不变量是否有对应测试痕迹。"""
    path = "INVARIANTS.md"
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return warn("C6", "不变量覆盖", "没找到 INVARIANTS.md，跳过")
    ids = sorted(set(re.findall(r"INV-\d+", text)))
    if not ids:
        return warn("C6", "不变量覆盖", "INVARIANTS.md 里没有 INV- 编号")
    code = []
    for st, p in changes:
        if st == "D" or not p.endswith((".java", ".py", ".ts", ".js")):
            continue
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                code.append((p, f.read()))
        except OSError:
            continue
    if not code:
        return ok("C6", "不变量覆盖", "本次无代码改动")
    blob = "\n".join(t for _, t in code)
    missing = [i for i in ids if i not in blob]
    if missing:
        return warn(
            "C6", "不变量覆盖",
            "%d/%d 条不变量在本次改动的代码里没有出现：%s"
            % (len(missing), len(ids), "、".join(missing[:8])),
        )
    return ok("C6", "不变量覆盖", "全部 %d 条在代码中有对应" % len(ids))


# ---------- 输出 ----------

def main():
    ap = argparse.ArgumentParser(description="MR 机械审计")
    ap.add_argument("--base", default="origin/main", help="对比基线")
    ap.add_argument("--title", default=os.environ.get("CI_MERGE_REQUEST_TITLE", ""), help="MR 标题")
    ap.add_argument("--desc-file", default=os.environ.get("CI_MERGE_REQUEST_DESCRIPTION_FILE", ""),
                    help="MR 描述文件路径")
    ap.add_argument("--desc", default="", help="MR 描述正文")
    ap.add_argument("--with-invariants", action="store_true", help="额外检查不变量覆盖")
    ap.add_argument("--strict", action="store_true", help="警告也算失败")
    args = ap.parse_args()

    desc = args.desc
    if args.desc_file and os.path.exists(args.desc_file):
        with open(args.desc_file, encoding="utf-8", errors="replace") as f:
            desc = f.read()
    if not desc:
        desc = os.environ.get("CI_MERGE_REQUEST_DESCRIPTION", "")

    title = args.title or (git("log", "-1", "--pretty=%s") or "").strip()

    changes = changed(args.base)
    if changes is None:
        print("无法读取 git 差异，请确认基线 %s 存在（先 git fetch origin）" % args.base)
        return 2

    print("MR 机械审计")
    print("  基线：%s" % args.base)
    print("  标题：%s" % (title or "（未提供）"))
    print("  改动：%d 个文件" % len(changes))
    print()

    check_spec_layer(changes, title, desc)
    check_migration(changes, desc)
    check_changelog(changes)
    check_junk(changes)
    check_desc(desc)
    if args.with_invariants:
        check_invariants(changes)
    check_self_test(changes, desc)
    check_secret(changes, args.base)

    for status, code, name, detail in RESULTS:
        dots = "." * max(2, 26 - len(name))
        print("[%s] %s %s %s" % (code, name, dots, status))
        if detail:
            for line in detail.splitlines():
                print("     " + line)
        if status == "失败":
            print()

    n_fail = sum(1 for r in RESULTS if r[0] == "失败")
    n_warn = sum(1 for r in RESULTS if r[0] == "警告")
    print()
    if n_fail:
        print("结论：%d 项失败%s，不能合并。" % (n_fail, "，%d 项警告" % n_warn if n_warn else ""))
        return 1
    if n_warn and args.strict:
        print("结论：%d 项警告，严格模式下按失败处理。" % n_warn)
        return 1
    print("结论：通过%s。" % ("，%d 项警告" % n_warn if n_warn else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
