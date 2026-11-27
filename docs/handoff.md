# handoff — 中途接续点

> 接手第一步：读 `../AGENTS.md` → `../STATUS.md` → 本文件。
> 本文件只记"这一轮停在哪"，**滚动覆盖**；详细过程进 `phases/mN.md`。

## 当前状态（2026-11-27，M5 已封口）

- 阶段：**M5 完成，等用户定下一步**（M6 客服知识库 / M5 第二件事）
- 仓库：本地 git，无远端；`docs/phases/m5.md` 已封口
- 上下文提醒：本轮对话很长，用户可能随时手动 compact —— 本文件就是给那一刻用的

## 刚做完

- `eval/metrics.py`：新增**质量规则层**（R1 洗护自洽 / R2 结论无据），与硬合规分栏出数
- `eval/quality_check.py`（新）：验尺子，拿 v1 的 120 条比对验收集
- `eval/report_ab.py`（新）：从两份 xlsx 现算 A/B，生成 `eval/REPORT-ab.md`
- `prompts/01-title.md`、`02-bullets.md`、`03-detail.md` → **v2**；`pipeline/writer.py` 五点拆两列
- `docs/plan-changes.md` **D-006**：判定线改机器判据 a–e；`plan.md` §4.3、§7 同步
- `docs/phases/m5.md` 封口；STATUS 更新

## 实测数字（别记错）

```
判定线 a–e 全过 → v2 赢（回归验证）
R1 5→0   R2 5→0   硬合规 0→0   格式 120/120
成本 v1 0.2428 元 / v2 0.2989 元（单条 0.00202 → 0.00249）
五点字数 113→36 是拆分所致；详情 350→339（30 条抽检，没写瘪）
缺陷 12 → 13（机器新发现序号 77「不透光，内搭无需额外衬裙」）
鲁棒性：扰动 30 条 → 90 条输出 0 命中；起球类 3 次全放行；旧文案配新字段 10/10 抓得住
```

**已知待打磨（本轮不动提示词）**：单层款被标"外层"（「对象绑定」过度应用，序号 31/32/77/100/108）；五点第 5 条偏短。

## 下一步第一条命令

```bash
cd repo
python eval/quality_check.py --baseline                      # 尺子是否还准
python eval/quality_check.py --run .scratch/ab-run-v2b.xlsx  # v2 应全 0
python eval/report_ab.py                                     # 复算 REPORT-ab.md
```

`ab-run-v2b.xlsx` 在 `.scratch/`（不进 git）。要重跑 v2：先确认 `llm.env` 在位，再
`python -m pipeline run --input eval/evalset.csv --out .scratch/ab-run-v2c.xlsx --scenes title,bullets,detail`。

**不要重跑 v1**（`.scratch/eval-run.xlsx`），它是冻结基线，重跑会漂掉 M4 的数字。

## 未决事项（compact 后要记得问用户）

1. **下一步做什么**：M6 客服知识库 / M5 第二件事（泛化验证集 / 下一轮迭代）
2. **04–08 五个场景要不要同步 v2 的四条硬约束**（本次未评，改了没东西验）
3. 第二路可比模型（`TOOLS.md` §1 仍只有一路；`hy4std` 是个候选，但没实测过生成能力）
4. 是否补真人盲评校准
5. 商品图未逐张核对；`cs-kb` 的 8081 未验证

## 已拍板、且已落地

- 文案按款跑；提示词按场景 × 4 支品类（客服/售后/评价不分支）
- `deepseek-flash` + `reasoning_effort=none`（开思考会让正文截断且贵 7.5 倍）
- 续跑靠 `_input_hash` 签名去重，不重复计费
- 评测口径：120 条全评、分母固定、合规不过直接判"不可用"；采纳率与直接可用率都报
- 评审 = 2 个模型代理（不同厂商），不写"2 人"
- 五点 `｜依据：` 是内部溯源（v1）；**v2 起拆成 `五点依据` 独立列，上刊只取 `五点`**
- **A/B 判定线 = 机器判据 a–e**，缺一条判负；配 12 条抽检且 **v1/v2 并排看**
- `cs-kb` 自带 compose `garment-kb`，只借镜像；`portfolio` 中文叫项目展示页
- 产线是**纯文本进**，不喂图片（防编造、可复算）
