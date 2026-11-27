# -*- coding: utf-8 -*-
"""配置加载：模型接入、字段映射、样例对话、场景表。"""
import os
from dataclasses import dataclass, field

import yaml
from dotenv import dotenv_values

WORKSPACE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROMPTS_DIR = os.path.join(REPO, "prompts")
DEFAULT_ENV = os.path.join(WORKSPACE, "llm.env")

# 场景键 -> (提示词文件, 中文名, 是否需要对话输入)
# 只保留 3 个场景（标题 / 五点 / 详情）。原 04–08 已删除，理由见 docs/plan-changes.md D-009。
# "是否需要对话输入" 这一位保留不动：现在三项都是 False，但它是场景表的既有语义，
# 删掉它就要连带改 build_prompt 的分支逻辑，那是另一件事（D-009 明确不顺手做）。
SCENES = {
    "title": ("01-title.md", "标题", False),
    "bullets": ("02-bullets.md", "五点", False),
    "detail": ("03-detail.md", "详情", False),
}

# spu.csv 的品类 -> 提示词里的品类分支标题
CATEGORY_BRANCH = {
    "针织开衫": "针织",
    "毛衣": "针织",
    "外套": "外套",
    "裤装": "下装",
    "裙装": "下装",
    "T恤衬衫": "上装基础",
}

BRAND_TONE = (
    "干净、克制、说人话。不吹、不堆形容词；只给可核对的事实（面料成分、克重、版型、尺码、洗护），"
    "不承诺效果，不制造焦虑。像门店里那个懂货但不推销的店员。"
)


@dataclass
class Settings:
    base_url: str
    api_key: str
    model: str
    price_in: float
    price_out: float
    currency: str = "CNY"
    price_date: str = ""
    workers: int = 4
    min_interval: float = 0.2
    timeout: float = 120.0
    max_attempts: int = 4
    reasoning_effort: str = "none"
    extra: dict = field(default_factory=dict)


def load_env(path=None):
    p = path or os.environ.get("GARMENT_ENV") or DEFAULT_ENV
    if not os.path.isfile(p):
        raise SystemExit("找不到模型配置: %s（模板见 %s）" % (p, os.path.join(REPO, ".env.example")))
    cfg = dotenv_values(p)
    need = ["LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"]
    miss = [k for k in need if not cfg.get(k)]
    if miss:
        raise SystemExit("配置缺项: %s" % ", ".join(miss))
    if "REPLACE" in cfg["LLM_API_KEY"]:
        raise SystemExit("LLM_API_KEY 还是占位符，请先填入真实 key")
    eff = (cfg.get("LLM_REASONING_EFFORT") or "none").strip()
    if eff.lower() == "off":
        eff = ""
    return Settings(
        base_url=cfg["LLM_BASE_URL"].rstrip("/"),
        api_key=cfg["LLM_API_KEY"],
        model=cfg["LLM_MODEL"],
        price_in=float(cfg.get("LLM_PRICE_INPUT_PER_MTOK") or 0),
        price_out=float(cfg.get("LLM_PRICE_OUTPUT_PER_MTOK") or 0),
        currency=cfg.get("LLM_PRICE_CURRENCY") or "CNY",
        price_date=cfg.get("LLM_PRICE_DATE") or "",
        reasoning_effort=eff,
    )


def load_export_map():
    p = os.path.join(os.path.dirname(__file__), "export-map.yaml")
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_cases():
    """样例对话。06/07/08 三个场景删除后已经没有调用方，文件也一并删了。

    这里故意不删函数、只加"文件不在就返回空表"的容错：
    ① `Runner.__init__` 无条件调它，删函数就得改 Runner（属于 dialogue 分支机制，D-009 不许顺手动）；
    ② 别人只拷走 `pipeline/` 不带 yaml 时，不会抛 FileNotFoundError。
    """
    p = os.path.join(os.path.dirname(__file__), "cases.yaml")
    if not os.path.isfile(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}
