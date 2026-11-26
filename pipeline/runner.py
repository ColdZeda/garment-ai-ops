# -*- coding: utf-8 -*-
"""批处理编排：读输入 → 渲染 → 调模型 → 落盘；支持断点续跑，不重复计费。"""
import csv
import hashlib
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from . import templates
from .config import BRAND_TONE, SCENES, load_cases, load_export_map
from .llm import Client, LLMError, NetworkDown, cost_of
from .writer import META_COLS, write_xlsx


def read_input(path, export_map):
    """按 export-map 把输入表的列名对齐到内部字段。返回 (内部列名列表, 行列表, 原始列名, 未命中字段)。"""
    with open(path, encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        raw_cols = rd.fieldnames or []
        rows = list(rd)

    resolved = []
    miss = []
    for field, aliases in export_map.items():
        hit = next((a for a in aliases if a in raw_cols), None)
        if hit is None:
            miss.append(field)
            resolved.append((field, None))
        else:
            resolved.append((field, hit))

    out = []
    for r in rows:
        out.append({field: (r.get(src, "") if src else "") for field, src in resolved})
    return list(export_map.keys()), out, raw_cols, miss


def job_signature(model, prompt_ver, prompt):
    return hashlib.sha256(("%s|%s|%s" % (model, prompt_ver, prompt)).encode("utf-8")).hexdigest()[:16]


class Runner:
    def __init__(self, settings, scene_keys, workers=None, fail_after=None, log=print):
        self.s = settings
        self.scene_keys = scene_keys
        self.workers = workers or settings.workers
        self.fail_after = fail_after
        self.log = log
        self.cases = load_cases()
        self.tpl_cache = {}
        self._ok_calls = 0
        self._lock = threading.Lock()

    def _ok(self):
        with self._lock:
            return self._ok_calls

    def _inc_ok(self):
        with self._lock:
            self._ok_calls += 1

    def _template(self, scene_key):
        if scene_key not in self.tpl_cache:
            name = SCENES[scene_key][0]
            self.tpl_cache[scene_key] = templates.load_template(name)
        return self.tpl_cache[scene_key]

    def build_prompt(self, row, scene_key, index):
        skeleton, branches, digest = self._template(scene_key)
        body = templates.compose(skeleton, branches, row.get("品类", ""))
        values = dict(row)
        values["品牌调性"] = BRAND_TONE
        values["克重"] = row.get("克重", "")
        if SCENES[scene_key][2]:
            cases = self.cases.get(scene_key) or []
            if not cases:
                raise SystemExit("cases.yaml 缺少 %s 的样例" % scene_key)
            c = cases[index % len(cases)]
            values.update({
                "问题": c.get("question", ""),
                "问答依据": c.get("faq", ""),
                "政策条款": c.get("policy", ""),
                "政策背景": c.get("background", ""),
                "售后诉求": c.get("claim", ""),
                "评价内容": c.get("content", ""),
                "评价星级": c.get("stars", ""),
            })
        text, missing = templates.render(body, values)
        if missing:
            raise SystemExit("模板变量在输入里没有值: %s（场景 %s）" % (", ".join(missing), scene_key))
        return text, "%s|%s" % (SCENES[scene_key][0].split("-")[0], digest)

    def run(self, rows, state_path, run_id):
        state = {"version": 1, "records": {}}
        if os.path.isfile(state_path):
            try:
                with open(state_path, encoding="utf-8") as f:
                    state = json.load(f)
            except json.JSONDecodeError:
                self.log("状态文件损坏，按全新跑处理: " + state_path)
        records = state.setdefault("records", {})

        def on_call():
            # --fail-after：模拟断网。已成功 N 次后，在下一次请求发出前直接抛。
            # 计数放在工作线程里加（上面 _inc_ok），否则主线程看不到，根本不会触发。
            if self.fail_after is not None and self._ok() >= self.fail_after:
                raise NetworkDown("模拟断网（已成功 %d 次）" % self._ok())

        client = Client(self.s, on_call=on_call)
        tasks = []
        for i, row in enumerate(rows):
            for s in self.scene_keys:
                tasks.append((row.get("款号", ""), s, row, i))

        done, skipped, failed = {}, 0, 0
        spent_now = 0.0
        t0 = time.time()

        def work(task):
            code, scene, row, idx = task
            prompt, ver = self.build_prompt(row, scene, idx)
            sig = job_signature(self.s.model, ver, prompt)
            old = records.get("%s|%s" % (code, scene))
            if old and old.get("status") == "ok" and old.get("input_hash") == sig:
                return ("skip", code, scene, old)
            res = client.complete(prompt, max_tokens=1500 if scene in ("detail", "script") else 900)
            self._inc_ok()
            cost = cost_of(res, self.s)
            rec = {
                "status": "ok",
                "text": res["text"],
                "cost": cost,
                "model": self.s.model,
                "prompt_ver": ver,
                "input_hash": sig,
                "prompt_tokens": res["prompt_tokens"],
                "completion_tokens": res["completion_tokens"],
                "latency": res["latency"],
                "attempts": res["attempts"],
                "ts": datetime.now().isoformat(timespec="seconds"),
            }
            return ("ok", code, scene, rec)

        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            futures = {pool.submit(work, t): t for t in tasks}
            for fut in as_completed(futures):
                code, scene = futures[fut][0], futures[fut][1]
                try:
                    kind, c, s, payload = fut.result()
                except NetworkDown as e:
                    failed += 1
                    self.log("中断：%s（%s/%s）" % (e, code, scene))
                    records["%s|%s" % (code, scene)] = {"status": "error", "error": str(e), "ts": datetime.now().isoformat(timespec="seconds")}
                    for f2 in futures:
                        f2.cancel()
                    break
                except (LLMError, SystemExit) as e:
                    failed += 1
                    self.log("失败：%s/%s -> %s" % (code, scene, e))
                    records["%s|%s" % (code, scene)] = {"status": "error", "error": str(e), "ts": datetime.now().isoformat(timespec="seconds")}
                    continue
                if kind == "skip":
                    skipped += 1
                    done[(c, s)] = payload
                else:
                    spent_now += float(payload.get("cost") or 0)
                    done[(c, s)] = payload
                    records["%s|%s" % (c, s)] = payload

        os.makedirs(os.path.dirname(os.path.abspath(state_path)) or ".", exist_ok=True)
        with open(state_path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)

        elapsed = time.time() - t0
        return done, {"records": records, "skipped": skipped, "failed": failed,
                      "elapsed": elapsed, "n_tasks": len(tasks), "spent_now": spent_now}


def build_summary(done, meta, settings, run_id, input_path, scene_keys, scene_names, rows):
    by_scene = {}
    total = 0.0
    ok = 0
    tok_in = tok_out = 0
    for (code, s), rec in done.items():
        st = by_scene.setdefault(s, {"n": 0, "ok": 0, "err": 0, "cost": 0.0})
        st["n"] += 1
        if rec.get("status") == "ok":
            st["ok"] += 1
            ok += 1
        else:
            st["err"] += 1
        c = float(rec.get("cost") or 0)
        st["cost"] += c
        total += c
        tok_in += int(rec.get("prompt_tokens") or 0)
        tok_out += int(rec.get("completion_tokens") or 0)
    n = len(done) or 1
    per = total / n
    lines = [
        ("run_id", run_id),
        ("输入表", os.path.abspath(input_path)),
        ("款数 × 场景", "%d 款 × %d 场景" % (len(rows), len(scene_keys))),
        ("任务数", meta["n_tasks"]),
        ("本次调用", n - meta["skipped"]),
        ("续跑跳过（已存在且未变）", meta["skipped"]),
        ("失败", meta["failed"]),
        ("成功", ok),
        ("本次花费（%s）" % settings.currency, round(meta.get("spent_now", 0.0), 6)),
        ("累计成本（含历史记录，%s）" % settings.currency, round(total, 6)),
        ("单条成本（%s）" % settings.currency, round(per, 6)),
        ("prompt tokens 合计", tok_in),
        ("completion tokens 合计", tok_out),
        ("模型", settings.model),
        ("价格快照（元/百万 token）", "输入 %s / 输出 %s（%s）" % (settings.price_in, settings.price_out, settings.price_date)),
        ("用时（秒）", round(meta["elapsed"], 1)),
    ]
    return {
        "run_id": run_id,
        "currency": settings.currency,
        "lines": lines,
        "by_scene": by_scene,
        "total_cost": total,
        "per_item_cost": per,
        "ok": ok,
        "n": n,
    }
