# -*- coding: utf-8 -*-
"""往客服知识库灌一份文档：自动登录 → 上传 → 等切块与向量化完成。

给不写代码的人用的唯一入口，配套步骤见 `sop/kb-maintenance.md`。

    # 看现在库里有什么
    python repo\\cs-kb\\tools\\ingest.py --list

    # 灌一份
    python repo\\cs-kb\\tools\\ingest.py --file repo\\catalog\\faq.md

登录用的是工作区根 `llm.env` 里的 `ADMIN_PASSWORD`，邮箱默认 `kb-admin@local`
（可用环境变量 KB_EMAIL 覆盖）。密码不会打印、不会写进任何文件。

**重要：这个知识库只有"加"，没有"删"接口。** 灌错了怎么办见 `sop/kb-maintenance.md` §5。
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DEFAULT_BASE = "http://localhost:8081/api/v1"


def load_env():
    cfg = {}
    p = os.path.join(ROOT, "llm.env")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    cfg[k.strip()] = v.strip()
    return cfg


def login(base, email, password):
    form = urllib.parse.urlencode({"username": email, "password": password}).encode()
    req = urllib.request.Request(base + "/auth/login", data=form, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)["access_token"]
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:200]
        sys.exit("登录失败（HTTP %s）：%s\n检查 llm.env 里的 ADMIN_PASSWORD 是否对，"
                 "以及服务栈是否起来了（docker compose ps）" % (e.code, body))
    except urllib.error.URLError as e:
        sys.exit("连不上 %s：%s\n服务栈没起来？先在 repo\\cs-kb\\deploy 跑 docker compose up -d" % (base, e))


def api_get(base, token, path):
    req = urllib.request.Request(base + path)
    req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def list_docs(base, token):
    """GET /documents 可能直接返回数组，也可能包一层 items，统一成 list[dict]。[1]"""
    data = api_get(base, token, "/documents")
    if isinstance(data, list):
        return data
    for key in ("items", "documents", "results"):
        if isinstance(data.get(key), list):
            return data[key]
    return []


def upload(base, token, path):
    """手写 multipart/form-data（不引第三方库，与 pipeline 保持同样的取舍）。"""
    name = os.path.basename(path)
    with open(path, "rb") as f:
        content = f.read()
    boundary = "----kb" + uuid.uuid4().hex
    body = b"".join([
        b"--" + boundary.encode() + b"\r\n",
        ('Content-Disposition: form-data; name="file"; filename="%s"\r\n' % name).encode(),
        b"Content-Type: text/markdown\r\n\r\n",
        content,
        b"\r\n--" + boundary.encode() + b"--\r\n",
    ])
    req = urllib.request.Request(base + "/documents", data=body, method="POST")
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("Content-Type", "multipart/form-data; boundary=" + boundary)
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit("上传失败（HTTP %s）：%s" % (e.code, e.read().decode("utf-8", "replace")[:400]))


def show(base, token):
    items = list_docs(base, token)
    print("库里现有 %d 份文档：" % len(items))
    print("  %-38s %-22s %-8s %s" % ("id", "filename", "status", "created_at"))
    for d in items:
        print("  %-38s %-22s %-8s %s" % (d.get("id"), d.get("filename"),
                                         d.get("status"), d.get("created_at", "")))
    return items


def wait_ready(base, token, doc_id, timeout=300):
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        for d in list_docs(base, token):
            if d.get("id") == doc_id:
                if d.get("status") != last:
                    print("  状态：%s" % d.get("status"))
                    last = d.get("status")
                if d.get("status") == "ready":
                    return d
                if d.get("status") == "failed":
                    sys.exit("切块失败：%s" % d.get("error_message"))
        time.sleep(3)
    sys.exit("等了 %d 秒还没 ready，去 docker logs gk-worker 看为什么" % timeout)


def main():
    ap = argparse.ArgumentParser(description="客服知识库灌库")
    ap.add_argument("--file", help="要灌的文件（.md / .txt）")
    ap.add_argument("--list", action="store_true", help="只看现有文档，不上传")
    ap.add_argument("--base", default=DEFAULT_BASE)
    a = ap.parse_args()

    cfg = load_env()
    pw = cfg.get("ADMIN_PASSWORD")
    if not pw:
        sys.exit("llm.env 里没有 ADMIN_PASSWORD")
    token = login(a.base, os.environ.get("KB_EMAIL", "kb-admin@local"), pw)

    if a.list or not a.file:
        show(a.base, token)
        if not a.file:
            print("\n提示：要上传就加 --file <路径>")
        return 0

    if not os.path.isfile(a.file):
        sys.exit("找不到文件：%s" % a.file)

    print("上传 %s（%d 字节）…" % (a.file, os.path.getsize(a.file)))
    doc = upload(a.base, token, a.file)
    print("  文档 id：%s" % doc.get("id"))
    wait_ready(a.base, token, doc.get("id"))
    print("\n完成了。接下来：")
    print("  1) 打开客服查询台 http://localhost:8501，问一句这份文档里才有的话，能答上就算真生效")
    print("  2) 跑回归：python repo\\cs-kb\\evals\\run_eval.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())

