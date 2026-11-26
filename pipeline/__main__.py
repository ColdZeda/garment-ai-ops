# -*- coding: utf-8 -*-
"""CLI 入口：python -m pipeline run --input catalog/spu.csv --out out.xlsx"""
import argparse
import os
import sys
import uuid

from .config import SCENES, Settings, load_env, load_export_map
from .runner import Runner, build_summary, read_input
from .writer import write_xlsx

ALL_SCENES = list(SCENES.keys())


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pipeline", description="服装电商文案批量产线")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="跑一批")
    r.add_argument("--input", default="catalog/spu.csv", help="输入表（CSV），默认 catalog/spu.csv")
    r.add_argument("--out", default="out.xlsx", help="输出 Excel，默认 out.xlsx")
    r.add_argument("--scenes", default=",".join(ALL_SCENES), help="场景，逗号分隔：%s" % ",".join(ALL_SCENES))
    r.add_argument("--limit", type=int, default=0, help="只跑前 N 款（调试用）")
    r.add_argument("--workers", type=int, default=0, help="并发数，默认取配置")
    r.add_argument("--fail-after", type=int, default=None, help="模拟断网：成功 N 次后中断（验收用）")
    r.add_argument("--dry-run", action="store_true", help="只渲染不调用模型")
    r.add_argument("--env", default=None, help="模型配置路径，默认工作区根 llm.env")

    ap.add_argument("--version", action="version", version="pipeline 0.1.0")
    a = ap.parse_args(argv)

    if a.cmd != "run":
        ap.print_help()
        return 2

    scenes = [s.strip() for s in a.scenes.split(",") if s.strip()]
    bad = [s for s in scenes if s not in SCENES]
    if bad:
        raise SystemExit("未知场景: %s（可选 %s）" % (", ".join(bad), ", ".join(ALL_SCENES)))

    settings = load_env(a.env)
    if a.workers:
        settings.workers = a.workers

    export_map = load_export_map()
    fields, rows, raw_cols, miss = read_input(a.input, export_map)
    if a.limit:
        rows = rows[: a.limit]
    if miss:
        print("提醒：输入表里没找到这些字段，按空值处理 ->", ", ".join(miss))

    runner = Runner(settings, scenes, workers=settings.workers, fail_after=a.fail_after)

    if a.dry_run:
        n = 0
        for i, row in enumerate(rows):
            for s in scenes:
                prompt, ver = runner.build_prompt(row, s, i)
                n += 1
                if n <= 2:
                    print("-" * 60)
                    print("[%s / %s] 版本 %s，%d 字" % (row.get("款号"), s, ver, len(prompt)))
                    print(prompt[:600] + ("…" if len(prompt) > 600 else ""))
        print("-" * 60)
        print("dry-run：%d 款 × %d 场景 = %d 条，未调用模型" % (len(rows), len(scenes), n))
        return 0

    run_id = "r" + uuid.uuid4().hex[:10]
    state_path = os.path.abspath(a.out) + ".state.json"
    scene_names = {s: SCENES[s][1] for s in scenes}

    done, meta = runner.run(rows, state_path, run_id)
    summary = build_summary(done, meta, settings, run_id, a.input, scenes, scene_names, rows)
    out = write_xlsx(a.out, list(export_map.keys()), rows, scenes, scene_names, done, summary)

    print("=" * 60)
    for k, v in summary["lines"]:
        print("%-26s %s" % (k, v))
    print("-" * 60)
    print("输出：", os.path.abspath(out))
    print("状态：", state_path, "（重跑会自动跳过已完成且未变的条目）")
    return 0 if meta["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
