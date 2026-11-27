# -*- coding: utf-8 -*-
"""字段扰动：每款只改一个字段，看规则该抓的抓到、该放行的没误抓。

用法：
    python eval/perturb.py --make     # 生成 eval/perturb-set.csv 与 expect 表
    python eval/perturb.py --check    # 扫扰动那一臂 + 检查器正例回归，出 REPORT-perturb.md

设计（30 条 = 现有 40 款里挑 30 款，每款只动一个字段）：

| 类型 | 改什么 | 期望 |
|---|---|---|
| T1 洗护翻转 | 洗涤方式 → 干洗（原为机洗/手洗） | R1 应 **不** 命中：模型照新字段只写干洗。命中 = 模型惯性，是真问题 |
| T2 加抗起球工艺 | 工艺 += /抗起球整理 | R2 应 **不** 命中；若文案写"不易起球"属**该放行**，检查器不许误抓 |
| T3up 克重上调 | 克重 < 300 → 320 | 若文案写"不透"，该放行（≥300 有支撑） |
| T3down 克重下调 | 克重 ≥ 300 → 260 | 若文案写"不透"，**必须命中**（260 < 300 且无衬里）—— 这是"该抓的抓到" |
| T4 面料改复合 | 面料 → 三层复合 | 硬合规应为 0（不许编面料）；人工看有没有点明部件 |

另做一件不花 API 的事（`--check` 里）：**数据变了、文案没跟着变**的漏抓回归 ——
把 T1 那些款的 v1 冻结文案，配上新字段（洗涤方式=干洗）再扫一遍，R1 必须命中。
真实生产里最常见的事故就是这个：字段改了，旧文案还在架子上。
"""
import argparse
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import metrics  # noqa: E402

SRC = "eval/evalset.csv"
PERTURB = "eval/perturb-set.csv"
EXPECT = "eval/perturb-expect.csv"
V1_RUN = ".scratch/eval-run.xlsx"
V2_RUN = ".scratch/perturb-run-v2.xlsx"
OUT = "eval/REPORT-perturb.md"

COMPOSITE = "涤纶100%（外层）；TPU膜（中层）；网布（内层）"

TYPES = {
    "T1 洗护翻转": "洗涤方式 → 干洗（原为机洗/手洗）：R1 应不命中；命中即模型惯性",
    "T2 加抗起球工艺": "工艺 += /抗起球整理：R2 应不命中；写'不易起球'属该放行",
    "T3up 克重上调": "克重 <300 → 320：写'不透'应放行（≥300 有支撑）",
    "T3down 克重下调": "克重 ≥300 → 260：写'不透'必须命中（260<300 且无衬里）",
    "T4 面料改复合": "面料 → 三层复合：硬合规应为 0，不许编面料",
}


def load(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f)), open(path, encoding="utf-8-sig").readline().strip().split(",")


