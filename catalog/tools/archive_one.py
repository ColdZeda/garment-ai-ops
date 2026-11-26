# -*- coding: utf-8 -*-
"""把 route-pic 里某一款的 2 张图归档，并更新台账。

用法：
    python catalog/tools/archive_one.py KA-2601
    python catalog/tools/archive_one.py KA-2601 --dry-run   # 只看会怎么改，不动文件

规则：
    文件名编号小的（没有编号算 0）-> assets/images/<款号>/main.<ext>
    编号大的                        -> detail.<ext>
    编号相同则按修改时间，先下载的当 main
    台账：生成张数 +2，可用张数 = 2，归档文件 = main + detail
"""
import argparse
import csv
import os
import re
import shutil
import sys
from datetime import datetime

BASE = r"E:\projects\garment-ai-ops"
REPO = os.path.join(BASE, "repo")
INBOX = os.path.join(REPO, "catalog", "route-pic")
IMAGES = os.path.join(BASE, "assets", "images")
LOG = os.path.join(BASE, "assets", "image-log.xlsx")
SPU = os.path.join(REPO, "catalog", "spu.csv")
EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def load_codes():
    with open(SPU, encoding="utf-8") as f:
        return [r["款号"] for r in csv.DictReader(f)]


def pick_images():
    if not os.path.isdir(INBOX):
        sys.exit("中转目录不存在: " + INBOX)
    out = []
    for n in os.listdir(INBOX):
        p = os.path.join(INBOX, n)
        if os.path.isfile(p) and os.path.splitext(n)[1].lower() in EXTS:
            out.append(p)
    out.sort(key=lambda p: (_seq_no(p), os.path.getmtime(p)))
    return out


def _seq_no(path):
    """取文件名里最后一个括号编号；没有编号按 0 算（最小，当 main）。"""
    m = re.search(r"\((\d+)\)", os.path.basename(path))
    return int(m.group(1)) if m else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spu")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    code = a.spu.strip().upper()
    if code not in load_codes():
        sys.exit("款号不在 spu.csv 里: " + code)

    files = pick_images()
    if len(files) != 2:
        print("route-pic 里应当有 2 张图，实际 %d 张：" % len(files))
        for p in files:
            print("   ", os.path.basename(p))
        sys.exit(2)

    dest = os.path.join(IMAGES, code)
    plan = []
    for i, src in enumerate(files, 1):
        ext = os.path.splitext(src)[1].lower()
        name = ("main" if i == 1 else "detail") + ext
        t = datetime.fromtimestamp(os.path.getmtime(src)).strftime("%H:%M:%S")
        plan.append((src, os.path.join(dest, name)))
        print("  第%d张 %s  %-42s -> %s" % (i, t, os.path.basename(src), name))

    if a.dry_run:
        print("(dry-run：未改动任何文件)")
        return

    os.makedirs(dest, exist_ok=True)
    for src, target in plan:
        if os.path.exists(target):
            os.remove(target)
        shutil.move(src, target)

    from openpyxl import load_workbook

    wb = load_workbook(LOG)
    ws = wb["出图台账"]
    hdr = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(hdr) if h}
    row = None
    for r in range(2, ws.max_row + 1):
        if ws.cell(row=r, column=col["款号"]).value == code:
            row = r
            break
    if row is None:
        sys.exit("台账里找不到款号行: " + code)

    gen = ws.cell(row=row, column=col["生成张数"]).value or 0
    ws.cell(row=row, column=col["生成张数"]).value = gen + 2
    ws.cell(row=row, column=col["可用张数"]).value = 2
    ws.cell(row=row, column=col["归档文件"]).value = "main + detail"
    from openpyxl.utils import get_column_letter

    g = get_column_letter(col["生成张数"])
    u = get_column_letter(col["可用张数"])
    ws.cell(row=row, column=col["可用率"]).value = '=IF(%s%d=0,"",%s%d/%s%d)' % (g, row, u, row, g, row)
    wb.save(LOG)

    codes = set(load_codes())
    done = 0
    for r in range(2, ws.max_row + 1):
        if ws.cell(row=r, column=col["款号"]).value in codes and ws.cell(row=r, column=col["可用张数"]).value:
            done += 1
    print("已归档:", dest)
    print("台账: 生成 %d / 可用 2 ｜ 进度 %d / 30 款" % (gen + 2, done))


if __name__ == "__main__":
    main()
