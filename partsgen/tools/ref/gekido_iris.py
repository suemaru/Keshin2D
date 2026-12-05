# -*- coding: utf-8 -*-
"""激怒（実験 28）: 怒った瞳を、もとの瞳（30_iris_base）から 道具で 描く（画像生成なし）。

  使い方: gekido_iris.py <作業フォルダ>
  出る物: 28_iris_angry.png（縦に 細い 瞳孔。ハイライトなし。作者が 4 通りの 候補から 選んだ形）。「red」を 付けると、29_iris_angry_red.png（同じ形で 瞳を 赤く = 選ばれなかった 候補）も 描く
  もとの瞳の 瞳孔と 白い ハイライトを、左右の 色で 埋めてから、まん中に 細い 縦の 瞳孔を 描く。上を 少し 暗くして、ふちを 濃くする
"""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np, cv2
W = sys.argv[1]
def imread(p): return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
def imwrite(p, im): cv2.imencode(".png", im)[1].tofile(p)

base = imread(os.path.join(W, "30_iris_base.png")).astype(np.float32)
a = base[..., 3] > 128
ys, xs = np.nonzero(a)
x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
dia = x1 - x0; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
bgr = base[..., :3].copy()
lum = bgr @ np.array([0.114, 0.587, 0.299], np.float32)
sat = bgr.max(axis=2) - bgr.min(axis=2)

# 1) 瞳孔（とても 暗い）と ハイライト（白い = 明るくて 色みが 無い）を 見つけて、少し 広げる
hole = a & ((lum < 40) | ((lum > 170) & (sat < 70)))
hole = cv2.dilate(hole.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
# 2) 横の 並びごとに、穴の 左右の 色で 埋める（瞳の 塗りは、横には ほぼ 同じ色）
fill = bgr.copy()
for y in range(y0, y1 + 1):
    row = np.nonzero(hole[y] & a[y])[0]
    if not len(row):
        continue
    ok = np.nonzero(a[y] & ~hole[y])[0]
    if len(ok) < 2:
        continue
    for c in range(3):
        fill[y, row, c] = np.interp(row, ok, bgr[y, ok, c])
fill = cv2.GaussianBlur(fill, (0, 0), 7.0) * hole[..., None] + fill * (~hole[..., None])

def make(shift_red):
    im = fill.copy()
    if shift_red:   # 赤く: オレンジ・黄を 赤へ（色合いを 回して、少し 濃く）
        hsv = cv2.cvtColor(np.clip(im, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 0] = (hsv[..., 0] - 11) % 180          # OpenCV の 色合いは 0〜179（赤 = 0）。オレンジ 12〜20 → 赤 1〜9
        hsv[..., 1] = np.clip(hsv[..., 1] * 1.12 + 10, 0, 255)
        hsv[..., 2] = np.clip(hsv[..., 2] * 0.97, 0, 255)
        im = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    # 上を 少し 暗く（にらんだ目の 影）
    yy = (np.arange(im.shape[0], dtype=np.float32)[:, None] - y0) / max(1, y1 - y0)
    im *= (0.72 + 0.28 * np.clip((yy - 0.05) / 0.5, 0, 1))[..., None]
    # ふちを 濃く（直径の 6%）
    dist = cv2.distanceTransform(a.astype(np.uint8), cv2.DIST_L2, 5)
    t = np.clip((dist - dia * 0.06) / 3.0, 0, 1)[..., None]
    im = np.array([14, 16, 44], np.float32) * (1 - t) + im * t
    # 縦に 細い 瞳孔（上下の とがった 形）。3 倍で 描いて 縮める
    S = 3
    m = np.zeros((im.shape[0] * S, im.shape[1] * S), np.uint8)
    hw, hh = dia * 0.052, dia * 0.33
    n = 80
    th = np.linspace(-np.pi / 2, np.pi / 2, n)
    right = [(cx + hw * np.cos(t_) ** 1.6, cy + 0.02 * dia + hh * np.sin(t_)) for t_ in th]
    left = [(cx - hw * np.cos(t_) ** 1.6, cy + 0.02 * dia + hh * np.sin(t_)) for t_ in th[::-1]]
    pts = (np.array(right + left) * S).astype(np.int32)
    cv2.fillPoly(m, [pts], 255, lineType=cv2.LINE_AA)
    m = cv2.resize(m, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_AREA).astype(np.float32)[..., None] / 255
    im = np.array([8, 6, 18], np.float32) * m + im * (1 - m)
    out = np.zeros_like(base)
    out[..., :3] = im; out[..., 3] = base[..., 3]
    return np.clip(out, 0, 255).astype(np.uint8)

imwrite(os.path.join(W, "28_iris_angry.png"), make(False))
if "red" in sys.argv[2:]:
    imwrite(os.path.join(W, "29_iris_angry_red.png"), make(True))
print("瞳の 直径", int(dia), "まん中", int(cx), int(cy), "→ 28_iris_angry.png")
