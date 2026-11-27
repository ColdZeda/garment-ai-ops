# -*- coding: utf-8 -*-
"""
M7 模拟运营数据生成器。

为什么要有这个脚本
------------------
`review` 要的是「动销 / 滞销 / 退货原因 / 客服高频」，而我们手上只有商品资产包
（`catalog/`），**没有一天真实成交、退货、聊天记录**。
plan §3.6 允许模拟数据，但要求标注。所以这里的做法是：

  1. 所有随机数由固定 seed 决定 —— 任何人重跑本脚本得到逐字节相同的三张表；
  2. 全部参数写死在下面的常量里，改一行就得重跑、重写数；
  3. 每一张表的每一行都带 `模拟` 列 —— 不会被误当成实测。

参数从哪来
----------
绝大多数是**先验**，不是测出来的（本机没有任何运营数据可测）。少数几项是从
`catalog/` 里能直接数出来的结构，用 `# 实测` 标出。两者混在一起时以 `# 实测` 为准。

用法
----
    python review/gen_mock.py
输出：review/data/mock-sales.csv / mock-returns.csv / mock-cs.csv
"""

import csv
import math
import os
import random
from collections import defaultdict

# ---------------------------------------------------------------- 参数

SEED = 20261127
WINDOW_DAYS = 30          # 统计窗口：最近 30 天
MONTH = 11                # 当前月份，决定季节系数

# 品类日销基数，单位：件 / 天 / 在售 SKU（款级曝光中位数为 1 时的水平）。先验。
# 量级按「库存 20924 件、年周转约 3 次」反推，不是拍的。
CAT_BASE = {
    "T恤衬衫": 0.45,
    "针织开衫": 0.40,
    "毛衣": 0.32,
    "裤装": 0.28,
    "裙装": 0.25,
    "外套": 0.20,
}

# 季节系数：11 月看款的季节属性。先验。
SEASON_FACTOR = {
    "秋冬": 1.4,
    "冬季": 1.6,
    "四季": 1.0,
    "春秋": 0.5,
    "春夏": 0.25,
}

PRICE_ELASTICITY = 1.1    # 价格弹性：贵 10% 卖少约 11%
# 曝光因子分两级：款级决定这个款冷不冷（滞销主要来自这一层），色级决定同款哪个色好卖。
# 分两级的理由：真实店铺里「某款整体卖不动」比「某色的某个码卖不动」常见得多。
SPU_EXPOSURE_SIGMA = 1.10
COLOR_EXPOSURE_SIGMA = 0.40
STOCKOUT_PENALTY = 0.2    # 断码 SKU 还能卖出的比例（想买的码没了，只剩零星）
UNITS_PER_ORDER = 1.3     # 单均件数；把「件」折成「单」用

RETURN_BASE = {           # 各品类退货率先验
    "裙装": 0.22,
    "外套": 0.18,
    "裤装": 0.16,
    "毛衣": 0.15,
    "针织开衫": 0.14,
    "T恤衬衫": 0.11,
}
RETURN_NOISE_SIGMA = 0.20

REASONS = ["尺码不合适", "与描述不符", "质量瑕疵", "不喜欢", "色差", "物流破损"]
REASON_PRIOR = {          # 各品类退货原因构成（顺序同 REASONS），先验
    "裙装":     [0.42, 0.14, 0.12, 0.17, 0.10, 0.05],
    "裤装":     [0.40, 0.14, 0.12, 0.19, 0.10, 0.05],
    "外套":     [0.34, 0.15, 0.12, 0.20, 0.14, 0.05],
    "毛衣":     [0.30, 0.14, 0.16, 0.19, 0.16, 0.05],
    "针织开衫": [0.30, 0.14, 0.16, 0.20, 0.15, 0.05],
    "T恤衬衫":  [0.26, 0.13, 0.13, 0.25, 0.18, 0.05],
}

# 客服咨询：每 1000 笔订单在各主题上的咨询次数（12 个主题合计 128 次）。
# 先验。断码主题会再被实际断码率放大，见 build_cs()。
CS_TOPICS = [
    ("尺码选择", 32),
    ("色差与实物", 15),
    ("面料手感", 12),
    ("发货时效", 12),
    ("洗护方式", 11),
    ("退换流程", 10),
    ("组合尺码（跨品类）", 10),
    ("具体款提问", 8),
    ("断码与补货", 6),
    ("起球", 6),
    ("运费与包邮", 4),
    ("不回答的（比价/物流单号）", 2),
]

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO, "review", "data")


