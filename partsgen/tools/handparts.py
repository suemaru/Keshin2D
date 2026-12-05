# -*- coding: utf-8 -*-
"""手のギミック（実験 7）の絵を、動かせる形に組み立てる（handdraw.py が描かせた「そで」と「手のシート」から）。

  python handparts.py <キャラ> --sleeve 72_sleeve_b --hands 73_hands_b [--out <lab>/hands/<キャラ>] [--names open,relax,peace]
                      [--extra 76_hands_g:_open,fist,point,thumb ...]
  --extra（実験 41）: 別に描かせた 手のシートを 足す（何枚でも）。「シートの名前:形の名前,…」。いちばん左の手（パー）で 大きさを合わせる
                     （開いた手の高さを --hand に）。名前が _ で始まる形は、大きさを合わせるだけで、書き出さない

作る物（<out>/）: 腕 1 本（画面左 = L）ぶんの、同じ大きさの絵と、それを左右に返した 画面右（R）の絵。重ねる順 = 奥から
  L_back.png        … そで の全部（そで口の穴の中は、暗い色のまま）
  L_hand_<形>.png   … 手 + 腕（手のシートの 1 つずつ。腕は、そで口の穴から 中へ入る）
  L_front.png       … そで のうち、そで口の穴の 手前のふちより下（腕の手前に重なる）
  hands.json        … 絵の名前・ひじ（そで の下の端。腕の全部を回す中心）・手首（そで口の穴のまん中。手を回す中心）・置く所

大きさの決め方（モデルの画素）: そで口の外の幅 CUFF_W、開いた手（手のひら + 指）の高さ HAND_H。絵は、モデルの OUT_K 倍の細かさで保存する。
手のシートの手は まっすぐ立っているので、そで口の穴の 傾きに合わせて、手首を中心に回してから置く（腕が、穴へ まっすぐ入る）。
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kenv  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("char")
ap.add_argument("--sleeve", required=True)
ap.add_argument("--hands", required=True)
ap.add_argument("--out")
ap.add_argument("--names", default="open,relax,peace")
ap.add_argument("--extra", action="append", default=[], help="足す手のシート（シートの名前:形の名前,…。左端は パー = 大きさを合わせる）")
ap.add_argument("--long", type=float, default=0.0, help="長いそで（実験 45）: そで口より下を、縦に この倍率で 伸ばした そで も作る（0 = 作らない）。顔の高さまで 手を上げても、そで の下の端が 画面に入らない")
ap.add_argument("--hole", default="", help="そで口の穴の中の色（R,G,B。例 42,37,80）。書かなければ こげ茶（チワの そで）。指示文で 穴の中に 塗らせた色を 書く")
ap.add_argument("--cuff", type=float, default=300.0, help="そで口の外の幅（モデルの画素）。腕の太さが、穴の幅の 7 割ほどになるように決める")
ap.add_argument("--hand", type=float, default=440.0, help="開いた手（手のひら + 指）の高さ（モデルの画素）。チワは 440（85% = 374 に縮めた物を見せると、「手の大きさは前の方が良かった」と言われた）")
ap.add_argument("--wrist_up", type=float, default=6.0, help="手首を、穴のまん中から 上へ出す量（モデルの画素）")
ap.add_argument("--fore", type=float, default=130.0, help="手首より下に残す 腕の長さ（モデルの画素）。長いと、手首を回したとき、腕の先が そで の外へ出る")
o = ap.parse_args()
WORK = kenv.char_work(o.char)
SRC = os.path.join(WORK, "_hands")
OUT = os.path.abspath(o.out) if o.out else os.path.join(os.path.dirname(os.path.dirname(HERE)), "hands", o.char)
CHECK = os.path.join(WORK, "_check")
os.makedirs(OUT, exist_ok=True)
OUT_K = 1.25                                   # 絵の細かさ（モデルの 1 画素 = 絵の 1.25 画素）


def load(name):
    im = cv2.imdecode(np.fromfile(os.path.join(SRC, name + ".png"), np.uint8), cv2.IMREAD_UNCHANGED).astype(np.float32)
    im[im[..., 3] < 8] = 0
    return im


def premult(im):
    a = im[..., 3:4] / 255.0
    return np.dstack([im[..., :3] * a, im[..., 3:4]])


def unpremult(pm):
    a = pm[..., 3:4] / 255.0
    rgb = np.where(a > 1e-4, pm[..., :3] / np.maximum(a, 1e-4), 0)
    return np.clip(np.dstack([rgb, pm[..., 3:4]]), 0, 255).astype(np.uint8)


def warp(pm, M, size):
    """前もって掛けた色の絵を、2 × 3 の変換で、size（幅, 高さ）の絵へ写す"""
    sc = float(np.sqrt(abs(np.linalg.det(M[:, :2]))))
    return cv2.warpAffine(pm, M.astype(np.float32), size, flags=cv2.INTER_AREA if sc < 0.8 else cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def save(pm, name, flip=False):
    im = unpremult(np.clip(pm, 0, 255))
    if flip:
        im = im[:, ::-1]
    im[im[..., 3] < 3] = 0
    cv2.imencode(".png", im)[1].tofile(os.path.join(OUT, name))


# ---------------------------------------------------------------- そで
S = load(o.sleeve)
sa = S[..., 3] > 128
b_, g_, r_ = S[..., 0], S[..., 1], S[..., 2]
dark = sa & (r_ > 45) & (r_ < 125) & (g_ < 80) & (b_ < 75) & (r_ > g_ + 12)                    # そで口の穴の中（こげ茶）
if o.hole:                                                                                       # キャラごとの 穴の色（各色 ±45）
    hr_, hg_, hb_ = [int(v) for v in o.hole.split(",")]
    dark = sa & (np.abs(r_.astype(int) - hr_) < 45) & (np.abs(g_.astype(int) - hg_) < 45) & (np.abs(b_.astype(int) - hb_) < 45)
dark = cv2.morphologyEx(dark.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
n, lab, st, cen = cv2.connectedComponentsWithStats(dark, 8)
ys, xs = np.where(sa)
sy0, sy1 = ys.min(), ys.max()
cand = [i for i in range(1, n) if cen[i][1] < sy0 + 0.4 * (sy1 - sy0)]
hi = max(cand, key=lambda i: st[i, 4])
hole = lab == hi
hy, hx = np.where(hole)
hc = np.array([hx.mean(), hy.mean()])
# 穴の 長いほうの軸の向き（そで口の傾き）
pts = np.stack([hx - hc[0], hy - hc[1]], 1).astype(np.float64)
ev, evec = np.linalg.eigh(np.cov(pts.T))
v = evec[:, np.argmax(ev)]
if v[0] < 0:
    v = -v
tilt = float(np.arctan2(v[1], v[0]))                                                             # ラジアン（時計回りが +）
hx0, hx1 = int(hx.min()), int(hx.max())
low = np.full(S.shape[1], -1.0)
for c in range(hx0, hx1 + 1):
    col = np.where(hole[:, c])[0]
    if len(col):
        low[c] = col.max()
good = np.where(low >= 0)[0]
low = np.interp(np.arange(S.shape[1]), good, low[good])                                          # 穴の外は、端の値のまま
rows = np.arange(S.shape[0])[:, None]
front = sa & ~hole & (rows > low[None, :])
cuff_w = float(sa[int(round(hc[1]))].sum())
lowrows = ys > sy1 - 0.12 * (sy1 - sy0)
elbow = np.array([xs[lowrows].mean(), ys[lowrows].mean()])
ks = o.cuff / cuff_w * OUT_K                                                                      # そで の絵 → 保存する絵
print("そで %s: 穴のまん中 (%.0f, %.0f)・幅 %d〜%d・傾き %.1f 度  そで口の外の幅 %.0f  ひじ (%.0f, %.0f)  縮尺 %.3f" % (
    o.sleeve, hc[0], hc[1], hx0, hx1, np.degrees(tilt), cuff_w, elbow[0], elbow[1], ks))

# ---------------------------------------------------------------- 手のシート
def read_sheet(sheet, names):
    Hs = load(sheet)
    ha = (Hs[..., 3] > 128).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(ha, 8)
    ids = sorted([i for i in range(1, n) if st[i, 4] > 15000], key=lambda i: cen[i][0])
    assert len(ids) == len(names), (sheet, len(ids), names)
    hs = []
    for i, nm in zip(ids, names):
        m = lab == i
        x, y, w, h = (int(st[i, k]) for k in range(4))
        wid = m.sum(1).astype(np.float64)
        fw = float(np.median(wid[y + int(0.68 * h):y + int(0.95 * h)]))                          # 腕の太さ
        yb = y + h - 1
        while yb > y and wid[yb] < 1.3 * fw:                                                     # 下から上へ。手のひらの 下の端
            yb -= 1
        yw = int(round(yb + 0.10 * fw))
        cols = np.where(m[yw])[0]
        wrist = np.array([(cols.min() + cols.max()) / 2.0, float(yw)])
        hs.append(dict(name=nm, mask=m, box=(x, y, w, h), fw=fw, yb=yb, wrist=wrist, top=y, sheet=sheet))
        print("手 %s（%s）: 範囲 %d,%d %dx%d  腕の太さ %.0f  手のひらの下の端 y %d  手首 (%.0f, %.0f)  手の高さ %d" % (nm, sheet, x, y, w, h, fw, yb, wrist[0], wrist[1], yb - y))
    k = o.hand / float(hs[0]["yb"] - hs[0]["top"]) * OUT_K                                       # 手の絵 → 保存する絵（いちばん左 = 開いた手 で決める）
    for hd in hs:
        hd["kh"] = k
    return Hs, hs, k


Hs, hands, kh = read_sheet(o.hands, o.names.split(","))
names = [hd["name"] for hd in hands]
print("手の縮尺 %.3f（腕の太さ %.0f → そで口の穴の幅 %.0f の %.0f%%）" % (kh, hands[0]["fw"] * kh, (hx1 - hx0) * ks, 100 * hands[0]["fw"] * kh / ((hx1 - hx0) * ks)))
SHEETS = {o.hands: Hs}
for ex in o.extra:   # 実験 41: 足す手のシート（左端の パーで 大きさを合わせる）
    sh, nm = ex.split(":")
    Hs2, h2, k2 = read_sheet(sh, nm.split(","))
    SHEETS[sh] = Hs2
    print("足すシート %s: 縮尺 %.3f（腕の太さ %.0f → 保存する絵で %.0f 画素。もとの手は %.0f 画素）" % (sh, k2, h2[0]["fw"], h2[0]["fw"] * k2, hands[0]["fw"] * kh))
    hands += h2

# ---------------------------------------------------------------- 1 枚の絵の中へ置く
# そで: 縮めるだけ。手: 縮めて、手首を中心に tilt 回して、手首を 穴のまん中（から wrist_up だけ 腕の向きへ出した所）へ
up = np.array([np.sin(tilt), -np.cos(tilt)])                                                     # 腕の向き（そで口から 外へ）
c_, s_ = np.cos(tilt), np.sin(tilt)
R = np.array([[c_, -s_], [s_, c_]])
wpos_s = hc * ks + up * o.wrist_up * OUT_K                                                       # 手首を置く所（そで を縮めた絵の画素）
# 全部が入る範囲
pts = [np.array([0, 0]), np.array([S.shape[1], S.shape[0]]) * ks]
def corners(hd):
    x, y, w, h = hd["box"]
    if hd["sheet"] != o.hands:   # 足すシートの手は、書き出す所（手首の少し下まで）だけ
        h = min(h, int(np.ceil(hd["wrist"][1] + o.fore * OUT_K / hd["kh"])) - y + 2)
    return [wpos_s + R @ ((np.array([px, py]) - hd["wrist"]) * hd["kh"]) for px, py in ((x, y), (x + w, y), (x, y + h), (x + w, y + h))]


for hd in hands:
    if hd["sheet"] == o.hands:   # 枠は、もとのシートの手で 決める（実験 41: 足すシートで 枠が変わると、前からの絵が 全部 書き直されて、ふちの画素が 少し変わった）
        pts += corners(hd)
pts = np.array(pts)
PAD = 8
off = -np.floor(pts.min(0)) + PAD
W_, H_ = (int(v) for v in np.ceil(pts.max(0) + off + PAD))
# 足すシートの手が 今の枠（余白 PAD）に 収まらないとき（マイクの頭など）は、その手だけ 自分の枠で 保存する（実験 43。hands.json の dims。前からの絵は 変えない）
own = {}
for hd in hands:
    if hd["sheet"] == o.hands or hd["name"].startswith("_"):
        continue
    c = np.array(corners(hd)) + off
    lo_, hi_ = c.min(0), c.max(0)
    if lo_[0] < 1 or lo_[1] < 1 or hi_[0] > W_ - 1 or hi_[1] > H_ - 1:
        dx_, dy_ = max(0.0, np.ceil(1 - lo_[0]) + PAD), max(0.0, np.ceil(1 - lo_[1]) + PAD)
        own[hd["name"]] = (dx_, dy_, int(W_ + dx_ + max(0.0, np.ceil(hi_[0] - (W_ - 1)) + PAD)), int(H_ + dy_ + max(0.0, np.ceil(hi_[1] - (H_ - 1)) + PAD)))
        print("手 %s は 今の枠の外へ出るので、自分の枠（%d × %d・左へ %d・上へ %d 広げた）で 保存する" % (hd["name"], own[hd["name"]][2], own[hd["name"]][3], dx_, dy_))
    else:
        print("手 %s は、今の枠（余白 %d 画素）に 収まる: いちばん上 %.1f・いちばん下 %.1f（枠の高さ %d）" % (hd["name"], PAD, lo_[1], hi_[1], H_))
Ms = np.float64([[ks, 0, off[0]], [0, ks, off[1]]])
Spm = premult(S)
back = warp(Spm, Ms, (W_, H_))
fm = warp(front.astype(np.float32), Ms, (W_, H_))
frontpm = back * np.clip(fm, 0, 1)[..., None]
save(back, "L_back.png"); save(back, "R_back.png", True)
save(frontpm, "L_front.png"); save(frontpm, "R_front.png", True)
wrist_c = wpos_s + off
elbow_c = elbow * ks + off
LONG = None
if o.long > 1:   # 長いそで（実験 45）: 手首（そで口のまん中）から ひじまでの 3 割より下を、縦に伸ばす（そで口の 編み目の帯は そのまま）
    ys = int(round(wrist_c[1] + 0.3 * (elbow_c[1] - wrist_c[1])))
    H2 = int(round(ys + (H_ - ys) * o.long))
    def stretch(pm):
        low = cv2.resize(pm[ys:], (W_, H2 - ys), interpolation=cv2.INTER_LINEAR)
        return np.concatenate([pm[:ys], low], 0)
    bl, fl = stretch(back), stretch(frontpm)
    save(bl, "L_back_long.png"); save(bl, "R_back_long.png", True)
    save(fl, "L_front_long.png"); save(fl, "R_front_long.png", True)
    LONG = dict(H=H2, ys=ys, elbow=(float(elbow_c[0]), ys + (float(elbow_c[1]) - ys) * o.long))
    print("長いそで: 倍率 %.2f・伸ばしはじめ y %d・絵の高さ %d・ひじ (%.0f, %.0f)（前腕 %.0f → %.0f 画素）" % (
        o.long, ys, H2, LONG["elbow"][0], LONG["elbow"][1], elbow_c[1] - wrist_c[1], LONG["elbow"][1] - wrist_c[1]))
PMS = {k: premult(v) for k, v in SHEETS.items()}
files, dims = {}, {}
comp_row = []
for hd in hands:
    if hd["name"].startswith("_"):   # 大きさを合わせるだけの手（書き出さない）
        continue
    k = hd["kh"]
    fore_src = o.fore * OUT_K / k                                                                 # 残す腕の長さ（手のシートの画素）
    Hpm = PMS[hd["sheet"]]
    hrows = np.arange(Hpm.shape[0])[:, None]
    one = Hpm * (hd["mask"] & (hrows <= hd["wrist"][1] + fore_src))[..., None]                  # 腕は、手首の少し下で切る（そで口の中に 隠れる）
    A = np.zeros((2, 3))
    A[:, :2] = R * k
    ow = own.get(hd["name"])
    wc = wrist_c + (np.array(ow[:2]) if ow else 0)
    A[:, 2] = wc - (R * k) @ hd["wrist"]
    hp = warp(one, A, (ow[2], ow[3]) if ow else (W_, H_))
    save(hp, "L_hand_%s.png" % hd["name"]); save(hp, "R_hand_%s.png" % hd["name"], True)
    files[hd["name"]] = "hand_%s.png" % hd["name"]
    if ow:
        dims[hd["name"]] = (ow[2], ow[3], float(wc[0]), float(wc[1]))
        hp = hp[int(ow[1]):int(ow[1]) + H_, int(ow[0]):int(ow[0]) + W_]   # 確認の絵は、今の枠で 切って 並べる
    comp = back.copy()
    for lay in (hp, frontpm):
        comp = lay + comp * (1 - lay[..., 3:4] / 255.0)
    bg = np.zeros_like(comp); bg[..., :3] = (200, 120, 60); bg[..., 3] = 255
    v_ = np.clip((comp + bg * (1 - comp[..., 3:4] / 255.0))[..., :3], 0, 255).astype(np.uint8)
    cv2.circle(v_, (int(wrist_c[0]), int(wrist_c[1])), 8, (0, 255, 0), 2)
    cv2.circle(v_, (int(elbow_c[0]), int(elbow_c[1])), 8, (0, 0, 255), 2)
    comp_row.append(v_)
cv2.imencode(".png", np.hstack(comp_row))[1].tofile(os.path.join(CHECK, "handparts_%s.png" % o.sleeve))

arm = lambda side, flip: {
    "size": [W_, H_],
    "elbow": [round(float(W_ - elbow_c[0] if flip else elbow_c[0]), 1), round(float(elbow_c[1]), 1)],
    "wrist": [round(float(W_ - wrist_c[0] if flip else wrist_c[0]), 1), round(float(wrist_c[1]), 1)],
    "img": {"back": side + "_back.png", "front": side + "_front.png", "hand": side + "_" + files[names[0]]},
    "hands": {k: side + "_" + f for k, f in files.items()},
    **({"dims": {k: {"size": [w, h], "wrist": [round(w - wx if flip else wx, 1), round(wy, 1)]} for k, (w, h, wx, wy) in dims.items()}} if dims else {}),
    **({"long": {"size": [W_, LONG["H"]], "ys": LONG["ys"], "elbow": [round(float(W_ - LONG["elbow"][0] if flip else LONG["elbow"][0]), 1), round(LONG["elbow"][1], 1)],
                 "img": {"back": side + "_back_long.png", "front": side + "_front_long.png"}}} if LONG else {}),
}
cfg = {
    "_comment": "partsgen/tools/handparts.py が作った物。手で書き換えない（置く所・大きさを変えるときは、place だけ）",
    "from": dict({"sleeve": o.sleeve, "hands": o.hands}, **({"extra": o.extra} if o.extra else {}), **({"long": o.long} if o.long > 1 else {})),
    "place": {"scale": round(1 / OUT_K, 4), "L": {"x": 950, "y": 2400}, "R": {"x": 2120, "y": 2400}, "drop": 1500},
    "arms": {"L": arm("L", False), "R": arm("R", True)},
}
json.dump(cfg, open(os.path.join(OUT, "hands.json"), "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print("書き出した: %s  絵の大きさ %d × %d  ひじ (%.0f, %.0f)  手首 (%.0f, %.0f)  確認の絵: %s" % (
    OUT, W_, H_, elbow_c[0], elbow_c[1], wrist_c[0], wrist_c[1], os.path.join(CHECK, "handparts_%s.png" % o.sleeve)))
