# cs-kb — 客服知识库

把 `catalog` 的 FAQ 与政策变成能查、能答、**能说清依据**的客服知识库。
**不写问答引擎**：只借 `grounded-qa` 的镜像，自带一套 compose（D-003 / D-007）。

## 文件

| 路径 | 是什么 |
|---|---|
| `REPORT.md` | **评测报告**：30 题结果、阈值怎么标的、边界在哪 |
| `MODELS.md` | 两个本地模型的来源 / 维度 / 许可 / 重建命令 |
| `app.py` | 演示页（Streamlit）：输入框 → 答案 → 引用来源 |
| `deploy/docker-compose.yml` | `garment-kb` 项目：api 8081 / pg 55433 / redis 56380 |
| `deploy/kb.env` | 非密钥配置（阈值、切分、限流都在这里；密钥在仓库外 `llm.env`） |
| `deploy/bootstrap.py` | 建租户 + 管理员，**替代他的 `app.db.seed`**（他的 seed 会灌家具订单并整批回滚） |
| `serve/embed_server.py` | 本地 bge-m3 包成 OpenAI 兼容 `/v1/embeddings` |
| `evals/eval-30.csv` | 30 题：20 条可答 + 10 条语料里没有的 |
| `evals/run_eval.py` | 跑评测，出 `results-30.csv` |

## 一句话现状

52 块语料（FAQ 41 + 政策 11）、1024 维、阈值 0.60；30 题 **27/30**（可答 20/20、不可答 7/10）。
细节与边界见 `REPORT.md` —— **不要引这里的数字汇报，引 REPORT**。

## 起停

```powershell
.\.venv-embed\Scripts\python.exe repo\cs-kb\serve\embed_server.py --port 8088   # 向量服务
cd repo\cs-kb\deploy; docker compose up -d                                       # 服务栈
.\.venv-embed\Scripts\streamlit.exe run repo\cs-kb\app.py --server.port 8501     # 演示页
```

停止用 `docker compose stop`；**`down` 永远不加 `-v`**，那会删掉 `gk_pgdata`。

## 不做什么

- 不改 `grounded-qa` 一行代码，不碰它的 `gq-*` 容器、`gq-pgdata` / `gq-uploads` 卷
- 不做飞书/企微机器人（记在 `docs/candidates.md`）
- 不部署，只本机演示
