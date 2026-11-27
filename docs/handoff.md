# handoff — 中途接续点

> 接手第一步：读 `../AGENTS.md` → `../STATUS.md` → 本文件。
> 本文件只记"这一轮停在哪"，**滚动覆盖**；详细过程进 `phases/mN.md`。

## 当前状态（2026-11-27，M8 文档完成 → 门禁未过）

- 阶段：**M8 三份 SOP 写完，卡在"真人验证"上**（m0–m7 已封口，m8 待验）
- 仓库：本地 git，无远端
- **有三个东西正在本机跑着**（重启电脑就没了，见「怎么重新起来」）

## 刚做完

- `sop/pipeline-sop.md`：六步流程 + 11 行报错表 + 「什么时候不该用」5 条，输出全是实测原文
- `sop/kb-maintenance.md`：加 FAQ / 改政策 / 回归怎么读 / 灌错了怎么删
- `sop/ai-redlines.md`：三条红线 + 10 项复核清单（只看 4 列）+ 3 条真实案例
- `sop/README.md`：分工、模板、**常见报错总表**（四类）、**真人验证记录表**
- `cs-kb/tools/ingest.py`：灌库脚本（自动登录 + 上传 + 轮询 ready），非技术人员的唯一入口
- `docs/phases/m8.md`

## 这一轮实测出来的三件事（都影响操作，别忘）

**1. 回归会抖，27/30 自带 ±1 噪声。**
复跑同一语料同一批题 → 26/30。差的是 #18「下单时能指定快递公司吗」：
`confidence` 一模一样 0.6381，只是回答从「**不支持**在下单指定快递」改写成
「不能在下单时直接指定快递公司。[1]」——意思一样，但判据是关键词命中。
**不是知识库退化。** 复跑结果存在 `.scratch/results-30.rerun.csv`；
`cs-kb/evals/results-30.csv` 已还原成封口时的 27/30。

**2. 知识库只有"加"没有"删"，也没有"替换"。**
`/api/v1/documents` 只有 GET / POST。同名文件内容一变 → 当成新文档加进去，旧块不替换
（实测 3 份→4 份、54 块→57 块）。所以改语料的正确顺序是**先删旧、再灌新**。
删只能动数据库，已验证 `ON DELETE CASCADE` 无残留（`DELETE 2` 后回到 2 份 / 52 块）。

**3. `--fail-after` 要配 `--workers 1` 才触发。**
4 个并发时三个任务同时通过计数检查，一次都不中断。

## 实测数字（别记错）

```
产线       2 款 1 场景 = 0.002768 元 / 1.1 秒；重跑本次调用 0、跳过 2、花费 0
中断恢复   中断后本次调用 2、跳过 1、成功 3、0.002656 元
知识库     52 块 = faq 41 + policy 11；2 份文档
回归       30 题约 2 分钟、约 3 分钱；基线 27/30（可答 20/20 + 不可答 7/10）
```

## 复算 / 重跑命令

```powershell
cd E:\projects\garment-ai-ops\repo
E:\c\conda3\python.exe -m pipeline run --limit 1 --scenes title --dry-run   # 不花钱
E:\c\conda3\python.exe review\aggregate.py                                 # M7 全部数字
E:\c\conda3\python.exe repo\cs-kb\tools\ingest.py --list                   # 库里有几份
docker exec gk-postgres psql -U garment -d garment_qa -t -c "SELECT count(*) FROM chunks;"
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
# 4) 回归
E:\c\conda3\python.exe repo\cs-kb\evals\run_eval.py
```

停止：`docker compose stop`；**`down` 永远不加 `-v`**（会删 `gk_pgdata`，52 块语料就没了）。

## 未决事项（要问用户）

1. **M8 门禁怎么办**：找人照 SOP 做一次（半小时）→ 可封口；或接受记为"未验证真人"往下走
2. **M7 是否确认封口**
3. **要不要开 rerank**：得写协议转换层；开了能修掉 #23 / #26 两条真漏拒
4. **04–08 五个提示词场景**要不要同步 v2 硬约束（未评）
5. 第二路可比模型（`TOOLS.md` §1）；真人盲评校准

## 已拍板、且已落地

- 复用方式 = 自带 compose 只借镜像（D-003 / D-007）；模型放 `assets\models\`（D-008）
- **不抄它的默认值**：阈值、切分、限流全部按我们自己的语料/模型重定
- 他的 `app.db.seed` 不用（会灌家具订单并整批回滚），租户与管理员自建
- 评审 = 2 个模型代理；A/B 判定线 = 机器判据 a–e；五点 `依据` 拆成独立列
- 产线纯文本进，不喂图片
- **矩阵优先级用乘积不用加权求和**；风险不参与排序，只管"要不要先设护栏"
- **模拟数据三条硬规矩**：固定 seed、参数写死在脚本顶部、每行带 `模拟=是`
- **改知识库语料一律"先删旧、再灌新"**（不删就新旧并存）
- **真人验证不许自己填**：写 SOP 的人不能当那个"真人"
