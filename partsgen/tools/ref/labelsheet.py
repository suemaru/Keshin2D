# -*- coding: utf-8 -*-
# 絵を、ラベル（番号・「前」「今」など）を付けて、行と列に並べる。人に選んでもらう 見比べの絵を作る。
#   labelsheet.py <出力.png> <列の数> "ラベル=絵.png" "ラベル=絵.png" ...
# 絵は、どれも同じ大きさにする（regress.py shoot の --size で撮った物）。左上から、横へ並べる。
import sys
from PIL import Image, ImageDraw, ImageFont
out, cols = sys.argv[1], int(sys.argv[2])
items = [a.split("=", 1) for a in sys.argv[3:]]
ims = [Image.open(p).convert("RGB") for _, p in items]
w, h = ims[0].size
rows = (len(ims) + cols - 1) // cols
bar = 56
sheet = Image.new("RGB", (cols * w + (cols - 1) * 8, rows * (h + bar) + (rows - 1) * 8), (255, 255, 255))
try:
    font = ImageFont.truetype("C:/Windows/Fonts/meiryob.ttc", 34)
except Exception:
    font = ImageFont.load_default()
d = ImageDraw.Draw(sheet)
for i, ((lab, _), im) in enumerate(zip(items, ims)):
    x, y = (i % cols) * (w + 8), (i // cols) * (h + bar + 8)
    d.rectangle([x, y, x + w, y + bar], fill=(30, 30, 30))
    d.text((x + 14, y + 8), lab, fill=(255, 255, 255), font=font)
    sheet.paste(im.resize((w, h)), (x, y + bar))
sheet.save(out)
print(out, sheet.size)
