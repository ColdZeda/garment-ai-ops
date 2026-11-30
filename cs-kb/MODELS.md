# MODELS — 本地模型清单

> 客服知识库（`cs-kb`）用两个**本地**模型：一个做向量化，一个做精排。
> **两个都在跑**（精排自 M6b 起接入，之前只开了向量化）。
> 权重放在**仓库外**的 `..\assets\models\`，不进 git；本文件只写怎么重建与实测。

## 用了什么

| 用途 | 模型 | 许可 | 参数 | 维度 | 体积 | 服务 |
|---|---|---|---|---|---|---|
| 向量化 | `BAAI/bge-m3` | **MIT** | 568M | **1024** | 2.2 GB | `serve/embed_server.py` :8088（OpenAI 兼容 `/v1/embeddings`） |
| 精排 | `BAAI/bge-reranker-v2-m3` | **Apache-2.0** | 568M | — | 2.2 GB | `serve/rerank_server.py` :8089（**DashScope 形状**，见下） |

维度必须是 **1024**：`grounded-qa` 的镜像里 `chunks.embedding` 已冻结为 `vector(1024)`，换维度要动它的迁移，等于改别人的项目。

## 精排的协议为什么是 DashScope 形状

rerank **不在 OpenAI 标准里**，各家各写各的。grounded-qa 的 `RerankClient`
（`app/rag/providers.py:450-485`）按阿里云百炼写死：

```
POST {base_url}/services/rerank/text-rerank/text-rerank
{"model": "...", "input": {"query": "...", "documents": [...]},
 "parameters": {"top_n": N, "return_documents": false}}

→ {"output": {"results": [{"index": 原始下标, "relevance_score": 0.93}, ...]}}
```

所以本机这层不改引擎、只把本地模型包成同一个形状。
**`index` 必须是传进来的原始下标，`results` 必须按分数从高到低** ——
引擎按返回顺序重建候选列表，并取 max 当置信度（`pipeline.py:280-298`）。

`RERANK_ENABLED=true` / `RERANK_BASE_URL=http://host.docker.internal:8089` 写在 `deploy/kb.env`。

## 放哪

```
..\assets\models\
├─ bge-m3\                  config + tokenizer + pytorch_model.bin
├─ bge-reranker-v2-m3\      config + tokenizer + model.safetensors
└─ .hf-cache\               下载缓存，可删
```

环境变量（起服务时设）：`HF_HOME=..\assets\models\.hf-cache`、`HF_ENDPOINT=https://hf-mirror.com`、`HF_HUB_OFFLINE=1`（离线加载时不联网）。

## 怎么下

小文件走 `huggingface_hub`，2 GB 级权重走 `curl` 断点续传 —— **hf-mirror 对超大文件会半路断流**，实测两次都停在同一位置，huggingface_hub 的自动重试救不回来。

```powershell
# 权重（可 -C - 续传，断了重跑同一条）
curl.exe -L -C - --retry 20 --retry-all-errors -o "..\assets\models\bge-m3\pytorch_model.bin" `
  "https://hf-mirror.com/BAAI/bge-m3/resolve/main/pytorch_model.bin"

# 小文件
python -c "from huggingface_hub import hf_hub_download as d; print(d('BAAI/bge-m3','tokenizer.json'))"
```

## 起服务

```powershell
# 向量化（8088）
..\.venv-embed\Scripts\python.exe repo\cs-kb\serve\embed_server.py --port 8088
# 精排（8089）
..\.venv-embed\Scripts\python.exe repo\cs-kb\serve\rerank_server.py --port 8089
```

两个都要起，工作台才完整。`一键工具\02-启动客服工作台.bat` 会两个都拉起来（先探端口，已在跑就跳过）。

## 踩过的坑（重建时会再遇到）

1. **`bge-m3` 没有 safetensors**，仓库里只有 `pytorch_model.bin`；按 safetensors 下会 404。
2. **`HF_ENDPOINT` 必须强制覆盖**，用 `setdefault` 会被外部环境顶掉，结果直连 `huggingface.co` 卡死（表现为下载 0 字节、进程不报错）。
3. **torch 要锁 CUDA 版**：`pip install torch==2.6.0+cu124 --find-links https://mirrors.aliyun.com/pytorch-wheels/cu124/`。不锁会装到 `+cpu` 版，GPU 用不上且不报错。
4. **Windows 不支持 HF 符号链接**，缓存会退化成多占一份磁盘，属正常。
5. **精排的 sigmoid 必须显式挂**：`CrossEncoder(..., activation_fn=torch.nn.Sigmoid())`。不挂拿到的是 logit，
   阈值就没有稳定含义（分数会跑到负数和大正数上）。

## 实测（RTX 3050 Ti Laptop，4 GB 显存）

| 项 | 值 |
|---|---|
| bge-m3 加载 | 3.4 s |
| bge-m3 短句吞吐 | 571 条/s（batch=32） |
| bge-m3 单条问句 | 28 ms |
| bge-m3 显存峰值 | 1137 MB |
| bge-reranker 加载 | **6.5 s**（M6b 实测） |
| bge-reranker 8 条短文本 | 69 – 171 ms（暖机后） |
| bge-reranker 一次真实检索（13–14 块 × 约 500 字） | **中位 1.5 s**（p90 2.1 s，最长 3.1 s，70 次调用实测） |
| bge-reranker 显存 | **2166 MB**（fp32） |

**同时常驻约 3.3 GB**（1137 + 2166），4 GB 卡正好放得下，没有余量再放大模型。
精排慢是因为要成对过一遍交叉编码、且块长 500 字左右 —— 这是 rerank 的固有代价，不是没优化。

## 不做什么

- **不随项目分享模型**：工作区打包出去时删掉 `..\assets\models\`，别人按上面命令重建。
- **不微调、不改权重**。
- **不把 embedding 当 rerank 用**：embedding 是双塔（query 与 doc 分别编码、彼此不见面），
  rerank 是交叉编码（把两者拼在一起过一遍）。前者给不出后者那种细粒度排序。
