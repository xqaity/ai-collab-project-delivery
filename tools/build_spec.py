#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成链（演练用精简版）：从 tools/spec_source.py 生成 TASKS.md。

用法（在仓库根目录）：
    python tools/build_spec.py

判据（references/generation-chain.md）：
    连跑两次，git diff 为空 → 幂等；手改产物下次重跑会丢 → 必须改源。
真实项目把这一条扩成四连生成器（表/DDL、接口/页面、任务卡、汇总），
本演练先跑通「任务卡」这一条链路，证明口径可重跑。
"""

import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spec_source import CARDS, META  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "TASKS.md")

HEADER = """# 任务卡：工装借用登记（演练用示例）

> 演练示例，不是真实项目。**本文件由 `tools/build_spec.py` 从 `tools/spec_source.py` 生成，不要手改**——重跑会覆盖手改内容。改口径只改源，再重跑。
> 派活唯一凭据：不在卡上的活不派。每卡一卡一人，按业务域竖切，不按前后端横切。
> 判据来源：`00-scope.md`、`API.md`、`DATA-MODEL.md`、`01-estimate.md`（人日合计 {total}）。
> 关键路径：{critical}。
> 在制品上限：{wip}。{owner_note}

## 一、卡总表

| 卡 | 名称 | 人日 | 归属 | 前置 |
| --- | --- | --- | --- | --- |
"""

FOOTER = """
## 三、生成链与变更纪律

- 改源：`tools/spec_source.py`；重跑：`python tools/build_spec.py`；校验：连跑两次 `git diff` 应为空。
- 改接口编号或表结构 → 走 CX（`CHANGES.md`），先申请再改源，不许私下加字段。
- 「不要做」是硬边界，不是客套：AI 一定会顺手多做，写清边界比写清任务省事。
"""


def render():
    out = io.StringIO()
    out.write(HEADER.format(
        total=META["total_days"],
        critical=META["critical_path"],
        wip=META["wip_limit"],
        owner_note=META["owner_note"],
    ))
    for c in CARDS:
        out.write("| {id} | {name} | {days} | {owner} | {deps} |\n".format(**c))
    out.write("\n合计：**{total} 人日**（与 `01-estimate.md` 一致，底数不是承诺）。\n".format(total=META["total_days"]))

    out.write("\n## 二、卡详情\n\n")
    for c in CARDS:
        out.write("### {id} · {name}（{days} 人日）\n".format(**c))
        tables = "、".join("`%s`" % t for t in c["tables"]) or "—"
        apis = "、".join("`%s`" % a for a in c["apis"]) or "—"
        out.write("**涉及表**：%s\n" % tables)
        out.write("**涉及接口**：%s\n" % apis)
        out.write("**完成标准**：%s\n" % c["done"])
        out.write("**不要做**：\n")
        for d in c["dont"]:
            out.write("- %s\n" % d)
        out.write("**前置**：%s\n" % c["deps"])
        out.write("**归属**：%s\n\n" % c["owner"])
    out.write(FOOTER)
    return out.getvalue()


def main():
    content = render()
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    print("已生成 %s（%d 张卡，%s 人日）" % (
        os.path.relpath(OUT, ROOT), len(CARDS), META["total_days"]))


if __name__ == "__main__":
    main()
