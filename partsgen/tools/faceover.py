# -*- coding: utf-8 -*-
"""顔に重ねる絵（涙の筋 など）を作る。実験 24。
  python faceover.py <モデル名> <作業フォルダ> <名前> <描き足した絵.png> <見本.png> [--cy 800 --cx 1500 --half 560 --dy 70]

見本 = その表情の顔を、髪なしで 決まった枠（regress.py shoot の zoom = 1060/half）で撮った絵。
描き足した絵 = 見本と 同じキャンバスに、重ねる物（涙）だけを 描き足した絵。
見本と違う所だけを 切り出して、モデルの座標で <作業フォルダ>/80_over_<名前>.png（と 置く場所の .json）に書く。
"""
import sys, os, json, argparse
import numpy as np, cv2
sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser(); ap.add_argument("model"); ap.add_argument("work"); ap.add_argument("name"); ap.add_argument("img"); ap.add_argument("ref")
ap.add_argument("--cx", type=float, default=1500); ap.add_argument("--cy", type=float, default=800); ap.add_argument("--half", type=float, default=560); ap.add_argument("--dy", type=float, default=70)
ap.add_argument("--thr", type=int, default=36)
o = ap.parse_args()
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
m = json.load(open(os.path.join(ROOT, "models", o.model, "model.json"), encoding="utf-8"))
L = [l for l in m["layers"] if l["name"] == "輪郭ベース"][0]
def imread(p): return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)[..., :3]
def ell(n): return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
PAD = 200; X0, Y0 = L["x"] - PAD, L["y"] - PAD; Wd, H = L["w"] + 2 * PAD, L["h"] + 2 * PAD
im, ref = imread(o.img), imread(o.ref)
u = 2 * o.half / im.shape[0]
M = np.float32([[u, 0, (o.cx - o.half) - X0], [0, u, (o.cy - o.half) - Y0 - o.dy]])
warp = lambda a: cv2.warpAffine(a, M, (Wd, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
big, rb = warp(im), warp(ref)
dv = np.abs(big.astype(int) - rb.astype(int)).sum(2)
mk = cv2.morphologyEx((dv > o.thr).astype(np.uint8), cv2.MORPH_OPEN, ell(3))
mk = cv2.morphologyEx(mk, cv2.MORPH_CLOSE, ell(9))
n, lab, st, _ = cv2.connectedComponentsWithStats(mk)
keep = np.zeros((H, Wd), np.uint8)
for i in range(1, n):
    if st[i, cv2.CC_STAT_AREA] > 120: keep[lab == i] = 1
cs, _ = cv2.findContours(keep, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); cv2.drawContours(keep, cs, -1, 1, -1)      # 中の 見本と同じ色の所（白いつや など）も 入れる
al = cv2.GaussianBlur(keep * 255, (0, 0), 0.9)
ys, xs = np.nonzero(al > 2); y0, y1, x0, x1 = ys.min() - 3, ys.max() + 4, xs.min() - 3, xs.max() + 4
dst = os.path.join(o.work, "80_over_%s.png" % o.name)
cv2.imencode(".png", np.dstack([big[y0:y1, x0:x1], al[y0:y1, x0:x1]]))[1].tofile(dst)
json.dump({"x": int(X0 + x0), "y": int(Y0 + y0)}, open(dst[:-4] + ".json", "w"))
print("ok", dst, "x", X0 + x0, "y", Y0 + y0, "w", x1 - x0, "h", y1 - y0, "画素", int(keep.sum()))
