# AI团队协作开发：一人公司/项目，从想法到验收的操作系统

一套面向**一人公司 / 单人项目 + 多个 AI 角色**、也适用于 3 至 8 人小团队的「人 + AI 混合团队」交付方法：从立项、范围、评估、方案、冻结、开工、验收直到复盘，给出每个阶段的出口判据、两个决策角色（项目经理 / 开发经理）的边界、任务派给谁、AI 怎么参与、用哪几个数衡量。

**一句话规划出整个项目的生命周期**：调用这个 skill，把你的一个想法（或者完整需求）告诉它，就能产出从范围、评估、方案、任务卡到验收复盘的全套制品与下一步计划。

核心判断：**AI 把「写」的成本降到接近零，但没有降低「确认它写对了」的成本**。所以方法重心在制品与闸门，不在提示词技巧。

## 这套东西解决什么

| 矛盾 | 表现 | 对策 |
| --- | --- | --- |
| 上下文不共享 | AI 每次会话从零开始，人换手就断片 | 事实源唯一：口径写进仓库、制品由源生成、编号写进代码 |
| 生成快于验证 | 写一小时，审三小时 | 三道闸门：机械 / 流程 / 独立评审 |
| 责任不可转移 | AI 不能签字，出事找不到人 | 每个交付物有署名人和验收人 |

## 有什么

- `SKILL.md`：主技能文件，含八阶段生命周期、两个角色、三道闸门、AI 入职协议。
- `references/`：13 份参考——理论、生命周期、角色、流动、AI 协作、度量、产物模板、变更剧本、生成链、治理规则、审计规则、失效模式、脱敏实例。
- `scripts/project_stage.py`：扫只读仓库，判定当前阶段并输出「下一步三件事与责任人」。
- `scripts/mr_audit.py`：MR 机械审计 C1 至 C8，可移植，默认值是通用占位。

## 目录结构

```
├── README.md
├── LICENSE                     # MIT：可自由使用/修改/分发，保留版权声明
├── AGENTS.md                   # 拉下代码后先读：角色入口 + 接口接入说明（前后端怎么用）
├── 00-scope.md                 # 演示产物：范围 + 验收五样（P0/P1）
├── 00-acceptance.md            # 演示产物：验收单草案，执行栏留空（P1 定、P6 用）
├── 01-estimate.md              # 演示产物：人日表 + 关键路径 + 阻碍三分类（P2）
├── DECISIONS.md                # 演示产物：架构决策，三套候选 + 否决理由（P3）
├── DATA-MODEL.md               # 演示产物：主对象/修订/结构行三层 + 约束（P3）
├── API.md                      # 演示产物：接口编号清单 + 错误码（P3）
├── INVARIANTS.md               # 演示产物：14 条不变量，每条四段（P3）
├── STATE-MACHINE.md            # 演示产物：借用单/提醒两套状态机（P3）
├── FLOWS.md                    # 演示产物：页面操作 ↔ 接口编号映射（P3）
├── TASKS.md                    # 演示产物：13 张任务卡（生成物，勿手改）（P4）
├── GOVERNANCE.md               # 演示产物：四层写权限/CX/分支/升级阈值（P4）
├── plan/
│   ├── 任务单-后端.md           # 按人任务单（P4）
│   ├── 任务单-前端.md
│   └── 任务单-测试.md
├── db/migration/
│   └── V1__tool_borrow.sql      # 空库迁移：7 表 + 唯一索引（P5）
├── src/loan_service.py          # 最薄链路可跑代码 + 自检（P5）
├── CHANGES.md                  # 变更台账：CX 示例/MR 四段/周报三句话（P5）
├── RELEASE.md                  # 验收记录与上线清单，执行栏留空（P6）
├── 07-retro.md                 # 复盘：估算 vs 实际/失效模式/制度修订（P7）
├── tools/
│   ├── spec_source.py          # 生成链事实源（改口径只改这里）
│   ├── build_spec.py           # 生成 TASKS.md；连跑两次内容一致即幂等
│   └── mr_audit.py             # 机械审计 C1 至 C8（已移植到本项目目录）
└── ai-collab-project-delivery/ # 可直接安装的 skill
    ├── SKILL.md
    ├── references/
    │   ├── theory.md
    │   ├── lifecycle.md
    │   ├── roles.md
    │   ├── flow.md
    │   ├── ai-collab.md
    │   ├── metrics.md
    │   ├── artifacts.md
    │   ├── change-playbook.md
    │   ├── generation-chain.md
    │   ├── governance-rules.md
    │   ├── audit-rules.md
    │   ├── failure-modes.md
    │   └── case-example.md     # 已脱敏，路径/人名/地址均为占位
    └── scripts/
        ├── project_stage.py
        └── mr_audit.py
```

