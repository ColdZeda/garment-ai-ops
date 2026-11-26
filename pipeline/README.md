# pipeline — 文案批量产线

一条命令，把 `catalog/spu.csv` 的 30 款跑成 8 个场景的文案，带成本、状态与断点续跑。

```bash
cd repo
python -m pipeline run --input catalog/spu.csv --out out.xlsx
```

## 依赖

Python 3.13；`pip install -r pipeline/requirements.txt`（python-dotenv / PyYAML / openpyxl）。
模型调用只用标准库 `urllib`，不引 SDK。

**模型配置**放在工作区根的 `llm.env`（不在仓库里），变量表见仓库根 `.env.example`。
换厂家只改那个文件，代码不动。

## 参数

| 参数 | 说明 |
|---|---|
| `--input` | 输入表，默认 `catalog/spu.csv`。列名不必一致，由 `export-map.yaml` 对齐 |
| `--out` | 输出 Excel，默认 `out.xlsx`；同名 `.state.json` 是续跑状态 |
| `--scenes` | 逗号分隔，可选 `title,bullets,detail,subtitle,script,cs_reply,after_sale,review_reply`，默认全跑 |
| `--limit N` | 只跑前 N 款（调试） |
| `--workers N` | 并发数，默认 4 |
| `--fail-after N` | **验收开关**：成功 N 次后抛模拟断网，用来验证续跑 |
| `--dry-run` | 只渲染不调用模型，打印前两条 prompt |
| `--env` | 模型配置路径，默认工作区根 `llm.env` |

## 输出

`out.xlsx` 三张表：

- **文案**：原 14 列 + 8 个场景列 + `_run_id` `_prompt_ver` `_input_hash` `_status` `_cost` `_model`
- **汇总**：任务数 / 本次调用 / 续跑跳过 / 失败 / 本次花费 / 累计成本 / 单条成本 / 价格快照 / 用时
- **按场景**：每个场景的条数、成功、失败、成本

## 断点续跑（为什么不重复计费）

每条任务的签名是 `sha256(模型 + 提示词版本 + 渲染后的完整 prompt)`，前 16 位存在 `_input_hash`。
每次跑之前先查 `.state.json`：

```
状态是 ok 且 input_hash 一致  → 跳过（不调模型，不计费）
input_hash 不一致（改了提示词）→ 重跑（因为输入变了，旧结果作废）
状态是 error                  → 重跑
```

所以：**断网、Ctrl+C、改了一部分提示词，重跑都只补该补的**。
`--fail-after` 就是用来证明这一点的（见 `docs/phases/m3.md` 的证据）。

## 结构

```
pipeline/
├─ __main__.py     CLI（argparse）
├─ config.py       llm.env / export-map.yaml / cases.yaml 的加载
├─ templates.py    从 prompts/*.md 抽骨架与品类分支，做变量替换
├─ llm.py          OpenAI 兼容调用：限流 + 指数退避 + token 计费
├─ runner.py       并发编排、签名、状态、续跑
├─ writer.py       Excel 输出
├─ export-map.yaml 后台列名 → 内部字段
├─ cases.yaml      06/07/08 的样例对话（与品类无关）
└─ requirements.txt
```

## 两个坑，别再踩

1. **`deepseek-flash` 默认开思考模式**。不关的话 `max_tokens` 全花在 reasoning 上，正文被截断成空串，
   而 `usage` 照常计费 —— 第一批跑出来 2 条"成功但正文为空"就是这么来的。
   现在配置里写死 `LLM_REASONING_EFFORT=none`，并且**空正文按失败重试**，不再当成功写表。
2. **`06/07/08` 不是款级输入**，靠 `cases.yaml` 的样例驱动。样例必须与品类无关 ——
   曾经放"毛衣起球"，配到西装外套款上，模型当场编出一个"KA-2601 羊毛毛衣"。

## 已知限制

- 06/07/08 的样例对话只用于**验证链路与合规**，不是评测集；主评测是 `eval` 的 40 款 × 3 场景。
- 没有 GUI（`Streamlit` 壳是可选项，见 `docs/plan.md` §3.9）。
- 没有失败重投队列：单条失败只记 error，下次跑会重试；没有"只重跑失败项"的开关（直接重跑整批即可，已完成的会跳过）。
- 输入表必须是 CSV；Excel 输入等 M4 需要时再加。
