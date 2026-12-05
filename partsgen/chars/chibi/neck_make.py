# チビの首まわりを作り直す（画像生成は使わない）。zip_make.py のあとに走らせる（46_body_plain_placed.png を読んで、書き直す）。
#   もとの絵では、首の後ろを通るヘッドホンのバンドが、首の所で切れていて、首の輪郭線が服の絵に残っていた。
#   顔を左右に振ると、首だけが動いて、切れ目から後ろの髪が見え、輪郭線と首が二重に見えた。
#   59_rear_placed.png  首の後ろ（バンドを、切れ目の両側から横につないだ物 + えりの内側の色）。首の下に敷く
#   57_neck_placed.png  首（もとの首の柱を、えりの中まで下へ延ばし、両わきの線を付けた物。下の明るい肌のかけらと黒いにじみは使わない）
#   46_body_plain_placed.png  服（首の輪郭線と、切れ目のまわりのバンドを外した物。外した所は 59 が同じ絵を出す）
# 使い方: python neck_make.py <作業フォルダ chibi>
import sys
import numpy as np, cv2
sys.stdout.reconfigure(encoding="utf-8")
W = sys.argv[1]
orig = cv2.imread(W + "/_orig_46_3x.png", cv2.IMREAD_UNCHANGED)       # もとの体（BGRA）
body = cv2.imread(W + "/46_body_plain_placed.png", cv2.IMREAD_UNCHANGED)  # 引き手を取った体
neck0 = cv2.imread(W + "/_orig_57_3x.png", cv2.IMREAD_UNCHANGED)      # もとの首
H, Wd = orig.shape[:2]
OX, OY = 1150, 2450                                                    # 確かめの絵 _check/neck_3x.png の左上
X = lambda x: OX + x
Y = lambda y: OY + y

# 首から肩へ下りていた細い線（首の輪郭線の続き）を、先に消す。イヤーパッド（クリーム色）のそば 18 画素は守る（黒いふちを残す）
def unhook(img):
    b_, g_, r_ = [img[..., i].astype(int) for i in range(3)]
    cream = ((r_ > 200) & (g_ > 165) & (img[..., 3] > 128)).astype(np.uint8)
    keep = cv2.dilate(cream, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (37, 37))) > 0
    for hx0, hx1 in ((X(190), X(312)), (X(488), X(610))):
        sub = img[Y(278):Y(345), hx0:hx1]
        sub[..., 3][~keep[Y(278):Y(345), hx0:hx1]] = 0
orig_c = orig.copy(); unhook(orig_c)
# ---- 59: 首の後ろ
rear = np.zeros_like(orig)
ry0, ry1 = Y(60), Y(292)                                               # バンドのある高さ（下は、イヤーパッドの上の端まで）
cx0, cx1 = X(195), X(605)                                              # 服から外す幅（首が横へ動く分の余裕を入れた）
ov = 70                                                                # 服の下へ もぐらせる 重なり（服と 別々に 動いても、すき間が 出ない）
rear[ry0:ry1 + 30, cx0 - ov:cx1 + ov] = orig_c[ry0:ry1 + 30, cx0 - ov:cx1 + ov]
gl, gr = X(250), X(550)                                                # 切れ目（首の輪郭線を含む）の外側の列
colL = orig_c[ry0:Y(278), gl - 4:gl].astype(np.float32).mean(1)
colR = orig_c[ry0:Y(278), gr:gr + 4].astype(np.float32).mean(1)
t = np.linspace(0, 1, gr - gl)[None, :, None]
band = colL[:, None, :] * (1 - t) + colR[:, None, :] * t               # 両側の列を、横につなぐ（バンドは、ここでは ほぼ水平）
rear[ry0:Y(330), gl:gr] = 0
rear[ry0:Y(278), gl:gr] = np.clip(band, 0, 255).astype(np.uint8)
# えりの内側: バンドの下から、シャツのえりの少し下まで（シャツとイヤーパッドの下に敷く。すき間からだけ見える）
shirt0 = orig[Y(455):Y(470), X(380):X(430), :3].reshape(-1, 3).astype(np.float32).mean(0)
shirt = np.median(orig[Y(235):Y(262), X(120):X(180), :3].reshape(-1, 3).astype(np.float32), 0)   # えりの内側は、バンドの暗い色に そろえる（色の違う 四角が 出ない）
fy0, fy1, fx0, fx1 = Y(270), Y(450), X(150), X(650)
fill = np.zeros((H, Wd), bool); fill[fy0:fy1, fx0:fx1] = True
fill &= rear[..., 3] < 128
rear[..., :3][fill] = shirt.astype(np.uint8); rear[..., 3][fill] = 255
cv2.imwrite(W + "/59_rear_placed.png", rear)

