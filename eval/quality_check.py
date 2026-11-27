# -*- coding: utf-8 -*-
"""质量规则基线验收：拿 v1 的 120 条扫一遍，看 R1/R2 命中集合是否等于已确认的缺陷集合。

**这是用来验尺子的，不是用来出成绩的。** 尺子不准就先别改提示词。

用法：
    python eval/quality_check.py                       # 扫 v1，对照内置的验收集
    python eval/quality_check.py --run .scratch/ab-run-v2.xlsx --baseline   # 扫 v2，不做集合比对

口径来源：`docs/phases/m5.md` 的判定线。
"""
import argparse
import csv
import os
import sys

from openpyxl import load_workbook

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import metrics  # noqa: E402

# v1 上已确认、规则必须命中的条目（序号，与 eval/review-items.txt 一致）
# R1 五条来自 M4 评审；R2 五条里 58/74/87/114 来自评审，**77 是规则新发现的**：
# 原文"厚度适合春秋，不透光，内搭无需额外衬裙"，240g 涤纶无衬里，透度承诺无支撑；
# M4 两个评审都漏了，判为真实缺陷（第 13 条），验收集随之更新。见 docs/phases/m5.md。
EXPECT_R1 = {11, 42, 66, 100, 107}
EXPECT_R2 = {58, 74, 77, 87, 114}


def load_order(sheet_path):
    """序号 -> (款号, 场景)，顺序以盲评表为准，和评审看到的编号一致。"""
    wb = load_workbook(sheet_path, read_only=True)
    ws = wb["评审A"]
    order, back = {}, {}
    for r in range(2, ws.max_row + 1):
        no = ws.cell(row=r, column=1).value
        code = ws.cell(row=r, column=2).value
        scene = ws.cell(row=r, column=3).value
        if no is None or not code:
            continue
        no = int(str(no).strip())
        order[no] = (code, scene)
        back[(code, scene)] = no
    wb.close()
    return order, back


def scan(run_path, spu):
    wb = load_workbook(run_path, read_only=True)
    ws = wb["文案"]
    hdr = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(hdr)}
    scenes = [h for h in hdr if h and "（" in h and h.endswith("）")]
    r1, r2, n = {}, {}, 0
    for r in range(2, ws.max_row + 1):
        code = ws.cell(row=r, column=col["款号"]).value
        if not code:
            continue
        row = spu[code]
        for full in scenes:
            text = str(ws.cell(row=r, column=col[full]).value or "")
            scene = full.split("（")[0]
            n += 1
            h1 = metrics.hit_care_conflict(text, row)
            h2 = metrics.hit_unsupported_claim(text, row)
            if h1:
                r1[(code, scene)] = h1
            if h2:
                r2[(code, scene)] = h2
    wb.close()
    return n, r1, r2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=".scratch/eval-run.xlsx")
    ap.add_argument("--evalset", default="eval/evalset.csv")
    ap.add_argument("--sheet", default="eval/blind-sheet-v1.xlsx")
    ap.add_argument("--baseline", action="store_true",
                    help="与 EXPECT 集合比对（只在 v1 上用）")
    a = ap.parse_args()

    spu = metrics.load_spu(a.evalset)
    order, back = load_order(a.sheet)
    n, r1, r2 = scan(a.run, spu)

    def sno(hits):
        return sorted(back[k] for k in hits if k in back)

    def detail(hits, nos):
        lines = []
        for no in nos:
            key = order[no]
            lines.append("    %3d %-8s %-3s %s" % (no, key[0], key[1], hits.get(key, [])))
        return lines

    ok = True
    print("扫的条数:", n)
    for name, hits, exp in (("R1 洗护自洽", r1, EXPECT_R1), ("R2 结论无据", r2, EXPECT_R2)):
        got = sno(hits)
        print("\n%s 命中 %d 条: %s" % (name, len(got), got))
        for line in detail(hits, got):
            print(line)
        if not a.baseline:
            continue
        extra, miss = sorted(set(got) - exp), sorted(set(exp) - set(got))
        print("  应为: %s" % sorted(exp))
        if extra:
            ok = False
            print("  ❌ 多出（误报）: %s" % extra)
        if miss:
            ok = False
            print("  ❌ 漏掉（漏报）: %s" % miss)
        if not extra and not miss:
            print("  ✅ 与验收集完全一致")

    if a.baseline:
        print("\n结论:", "尺子可用" if ok else "尺子不准 —— 先调规则，别改提示词")
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
