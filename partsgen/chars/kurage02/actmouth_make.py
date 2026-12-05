# クラゲちゃんの 演技の口（仰天・激怒）を、キバの無い、クラゲちゃんの 形に する（画像生成は 使わない）。
#   もとの絵は、チワの口の 色替え（片側に キバ）だった。作者「キャラ固有の口の形状にしないと違和感」。
#   仰天: キバ（白い三角）と、ふちの外の 小さな かけらを 消す。
#   激怒: 左右が同じ形の、食いしばった口を 描き直す（歯の合わせ目は ゆるい波・キバなし）。
# 使い方: python actmouth_make.py <クラゲちゃんの作業フォルダ>     （もとの絵は _orig_fang/ に 残す）
import sys, os, json, shutil
import numpy as np, cv2
sys.stdout.reconfigure(encoding="utf-8")
W = sys.argv[1]
def imread(p): return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
def imwrite(p, im): cv2.imencode(".png", im)[1].tofile(p)
bk = os.path.join(W, "_orig_fang"); os.makedirs(bk, exist_ok=True)
for n in ("仰天", "激怒"):
    for e in (".png", ".json"):
        s = os.path.join(W, "80_mouth_%s%s" % (n, e)); d = os.path.join(bk, "80_mouth_%s%s" % (n, e))
        if not os.path.exists(d): shutil.copy2(s, d)

# ---- 仰天
PAD = 24
im = cv2.copyMakeBorder(imread(os.path.join(bk, "80_mouth_仰天.png")), PAD, PAD, PAD, PAD, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0)); h, w = im.shape[:2]   # 端で 形の処理が 乱れないように、まわりを 広げる
a = im[..., 3]
n_, lab, st, _ = cv2.connectedComponentsWithStats((a > 40).astype(np.uint8), 8)      # いちばん大きい かたまりだけ 残す
big = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); keep = lab == big
b, g, r = [im[..., i].astype(np.int32) for i in range(3)]
white = keep & (np.minimum(np.minimum(b, g), r) > 150) & (np.arange(h)[:, None] < h * 0.45)   # キバ = 上のほうの 白
white = cv2.dilate(white.astype(np.uint8), np.ones((13, 13), np.uint8))
dark = keep & (white == 0) & (r < 175) & (r > 100) & (g < 90) & (np.arange(h)[:, None] < h * 0.4)   # 口の奥の 濃い赤
col = np.median(im[dark][:, :3], axis=0)
wf = cv2.GaussianBlur(white.astype(np.float32), (0, 0), 2.0)[..., None]
out = im.copy(); out[..., :3] = (col * wf + im[..., :3].astype(np.float32) * (1 - wf)).astype(np.uint8)       # キバを、口の奥の色で 埋める
gray = (r - g < 35) & (np.arange(h)[:, None] > h * 0.75)                                                  # 下の端の 灰色の かけら
out[gray, :3] = (64, 58, 154)
# ふちの外へ 出ている 細い かけら（下と 横の ひげ）を、形を 開いて 落とす
k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (45, 45))
body = cv2.morphologyEx(keep.astype(np.uint8), cv2.MORPH_OPEN, k)
dist = cv2.distanceTransform(body, cv2.DIST_L2, 5)
t = np.clip((dist - 2.6) / 1.4, 0, 1)[..., None]                    # ふちの線を、形の ふちに そって 引き直す（太さ 約 3 画素）
out[..., :3] = (np.array([64, 58, 154], np.float32) * (1 - t) + out[..., :3].astype(np.float32) * t).astype(np.uint8)
out[..., 3] = (np.clip(dist / 1.2, 0, 1) * 255).astype(np.uint8)
ys, xs = np.nonzero(out[..., 3] > 8); x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
at = json.load(open(os.path.join(bk, "80_mouth_仰天.json")))
imwrite(os.path.join(W, "80_mouth_仰天.png"), out[y0:y1, x0:x1])
json.dump({"x": at["x"] + int(x0) - PAD, "y": at["y"] + int(y0) - PAD}, open(os.path.join(W, "80_mouth_仰天.json"), "w"))
print("仰天", x1 - x0, y1 - y0)

# ---- 激怒: 描き直す（4 倍で 描いて 縮める）
src = imread(os.path.join(bk, "80_mouth_激怒.png")); at = json.load(open(os.path.join(bk, "80_mouth_激怒.json")))
sh, sw = src.shape[:2]
LINE = (64, 58, 154)                                  # BGR。口の線の色（#9a3a40）
S = 4; Wd, Hd = 150, 58; pad = 8
cw, ch = (Wd + pad * 2) * S, (Hd + pad * 2) * S
cx = cw / 2.0; hw = Wd * S / 2.0; H = Hd * S
xs_ = np.linspace(-1, 1, 81)
def top(x): return pad * S + 0.22 * H * x * x                      # 口の端が 下がる（への字）
def bot(x): return pad * S + 0.78 * H + 0.20 * H * x * x
pts = [(cx + x * hw, top(x)) for x in xs_] + [(cx + x * hw, bot(x)) for x in xs_[::-1]]
pts = np.array(pts, np.float32)
mask = np.zeros((ch, cw), np.uint8); cv2.fillPoly(mask, [pts.astype(np.int32)], 255, cv2.LINE_AA)
mask = cv2.GaussianBlur(mask, (0, 0), 3.0 * S); mask = ((mask > 128) * 255).astype(np.uint8)   # 角を 丸める
lw = int(3.6 * S)
inner = cv2.erode(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (lw * 2 + 1, lw * 2 + 1)))
rgb = np.zeros((ch, cw, 3), np.uint8); rgb[:] = LINE
rgb[inner > 0] = (255, 255, 255)
# 歯の合わせ目: まん中を通る、ゆるい波（左右対称）。縦の 歯の境目は 細く 4 本
mid = [(cx + x * hw * 0.93, (top(x) + bot(x)) / 2.0 + 0.045 * H * np.cos(x * np.pi * 3)) for x in np.linspace(-1, 1, 121)]
tl = np.zeros((ch, cw), np.uint8)
cv2.polylines(tl, [np.array(mid, np.int32)], False, 255, int(2.4 * S), cv2.LINE_AA)
for x in (-0.6, -0.2, 0.2, 0.6):
    xm = cx + x * hw; ym = (top(x) + bot(x)) / 2.0 + 0.045 * H * np.cos(x * np.pi * 3)
    cv2.line(tl, (int(xm), int(ym - 0.13 * H)), (int(xm), int(ym + 0.13 * H)), 150, int(1.4 * S), cv2.LINE_AA)
tl = (tl.astype(np.float32) / 255.0 * (inner > 0))[..., None]
rgb = (rgb * (1 - tl) + np.array(LINE, np.float32) * tl).astype(np.uint8)
big_ = np.dstack([rgb, mask])
small = cv2.resize(big_, (cw // S, ch // S), interpolation=cv2.INTER_AREA)
ox = at["x"] + sw / 2.0 - small.shape[1] / 2.0; oy = at["y"] + sh / 2.0 - small.shape[0] / 2.0   # もとの絵と 同じ まん中
imwrite(os.path.join(W, "80_mouth_激怒.png"), small)
json.dump({"x": int(round(ox)), "y": int(round(oy))}, open(os.path.join(W, "80_mouth_激怒.json"), "w"))
print("激怒", small.shape[1], small.shape[0], int(round(ox)), int(round(oy)))