## 怎么用（以免费的 WorkBuddy 为例，可选自己的 Agent）

**安装**：把 `ai-collab-project-delivery/` 整个文件夹复制到：

- WorkBuddy 用户级：`~/.workbuddy/skills/`
- WorkBuddy 项目级：`<项目>/.workbuddy/skills/`
- 其他支持 SKILL.md 的工具：按各自约定放入技能目录

放好后，在对话里提「帮我规划项目阶段 / 评估人日 / 审这份方案 / 拆任务卡」即可触发。

**开工入口**：每个执行者（人 / AI）clone 后先读仓库根目录的 `AGENTS.md`，再读自己的 `plan/任务单-*.md`。`AGENTS.md` 写清技术栈、目录职责、分支自查、各角色第 0 天做什么，并留一张「接入说明」表——后端每完成一个接口就在里面写清前端怎么调（路径、入参、成功/失败返回），前端接完补上调用位置与错误展示。信息落文件，不留在聊天里。

**扫阶段**：

```bash
python ai-collab-project-delivery/scripts/project_stage.py --repo <你的仓库路径>
python ai-collab-project-delivery/scripts/project_stage.py --repo <你的仓库路径> --json
```

**本演示仓库自检**（从仓库根目录跑）：

```bash
python tools/build_spec.py                  # 生成 TASKS.md；改口径先改 spec_source.py
python src/loan_service.py                  # 空库迁移 + 三条合格线 + 两条红线 + 导出幂等自检（11/11）
python tools/mr_audit.py --base HEAD --title "impl: CX-01 自检" --desc-file mr.txt
```

生成链判据：连跑两次 `build_spec.py`，`TASKS.md` 内容哈希一致即幂等；手改生成物下次重跑会丢。

**MR 审计**：先把 `mr_audit.py` 放进你的仓库，按 `references/audit-rules.md` 的移植清单改 `L0 / L1_PREFIX / PROJECTS / CODE_EXT / JUNK / FLYWAY / CX_NO / SPEC_TITLE` 等常量，再：

```bash
python tools/mr_audit.py --base origin/main --title "spec: CX-01 一句话" --desc-file mr.txt
```

> 注意：`project_stage.py` 按关键词判阶段，验收单草案里出现「回滚 / 空库 / 验收」可能被误判为 P6 已通过。真实 P6 以实际现象和时间戳为准，别只信脚本。

## 演示产物

根目录各产物用同一个演练项目（工装借用登记）串起 P0 至 P7 的完整生命周期：范围/验收/评估（P1 至 P2）→ 方案六件套（P3）→ 任务卡/治理/任务单/审计/生成链（P4）→ 可跑代码/迁移/变更台账（P5）→ 验收记录（P6）→ 复盘（P7）。它们只用于演示，不是真实项目数据：

- `00-acceptance.md` 与 `RELEASE.md` 的执行栏特意留空——P6 必须由执行人真跑后填，`src/loan_service.py` 的 11/11 自检只是开发期证据，不算验收；
- `07-retro.md` 的实际人日、实测漏记率均为 `<待填>`，失效模式是按方法继承的演示条目，未用真实缺陷单替换；
- 所有姓名、日期、部门、车间均为占位符。脚本判「八阶段都有证据」只代表文件特征齐全，**不代表项目完成或质量合格**。

## 边界与待定

- `references/case-example.md` 已脱敏：路径、人名、内网地址、分支名都是占位符；数字是示例值。
- 两个脚本的默认值是通用占位，移植到具体项目必须按项目改。
- 开源许可证：MIT（见 `LICENSE`）——可自由使用、修改、分发，需保留版权声明与许可声明。
