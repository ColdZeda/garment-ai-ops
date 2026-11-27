# handoff — 中途接续点

> 接手第一步：读 `../AGENTS.md` → `../STATUS.md` → 本文件。
> 本文件只记"这一轮停在哪"，**滚动覆盖**；详细过程进 `phases/mN.md`。
>
> **compact / 新会话回来后**：下面这些**已经定了，别再问、别重做** ——
> 展示页按 A 口径（不写求职语境）、语料基线 **90 块 / 4 份**、提示词 **3 场景**、
> 工作台是**一个应用三页**（不是两个端口）、`ANSWER_MIN_SCORE=0.60` 不许动。
> 待用户定的只有三件：**M9 封口 / 远程仓库 / 部署**；真人验证排在最后一次性做。

## 当前状态（2026-11-28，M9 已交付 → 待确认封口）

- 阶段：**M9 已交付、待确认封口**（静态展示页写完并验过）；**M8 文档完成 / 门禁待验**（真人验证按 D-009 推迟到项目收尾）
- 仓库：本地 git，无远端
- **三个东西正在跑**：8088 向量服务 / 8081 api / **8501 客服知识库工作台**（三页）

## 刚做完（M9 展示页）

- `portfolio/index.html`：**单文件零依赖**，面向非技术读者，按 A 口径（不写求职语境）
- 5 张压缩 WebP 合计 263 KB（每张 < 200 KB），`portfolio/mkimg.py` 可重跑
- 验收：塞进 390px iframe 量 `scrollWidth` = **390（无横向溢出）**，5 图 `naturalWidth` 全 > 0
- **自纠一处**：页面原写"90 条 / 20 秒"是按限流下限推的，实跑后改成 **53 秒 / 0.223 元 / 0 失败**
- 表格没按 §3.8 做截图，改成 HTML `<table>`（窄屏自动变卡片），理由见 `portfolio/README.md`

## 之前做完（D-011 语料扩容）

- **语料从 2 份补到 4 份 / 52 → 90 块**：新增 `corpus/build.py`，从
  `catalog/size-chart.csv` 生成 `kb-size-chart.md`（7 块）、从 `spu.csv` 生成 `kb-products.md`（31 块）
- **复跑 30 题：仍是 27/30**，可答 conf 区间不变（0.638–0.867），只有 #28 置信度 +0.039
- 管理页基线改 90；`cs-kb/REPORT.md` 追加 §七 记这次复跑

## 之前做完（M8b：定位修正 + 删场景 + 三页 + 纠错闭环）

- `docs/plan-changes.md` 新增 **D-009 / D-010**；`plan.md` 改了 6 处；改前快照存
  `..\archive\plan-20261128-0105.md`（只读）
- **删了 04–08 五个提示词**（+ `pipeline/cases.yaml`），场景从 8 收到 **3**：
  `config.SCENES` 三项，`load_cases()` 加"文件不在就返回 `{}`"的容错（没动对话分支机制）
- `cs-kb/app.py` 改成**唯一入口**（页配置 + 本机闸门 + 三页导航）；
  `page_query.py` 查询台 / `page_feedback.py` 纠错审批 / `page_admin.py` 知识库管理
- **一个应用三页**（D-010，原来是两个端口 8501/8502）：纠错从"只记 CSV"升级成
  "提交 → 审批 → 采纳/忽略 → 下载 FAQ 草稿"闭环
- `cs-kb/kblib.py` **新增**共用库；`..\.venv-embed\` 装了 `psycopg2-binary 2.9.13`（**不进 git**）

## 这一轮实测出来的四件事（别忘）

**1. 绕过 API 直连改库，没有缓存，立即生效。**
灌一份带「蓝鲸」关键词的临时文档 → 提问命中（conf 0.748）→ 直连 `DELETE`（54→52 块）→
**不重启任何服务**再问 → `refused=True`、conf 0.419、引用里再无该文档。

**2. 不写 `--server.address` 会把端口开到所有网卡。**
实测 Streamlit 自己报 `Network URL: http://192.168.31.54:8503`、`External URL: http://18.181.11.199:8503`。
应用入口有闸门（`server.address` 不是回环就拒绝服务，实测有效），但**端口照样在监听**，
所以启动命令里那个参数**不能省**。

**3. 改 `kblib.py` 必须重启页面。**
Streamlit 只重跑 `app.py` / `page_*.py`，`sys.modules` 里的 `kblib` 不会重导入。
踩过一次：`AttributeError: module 'kblib' has no attribute 'plain_text'`。

**4. 复制纯文本要连 Markdown 一起摊平。**
只去 `[1]` 不够，`**加粗**` 的星号会跟着粘到千牛里。现在 `plain_text()` 连标题井号、
斜体、行内代码、链接、引用块一起去掉。

## 实测数字（别记错）

