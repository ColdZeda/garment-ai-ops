# garment-ai-ops

服装电商 AI 运营产线：自建商品库 → 批量生成文案 → 量化效果 → 客服知识库 → 复盘与 SOP。

一条能重复跑、别人也能跑的产线，加上它的效果证据（评测、成本、采纳率）与落地物（SOP、接入方案）。

## 当前状态

**M0 骨架，还没有可运行代码。** 进度见 [`STATUS.md`](STATUS.md)，施工基线见 [`docs/plan.md`](docs/plan.md)。

## 目录

| 目录 | 内容 | 阶段 |
|---|---|---|
| [`catalog/`](catalog/) | 30 款商品、450 SKU、尺码表、FAQ、政策 | M1 |
| [`prompts/`](prompts/) | 3 场景版本化提示词（标题/五点/详情） | M2 |
| [`pipeline/`](pipeline/) | 文案批量产线（CLI） | M3 |
| [`eval/`](eval/) | 评测集、盲评打分表、指标脚本、报告 | M4 |
| [`cs-kb/`](cs-kb/) | 客服知识库语料、30 题、评测、接入方案 | M6 |
| [`review/`](review/) | 周报与机会点矩阵 | M7 |
| [`sop/`](sop/) | 三份 SOP | M8 |
| [`portfolio/`](portfolio/) | 项目展示页 | M9 |
| [`docs/`](docs/) | 计划、修订、阶段记录、接续点 | — |

## 怎么跑

M3 之后补。目标形态：

```bash
python -m pipeline run --input catalog/spu.csv --out out.xlsx
```

## 数据声明

**本项目所有商品、库存、订单、FAQ、政策均为自建样例**：结构参照真实服装电商，内容虚构，
不来自也不代表任何真实商家。详见 [`catalog/DATA-CARD.md`](catalog/DATA-CARD.md)。

## 许可

Apache License 2.0，见 [`LICENSE`](LICENSE) 与 [`NOTICE`](NOTICE)。
