# STATUS

> 更新于 2026-11-26。滚动覆盖，不追加历史。目标：10 秒读完。

## 现在在哪

**M0 骨架完成，还没有任何项目代码。**

- 仓库：`E:\projects\garment-ai-ops\repo`，本地 git，**无远端**
- 已就位：15 个目录、`AGENTS.md`、`STATUS.md`、`README.md`、`TOOLS.md`（骨架）、`LICENSE`、`NOTICE`、`.gitignore`、`docs/`（plan / plan-changes / handoff / candidates / phases/m0.md）、8 个子项目占位 README
- 定案快照：`..\archive\final-plan-20261126.md`（只读），此后只看 `docs/plan.md`
- 代码与数据：**都还没有**（M1 起）

## 下一步

**M1 `catalog`**。顺序：`spu.csv`(30) → `sku.csv`(450，无重复码) → `size-chart.csv` → `faq.md`(25) / `policy.md`(10) / `DATA-CARD.md` / `image-prompts.md` → 出图落 `..\assets\images\` + `image-log.xlsx`。

## 卡点

- **生图工具未定** → 卡 M1 收尾（图片与出图台账）
- **模型 key 与单价未给** → 放 `E:\1security\garment-ai-ops\llm.env`（变量表见 `.env.example`）；卡 M3 的真实调用，不卡 M1/M2
- **第二路可比模型未定** → `TOOLS.md` 只能填一路，构不成选型对比

## 未验证 / 已知边界

- M0 没有跑过任何代码，无测试、无 CI、无远端、无部署
- `cs-kb` 能否在本机 8081 起起来，**尚未验证**（M6 前先做启动检查）
- `TOOLS.md` 里一个实测数字都没有，全是待测项