# ---- 46: 服から、首の輪郭線と、切れ目のまわりのバンドを外す。えりのふちの、肌色のかけらも外す
body[ry0:ry1, cx0:cx1, 3] = 0
# えりのふちの、肌色のかけら（もとの首の残り）: 列ごとに、えりの黒い線を上から探して、それより上を消す
bsum = body[..., :3].astype(int).sum(2)
for xx in range(X(292), X(528)):
    col = np.where((bsum[Y(345):Y(445), xx] < 110) & (body[Y(345):Y(445), xx, 3] > 128))[0]
    if len(col):
        body[Y(345):Y(345) + col[0], xx, 3] = 0
unhook(body)
cv2.imwrite(W + "/46_body_plain_placed.png", body)

# ---- 57: 首
neck = np.zeros_like(orig)
ny_cut = Y(318)                                                        # ここから上は、もとの首（きれいな柱）。下は、この行を延ばす
neck[:ny_cut] = neck0[:ny_cut]
# 両わきの線: 服に残っていた首の輪郭線（アーチの、横の線だけ。上の弧は、頭の下に隠れる所なので使わない）
ax0, ax1, ay0, ay1 = X(262), X(538), Y(125), Y(288)
arch = orig[ay0:ay1, ax0:ax1].astype(np.float32)
dark = (arch[..., :3].sum(2) < 330) & (arch[..., 3] > 60)
dark[:, 40:(ax1 - ax0) - 40] = False                                   # まん中（バンドの絵は無いが、念のため）
al = (dark * arch[..., 3] / 255.0)[..., None]
dst = neck[ay0:ay1, ax0:ax1].astype(np.float32)
# 線と柱の間のすき間を、柱の色で埋めてから、線を重ねる
skin = neck0[Y(200):Y(260), X(380):X(430), :3].reshape(-1, 3).astype(np.float32).mean(0)
xs_line = np.where(dark.any(0))[0]
for yy in range(ay1 - ay0):
    xl = np.where(dark[yy, :40])[0]; xr = np.where(dark[yy, -40:])[0]
    if len(xl) and len(xr):
        x_a, x_b = xl.max(), (ax1 - ax0) - 40 + xr.min()
        gap = dst[yy, x_a:x_b, 3] < 250
        dst[yy, x_a:x_b, :3][gap] = skin; dst[yy, x_a:x_b, 3][gap] = 255
dst[..., :3] = arch[..., :3] * al + dst[..., :3] * (1 - al)
dst[..., 3] = np.maximum(dst[..., 3], al[..., 0] * 255)
neck[ay0:ay1, ax0:ax1] = np.clip(dst, 0, 255).astype(np.uint8)
# 下へ延ばす（えりの中まで）。線の付いた、いちばん下のきれいな行を、そのまま写す
row = neck[ay1 - 3].copy()
ny_end = Y(470)
neck[ay1 - 2:ny_end] = row[None]
neck[ny_end:] = 0
neck[Y(-70):Y(150)] = neck[Y(150)][None]                                  # 上へも延ばす（上を向くと、もとの首の 丸い 上の端が、あごの下に のぞく）
for yy in range(Y(360), ny_end):                                          # えりの口より 広い分が、角に なって はみ出すので、下へ行くほど すぼめる
    k_ = min(1.0, (yy - Y(360)) / float(Y(430) - Y(360)))
    xa_, xb_ = int(X(262) + (X(315) - X(262)) * k_), int(X(538) - (X(538) - X(495)) * k_)
    neck[yy, :xa_, 3] = 0; neck[yy, xb_:, 3] = 0
cv2.imwrite(W + "/57_neck_placed.png", neck)

# ---- 確かめの絵（緑の上に: もと / えり後ろ / 首 / 服 / 重ねた物）
def on_green(x):
    al_ = x[..., 3:4].astype(np.float32) / 255; return x[..., :3] * al_ + np.array([0, 160, 0]) * (1 - al_)
def over(*layers):
    c_ = np.zeros((H, Wd, 3), np.float32) + np.array([0, 160, 0])
    for l_ in layers:
        al_ = l_[..., 3:4].astype(np.float32) / 255; c_ = l_[..., :3] * al_ + c_ * (1 - al_)
    return c_
c = (slice(OY, OY + 600), slice(OX, OX + 800))
shift = np.roll(neck, 45, axis=1)                                      # 首が横へ動いたときの見え方（目安）
sheet = np.concatenate([over(neck0, orig)[c], on_green(rear)[c], on_green(neck)[c], on_green(body)[c], over(rear, neck, body)[c], over(rear, shift, body)[c]], 1)
cv2.imwrite(W + "/_check/neck_parts.png", sheet.astype(np.uint8))
print("ok")
