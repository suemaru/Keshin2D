# -*- coding: utf-8 -*-
"""手のシートの 手を 1 つずつ、その場で 左右に返す（並びは そのまま）。実験 46。

  python sheetflip.py <入力.png> <出力.png>

handparts.py は、手のシートの絵を「画面の左の手（キャラの右手）」として 使い、画面の右の手は 左右を返して作る。
画面の右の手（キャラの左手）として 描かせた シート（prompt_84・86）は、この道具で 手ごとに 返してから 組み立てる
（シートごと返すと、手の並びも 逆になり、左端の 大きさ合わせの パーが 右端へ移る）。
手と手の間の すき間（不透明な画素の無い 列）で 区切って、区切りごとに 返す。
"""
import sys

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
src, dst = sys.argv[1], sys.argv[2]
im = np.array(Image.open(src).convert("RGBA"))
a = im[:, :, 3] > 8
cols = a.any(0)
runs, x = [], 0
W = im.shape[1]
while x < W:   # 不透明な画素の ある 列の かたまり
    if cols[x]:
        x0 = x
        while x < W and cols[x]:
            x += 1
        runs.append((x0, x))
    else:
        x += 1
out = im.copy()
for x0, x1 in runs:
    out[:, x0:x1] = im[:, x0:x1][:, ::-1]
Image.fromarray(out).save(dst)
print("返した手: %d 個 %s → %s" % (len(runs), [(int(p), int(q)) for p, q in runs], dst))
