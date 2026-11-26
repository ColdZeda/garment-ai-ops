# handoff — 中途接续点

> 接手第一步：读 `../AGENTS.md` → `../STATUS.md` → 本文件。
> 本文件只记"这一轮停在哪"，**滚动覆盖**，不追加历史；详细过程进 `phases/mN.md`。

## 当前状态（2026-11-26，M0 结束时）

- 阶段：**M0 完成**，M1 未开始
- 仓库：本地 git 已初始化，**无远端**，工作树干净
- 本轮做完：
  - 15 个目录骨架 + 8 个子项目占位 README
  - `docs/plan.md`（21.9 KB，7 章，按 8 个子项目重组，已去掉一切招聘语境）
  - `docs/plan-changes.md`（**只有规则，无 D 条目** —— 冻结前的改动不算修订）
  - `AGENTS.md`、`STATUS.md`、`README.md`、`TOOLS.md`（骨架，无实测数字）
  - `LICENSE`（Apache-2.0 全文）、`NOTICE`、`.gitignore`
  - 顶层 `garment-ai-ops-PLAN.md` 已**移动**进 `..\archive\final-plan-20261126.md` 并设只读；顶层不再有 PLAN

## 下一步第一条命令

M1 开工：先写 `catalog/spu.csv`。动手前读 `docs/plan.md` §3.1 与 `catalog/README.md`（字段表由 M1 补写）。

## 未验证 / 待确认

- 无代码、无测试、无 CI、无远端、无部署
- `cs-kb` 能否在本机 8081 起起来：**未验证**（M6 前先做启动检查）
- 模型 key 与单价：**未拿到**（放 `E:\1security\garment-ai-ops\llm.env`，变量表见 `.env.example`；文件名不绑厂家）
- 生图工具：**未定**（卡 M1 收尾）
- 第二路可比模型：**未定**（`TOOLS.md` 只能填一路）

## 已拍板、且已落地

- 一个仓库、8 个子项目、`assets\` 与 `archive\` 在仓库外
- 评测口径：40 款 × 3 场景 = 120 条全评、2 人盲评、分歧从严归并
- `cs-kb` 引擎复用，不写第二个 RAG；M6 允许只读 `grounded-qa` 的启动与灌库文档两节
- 全项目文档不出现求职 / 招聘语境；`portfolio` 中文叫"项目展示页"，目录名保持 `portfolio`
