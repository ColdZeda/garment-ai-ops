# -*- coding: utf-8 -*-
"""知识库管理页（Streamlit）—— **只在本机跑**。

为什么要有这一页：`grounded-qa` 的 API 只有 `GET` / `POST /api/v1/documents`，
**没有 DELETE、没有 PUT**。而语料必须能改：政策变了旧版得下架，
否则新旧两版并存，客服可能答出已经作废的说法（实测过，见 `docs/phases/m8b.md`）。
所以删除走**直连数据库**；上传仍走 API（去重 + 入队切块都由它做）。

三条硬约束（D-009 / plan-changes）：
1. **只监听 127.0.0.1** —— 这个页面手里有数据库密码。没按这个地址启动就拒绝服务；
2. **删除没有撤销** —— 先只读查询把"要删几份、几块"显示出来，再两步确认；
3. 绕过 API 改库之后问答服务会不会读到旧数据 —— 已实测，结论见 README。

启动（**地址参数不能省**）：
    .\\.venv-embed\\Scripts\\streamlit.exe run repo\\cs-kb\\admin.py ^
        --server.port 8502 --server.address 127.0.0.1
"""
import os
import sys

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kblib  # noqa: E402

BASELINE = 52          # faq 41 + policy 11
BASELINE_NOTE = "FAQ 41 + 政策 11"

st.set_page_config(page_title="知识库管理", page_icon="🗄️", layout="wide")

# ---------------------------------------------------------------- 本机绑定闸门
addr = st.get_option("server.address")
if addr not in ("127.0.0.1", "localhost"):
    st.error(
        "**拒绝服务：这个页面没有绑定到本机回环地址。**\n\n"
        "当前 `server.address = %r`。它手里有数据库密码，只能本机开。\n\n"
        "请按下面的方式启动（`--server.address` 不能省）：" % (addr,)
    )
    st.code(
        "cd E:\\projects\\garment-ai-ops\n"
        ".\\.venv-embed\\Scripts\\streamlit.exe run repo\\cs-kb\\admin.py "
        "--server.port 8502 --server.address 127.0.0.1",
        language="powershell",
    )
    st.stop()

st.title("🗄️ 知识库管理")
st.caption("**只在本机开。删除不可撤销。** 这个页面直接连数据库，所以不做登录、也不对外。")

# ---------------------------------------------------------------- 概览
try:
    docs, total = kblib.db_overview()
    db_err = None
except Exception as e:  # noqa: BLE001
    docs, total, db_err = [], 0, str(e)

if db_err:
    st.error(
        "连不上数据库：%s\n\n服务栈起来了吗？\n" % db_err
    )
    st.code("cd repo\\cs-kb\\deploy; docker compose up -d", language="powershell")
    st.stop()

c1, c2, c3 = st.columns(3)
c1.metric("文档数", len(docs))
c2.metric("总块数", total, delta=("基线 %d" % BASELINE) if total != BASELINE else None,
          delta_color="off")
c3.metric("基线", BASELINE, help="正常状态 = %s" % BASELINE_NOTE)

if total == BASELINE:
    st.success("总块数 %d，正好等于基线（%s）。" % (total, BASELINE_NOTE))
elif total > BASELINE:
    st.warning(
        "总块数 **%d**，比基线多 %d 块。多半是**同一份文件改过又重新灌了一次**——"
        "旧的块不会被自动替换，新旧两版会同时存在。往下滚到「删除」把旧的那份删掉。"
        % (total, total - BASELINE)
    )
else:
    st.error(
        "总块数 **%d**，比基线少 %d 块。说明有语料没灌进去（常见：删了旧的、忘了灌新的）。"
        % (total, BASELINE - total)
    )

# ---------------------------------------------------------------- 文档列表
st.subheader("文档清单")

if not docs:
    st.info("库里还没有文档。往下滚到「上传」，先灌 `catalog/faq.md` 和 `catalog/policy.md`。")
else:
    rows = [{
        "文件名": d["filename"],
        "状态": d["status"],
        "块数": d["chunks"],
        "创建时间": d["created_at"].strftime("%Y-%m-%d %H:%M:%S") if d["created_at"] else "",
        "id": d["id"],
        "错误": d["error"][:60],
    } for d in docs]
    st.dataframe(rows, use_container_width=True, hide_index=True)
    bad = [d for d in docs if d["status"] != "ready"]
    if bad:
        st.error(
            "有 %d 份文档不是 `ready`：%s。`failed` 看「错误」列，多半是文件不是 UTF-8。"
            % (len(bad), "、".join(d["filename"] for d in bad))
        )

