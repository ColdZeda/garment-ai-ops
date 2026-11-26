# STATUS

> 更新于 2026-11-27。滚动覆盖，不追加历史。目标：10 秒读完。

## 现在在哪

**M3 完成，M4 未开始。** 产线能一条命令跑完 30 款 × 8 场景。

- 仓库：`E:\projects\garment-ai-ops\repo`，本地 git，**无远端**
- `catalog/` 七个文件 + 60 张图 + 清单；冻结 tag `image-v1`
- `prompts/` 8 个场景（**v1.1**，实测后修过一轮）+ README + CHANGELOG
- `pipeline/` 可跑：`python -m pipeline run --input catalog/spu.csv --out out.xlsx`
- 模型：`deepseek-flash`，配置在工作区根 `llm.env`（`LLM_REASONING_EFFORT=none`，必须关思考）
- 阶段记录：`docs/phases/` m0–m3；`plan-changes.md` 四条 D-001~D-004

## 下一步

**M4 `eval`**：评测集 40 款（30 catalog + 10 挑战款）× 3 场景 = 120 条全评、2 人盲评、
指标脚本、`REPORT-v1.md`。口径见 `docs/plan.md` §4（不变式：任何百分比都要能从 120 行打分表数出来）。

## 卡点

- **第二个盲评人还没定** → 120 条要 2 人独立打分，M4 出口卡这条
- **第二路可比模型未定** → `TOOLS.md` §1 仍只有一路，出不了选型对比
- M5 的 A/B 判定线显著性待定（M4 之后算）

## 未验证 / 已知边界

- **`prompts` v1.1 未做盲评**：240 条只做了机器扫查（0 缺陷），人类"能不能直接用"还没评过
- 30 款商品图未逐张核对属性（只抽看 2 张）
- `cs-kb` 的 8081 未验证（M6 前做启动检查）
- 无 CI、无远端、无部署；`.scratch/` 里的跑数产物不进 git