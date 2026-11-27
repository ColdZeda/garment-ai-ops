# -*- coding: utf-8 -*-
"""客服知识库工作台 —— 唯一入口。

三个页面放在同一个应用里，左边侧栏点着切换：

- **客服查询台**（`page_query.py`）：查依据、看引用原文、复制回复、提交纠错
- **纠错审批**（`page_feedback.py`）：处理客服提交的纠错，采纳 / 忽略 / 下载 FAQ 草稿
- **知识库管理**（`page_admin.py`）：文档清单、上传、删除（两步确认）、总块数

为什么不再拆成两个端口：用户要的是"打开一个地方、点着用"。拆开的唯一理由是
"管理页手里有数据库密码"，但既然它们都在同一个进程里，**闸门就该管整个应用** ——
所以入口处统一检查：不是本机回环地址就拒绝服务。

本机跑（**`--server.address` 不能省**，省了它会绑到所有网卡）：

    .\\.venv-embed\\Scripts\\streamlit.exe run repo\\cs-kb\\app.py ^
        --server.port 8501 --server.address 127.0.0.1
"""
import os
import sys

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

st.set_page_config(page_title="客服知识库工作台", page_icon="🧵", layout="wide")

# ---------------------------------------------------------------- 本机闸门
# 这个进程里有一个页面拿着数据库密码，所以整个应用只许在本机开。
# 不写 `--server.address` 时 Streamlit 会绑到 0.0.0.0（实测会广播出局域网地址和外网地址），
# 闸门挡住内容，但端口仍然在监听 —— 启动命令里的参数和省不掉是一回事。
addr = st.get_option("server.address")
if addr not in ("127.0.0.1", "localhost"):
    st.error(
        "**拒绝服务：这个应用没有绑定到本机回环地址。**\n\n"
        "当前 `server.address = %r`。里面的「知识库管理」页手里有数据库密码，只能本机开。"
        % (addr,)
    )
    st.code(
        "cd E:\\projects\\garment-ai-ops\n"
        ".\\.venv-embed\\Scripts\\streamlit.exe run repo\\cs-kb\\app.py "
        "--server.port 8501 --server.address 127.0.0.1",
        language="powershell",
    )
    st.stop()

nav = st.navigation({
    "工作台": [
        st.Page("page_query.py", title="客服查询台", icon="🔎", default=True),
        st.Page("page_feedback.py", title="纠错审批", icon="📝"),
        st.Page("page_admin.py", title="知识库管理", icon="🗄️"),
    ]
})
nav.run()
