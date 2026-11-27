# handoff — 中途接续点

> 接手第一步：读 `../AGENTS.md` → `../STATUS.md` → 本文件。
> 本文件只记"这一轮停在哪"，**滚动覆盖**；详细过程进 `phases/mN.md`。

## 当前状态（2026-11-27，M4 中途）

- 阶段：**M4 进行中**（材料齐、机器指标已出、盲评待打分）；m4.md **未封口**
- 仓库：工作树干净，本地 git，无远端
- 上下文提醒：本轮对话很长，用户可能随时手动 compact —— 本文件就是给那一刻用的

## 刚做完

- `eval/evalset.csv`：40 款（30 catalog + 10 挑战款）
- 120 条输出：`.scratch/eval-run.xlsx`（**不进 git**，要重组就重跑命令，见下）
- `eval/blind-sheet-v1.xlsx`：随机排序 + 四档下拉 + 评审A/B + 商品数据 + 汇总公式
- `eval/metrics.py` + `eval/REPORT-v1.md`：合规率 100%、成本 0.2428 元、单条 0.00202 元
- `docs/phases/m4.md`（未封口）

## 下一步第一条命令（打分表填好后）

```bash
cd repo
python eval/metrics.py --run .scratch/eval-run.xlsx --evalset eval/evalset.csv \
                       --sheet eval/blind-sheet-v1.xlsx --out eval/REPORT-v1.md
```

要重新生成 120 条（例如改了提示词）：

```bash
python -m pipeline run --input eval/evalset.csv --out .scratch/eval-run.xlsx --scenes title,bullets,detail
python eval/make_blind_sheet.py --run .scratch/eval-run.xlsx --out eval/blind-sheet-v1.xlsx
python eval/metrics.py --run .scratch/eval-run.xlsx --evalset eval/evalset.csv --out eval/REPORT-v1.md
```

## 未决事项（compact 后要记得问用户）

1. **评审方式**：人工双评 / AI 双评 / **AI 全量 + 人抽评 20–30 条校准（我推荐）**。
   选 AI 路线必须：记 `plan-changes` 一条 + 改 `plan.md` §4.2 与 §8 的措辞，如实写成"LLM 评审"。
2. 第二路可比模型（`TOOLS.md` §1 仍只有一路）。
3. 商品图未逐张核对；`cs-kb` 的 8081 未验证。

## 已拍板、且已落地

- 文案按款跑；提示词按场景 × 4 支品类（客服/售后/评价不分支）
- `deepseek-flash` + `reasoning_effort=none`（开思考会让正文截断且贵 7.5 倍）
- 续跑靠 `_input_hash` 签名去重，不重复计费
- 评测口径：120 条全评、分母固定、合规不过直接判"不可用"
- `cs-kb` 自带 compose `garment-kb`，只借镜像；`portfolio` 中文叫项目展示页
- 产线是**纯文本进**，不喂图片（防编造、可复算）