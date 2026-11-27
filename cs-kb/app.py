# -*- coding: utf-8 -*-
"""客服知识库演示页（Streamlit）。

输入一个问题 → 显示答案 → **答案下方列出引用来源**（FAQ Q21 / 政策 P3 这种）。
没有引用的答案按评测口径算"不可用"，所以引用不是装饰，是判据的一部分。

为什么用 Streamlit 而不是静态页：浏览器直接 fetch 我们的 api 会被 CORS 挡住，
Streamlit 在服务端转发，没有这个问题。

本机跑、不部署：
    ..\..\.venv-embed\Scripts\streamlit.exe run cs-kb/app.py --server.port 8501
"""
import json
import os
import re
import urllib.parse
import urllib.request

import streamlit as st

API = os.environ.get("KB_API", "http://localhost:8081/api/v1")
HERE = os.path.dirname(os.path.abspath(__file__))


def load_password():
    for p in (os.path.join(HERE, "..", "..", "llm.env"), os.path.join(HERE, "..", "llm.env")):
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                for line in f:
                    if line.strip().startswith("ADMIN_PASSWORD="):
                        return line.split("=", 1)[1].strip()
    return os.environ.get("ADMIN_PASSWORD", "")


def login(email, password):
    form = urllib.parse.urlencode({"username": email, "password": password}).encode()
    req = urllib.request.Request(API + "/auth/login", data=form,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    return json.load(urllib.request.urlopen(req, timeout=30))["access_token"]


def new_conversation(token):
    req = urllib.request.Request(API + "/conversations", data=b"{}", method="POST",
                                 headers={"Authorization": "Bearer " + token,
                                          "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=30))["id"]


def ask(token, cid, question):
    """接口是 SSE：先来一条 sources，再逐块 delta。"""
    body = json.dumps({"question": question}).encode()
    req = urllib.request.Request(API + "/conversations/%s/messages" % cid, data=body,
                                 method="POST",
                                 headers={"Authorization": "Bearer " + token,
                                          "Content-Type": "application/json"})
    resp = urllib.request.urlopen(req, timeout=180)
    meta, parts, event = {}, [], None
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
                meta = obj
            elif event == "delta":
                parts.append(obj.get("text", ""))
    return meta, "".join(parts)


def label(snippet):
    """从切块面包屑里抠出可读的引用标签：FAQ Q21 / 政策 P3。"""
    head = snippet.split("]")[0] + "]" if snippet.startswith("[") and "]" in snippet else snippet[:50]
    m = re.search(r"Q(\d+)", head)
    if m:
        return "FAQ Q%d" % int(m.group(1))
    m = re.search(r"P(\d+)", head)
    if m:
        return "政策 P%d" % int(m.group(1))
    return head.strip("[]")[:40]


st.set_page_config(page_title="客服知识库 · 演示", page_icon="🧵", layout="centered")
st.title("客服知识库 · 演示")
st.caption("本机演示，不对外。答案由知识库检索生成，**引用必须显示** —— 没引用的答案按评测口径算不可用。")

with st.sidebar:
    st.subheader("连接")
    st.code(API, language=None)
    email = st.text_input("管理员邮箱", value="kb-admin@local")
    if "token" not in st.session_state:
        try:
            st.session_state.token = login(email, load_password())
            st.success("已登录")
        except Exception as e:  # noqa: BLE001
            st.error("登录失败：%s" % e)
    else:
        st.success("已登录")
    st.caption("阈值 ANSWER_MIN_SCORE 在 `cs-kb/deploy/kb.env`，改了要重启 api。")

q = st.text_input("问点什么", placeholder="例：7 天无理由从哪一天开始算？")
if st.button("提问", type="primary") and q.strip():
    token = st.session_state.get("token")
    if not token:
        st.error("还没登录成功")
    else:
        with st.spinner("检索中…"):
            try:
                cid = new_conversation(token)
                meta, answer = ask(token, cid, q.strip())
            except Exception as e:  # noqa: BLE001
                st.error("请求失败：%s" % e)
                st.stop()
        cites = meta.get("citations") or []
        refused = bool(meta.get("refused"))
        if refused:
            st.warning("知识库里没有足够依据，已拒答（置信度 %.3f < 阈值）" % (meta.get("confidence") or 0))
        st.markdown(answer or "_（空回答）_")

        # 拒答时这些片段并没有支撑答案，标题必须区分开，否则会被当成"引用"读
        st.subheader("参考片段（未采用）" if refused else "引用来源")
        if refused:
            st.caption("下面是检索到的最近片段，**没有一条达到阈值**，所以没有据此作答。")
        if not cites:
            st.error("**没有引用** —— 按评测口径这条算不可用")
        for c in cites:
            snip = (c.get("snippet") or "").replace("\n", " ")
            st.markdown("- **%s**  `score %.3f`  %s" % (label(snip), c.get("score", 0), snip[:120]))
        if cites:
            st.caption("置信度 %.3f ｜ %s" % (meta.get("confidence") or 0,
                                            "已拒答" if refused else "未拒答"))
