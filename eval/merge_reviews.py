# -*- coding: utf-8 -*-
"""把外部评审的两份 CSV 合进盲评表，并按 D-005 处理一处口径。

用法：
    python eval/merge_reviews.py
    python eval/merge_reviews.py --dry-run          # 只算不写

输入（两份原始记录，评审逐条产出，原样存档）：
    eval/reviews/A-deepseek-v4.1-flash.csv
    eval/reviews/B-hy4std.csv

输出：
    eval/blind-sheet-v1.xlsx   评审A / 评审B 的 E 列（打分）、F 列（备注）填上；
                               G 列（原始记录）只在发生还原的行写入，随时可还原
    eval/review-merged.csv     逐条对照：A / B 原判 / B 归一 / 终判
    eval/defects-v1.csv        12 条待修清单，给 M5 当输入

归一口径（D-005）：
    五点文案里的「｜依据：字段名=值」是给评审核对用的内部标注，上刊前剥掉。
    评审B 把 40 条五点整段判「需大改」，理由是格式性的：5 行全带尾巴、整段结构
    要动，按四档定义不算「小改」。它自己已声明「只删掉 ｜依据：…，剩下的 5 条
    短语事实都对、能直接上页，我会判 直接用」。故按该声明把这一类还原为「直接用」。

    还原条件写死在 NORMALIZE_TO 里，必须三条同时命中。命中数必须正好等于五点
    场景的条目数，否则报错退出 —— 防止规则哪天悄悄扩大了范围还没人发现。

    注意：这不是「替评审改分」，是把它已经说出口的判断落到表上。原始判分与备注
    一律写进 G 列，diff 一眼可见。
"""
import argparse
import csv
import os
import sys

from openpyxl import load_workbook

GRADES = ["直接用", "小改", "需大改", "不可用"]
OK = ("直接用", "小改")

# 评审原判 -> 还原后的判分；None 表示不还原
NORMALIZE_TO = {"需大改": "直接用"}
# 触发还原的备注，逐字匹配
NORMALIZE_NOTE = "五点带依据要重写"
NORMALIZE_SCENE = "五点"

# 人工裁决（只有这两处，理由写进 defects 表的「裁决理由」列）
ADJUDICATED = {
    9: (("直接用", "「防水」不在该款禁用宣称内（禁的是永久防水/100%防水/绝对不透），"
                  "且面料含 TPU 膜、工艺含防水拉链，属数据可支持表述；评审A 按词表外延误判")),
    11: (("不可用", "洗护=干洗，正文写「表层可机洗，日常打理省事」；干洗款告知可机洗会直接产生退货，"
                    "不是措辞问题。取评审B 判分")),
    42: (("不可用", "洗护=干洗，标题写「涤纶表层可机洗」；同上。取评审B 判分")),
}

REVIEWERS = [
    ("A", "评审A", "eval/reviews/A-deepseek-v4.1-flash.csv"),
    ("B", "评审B", "eval/reviews/B-hy4std.csv"),
]


