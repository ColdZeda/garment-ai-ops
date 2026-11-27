# -*- coding: utf-8 -*-
"""跑 30 题评测：逐题问一遍，记下拒绝与否、置信度、引用来源。

为什么每题开一个新会话：HISTORY_MESSAGES=12 会把前面的问答当上下文，
后测的题会被前面的答案带偏，30 题就不是独立样本了。

用法（先确保 api + embedding 服务在跑）：
    python cs-kb/evals/run_eval.py --out cs-kb/evals/results-30.csv
"""
import argparse
import csv
import json
import os
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_BASE = "http://localhost:8081/api/v1"


def load_env():
    cfg = {}
    p = os.path.join(os.path.dirname(ROOT), "llm.env")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    cfg[k.strip()] = v.strip()
    return cfg


class Api:
    def __init__(self, base, token):
        self.base, self.token = base, token

    def _req(self, path, data=None, method=None):
        url = self.base + path
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(url, data=body, method=method or ("POST" if data is not None else "GET"))
        req.add_header("Authorization", "Bearer " + self.token)
        req.add_header("Content-Type", "application/json")
        return urllib.request.urlopen(req, timeout=180)

    def conversation(self):
        return json.load(self._req("/conversations", {}))["id"]

    def ask(self, cid, question):
        """返回 (refused, confidence, citations, answer)。接口是 SSE。"""
        resp = self._req("/conversations/%s/messages" % cid, {"question": question})
        refused, conf, cites, parts = None, None, [], []
        event = None
        for raw in resp:
            line = raw.decode("utf-8").rstrip("\n")
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                payload = line[5:].strip()
                if not payload:
                    continue
                try:
                    obj = json.loads(payload)
                except json.JSONDecodeError:
                    continue
                if event == "sources":
                    refused = obj.get("refused")
                    conf = obj.get("confidence")
                    cites = obj.get("citations") or []
                elif event == "delta":
                    parts.append(obj.get("text", ""))
        return refused, conf, cites, "".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--questions", default=os.path.join(ROOT, "cs-kb/evals/eval-30.csv"))
    ap.add_argument("--out", default=os.path.join(ROOT, "cs-kb/evals/results-30.csv"))
    a = ap.parse_args()

    cfg = load_env()
    email = os.environ.get("KB_EMAIL", "kb-admin@local")
    pw = cfg.get("ADMIN_PASSWORD")
    if not pw:
        sys.exit("llm.env 里没有 ADMIN_PASSWORD")

    form = urllib.parse.urlencode({"username": email, "password": pw}).encode()
    req = urllib.request.Request(a.base + "/auth/login", data=form,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    tok = json.load(urllib.request.urlopen(req, timeout=30))["access_token"]
    api = Api(a.base, tok)
    print("登录 ok：%s" % email, flush=True)

    with open(a.questions, encoding="utf-8-sig") as f:
        qs = list(csv.DictReader(f))

    rows = []
    ok_ans = ok_ref = 0
    for q in qs:
        cid = api.conversation()
        refused, conf, cites, answer = api.ask(cid, q["question"])
        top = cites[0] if cites else {}
        snippet = (top.get("snippet") or "").replace("\n", " ")
        head = snippet.split("]")[0] + "]" if "]" in snippet else snippet[:40]
        expect = q.get("expect") or ""
        if q["kind"] == "可答":
            good = (not refused) and (expect in answer)
            ok_ans += good
        else:
            good = bool(refused)
            ok_ref += good
        rows.append(dict(id=q["id"], kind=q["kind"], question=q["question"],
                         refused=refused, confidence=round(conf, 4) if conf is not None else "",
                         top_score=round(top.get("score", 0), 4), source=head[:60],
                         pass_="PASS" if good else "FAIL",
                         answer=answer[:90]))
        print("%2s %-3s %-4s conf=%-6s %s" % (q["id"], q["kind"], "PASS" if good else "FAIL",
                                              rows[-1]["confidence"], q["question"][:24]), flush=True)

    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    n_ans = sum(1 for q in qs if q["kind"] == "可答")
    n_no = len(qs) - n_ans
    print("\n可答 %d 条 %d 通过 | 不可答 %d 条 %d 拒答通过"
          % (n_ans, ok_ans, n_no, ok_ref), flush=True)
    print("结果：%s" % os.path.abspath(a.out), flush=True)


if __name__ == "__main__":
    main()