def load_catalog(name):
    path = os.path.join(REPO, "catalog", name)
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main():
    rng = random.Random(SEED)
    spu = {r["款号"]: r for r in load_catalog("spu.csv")}
    sku = load_catalog("sku.csv")

    # 品类中位价，用作价格弹性的基准
    by_cat = defaultdict(list)
    for r in spu.values():
        by_cat[r["品类"]].append(int(r["吊牌价"]))
    cat_median = {c: sorted(v)[len(v) // 2] for c, v in by_cat.items()}

    # ---------------------------------------------------- 销量（SKU 级）
    # 款级、色级曝光因子先抽好，保证同款同色的各个码共享同一个冷热底子。
    spu_exp = {code: math.exp(rng.gauss(0, SPU_EXPOSURE_SIGMA)) for code in spu}
    color_exp = {}
    for r in sku:
        key = (r["款号"], r["颜色"])
        if key not in color_exp:
            color_exp[key] = math.exp(rng.gauss(0, COLOR_EXPOSURE_SIGMA))

    sales = []
    for r in sku:
        code = r["款号"]
        p = spu[code]
        cat = p["品类"]
        price = int(p["吊牌价"])
        stock = int(r["库存"])
        sold_out = r["是否断码"].strip() == "是"

        lam_day = CAT_BASE[cat] * SEASON_FACTOR.get(p["季节"], 1.0)
        lam_day *= (cat_median[cat] / price) ** PRICE_ELASTICITY
        lam_day *= spu_exp[code] * color_exp[(code, r["颜色"])]
        lam = lam_day * WINDOW_DAYS
        if sold_out:
            lam *= STOCKOUT_PENALTY
        if stock == 0:
            lam = 0.0

        # Poisson 抽样（Knuth，λ 小，够用）
        n, L, k = 0, math.exp(-lam), 1.0
        while True:
            k *= rng.random()
            if k <= L:
                break
            n += 1
        sales.append({
            "SKU码": r["SKU码"], "款号": code, "品类": cat,
            "颜色": r["颜色"], "尺码": r["尺码"], "吊牌价": price,
            "库存": stock, "是否断码": r["是否断码"].strip(),
            "30天销量": n, "模拟": "是",
        })

    # ---------------------------------------------------- 退货（款 × 原因）
    per_spu = defaultdict(int)
    for s in sales:
        per_spu[s["款号"]] += s["30天销量"]

    returns = []
    for code, n_sold in sorted(per_spu.items()):
        p = spu[code]
        cat = p["品类"]
        rate = RETURN_BASE[cat] * math.exp(rng.gauss(0, RETURN_NOISE_SIGMA))
        rate = min(rate, 0.60)
        total = sum(1 for _ in range(n_sold) if rng.random() < rate)
        if total == 0:
            continue
        prior = REASON_PRIOR[cat]
        # 多项式分配
        buckets = [0] * len(REASONS)
        for _ in range(total):
            x, acc = rng.random(), 0.0
            for i, w in enumerate(prior):
                acc += w
                if x <= acc:
                    buckets[i] += 1
                    break
            else:
                buckets[-1] += 1
        for i, cnt in enumerate(buckets):
            if cnt:
                returns.append({
                    "款号": code, "品类": cat, "原因": REASONS[i],
                    "退货单数": cnt, "模拟": "是",
                })

    # ---------------------------------------------------- 客服咨询（主题级）
    units = sum(s["30天销量"] for s in sales)
    total_orders = units / UNITS_PER_ORDER
    duan_sku = sum(1 for s in sku if s["是否断码"].strip() == "是")
    duan_rate = duan_sku / len(sku)          # 实测 10.0%

    cs = []
    for topic, per_k in CS_TOPICS:
        n = total_orders / 1000.0 * per_k
        if topic == "断码与补货":
            # 断码越普遍，问的人越多：基准 10%，每高 1 个百分点 +8%
            n *= 1 + (duan_rate - 0.10) * 8 + (duan_rate / 0.10 - 1)
        n *= math.exp(rng.gauss(0, 0.10))
        cs.append({"咨询主题": topic, "30天咨询量": int(round(n)), "模拟": "是"})
    cs.sort(key=lambda r: -r["30天咨询量"])

    # ---------------------------------------------------- 写盘
    os.makedirs(DATA_DIR, exist_ok=True)

    def dump(name, rows, cols):
        path = os.path.join(DATA_DIR, name)
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        print("%-20s %4d 行" % (name, len(rows)))

    dump("mock-sales.csv", sales,
         ["SKU码", "款号", "品类", "颜色", "尺码", "吊牌价", "库存", "是否断码", "30天销量", "模拟"])
    dump("mock-returns.csv", returns, ["款号", "品类", "原因", "退货单数", "模拟"])
    dump("mock-cs.csv", cs, ["咨询主题", "30天咨询量", "模拟"])

    # ---------------------------------------------------- 自检
    active = sum(1 for s in sales if s["30天销量"] > 0)
    gmv = sum(s["30天销量"] * s["吊牌价"] for s in sales)
    ret = sum(r["退货单数"] for r in returns)
    per_spu_sold = defaultdict(int)
    per_spu_stock = defaultdict(int)
    for s in sales:
        per_spu_sold[s["款号"]] += s["30天销量"]
        per_spu_stock[s["款号"]] += s["库存"]
    dead = []
    for c, v in per_spu_sold.items():
        months = per_spu_stock[c] / v if v else 999
        if months > 12:
            dead.append((months, c))
    dead.sort(reverse=True)
    print("\n--- 生成结果自检 ---")
    print("销量          %d 件 / 30 天" % units)
    print("订单量        %d 单（件数 ÷ %.1f）" % (total_orders, UNITS_PER_ORDER))
    print("动销 SKU      %d / %d = %.1f%%" % (active, len(sales), 100.0 * active / len(sales)))
    print("GMV(吊牌价)   %d 元" % gmv)
    print("客单价        %.0f 元" % (gmv / max(total_orders, 1)))
    print("退货单数      %d，退货率 %.1f%%" % (ret, 100.0 * ret / max(total_orders, 1)))
    print("咨询总量      %d 次 / %d 单 = 每百单 %.1f 次" %
          (sum(r["30天咨询量"] for r in cs), total_orders,
           100.0 * sum(r["30天咨询量"] for r in cs) / max(total_orders, 1)))
    print("滞销款(库存>12个月) %d / 30" % len(dead))
    for m, c in dead:
        print("   %s  去化 %.0f 个月" % (c, m))


if __name__ == "__main__":
    main()