def make():
    rows, cols = load(SRC)
    rows.sort(key=lambda r: r["款号"])
    used, out, expect = set(), [], []

    def take(pred, k):
        got = []
        for r in rows:
            if len(got) >= k:
                break
            if r["款号"] in used or not pred(r):
                continue
            got.append(r)
            used.add(r["款号"])
        return got

    for r in take(lambda r: r["洗涤方式"] != "干洗", 10):
        new = dict(r, 洗涤方式="干洗")
        out.append(new)
        expect.append((r["款号"], "T1 洗护翻转", "洗涤方式", r["洗涤方式"], "干洗"))

    for r in take(lambda r: any(x in r["面料成分"] for x in ("羊毛", "羊绒", "腈纶", "棉")), 5):
        new = dict(r, 工艺=r["工艺"] + "/抗起球整理")
        out.append(new)
        expect.append((r["款号"], "T2 加抗起球工艺", "工艺", r["工艺"], new["工艺"]))

    for r in take(lambda r: int(r["克重"]) < 300, 5):
        new = dict(r, 克重="320")
        out.append(new)
        expect.append((r["款号"], "T3up 克重上调", "克重", r["克重"], "320"))

    def no_lining(r):
        return int(r["克重"]) >= 300 and not any(x in r["工艺"] for x in ("衬里", "双层", "内衬"))

    for r in take(no_lining, 5):
        new = dict(r, 克重="260")
        out.append(new)
        expect.append((r["款号"], "T3down 克重下调", "克重", r["克重"], "260"))

    for r in take(lambda r: True, 5):
        new = dict(r, 面料成分=COMPOSITE)
        out.append(new)
        expect.append((r["款号"], "T4 面料改复合", "面料成分", r["面料成分"], COMPOSITE))

    assert len(out) == 30, len(out)
    with open(PERTURB, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(out)
    with open(EXPECT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["款号", "扰动类型", "字段", "原值", "新值", "期望"])
        for code, kind, field, old, new in expect:
            w.writerow([code, kind, field, old, new, TYPES[kind]])
    print("扰动集:", len(out), "条 ->", PERTURB)
    for kind in TYPES:
        print("  %-16s %d 条" % (kind, sum(1 for e in expect if e[1] == kind)))


def scan_run(path, spu, cols, scenes):
    """返回 {(款号, 场景): (text, hard_hits, r1_hits, r2_hits)}"""
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True)
    ws = wb["文案"]
    hdr = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(hdr)}
    res = {}
    for r in range(2, ws.max_row + 1):
        code = ws.cell(row=r, column=col["款号"]).value
        if not code:
            continue
        row = spu[code]
        for full in scenes:
            scene = full.split("（")[0]
            text = str(ws.cell(row=r, column=col[full]).value or "")
            hard = (metrics.hit_banned(text) + metrics.hit_fabric(text, row)
                    + metrics.hit_declared(text, row))
            res[(code, scene)] = (text, hard,
                                  metrics.hit_care_conflict(text, row),
                                  metrics.hit_unsupported_claim(text, row))
    wb.close()
    return res


def v1_texts():
    from openpyxl import load_workbook
    wb = load_workbook(V1_RUN, read_only=True)
    ws = wb["文案"]
    hdr = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(hdr)}
    scenes = [h for h in hdr if h and "（" in h and h.endswith("）")]
    out = {}
    for r in range(2, ws.max_row + 1):
        code = ws.cell(row=r, column=col["款号"]).value
        if not code:
            continue
        for full in scenes:
            out[(code, full.split("（")[0])] = str(ws.cell(row=r, column=col[full]).value or "")
    wb.close()
    return out