# ---------------------------------------------------------------- 上传
st.divider()
st.subheader("上传一份文档")

st.caption(
    "**上传走 API，不走库。** 理由：按 `content_hash` 去重、入队、切块、向量化全在它的 worker 里，"
    "直连库就得把切块和 embedding 重写一遍 —— 那正是我们不做的事（plan §3.5「不写检索逻辑」）。"
    "只有删除走直连库，因为它压根没有这个接口。"
)

up = st.file_uploader("选一个 .md 或 .txt（UTF-8）", type=["md", "txt", "markdown"])
if up is not None:
    raw = up.getvalue()
    st.caption("文件名 `%s` · %d 字节" % (up.name, len(raw)))
    if st.button("上传并等它切块完成", type="primary"):
        try:
            token = kblib.api_login()
        except Exception as e:  # noqa: BLE001
            st.error(str(e))
            st.stop()
        try:
            with st.spinner("上传中…"):
                doc = kblib.api_upload(token, up.name, raw)
            doc_id = doc.get("id")
            st.info("已提交，文档 id `%s`，等 worker 切块…" % doc_id)
            status = None
            for _ in range(60):          # 最多等 3 分钟
                cur = next((d for d in kblib.api_docs(token) if d.get("id") == doc_id), None)
                if cur and cur.get("status") in ("ready", "failed"):
                    status = cur.get("status")
                    break
                import time
                time.sleep(3)
            if status == "ready":
                docs2, total2 = kblib.db_overview()
                st.success("切块完成。现在总块数 %d（基线 %d）。" % (total2, BASELINE))
                st.caption("**注意**：如果这份文件以前灌过、内容又改过，旧的块还在 —— 去下面删掉旧的。")
            elif status == "failed":
                st.error("切块失败，去 `docker logs gk-worker` 看错误。")
            else:
                st.warning("等了 3 分钟还没 ready，去 `docker logs gk-worker` 看卡在哪。")
        except Exception as e:  # noqa: BLE001
            st.error("上传失败：%s" % e)

# ---------------------------------------------------------------- 删除
st.divider()
st.subheader("删除一份文档")

st.caption(
    "**没有撤销。** 删文档时它的块会由数据库的 `ON DELETE CASCADE` 一起删掉，干净无残留（已验证）。"
    "下面是两步确认，第一步只是把「将删掉什么」算给你看，一行都不改。"
)

if not docs:
    st.info("没有可删的文档。")
else:
    labels = {("%s  ·  %s 块  ·  %s" % (d["filename"], d["chunks"], d["id"][:8])): d["id"]
              for d in docs}
    pick = st.selectbox("选一份", list(labels.keys()), index=None, placeholder="选一份文档…")

    if "pending_del" not in st.session_state:
        st.session_state.pending_del = None

    if pick:
        doc_id = labels[pick]
        pv = kblib.db_delete_preview(doc_id)
        if pv is None:
            st.warning("这份文档已经不在库里了，刷新一下。")
        else:
            st.markdown(
                "**将删除**：`%s`\n\n"
                "- 文档 **%d** 份\n"
                "- 连带删掉 **%d** 块\n"
                "- 删完总块数：**%d → %d**（基线 %d）"
                % (pv["filename"], pv["docs"], pv["chunks"], pv["total"],
                   pv["total"] - pv["chunks"], BASELINE)
            )
            if pv["chunks"] == 0:
                st.caption("这份文档没有块（可能切块失败了），删它不影响检索结果。")

            if st.session_state.pending_del != doc_id:
                if st.button("第一步：我要删这份"):
                    st.session_state.pending_del = doc_id
                    st.rerun()
            else:
                st.error(
                    "**最后确认**：真的要删 `%s` 和它的 %d 块吗？删完没法恢复，"
                    "只能改好文件重灌。" % (pv["filename"], pv["chunks"])
                )
                c1, c2 = st.columns([1, 3])
                with c1:
                    if st.button("确认删除", type="primary"):
                        n = kblib.db_delete_document(doc_id)
                        st.session_state.pending_del = None
                        _, t2 = kblib.db_overview()
                        st.success("删了 %d 份文档，现在总块数 %d（基线 %d）。" % (n, t2, BASELINE))
                        st.caption("问答服务下次查询就读不到它了 —— 这一条已实测，见 README。")
                        st.rerun()
                with c2:
                    if st.button("取消"):
                        st.session_state.pending_del = None
                        st.rerun()
