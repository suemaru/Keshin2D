# -*- coding: utf-8 -*-
"""大泣き: シンプルな瞳（1 色のベタ塗り + 太いふち）と、丸い涙の玉を、道具で描く（画像生成なし）。

  使い方: naki_simple.py <作業フォルダ> [<モデル名>]
  出る物: 27_iris_uru.png（ベタ塗りの瞳）・80_over_涙玉.png と .json（涙の玉。モデルの座標）
  モデル名を書くと、涙の玉の位置と大きさを、そのモデル（models/<モデル名>/model.json）の白目の位置から決め、
  瞳のふちの色を、もとの瞳のいちばん濃い所の色から決める。書かなければ、チワの値（前と同じ絵）。
"""
import sys, os, json, shutil
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
W = sys.argv[1]
def imread(p): return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)

# ---- 瞳: もとの瞳（30_iris_base）の 形を そのまま使い、中を 1 色で 塗って、ふちを 太く 濃くする
base = imread(os.path.join(W, "30_iris_base.png")); a = base[..., 3] > 128
ys, xs = np.nonzero(a); dia = xs.max() - xs.min()
dist = cv2.distanceTransform(a.astype(np.uint8), cv2.DIST_L2, 5)
# 中の色: もとの瞳の、まん中より少し下（オレンジの所）の 色
cy, cx = (ys.min() + ys.max()) // 2, (xs.min() + xs.max()) // 2
band = base[int(cy + dia * 0.05):int(cy + dia * 0.2), int(cx - dia * 0.25):int(cx + dia * 0.25), :3].reshape(-1, 3)
fill = np.median(band, axis=0)
rimc = np.array([18, 24, 62], np.float32)           # 濃い茶色（BGR）
MODEL = sys.argv[2] if len(sys.argv) > 2 else None
if MODEL:                                           # キャラごと: もとの瞳の、暗い 1 割の色を、少し濃くした色
    px = base[a][:, :3].astype(np.float32); lum_ = px @ np.array([0.114, 0.587, 0.299], np.float32)
    rimc = np.median(px[lum_ <= np.percentile(lum_, 10)], axis=0) * 0.85
ring = dia * 0.085
t = np.clip((dist - ring) / 2.0, 0, 1)[..., None]   # ふちから ring 画素までが 濃い線。境目は 2 画素で なめらかに
out = np.zeros_like(base)
out[..., :3] = (rimc * (1 - t) + fill * t).astype(np.uint8)
out[..., 3] = base[..., 3]
dst = os.path.join(W, "27_iris_uru.png")
if os.path.isfile(dst):
    os.makedirs(os.path.join(W, "_tries"), exist_ok=True); shutil.copy(dst, os.path.join(W, "_tries", "27_iris_uru_wet.png"))
cv2.imencode(".png", out)[1].tofile(dst)
print("iris", out.shape, "色 BGR", fill.astype(int).tolist(), "ふち", round(ring, 1))

# ---- 涙の玉: 半透明の 丸い玉（うすい水色・ふちは 少し濃い 細い線・左上に 白いつや）。モデルの座標に 描く
S = 3                                               # なめらかに するため、3 倍で描いて 縮める
X0, Y0, CW, CH = 1100, 760, 820, 280
im = Image.new("RGBA", (CW * S, CH * S), (0, 0, 0, 0)); D = ImageDraw.Draw(im)
def bead(x, y, r):
    x, y, r = (x - X0) * S, (y - Y0) * S, r * S
    D.ellipse([x - r, y - r, x + r, y + r], fill=(236, 246, 253, 175), outline=(100, 155, 205, 250), width=max(3, int(r * 0.11)))
    D.ellipse([x - r * 0.62, y - r * 0.2, x + r * 0.62, y + r * 0.78], fill=(255, 255, 255, 60))                     # 下の ふくらみ（少し 明るい）
    D.ellipse([x - r * 0.55, y - r * 0.6, x - r * 0.05, y - r * 0.18], fill=(255, 255, 255, 245))                    # 白いつや
    D.ellipse([x + r * 0.2, y + r * 0.35, x + r * 0.42, y + r * 0.52], fill=(255, 255, 255, 200))
BEADS = [(1262, 862, 33), (1384, 857, 21), (1627, 857, 21), (1748, 862, 33), (1300, 938, 10), (1708, 934, 10)]      # 目と 同じ動きで 付く（目の大きさ +0.2 で 外へ 1.2 倍 動くぶんを 見込んだ位置）。下まぶたの 外寄り・目頭（左右）と、ほほの 小さい粒
if MODEL:                                           # キャラごと: 白目の箱（幅 w・下の端）から 決める。割合は チワの 玉の 位置
    ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
    by = {l["name"]: l for l in json.load(open(os.path.join(ROOT, "models", MODEL, "model.json"), encoding="utf-8"))["layers"]}
    BEADS = []
    for nm, us in (("白目R", (0.332, 0.851, 0.494)), ("白目L", (0.668, 0.153, 0.506))):
        L = by[nm]; x, w, bt, k = L["x"], L["w"], L["y"] + L["h"], L["w"] / 235.0
        BEADS += [(x + us[0] * w, bt + 2 * k, 33 * k), (x + us[1] * w, bt - 3 * k, 21 * k), (x + us[2] * w, bt + 78 * k, 10 * k)]
    x0 = min(b[0] - b[2] for b in BEADS); x1 = max(b[0] + b[2] for b in BEADS); y0 = min(b[1] - b[2] for b in BEADS); y1 = max(b[1] + b[2] for b in BEADS)
    X0, Y0 = int(x0 - 40), int(y0 - 40); CW, CH = int(x1 + 40) - X0, int(y1 + 40) - Y0
    im = Image.new("RGBA", (CW * S, CH * S), (0, 0, 0, 0)); D = ImageDraw.Draw(im)
for b in BEADS: bead(*b)
im = im.resize((CW, CH), Image.LANCZOS)
dst = os.path.join(W, "80_over_涙玉.png"); im.save(dst)
json.dump({"x": X0, "y": Y0}, open(dst[:-4] + ".json", "w"))
print("beads", im.size)
