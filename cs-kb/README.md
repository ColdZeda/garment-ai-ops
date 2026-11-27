# cs-kb — 客服辅助知识库

**定位：给客服用的内部辅助工具**（D-009）。不是对买家的客服机器人，不是 agent。
客服遇到不会答的问题，来查它、拿依据、自己回客户。

**不写问答引擎**：只借 `grounded-qa` 的镜像，自带一套 compose（D-003 / D-007）。

## 两个页面，别搞混

| 页面 | 文件 | 端口 | 给谁 | 能不能改数据 |
|---|---|---|---|---|
| **客服查询台** | `app.py` | **8501** | 客服 | ❌ 只读 |
| **知识库管理** | `admin.py` | **8502** | 运维 / 技术 | ✅ **能删，删了不能撤销** |

两个是**分开的文件、分开的进程**，不是多页应用。理由：管理页手里有数据库密码，
不该和日常用的查询台跑在同一个进程里；需要改语料时才把它拉起来。

```powershell
# 查询台（客服日常用）
.\.venv-embed\Scripts\streamlit.exe run repo\cs-kb\app.py --server.port 8501 --server.address 127.0.0.1

# 管理页（改语料时才开）——【--server.address 不能省】
.\.venv-embed\Scripts\streamlit.exe run repo\cs-kb\admin.py --server.port 8502 --server.address 127.0.0.1
```

**`--server.address` 省了会怎样**：Streamlit 会绑到所有网卡。实测不写这个参数时它自己报
`Network URL: http://192.168.31.54:8503`、`External URL: http://18.181.11.199:8503`。
管理页里有闸门（见下），但端口照样在监听 —— **所以两处都要写**。

## 文件

| 路径 | 是什么 |
|---|---|
| `REPORT.md` | **评测报告**：30 题结果、阈值怎么标的、边界在哪 |
| `MODELS.md` | 两个本地模型的来源 / 维度 / 许可 / 重建命令 |
| `app.py` | **客服查询台**：答案与引用原文并排、一键复制、纠错标记、拒答给可操作提示 |
| `admin.py` | **知识库管理页**：文档清单 + 上传 + 删除（两步确认）+ 总块数 |
| `kblib.py` | 两个页面共用：读配置、登录、调 API、连库、解析引用、Markdown 摊平 |
| `flags.csv` | 「这条不对」的记录，**运行时数据，不进 git**（`.gitignore` 挡着） |
| `deploy/docker-compose.yml` | `garment-kb` 项目：api 8081 / pg 55433 / redis 56380 |
| `deploy/kb.env` | 非密钥配置（阈值、切分、限流都在这里；密钥在仓库外 `llm.env`） |
| `deploy/bootstrap.py` | 建租户 + 管理员，**替代他的 `app.db.seed`** |
| `serve/embed_server.py` | 本地 bge-m3 包成 OpenAI 兼容 `/v1/embeddings` |
| `tools/ingest.py` | 命令行灌库（自动登录 + 上传 + 等 ready），脚本用 |
| `evals/eval-30.csv` | 30 题：20 条可答 + 10 条语料里没有的 |
| `evals/run_eval.py` | 跑评测，出 `results-30.csv` |

## 一句话现状

52 块语料（FAQ 41 + 政策 11）、1024 维、阈值 0.60；30 题 **27/30**（可答 20/20、不可答 7/10）。
细节与边界见 `REPORT.md` —— **不要引这里的数字汇报，引 REPORT**。
复跑可能显示 26/30，那是判据怕同义改写，不是退化（`sop/kb-maintenance.md` §5）。

## 三条设计决定（改之前先读）

**1. 拒答是正确行为，不是缺陷。** 阈值 0.60 是按我们自己的语料与模型扫出来的，
**不许为了把拒答率做好看而调低**。查询台会把拒答翻译成对客服有用的话
（"知识库里没有这条依据，建议转人工确认"），而不是对买家说的"抱歉无法回答"。

**2. 不做闲聊兜底。** "你好""在吗"这类不处理。这是明确决定，不要以后又加回来。

**3. 管理页三条硬约束：**
- **只监听 `127.0.0.1`**。页面启动时检查 `server.address`，不是回环地址就直接拒绝服务
  （提示里给正确的启动命令）。实测 `server.address=None` 时确实拒绝。
- **删除没有撤销**。选择文档后先跑一次**只读查询**，把「删几份文档 / 连带删几块 / 删完总块数」
  显示出来，再点第一步，再点最后的「确认删除」，中间可以取消。
- **绕过 API 改库会不会读到旧缓存 —— 已实测：不会。** 见下。

## 改库后要不要重启？—— 实测：不用

用一份带独特关键词的临时文档做过对照（`docs/phases/m8b.md` 有全过程）：

| 步骤 | 结果 |
|---|---|
| 灌入后提问 | `refused=False`、置信度 0.748、引用里命中临时文档 |
| **直连数据库删掉它**（就是管理页做的事） | `DELETE` 影响 1 行，总块数 54 → 52 |
| 同一个问题再问，**不重启任何服务** | `refused=True`、置信度 0.419、引用里再无该文档 |

**结论：没有缓存，直连改库立即生效。** 管理页那句"下次查询就读不到它了"是有实测支撑的。

## 两个操作上的坑

**1. 改 `kblib.py` 必须重启页面。** Streamlit 每次只重新执行 `app.py` / `admin.py`，
已经在 `sys.modules` 里的 `kblib` 不会重新导入。改了它不重启，页面会报
`AttributeError: module 'kblib' has no attribute …`（这一条是踩出来的，不是推的）。
只改 `app.py` / `admin.py` 不用重启，下一次交互就会生效。

**2. 同名文件改了再灌 = 新旧两版并存。** API 按 `content_hash` 去重：
内容一样 → 返回原文档、块数不变；内容改了 → **当成新文档加进去，旧的块不会被替换**。
实测 3 份文档 / 54 块 → 4 份 / 57 块。所以**改语料一律"先删旧、再灌新"**，
管理页的总块数会把这个错直接暴露出来（比基线 52 多就会报警）。

## 起停

```powershell
.\.venv-embed\Scripts\python.exe repo\cs-kb\serve\embed_server.py --port 8088   # 向量服务
cd repo\cs-kb\deploy; docker compose up -d                                       # 服务栈
.\.venv-embed\Scripts\streamlit.exe run repo\cs-kb\app.py --server.port 8501 --server.address 127.0.0.1
```

停止用 `docker compose stop`；**`down` 永远不加 `-v`**，那会删掉 `gk_pgdata`。

管理页依赖 `psycopg2-binary`（装在 `..\.venv-embed\` 里，**不在仓库**）。
重建环境时记得补：`.\.venv-embed\Scripts\python.exe -m pip install psycopg2-binary`。

## 不做什么

- 不改 `grounded-qa` 一行代码，不碰它的 `gq-*` 容器、`gq-pgdata` / `gq-uploads` 卷
- 不做飞书/企微机器人（记在 `docs/candidates.md`）
- 不做买家侧机器人、不做闲聊兜底、不做多轮对话、页面不做登录
- 不部署，只本机
