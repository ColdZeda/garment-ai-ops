# handoff — 中途接续点

> 接手第一步：读 `../AGENTS.md` → `../STATUS.md` → 本文件。
> 本文件只记"这一轮停在哪"，**滚动覆盖**；详细过程进 `phases/mN.md`。

## 当前状态（2026-11-27，M6 已封口 → 待进 M7）

- 阶段：**M6 封口**（m0–m6 全部封口）；下一步 M7 周报与机会点矩阵，等用户确认
- 仓库：本地 git，无远端；工作树干净
- **有三个东西正在本机跑着**（重启电脑就没了，见下面「怎么重新起来」）

## 刚做完

- `assets\models\`：`bge-m3`（MIT）+ `bge-reranker-v2-m3`（Apache-2.0），各 2.2 GB，仓库外
- `..\.venv-embed\`：torch 2.6.0+cu124 + sentence-transformers + streamlit
- `cs-kb/deploy/`：`garment-kb` compose（api 8081 / pg 55433 / redis 56380）+ `kb.env`
- `cs-kb/serve/embed_server.py`：本地 bge-m3 包成 OpenAI 兼容 `/v1/embeddings`
- `cs-kb/evals/`：`eval-30.csv`（20 可答 + 10 不可答）、`run_eval.py`、`results-30.csv`
- `cs-kb/app.py`：Streamlit 演示页，答案下方列引用（FAQ Q21 / 政策 P1）
- `cs-kb/REPORT.md`、`cs-kb/MODELS.md`、`cs-kb/README.md`
- `docs/phases/m6.md`（收尾中）、`plan-changes.md` D-007 / D-008

## 实测数字（别记错）

```
语料      52 块 = faq.md 41 + policy.md 11，1024 维，按标题切、带面包屑
评测      30 题：可答 20/20、不可答 7/10 正确拒答 = 27/30（90%）
阈值      ANSWER_MIN_SCORE=0.60（自己扫出来的；0.65 合计相同但误杀 1 条可答）
漏拒 3 条  #30 快递单号 0.774（内容上其实答对了，只是 flag 没置）
           #23 定制改衣 0.654、#26 货到付款 0.624（真漏）
```

## 怎么重新起来（重启后按顺序）

```powershell
cd E:\projects\garment-ai-ops
# 1) 向量服务（占用 GPU，约 1.1 GB 显存）
.\.venv-embed\Scripts\python.exe repo\cs-kb\serve\embed_server.py --port 8088
# 2) 服务栈
cd repo\cs-kb\deploy; docker compose up -d
# 3) 演示页
cd E:\projects\garment-ai-ops
.\.venv-embed\Scripts\streamlit.exe run repo\cs-kb\app.py --server.port 8501
# 4) 复跑评测
python repo\cs-kb\evals\run_eval.py
```

停止：`docker compose stop`；**`down` 永远不加 `-v`**（会删 `gk_pgdata`，52 块语料就没了）。

## 未决事项（compact 后要记得问用户）

1. **下一步做什么**：M7 周报复盘 / M8 SOP / M9 展示页；M6 封口已确认
2. **要不要开 rerank**：本地 bge-reranker 已就绪，但它的客户端要百炼原生协议，得写转换层；开了能修掉 2 条真漏拒
3. **04–08 五个提示词场景**要不要同步 v2 的硬约束（本次未评）
4. 第二路可比模型（`TOOLS.md` §1）；真人盲评校准

## 已拍板、且已落地

- 复用方式 = 自带 compose 只借镜像（D-003 / D-007）；模型放 `assets\models\`（D-008）
- **不抄它的默认值**：阈值、切分、限流全部按我们自己的语料/模型重定
- 他的 `app.db.seed` 不用（会灌家具订单并整批回滚），租户与管理员自建
- 评审 = 2 个模型代理；A/B 判定线 = 机器判据 a–e；五点 `依据` 拆成独立列
- 产线纯文本进，不喂图片
