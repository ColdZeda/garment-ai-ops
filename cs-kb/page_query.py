# -*- coding: utf-8 -*-
"""页面：客服查询台。

给客服用的内部辅助工具（D-009）：**不是对买家的客服机器人**。
客服遇到不会答的问题，来这里查依据，自己回客户。

四件事：答案与引用原文并排、一键复制纯文本、「这条不对」记本地、拒答给可操作提示。
不做：聊天记录持久化、多轮对话、登录。

入口是 `app.py`（页配置和本机闸门在那里），本文件只画这一页。
"""
import os
import sys

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kblib  # noqa: E402

THRESHOLD = float(kblib.kb_conf().get("ANSWER_MIN_SCORE", "0.60"))

st.title("🔎 客服查询台")
st.caption(
    "**内部工具，不是给买家用的机器人。** 查到依据后，由你自己组织语言回客户。"
    "答案下方的引用原文是你核对的地方 —— 引用对不上就别用这条答案。"
)

# ---------------------------------------------------------------- 侧栏
with st.sidebar:
    st.subheader("连接")
    token = None
    try:
        token = kblib.api_login()
        st.success("已连接 · %s" % kblib.API)
    except Exception as e:  # noqa: BLE001
        st.error(str(e))
        st.code("cd repo\\cs-kb\\deploy; docker compose up -d", language="powershell")

    st.divider()
    st.caption("拒答阈值 **%.2f**（`cs-kb/deploy/kb.env` 的 `ANSWER_MIN_SCORE`）" % THRESHOLD)
    st.caption("低于阈值就拒答 —— 这是**正确行为**，不是故障。")

    st.divider()
    st.subheader("纠错")
    counts, total = kblib.flag_counts()
    st.caption("待处理 **%d** 条 ｜ 已采纳 %d ｜ 已忽略 %d ｜ 共 %d 条"
               % (counts.get(kblib.PENDING, 0), counts.get(kblib.ADOPTED, 0),
                  counts.get(kblib.IGNORED, 0), total))
    st.caption("存在 `cs-kb/flags.csv`（不进 git）。点侧栏「📝 纠错审批」处理。")

# ---------------------------------------------------------------- 提问
if "last" not in st.session_state:
    st.session_state.last = None

with st.form("ask", clear_on_submit=False):
    q = st.text_input("客户问了什么",
                      placeholder="例：7 天无理由从哪一天开始算？",
                      label_visibility="collapsed")
    submitted = st.form_submit_button("查一下", type="primary", width="stretch")

if submitted:
    if not q.strip():
        st.warning("先输入问题")
    elif not token:
        st.error("没连上知识库，看左边侧栏")
    else:
        with st.spinner("检索中…"):
            try:
                meta, answer = kblib.api_ask(token, q.strip())
                st.session_state.last = {"q": q.strip(), "meta": meta, "answer": answer}
            except Exception as e:  # noqa: BLE001
                st.error("查询失败：%s" % e)

# 空白状态：不写这一段的话，页面看上去就只有一个输入框，不知道点下去会出什么
if not st.session_state.last:
    st.info(
        "**在上面输入客户的问题，点「查一下」。** 结果会分成左右两栏：\n\n"
        "- **左**：可以发给客户的回复，带一键复制（引用标记和 Markdown 记号都去掉了）\n"
        "- **右**：这条答案依据的原文片段，**逐条核对过再用**\n\n"
        "查不到就直接告诉你「知识库里没有」，那种情况请转人工确认，不要凭印象回。"
    )
    st.caption("可以试试这几句：")
    c1, c2, c3 = st.columns(3)
    c1.caption("· 7 天无理由从哪一天开始算？")
    c2.caption("· 165cm 50kg 上装穿什么码？")
    c3.caption("· 什么情况算质量问题？")
    st.divider()
    st.caption("要**改语料**（加 FAQ、改政策、删旧文档），点左边侧栏的「🗄️ 知识库管理」。")

