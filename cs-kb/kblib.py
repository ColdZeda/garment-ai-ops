# -*- coding: utf-8 -*-
"""三个页面共用的小工具：读配置、登录、调 API、连库、解析引用。

**密码只从工作区根的 `llm.env` 读**，不写进代码、不写进文档、不打印。
配置项：`POSTGRES_PASSWORD`（库）、`ADMIN_PASSWORD`（API 登录）。
库的 db / user 从 `cs-kb/deploy/kb.env` 读；主机端口用本机映射的 55433。
"""
import csv
import io
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid

API = os.environ.get("KB_API", "http://localhost:8081/api/v1")
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
WORKSPACE = os.path.dirname(REPO)
FLAGS_CSV = os.path.join(HERE, "flags.csv")


def load_env(path):
    """极简 .env 读取，不引第三方库。"""
    cfg = {}
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    cfg[k.strip()] = v.strip()
    return cfg


def secrets():
    """只读工作区根的 llm.env，找不到就返回空（页面自行报错）。"""
    return load_env(os.path.join(WORKSPACE, "llm.env"))


def kb_conf():
    return load_env(os.path.join(HERE, "deploy", "kb.env"))


# ---------------------------------------------------------------- API

def api_login(email=None):
    pw = secrets().get("ADMIN_PASSWORD")
    if not pw:
        raise RuntimeError("工作区根的 llm.env 里没有 ADMIN_PASSWORD")
    email = email or os.environ.get("KB_EMAIL", "kb-admin@local")
    form = urllib.parse.urlencode({"username": email, "password": pw}).encode()
    req = urllib.request.Request(API + "/auth/login", data=form,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)["access_token"]
    except urllib.error.HTTPError as e:
        raise RuntimeError("登录失败 HTTP %s：密码或邮箱不对" % e.code)
    except urllib.error.URLError as e:
        raise RuntimeError("连不上 %s（服务栈没起来？）%s" % (API, e))


def api_get(token, path):
    req = urllib.request.Request(API + path)
    req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def api_docs(token):
    """GET /documents 可能返回数组，也可能包一层，统一成 list[dict]。"""
    data = api_get(token, "/documents")
    if isinstance(data, list):
        return data
    for key in ("items", "documents", "results"):
        if isinstance(data.get(key), list):
            return data[key]
    return []


def api_upload(token, filename, content, content_type="text/markdown"):
    """走 API 上传：自动按 content_hash 去重 + 入队切块 + 向量化。"""
    boundary = "----kb" + uuid.uuid4().hex
    body = b"".join([
        b"--" + boundary.encode() + b"\r\n",
        ('Content-Disposition: form-data; name="file"; filename="%s"\r\n' % filename).encode(),
        ("Content-Type: %s\r\n\r\n" % content_type).encode(),
        content,
        b"\r\n--" + boundary.encode() + b"--\r\n",
    ])
    req = urllib.request.Request(API + "/documents", data=body, method="POST")
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("Content-Type", "multipart/form-data; boundary=" + boundary)
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)


