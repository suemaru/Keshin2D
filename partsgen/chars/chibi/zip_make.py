# チビのファスナーの引き手（水色の板）を、もとの体の絵（_orig_46_3x.png）から切り出して、3 枚の絵を作る（画像生成は使わない）
#   46_body_plain_placed.png  引き手を取ったあとの体（跡は、下のファスナーの帯を上下に返して埋め、両わきは服の色で埋める）
#   49_zip_pull_placed.png    引き手（水色の板。留め具の重なっていた所は、水色で埋める）
#   56_zip_bar_placed.png     留め具（灰色の棒の、板に重なる所。板の手前に、動かさずに置く）
# 使い方: python chibi_zip_make.py <作業フォルダ chibi>
import sys
import numpy as np, cv2
class ndi:   # scipy が 無いので、cv2 で 同じ 働きを 作る
    K = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))
    @staticmethod
    def binary_dilation(m, iterations=1): return cv2.dilate(m.astype(np.uint8), ndi.K, iterations=iterations) > 0
    @staticmethod
    def binary_erosion(m, iterations=1): return cv2.erode(m.astype(np.uint8), ndi.K, iterations=iterations) > 0
    @staticmethod
    def binary_opening(m, iterations=1): return ndi.binary_dilation(ndi.binary_erosion(m, iterations), iterations)
    @staticmethod
    def binary_closing(m, iterations=1):
        q = np.pad(m, iterations + 2); return ndi.binary_erosion(ndi.binary_dilation(q, iterations), iterations)[iterations + 2:-(iterations + 2), iterations + 2:-(iterations + 2)]
    @staticmethod
    def binary_fill_holes(m):
        q = np.pad((~m).astype(np.uint8), 1, constant_values=1); cv2.floodFill(q, None, (0, 0), 2); return (q != 2)[1:-1, 1:-1] | m
sys.stdout.reconfigure(encoding="utf-8")
W = sys.argv[1]
im = cv2.imread(W + "/_orig_46_3x.png", cv2.IMREAD_UNCHANGED)      # BGRA
H, Wd = im.shape[:2]
b, g, r, a = [im[..., i].astype(int) for i in range(4)]
OX, OY = 1308, 3320                                                  # 確かめの絵 _check/zip_3x.png の左上
reg = np.zeros((H, Wd), bool); reg[OY + 150:OY + 500, OX + 100:OX + 370] = True
cyan = (b > 170) & (r < 110) & (g > 130) & (a > 200) & reg
cyan = ndi.binary_opening(cyan, iterations=1)
n, lab, st, _ = cv2.connectedComponentsWithStats(cyan.astype(np.uint8), connectivity=8); cyan = np.isin(lab, [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > 300])
hull = cv2.convexHull(np.argwhere(cyan)[:, ::-1].astype(np.int32)); fill = np.zeros((H, Wd), np.uint8); cv2.fillConvexPoly(fill, hull, 1); fill = fill > 0   # 板の面（水色の所を 包む 形。窓と、留め具の重なりも 入る）
tab = ndi.binary_dilation(fill, iterations=11)                          # ふちの こげ茶の線まで
ys, xs = np.where(tab); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
print("板の範囲（3 倍の絵）", x0, x1, y0, y1)

# 留め具: 灰色の棒の、板に重なる所（決まった 四角。もとの絵の まま）
bar = np.zeros_like(tab); bar[y0 - 2:OY + 274, OX + 209:OX + 264] = True
bar_rgba = im.copy(); bar_rgba[..., 3] = np.where(bar, im[..., 3], 0)
soft = cv2.GaussianBlur(bar.astype(np.float32), (0, 0), 0.8)
bar_rgba[..., 3] = (np.clip(soft * 1.6 - 0.3, 0, 1) * im[..., 3]).astype(np.uint8)
cv2.imwrite(W + "/56_zip_bar_placed.png", bar_rgba)

