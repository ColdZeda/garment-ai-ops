# -*- coding: utf-8 -*-
"""把结果写成 Excel：原列 + 每场景一列 + 元数据列，另加一张汇总表。"""
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

META_COLS = ["_run_id", "_prompt_ver", "_input_hash", "_status", "_cost", "_model"]


def write_xlsx(path, spu_columns, spu_rows, scene_keys, scene_names, records, summary):
    """records: {(款号, scene_key): {text, status, cost, model, prompt_ver, input_hash}}"""
    wb = Workbook()
    ws = wb.active
    ws.title = "文案"

    headers = list(spu_columns) + ["%s（%s）" % (scene_names[s], s) for s in scene_keys] + META_COLS
    ws.append(headers)

    for row in spu_rows:
        code = row.get("款号", "")
        values = [row.get(c, "") for c in spu_columns]
        texts = []
        cost = 0.0
        statuses = []
        models = set()
        vers = set()
        hashes = set()
        for s in scene_keys:
            rec = records.get((code, s)) or {}
            texts.append(rec.get("text", ""))
            cost += float(rec.get("cost") or 0)
            statuses.append(rec.get("status") or "missing")
            if rec.get("model"):
                models.add(rec["model"])
            if rec.get("prompt_ver"):
                vers.add(str(rec["prompt_ver"]))
            if rec.get("input_hash"):
                hashes.add(rec["input_hash"])
        ok = sum(1 for st in statuses if st == "ok")
        status = "ok" if ok == len(scene_keys) else ("partial(%d/%d)" % (ok, len(scene_keys)))
        ws.append(values + texts + [
            summary["run_id"],
            ",".join(sorted(vers)),
            ",".join(sorted(hashes))[:200],
            status,
            round(cost, 6),
            ",".join(sorted(models)),
        ])

    head = Font(bold=True)
    fill = PatternFill("solid", fgColor="EDEDED")
    for c in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=c)
        cell.font = head
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center")
    for i, h in enumerate(headers, start=1):
        width = 12
        if "（" in h and h.endswith("）"):
            width = 42
        elif h in ("名称",):
            width = 24
        elif h in ("_input_hash",):
            width = 24
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "B2"

    s2 = wb.create_sheet("汇总")
    s2.append(["项", "值"])
    for k, v in summary["lines"]:
        s2.append([k, v])
    s2.column_dimensions["A"].width = 26
    s2.column_dimensions["B"].width = 60
    for r in (1,):
        for c in (1, 2):
            s2.cell(row=r, column=c).font = head
            s2.cell(row=r, column=c).fill = fill

    s3 = wb.create_sheet("按场景")
    s3.append(["场景", "条数", "成功", "失败", "成本(%s)" % summary["currency"]])
    for s in scene_keys:
        st = summary["by_scene"].get(s, {})
        s3.append([scene_names[s], st.get("n", 0), st.get("ok", 0), st.get("err", 0), round(st.get("cost", 0), 6)])
    for i, w in enumerate([16, 10, 10, 10, 16], start=1):
        s3.column_dimensions[get_column_letter(i)].width = w
    for c in (1, 2, 3, 4, 5):
        s3.cell(row=1, column=c).font = head
        s3.cell(row=1, column=c).fill = fill

    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    wb.save(path)
    return path
