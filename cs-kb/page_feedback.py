# -*- coding: utf-8 -*-
"""页面：纠错审批。

客服在查询台点「这条不对」提交的东西，落在这里审。

**为什么要有这一页**：只在页面上留个"记下来"等于交出去就没人管 ——
反馈要有去处、有状态、有人签字，否则攒一百条也没人看一眼。

设计参考 `grounded-qa` 的做法（它的 `app/api/feedback.py` + `answer_feedback` 表）：
判定只分三类、提交时服务端存快照、采纳后从反馈长出一份草稿文档。
我们只借这两个判断，没拷代码；存储仍是本地 CSV（D-009 明确不写库）。

**这里不改知识库。** 采纳只是"认为这条要修"；真正改语料要去「知识库管理」页：
删旧 → 灌新 → 回归。顺序反了就是新旧并存。
"""
import os
import sys

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kblib  # noqa: E402

st.title("📝 纠错审批")
st.caption(
    "客服提交的「这条不对」都在这里。**采纳不等于改好了** —— "
    "采纳之后还得去「知识库管理」页改语料、重灌、跑回归，链条才算走完。"
)

counts, total = kblib.flag_counts()
c1, c2, c3, c4 = st.columns(4)
c1.metric("待处理", counts.get(kblib.PENDING, 0))
c2.metric("已采纳", counts.get(kblib.ADOPTED, 0))
c3.metric("已忽略", counts.get(kblib.IGNORED, 0))
c4.metric("总计", total)

if total == 0:
    st.info(
        "还没有任何纠错。客服在「🔎 客服查询台」查到不对劲的答案时，"
        "结果下方有个「这条不对？提交纠错」。"
    )
    st.stop()

rows = kblib.read_flags()
pending = [r for r in rows if r["状态"] == kblib.PENDING]
done = [r for r in rows if r["状态"] != kblib.PENDING]

tab1, tab2 = st.tabs(["待处理（%d）" % len(pending), "已处理（%d）" % len(done)])

with tab1:
    if not pending:
        st.success("没有待处理的。")
    for r in pending:
        with st.container(border=True):
            st.markdown("**%s** ｜ `%s` ｜ 提交于 %s"
                        % (r["判定"] or "（没选判定）", r["id"], r["时间"]))

            st.markdown("**客户问的**：%s" % (r["问题"] or "（空）"))
            st.markdown("**当时给的答案**：")
            st.markdown("> " + (r["答案"] or "（空）").replace("\n", "\n> "))
            st.caption("当时引用了：%s ｜ 置信度 %s"
                       % (r["引用"] or "（无引用）", r["置信度"]))
            if r["备注"]:
                st.info("坐席备注：" + r["备注"])

            note = st.text_input("处理备注（采纳可不填，忽略建议写一句为什么）",
                                 key="hn_%s" % r["id"])

            b1, b2, b3 = st.columns([1, 1, 2])
            with b1:
                if st.button("采纳：这条要修", key="ad_%s" % r["id"], type="primary"):
                    kblib.update_flag(r["id"], kblib.ADOPTED, note)
                    st.rerun()
            with b2:
                if st.button("忽略：不用改", key="ig_%s" % r["id"]):
                    kblib.update_flag(r["id"], kblib.IGNORED, note)
                    st.rerun()
            with b3:
                st.download_button(
                    "下载成一条 FAQ 草稿（先改再用）",
                    data=kblib.flag_draft(r).encode("utf-8"),
                    file_name="faq-draft-%s.md" % r["id"],
                    mime="text/markdown",
                    key="dl_%s" % r["id"],
                    help="下下来改成能核对的事实，再粘进 catalog/faq.md",
                )

with tab2:
    if not done:
        st.info("还没有处理过的记录。")
    else:
        st.dataframe(
            [{"id": r["id"], "状态": r["状态"], "判定": r["判定"], "问题": r["问题"],
              "提交于": r["时间"], "处理于": r["处理时间"], "处理备注": r["处理备注"]}
             for r in reversed(done)],
            width="stretch", hide_index=True,
        )

st.divider()
st.markdown(
    "**采纳之后还要做三步，否则等于没做：**\n\n"
    "1. 把改好的内容写进 `catalog/faq.md` 或 `policy.md`；\n"
    "2. 去「🗄️ 知识库管理」：**先删旧的，再灌新的**（不删就新旧并存）；\n"
    "3. 跑一次回归 `run_eval.py`，掉 2 条以上要回滚。"
)

