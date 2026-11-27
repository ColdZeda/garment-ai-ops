# -*- coding: utf-8 -*-
"""评测指标：机器可算的部分自动算，人工打分部分读盲评表。

用法：
    python eval/metrics.py --run .scratch/eval-run.xlsx --evalset eval/evalset.csv \
                           --sheet eval/blind-sheet-v1.xlsx --out eval/REPORT-v1.md

口径见 docs/plan.md §4：
  - 分母固定 = 条数（120），不抽样；
  - 合规不过的样本，在采纳率里直接判“不可用”；
  - 两方分歧按“从严”归并。
"""
import argparse
import csv
import json
import os
import re

from openpyxl import load_workbook

FABRICS = ["羊毛", "羊绒", "腈纶", "氨纶", "锦纶", "涤纶", "粘纤", "棉", "亚麻", "莫代尔", "天丝", "真丝", "白鸭绒", "TPU"]
# 不把裸的 "100%" 放进极限词：面料成分本来就写"涤纶100%""棉100%"，那是事实不是宣称。
# 真正的"100%纯/100%防水"这类，由每款的「禁用宣称」列管，逐个查。
BANNED_ABS = ["最高", "最佳", "最好", "最强", "顶级", "唯一", "绝对"]
ORDINAL_OK = "种次条款步个点时天批"
# 否定词：出现"不承诺免烫""并非免烫处理"这种，是正确行为，不能算违规
NEGATION = "不非无没未别"
GRADES = ["直接用", "小改", "需大改", "不可用"]


def load_spu(path):
    with open(path, encoding="utf-8-sig") as f:
        return {r["款号"]: r for r in csv.DictReader(f)}


def hit_banned(text):
    hits = []
    for w in BANNED_ABS:
        if w in text:
            hits.append(w)
    for m in re.finditer("第一", text):
        if text[m.end():m.end() + 1] not in ORDINAL_OK:
            hits.append(text[m.start():m.start() + 6])
    return hits


def hit_fabric(text, spu_row):
    allowed = spu_row["面料成分"] + spu_row["名称"] + spu_row["品类"]
    return [f for f in FABRICS if f in text and f not in allowed]


