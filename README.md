# AI 协作交付：从想法到验收的操作系统

一套「人 + AI 混合团队」的项目交付方法：从立项、范围、评估、方案、冻结、开工、验收直到复盘，给出每个阶段的出口判据、两个决策角色（项目经理 / 开发经理）的边界、任务派给谁、AI 怎么参与、用哪几个数衡量。适合 3~8 人、多个 AI 协作交付的软件项目。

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
- `scripts/mr_audit.py`：MR 机械审计 C1~C8，可移植，默认值是通用占位。

## 目录结构

```
├── README.md
├── 00-scope.md                 # 演示产物：范围 + 验收五样（P1）
├── 00-acceptance.md            # 演示产物：验收单草案，执行栏留空（P1 定、P6 用）
├── 01-estimate.md              # 演示产物：人日表 + 关键路径 + 阻碍三分类（P2）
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

## 怎么用

**安装**：把 `ai-collab-project-delivery/` 整个文件夹复制到：

- WorkBuddy 用户级：`~/.workbuddy/skills/`
- WorkBuddy 项目级：`<项目>/.workbuddy/skills/`
- 其他支持 SKILL.md 的工具：按各自约定放入技能目录

放好后，在对话里提「帮我规划项目阶段 / 评估人日 / 审这份方案 / 拆任务卡」即可触发。

**扫阶段**：

```bash
python ai-collab-project-delivery/scripts/project_stage.py --repo <你的仓库路径>
python ai-collab-project-delivery/scripts/project_stage.py --repo <你的仓库路径> --json
```

**MR 审计**：先把 `mr_audit.py` 放进你的仓库，按 `references/audit-rules.md` 的移植清单改 `L0 / L1_PREFIX / PROJECTS / CODE_EXT / JUNK / FLYWAY / CX_NO / SPEC_TITLE` 等常量，再：

```bash
python tools/mr_audit.py --base origin/main --title "spec: CX-01 一句话" --desc-file mr.txt
```

> 注意：`project_stage.py` 按关键词判阶段，验收单草案里出现「回滚 / 空库 / 验收」可能被误判为 P6 已通过。真实 P6 以实际现象和时间戳为准，别只信脚本。

## 演示产物

根目录三份 md 用同一个演练项目（工装借用登记）展示 P1~P2 的产物长什么样。它们只用于演示，不是真实项目数据；`00-acceptance.md` 的执行栏特意留空——P6 必须由执行人真跑后填。

## 边界与待定

- `references/case-example.md` 已脱敏：路径、人名、内网地址、分支名都是占位符；数字是示例值。
- 两个脚本的默认值是通用占位，移植到具体项目必须按项目改。
- 尚未指定开源许可证；在加 LICENSE 之前，默认保留所有权利。
