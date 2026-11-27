# -*- coding: utf-8 -*-
"""把 pipeline 输出做成盲评打分表。

用法：
    python eval/make_blind_sheet.py --run .scratch/eval-run.xlsx --out eval/blind-sheet-v1.xlsx

做的事：
  1. 120 条（40 款 × 3 场景）随机排序，去掉模型/版本信息 —— 评审只看文案本身；
  2. 生成两张独立的评审表（A / B），各自打四档，互不影响；
  3. 附「商品数据」表，评审可核对文案里的属性对不对；
  4. 「汇总」表用公式实时统计，评审填完就能看到采纳率。
"""
import argparse
import csv
import os
import random

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

GRADES = ["直接用", "小改", "需大改", "不可用"]
SCENES = {"标题（title）": "标题", "五点（bullets）": "五点", "详情（detail）": "详情"}
SEED = 20261127


def load_spu(path):
    with open(path, encoding="utf-8-sig") as f:
        return {r["款号"]: r for r in csv.DictReader(f)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="pipeline 输出的 xlsx")
    ap.add_argument("--out", required=True, help="盲评表输出路径")
    ap.add_argument("--evalset", default="eval/evalset.csv")
    a = ap.parse_args()

    spu = load_spu(a.evalset)
    ws = load_workbook(a.run)["文案"]
    hdr = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(hdr)}

    items = []
    for r in range(2, ws.max_row + 1):
        code = ws.cell(row=r, column=col["款号"]).value
        if not code:
            continue
        for full, short in SCENES.items():
            if full not in col:
                continue
            text = ws.cell(row=r, column=col[full]).value
            if text:
                items.append((code, short, str(text)))

    random.Random(SEED).shuffle(items)

    wb = Workbook()
    head = Font(bold=True)
    fill = PatternFill("solid", fgColor="EDEDED")
    thin = Side(style="thin", color="CCCCCC")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)

    # ---------- 说明 ----------
    info = wb.active
    info.title = "说明"
    lines = [
        ("这是什么", ""),
        ("", "**待评审的 120 条文案，就在本文件后面两个标签页：「评审A」「评审B」**（底部工作表标签）。"),
        ("", "这一页只是说明书；数据不在这一页。两张评审表内容完全相同，各自独立打分。"),
        ("", "40 款 × 3 个场景（标题 / 五点 / 详情）= 120 条 AI 文案，顺序已随机打乱。"),
        ("", "评审只看文案本身，不需要知道用哪个模型、哪版提示词写的。"),
        ("", ""),
        ("怎么评", ""),
        ("", "1. 打开「评审A」，从头到尾给每一行打一档；「评审B」同一批内容，给第二个人独立打。"),
        ("", "2. 打分用下拉框，四档：直接用 / 小改 / 需大改 / 不可用。"),
        ("", "3. 「商品数据」表里有 40 款的真实属性（面料、版型、克重、价格…），判断“属性对不对”时看它。"),
        ("", "4. 拿不准就在「备注」写一句，写“编造面料”“逻辑断裂”这类具体原因最有用。"),
        ("", ""),
        ("四档定义", ""),
        ("直接用", "一字不改能上商品页。"),
        ("小改", "改 1–2 处字词即可（换词、调语序），不动结构。"),
        ("需大改", "结构或方向错了，要大篇幅重写，或关键信息缺失。"),
        ("不可用", "显然不能用：编造面料/工艺、自相矛盾、出现禁用宣称、答非所问。"),
        ("", ""),
        ("两条铁律（判“不可用”前先看）", ""),
        ("", "① 文案里出现的面料名，必须在「商品数据」的面积成分里出现过；没出现就是编造。"),
        ("", "② 「禁用宣称」列里写了的词，一个都不能出现（如抗菌、防晒、永不掉色）。"),
        ("", ""),
        ("怎么算分", ""),
        ("采纳率", "= (直接用 + 小改) ÷ 120。分母固定 120，不抽样。"),
        ("不可用率", "= 不可用 ÷ 120。"),
        ("分歧率", "= 两人打分不一样的条数 ÷ 120（只用于说明评审一致性，不算进采纳率）。"),
        ("", "两人不一致时，采纳判定按“从严”：任一人标“需大改”或“不可用”，该条不计入采纳。"),
        ("", ""),
        ("注意", "别为了好看放宽标准 —— 这条基线越低，后面 A/B 提升空间越可信。"),
    ]
    for k, v in lines:
        info.append([k, v])
    info.column_dimensions["A"].width = 22
    info.column_dimensions["B"].width = 96
    for row in info.iter_rows(min_row=1, max_row=info.max_row, max_col=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)
        if row[0].value and not row[1].value:
            row[0].font = head
            row[0].fill = fill

    # ---------- 评审表 ----------
    headers = ["序号", "款号", "场景", "文案", "打分", "备注"]
    widths = [6, 12, 8, 96, 12, 36]
    for name in ("评审A", "评审B"):
        s = wb.create_sheet(name)
        s.append(headers)
        for i, (code, scene, text) in enumerate(items, start=1):
            s.append([i, code, scene, text, None, None])
        for c in range(1, len(headers) + 1):
            cell = s.cell(row=1, column=c)
            cell.font = head
            cell.fill = fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
        for i, w in enumerate(widths, start=1):
            s.column_dimensions[get_column_letter(i)].width = w
        s.freeze_panes = "A2"
        for r in range(2, len(items) + 2):
            for c in (4, 6):
                s.cell(row=r, column=c).alignment = Alignment(vertical="top", wrap_text=True)
            s.cell(row=r, column=5).alignment = Alignment(horizontal="center", vertical="center")
            # 行高按字数估：文案列宽 96 ≈ 每行 45 个汉字，一行 15 磅。
            # 不估的话固定 60 磅会把 400 字的详情直接截断，评审看不到全文就没法评。
            text = s.cell(row=r, column=4).value or ""
            lines = max(1, -(-len(str(text)) // 45))
            s.row_dimensions[r].height = min(260, max(30, lines * 15 + 6))
        dv = DataValidation(type="list", formula1='"%s"' % ",".join(GRADES), allow_blank=True,
                            showErrorMessage=True, errorTitle="只能选四档",
                            error="请从下拉里选：直接用 / 小改 / 需大改 / 不可用")
        s.add_data_validation(dv)
        dv.add("E2:E%d" % (len(items) + 1))

    # ---------- 商品数据 ----------
    d = wb.create_sheet("商品数据")
    keys = ["款号", "名称", "品类", "季节", "面料成分", "克重", "版型", "领型", "袖长", "工艺", "洗涤方式", "吊牌价", "卖点关键词", "禁用宣称"]
    d.append(keys)
    for code in sorted(spu):
        r = spu[code]
        d.append([r[k] for k in keys])
    for c in range(1, len(keys) + 1):
        cell = d.cell(row=1, column=c)
        cell.font = head
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center")
    for i, w in enumerate([12, 26, 10, 8, 34, 8, 12, 8, 8, 22, 10, 8, 24, 34], start=1):
        d.column_dimensions[get_column_letter(i)].width = w
    d.freeze_panes = "B2"
    for row in d.iter_rows(min_row=2, max_row=d.max_row, max_col=len(keys)):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)

    # ---------- 汇总 ----------
    t = wb.create_sheet("汇总")
    n = len(items)
    t.append(["指标", "评审A", "评审B", "按“从严”口径"])
    rows = [
        ("直接用", '=COUNTIF(评审A!E2:E%d,"直接用")' % (n + 1), '=COUNTIF(评审B!E2:E%d,"直接用")' % (n + 1), ""),
        ("小改", '=COUNTIF(评审A!E2:E%d,"小改")' % (n + 1), '=COUNTIF(评审B!E2:E%d,"小改")' % (n + 1), ""),
        ("需大改", '=COUNTIF(评审A!E2:E%d,"需大改")' % (n + 1), '=COUNTIF(评审B!E2:E%d,"需大改")' % (n + 1), ""),
        ("不可用", '=COUNTIF(评审A!E2:E%d,"不可用")' % (n + 1), '=COUNTIF(评审B!E2:E%d,"不可用")' % (n + 1), ""),
        ("已打分条数", "=COUNTA(评审A!E2:E%d)" % (n + 1), "=COUNTA(评审B!E2:E%d)" % (n + 1), ""),
        ("采纳数（直接用+小改）", "=B2+B3", "=C2+C3", '=COUNTIFS(评审A!E2:E%d,"<>需大改",评审A!E2:E%d,"<>不可用",评审A!E2:E%d,"<>",评审B!E2:E%d,"<>需大改",评审B!E2:E%d,"<>不可用",评审B!E2:E%d,"<>")' % ((n + 1,) * 6)),
        ("采纳率", "=IF(B7=0,\"待打分\",B6/%d)" % n, "=IF(C7=0,\"待打分\",C6/%d)" % n, "=IF(D7=0,\"待打分\",D6/%d)" % n),
        ("不可用率", "=IF(B7=0,\"待打分\",B5/%d)" % n, "=IF(C7=0,\"待打分\",C5/%d)" % n, ""),
        ("评审分歧（条）", "", "", '=SUMPRODUCT(--(评审A!E2:E%d<>评审B!E2:E%d))' % (n + 1, n + 1)),
        ("分歧率", "", "", "=D10/%d" % n),
        ("总条数", n, n, n),
    ]
    for r in rows:
        t.append(list(r))
    for c in (1, 2, 3, 4):
        t.cell(row=1, column=c).font = head
        t.cell(row=1, column=c).fill = fill
    for r in (9, 11):
        for c in (2, 3, 4):
            t.cell(row=r, column=c).number_format = "0.0%"
    t.column_dimensions["A"].width = 28
    for c in ("B", "C", "D"):
        t.column_dimensions[c].width = 16
    t.cell(row=n + 4, column=1, value="提示：两人都填完后，这张表会自动出数；采纳率的分母固定 120。")

    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    # 打开文件时默认停在评审页，而不是说明页 —— 否则第一眼看到的是说明书，会以为没数据
    wb.active = wb.sheetnames.index("评审A")
    wb.save(a.out)
    print("条数:", n)
    print("输出:", os.path.abspath(a.out))


if __name__ == "__main__":
    main()
