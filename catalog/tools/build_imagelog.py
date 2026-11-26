# -*- coding: utf-8 -*-
"""按 spu.csv 重建出图台账（30 行）。会把已有进度清空 —— 只在台账损坏或需要重置时用。

用法：python catalog/tools/build_imagelog.py
"""
import csv
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BASE = r"E:\projects\garment-ai-ops"
SPU = os.path.join(BASE, "repo", "catalog", "spu.csv")
OUT = os.path.join(BASE, "assets", "image-log.xlsx")

with open(SPU, encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

wb = Workbook()
ws = wb.active
ws.title = "出图台账"
headers = ["序号", "款号", "名称", "品类", "生成张数", "可用张数", "可用率", "归档文件", "备注"]
ws.append(headers)

for i, r in enumerate(rows, start=1):
    ws.append([i, r["款号"], r["名称"], r["品类"], None, None, None, None, None])

for r in range(2, len(rows) + 2):
    ws.cell(row=r, column=7).value = '=IF(E%d=0,"",F%d/E%d)' % (r, r, r)

last = ws.max_row
tot = last + 1
ws.cell(row=tot, column=1, value="合计")
ws.cell(row=tot, column=5, value="=SUM(E2:E%d)" % last)
ws.cell(row=tot, column=6, value="=SUM(F2:F%d)" % last)
ws.cell(row=tot + 1, column=1, value="总可用率")
ws.cell(row=tot + 1, column=7, value='=IF(SUM(E2:E%d)=0,"待出图",F%d/E%d)' % (last, tot, tot))

bold = Font(bold=True)
fill = PatternFill("solid", fgColor="EDEDED")
for c in range(1, len(headers) + 1):
    cell = ws.cell(row=1, column=c)
    cell.font = bold
    cell.fill = fill
    cell.alignment = Alignment(horizontal="center")
for c in (1, 5, 7):
    ws.cell(row=tot, column=c).font = bold
ws.cell(row=tot + 1, column=1).font = bold
ws.cell(row=tot + 1, column=7).number_format = "0.0%"
for row in range(2, last + 1):
    ws.cell(row=row, column=7).number_format = "0.0%"

for i, w in enumerate([6, 12, 30, 11, 11, 11, 9, 22, 40], start=1):
    ws.column_dimensions[get_column_letter(i)].width = w
ws.freeze_panes = "A2"

cs = wb.create_sheet("说明")
for line in [
    ["本项目所有商品为自建样例，不是任何真实商家数据。"],
    [""],
    ["图片存放：E:\\projects\\garment-ai-ops\\assets\\images\\<款号>\\  （仓库外，不进 git）"],
    ["每款一个文件夹，里面固定两张：main.png（主图）、detail.png（细节图）。"],
    ["生成方式：每款一次请求出 2 张：正面全貌（主图）+ 细节特写（细节图），全部归档。"],
    ["中转文件夹：E:\\projects\\garment-ai-ops\\repo\\catalog\\route-pic\\（归档完由脚本清空）"],
    ["提示词：repo\\catalog\\image-prompts.md（一款一份，30 份）"],
    ["归档脚本：python catalog\\tools\\archive_one.py <款号>"],
    ["“可用”四条判定：主体完整 / 属性对得上 / 无穿帮 / 能直接上商品页（见 catalog\\README.md）"],
    ["每款一行：生成张数 = 该款累计出了几张（重出一次 +2）；可用张数 = 最终入档几张（通常 2）。"],
]:
    cs.append(line)
cs.column_dimensions["A"].width = 100

os.makedirs(os.path.dirname(OUT), exist_ok=True)
wb.save(OUT)
print("rebuilt:", OUT, "| rows:", len(rows))
