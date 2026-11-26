# handoff — 中途接续点

> 接手第一步：读 `../AGENTS.md` → `../STATUS.md` → 本文件。
> 本文件只记"这一轮停在哪"，**滚动覆盖**，不追加历史；详细过程进 `phases/mN.md`。

## 当前状态（2026-11-27，M2 结束时）

- 阶段：**M2 完成**，M3 未开始
- 仓库：本地 git，**无远端**，工作树干净
- 最近提交：M1 数据 → 图文冻结 `image-v1` → FAQ 扩到 40 条 → D-003 cs-kb 容器方案 → M2 八个场景提示词

## 本轮做完

- `prompts/` 8 个场景文件 + `README.md`（22 个变量表、三条铁律、品类分支规则）+ `CHANGELOG.md`（v1 五个赌注）
- M2 出口检查 0 问题：每份都有变量表/输出约束/负面清单/品类分支/示例；变量 0 未登记、0 登记未用
- `docs/phases/m2.md` 已封口

## 下一步第一条命令

M3 开工：先写 `repo/pipeline/README.md` 与 `export-map.yaml`，再写 CLI 骨架。
动手前读 `docs/plan.md` §3.2 与 `prompts/README.md`（变量表就是渲染契约）。

## 未验证 / 待确认

- **`prompts` v1 一次都没实测过**（要等 M3）
- 模型 key 与单价未给 → `.env.example` 已定变量名，文件放 `E:\1security\garment-ai-ops\llm.env`
- 第二路可比模型未定（卡 `TOOLS.md` §1）
- 30 款商品图未逐张核对；`cs-kb` 的 8081 未验证

## 已拍板、且已落地

- 一个仓库、8 个子项目；`assets\` 与 `archive\` 在仓库外
- 文案按款跑；提示词按场景×品类（4 支，客服/售后/评价不分支）
- 评测 40 款 × 3 场景 = 120 条全评、2 人盲评、分歧从严归并
- `cs-kb` 自带 compose 项目 `garment-kb`，只借镜像 `grounded-qa-api:0.1.0`，原项目一概不碰
- 图片每款 2 张（main + detail），豆包批量可用、GPT 不适合批量
- 全项目文档不出现求职 / 招聘语境