#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
结构化事实源（P4 生成链的输入，演练用示例）。

改口径只改这里，然后重跑 tools/build_spec.py；不要手改生成物 TASKS.md。
本文件放在 tools/ 下，是有意的单一控制点：别人可以改产物，但没有重跑能力，
下次口径会回到规格侧手里（见 references/generation-chain.md）。
"""

# 任务卡：与 01-estimate.md 的人日表一一对应，合计 20.5 人日。
CARDS = [
    {
        "id": "S1", "name": "硬前提落地", "days": 1.5,
        "tables": ["tl_tool", "tl_employee"], "apis": [],
        "done": "工装码↔实物清单由车间主任核对；工牌与车间主数据导入；企微 H5 入口与每日推送通道开通",
        "dont": ["不要开始写业务接口（口子没开，写了也要返工）", "不要改 API.md", "不要动 tl_borrow 相关数据"],
        "deps": "—", "owner": "负责人",
    },
    {
        "id": "S2", "name": "数据模型与空库迁移", "days": 2.0,
        "tables": ["tl_tool", "tl_employee", "tl_borrow", "tl_borrow_rev", "tl_borrow_line", "tl_reminder", "tl_export_log"],
        "apis": [],
        "done": "空库顺序执行全部迁移成功；公共列与 6 条唯一索引齐全；逐表列名与实体源码一致",
        "dont": ["不要预写业务接口（本卡只落表）", "不要手改生成物 TASKS.md", "不要在代码里硬编码 7 天阈值"],
        "deps": "S1", "owner": "后端",
    },
    {
        "id": "S3", "name": "扫码借出接口", "days": 2.0,
        "tables": ["tl_borrow", "tl_borrow_line", "tl_employee", "tl_tool"],
        "apis": ["TL-01", "TL-02", "TL-03"],
        "done": "借出成功列表新增「借出中」且操作人显示工牌；同码借出返回 409；非本车间返回 403",
        "dont": ["不要动 tl_borrow_rev（属 S4）", "不要改 API.md", "不要顺手加超期标记字段"],
        "deps": "S2", "owner": "后端",
    },
    {
        "id": "S4", "name": "扫码归还接口", "days": 1.5,
        "tables": ["tl_borrow", "tl_borrow_rev"],
        "apis": ["TL-04"],
        "done": "一次性结清、归还时间落库、1 条修订；重复归还幂等返回同一时间",
        "dont": ["不要写回超期状态（属 S6 的独立状态机）", "不要动 tl_reminder", "不要改 TL-03 的借出逻辑"],
        "deps": "S2", "owner": "后端",
    },
    {
        "id": "S5", "name": "未归还清单接口", "days": 1.5,
        "tables": ["tl_borrow", "tl_borrow_line"], "apis": ["TL-05"],
        "done": "按人/按工装两视角可切换；只返回当前车间数据",
        "dont": ["不要返回跨车间人员工牌号", "不要加审批流（非目标 1）", "不要改 TL-05 的 view 值域"],
        "deps": "S2、S3", "owner": "后端",
    },
    {
        "id": "S6", "name": "超期计算与每日提醒", "days": 2.0,
        "tables": ["tl_borrow", "tl_reminder"], "apis": ["TL-06"],
        "done": "阈值 7 天走配置；同一天只一条提醒；企微应用消息推送成功有时间戳",
        "dont": ["不要把「已提醒」写进 tl_borrow.status（两套语义不能混）", "不要改配置以外的阈值写法", "不要动 S7 的导出逻辑"],
        "deps": "S3", "owner": "后端",
    },
    {
        "id": "S7", "name": "月度台账导出", "days": 1.5,
        "tables": ["tl_borrow", "tl_export_log"], "apis": ["TL-07"],
        "done": "选月份导出 Excel；导出日志记操作人；同月重复导出返回同一文件",
        "dont": ["不要加审批流", "不要导出非本车间数据", "不要生成多份不同文件"],
        "deps": "S3、S4", "owner": "后端",
    },
    {
        "id": "S8", "name": "H5 扫码借出页", "days": 2.0,
        "tables": [], "apis": ["TL-01", "TL-02", "TL-03"],
        "done": "扫工装码→扫工牌→确认借出；409/403/422 三条失败分支有明确提示",
        "dont": ["不要照 API.md 写死 mock 返回值当联调通过", "不要改 API.md", "不要自造清单外的接口名"],
        "deps": "TL-03 契约", "owner": "前端",
    },
    {
        "id": "S9", "name": "H5 扫码归还页", "days": 1.0,
        "tables": [], "apis": ["TL-01", "TL-04"],
        "done": "扫工装码→确认归还；重复扫码展示同一归还时间不报错",
        "dont": ["不要写死 mock 返回值", "不要改 TL-04 契约", "不要动清单页"],
        "deps": "TL-04 契约", "owner": "前端",
    },
    {
        "id": "S10", "name": "H5 未归还清单页与超期提醒页", "days": 1.5,
        "tables": [], "apis": ["TL-05", "TL-06"],
        "done": "两视角切换；提醒列表出现超期条目且一天一条",
        "dont": ["不要自造「门禁预检接口」（API.md 里没有）", "不要改 TL-05/TL-06 编号", "不要写死数据"],
        "deps": "TL-05 契约", "owner": "前端",
    },
    {
        "id": "S11", "name": "端到端最薄链路与红线用例", "days": 2.0,
        "tables": [], "apis": ["TL-03", "TL-04", "TL-05"],
        "done": "借出→归还→清单跑通；红线 1/2 有自动化用例（含并发借出）",
        "dont": ["不要只断言返回 200，要断言看到的现象", "不要改代码（缺陷退回给对应卡）", "不要跳过并发用例"],
        "deps": "S3、S4、S8、S9", "owner": "测试 + 前后端",
    },
    {
        "id": "S12", "name": "超期/导出/空库迁移/回滚演练验收", "days": 1.5,
        "tables": [], "apis": ["TL-06", "TL-07"],
        "done": "三条合格线逐条实跑；空库迁移与回滚各一次，记时间戳",
        "dont": ["不要在有数据的库上试迁移", "不要拿审计全绿当验收", "不要由 AI 代填验收结论"],
        "deps": "S6、S7、S11", "owner": "测试 + 后端",
    },
    {
        "id": "S13", "name": "上线人工卡点", "days": 0.5,
        "tables": [], "apis": [],
        "done": "车间主任核对编码并签字；关闭「扫码借出」入口的回滚开关配置确认",
        "dont": ["不要在签字前对外承诺上线", "不要跳过回滚开关演练", "不要代填姓名和日期"],
        "deps": "S12", "owner": "负责人",
    },
]

META = {
    "total_days": 20.5,
    "critical_path": "S1 → S2 → S3 → S8 → S11 → S12 → S13 = 11.5 人日（后端 S2~S7 全串行，是单点）",
    "wip_limit": "在制品数 ≤ 在岗人数（4 人：负责人 / 后端 / 前端 / 测试）",
    "owner_note": "归属暂用角色占位；真实姓名与替补待填（见 01-estimate.md），填之前不算排期完成",
}
