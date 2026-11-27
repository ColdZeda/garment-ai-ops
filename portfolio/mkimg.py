# -*- coding: utf-8 -*-
"""把展示页要用的图裁好、压到 200 KB 以下，输出到 portfolio/img/。

原图不进 git（`assets\\images\\` 在仓库外），这里只留压过的成品。
UI 截图裁掉左侧栏（里面是本机地址，对外页没意义）。

    python repo\\portfolio\\mkimg.py
"""
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
WORKSPACE = os.path.dirname(REPO)
OUT = os.path.join(HERE, "img")
SCRATCH = os.path.join(WORKSPACE, ".scratch")   # 浏览器截图落在工作区根，不是 repo\ 里
ASSETS = os.path.join(WORKSPACE, "assets", "images")

LIMIT = 200 * 1024          # 每张 < 200 KB

# (源文件, 输出名, 裁切框 None=不裁, 目标宽, 质量)
JOBS = [
    (os.path.join(SCRATCH, "shot-workbench.png"), "ui-query.webp", (300, 35, 1440, 900), 1200, 82),
    (os.path.join(SCRATCH, "shot-admin.png"), "ui-admin.webp", (300, 35, 1440, 900), 1200, 82),
    (os.path.join(SCRATCH, "shot-refuse.png"), "ui-refuse.webp", (300, 35, 1440, 900), 1200, 82),
    (os.path.join(ASSETS, "CO-2601", "main.png"), "product-coat.webp", None, 900, 80),
    (os.path.join(ASSETS, "KA-2601", "main.png"), "product-knit.webp", None, 900, 80),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    total = 0
    for src, name, box, width, q in JOBS:
        if not os.path.isfile(src):
            print("跳过（不存在）：%s" % src)
            continue
        im = Image.open(src).convert("RGB")
        if box:
            im = im.crop(box)
        if im.width > width:
            im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)

        dst = os.path.join(OUT, name)
        # 质量从高往低试，直到低于上限 —— 不靠拍一个质量值碰运气
        for quality in range(q, 40, -4):
            im.save(dst, "WEBP", quality=quality, method=6)
            size = os.path.getsize(dst)
            if size < LIMIT:
                break
        total += size
        flag = "OK " if size < LIMIT else "超了"
        print("%s %-20s %4dx%-4d %6.1f KB  q=%d" % (flag, name, im.width, im.height, size / 1024, quality))
    print("\n合计 %.1f KB（%d 张）" % (total / 1024, len(JOBS)))


if __name__ == "__main__":
    main()