def api_ask(token, question):
    """建一个新会话问一句。接口是 SSE：先 sources，再逐块 delta。

    每次问都新建会话 —— 这是**故意的**：客服查的是独立问题，
    带上上一句的上下文只会串味（多轮不在设计里，见 plan D-009）。
    """
    req = urllib.request.Request(API + "/conversations", data=b"{}", method="POST",
                                 headers={"Authorization": "Bearer " + token,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        cid = json.load(r)["id"]

    body = json.dumps({"question": question}).encode()
    req = urllib.request.Request(API + "/conversations/%s/messages" % cid, data=body,
                                 method="POST",
                                 headers={"Authorization": "Bearer " + token,
                                          "Content-Type": "application/json"})
    meta, parts, event = {}, [], None
    with urllib.request.urlopen(req, timeout=180) as resp:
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


# ---------------------------------------------------------------- 引用解析

CITE_MARK = re.compile(r"\[\d+\]")


def strip_citations(text):
    """去掉正文里的 [1] [2] 标记 —— 客服复制给客户时不能带这个。

    顺带把标记留下的多余空格和空行收一下：`[1]` 前后常有空格，
    删完会变成"句号 空格 句号"这种。
    """
    t = CITE_MARK.sub("", text or "")
    t = re.sub(r"[ \t]+([，。；：！？、])", r"\1", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def plain_text(text):
    """给客户看的纯文本：去引用标记，**再把 Markdown 记号摊平**。

    模型输出里全是 `**加粗**`、`### 小标题`、`- 列表`。直接粘贴到千牛/飞鸽里，
    星号和井号会原样带过去。客服要的是能直接发出去的字，不是 Markdown 源码。
    """
    t = strip_citations(text)
    t = re.sub(r"^\s{0,3}#{1,6}\s*", "", t, flags=re.M)      # 标题井号
    t = re.sub(r"\*\*([^*\n]+)\*\*", r"\1", t)               # **粗体**
    t = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", t)      # *斜体*
    t = re.sub(r"__([^_\n]+)__", r"\1", t)                   # __粗体__
    t = re.sub(r"`([^`\n]+)`", r"\1", t)                     # `行内代码`
    t = re.sub(r"\[([^\]\n]+)\]\([^)\n]+\)", r"\1", t)       # [文字](链接)
    t = re.sub(r"^\s*>\s?", "", t, flags=re.M)               # 引用块
    t = re.sub(r"[ \t]+$", "", t, flags=re.M)                # 行尾空格（删 [1] 留下的）
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def parse_snippet(snippet):
    """切块形如 `[catalog / FAQ > 七、退换 > Q21 · …] **答**：…`。

    返回 (面包屑, 正文, 短标签)。正文是块的全部内容 —— 客服要核对的就是它。
    """
    s = snippet or ""
    if s.startswith("[") and "]" in s:
        crumb, body = s[1:s.index("]")], s[s.index("]") + 1:].strip()
    else:
        crumb, body = "", s
    return crumb, body or s, label(crumb or s)


def label(text):
    """从面包屑里抠出可读标签：FAQ Q21 / 政策 P1。"""
    head = text.split("]")[0] if text.startswith("[") else text[:60]
    m = re.search(r"Q(\d+)", head)
    if m:
        return "FAQ Q%d" % int(m.group(1))
    m = re.search(r"P(\d+)", head)
    if m:
        return "政策 P%d" % int(m.group(1))
    return head.strip("[] ")[:40]


# ---------------------------------------------------------------- 「这条不对」

# 判定只分三类 —— 照 grounded-qa 的取舍（`app/db/models/feedback.py`：再多就没人肯填了）。
# 我们只借这个**设计判断**，没有拷它的代码；存储也仍走本地 CSV（D-009 明确不写库）。
VERDICTS = ["答案本身错了", "答案对但引用引错了", "其他（请在备注里写一句）"]

# 处理状态
PENDING, ADOPTED, IGNORED = "待处理", "已采纳", "已忽略"

FLAG_COLS = ["id", "时间", "问题", "答案", "置信度", "引用", "判定", "备注",
             "状态", "处理时间", "处理备注"]


def _new_id():
    from datetime import datetime
    import uuid
    return datetime.now().strftime("%m%d%H%M%S") + "-" + uuid.uuid4().hex[:4]


def append_flag(question, answer, confidence, cites, note, verdict=PENDING):
    """把一条纠错记到本地 CSV。**只落本地文件，不写库**（D-009）。

    问题 / 答案 / 引用都在**提交这一刻**由我们这边写进去，不信任前端补传 ——
    这点也是照它的做法（服务端按 id 现场取快照），只是我们的 id 换成了本地记录号。
    """
    from datetime import datetime
    new = not os.path.isfile(FLAGS_CSV)
    with open(FLAGS_CSV, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FLAG_COLS)
        if new:
            w.writeheader()
        w.writerow({
            "id": _new_id(),
            "时间": datetime.now().isoformat(timespec="seconds"),
            "问题": question,
            "答案": answer,
            "置信度": "%.4f" % (confidence or 0),
            "引用": " / ".join(cites),
            "判定": verdict,
            "备注": note,
            "状态": PENDING,
            "处理时间": "",
            "处理备注": "",
        })
    return FLAGS_CSV


def read_flags():
    """读全部记录。老文件缺列时补默认值，不抛异常。"""
    if not os.path.isfile(FLAGS_CSV):
        return []
    rows = []
    with open(FLAGS_CSV, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            row = {c: (r.get(c) or "") for c in FLAG_COLS}
            if not row["id"]:
                row["id"] = _new_id()
            if row["状态"] not in (PENDING, ADOPTED, IGNORED):
                row["状态"] = PENDING
            rows.append(row)
    return rows


def update_flag(flag_id, status, handler_note=""):
    """改一条的状态。CSV 没有并发写，本机单用户够用；整表重写一遍。"""
    from datetime import datetime
    rows = read_flags()
    hit = 0
    for r in rows:
        if r["id"] == flag_id:
            r["状态"] = status
            r["处理备注"] = handler_note or r.get("处理备注", "")
            r["处理时间"] = datetime.now().isoformat(timespec="seconds")
            hit += 1
    if not hit:
        return 0
    with open(FLAGS_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FLAG_COLS)
        w.writeheader()
        w.writerows(rows)
    return hit


def flag_counts():
    rows = read_flags()
    c = {PENDING: 0, ADOPTED: 0, IGNORED: 0}
    for r in rows:
        c[r["状态"]] = c.get(r["状态"], 0) + 1
    return c, len(rows)


def flag_draft(row):
    """把一条反馈转成一条 FAQ 草稿 —— 给人改，不自动进语料。"""
    q = (row.get("问题") or "").strip()
    a = (row.get("答案") or "").strip()
    note = (row.get("备注") or "").strip()
    return (
        "### Q__ · %s\n\n"
        "（把下面这段改准：事实要能在 policy.md 或尺码表里找到依据，"
        "拿不准的删掉，别留推测）\n\n"
        "%s\n\n"
        "> 依据：`policy.md` P__\n"
        "> 来源：纠错反馈 %s（%s）%s\n"
        % (q, a, row.get("id", ""), row.get("判定", ""),
           ("\n> 坐席备注：" + note) if note else "")
    )


# ---------------------------------------------------------------- 数据库

def db_connect():
    """直连本机映射端口的 PostgreSQL。只在管理页用，且页面强制只监听 127.0.0.1。"""
    import psycopg2
    s, kb = secrets(), kb_conf()
    pw = s.get("POSTGRES_PASSWORD")
    if not pw:
        raise RuntimeError("工作区根的 llm.env 里没有 POSTGRES_PASSWORD")
    return psycopg2.connect(
        host=os.environ.get("KB_PG_HOST", "127.0.0.1"),
        port=int(os.environ.get("KB_PG_PORT", "55433")),
        dbname=kb.get("POSTGRES_DB", "garment_qa"),
        user=kb.get("POSTGRES_USER", "garment"),
        password=pw,
        connect_timeout=10,
    )


def db_overview():
    """文档清单 + 各自块数 + 总块数。一次查完，减少往返。"""
    sql = """
        SELECT d.id::text, d.filename, d.status, d.created_at,
               count(c.id) AS chunks, coalesce(d.error_message, '') AS err
        FROM documents d
        LEFT JOIN chunks c ON c.document_id = d.id
        GROUP BY d.id
        ORDER BY d.created_at
    """
    with db_connect() as conn, conn.cursor() as cur:
        cur.execute(sql)
        docs = [{"id": r[0], "filename": r[1], "status": r[2],
                 "created_at": r[3], "chunks": r[4], "error": r[5]} for r in cur.fetchall()]
        cur.execute("SELECT count(*) FROM chunks")
        total = cur.fetchone()[0]
    return docs, total


def db_delete_document(doc_id):
    """删一份文档。chunks 靠 `ON DELETE CASCADE` 连带删掉（已验证）。"""
    with db_connect() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM documents WHERE id = %s", (doc_id,))
        n = cur.rowcount
        conn.commit()
    return n


def db_delete_preview(doc_id):
    """删除**前**的只读查询：这条 id 到底命中几份文档、几块。一行都不改。"""
    sql = """
        SELECT d.filename,
               (SELECT count(*) FROM documents d2 WHERE d2.id = d.id)           AS docs,
               (SELECT count(*) FROM chunks c WHERE c.document_id = d.id)      AS chunks,
               (SELECT count(*) FROM chunks)                                   AS total
        FROM documents d WHERE d.id = %s
    """
    with db_connect() as conn, conn.cursor() as cur:
        cur.execute(sql, (doc_id,))
        r = cur.fetchone()
    if not r:
        return None
    return {"filename": r[0], "docs": r[1], "chunks": r[2], "total": r[3]}
