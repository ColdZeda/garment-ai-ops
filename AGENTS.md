# AGENTS.md — garment-ai-ops

> 进这个仓库干活前读这一份。它是**索引 + 铁律**，不写过程记录。
> 计划在 `docs/plan.md`；进度在 `STATUS.md`；中途接续在 `docs/handoff.md`；阶段记录在 `docs/phases/`。

## 这是什么

服装电商 AI 运营产线：自建商品库 → 批量生成文案 → 量化效果 → 客服知识库 → 复盘与 SOP。
8 个子项目，一个仓库。**不是**平台、不是中台、不是 Agent 框架。

## 开工顺序

1. 本文件
2. `STATUS.md` —— 现在在哪、下一步第一条命令、卡什么
3. `docs/handoff.md` —— 上一轮停在哪，含未验证项
4. 本阶段对应的 `docs/phases/mN.md`
5. 要动手的那一块，再看 `docs/plan.md` 的对应章节

**读取预算**：不读历史阶段文件，不一次读完整套文档。`docs/phases/` 全部加起来会超过 100 KB，全读会挤掉干活的上下文。

## 铁律

1. **不排期**。计划只给依赖顺序与完成判据，不写日期、不写"第 X 天"。
2. **不虚构完成度**。没跑通不说跑通；一半就说一半；数字必须能从原始表复算。
3. **一个 git 仓库**：本目录。子项目是目录，不是子仓库、不是子模块。
4. **`assets\` 与 `archive\` 在仓库外**：前者是图片、台账与**模型权重**（`assets\models\`，来源与维度见 `cs-kb/MODELS.md`），后者是只读冻结件。都不进 git，也不需要写进 `.gitignore`。
5. **`..\archive\` 只读**：冻结件永不修改、永不删除（Windows 上已设只读属性，别去取消）。
6. **`grounded-qa` 是作者自己的另一个项目**：**只借镜像**（自带 compose、独立库与卷，不碰它的 `gq-*` 容器 / `gq-pgdata` 卷 / compose 文件）。允许**只读**它的 `app/rag/providers.py`（模型客户端协议）与启动/灌库文档 —— M6b 的 rerank 协议就是照那里写的。其它工作区外的项目一律不读。
7. **密钥**：放**工作区根**的 `llm.env`（`repo\` 之外，天然不进 git），不进仓库、不进聊天、不进文档。仓库里只有 `.env.example`。打包或分享整个工作区前先删掉它。
8. **许可**：**PolyForm Noncommercial 1.0.0**（源码可见，禁止商用；不是 OSI 开源许可），`LICENSE.md` + `NOTICE` 齐备，见 D-012。不把第三方代码拷进本仓库。
9. **数据声明**：所有商品数据为自建样例，不是任何真实商家数据；`README.md` 与 `catalog/DATA-CARD.md` 必须写明。
10. **单次写入的单文件内容不超过 65 KB**：超了会被截断、写不全；长文件分批写或交给脚本生成。
11. **每个阶段做完就停下**，把出口条件逐条对照给用户看，等确认再进下一个。

## 环境事实

- **系统本机跑，不部署**；只有**展示页**发布在 GitHub Pages（`https://coldzeda.github.io/garment-ai-ops/`，由 `.github/workflows/pages.yml` 把 `portfolio/` 拷过去，不做构建）。
- 端口：`cs-kb` api **8081**（8080 已被占用）、**客服知识库工作台 8501**（一个应用三页：查询台 / 纠错审批 / 知识库管理；进程里有数据库密码，**必须带 `--server.address 127.0.0.1` 启动**，否则会绑到所有网卡）、本地向量服务 **8088**、本地精排服务 **8089**。
- 本机模型在 `..\assets\models\`（`bge-m3` / `bge-reranker-v2-m3`），Python 环境 `..\.venv-embed\`；都**不进 git**，重建见 `cs-kb/MODELS.md`。
- 服务器 `120.24.67.82` 本阶段**完全不用**：不登录、不动容器。
- 出图原图与台账在仓库外：`..\assets\images\`、`..\assets\image-log.xlsx`。
- Windows / PowerShell 5.1：`Get-Content` 默认按 ANSI 解码，中文会显示成乱码；要读文本用 `-Encoding UTF8`，或直接用编辑器读。

## 文档索引

| 文件 | 作用 | 何时变 |
|---|---|---|
| `docs/plan.md` | 唯一施工基线：做什么、什么顺序、什么门槛 | 阶段边界、设计变更 |
| `docs/plan-changes.md` | 对 plan 的修订记录，每条"之前/现在"；**冻结之后才有条目** | 每次改 plan |
| `docs/phases/mN.md` | 单阶段记录 + 证据块；做完封口 | 阶段内 |
| `docs/handoff.md` | 中途停下时的接续点：改了哪些文件、下一步第一条命令、未验证项 | 每次停下 |
| `docs/candidates.md` | 候选池：不在范围内但值得记一笔。**不是待办** | 用户说加才加 |
| `STATUS.md` | 10 秒指针，滚动覆盖、不追加历史 | 每轮 |
| `TOOLS.md` | 工具选型对比，每项必须带实测数字 | 测完一项改一项 |

## 代码地图（目录级）

```
repo/
├─ docs/          计划、修订、阶段记录、接续点、候选池
├─ catalog/       商品资产包：30 款 SPU、450 SKU、尺码表、FAQ、政策、DATA-CARD、出图提示词
├─ prompts/       3 场景版本化提示词（标题/五点/详情）+ 变量表 + 负面清单 + CHANGELOG
├─ pipeline/      文案批量产线：CLI、export-map、并发与重试、成本记录
├─ eval/          评测集（40 款 × 3 场景）、盲评打分表、指标脚本、报告
├─ cs-kb/         客服辅助知识库：deploy（compose/env/bootstrap）、serve（本地向量 8088 + **rerank 8089**，后者按 DashScope 形状写）、evals（30 题）、tools（ingest 灌库）、kblib（三页共用库）、app.py（**唯一入口 + 本机闸门 + 三页导航**）、page_query（查询台）、page_feedback（**纠错审批**）、page_admin（**知识库管理，能删**）、REPORT / MODELS
├─ review/        周报与机会点矩阵：gen_mock.py（模拟数据，唯一允许编数字的地方）、aggregate.py（数字账）、data/、两份 md
├─ sop/           三份 SOP + README（常见报错总表、真人验证记录表）+ img/（带红框的截图），给不写代码的人看
├─ 一键工具/      三个双击就能跑的 .bat（生成文案 / 起工作台 / 更新知识库），SOP 的操作入口
└─ portfolio/     项目展示页：index.html（单文件零依赖、窄屏自适应）+ img/（4 张压缩 WebP）+ mkimg.py
```

> 只写到目录级。过期的地图比没有更糟 —— 结构变了先改这里，再开工。

## 不写什么

- **不写过程流水账**。做过什么、怎么一步步做的，进 `docs/phases/` 或 `docs/handoff.md`，不进本文件。
- **不写求职与招聘语境**。这是项目，不是应聘材料。
- **不写还没确认的决定**。未定项一律留在 `docs/plan.md` §7。
