# MODELS — 本地模型清单

> 客服知识库（`cs-kb`）用两个**本地**模型做向量化与精排，不依赖外部 embedding 服务。
> 权重放在**仓库外**的 `..\assets\models\`，不进 git；本文件只写怎么重建。

## 用了什么

| 用途 | 模型 | 许可 | 参数 | 维度 | 体积 |
|---|---|---|---|---|---|
| 向量化 | `BAAI/bge-m3` | **MIT** | 568M | **1024** | 2.2 GB |
| 精排 | `BAAI/bge-reranker-v2-m3` | **Apache-2.0** | 568M | — | 2.2 GB |

维度必须是 **1024**：`grounded-qa` 的镜像里 `chunks.embedding` 已冻结为 `vector(1024)`，换维度要动它的迁移，等于改别人的项目。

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

## 踩过的坑（重建时会再遇到）

1. **`bge-m3` 没有 safetensors**，仓库里只有 `pytorch_model.bin`；按 safetensors 下会 404。
2. **`HF_ENDPOINT` 必须强制覆盖**，用 `setdefault` 会被外部环境顶掉，结果直连 `huggingface.co` 卡死（表现为下载 0 字节、进程不报错）。
3. **torch 要锁 CUDA 版**：`pip install torch==2.6.0+cu124 --find-links https://mirrors.aliyun.com/pytorch-wheels/cu124/`。不锁会装到 `+cpu` 版，GPU 用不上且不报错。
4. **Windows 不支持 HF 符号链接**，缓存会退化成多占一份磁盘，属正常。

## 实测（RTX 3050 Ti Laptop，4 GB 显存）

| 项 | 值 |
|---|---|
| bge-m3 加载 | 3.4 s |
| 短句吞吐 | 571 条/s（batch=32） |
| 单条问句 | 28 ms |
| 显存峰值 | 1137 MB |

两个模型可同时常驻（合计约 2.2 GB 显存，总 4 GB）。

## 不做什么

- **模型不随项目分享**：工作区打包出去时删掉 `..\assets\models\`，别人按上面命令重建。
- 不改模型权重、不做微调。
