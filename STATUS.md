# STATUS

> 更新于 2026-11-26。滚动覆盖，不追加历史。目标：10 秒读完。

## 现在在哪

**M1 `catalog` 完成，M2 未开始。** 还没有任何代码（`pipeline` 在 M3）。

- 仓库：`E:\projects\garment-ai-ops\repo`，本地 git，**无远端**
- `catalog/` 七个文件齐：`spu.csv`(30) / `sku.csv`(450) / `size-chart.csv`(30 行) / `faq.md`(25) / `policy.md`(10) / `DATA-CARD.md` / `image-prompts.md`(30 份)
- 商品图 **60 张**已归档 `..\assets\images\<款号>\`，冻结 tag **`image-v1`**；台账 30 行、可用率 100%；清单 `catalog/image-manifest.csv`
- 定案快照 `..\archive\final-plan-20261126.md`（只读），此后只看 `docs/plan.md`
- 阶段记录：`docs/phases/m0.md`、`m1.md`

## 下一步

**M2 `prompts` v1**：8 个场景文件 `01-title.md` … `08-review-reply.md`，每份含变量表、输出 schema、负面清单、品类分支规则，外加 `CHANGELOG.md`。

## 卡点

- **模型 key 与单价未给** → 放 `E:\1security\garment-ai-ops\llm.env`（变量表见 `.env.example`）；卡 M3 的真实调用，不卡 M2
- **第二路可比模型未定** → `TOOLS.md` §1（文案模型）还没法定，只能记一路

## 未验证 / 已知边界

- 无代码、无测试、无 CI、无远端、无部署
- 30 款商品图**未逐张核对属性**（只抽看 KA-2601 / CO-2601）
- `cs-kb` 能否在本机 8081 起起来：**未验证**（M6 前先做启动检查）
- `TOOLS.md` §1 全是"待测"，§2 生图已有实测
