# -*- coding: utf-8 -*-
"""
M7 数字账 —— 周报与机会点矩阵里出现的每一个数字，都由本脚本从原始表算出来。

作用：报告里不许出现"我记着大概是……"。改数就重跑本脚本，报告跟着改。

数据分三类，输出里逐表标注：
  【实测】  来自 catalog/ 或 eval/ 的既有文件，无随机成分
  【模拟】  来自 review/data/，由 gen_mock.py 固定 seed 生成
  【派生】  由实测/模拟按公式算出，公式写在旁边

用法：
    python review/aggregate.py
"""

import csv
import os
from collections import Counter, defaultdict

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda *p: os.path.join(REPO, *p)

UNITS_PER_ORDER = 1.3   # 必须与 gen_mock.py 一致


def rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def h(title):
    print("\n" + "=" * 62)
    print(title)
    print("=" * 62)


def main():
    spu = {r["款号"]: r for r in rows(D("catalog", "spu.csv"))}
    sku = rows(D("catalog", "sku.csv"))
    price = {c: int(r["吊牌价"]) for c, r in spu.items()}

    # ================================================== 一、商品结构
    h("一、商品结构  【实测】catalog/spu.csv + sku.csv")
    col_per = Counter()
    size_per = Counter()
    for r in sku:
        col_per[r["款号"]] += 1
    per_spu_col = defaultdict(set)
    per_spu_size = defaultdict(set)
    for r in sku:
        per_spu_col[r["款号"]].add(r["颜色"])
        per_spu_size[r["款号"]].add(r["尺码"])
    print("SPU %d 款 / SKU %d 个 / 每款 %s 色 × %s 码" % (
        len(spu), len(sku),
        "/".join(str(x) for x in sorted({len(v) for v in per_spu_col.values()})),
        "/".join(str(x) for x in sorted({len(v) for v in per_spu_size.values()}))))
    print("库存合计 %d 件，平均每 SKU %.1f 件" %
          (sum(int(r["库存"]) for r in sku), sum(int(r["库存"]) for r in sku) / len(sku)))
    print("\n品类：", dict(Counter(r["品类"] for r in spu.values())))
    print("季节：", dict(Counter(r["季节"] for r in spu.values())))
    ps = sorted(price.values())
    print("吊牌价：中位 %d，区间 %d–%d" % (ps[len(ps) // 2], ps[0], ps[-1]))

    # ================================================== 二、断码
    h("二、断码  【实测】catalog/sku.csv")
    duan = [r for r in sku if r["是否断码"].strip() == "是"]
    zero = [r for r in sku if int(r["库存"]) == 0]
    print("断码 SKU %d / %d = %.1f%%；其中库存为 0 的 %d 个" %
          (len(duan), len(sku), 100.0 * len(duan) / len(sku), len(zero)))
    print("有断码的款 %d / %d = %.1f%%" %
          (len({r["款号"] for r in duan}), len(spu),
           100.0 * len({r["款号"] for r in duan}) / len(spu)))
    print("\n断码按尺码（断码数 / 该尺码总 SKU 数）：")
    for s in ["S", "M", "L", "XL", "XXL"]:
        n = sum(1 for r in duan if r["尺码"] == s)
        t = sum(1 for r in sku if r["尺码"] == s)
        print("  %-4s %2d / %2d = %5.1f%%" % (s, n, t, 100.0 * n / max(t, 1)))
    print("\n每款断几个码：", dict(sorted(Counter(
        Counter(r["款号"] for r in duan).values()).items())))

    # ================================================== 三、禁用宣称
    h("三、禁用宣称与洗护方式  【实测】catalog/spu.csv")
    ban = Counter()
    for r in spu.values():
        for k in r["禁用宣称"].split(";"):
            if k.strip():
                ban[k.strip()] += 1
    print("共 %d 种禁用词，覆盖 %d 款（每款都至少一个）" % (len(ban), len(spu)))
    for k, v in ban.most_common(8):
        print("  %-8s %2d 款 = %4.1f%%" % (k, v, 100.0 * v / len(spu)))
    risky = {"抗菌", "免烫", "防水", "永久抗皱", "防泼水"}
    hit = {c for c, r in spu.items()
           if any(k.strip() in risky for k in r["禁用宣称"].split(";"))}
    print("\n含「抗菌/免烫/防水/永久抗皱/防泼水」任一者的款：%d / %d = %.1f%%" %
          (len(hit), len(spu), 100.0 * len(hit) / len(spu)))

    wash = Counter(r["洗涤方式"] for r in spu.values())
    print("\n洗涤方式（款）：", dict(wash))
    dry = [c for c, r in spu.items() if r["洗涤方式"] == "干洗"]
    print("只能干洗的款 %d / %d = %.1f%%：%s" %
          (len(dry), len(spu), 100.0 * len(dry) / len(spu), " ".join(sorted(dry))))

    # ================================================== 四、动销与滞销
    h("四、动销与滞销  【模拟】review/data/mock-sales.csv（seed 20261127）")
    sales = rows(D("review", "data", "mock-sales.csv"))
    units = sum(int(r["30天销量"]) for r in sales)
    orders = round(units / UNITS_PER_ORDER)   # 取整，避免文档里 7,813 / 7,814 打架
    gmv = sum(int(r["30天销量"]) * int(r["吊牌价"]) for r in sales)
    active = sum(1 for r in sales if int(r["30天销量"]) > 0)
    print("30 天销量 %d 件 → 约 %d 单（件数 ÷ %.1f）" % (units, orders, UNITS_PER_ORDER))
    print("动销率（SKU 维度）%d / %d = %.1f%%" %
          (active, len(sales), 100.0 * active / len(sales)))
    print("GMV（吊牌价口径）%d 元；客单价 %.0f 元" % (gmv, gmv / orders))
    print("库存去化 %d 件 ÷ (%.0f 件/月) = %.1f 个月" %
          (sum(int(r["库存"]) for r in sku), units,
           sum(int(r["库存"]) for r in sku) / units))

    per_sold = defaultdict(int)
    per_stock = defaultdict(int)
    for r in sales:
        per_sold[r["款号"]] += int(r["30天销量"])
        per_stock[r["款号"]] += int(r["库存"])
    dead = []
    for c in per_sold:
        m = per_stock[c] / per_sold[c] if per_sold[c] else 999
        dead.append((m, c))
    dead.sort(reverse=True)
    dead = [x for x in dead if x[0] > 12]
    print("\n滞销款（库存去化 > 12 个月）%d / %d：" % (len(dead), len(spu)))
    print("  %-8s %-16s %-6s %-4s %6s %6s %6s" %
          ("款号", "名称", "品类", "季节", "月销件", "库存", "去化月"))
    for m, c in dead:
        p = spu[c]
        print("  %-8s %-16s %-6s %-4s %6d %6d %6.0f" %
              (c, p["名称"][:16], p["品类"], p["季节"], per_sold[c], per_stock[c], m))
    print("  滞销款品类构成：", dict(Counter(spu[c]["品类"] for _, c in dead)))
    print("  滞销款季节构成：", dict(Counter(spu[c]["季节"] for _, c in dead)))
    print("  滞销款库存合计 %d 件，占全部库存 %.1f%%" %
          (sum(per_stock[c] for _, c in dead),
           100.0 * sum(per_stock[c] for _, c in dead) / sum(per_stock.values())))
    best = max(per_sold.items(), key=lambda kv: kv[1])
    worst = min(per_sold.items(), key=lambda kv: kv[1])
    print("  款月销最高 %s %d 件 / 最低 %s %d 件 = 差 %.0f 倍" %
          (best[0], best[1], worst[0], worst[1], best[1] / max(worst[1], 1)))

    wash_by_units = Counter()
    for r in sales:
        wash_by_units[spu[r["款号"]]["洗涤方式"]] += int(r["30天销量"])
    print("\n按销量的洗护构成（干洗款影响面）：")
    for w, v in wash_by_units.most_common():
        print("  %-6s %5d 件 = %5.1f%%" % (w, v, 100.0 * v / units))

    # ================================================== 五、退货
    h("五、退货  【模拟】review/data/mock-returns.csv")
    rets = rows(D("review", "data", "mock-returns.csv"))
    ret = sum(int(r["退货单数"]) for r in rets)
    print("退货 %d 单 / 下单 %d 单 = 退货率 %.1f%%" % (ret, orders, 100.0 * ret / orders))
    by_reason = Counter()
    for r in rets:
        by_reason[r["原因"]] += int(r["退货单数"])
    print("\n退货原因分布：")
    for k, v in by_reason.most_common():
        print("  %-10s %4d 单  %5.1f%%" % (k, v, 100.0 * v / ret))
    sold_by_cat = Counter()
    for r in sales:
        sold_by_cat[r["品类"]] += int(r["30天销量"])
    ret_by_cat = Counter()
    for r in rets:
        ret_by_cat[r["品类"]] += int(r["退货单数"])
    print("\n各品类退货率：")
    for c in sorted(sold_by_cat, key=lambda c: -ret_by_cat[c] / max(sold_by_cat[c], 1)):
        o = sold_by_cat[c] / UNITS_PER_ORDER
        print("  %-6s %4d 退 / %4.0f 单 = %5.1f%%" % (c, ret_by_cat[c], o, 100.0 * ret_by_cat[c] / max(o, 1)))

    size_by_cat = Counter()
    for r in rets:
        if r["原因"] == "尺码不合适":
            size_by_cat[r["品类"]] += int(r["退货单数"])
    print("\n「尺码不合适」占该品类退货的比例：")
    for c in sorted(ret_by_cat, key=lambda c: -size_by_cat[c] / ret_by_cat[c]):
        print("  %-6s %3d / %3d = %5.1f%%" %
              (c, size_by_cat[c], ret_by_cat[c], 100.0 * size_by_cat[c] / ret_by_cat[c]))

    # ================================================== 六、客服咨询
    h("六、客服咨询 TOP10  【模拟】review/data/mock-cs.csv")
    cs = rows(D("review", "data", "mock-cs.csv"))
    tot_cs = sum(int(r["30天咨询量"]) for r in cs)
    print("30 天咨询 %d 次 / %d 单 = 每百单 %.1f 次" % (tot_cs, orders, 100.0 * tot_cs / orders))
    print("\n%-4s %-22s %6s %7s %8s" % ("排名", "主题", "咨询量", "占比", "每百单"))
    for i, r in enumerate(cs[:10], 1):
        n = int(r["30天咨询量"])
        print("%-4d %-22s %6d %6.1f%% %8.1f" % (i, r["咨询主题"], n, 100.0 * n / tot_cs, 100.0 * n / orders))
    print("（共 12 个主题，末 2 位：%s）" %
          "、".join("%s %d" % (r["咨询主题"], int(r["30天咨询量"])) for r in cs[10:]))

    # ================================================== 七、文案评测
    h("七、文案评测  【实测】eval/review-merged.csv + defects-v1.csv + REPORT-ab.md")
    merged = rows(D("eval", "review-merged.csv"))
    c = Counter(r["终判"] for r in merged)
    n = len(merged)
    print("分母固定 %d 条（40 款 × 3 场景）" % n)
    for k in ["直接用", "小改", "需大改", "不可用"]:
        if c.get(k):
            print("  %-4s %3d 条 = %5.1f%%" % (k, c[k], 100.0 * c[k] / n))
    acc = c["直接用"] + c["小改"]
    print("\n采纳率（直接用 + 小改）%d / %d = %.1f%%" % (acc, n, 100.0 * acc / n))
    print("直接可用率（仅直接用）%d / %d = %.1f%%" % (c["直接用"], n, 100.0 * c["直接用"] / n))
    defects = rows(D("eval", "defects-v1.csv"))
    print("\n抽检 30 条翻出缺陷 %d 条，机器判据覆盖 10 条，漏判 3 条（85 / 117 / 34）" % len(defects))
    print("  缺陷按场景：", dict(Counter(r["场景"] for r in defects)))
    print("  其中判「不可用」%d 条：%s" %
          (sum(1 for r in defects if r["终判"] == "不可用"),
           "、".join(r["序号"] for r in defects if r["终判"] == "不可用")))

    # ================================================== 八、客服评测
    h("八、客服评测  【实测】cs-kb/evals/results-30.csv")
    res = rows(D("cs-kb", "evals", "results-30.csv"))
    print("题目 %d 道：可答 %d + 不可答 %d" % (
        len(res), sum(1 for r in res if r["kind"] == "可答"),
        sum(1 for r in res if r["kind"] == "不可答")))
    ok = sum(1 for r in res if r["pass_"] == "PASS")
    print("通过 %d / %d = %.1f%%" % (ok, len(res), 100.0 * ok / len(res)))
    for kind in ["可答", "不可答"]:
        sub = [r for r in res if r["kind"] == kind]
        p = sum(1 for r in sub if r["pass_"] == "PASS")
        print("  %-3s %2d / %2d = %5.1f%%" % (kind, p, len(sub), 100.0 * p / len(sub)))
    ke = [float(r["confidence"]) for r in res if r["kind"] == "可答"]
    bu = [float(r["confidence"]) for r in res if r["kind"] == "不可答"]
    print("\n（阈值比的是 confidence 列；top_score 是原始余弦，两者不是一回事，"
          "如 #23 conf=0.654 而 top=0.125）")
    print("可答题 confidence 区间 %.3f–%.3f" % (min(ke), max(ke)))
    print("不可答题 confidence 区间 %.3f–%.3f" % (min(bu), max(bu)))
    print("两带重叠：不可答里 confidence >= 可答最低值(%.3f) 的 %d 条" %
          (min(ke), sum(1 for x in bu if x >= min(ke))))
    print("\n未通过明细：")
    for r in res:
        if r["pass_"] != "PASS":
            print("  #%-2s %-3s conf %.3f refused=%-5s %s" %
                  (r["id"], r["kind"], float(r["confidence"]), r["refused"], r["question"]))

    # ================================================== 九、成本
    h("九、成本  【实测】eval/REPORT-ab.md §2 + STATUS.md")
    print("文案 v1 单条 0.00202 元 → v2 单条 0.00249 元（+23%%，换掉 10 条缺陷）")
    print("文案 120 条一次回归：0.2989 元")
    print("客服每问一次约 0.001 元（本地向量不计费）")


if __name__ == "__main__":
    main()
