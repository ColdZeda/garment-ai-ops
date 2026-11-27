# -*- coding: utf-8 -*-
"""从 `catalog/` 的 CSV 生成可灌进知识库的 markdown。

**为什么要有这一步**：知识库只能灌 `.md` / `.txt`，而尺码表和商品资料是 CSV。
plan §3.5 的产出里本来就有 `corpus\\`（分块 + 元数据），之前跳过了，
直接灌了 `faq.md` / `policy.md`，结果尺码表和 30 款商品的事实查不到。

切块规则是**按标题切、带面包屑**（`## 一节 = 一块`），所以这里刻意让
「一个品类一节」「一款商品一节」，块大小都远小于 `CHUNK_SIZE=500`。

    python repo\\cs-kb\\corpus\\build.py

生成两份，**都进 git**：灌进库里的东西要能对着看，不能只有脚本没有产物。
改过 `catalog/` 的 CSV 之后要重跑、重新灌（先删旧文档再灌，见 README）。

### 刻意不放进去的三列

| 列 | 为什么不放 |
|---|---|
| `卖点关键词` | 是**文案输入**，不是对客事实。里面混着"显瘦""垂坠""透气"这类要人复核的措辞，灌进知识库，模型会拿它当事实讲给客户 |
| `禁用宣称` | 是**写文案的禁令**，列的是"抗菌/免烫"这类**不许出现**的词。放进语料，检索到这一条反而会诱导模型答"这款是抗菌的"——正好答反 |
| `sku.csv`（库存/断码） | 450 行、每天都在变。灌进去明天就是错的。断码怎么处理在 `policy.md` P6，那个不变 |
"""

import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
CATALOG = os.path.join(REPO, "catalog")
OUT = HERE


def rows(name):
    with open(os.path.join(CATALOG, name), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def build_size_chart():
    """一个品类一节。节内是一张表 —— 客服问"我 165 / 50 穿什么码"要能一次看全。"""
    sc = rows("size-chart.csv")
    by_cat = {}
    for r in sc:
        by_cat.setdefault(r["品类"], []).append(r)

    out = [
        "# 尺码表（成衣尺寸，单位 cm）",
        "",
        "> 自建样例数据，来源 `catalog/size-chart.csv`。**这是尺码的权威口径**；",
        "> FAQ 里复述的数字以本文件为准，两处不一致时以本文件为准。",
        "> 「建议身高体重」是参考区间，不是硬性门槛。",
        "",
    ]
    for cat, items in by_cat.items():
        out.append("## %s 尺码表（%d 码）" % (cat, len(items)))
        out.append("")
        out.append("| 尺码 | 衣长 | 胸围 | 腰围 | 肩宽 | 袖长 | 建议身高体重 |")
        out.append("|---|---|---|---|---|---|---|")
        for r in items:
            out.append("| %s | %s | %s | %s | %s | %s | %s |" % (
                r["尺码"], r["衣长"], r["胸围"], r["腰围"],
                r["肩宽"], r["袖长"], r["建议身高体重"]))
        out.append("")

    path = os.path.join(OUT, "kb-size-chart.md")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))
    return path, len(by_cat)


def build_products():
    """一款一节。只写硬事实；卖点与禁用词故意不收（见文件头）。"""
    spu = rows("spu.csv")
    out = [
        "# 商品资料（%d 款）" % len(spu),
        "",
        "> 自建样例数据，来源 `catalog/spu.csv`。**面料成分、克重、版型、洗护以本文件为准。**",
        "> 这些是商品本身的客观规格，不包含卖点和促销信息。",
        "",
    ]
    for r in spu:
        out.append("## %s %s" % (r["款号"], r["名称"]))
        out.append("")
        # 款号在标题里已经有（会进面包屑），这里**再写一遍正文首行**。
        # 原因：30 款的正文结构几乎一样，只靠面包屑里的款号区分，检索容易串到隔壁款；
        # 把款号和名称顶到正文最前面，能明显抬高精确匹配的分数。
        out.append("**%s %s**（%s / %s）" % (r["款号"], r["名称"], r["品类"], r["季节"]))
        out.append("")
        out.append("- 品类：%s ｜ 季节：%s" % (r["品类"], r["季节"]))
        out.append("- 面料成分：%s" % r["面料成分"])
        out.append("- 克重：%s g/m²" % r["克重"])
        out.append("- 版型：%s ｜ 领型：%s ｜ 袖长：%s" % (r["版型"], r["领型"], r["袖长"]))
        out.append("- 工艺：%s" % r["工艺"])
        out.append("- 洗涤方式：**%s**" % r["洗涤方式"])
        out.append("- 吊牌价：%s 元" % r["吊牌价"])
        out.append("")

    path = os.path.join(OUT, "kb-products.md")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))
    return path, len(spu)


def main():
    p1, n1 = build_size_chart()
    p2, n2 = build_products()
    for p, n, unit in ((p1, n1, "品类"), (p2, n2, "款")):
        size = os.path.getsize(p)
        print("%-22s %3d 个%s，%5d 字节" % (os.path.basename(p), n, unit, size))
    print("\n提示：块数 ≈ 标题数。灌完总块数应为 52 + %d + %d = %d 左右。"
          % (n1, n2, 52 + n1 + n2))


if __name__ == "__main__":
    main()
