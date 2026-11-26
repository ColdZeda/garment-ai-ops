# -*- coding: utf-8 -*-
"""提示词模板：从 prompts/*.md 里抽出骨架与品类分支，做变量替换。"""
import hashlib
import os
import re

from .config import CATEGORY_BRANCH, PROMPTS_DIR

VAR_RE = re.compile(r"\{\{([^}]+)\}\}")
FENCE_RE = re.compile(r"```(?:text)?\s*\n(.*?)```", re.S)


def _read(name):
    p = os.path.join(PROMPTS_DIR, name)
    if not os.path.isfile(p):
        raise SystemExit("提示词文件不存在: " + p)
    with open(p, encoding="utf-8") as f:
        return f.read()


def _section(md, heading):
    """截取某个二级标题到下一个二级标题之间的内容。

    标题允许带后缀（如「## 品类分支（替换上面的…）」），所以按前缀匹配、不要求行尾。
    """
    m = re.search(r"^##\s*" + re.escape(heading), md, re.M)
    if not m:
        return ""
    rest = md[m.end():]
    nxt = re.search(r"^##\s+", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def _first_fence(text):
    m = FENCE_RE.search(text)
    return m.group(1) if m else None


def extract_skeleton(md):
    """通用骨架：## 通用骨架 下的第一个围栏块。"""
    sec = _section(md, "通用骨架（整段复制）") or _section(md, "通用骨架")
    if not sec:
        # 07 的标题带「（整段复制）」以外的变体时兜底：全文第一个围栏块
        sec = md
    tpl = _first_fence(sec)
    if not tpl:
        raise SystemExit("提示词里找不到骨架代码块")
    return tpl


def extract_branches(md):
    """品类分支：### 标题 下的围栏块，返回 {分支名: 模板文本}。"""
    sec = _section(md, "品类分支")
    out = {}
    if not sec:
        return out
    parts = re.split(r"^###\s+", sec, flags=re.M)
    for part in parts[1:]:
        title = part.splitlines()[0].strip()
        block = _first_fence(part)
        if block:
            key = re.sub(r"（.*?）", "", title).strip()
            out[key] = block
    return out


def load_template(name):
    """返回 (骨架, {分支: 文本}, 模板哈希)。"""
    md = _read(name)
    skeleton = extract_skeleton(md)
    branches = extract_branches(md)
    digest = hashlib.sha256((skeleton + repr(sorted(branches.items()))).encode("utf-8")).hexdigest()[:12]
    return skeleton, branches, digest


BRANCH_PLACEHOLDER = re.compile(r"^（见下方对应分支.*?）\s*$", re.M)


def compose(skeleton, branches, category):
    """把骨架里的品类占位换成对应分支；没有占位就不动。"""
    if not BRANCH_PLACEHOLDER.search(skeleton):
        return skeleton
    name = CATEGORY_BRANCH.get(category, "上装基础")
    block = branches.get(name)
    if not block:
        # 找不到分支就填一句最保守的约束，而不是让占位符原样进 prompt
        block = "按输入字段如实描述，不添加任何没有依据的属性。"
    return BRANCH_PLACEHOLDER.sub(block.strip(), skeleton)


def render(template, values):
    """替换 {{变量}}；返回 (文本, 缺失变量列表)。"""
    missing = []

    def sub(m):
        k = m.group(1).strip()
        v = values.get(k)
        if v is None or str(v).strip() == "":
            missing.append(k)
            return ""
        return str(v)

    return VAR_RE.sub(sub, template), sorted(set(missing))
