# -*- coding: utf-8 -*-
"""本地 embedding 服务：把 bge-m3 包成 OpenAI 兼容的 /v1/embeddings。

为什么自己要这一层：grounded-qa 的 embedding 客户端说的是 OpenAI 协议，
本地没有现成的服务，而 xinference 那类太重（内存和镜像都吃不消）。

只用标准库 http.server，不引入 web 框架 —— 少一个依赖就少一处装不上的风险。
GPU 上跑，1024 维，模型目录见 ../MODELS.md。

用法：
    ..\..\.venv-embed\Scripts\python.exe embed_server.py --port 8088
    curl -s localhost:8088/v1/embeddings -H "Content-Type: application/json" \
         -d '{"input":["七天无理由怎么算"]}'
"""
import argparse
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault("HF_HUB_OFFLINE", "1")

import torch  # noqa: E402
from sentence_transformers import SentenceTransformer  # noqa: E402

DEFAULT_MODEL = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))), "assets", "models", "bge-m3")

_lock = threading.Lock()
_model = None
_name = "bge-m3"


def load(path):
    global _model
    t = time.time()
    _model = SentenceTransformer(path, device="cuda", model_kwargs={"torch_dtype": torch.float16})
    print("[embed] 模型就绪 %.1fs  %s" % (time.time() - t, path), flush=True)


def encode(texts, batch=16):
    with _lock:
        vecs = _model.encode(texts, batch_size=batch, normalize_embeddings=True,
                             show_progress_bar=False)
    return [v.tolist() for v in vecs]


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
                                    "dim": 1024,
                                    "vram_mb": round(torch.cuda.memory_allocated() / 1024**2)})
        if self.path.rstrip("/") in ("/v1/models", "/models"):
            return self._send(200, {"object": "list", "data": [
                {"id": _name, "object": "model", "owned_by": "local"}]})
        self._send(404, {"error": {"message": "not found"}})

    def do_POST(self):
        if self.path.rstrip("/") not in ("/v1/embeddings", "/embeddings"):
            return self._send(404, {"error": {"message": "not found"}})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(n) or b"{}")
            inp = req.get("input")
            texts = [inp] if isinstance(inp, str) else list(inp or [])
            if not texts:
                return self._send(400, {"error": {"message": "input 为空"}})
            t = time.time()
            vecs = encode(texts)
            self._send(200, {
                "object": "list",
                "model": req.get("model") or _name,
                "data": [{"object": "embedding", "index": i, "embedding": v}
                         for i, v in enumerate(vecs)],
                "usage": {"prompt_tokens": sum(len(x) for x in texts), "total_tokens": 0},
                "elapsed_ms": round((time.time() - t) * 1000),
            })
        except Exception as e:  # noqa: BLE001
            self._send(500, {"error": {"message": "%s: %s" % (type(e).__name__, e)}})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8088)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    a = ap.parse_args()
    load(a.model)
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print("[embed] listening http://%s:%d  (OpenAI 兼容 /v1/embeddings)" % (a.host, a.port),
          flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