# ---------------------------------------------------------------- 结果
last = st.session_state.last
if last:
    meta, answer, question = last["meta"], last["answer"], last["q"]
    refused = bool(meta.get("refused"))
    conf = float(meta.get("confidence") or 0)
    cites = meta.get("citations") or []

    st.divider()

    if refused:
        # 对客服有意义的话，而不是对买家说的"抱歉无法回答"
        st.error(
            "**知识库里没有这条依据 —— 建议转人工客服确认，不要凭印象回。**\n\n"
            "置信度 %.3f，低于阈值 %.2f。" % (conf, THRESHOLD)
        )
        st.markdown(
            "下面这些是检索到的最相近片段，**没有一条达到阈值，所以系统没有据此作答**。\n"
            "它们是**给你参考的背景**，不是可以直接发给客户的答案 —— "
            "里面没有你要的东西，就别硬凑。"
        )
        for c in cites:
            crumb, body, tag = kblib.parse_snippet(c.get("snippet"))
            with st.container(border=True):
                st.markdown("**%s** ｜ 相似度 %.3f ｜ 未采用" % (tag, float(c.get("score") or 0)))
                st.markdown(body)
                if crumb:
                    st.caption(crumb)
        if not cites:
            st.caption("连相近片段都没检索到。")
        st.caption("反复出现这种情况，说明语料缺东西或问题问法不对 —— 去「知识库管理」页补语料。")
    else:
        left, right = st.columns([1, 1], gap="large")

        with left:
            plain = kblib.plain_text(answer)
            st.subheader("给客户的回复")
            st.markdown(kblib.strip_citations(answer) or "_（空回答）_")
            st.caption("复制时用下面这个框的图标 —— 引用标记和 Markdown 记号都去掉了，"
                       "粘到千牛/飞鸽里就是能直接发出去的字：")
            st.code(plain or "", language=None)
            st.caption("置信度 **%.3f**（阈值 %.2f）" % (conf, THRESHOLD))

        with right:
            st.subheader("引用原文 · %d 条" % len(cites))
            st.caption("**逐条核对**：下面写的东西对得上客户的问题，才用左边的答案。")
            if not cites:
                st.error("**没有引用** —— 按评测口径这条算不可用，不要发给客户。")
            for c in cites:
                crumb, body, tag = kblib.parse_snippet(c.get("snippet"))
                with st.container(border=True):
                    st.markdown("**%s** ｜ 相似度 %.3f" % (tag, float(c.get("score") or 0)))
                    st.markdown(body)
                    if crumb:
                        st.caption(crumb)

    # ------------------------------------------------------------ 纠错
    st.divider()
    with st.expander("这条不对？提交纠错（会给运维审，只存本机 CSV，不写库）"):
        st.caption("**只分三类，选一个就行** —— 分太细就没人肯填了。")
        verdict = st.radio("哪里不对", kblib.VERDICTS, index=None,
                           horizontal=True, key="flag_verdict")
        note = st.text_area(
            "补充一句（选「其他」必填）",
            placeholder="例：这个客户问的是预售款，答案说的是普通款；"
                        "或：引用的是 P3，但政策已经改成 P7 了",
            height=90, key="flag_note")
        if st.button("提交纠错", key="flag_btn"):
            if not verdict:
                st.warning("先选一个「哪里不对」")
            elif verdict.startswith("其他") and not note.strip():
                st.warning("选「其他」要写一句，否则运维不知道怎么处理")
            else:
                tags = [kblib.parse_snippet(c.get("snippet"))[2] for c in cites]
                kblib.append_flag(question, kblib.plain_text(answer), conf, tags,
                                  note, verdict)
                st.success("已提交，状态是「待处理」。")
                st.caption("运维会在侧栏的「📝 纠错审批」里看到这条，"
                           "处理完状态会变成「已采纳」或「已忽略」。")
                st.caption("**不要在这里等** —— 先把客户的问题转人工，别凭印象回。")

