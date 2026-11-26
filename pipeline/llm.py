# -*- coding: utf-8 -*-
"""模型调用：OpenAI 兼容协议 + 限流 + 指数退避重试 + token 计费。

不用第三方 SDK：只用 urllib，少一个依赖就少一处版本坑。
"""
import json
import random
import threading
import time
import urllib.error
import urllib.request


class RateLimiter:
    """全局最小间隔限流：所有线程共用，避免并发把 429 打满。"""

    def __init__(self, min_interval):
        self.min_interval = max(0.0, float(min_interval))
        self._lock = threading.Lock()
        self._next = 0.0

    def wait(self):
        if self.min_interval <= 0:
            return
        with self._lock:
            now = time.monotonic()
            if now < self._next:
                time.sleep(self._next - now)
            self._next = max(now, self._next) + self.min_interval


class LLMError(RuntimeError):
    pass


class NetworkDown(LLMError):
    """人为模拟断网用（--fail-after）。"""


class Client:
    def __init__(self, settings, on_call=None):
        self.s = settings
        self.limiter = RateLimiter(settings.min_interval)
        self._calls = 0
        self._lock = threading.Lock()
        self.on_call = on_call  # 回调：每次真正发出请求时调用，用于 --fail-after 计数

    def _post(self, body):
        req = urllib.request.Request(
            self.s.base_url + "/chat/completions",
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self.s.api_key,
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.s.timeout) as r:
            return json.loads(r.read().decode("utf-8"))

    def complete(self, prompt, max_tokens=1200, temperature=0.3):
        body = {
            "model": self.s.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }
        # 关掉思考模式：这批任务是"按给定事实改写"，不需要推理链。
        # 开着会把 max_tokens 全吃在 reasoning 上，正文被截断成空串，且贵几十倍。
        if self.s.reasoning_effort:
            body["reasoning_effort"] = self.s.reasoning_effort
        last = None
        for attempt in range(1, self.s.max_attempts + 1):
            self.limiter.wait()
            if self.on_call:
                self.on_call()
            t0 = time.time()
            try:
                data = self._post(body)
                dt = time.time() - t0
                usage = data.get("usage") or {}
                text = ((data.get("choices") or [{}])[0].get("message", {}).get("content") or "").strip()
                if not text:
                    # 空正文不算成功：可能是思考吃满了 max_tokens，也可能是模型抽风。
                    # 当成一次失败重试，而不是把空串当结果写进表里。
                    last = "空正文（completion_tokens=%s）" % usage.get("completion_tokens")
                else:
                    return {
                        "text": text,
                        "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                        "completion_tokens": int(usage.get("completion_tokens") or 0),
                        "latency": round(dt, 3),
                        "attempts": attempt,
                    }
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:300]
                last = "HTTP %s %s" % (e.code, detail)
                # 4xx（除 429）重试没意义，直接抛
                if e.code != 429 and 400 <= e.code < 500:
                    raise LLMError(last)
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last = "%s: %s" % (type(e).__name__, str(e)[:200])
            except json.JSONDecodeError as e:
                last = "响应不是 JSON: %s" % e
            if attempt < self.s.max_attempts:
                # 指数退避 + 抖动，避免多线程同时重试打出尖峰
                time.sleep(min(20, (2 ** (attempt - 1)) + random.uniform(0, 0.4)))
        raise LLMError("重试 %d 次仍失败：%s" % (self.s.max_attempts, last))


def cost_of(usage, settings):
    return round(
        usage["prompt_tokens"] / 1e6 * settings.price_in
        + usage["completion_tokens"] / 1e6 * settings.price_out,
        6,
    )