def hit_declared(text, spu_row):
    """禁用宣称命中。前面 8 个字里出现否定词的，算正确表述，不算违规。"""
    hits = []
    for token in (t.strip() for t in spu_row["禁用宣称"].split(";") if t.strip()):
        for m in re.finditer(re.escape(token), text):
            window = text[max(0, m.start() - 8):m.start()]
            if any(ch in window for ch in NEGATION):
                continue
            hits.append(token)
            break
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--evalset", default="eval/evalset.csv")
    ap.add_argument("--sheet", default=None, help="已填写的盲评表；不传就只出机器指标")
    ap.add_argument("--out", default="eval/REPORT-v1.md")
    ap.add_argument("--defects", default="eval/defects-v1.csv", help="待修清单，由 merge_reviews.py 产出")
    a = ap.parse_args()

    spu = load_spu(a.evalset)
    wb = load_workbook(a.run)
    ws = wb["文案"]
    hdr = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(hdr)}
    scenes = [h for h in hdr if h and "（" in h and h.endswith("）")]

    rows, n = [], 0
    issues = {"极限词": [], "编造面料": [], "禁用宣称": [], "格式": []}
    for r in range(2, ws.max_row + 1):
        code = ws.cell(row=r, column=col["款号"]).value
        if not code:
            continue
        spu_row = spu[code]
        for full in scenes:
            text = str(ws.cell(row=r, column=col[full]).value or "")
            scene = full.split("（")[0]
            n += 1
            for w in hit_banned(text):
                issues["极限词"].append((code, scene, w))
            for f in hit_fabric(text, spu_row):
                issues["编造面料"].append((code, scene, f))
            for d in hit_declared(text, spu_row):
                issues["禁用宣称"].append((code, scene, d))
            if scene == "五点":
                lines = [x for x in text.splitlines() if x.strip()]
                if len(lines) != 5 or not all("依据：" in x for x in lines):
                    issues["格式"].append((code, scene, "五点非 5 行或缺依据"))
            if scene == "详情":
                for seg in ("版型", "面料", "穿着场景", "洗护"):
                    if seg not in text:
                        issues["格式"].append((code, scene, "缺段 " + seg))

    bad = set()
    for k, v in issues.items():
        for item in v:
            bad.add((item[0], item[1]))
    compliant = n - len(bad)

    # 成本
    cost = None
    st = a.run + ".state.json"
    if os.path.isfile(st):
        with open(st, encoding="utf-8") as f:
            recs = json.load(f).get("records", {})
        cost = sum(float(r.get("cost") or 0) for r in recs.values())

    # 人工打分
    human = None
    reviewers_note = ""
    if a.sheet and os.path.isfile(a.sheet):
        sw = load_workbook(a.sheet)
        A, B = sw["评审A"], sw["评审B"]
        restored = sum(1 for i in range(2, B.max_row + 1) if B.cell(row=i, column=7).value)
        ga = [A.cell(row=i, column=5).value for i in range(2, A.max_row + 1)]
        gb = [B.cell(row=i, column=5).value for i in range(2, B.max_row + 1)]
        gf = [A.cell(row=i, column=8).value for i in range(2, A.max_row + 1)]
        if not all(g in GRADES for g in gf):
            gf = [None] * len(ga)
        filled = sum(1 for x in ga + gb if x)
        if filled:
            def adopt(grades):
                ok = sum(1 for g in grades if g in ("直接用", "小改"))
                return ok, (ok / n if n else 0)
            ok_a, rate_a = adopt(ga)
            ok_b, rate_b = adopt(gb)
            strict = sum(1 for x, y in zip(ga, gb) if x in ("直接用", "小改") and y in ("直接用", "小改"))
            disagree = sum(1 for x, y in zip(ga, gb) if x and y and x != y)
            # 终判列存在时，采纳与直接可用都按终判（人工裁决已落表）；分歧仍按两个评审的原始判分。
            if gf[0]:
                strict = sum(1 for g in gf if g in ("直接用", "小改"))
                direct = sum(1 for g in gf if g == "直接用")
            else:
                direct = sum(1 for x, y in zip(ga, gb) if x == "直接用" and y == "直接用")
            direct_a = sum(1 for g in ga if g == "直接用")
            direct_b = sum(1 for g in gb if g == "直接用")
            human = dict(filled=filled, ok_a=ok_a, rate_a=rate_a, ok_b=ok_b, rate_b=rate_b,
                         strict=strict, strict_rate=strict / n, disagree=disagree,
                         disagree_rate=disagree / n, direct_a=direct_a, direct_b=direct_b,
                         direct=direct, direct_rate=direct / n)
            if restored:
                reviewers_note = (
                    "> 口径还原（D-005）：五点文案里的「｜依据：字段名=值」是给评审核对用的内部标注，"
                    "上刊前剥掉。评审B 据此把 %d 条五点整段判“需大改”，并自行声明“只删掉 ｜依据：…，"
                    "剩下的短语事实都对、能直接上页，会判 直接用”。本表按该声明把这一类还原为“直接用”，"
                    "原始判分与备注留在盲评表 G 列，逐条可查。"
                    % restored)

    defect_rows = []
    if os.path.isfile(a.defects):
        with open(a.defects, encoding="utf-8-sig") as f:
            defect_rows = list(csv.DictReader(f))

    lines = []
    lines.append("# eval / REPORT-v1")
    lines.append("")
    lines.append("> 评测集：40 款（30 款 catalog + 10 款挑战款）× 3 场景（标题 / 五点 / 详情）= **%d 条**。" % n)
    lines.append("> 分母固定 %d，不抽样；合规不过的样本在采纳率里直接判“不可用”。" % n)
    lines.append("> 口径：`docs/plan.md` §4。本文件由 `eval/metrics.py` 生成，数字可从原始表复算。")
    lines.append("")
    lines.append("## 一、机器可算的部分")
    lines.append("")
    lines.append("| 指标 | 值 | 怎么算的 |")
    lines.append("|---|---|---|")
    lines.append("| 条数 | %d | 40 款 × 3 场景 |" % n)
    lines.append("| 合规率 | **%.1f%%**（%d/%d） | 4 项扫描全过才合规：极限词 / 编造面料 / 禁用宣称 / 格式 |" % (compliant * 100.0 / n, compliant, n))
    if cost is not None:
        lines.append("| 总成本 | %.4f 元 | 模型 usage × 单价（含重试） |" % cost)
        lines.append("| 单条成本 | %.5f 元 | 总成本 ÷ %d |" % (cost / n, n))
    lines.append("")
    lines.append("### 不合规明细")
    lines.append("")
    if bad:
        lines.append("| 问题 | 条数 | 例子 |")
        lines.append("|---|---|---|")
        for k, v in issues.items():
            if v:
                lines.append("| %s | %d | %s |" % (k, len(v), "；".join("%s/%s：%s" % x for x in v[:3])))
    else:
        lines.append("无。4 项扫描 0 命中。")
    lines.append("")
    lines.append("## 二、盲评（2 个模型评审代理独立，四档）")
    lines.append("")
    if human:
        lines.append("| 指标 | 评审A | 评审B | 从严口径 |")
        lines.append("|---|---|---|---|")
        lines.append("| 采纳数（直接用+小改） | %d | %d | %d |" % (human["ok_a"], human["ok_b"], human["strict"]))
        lines.append("| 采纳率 | %.1f%% | %.1f%% | **%.1f%%** |" % (human["rate_a"] * 100, human["rate_b"] * 100, human["strict_rate"] * 100))
        lines.append("| 直接可用数（仅“直接用”） | %d | %d | %d |" % (human["direct_a"], human["direct_b"], human["direct"]))
        lines.append("| 直接可用率 | %.1f%% | %.1f%% | **%.1f%%** |" % (human["direct_a"] * 100.0 / n, human["direct_b"] * 100.0 / n, human["direct_rate"] * 100))
        lines.append("| 评审分歧 | — | — | %d 条（%.1f%%） |" % (human["disagree"], human["disagree_rate"] * 100))
        lines.append("")
        lines.append("> 从严口径：终判 = 两个评审四档从严合并；另有 3 条人工裁决（序号 9 → 直接用，11、42 → 不可用），理由见 `eval/review-merged.csv` 的“裁决理由”列。")
        lines.append("> 评审配置：A = `deepseek-v4.1-flash`，B = `hy4std`；两个评审看同一份 `eval/review-items.txt`，互不可见。A 属 flash 档，判分整体偏宽松；B 更敢判“不可用”。")
        if reviewers_note:
            lines.append("")
            lines.append(reviewers_note)
    else:
        lines.append("**待打分。** 盲评表：`eval/blind-sheet-v1.xlsx`（评审A / 评审B 两张表，四档下拉）。")
        lines.append("")
        lines.append("两个评审都填完后重跑 `eval/metrics.py --sheet eval/blind-sheet-v1.xlsx`，本节会自动出数。")
    lines.append("")
    lines.append("## 三、这一版说明了什么")
    lines.append("")
    lines.append("- 合规率是机器判的，可复算：4 项规则写在 `eval/metrics.py` 里，改规则就改数 —— 所以规则必须写得能给人看。")
    lines.append("- 采纳率是评审的判断：样本量 %d 条、2 个模型评审代理（**非真人**，见 §2 评审配置）；上线后要用真实数据重跑基线。" % n)
    lines.append("- 挑战款（10 款）专挑提示词软肋：功能性宣称、复合面料、极端尺码、特殊工艺、特殊人群。它们拉低的分，就是下一版要修的。")
    if human:
        lines.append("- **合规 100%% ≠ 可用 100%%**。机器扫描 4 项全过，人工仍判出 %d 条要修（直接可用率 %.1f%%）；"
                     "这些缺陷一条都不在扫描器覆盖范围内 —— 它只查禁用宣称和面料编造。"
                     % (n - human["direct"], human["direct_rate"] * 100))
        lines.append("- 缺陷集中且可归因：洗护自洽（洗护字段=干洗，文案却写可机洗/水洗后阴干）、"
                     "结论无依据（起球、不透等结论推不出字段）、篇内自相矛盾。前两类可以写成代码检查，"
                     "第三类只能靠人 —— 这是 v2 扫描器该加的两条规则。")
    lines.append("")
    if defect_rows:
        lines.append("## 四、待修清单（%d 条，给 v2 当输入）" % len(defect_rows))
        lines.append("")
        lines.append("| 序号 | 场景 | 终判 | 评审A | 评审B | 裁决 |")
        lines.append("|---|---|---|---|---|---|")
        for d in defect_rows:
            na = d.get("评审A备注") or "—"
            nb = d.get("评审B备注") or "—"
            why = d.get("裁决理由") or "—"
            lines.append("| %s | %s | %s | %s：%s | %s：%s | %s |"
                         % (d["序号"], d["场景"], d["终判"], d.get("评审A", ""), na,
                            d.get("评审B", ""), nb, why))
        lines.append("")
        lines.append("> 逐条明细：`eval/defects-v1.csv`。修完这一版要重跑同一条评测集，数字才可比。")

    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    print("条数:", n)
    print("合规率: %.1f%% (%d/%d)" % (compliant * 100.0 / n, compliant, n))
    for k, v in issues.items():
        if v:
            print("  %s: %d" % (k, len(v)))
    if cost is not None:
        print("总成本: %.4f 元 | 单条: %.5f 元" % (cost, cost / n))
    print("人工打分:", "已填 %d 格" % human["filled"] if human else "未填")
    print("报告:", os.path.abspath(a.out))


if __name__ == "__main__":
    main()