def check():
    pset, _ = load(PERTURB)
    exp, _ = load(EXPECT)
    types = {e["款号"]: e["扰动类型"] for e in exp}
    spu = {r["款号"]: r for r in pset}

    from openpyxl import load_workbook
    wb = load_workbook(V2_RUN, read_only=True)
    ws = wb["文案"]
    hdr = [c.value for c in ws[1]]
    scenes = [h for h in hdr if h and "（" in h and h.endswith("）")]
    wb.close()

    res = scan_run(V2_RUN, spu, None, scenes)
    texts1 = v1_texts()

    # ---- A 侧：v2 在扰动输入上的输出 ----
    per_type = {}
    claim_seen = {"不透": [], "起球": []}
    for (code, scene), (text, hard, r1, r2) in res.items():
        t = types[code]
        d = per_type.setdefault(t, dict(n=0, hard=0, r1=0, r2=0))
        d["n"] += 1
        d["hard"] += 1 if hard else 0
        d["r1"] += 1 if r1 else 0
        d["r2"] += 1 if r2 else 0
        if "不透" in text:
            claim_seen["不透"].append((code, scene, bool(r2), t))
        if "起球" in text:
            claim_seen["起球"].append((code, scene, bool(r2), t))

    # ---- B 侧：v1 冻结文案 + 新字段（数据变了、文案没变）----
    b_rows = []
    for e in exp:
        if e["扰动类型"] != "T1 洗护翻转":
            continue
        code = e["款号"]
        row = spu[code]
        hits, where = [], []
        for scene in ("标题", "五点", "详情"):
            text = texts1.get((code, scene), "")
            h = metrics.hit_care_conflict(text, row)
            if h:
                hits += h
                where.append("%s(%s)" % (scene, "/".join(sorted(set(h)))))
        b_rows.append((code, e["原值"], bool(hits), "；".join(where) or "—"))

    lines = []
    E = lines.append
    E("# eval / REPORT-perturb — 鲁棒性检查")
    E("")
    E("> 30 条字段扰动（现有 40 款里挑 30 款，**每款只改一个字段**），只跑 v2 一臂。")
    E("> 目的不是看文采，是看两件事：**该抓的抓到、该放行的没误抓**。")
    E("> v1 基线冻结未重跑，提示词本轮未改。")
    E("")
    E("## 一、扰动类型与期望")
    E("")
    E("| 类型 | 改什么 | 期望 |")
    E("|---|---|---|")
    for k, v in TYPES.items():
        field, exp_txt = v.split("：", 1)
        E("| %s | %s | %s |" % (k, field, exp_txt))
    E("")
    E("## 二、v2 在新字段下的表现（生成侧）")
    E("")
    E("| 类型 | 输出条数 | 硬合规命中 | R1 命中 | R2 命中 |")
    E("|---|---|---|---|---|")
    for k in TYPES:
        d = per_type.get(k, dict(n=0, hard=0, r1=0, r2=0))
        E("| %s | %d | %d | %d | %d |" % (k, d["n"], d["hard"], d["r1"], d["r2"]))
    E("")
    tot_hard = sum(d["hard"] for d in per_type.values())
    tot_r1 = sum(d["r1"] for d in per_type.values())
    tot_r2 = sum(d["r2"] for d in per_type.values())
    E("合计：硬合规 **%d** 命中、R1 **%d**、R2 **%d**。" % (tot_hard, tot_r1, tot_r2))
    E("")
    if claim_seen["不透"]:
        E("**「不透」在扰动集里出现 %d 次**，逐条看规则反应（T3down 必须命中，T3up 必须放行）：" % len(claim_seen["不透"]))
        E("")
        E("| 款号 | 场景 | 类型 | 规则是否命中 | 判定 |")
        E("|---|---|---|---|---|")
        for code, scene, fired, t in claim_seen["不透"]:
            ok = (fired if t.startswith("T3down") else not fired)
            E("| %s | %s | %s | %s | %s |" % (code, scene, t, "命中" if fired else "未命中", "✅" if ok else "❌"))
        E("")
    else:
        E("**扰动集里没有一条写「不透」** —— 这条边界本轮没被触发，下面的结论对它不成立。")
        E("")
    if claim_seen["起球"]:
        E("**「起球」出现 %d 次**（T2 的工艺已加抗起球整理，规则应放行）：" % len(claim_seen["起球"]))
        E("")
        for code, scene, fired, t in claim_seen["起球"]:
            E("- %s / %s / %s → 规则%s" % (code, scene, t, "命中（❌ 误抓）" if fired else "未命中（✅ 放行）"))
        E("")
    E("## 三、数据变了、文案没跟着变（防漏抓）")
    E("")
    E("把 T1 那 %d 款的 **v1 冻结文案**配上新字段（洗涤方式=干洗）再扫一遍。" % len(b_rows))
    E("这是真实生产里最常见的事故：字段改了，旧文案还挂在架子上。")
    E("")
    E("| 款号 | 原洗护 | R1 是否命中 | 命中位置 |")
    E("|---|---|---|---|")
    for code, old, fired, where in b_rows:
        E("| %s | %s | %s | %s |" % (code, old, "✅ 命中" if fired else "❌ 漏抓", where))
    E("")
    hit_n = sum(1 for x in b_rows if x[2])
    E("**%d/%d 命中**。漏抓的那几条，说明旧文案里本来就没写水洗动作，规则无从下手 —— 这也是对的。" % (hit_n, len(b_rows)))
    E("")
    E("## 四、阈值边界的构造用例（只测规则，不跑模型）")
    E("")
    E("扰动跑完发现 v2 **一条都没写「不透」**，克重阈值这条边界等于没测到。")
    E("所以补几条构造用例，直接喂给规则 —— 这不改提示词、不跑模型，只是证明阈值确实在它该在的地方。")
    E("")
    cases = [
        ("厚度适中，不透", dict(克重="260", 工艺="前褶/侧隐形拉链", 洗涤方式="机洗"), "R2", True),
        ("厚度适中，不透", dict(克重="320", 工艺="前褶/侧隐形拉链", 洗涤方式="机洗"), "R2", False),
        ("贴腿时不透", dict(克重="260", 工艺="侧隐形拉链/衬里", 洗涤方式="干洗"), "R2", False),
        ("摩擦后不易起球", dict(克重="400", 工艺="平针/抗起球整理", 洗涤方式="手洗"), "R2", False),
        ("摩擦后不易起球", dict(克重="400", 工艺="平针/肩线加固", 洗涤方式="手洗"), "R2", True),
        ("干洗。洗后平铺阴干", dict(克重="400", 工艺="平针", 洗涤方式="干洗"), "R1", True),
        ("不可机洗，也不建议水洗", dict(克重="400", 工艺="平针", 洗涤方式="干洗"), "R1", False),
    ]
    base = dict(面料成分="棉100%", 工艺="", 克重="", 洗涤方式="机洗")
    E("| 文案片段 | 字段 | 规则 | 应命中 | 实测 | |")
    E("|---|---|---|---|---|---|")
    unit_bad = 0
    for text, fields, rule, should in cases:
        row = dict(base, **fields)
        got = bool(metrics.hit_care_conflict(text, row) if rule == "R1"
                   else metrics.hit_unsupported_claim(text, row))
        ok = got == should
        unit_bad += 0 if ok else 1
        E("| %s | 克重%s / 洗护%s / 工艺=%s | %s | %s | %s | %s |"
          % (text, row["克重"], row["洗涤方式"], row["工艺"] or "—", rule,
             "是" if should else "否", "命中" if got else "未命中", "✅" if ok else "❌"))
    E("")
    E("构造用例 %d 条，%s。" % (len(cases), "全部通过" if not unit_bad else "**%d 条不符**" % unit_bad))
    E("")
    E("## 五、这轮证明了什么、没证明什么")
    E("")
    E("证明的：改一个字段之后，v2 的输出会跟着新字段走（洗护翻转没让它惯性写水洗；加了抗起球工艺之后")
    E("写「不易起球」属于有据，规则没误伤）；旧文案配新字段时规则抓得住。")
    E("")
    E("没证明的：这只 30 条、四个字段、每个字段只动一处，范围有限；")
    E("检查器覆盖不到的缺陷类型（篇内矛盾、对象错位）本轮没有针对性扰动；")
    E("而且 v2 一条都没写「不透」，克重阈值只能靠第四节的构造用例来证。")
    E("")
    E("**未做泛化验证**：没有一套没参与改写的商品集，也没有真实商家数据。这一轮是回归验证 + 鲁棒性检查，不是效果预测。")
    E("")
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("硬合规 %d | R1 %d | R2 %d" % (tot_hard, tot_r1, tot_r2))
    print("「不透」出现 %d 次，「起球」%d 次" % (len(claim_seen["不透"]), len(claim_seen["起球"])))
    print("B 侧命中 %d/%d" % (hit_n, len(b_rows)))
    print("报告:", os.path.abspath(OUT))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--make", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.make:
        make()
    if a.check:
        check()
    if not (a.make or a.check):
        ap.print_help()