# 引き手: 板。留め具の跡は、まわりの色（水色）でならす
pull = im.copy()
hole = (ndi.binary_dilation(bar, iterations=5) & tab).astype(np.uint8) * 255
pull[..., :3] = cv2.inpaint(np.ascontiguousarray(im[..., :3]), hole, 6, cv2.INPAINT_TELEA)
pull[..., :3][(hole > 0) & fill] = np.median(im[..., :3][cyan], 0).astype(np.uint8)   # 留め具の跡は、板の 水色 1 色に（ならした色だと、板が 揺れたとき 灰色の にじみが 留め具の わきに のぞいた）
# 板の上のふち（留め具で切れていた こげ茶の線）は、ならした色のまま（留め具の下に隠れる）
ta = cv2.GaussianBlur(tab.astype(np.float32), (0, 0), 1.0)
edge_dark = (r + g + b < 260)                                           # 線の外側（服の色）を、板に入れない
keep = fill | (tab & edge_dark) | ndi.binary_dilation(fill, iterations=5)
ka = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 0.9)
pull[..., 3] = (np.clip(ka * 1.6 - 0.3, 0, 1) * im[..., 3]).astype(np.uint8)
# 窓（板の まん中の 四角い穴）を 抜く。もとの絵では、窓の中に ファスナーの歯が 描いてあり、板と一緒に 揺れて 変だった（下の 本物の ファスナーが 見えるように する）
dk = ((r + g + b < 200) & ndi.binary_erosion(fill, iterations=16)).astype(np.uint8)
n_, lab_, st_, _ = cv2.connectedComponentsWithStats(dk, connectivity=8)
if n_ > 1:
    frame = ndi.binary_fill_holes(lab_ == 1 + int(np.argmax(st_[1:, cv2.CC_STAT_AREA])))
    win = ndi.binary_erosion(frame, iterations=8)                        # 黒い枠は 残す
    wa = cv2.GaussianBlur(win.astype(np.float32), (0, 0), 0.8)
    pull[..., 3] = (pull[..., 3] * (1 - np.clip(wa * 1.6 - 0.3, 0, 1))).astype(np.uint8)
    print("窓", int(win.sum()), "画素")
cv2.imwrite(W + "/49_zip_pull_placed.png", pull)

# 体: 板の跡を埋める
body = im.copy()
big = ndi.binary_dilation(tab, iterations=16)
rgb = body[..., :3].astype(np.float32); src0 = rgb.copy()
for y in range(y0 - 5, y1 + 6):                                          # 両わきの服の色を、横につなぐ
    xr = np.where(big[y])[0]
    if len(xr) == 0: continue
    xa, xb = xr.min() - 3, xr.max() + 3
    ca, cb = np.median(src0[y, xa - 12:xa - 2], 0), np.median(src0[y, xb + 2:xb + 12], 0)
    t = np.linspace(0, 1, xb - xa)[:, None]
    rgb[y, xa:xb] = ca * (1 - t) + cb * t
zx0, zx1 = OX + 180, OX + 287                                           # 下のファスナーの帯（線を含む）
yb = y1 + 8                                                              # 板の下の端の、少し下（ここから上へ、下の帯を返して写す）
ytop = OY + 205
src = im[..., :3].astype(np.float32)
for y in range(ytop, yb):
    rgb[y, zx0:zx1] = src[yb + (yb - y), zx0:zx1]
body[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
m = ndi.binary_dilation(big, iterations=3).astype(np.float32)           # 継ぎ目を 少し なじませる（板の跡の ふちだけ）
blur = cv2.GaussianBlur(body[..., :3], (0, 0), 1.2)
ring = (cv2.GaussianBlur(m, (0, 0), 2) > 0.02) & ~ndi.binary_erosion(big, iterations=4) & ~((np.arange(Wd)[None, :] >= zx0) & (np.arange(Wd)[None, :] < zx1) & (np.arange(H)[:, None] >= ytop))
pass
cv2.imwrite(W + "/46_body_plain_placed.png", body)

# 確かめの絵（緑の上に 3 枚 + 重ねた物）
def on_green(x):
    al = x[..., 3:4].astype(np.float32) / 255; return (x[..., :3] * al + np.array([0, 160, 0]) * (1 - al)).astype(np.uint8)
c = (slice(OY, OY + 700), slice(OX, OX + 464))
comp = on_green(body).astype(np.float32)
for layer in (pull, bar_rgba):
    al = layer[..., 3:4].astype(np.float32) / 255; comp = layer[..., :3] * al + comp * (1 - al)
sheet = np.concatenate([on_green(im)[c], on_green(body)[c], on_green(pull)[c], on_green(bar_rgba)[c], comp.astype(np.uint8)[c]], 1)
cv2.imwrite(W + "/_check/zip_parts.png", sheet)
print("pivot の目安（板の箱の中の割合）", 0.5, round((OY + 255 - y0) / (y1 - y0), 3))
