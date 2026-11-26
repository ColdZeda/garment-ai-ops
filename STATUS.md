# STATUS

> 更新于 2026-11-27。滚动覆盖，不追加历史。目标：10 秒读完。

## 现在在哪

**M2 完成，M3 未开始。** 仍然没有任何可运行的代码（`pipeline` 是 M3 的第一个代码）。

- 仓库：`E:\projects\garment-ai-ops\repo`，本地 git，**无远端**
- `catalog/` 七个文件 + 60 张商品图 + 60 行清单，冻结 tag `image-v1`
- `prompts/` **8 个场景文件 + README + CHANGELOG**（22 个变量，0 未登记），合计 32.5 KB
- 定案快照 `..\archive\final-plan-20261126.md`（只读）
- 阶段记录：`docs/phases/m0.md`、`m1.md`、`m2.md`
- `plan-changes.md` 三条：D-001 模型配置去厂家化 / D-002 尺码表加列 / D-003 cs-kb 自带 compose

## 下一步

**M3 `pipeline`**：CLI `python -m pipeline run --input catalog/spu.csv --out out.xlsx`。
顺序：读题 + `export-map.yaml` → 模板渲染与变量替换 → 模型调用（重试/并发/限流）→ Excel 输出与成本列 → 断网重跑对账。

**M3 需要模型 key**（`E:\1security\garment-ai-ops\llm.env`），没有 key 只能先写骨架、跑 mock。

## 卡点

- **模型 key 与单价未给** → 卡 M3 的真实调用。目录与变量名已定（见 `.env.example`）
- **第二路可比模型未定** → `TOOLS.md` §1（文案模型）只能记一路，出不了选型对比
- **`prompts` v1 未实测** → 要等 M3 跑通才有第一次真实生成

## 未验证 / 已知边界

- 无代码、无测试、无 CI、无远端、无部署
- 30 款商品图未逐张核对属性（只抽看 2 张）
- `cs-kb` 能否在本机 8081 起起来：**未验证**（M6 前做启动检查；镜像 `grounded-qa-api:0.1.0` 本地已有）
- `TOOLS.md` §1 全是"待测"，§2 生图已有实测
