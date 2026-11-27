# STATUS

> 更新于 2026-11-27。滚动覆盖，不追加历史。目标：10 秒读完。

## 现在在哪

**M4 进行中**。评测材料和机器指标已就绪，**只差盲评打分**。

- 仓库：`E:\projects\garment-ai-ops\repo`，本地 git，**无远端**
- `catalog/` 七文件 + 60 张图 + 清单；冻结 tag `image-v1`
- `prompts/` 8 场景（**v1.1**）；`pipeline/` 可跑（240 条 0 失败，断网续跑验过）
- `eval/` 评测集 40 款、**120 条输出**、`blind-sheet-v1.xlsx`、`metrics.py`、`REPORT-v1.md`
- 模型：`deepseek-flash`，配置在工作区根 `llm.env`（`LLM_REASONING_EFFORT=none` 必须关思考）
- 阶段记录：`docs/phases/` m0–m4（**m4 未封口**）；`plan-changes.md` D-001~D-004

## 机器指标（已实测）

合规率 **100%（120/120）** ｜ 总成本 0.2428 元 ｜ 单条 0.00202 元

## 下一步

**给 120 条打分 → 跑 metrics.py 补采纳率**。打分表 `eval/blind-sheet-v1.xlsx`。
命令见 `docs/handoff.md` 与 `docs/phases/m4.md`。

## 卡点

- **评审方式未定**：人工双评 / AI 双评 / AI 全量+人抽评（推荐）—— 选 B 或 C 都要记 `plan-changes` 并改 §4.2、§8 措辞
- 第二路可比模型未定 → `TOOLS.md` §1 仍只有一路

## 未验证 / 已知边界

- **`prompts` v1.1 未做任何盲评**：240 条只有机器扫查（0 缺陷）
- 30 款商品图未逐张核对属性；`cs-kb` 的 8081 未验证
- 无 CI、无远端、无部署；`.scratch/` 里的产物不进 git