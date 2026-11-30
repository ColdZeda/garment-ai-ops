# handoff — 接续点

> 接手第一步：读 `../AGENTS.md` → `../STATUS.md` → 本文件。
> 本文件只记"这一轮停在哪"，**滚动覆盖**；详细过程进 `phases/mN.md`。

## 当前状态（2026-11-30，**项目已收尾**）

- **M0–M9 + M6b 全部封口**，八个子项目交付完毕。`docs/plan-changes.md` 到 **D-014**。
- **M6b（最后补的一次）**：本地精排真接上，30 题 27/30 → **29/30**。见 `docs/phases/m6b.md`。
  **两个模型服务都要在跑**（8088 向量 / 8089 精排）；8089 掉了引擎会**静默降级**回余弦。
- **两个远端同步**：GitHub + Gitee（推送前先 `git log -1` 看当前提交，别照抄文档里的旧号）。
- **展示页已上线**：<https://coldzeda.github.io/garment-ai-ops/>
  （`.github/workflows/pages.yml` 把 `portfolio/` 拷到 Pages，不做构建；
  首次失败的原因见 D 段的 `enablement: true`）
- **四个东西在跑**：8088 向量 / **8089 精排** / 8081 api / **8501 工作台**（一个应用三页）。
  重启就双击 `一键工具\02-启动客服工作台.bat`，它会把 8088 和 8089 都点上。

## 收尾这一轮做了什么

1. **展示页重做**：首屏一张 CSS 画的流程图 + 六个小节；数字只留 3 个，其余收进 `<details>`；
   补了「向量化和重排跑在本机」和「给不写代码的人（双击脚本）」两块；
   删掉了「4 GB 显卡够用」这类只有写代码的人才关心的细节 —— 这页是给外人看的。
2. **三份 SOP 全部重写成双击版**：`一键工具/` 三个 `.bat` + `sop/img/` 5 张带红框的截图，
   `sop/mkimg.py` 可重生成；主流程里没有一行命令，命令原文进文末附录。
3. **许可换成 PolyForm Noncommercial 1.0.0**（禁止商用），`LICENSE` → `LICENSE.md`。
4. **仓库首页 README 重写** —— 原来还停在「M0 骨架，还没有可运行代码」。
5. **真人验证推迟**（D-013）→ `docs/candidates.md`「验收」，M8 不再被它卡住。

## 该验的地方（都验过，留证）

| 项 | 结果 |
|---|---|
| 线上展示页 | HTTP 200，标题对，4 张图全 200，内容是当日最新 |
| 手机 390px | `scrollWidth = 390`（无横向溢出），页面高 8524px |
| 产线全量 | 90 条 / 0 失败 / 0.223 元；两次计时 27.8 s 与 52.8 s |
| 客服 30 题 | **29/30**（可答 20/20、不可答 9/10）—— M6b 开精排后 |
| 精排真在调 | `rerank_server.py` 日志 70 次调用，每次检索一条 |
| 一键脚本 | `02-…bat` 真双击跑过，8501 起得来（此前的相对路径 bug 已修） |
| 知识库 | 4 份 / 90 块；阈值 rerank **0.20** / 余弦 0.60（降级用） |
## 之前做完（D-011 语料扩容）

- **语料从 2 份补到 4 份 / 52 → 90 块**：新增 `corpus/build.py`，从
  `catalog/size-chart.csv` 生成 `kb-size-chart.md`（7 块）、从 `spu.csv` 生成 `kb-products.md`（31 块）
- **复跑 30 题：仍是 27/30**（那是余弦时代；M6b 开精排后是 29/30），可答 conf 区间当时不变（0.638–0.867）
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
知识库     4 份 / 90 块（faq 41 + policy 11 + 尺码表 7 + 商品 31）；回归 **29/30**（M6b 开精排后，原 27/30）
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

## 未决 / 可以不做的事

**没有必须做的了。** 下面四件都在 `docs/candidates.md` 或 `plan.md` §7，谁要做先改计划。

1. **历史里还压着 42.8 MB 商品原图。** `catalog/image-test/` 下 20 张 PNG 在早期两个提交
   （`d931083`、`116f078`）里进过 git，工作树后来移走了，历史里还在 —— 所以 `.git` 有 43 MB。
   已经推上去了，但**只要没人 clone 过，仍可 `--force` 改写剔掉**（提交号会全变，
   `docs/phases/m0.md:31` 引用的那个 SHA 要跟着改）。不清也不影响使用。
2. ~~要不要开 rerank~~ **已做（M6b）**：#23 #26 修好，29/30。剩下 #30 要改判定逻辑，不是阈值。
3. **第二路可比模型**（`TOOLS.md` §1 仍只有一路）；真人盲评校准。
4. **SOP 真人验证**（D-013 推迟）、**展示页自建服务器托管**（候选池「交付形态」）。

## 已拍板、且已落地

- **cs-kb 是给客服用的内部辅助工具**，不是买家侧机器人、不是 agent；不做闲聊兜底（D-009）
- **拒答是正确行为**，不许为了数字好看动阈值。**两把尺子**：rerank 0.20 / 余弦 0.60，见 M6b
- **提示词只剩 3 场景**（标题/五点/详情）；客服依据来自知识库实时检索，不来自写死的话术
- **M8 真人验证推迟进候选池**（D-013），三份 SOP 的记录表**不许代填**
- 复用方式 = 自带 compose 只借镜像（D-003 / D-007）；模型放 `assets\models\`（D-008）
- 知识库改语料一律**先删旧、再灌新**（不删就新旧并存）；删除走管理页两步确认
- 矩阵优先级用乘积不用加权求和；模拟数据三条硬规矩（固定 seed、参数写死、每行标模拟）
- **许可 = PolyForm Noncommercial 1.0.0**（禁止商用，不是 OSI 开源许可），`LICENSE.md`（D-012）
- **cs-kb 是给客服用的内部辅助工具**，不是买家侧机器人、不是 agent；不做闲聊兜底（D-009）
- **拒答是正确行为**，不许为了数字好看动阈值。**两把尺子**：rerank 0.20 / 余弦 0.60，见 M6b
- **提示词只剩 3 场景**（标题/五点/详情）；客服依据来自知识库实时检索，不来自写死的话术
- **M8 真人验证推迟到项目收尾一次性做**，三份 SOP 的记录表**不许代填**
- 复用方式 = 自带 compose 只借镜像（D-003 / D-007）；模型放 `assets\models\`（D-008）
- 知识库改语料一律**先删旧、再灌新**（不删就新旧并存）；删除走管理页两步确认
- 矩阵优先级用乘积不用加权求和；模拟数据三条硬规矩（固定 seed、参数写死、每行标模拟）
