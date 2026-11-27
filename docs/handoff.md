# handoff — 中途接续点

> 接手第一步：读 `../AGENTS.md` → `../STATUS.md` → 本文件。
> 本文件只记"这一轮停在哪"，**滚动覆盖**；详细过程进 `phases/mN.md`。

## 当前状态（2026-11-27，M4 已封口 → 待进 M5）

- 阶段：**M4 封口**；下一步 M5（提示词 v2 + A/B）
- 仓库：本地 git，无远端；`docs/phases/m4.md` 已封口
- 上下文提醒：本轮对话很长，用户可能随时手动 compact —— 本文件就是给那一刻用的

## 刚做完

- 两份外部评审交回并合表：`eval/reviews/A-deepseek-v4.1-flash.csv`、`B-hy4std.csv`
- `eval/merge_reviews.py`（新）：合表 → 盲评表 E/F 列 + **终判 H 列** + `review-merged.csv` + `defects-v1.csv`
- 盲评表 `汇总` 页两处公式错已重写（采纳率除错分母、从严列漏算人工裁决）
- `eval/REPORT-v1.md` 重新生成：两套口径 + 12 条待修清单
- `docs/plan-changes.md` **D-005**：评审主体改模型代理 + 五点「依据」口径
- `docs/phases/m4.md` 封口；`plan.md` §0.1-8、§2-2、§4.2 同步改措辞

## 实测数字（别记错）

```
合规率 100%（120/120）| 成本 0.2428 元 | 单条 0.00202 元
采纳率 98.3%（118/120）| 直接可用率 90.0%（108/120）
评审分歧 13 条（10.8%）| 终判 108 / 10 / 0 / 2
待修 12 条：洗护自洽 5、结论无依据 5、篇内矛盾 1、对象错位 1
```

## 下一步第一条命令（M5 开工）

```bash
cd repo
# 1) 先定 A/B 判定线与显著性口径（plan.md §7 未决项），再动提示词
# 2) 按 eval/defects-v1.csv 的 12 条改 prompts/，出 v2，记 prompts/CHANGELOG.md
python -m pipeline run --input eval/evalset.csv --out .scratch/ab-run.xlsx --scenes title,bullets,detail
python eval/make_blind_sheet.py --run .scratch/ab-run.xlsx --out eval/blind-sheet-ab.xlsx
```

要复算 M4 的数（评审 CSV 在手，不用重跑产线）：

```bash
python eval/merge_reviews.py
python eval/metrics.py --run .scratch/eval-run.xlsx --evalset eval/evalset.csv \
                       --sheet eval/blind-sheet-v1.xlsx --out eval/REPORT-v1.md
```

## 未决事项（compact 后要记得问用户）

1. **A/B 判定线**：+10pt 采纳率，还是"两臂差 ≥ 15 条"？n=120 下的显著性 M4 之后算 —— 这是 M5 开工第一件事
2. 第二路可比模型（`TOOLS.md` §1 仍只有一路）；现在多了一个候选：`hy4std`
3. 真人盲评校准要不要补做（当前只有模型代理评审，报告已如实标注）
4. 商品图未逐张核对；`cs-kb` 的 8081 未验证

## 已拍板、且已落地

- 文案按款跑；提示词按场景 × 4 支品类（客服/售后/评价不分支）
- `deepseek-flash` + `reasoning_effort=none`（开思考会让正文截断且贵 7.5 倍）
- 续跑靠 `_input_hash` 签名去重，不重复计费
- 评测口径：120 条全评、分母固定、合规不过直接判"不可用"；**采纳率与直接可用率都报**
- 评审 = 2 个模型代理（不同厂商），不写"2 人"
- 五点 `｜依据：` 是内部溯源，上刊剥掉；还原规则写死在脚本里，命中数不等于 40 就报错
- `cs-kb` 自带 compose `garment-kb`，只借镜像；`portfolio` 中文叫项目展示页
- 产线是**纯文本进**，不喂图片（防编造、可复算）