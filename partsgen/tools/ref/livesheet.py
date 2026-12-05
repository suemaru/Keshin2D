# -*- coding: utf-8 -*-
"""livecap.mjs で録ったコマを、時刻つきで 1 枚に並べる（動きを、目で追う用）。

  ../.venv/Scripts/python.exe -I partsgen/tools/ref/livesheet.py <録画フォルダ> <出力.png> <開始秒> <終了秒> [--step 2] [--cols 6] [--cell 420] [--crop x0,y0,x1,y1]

--crop は、コマの中の範囲（0〜1 の割合）。顔だけを大きく見るときに使う（例: --crop 0.2,0.1,0.8,0.7）。
1 枚に入りきらないときは、<出力>_01.png … と分ける（1 枚に 5 行まで）。
"""
import argparse, json, os, sys
from PIL import Image, ImageDraw

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("dir"); ap.add_argument("out"); ap.add_argument("t0", type=float); ap.add_argument("t1", type=float)
ap.add_argument("--step", type=int, default=2); ap.add_argument("--cols", type=int, default=6); ap.add_argument("--cell", type=int, default=420)
ap.add_argument("--rows", type=int, default=5); ap.add_argument("--crop", default="")
o = ap.parse_args()
times = json.load(open(os.path.join(o.dir, "frames.json"), encoding="utf-8"))
if isinstance(times, dict):
    times = times.get("t") or times.get("times") or []
files = sorted(f for f in os.listdir(o.dir) if f.startswith("f") and f.endswith((".jpg", ".png")))
pick = [i for i in range(min(len(files), len(times))) if o.t0 <= times[i] < o.t1][::o.step]
if not pick:
    sys.exit("その時間のコマがありません（録画は %.1f 秒まで）" % (times[-1] if times else 0))
crop = [float(v) for v in o.crop.split(",")] if o.crop else None
cells = []
for i in pick:
    im = Image.open(os.path.join(o.dir, files[i])).convert("RGB")
    if crop:
        w, h = im.size
        im = im.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
    im = im.resize((o.cell, max(1, round(im.size[1] * o.cell / im.size[0]))), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 58, 16], fill=(0, 0, 0)); d.text((4, 2), "%.2f" % times[i], fill=(255, 255, 255))
    cells.append(im)
per = o.cols * o.rows
os.makedirs(os.path.dirname(os.path.abspath(o.out)), exist_ok=True)
base, ext = os.path.splitext(o.out)
for k in range(0, len(cells), per):
    part = cells[k:k + per]
    ch = part[0].size[1]
    rows = (len(part) + o.cols - 1) // o.cols
    sheet = Image.new("RGB", (o.cols * o.cell, rows * ch), (255, 255, 255))
    for j, c in enumerate(part):
        sheet.paste(c, ((j % o.cols) * o.cell, (j // o.cols) * ch))
    p = o.out if len(cells) <= per else "%s_%02d%s" % (base, k // per, ext)
    sheet.save(p)
    print(p, sheet.size, "（%.2f〜%.2f 秒）" % (times[pick[k]], times[pick[min(k + per, len(pick)) - 1]]))
