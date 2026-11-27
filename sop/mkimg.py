# -*- coding: utf-8 -*-
"""SOP 截图：从原始截图裁切 + 画红框标注，输出到 sop/img/。

原始截图不进 git，放在工作区根的 `.scratch/` 里（浏览器截屏与窗口截屏都落在那里）。

    python repo\\sop\\mkimg.py            # 全部重做
    python repo\\sop\\mkimg.py kb-1-admin # 只做一张

两条硬规矩（用户提过一次，别再犯）：

1. **只留该有的界面** —— 桌面、任务栏、别的窗口，一律裁掉；
2. **文件名跟正文对得上**：`<哪份文档>-<第几步>-<是什么>.png`，
   `pipeline-3-result` 就是 `pipeline-sop.md` 第 3 步那张。
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(os.path.dirname(os.path.dirname(HERE)), ".scratch")
OUT = os.path.join(HERE, "img")
RED = (214, 48, 49)

FONT_CANDIDATES = (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc")

# name -> (源文件, 裁切框, [红框], 要不要编号)
JOBS = {
    "pipeline-3-result": dict(
        src="shot-bat01-raw.png",
        crop=(10, 0, 1120, 620),
        black=[(0, 45, 18, 105)],          # 抹掉左边漏出来的一点桌面
        boxes=[(4, 212, 300, 268), (8, 484, 566, 536)],
    ),
    "pipeline-4-summary": dict(
        src="shot-wps3.png",
        crop=(12, 206, 748, 560),
        boxes=[(18, 376, 706, 406)],
        badges=False,
    ),
    "kb-1-admin": dict(
        src="wb-admin.png",
        crop=(330, 88, 1410, 640),
        boxes=[(384, 224, 1132, 302)],     # 文档数 / 总块数 / 基线 三个数
    ),
    "kb-2-feedback": dict(
        src="wb-feedback.png",
        crop=(330, 88, 1410, 620),
        boxes=[(384, 500, 1010, 612)],     # 采纳之后还要做三步
    ),
    "kb-3-refuse": dict(
        src="wb-refuse.png",
        crop=(330, 108, 1412, 562),
        boxes=[(392, 442, 1358, 520)],     # 拒答横幅
    ),
}


def font(size):
    for p in FONT_CANDIDATES:
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                pass
    return ImageFont.load_default()


def render(name):
    j = JOBS[name]
    im = Image.open(os.path.join(SCRATCH, j["src"])).convert("RGB")
    crop = j.get("crop")
    if crop:
        im = im.crop(crop)
    ox, oy = (crop[0], crop[1]) if crop else (0, 0)

    d = ImageDraw.Draw(im)
    for x1, y1, x2, y2 in j.get("black", ()):
        d.rectangle([x1 - ox, y1 - oy, x2 - ox, y2 - oy], fill=(12, 12, 12))

    f = font(15)
    for i, (x1, y1, x2, y2) in enumerate(j.get("boxes", ()), 1):
        x1, y1, x2, y2 = x1 - ox, y1 - oy, x2 - ox, y2 - oy
        d.rounded_rectangle([x1, y1, x2, y2], radius=4, outline=RED, width=3)
        if not j.get("badges", True):
            continue
        r, cx, cy = 11, x2 + 1, y1 - 1        # 编号放右上角，别压住左边第一个字
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=RED)
        t = str(i)
        d.text((cx - d.textlength(t, font=f) / 2, cy - 8), t, font=f, fill=(255, 255, 255))

    os.makedirs(OUT, exist_ok=True)
    dst = os.path.join(OUT, name + ".png")
    im.save(dst, "PNG")
    print("%-22s %4dx%-4d %5.1f KB" % (name, im.width, im.height, os.path.getsize(dst) / 1024))


if __name__ == "__main__":
    for n in (sys.argv[1:] or JOBS):
        render(n)