```
产线全量   30 款 × 3 场景 = 90 条，53 秒，0.22325 元，0 失败，单条 0.002481 元   ← M9 实测
知识库     4 份 / 90 块（faq 41 + policy 11 + 尺码表 7 + 商品 31）；回归 **27/30**（翻倍后重跑不变）
展示页     390px 视口 scrollWidth = 390（无横向溢出）；5 图合计 263 KB，全部 naturalWidth > 0

以下是 D-011 扩容**之前**的实测，留档别再当现状引用：
产线单批   1 款 × 3 场景 = 3 条，0 失败，0.007942 元，单条 0.002647 元
删文档     预览：文档 1 份 / 连带 41 块 / 52 → 11；点取消后库仍是 2 份 52 块（基线当时是 52）
本机闸门   server.address=None → 页面显示「拒绝服务」，并给出正确启动命令
```

## 复算 / 重跑命令

```powershell
cd E:\projects\garment-ai-ops

# 工作台（三页：查询台 / 纠错审批 / 知识库管理）——地址参数不能省
.\.venv-embed\Scripts\streamlit.exe run repo\cs-kb\app.py --server.port 8501 --server.address 127.0.0.1

# 产线（3 场景）
cd repo; E:\c\conda3\python.exe -m pipeline run --scenes title,bullets,detail --out out.xlsx
```

## 怎么重新起来（重启后按顺序）

```powershell
cd E:\projects\garment-ai-ops
# 1) 向量服务（占 GPU，约 1.1 GB 显存）
.\.venv-embed\Scripts\python.exe repo\cs-kb\serve\embed_server.py --port 8088
# 2) 服务栈
cd repo\cs-kb\deploy; docker compose up -d
# 3) 工作台（一个应用三页，同一端口）
cd E:\projects\garment-ai-ops
.\.venv-embed\Scripts\streamlit.exe run repo\cs-kb\app.py --server.port 8501 --server.address 127.0.0.1
# 4) 回归
E:\c\conda3\python.exe repo\cs-kb\evals\run_eval.py
```

停止：`docker compose stop`；**`down` 永远不加 `-v`**（会删 `gk_pgdata`，90 块语料就没了）。

## 未决事项（要问用户）

1. **M9 是否确认封口**；之后一次性做真人验证，补三份 SOP 的记录表
2. **仓库还没有远程**：本地 git，没建远程仓库、没推过。页面上"源码"那栏因此写的是"待公开"。
   真要推之前，**有一件事必须先定**（2026-11-28 查出来的）：

   **历史里躺着 42.8 MB 的商品图。** `catalog/image-test/` 下 20 张 PNG（单张 2–5 MB）
   在两个早期提交（`d931083`、`116f078`）里进了 git，后来从工作树移走了，但**还留在历史里** ——
   所以工作树只有 2.1 MB，`.git` 却有 43.2 MB。这违反铁律 4（图片归 `assets\`，不进 git）。

   | 选项 | 结果 | 代价 |
   |---|---|---|
   | **照原样推** | 远程仓库 43 MB | 死图永远跟着走；仍违反铁律 4 |
   | **改写历史剔掉 `catalog/image-test/`** | 降到约 1 MB | 所有提交号会变；`docs/phases/m0.md:31` 引用了 `a0cab1c`，得跟着改 |

   **现在改最便宜** —— 还没有远程，没人 clone 过，改历史不伤害任何人。
   改完记得同步那一处文档引用。另外确认过：`llm.env`、模型权重、原图从来没有进过 git。

   （文档里只有 `m0.md` 一处引用提交号，所以改写历史不会让别的文档失效。）
3. **部署**：用户说后续打算放到服务器上，让人输网址就能看。**本轮没做**；
   `AGENTS.md` 与 `plan.md` 现在还写着"本机跑、不部署"，要做得一起改
4. **要不要开 rerank**：得写协议转换层；开了能修掉 #23 / #26 两条真漏拒
5. 第二路可比模型（`TOOLS.md` §1）；真人盲评校准

## 已拍板、且已落地

- **cs-kb 是给客服用的内部辅助工具**，不是买家侧机器人、不是 agent；不做闲聊兜底（D-009）
- **拒答是正确行为**，"不可答 7/10 正确拒答"要保持；不许为了数字好看动 `ANSWER_MIN_SCORE=0.60`
- **提示词只剩 3 场景**（标题/五点/详情）；客服依据来自知识库实时检索，不来自写死的话术
- **M8 真人验证推迟到项目收尾一次性做**，三份 SOP 的记录表**不许代填**
- 复用方式 = 自带 compose 只借镜像（D-003 / D-007）；模型放 `assets\models\`（D-008）
- 知识库改语料一律**先删旧、再灌新**（不删就新旧并存）；删除走管理页两步确认
- 矩阵优先级用乘积不用加权求和；模拟数据三条硬规矩（固定 seed、参数写死、每行标模拟）