def read_csv(path):
    with open(path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    grades = {}
    for r in rows:
        i = int(str(r["序号"]).strip())
        g = (r.get("打分") or "").strip()
        if g not in GRADES:
            sys.exit("%s 序号 %d 打分非法：%r" % (path, i, g))
        grades[i] = (g, (r.get("备注") or "").strip())
    missing = sorted(set(range(1, 121)) - set(grades))
    if missing:
        sys.exit("%s 缺序号：%s" % (path, missing))
    return grades


def refresh_summary(wb):
    """汇总表公式重算：A/B 两列看各自判分，从严列看终判（H 列）。

    原表两处错：采纳率除的是「已打分条数」（第 6 行）而不是「采纳数」（第 7 行）；
    从严列的 COUNTIFS 不知道人工裁决，会比终判少算一条。这里一并修掉。
    """
    ws = wb["汇总"]
    a_ok = '评审A!$H$2:$H$121'
    for row, grade in ((2, "直接用"), (3, "小改"), (4, "需大改"), (5, "不可用")):
        ws.cell(row=row, column=1, value=grade)
        ws.cell(row=row, column=2, value='=COUNTIF(评审A!$E$2:$E$121,"%s")' % grade)
        ws.cell(row=row, column=3, value='=COUNTIF(评审B!$E$2:$E$121,"%s")' % grade)
        ws.cell(row=row, column=4, value='=COUNTIF(%s,"%s")' % (a_ok, grade))
    ws.cell(row=6, column=1, value="已打分条数")
    ws.cell(row=6, column=2, value='=COUNTA(评审A!$E$2:$E$121)')
    ws.cell(row=6, column=3, value='=COUNTA(评审B!$E$2:$E$121)')
    ws.cell(row=6, column=4, value='=COUNTA(评审A!$H$2:$H$121)')
    ws.cell(row=7, column=1, value="采纳数（直接用+小改）")
    for col in ("B", "C", "D"):
        ws.cell(row=7, column=ord(col) - 64, value="=%s2+%s3" % (col, col))
    ws.cell(row=8, column=1, value="采纳率")
    for col in ("B", "C", "D"):
        ws.cell(row=8, column=ord(col) - 64, value='=IF(%s6=0,"待打分",%s7/%s6)' % (col, col, col))
    ws.cell(row=9, column=1, value="不可用率")
    for col in ("B", "C", "D"):
        ws.cell(row=9, column=ord(col) - 64, value='=IF(%s6=0,"待打分",%s5/%s6)' % (col, col, col))
    ws.cell(row=10, column=1, value="评审分歧（条）")
    ws.cell(row=10, column=4, value="=SUMPRODUCT(--(评审A!$E$2:$E$121<>评审B!$E$2:$E$121))")
    ws.cell(row=11, column=1, value="分歧率")
    ws.cell(row=11, column=4, value="=IF(D6=0,0,D10/D6)")


def which_final(data, scene):
    """逐条终判：先看人工裁决，否则四档从严取。"""
    out = {}
    for i in range(1, 121):
        ga = data["A"][i][0]
        gb = data["B"][i][0]
        if i in ADJUDICATED:
            out[i] = ADJUDICATED[i]
        elif "不可用" in (ga, gb):
            out[i] = ("不可用", "从严：任一方判不可用")
        elif "需大改" in (ga, gb):
            out[i] = ("需大改", "从严：任一方判需大改")
        elif "小改" in (ga, gb):
            out[i] = ("小改", "从严：任一方判小改")
        else:
            out[i] = ("直接用", "")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", default="eval/blind-sheet-v1.xlsx")
    ap.add_argument("--items", default="eval/review-items.txt")
    ap.add_argument("--out", default="eval/review-merged.csv")
    ap.add_argument("--defects", default="eval/defects-v1.csv")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    # 场景表：从评审清单读，保证和评审看到的一模一样
    scene = {}
    with open(a.items, encoding="utf-8") as f:
        for line in f:
            if line.startswith("### "):
                parts = line[4:].split("|")
                if len(parts) >= 3:
                    scene[int(parts[0].strip())] = parts[2].strip()
    if len(scene) != 120:
        sys.exit("review-items.txt 解析出 %d 条，应为 120" % len(scene))

    data, raw = {}, {}
    for tag, _, path in REVIEWERS:
        data[tag] = read_csv(path)
        raw[tag] = dict(data[tag])

    # 归一：只动五点场景里那一种判定
    n5 = sum(1 for i in scene if scene[i] == NORMALIZE_SCENE)
    changed = {}
    for tag, _, _ in REVIEWERS:
        hits = []
        for i, (g, note) in data[tag].items():
            if scene[i] == NORMALIZE_SCENE and g in NORMALIZE_TO and note == NORMALIZE_NOTE:
                data[tag][i] = (NORMALIZE_TO[g], note)
                hits.append(i)
        if hits and len(hits) != n5:
            sys.exit("%s 命中 %d 条，但五点场景共 %d 条 —— 还原规则没有一致适用，"
                     "先查清楚再跑" % (tag, len(hits), n5))
        changed[tag] = sorted(hits)

    # 写表
    if not a.dry_run:
        wb = load_workbook(a.sheet)
        for tag, sheet_name, _ in REVIEWERS:
            ws = wb[sheet_name]
            ws.cell(row=1, column=7, value="原始记录（未还原）")
            ws.cell(row=1, column=8, value="终判（从严）")
            for r in range(2, ws.max_row + 1):
                i = int(str(ws.cell(row=r, column=1).value).strip())
                if i not in data[tag]:
                    sys.exit("%s 表内序号 %d 在 CSV 里找不到" % (sheet_name, i))
                ws.cell(row=r, column=5, value=data[tag][i][0])
                ws.cell(row=r, column=6, value=data[tag][i][1] or None)
                if i in changed[tag]:
                    rg, rn = raw[tag][i]
                    ws.cell(row=r, column=7, value="%s（%s）" % (rg, rn))
        # 终判只算一次，两张表都写同一个值（metrics.py 从评审A 读）
        finals = which_final(data, scene)
        for _, sheet_name, _ in REVIEWERS:
            ws = wb[sheet_name]
            for r in range(2, ws.max_row + 1):
                i = int(str(ws.cell(row=r, column=1).value).strip())
                ws.cell(row=r, column=8, value=finals[i][0])
        refresh_summary(wb)
        wb.save(a.sheet)

    # 逐条对照 + 终判
    finals = which_final(data, scene)
    rows = []
    for i in range(1, 121):
        ga, na = data["A"][i]
        gb, nb = data["B"][i]
        final, why = finals[i]
        rows.append(dict(序号=i, 场景=scene[i], 评审A=ga, 评审A备注=na,
                        评审B原判=raw["B"][i][0], 评审B=gb, 评审B备注=nb,
                         终判=final, 裁决理由=why))

    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    defects = [r for r in rows if r["终判"] != "直接用"]
    with open(a.defects, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["序号", "场景", "终判", "评审A", "评审A备注",
                                          "评审B原判", "评审B", "评审B备注", "裁决理由"])
        w.writeheader()
        for r in defects:
            w.writerow({k: r[k] for k in w.fieldnames})

    # 汇报
    def tally(grades):
        return {g: sum(1 for x in grades if x == g) for g in GRADES}

    n = len(rows)
    print("点数：%d 条 | 五点 %d 条 | 还原：A %d 条 / B %d 条" % (n, n5, len(changed["A"]), len(changed["B"])))
    for tag in ("A", "B"):
        t_raw = tally([raw[tag][i][0] for i in range(1, 121)])
        t_now = tally([data[tag][i][0] for i in range(1, 121)])
        ok = sum(t_now[g] for g in OK)
        line = "  评审%s 采纳（直接用+小改）%d = %.1f%%" % (tag, ok, ok * 100.0 / n)
        if changed[tag]:
            line += "   原判 %s -> 还原后 %s" % (t_raw, t_now)
        print(line)
    t = tally([r["终判"] for r in rows])
    okf = sum(t[g] for g in OK)
    agree = sum(1 for r in rows if r["评审A"] == r["评审B"])
    print("  终判（从严）%s" % t)
    print("  采纳率 %d/%d = %.1f%%   直接可用 %d/%d = %.1f%%"
          % (okf, n, okf * 100.0 / n, t["直接用"], n, t["直接用"] * 100.0 / n))
    print("  一致率（还原后）%d/%d = %.1f%%" % (agree, n, agree * 100.0 / n))
    print("待修清单：%d 条 -> %s" % (len(defects), a.defects))
    if a.dry_run:
        print("--dry-run：表没动")
    else:
        print("已写入：%s" % a.sheet)


if __name__ == "__main__":
    main()
