# -*- coding: utf-8 -*-
r"""本地 rerank 服务：把 bge-reranker-v2-m3 包成**百炼（DashScope）形状**的交叉编码接口。

为什么是百炼形状而不是 OpenAI 形状：rerank **不在 OpenAI 标准里**，各家各写各的。
grounded-qa 的 `RerankClient` 按 DashScope 写死（`app/rag/providers.py:450-485`）：

    请求  POST {base}/services/rerank/text-rerank/text-rerank
          {"model": "...", "input": {"query": "...", "documents": [...]},
           "parameters": {"top_n": N, "return_documents": false}}
    响应  {"output": {"results": [{"index": 原始下标, "relevance_score": 0.93}, ...]}}

`index` 必须是**传进来的原始下标**，`results` 必须**按分数从高到低**——
引擎按这个顺序重建候选列表，并取 max 分数当置信度（`pipeline.py:280-298`）。

只用标准库 http.server，与 `embed_server.py` 保持同一种写法；GPU 上跑，模型见 ../MODELS.md。

用法：
    ..\..\.venv-embed\Scripts\python.exe rerank_server.py --port 8089
    curl -s localhost:8089/services/rerank/text-rerank/text-rerank \
         -H "Content-Type: application/json" \
         -d '{"input":{"query":"七天无理由怎么算","documents":["签收起 7 天内","支持花呗"]}}'
"""
import argparse
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault("HF_HUB_OFFLINE", "1")

import torch  # noqa: E402
from sentence_transformers import CrossEncoder  # noqa: E402

DEFAULT_MODEL = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))), "assets", "models", "bge-reranker-v2-m3")

RERANK_PATH = "/services/rerank/text-rerank/text-rerank"

_lock = threading.Lock()
_model = None
_name = "bge-reranker-v2-m3"


def load(path):
    """加载交叉编码模型。显式挂 sigmoid：分数落在 0–1，阈值才有一把稳定的尺子。"""
    global _model
    t = time.time()
    try:
        _model = CrossEncoder(path, device="cuda", max_length=512,
                              activation_fn=torch.nn.Sigmoid())
    except TypeError:                      # 老版本 sentence-transformers 没有这个参数
        _model = CrossEncoder(path, device="cuda", max_length=512)
    print("[rerank] 模型就绪 %.1fs  %s" % (time.time() - t, path), flush=True)


def score(query, documents):
    """返回 [(原始下标, 分数), ...]，按分数从高到低。"""
    pairs = [[query, d] for d in documents]
    with _lock:
        out = _model.predict(pairs, batch_size=8, show_progress_bar=False)
    scores = [float(x) for x in (out.tolist() if hasattr(out, "tolist") else out)]
    if isinstance(scores[0] if scores else None, list):   # 万一返回 [[s], ...]
        scores = [s[0] for s in scores]
    ranked = sorted(enumerate(scores), key=lambda kv: kv[1], reverse=True)
    return ranked


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.rstrip("/") in ("/health", "/healthz"):
            return self._send(200, {"status": "ok", "model": _name,
                                    "vram_mb": round(torch.cuda.memory_allocated() / 1024**2)})
        self._send(404, {"error": {"message": "not found"}})

    def do_POST(self):
        # 路径放宽：只要最后一段含 rerank 就收，免得换了 base_url 拼法就 404
        if "rerank" not in self.path:
            return self._send(404, {"error": {"message": "not found: " + self.path}})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(n) or b"{}")
            inp = req.get("input") or {}
            query = inp.get("query") or ""
            documents = list(inp.get("documents") or [])
            if not query or not documents:
                return self._send(400, {"error": {"message": "input.query / input.documents 为空"}})

            top_n = (req.get("parameters") or {}).get("top_n") or len(documents)
            top_n = max(1, min(int(top_n), len(documents)))

            t = time.time()
            ranked = score(query, documents)[:top_n]
            ms = round((time.time() - t) * 1000)

            self._send(200, {
                "output": {"results": [
                    {"index": i, "relevance_score": round(s, 6)} for i, s in ranked
                ]},
                "usage": {"total_tokens": sum(len(d) for d in documents)},
            })
            print("[rerank] %d 文档 top%d  %.0f ms  最高 %.3f"
                  % (len(documents), top_n, ms, ranked[0][1] if ranked else 0), flush=True)
        except Exception as e:  # noqa: BLE001
            self._send(500, {"error": {"message": "%s: %s" % (type(e).__name__, e)}})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8089)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    a = ap.parse_args()
    load(a.model)
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print("[rerank] listening http://%s:%d  (DashScope 形状 %s)" % (a.host, a.port, RERANK_PATH),
          flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
