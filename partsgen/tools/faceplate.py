# -*- coding: utf-8 -*-
"""差し替えの目・口（顔のパーツ）を作る。実験 23。
  python faceplate.py <モデル名> <作業フォルダ> <名前>=<描かせた絵.png>[;cy] …  [--cx 1500 --cy 715 --half 560 --dy 70]

描かせた絵は、髪なしの顔を 決まった枠（cx・cy・half。regress.py shoot の zoom = 1060/half）で撮った見本と、同じキャンバスに描いた物。
それを モデルの座標へ戻し、**目（まつげの帯・白目・瞳）と、口（口の線と 中だけ。まわりの肌は 付けない）を 別々に 切り出す**。
  <作業フォルダ>/80_eyes_<名前>.png・80_mouth_<名前>.png（と、置く場所の .json）
眉・鼻・輪郭・肌は、ふだんのレイヤーを そのまま使うので、切り出さない。
--dy は、撮った絵の中で 顔のレイヤーが 下へずれている量（頭の形を重ねて 測った値）。
"""
import sys, os, json, argparse
import numpy as np, cv2
sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser(); ap.add_argument("model"); ap.add_argument("work"); ap.add_argument("items", nargs="+")
ap.add_argument("--cx", type=float, default=1500); ap.add_argument("--cy", type=float, default=715); ap.add_argument("--half", type=float, default=560); ap.add_argument("--dy", type=float, default=70)
ap.add_argument("--color-outline", action="store_true", help="顔の輪郭線が 黒でなく 色の線（赤茶 など）のキャラ: 輪郭線を、顔の絵の ふちの そばの 線の色からも 見つける（口の切り出しに、あご・首の線が 混ざるとき）")
o = ap.parse_args()
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
mdir = os.path.join(ROOT, "models", o.model)
m = json.load(open(os.path.join(mdir, "model.json"), encoding="utf-8"))
by = {l["name"]: l for l in m["layers"]}
L = by["輪郭ベース"]
def imread(p): return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
def ell(n): return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
PAD = 200                                                   # 顔の輪郭の外へ出る まつげ・はみ出す口のための 余白
X0, Y0 = L["x"] - PAD, L["y"] - PAD                         # 作業用のキャンバスの 左上（モデルの座標）
lay = cv2.copyMakeBorder(imread(os.path.join(mdir, "parts", L["src"])), PAD, PAD, PAD, PAD, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
fa = lay[..., 3] > 128
H, Wd = fa.shape
outline = cv2.dilate(((lay[..., :3].astype(int).sum(2) < 260) & fa).astype(np.uint8), ell(9)) > 0   # 顔の輪郭線（暗い線）
if o.color_outline:
    lb_, lg_, lr_ = [lay[..., i].astype(int) for i in range(3)]
    edge_ = fa & ~(cv2.erode(fa.astype(np.uint8), ell(25)) > 0)                    # 顔の絵の ふちから 12 画素
    outline = outline | (cv2.dilate((edge_ & ((lr_ - lg_) > 55) & (lg_ < 150)).astype(np.uint8), ell(17)) > 0) | (cv2.dilate(fa.astype(np.uint8), ell(17)) > 0) & ~(cv2.erode(fa.astype(np.uint8), ell(17)) > 0)
eyeL = [by[n] for n in ("白目R", "白目L") if n in by]
ey0 = min(l["y"] for l in eyeL) - Y0; ey1 = max(l["y"] + l["h"] for l in eyeL) - Y0
nose_bot = (by["鼻"]["y"] + by["鼻"]["h"] - Y0) if "鼻" in by else ey1 + 60
yy = np.arange(H)[:, None] * np.ones((1, Wd), int)
def save(kind, name, rgb, sel):
    al = cv2.GaussianBlur(sel.astype(np.uint8) * 255, (0, 0), 0.9)
    ys, xs = np.nonzero(al > 2)
    if not len(ys): print("NG", kind, name, "切り出せませんでした"); return
    y0, y1, x0, x1 = ys.min() - 3, ys.max() + 4, xs.min() - 3, xs.max() + 4
    dst = os.path.join(o.work, "80_%s_%s.png" % (kind, name))
    cv2.imencode(".png", np.dstack([rgb[y0:y1, x0:x1], al[y0:y1, x0:x1]]))[1].tofile(dst)
    json.dump({"x": int(X0 + x0), "y": int(Y0 + y0)}, open(dst[:-4] + ".json", "w"))
    print("ok", kind, name, "x", X0 + x0, "y", Y0 + y0, "w", x1 - x0, "h", y1 - y0)
mk_ = by.get("口キー_closed") or by.get("下唇線")
MCX, MCY = mk_["x"] + mk_["w"] / 2 - X0, mk_["y"] + mk_["h"] / 2 - Y0          # ふだんの口の まん中
xx = np.ones((H, 1), int) * np.arange(Wd)[None, :]
def fill(mk):
    mk = mk.astype(np.uint8); cs, _ = cv2.findContours(mk, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); cv2.drawContours(mk, cs, -1, 1, -1); return mk
for it in o.items:
    # 名前=描かせた絵.png[;cy[;見本.png]]  見本（髪なしの顔を撮った絵）を渡すと、口を「見本と違う所」からも 拾う（白い歯だけの口・小さい線の口）
    name, rest = it.split("=", 1); f = rest.split(";")
    cy = float(f[1]) if len(f) > 1 and f[1] else o.cy
    im = imread(f[0])[..., :3]
    S = im.shape[0]; u = 2 * o.half / S                       # 1 画素あたりの単位
    M = np.float32([[u, 0, (o.cx - o.half) - X0], [0, u, (cy - o.half) - Y0 - o.dy]])
    warp = lambda a: cv2.warpAffine(a, M, (Wd, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    big = warp(im)
    b, g, r = [big[..., i].astype(int) for i in range(3)]
    dark = (b + g + r) < 230
    # ---- 目: まつげの帯（暗い線。顔の輪郭線は 除く）・白目（顔の中の 白）・その そばの 虹彩と 涙の色を つないで、中を 埋める
    zone = (yy > ey0 - 230) & (yy < min(ey1 + 150, nose_bot + 25))      # 下は 鼻の すぐ下まで（歯の白い口を 目と 取り違えない）
    mn_, mx_ = np.minimum(np.minimum(b, g), r), np.maximum(np.maximum(b, g), r)
    white = (mn_ > 212) & ((mx_ - mn_) < 42) & fa                       # 白目（まぶたの影で 少し 暗い白も 入れる。肌は 青が 低いので 入らない）
    lash = dark & ~outline & zone
    nearw = cv2.dilate((white & zone).astype(np.uint8), ell(71)) > 0
    iris = (r > 140) & (g > 108) & (g < 215) & (b < 115) & ((r - b) > 90) & nearw & fa      # ほほの 赤い斜線（緑が 低い）は 入れない
    iris &= cv2.dilate((white & zone).astype(np.uint8), ell(35)) > 0
    if "目の下の印" in by:                                    # ほほの印の所では、虹彩の色を 拾わない
        l_ = by["目の下の印"]; iris[l_["y"] - Y0 + 6:l_["y"] - Y0 + l_["h"] + 30, l_["x"] - X0 - 20:l_["x"] - X0 + l_["w"] + 20] = False
    tear = (b > 215) & (r < 222) & ((b - r) > 22) & nearw & fa
    seed = cv2.morphologyEx(((lash | white | iris | tear) & zone).astype(np.uint8), cv2.MORPH_CLOSE, ell(15))
    n, lab, st, _ = cv2.connectedComponentsWithStats(seed)
    eye = np.zeros((H, Wd), np.uint8); got = 0
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] > 5000 and (white & (lab == i)).sum() > 1500: eye[lab == i] = 1; got += 1
    if got < 2:
        # 閉じた目（白目が 無い）: まつげの 太い線の かたまり。眉・鼻の 細い線を 取り違えないように、目の高さの 近くだけ
        tight = (yy > ey0 - 110) & (yy < ey1 + 70)
        for nm_ in ("眉毛R", "眉毛L", "鼻"):
            if nm_ in by: l_ = by[nm_]; tight[max(0, l_["y"] - Y0 - 8):l_["y"] - Y0 + l_["h"] + 8, max(0, l_["x"] - X0 - 8):l_["x"] - X0 + l_["w"] + 8] = False
        sd = cv2.morphologyEx((lash & tight & fa).astype(np.uint8), cv2.MORPH_CLOSE, ell(9))
        n, lab, st, _ = cv2.connectedComponentsWithStats(sd)
        for i in range(1, n):
            if st[i, cv2.CC_STAT_AREA] > 1500 and not (eye[lab == i]).any(): eye[lab == i] = 1
    eye = fill(eye)
    eye = (eye > 0) | (dark & outline & (cv2.dilate(eye, ell(25)) > 0) & zone)      # 輪郭線を またぐ まつげの つなぎ目
    save("eyes", name, big, eye)
    # ---- 口: 口の中の色（えんじ・ピンク）の かたまりと、見本と違う所（白い歯・小さい線）のうち、ふだんの口の 近くの物。まわりの肌は 付けない
    mz = yy > nose_bot + 4
    near_m = (np.abs(xx - MCX) < 300) & (yy - MCY > -85) & (yy - MCY < 360)
    mouthy = cv2.morphologyEx((((r - g) > 70) & (g < 178) & mz).astype(np.uint8), cv2.MORPH_CLOSE, ell(5))
    if o.color_outline: mouthy = cv2.morphologyEx(mouthy, cv2.MORPH_OPEN, ell(15))      # 細い線（口と つながった あご・首の線）を 落として、口の中の かたまりだけに する
    mo = np.zeros((H, Wd), np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(mouthy)
    cand = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > 150 and (fa & (lab == i)).sum() > 0.3 * st[i, cv2.CC_STAT_AREA] and near_m[int(cen[i][1]), int(cen[i][0])]]
    if cand: mo[lab == max(cand, key=lambda k: st[k, cv2.CC_STAT_AREA])] = 1
    if len(f) > 2:
        ref = warp(imread(f[2])[..., :3])
        dv = np.abs(big.astype(int) - ref.astype(int)).sum(2)
        # 見本と違う所のうち、歯の白・線の色だけ（肌色の 違い = 消えた 前の口の跡・口のまわりの肌は 入れない。顔の輪郭線の ずれも 入れない）
        ink = (np.minimum(np.minimum(b, g), r) > 225) | dark | (((r - g) > 55) & (g < 150))
        df = cv2.morphologyEx(((dv > 60) & ink & ~outline & mz & near_m).astype(np.uint8), cv2.MORPH_OPEN, ell(3))
        n, lab, st, cen = cv2.connectedComponentsWithStats(df)
        for i in range(1, n):
            if st[i, cv2.CC_STAT_AREA] > 40 and (fa & (lab == i)).any(): mo[lab == i] = 1
    if mo.any():
        fang = (np.minimum(np.minimum(b, g), r) > 232) & (cv2.dilate(mo, ell(25)) > 0) & (cv2.erode(fa.astype(np.uint8), ell(31)) > 0)   # 口の ふちの 牙（白）
        mo = fill(cv2.morphologyEx(((mo > 0) | fang).astype(np.uint8), cv2.MORPH_CLOSE, ell(11)))
        ring = (cv2.dilate(mo, ell(13)) > 0) & (dark | ((r - g) > 55) & (g < 150))    # 口の線（外側の ふち）
        mo = fill(cv2.morphologyEx(((mo > 0) | ring).astype(np.uint8), cv2.MORPH_CLOSE, ell(5)))
        n, lab, st, _ = cv2.connectedComponentsWithStats(mo)                          # はなれた 小さな かけらは 落とす
        if n > 2:
            big_i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); keep_ = np.zeros_like(mo)
            for i in range(1, n):
                if i == big_i or st[i, cv2.CC_STAT_AREA] > 0.08 * st[big_i, cv2.CC_STAT_AREA]: keep_[lab == i] = 1
            mo = keep_
        save("mouth", name, big, mo > 0)
    else: print("NG mouth", name, "口が 見つかりません")
