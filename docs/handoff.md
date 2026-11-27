# handoff — 中途接续点

> 接手第一步：读 `../AGENTS.md` → `../STATUS.md` → 本文件。
> 本文件只记"这一轮停在哪"，**滚动覆盖**；详细过程进 `phases/mN.md`。

## 当前状态（2026-11-27，M7 已交付 → 等确认封口）

- 阶段：**M7 交付完毕，未封口**（m0–m6 已封口）；下一步 M8 三份 SOP，等用户确认
- 仓库：本地 git，无远端
- **有三个东西正在本机跑着**（重启电脑就没了，见「怎么重新起来」）

## 刚做完

- `review/weekly-review.md`：周报四节（动销/滞销、退货原因、咨询 TOP10、断码）
- `review/opportunity-matrix.md`：五环节矩阵 + 逐条依据 + 敏感性 + **假设 vs 实际**（5 条，3 条不成立）
- `review/README.md`：五维定义与打分锚 + **14 个模拟参数** + 周报模板 + 已知局限
- `review/gen_mock.py`：模拟数据生成器，`seed = 20261127`
- `review/aggregate.py`：**数字账**，一次打印两份文档的全部数字，逐表标【实测】/【模拟】
- `review/data/`：`mock-sales.csv`（450 行）、`mock-returns.csv`（144 行）、`mock-cs.csv`（12 行）
- `docs/phases/m7.md`

## 实测数字（别记错）

```
文案终判   直接用 108 / 小改 10 / 不可用 2 → 采纳 98.3%、直接可用 90.0%
缺陷       抽检 30 条翻出 12 条，机器覆盖 10，漏判 85 / 117 / 34
断码       45/450 = 10.0%；S 20/90=22.2%、XXL 20/90=22.2%、XL 5/90=5.6%、M/L 全 0
禁用词     抗菌 17/30=56.7%、免烫 15/30=50%、防水 6、永久抗皱 4；30/30 款至少一个
干洗款     8 款，占销量 28.0%
客服       可答 20/20、不可答 7/10 = 27/30；conf 可答 0.638–0.867、不可答 0.454–0.774
矩阵       乘积 文案 20 / 尺码 20 / 政策 15 / 色差 8 / 滞销 4
```

模拟（`seed 20261127`，**不是真数据**）：10,158 件 / 7,814 单 / GMV 426.2 万（吊牌价口径）/
客单价 545 / 动销 86.2% / 退货率 15.8% / 咨询 1,010 次 / 滞销 7 款占库存 33.8%。

## 复算命令

```powershell
cd E:\projects\garment-ai-ops\repo
E:\c\conda3\python.exe review\gen_mock.py     # 重生成三张表（逐字节相同）
E:\c\conda3\python.exe review\aggregate.py    # 打印全部数字
```

## 怎么重新起来（重启后按顺序，M8 不需要，M9 录屏要用）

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

## 未决事项（要问用户）

1. **M7 是否确认封口**
2. **下一步做什么**：M8 三份 SOP（推荐，M7 结论已是它的输入）/ M9 展示页
3. **要不要开 rerank**：本地 bge-reranker 已就绪，但客户端要百炼原生协议，得写转换层；
   开了能修掉 #23 / #26 两条真漏拒
4. **04–08 五个提示词场景**要不要同步 v2 的硬约束（本次未评）
5. 第二路可比模型（`TOOLS.md` §1）；真人盲评校准

## 已拍板、且已落地

- 复用方式 = 自带 compose 只借镜像（D-003 / D-007）；模型放 `assets\models\`（D-008）
- **不抄它的默认值**：阈值、切分、限流全部按我们自己的语料/模型重定
- 他的 `app.db.seed` 不用（会灌家具订单并整批回滚），租户与管理员自建
- 评审 = 2 个模型代理；A/B 判定线 = 机器判据 a–e；五点 `依据` 拆成独立列
- 产线纯文本进，不喂图片
- **矩阵优先级用乘积不用加权求和**；风险不参与排序，只管"要不要先设护栏"
- **模拟数据三条硬规矩**：固定 seed、参数写死在脚本顶部、每行带 `模拟=是`
