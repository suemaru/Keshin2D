# チビのヘッドホンの左右（イヤーパッド + 外側の円盤）を、服の絵から切り分ける（画像生成は使わない）。
# zip_make.py → neck_make.py のあとに走らせる（46_body_plain_placed.png を読んで、書き直す）。
#   チワは、ヘッドホンの左右が服と別のパーツで、体より手前の奥行きで動く（顔を振ると、体の上を少し滑る = 厚みに見える）。
#   チビは、服と 1 枚の絵だったので、顔を振ると、体が 1 枚の板のように見えた。
#   52_hp_l_placed.png・53_hp_r_placed.png  ヘッドホン（画面の左・右）
#   46_body_plain_placed.png                服（ヘッドホンの跡は、輪郭線の色で塗る。ずれたとき、線が少し太く見えるだけ）
# 切り分け方: 黒い輪郭線で囲まれた面のうち、ヘッドホンの内側の だ円に掛かる面を集め、輪郭線の半分まで広げる。
# 使い方: python cups_make.py <作業フォルダ chibi>
import sys
import numpy as np, cv2
sys.stdout.reconfigure(encoding="utf-8")
W = sys.argv[1]
orig = cv2.imread(W + "/_orig_46_3x.png", cv2.IMREAD_UNCHANGED)
body = cv2.imread(W + "/46_body_plain_placed.png", cv2.IMREAD_UNCHANGED)
H, Wd = orig.shape[:2]
lum = orig[..., :3].astype(int).sum(2)
opaque = orig[..., 3] > 128
line = (lum < 150) & opaque                                             # 黒い輪郭線
line = cv2.dilate(line.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0  # 細い切れ目を ふさぐ
free = (opaque & ~line).astype(np.uint8)
n, lab, st, _ = cv2.connectedComponentsWithStats(free, connectivity=4)
K = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
outs = {}
for key, (cx, cy, ax, ay, ang) in {"52_hp_l": (1215, 2995, 215, 190, -12), "53_hp_r": (1885, 2995, 215, 190, 12)}.items():
    inner = np.zeros((H, Wd), np.uint8); cv2.ellipse(inner, (cx, cy), (ax, ay), ang, 0, 360, 1, -1)
    outer = np.zeros((H, Wd), np.uint8); cv2.ellipse(outer, (cx, cy), (ax + 130, ay + 120), ang, 0, 360, 1, -1)   # これより外へ出る面は、ヘッドホンではない（もれ）
    ids = np.unique(lab[(inner > 0) & (lab > 0)])
    m = np.zeros((H, Wd), bool); used = []
    for i in ids:
        comp = lab == i
        frac_out = (comp & (outer == 0)).sum() / float(comp.sum())
        if frac_out < 0.02 and st[i, cv2.CC_STAT_AREA] > 40:
            m |= comp; used.append(int(i))
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))   # 中の線（面の境）を埋める
    q = np.pad(1 - m, 1, constant_values=1).astype(np.uint8); cv2.floodFill(q, None, (0, 0), 2); m = ((q != 2)[1:-1, 1:-1] | (m > 0))
    hull = np.zeros((H, Wd), np.uint8); cv2.fillConvexPoly(hull, cv2.convexHull(np.argwhere(m)[:, ::-1].astype(np.int32)), 1)   # ヘッドホンは 丸い物。へこみ（面の 取りこぼし）を 埋める
    m = hull > 0
    m = cv2.dilate(m.astype(np.uint8), K) > 0                           # 輪郭線の 外の端まで（7 画素）
    m &= opaque
    ys, xs = np.where(m); print(key, "面", len(used), "範囲", xs.min(), xs.max(), ys.min(), ys.max(), "画素", int(m.sum()))
    outs[key] = m
# 服: 跡を、輪郭線の色で塗る（穴にしない）
both = outs["52_hp_l"] | outs["53_hp_r"]
dark = np.array([8, 6, 14], np.uint8)
inner_both = cv2.erode(both.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0
body[..., :3][inner_both] = dark
body[..., 3][inner_both] = np.maximum(body[..., 3][inner_both], orig[..., 3][inner_both])
cv2.imwrite(W + "/46_body_plain_placed.png", body)
for key, m in outs.items():
    o = orig.copy()
    soft = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 0.9)
    o[..., 3] = (np.clip(soft * 1.6 - 0.3, 0, 1) * orig[..., 3]).astype(np.uint8)
    cv2.imwrite(W + "/%s_placed.png" % key, o)
# 確かめの絵
def on_green(x):
    al = x[..., 3:4].astype(np.float32) / 255; return (x[..., :3] * al + np.array([0, 160, 0]) * (1 - al)).astype(np.uint8)
c = (slice(2650, 3350), slice(850, 2250))
l = cv2.imread(W + "/52_hp_l_placed.png", cv2.IMREAD_UNCHANGED); r = cv2.imread(W + "/53_hp_r_placed.png", cv2.IMREAD_UNCHANGED)
both_img = l.copy(); al = r[..., 3:4].astype(np.float32) / 255; both_img[..., :3] = (r[..., :3] * al + l[..., :3] * (1 - al)).astype(np.uint8); both_img[..., 3] = np.maximum(l[..., 3], r[..., 3])
sheet = np.concatenate([on_green(both_img)[c], on_green(body)[c]], 0)
cv2.imwrite(W + "/_check/cups_parts.png", cv2.resize(sheet, None, fx=0.75, fy=0.75, interpolation=cv2.INTER_AREA))
print("ok")
