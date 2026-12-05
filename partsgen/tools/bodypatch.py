# -*- coding: utf-8 -*-
"""bodypatch.py <キャラ名> [--work 作業フォルダ]

体の絵から、小物（ヘッドホンのカップ・ファスナーの引き手など）を別のパーツに取り出すための、絵の組み立て。

考え方: **もとの体の絵は、小物の跡のほかは、1 画素も変えない。** 体を丸ごと描き直させると、服の全体の線・塗りが、少しずつ変わる。
小物は体の手前にあって、全部が見えている物なので、「小物だけ」と「小物を取った跡」を、同じ構図で描かせて、
  - 小物だけの絵は、もとの位置へ置く（<名前>_placed.png。左右の塊に分けることもできる）
  - 小物を取った跡の絵は、小物があった所（少し広げる）だけを、もとの体の絵へ はめる（下に敷く体）
揺れて ずれたとき、下から同じ小物が のぞかない。

char.json の extras.patch:
  {"out": "46",                      作る「下に敷く体」の番号（extras.jobs.<番号>.out + "_placed.png" に書く。extras.layers で "replace" する）
   "base": "_orig_46",               もとの体の絵（<名前>_3x.png。extras.layers の "dump": true で書き出した物）
   "fills": [{"under": "50", "parts": ["47"]}, ...],   under = 小物を取った跡を描かせた絵の番号、parts = その小物だけを描かせた絵の番号
   "split": {"47": ["52", "53"]},    置いた小物の絵を、左から順に、塊ごとに分けて、別の番号の絵にする（左右のカップなど）
   "front": [{"job": "54", "poly": [[x, y], ...]}, ...],   もとの絵で、小物より手前にある、体の側の物（上着の合わせ・留め具）。
                                     多角形（3 倍の絵の画素）の中の、もとの絵の画素を、そのまま別の絵にする（小物の上に重ねるレイヤー用）。
                                     下に敷く体でも、その中は、もとの絵のまま残す。多角形の辺のうち、小物の形の中を通る所は、
                                     手前の物の輪郭線の外側のふちに沿わせる（_check の拡大図で読む）。小物の外を通る所は、広めでよい
   "holes": ["49"],                  その小物に、向こうが見える穴がある（引き手の板の、四角い穴）。描かせた絵は、穴の中に、向こうの物（ファスナーの歯）まで
                                     描き込んでいるので、穴の中を透明にする（小物が揺れると、向こうの物まで一緒に動いて見える）。穴のふちの輪郭線は残す
   "neck": {"src": "_orig_57", "out": "57", "y0": 2036, "y1": 2300, "keep_y1": 2222, "band": 34, "edge": 30, "flat": true},
                                     首を、えりの下まで、同じ太さの柱にする（体のひねりで、えりが 首の上を横へ動くため）。
                                     首の絵は、えりに はさまれた下半分が、えりの形に沿って細く切り取られていて、切り口と、えりの輪郭線・影が、首の側に残っている。
                                     y0 より下を、y0 のすぐ上の横の並び（輪郭線 + 肌の色）を下へ延ばした柱にして、もとの絵は、まん中（えりの線から band + 4 画素より内側）だけ残す。
                                     えりの輪郭線と影（首の細い所の、左右 band 画素と、えりの上の角の黒い線）は、体の絵の下へ移す（えりと一緒に動く）
                                     "flat": true で、首の絵に描き込まれた、あごの下の影を消す（影は、エンジンが、顔の形から描く。model.json の castShadow）
   "rear": {"out": "59", "y": 2040, "overlap": 8, "x": [1100, 1980]},
                                     体の絵の、首の後ろを回っている所（えりの後ろのふち・ヘッドホンのバンド。y より上）を、別の絵にする（首の下に重ねるレイヤー用）。
                                     体の絵に入ったままだと、体をひねったとき、バンドの切り口が、首の手前に重なる。首のあった穴は、左右の色でつないで塗る
                                     （首の後ろを、えりとバンドが続いている）。体の絵からは、y より上を抜く（重なり overlap 画素は、両方に残す）
   "redraw": {"job": "58", "box": [794, 1900, 2270, 2681], "feather": 6, "neck_y": 2150, "neck_pad": 10, "neck_ramp": 10},
                                     服のデザインを変えた絵（えりを無くした首元。首から胸までを、首も入れて描かせた絵）を、box の中へ はめる（小物の跡を埋めたあとに）。
                                     box の左・右・下の辺は、もとの絵と、描かせた絵が、同じになる所に引く（境目は feather 画素で なじませる。上の辺は、絵の端）。
                                     首の柱（neck が作る、別の絵）のぶんは、neck_y より上を抜く（柱の幅 + 左右 neck_pad 画素。neck_y から下へ neck_ramp 画素で、不透明へ移る）。
                                     neck_y は、描かせた首が、付け根へ向かって広がりはじめる高さより、少し上。広がった付け根の肌と、その輪郭線は、首の絵へ足す
                                     （neck_y から skin_y1 まで・首のまん中から 左右 skin_half 画素まで。服の下にも、肌色を敷く）。体の絵からは、肌を抜く（服だけにする）。
                                     描かせた絵の肌の色は、首の柱の、明るい肌の色にそろえる（境目に、色の段が出ないように）。
                                     首の輪郭線は、つなぎ目で、内側のふちを 柱の線の内側のふちまで延ばして、柱の線の太さに合わせる（"thick_y1" までに、もとの太さへ戻す）
   "grow": 5, "feather": 2}          はめる範囲を、小物の形から広げる画素・なじませる幅（3 倍の絵の画素）
neck の "collar": false は、えりの無い服（えりの輪郭線と影を、体の絵へ移さない）。rear の "max_gap" は、首のあった穴として つなぐ幅の上限（これより広い すき間は、つながない）。

描かせた絵は、見本（_ref_<番号>.png）と同じ構図のはずだが、数画素ずれることがあるので、同じ模様の点を対応させて、置き直す（extras.py の register）。
確認の絵: _check/bp_<under>.png（左から: もとの絵 / 下に敷く体 / 下に敷く体 + 小物 / 小物だけ）、_check/bp_<under>_diff.png（もとの絵と、組み立て直した絵の差）。
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kenv  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("char")
ap.add_argument("--work")
o = ap.parse_args()
CFG = os.path.join(os.path.dirname(HERE), "chars", o.char, "char.json")
os.environ["CHARCFG"] = CFG
import extras as EX  # noqa: E402  （register・premult・unpremult・on_gray を借りる）

WORK = os.path.abspath(o.work) if o.work else kenv.char_work(o.char)
CHAR = json.load(open(CFG, encoding="utf-8"))
JOBS = CHAR["extras"]["jobs"]
PT = CHAR["extras"]["patch"]
GROW, FEATHER = int(PT.get("grow", 14)), float(PT.get("feather", 3))
CHECK = os.path.join(WORK, "_check")
os.makedirs(CHECK, exist_ok=True)


def load(name):
    return np.asarray(Image.open(os.path.join(WORK, name)).convert("RGBA"))


def place(n, W, H):
    """描かせた絵 n を、3 倍の絵のキャンバスへ置く。前もって掛けた色（premultiplied）の float32 で返す"""
    out = JOBS[n]["out"]
    gen = load(out + ".png")
    ref = np.asarray(Image.open(os.path.join(WORK, "_ref_%s.png" % n)).convert("RGB"))
    meta = json.load(open(os.path.join(WORK, "_ref_%s.json" % n)))
    M, cnt = EX.register(gen, ref)
    s0 = ref.shape[1] / float(gen.shape[1])               # 構図が同じなら、この倍率で、ずれ 0 のはず
    I = np.float64([[s0, 0, 0], [0, s0, 0]])
    how = "対応 %d 点" % cnt
    if M is None or cnt < 40:
        M, how = I, "対応が取れない（%d 点）ので、同じ構図として置いた" % cnt
    sc = float(np.hypot(M[0, 0], M[1, 0]))
    rot = float(np.degrees(np.arctan2(M[1, 0], M[0, 0])))
    c = np.float64([gen.shape[1] / 2, gen.shape[0] / 2, 1])
    d = M @ c - I @ c                                     # まん中での、同じ構図からのずれ（見本の画素）
    if abs(sc / s0 - 1) > 0.06 or abs(rot) > 2 or np.hypot(*d) > 60:
        how += "  ※ 同じ構図から大きく外れている（倍率 %.3f・回転 %.2f°・ずれ %.0f,%.0f）ので、同じ構図として置いた" % (sc / s0, rot, d[0], d[1])
        M = I; sc = s0; rot = 0; d = np.zeros(2)
    A = M.astype(np.float64) / meta["scale"]
    A[0, 2] += meta["box"][0]; A[1, 2] += meta["box"][1]
    net = float(np.hypot(A[0, 0], A[1, 0]))
    pm = cv2.warpAffine(EX.premult(gen), A.astype(np.float32), (W, H), flags=cv2.INTER_AREA if net < 0.7 else cv2.INTER_LANCZOS4,
                        borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    pm = np.clip(pm, 0, 255).astype(np.float32)
    print("%s %s: %s  倍率 %.3f（同じ構図なら %.3f）・回転 %.2f°・まん中のずれ %.1f,%.1f（見本の画素）→ 3 倍の絵へは %.3f 倍" % (n, out, how, sc, s0, rot, d[0], d[1], net))
    return pm, meta["box"]


def fill_holes(m):
    """面の中の穴を埋める（外とつながっていない、0 の所を 1 にする）"""
    h, w = m.shape
    pad = np.zeros((h + 2, w + 2), np.uint8)
    pad[1:-1, 1:-1] = (m == 0).astype(np.uint8)
    pad[0, :] = pad[-1, :] = pad[:, 0] = pad[:, -1] = 1
    ff = pad.copy()
    cv2.floodFill(ff, None, (0, 0), 2)
    return ((ff[1:-1, 1:-1] != 2) | (m > 0)).astype(np.uint8)


def cut_holes(gen, n):
    """小物の絵の、向こうが見える穴の中を、透明にする。
    穴 = その物の主な色（引き手の水色）に、まわりを囲まれた、別の色の島のうち、黒い輪郭線を持つ物。島のふちの輪郭線は残して、その内側を抜く"""
    a = gen[..., 3]
    A = a > 127
    hsv = cv2.cvtColor(gen[..., :3], cv2.COLOR_RGB2HSV).astype(np.float32)          # H 0〜180、S・V 0〜255
    col = A & (hsv[..., 1] > 90) & (hsv[..., 2] > 60)
    hm = float(np.median(hsv[..., 0][col]))
    dh = np.abs(hsv[..., 0] - hm); dh = np.minimum(dh, 180 - dh)
    T = cv2.morphologyEx((col & (dh < 14)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))   # 主な色の面（つやの細い筋は、埋める）
    nlab, lab, st, _ = cv2.connectedComponentsWithStats((A & (T == 0)).astype(np.uint8), 4)
    out_ = cv2.dilate((~A).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0             # 物の外（と、そのすぐ内側）
    gen = gen.copy()
    cut = np.zeros(A.shape, bool)
    for i in range(1, nlab):
        isl = lab == i
        area = int(st[i, cv2.CC_STAT_AREA])
        if area < 0.02 * A.sum() or (isl & out_).any():                              # 小さな島（つや）と、外の輪郭線につながる物は、穴ではない
            continue
        dark = isl & (hsv[..., 2] < 70)
        if dark.sum() < 0.2 * area:                                                  # 黒い輪郭線を持たない島は、穴ではない
            continue
        dist = cv2.distanceTransform(isl.astype(np.uint8), cv2.DIST_L2, 5)
        # ふちの輪郭線の太さ: 島のふちからの深さごとに、黒い画素の割合を見る。ふちのすぐ内側（にじみ・つやの白い筋）のあと、
        # 黒がほとんどの深さが続き（= 輪郭線）、そのあと、穴の中の絵になって、黒の割合が下がる。下がる所までを、残す
        dmax = int(dist[isl].max())
        frac = [float(dark[isl & (dist >= d) & (dist < d + 1)].mean()) if (isl & (dist >= d) & (dist < d + 1)).any() else 0.0 for d in range(dmax + 1)]
        d0 = next((d for d in range(dmax + 1) if frac[d] >= 0.75), None)
        if d0 is None:
            print("%s 穴: 島 %d 画素に、ふちの輪郭線が見つからない（抜かない）" % (n, area)); continue
        t = d0
        while t <= dmax and frac[t] >= 0.6:
            t += 1
        inner = fill_holes((isl & (dist >= t)).astype(np.uint8)) > 0
        cut |= inner
        print("%s 穴: 島 %d 画素のうち、内側 %d 画素を透明にした（ふちの 深さ %d 画素までを残す。黒い輪郭線は、深さ %d〜%d）" % (n, area, int(inner.sum()), t, d0, t - 1))
    if cut.any():
        soft = cv2.GaussianBlur(cut.astype(np.float32), (0, 0), 0.8)
        gen[..., 3] = np.clip(gen[..., 3].astype(np.float32) * (1 - soft), 0, 255).astype(np.uint8)
    else:
        print("%s 穴: 見つからない" % n)
    return gen


def place_parts(n, W, H):
    """小物だけの絵 n を、塊ごとに、もとの絵の上で 形と色を合わせて置く（小物だけの絵は、模様の点の対応が取りにくい）。
    同じ構図の位置のまわり（±60 画素・大きさ ±5%）で、塊の内側の絵が、もとの絵と いちばん合う所を探す。
    戻り値: 塊ごとの、置いた絵（前もって掛けた色。左から順）"""
    out = JOBS[n]["out"]
    gen = load(out + ".png")
    ref = np.asarray(Image.open(os.path.join(WORK, "_ref_%s.png" % n)).convert("RGB"))
    meta = json.load(open(os.path.join(WORK, "_ref_%s.json" % n)))
    s0 = ref.shape[1] / float(gen.shape[1])
    a = gen[..., 3]
    nlab, lab, st, cen = cv2.connectedComponentsWithStats((a > 127).astype(np.uint8), 8)
    holed = cut_holes(gen, n) if n in (PT.get("holes") or []) else gen                    # 位置合わせは、穴を抜く前の絵で。置くのは、抜いた絵
    big = st[1:, cv2.CC_STAT_AREA].max()
    ids = [i for i in range(1, nlab) if st[i, cv2.CC_STAT_AREA] >= 0.05 * big]
    ids.sort(key=lambda i: cen[i][0])
    g3 = EX.on_gray(gen)
    res = []
    for i in ids:
        x, y, w, h = (int(st[i, k]) for k in (cv2.CC_STAT_LEFT, cv2.CC_STAT_TOP, cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT))
        near = cv2.dilate((lab == i).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0       # その塊と、ふちのやわらかい所
        inner = cv2.erode(((lab == i) & (a > 200)).astype(np.uint8), np.ones((9, 9), np.uint8))[y:y + h, x:x + w] * 255
        t0 = g3[y:y + h, x:x + w]
        best = (-2, 1.0, x * s0, y * s0)
        for k in np.linspace(0.95, 1.05, 21):
            tw, th = int(round(w * s0 * k)), int(round(h * s0 * k))
            t = cv2.resize(t0, (tw, th), interpolation=cv2.INTER_AREA if s0 * k < 1 else cv2.INTER_LINEAR)
            tm = cv2.resize(inner, (tw, th), interpolation=cv2.INTER_NEAREST)
            cx, cy = (x + w / 2.0) * s0, (y + h / 2.0) * s0
            x0, y0 = int(round(cx - tw / 2.0 - 60)), int(round(cy - th / 2.0 - 60))
            xa, ya, xb, yb = max(0, x0), max(0, y0), min(ref.shape[1], x0 + tw + 120), min(ref.shape[0], y0 + th + 120)
            if xb - xa < tw or yb - ya < th:
                continue
            r = cv2.matchTemplate(ref[ya:yb, xa:xb], t, cv2.TM_CCOEFF_NORMED, mask=tm)
            r[~np.isfinite(r)] = -2
            _, v, _, loc = cv2.minMaxLoc(r)
            if v > best[0]:
                best = (v, k, xa + loc[0], ya + loc[1])
        v, k, lx, ly = best
        sc = s0 * k
        M = np.float64([[sc, 0, lx - sc * x], [0, sc, ly - sc * y]])
        A = M / meta["scale"]
        A[0, 2] += meta["box"][0]; A[1, 2] += meta["box"][1]
        one = holed.copy(); one[~near] = 0
        net = float(A[0, 0])
        pm = cv2.warpAffine(EX.premult(one), A.astype(np.float32), (W, H), flags=cv2.INTER_AREA if net < 0.7 else cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        pm = np.clip(pm, 0, 255).astype(np.float32)
        pm[pm[..., 3] < 10] = 0
        res.append(pm)
        print("%s %s 塊 %d: 形と色で合わせた（一致 %.3f）  大きさ %.3f 倍・ずれ %.1f,%.1f（見本の画素。同じ構図からの差）" % (n, out, len(res), v, k, lx - x * s0 * 1.0 - (k - 1) * 0, ly - y * s0))
    return res


def clean_part(pm):
    """小物の絵: うすい もや（不透明度 4% より下）と、小さな切れ端（いちばん大きい塊の 0.5% より小さい）を消す"""
    a = pm[..., 3]
    pm = pm.copy()
    pm[a < 10] = 0
    nlab, lab, st, _ = cv2.connectedComponentsWithStats((pm[..., 3] > 127).astype(np.uint8), 8)
    if nlab > 1:
        big = st[1:, cv2.CC_STAT_AREA].max()
        keep = np.zeros(nlab, bool)
        for i in range(1, nlab):
            keep[i] = st[i, cv2.CC_STAT_AREA] >= 0.005 * big
        solid = cv2.dilate(keep[lab].astype(np.uint8), np.ones((9, 9), np.uint8)) > 0      # 残す塊と、そのふちのやわらかい所
        pm[~solid] = 0
    return pm


def despeckle(pm, boxes, name):
    """小物の絵（前もって掛けた色）: 決めた範囲（3 倍の絵の画素。[x0, y0, x1, y1] の一覧）の中の、まわりより ずっと明るい 小さな点を、
    まわりの色で埋める（描かせた絵に入った、白い点。もとの絵には無い）。範囲の外まで つながっている 明るい面（つや・明るい側の面）は、触らない"""
    H, W = pm.shape[:2]
    st = EX.unpremult(np.clip(pm, 0, 255))
    lum = (0.30 * st[..., 0] + 0.59 * st[..., 1] + 0.11 * st[..., 2]).astype(np.uint8)
    n = 0
    for x0, y0, x1, y1 in boxes:
        pad = 40
        X0, Y0, X1, Y1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
        c = st[Y0:Y1, X0:X1]
        lm = lum[Y0:Y1, X0:X1]
        med = cv2.medianBlur(lm, 31)
        hot = ((lm.astype(np.int16) - med.astype(np.int16) > 16) & (c[..., 3] > 250)).astype(np.uint8)
        nlab, lab, stt, _ = cv2.connectedComponentsWithStats(hot, 8)
        m = np.zeros_like(hot)
        for i in range(1, nlab):
            bx, by, bw, bh, ar = stt[i]
            inside = bx + X0 >= x0 and by + Y0 >= y0 and bx + bw + X0 <= x1 and by + bh + Y0 <= y1
            if inside and ar <= 300:
                m[lab == i] = 1
                n += 1
        if m.any():
            m = cv2.dilate(m, np.ones((5, 5), np.uint8))
            rgb = cv2.inpaint(np.ascontiguousarray(c[..., :3]), m, 5, cv2.INPAINT_TELEA)
            a = c[..., 3:4].astype(np.float32) / 255
            pm[Y0:Y1, X0:X1, :3] = np.where(m[..., None] > 0, rgb.astype(np.float32) * a, pm[Y0:Y1, X0:X1, :3])
    print("%s: 白い点を %d 個 埋めた（範囲 %d 個）" % (name, n, len(boxes)))
    return pm


def backfill(W, H):
    """首の裏に敷く、1 色の塗り（髪の影の色）を、別の絵にして書き出す。体の絵の全部より下（後ろの髪より下）に敷く。
    下を向く・かしげる・体をひねると、あご・カップ・バンドの間に、後ろの髪が届かない すき間が開いて、背景が見えた。
    正面では、髪・バンド・首・服・カップに、全部 隠れる（正面の絵は、変わらない）"""
    bf = PT["backfill"]
    m = poly_mask(bf["poly"], W, H)
    pm = np.zeros((H, W, 4), np.float32)
    for k in range(3):
        pm[..., k] = float(bf["color"][k]) * m
    pm[..., 3] = 255 * m
    out = JOBS[bf["out"]]["out"] + "_placed.png"
    save(pm, out)
    ys_, xs_ = np.where(m > 0.5)
    print("首の裏の塗り: %s  範囲 %d,%d-%d,%d（3 倍の絵）" % (out, xs_.min(), ys_.min(), xs_.max() + 1, ys_.max() + 1))


def save(pm, name):
    Image.fromarray(EX.unpremult(np.clip(pm, 0, 255))).save(os.path.join(WORK, name))


def over(top, bot):
    """前もって掛けた色どうしを重ねる"""
    return top + bot * (1 - top[..., 3:4] / 255.0)


def gray(pm, v=128):
    bg = np.zeros_like(pm); bg[..., :3] = v; bg[..., 3] = 255
    return np.clip(over(pm, bg)[..., :3], 0, 255).astype(np.uint8)


def poly_mask(poly, W, H):
    """多角形の中が 1 の、なめらかなふちの面（4 倍に細かく塗ってから、縮める）"""
    pts = np.float32(poly)
    x0, y0 = np.floor(pts.min(0)).astype(int) - 4
    x1, y1 = np.ceil(pts.max(0)).astype(int) + 4
    big = np.zeros(((y1 - y0) * 4, (x1 - x0) * 4), np.uint8)
    cv2.fillPoly(big, [np.round((pts - [x0, y0]) * 4).astype(np.int32)], 255)
    small = cv2.resize(big, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    m = np.zeros((H, W), np.float32)
    m[y0:y1, x0:x1] = small
    return m


NECK_INFO = {}        # 首の柱の、左右の端（xl・xr）と、明るい肌の色（lit）。redraw が使う


def redraw(body, W, H):
    """服のデザインを変えた絵（えりを無くした首元）を、体の絵へ はめる。首の柱のぶんは抜いて、肌の色を、柱の色にそろえる"""
    rd = PT["redraw"]
    g, box = place(rd["job"], W, H)
    save(g, JOBS[rd["job"]]["out"] + "_placed.png")
    x0, y0, x1, y1 = rd.get("box", box)
    f = float(rd.get("feather", 6))
    m = np.zeros((H, W), np.float32)
    m[:y1, x0:x1] = 1
    m = cv2.GaussianBlur(m, (0, 0), f) if f > 0 else m
    m[:y1 - int(4 * f) - 1, x0 + int(4 * f) + 1:x1 - int(4 * f) - 1] = 1
    m[:y0] = 0
    out = body * (1 - m[..., None]) + g * m[..., None]
    xl, xr, lit = NECK_INFO["xl"], NECK_INFO["xr"], NECK_INFO["lit"]
    NY, PAD, RAMP = int(rd["neck_y"]), int(rd.get("neck_pad", 10)), int(rd.get("neck_ramp", 10))
    # 肌の色を、首の柱の色にそろえる（描かせた絵は、色が少し違うことがある）
    st = EX.unpremult(np.clip(out, 0, 255)).astype(np.float32)
    zone = np.zeros((H, W), bool); zone[y0:min(y1, NY + 260), max(x0, xl - 260):min(x1, xr + 260)] = True
    cen = st[NY - 40:NY + 40, xl + 40:xr - 40, :3].reshape(-1, 3)
    glit = np.median(cen[np.sqrt(((cen - lit[None, :]) ** 2).sum(-1)) < 40], axis=0)
    near = zone & (np.sqrt(((st[..., :3] - glit[None, None, :]) ** 2).sum(-1)) < 24) & (st[..., 3] > 127)
    st[..., :3] = np.where(near[..., None], lit[None, None, :], st[..., :3])
    # ほぼ不透明な所は、不透明にする（描かせた絵は、不透明度が 250 前後のことがある。下にある 首の柱の、黒い輪郭線が、うっすら透けて、帯に見えた）
    st[..., 3] = np.where(zone & (st[..., 3] >= 235), 255, st[..., 3])
    # 首の輪郭線の太さを、柱に合わせる: 描かせた首は、輪郭線が、もとの絵より細い（外側のふちは同じで、内側のふちが、数画素 外にある）。
    # 柱と つなぐと、線が 段になる。つなぎ目（neck_y）で、線の内側のふちを、柱の線の内側のふちまで、内へ延ばす。
    # そこから下（付け根の広がり）へ、thick_y1 までに、延ばす量を 0 へ戻す（描かせた線の太さへ、なだらかに移る）
    TY1 = int(rd.get("thick_y1", NY + 120))
    lum = st[..., :3].mean(-1)
    dark = np.clip((90 - lum) / 60.0, 0, 1) * (st[..., 3] / 255.0)
    edge = cv2.dilate((st[..., 3] < 30).astype(np.uint8), np.ones((19, 19), np.uint8)) > 0      # 外形の輪郭線（透明な所から 9 画素まで）
    dark = dark * edge * zone
    col = load(JOBS[PT["neck"]["out"]]["out"] + "_placed.png").astype(np.float32)
    cx_ = (xl + xr) // 2
    rows = slice(NY, NY + RAMP + 1)

    def inner(img, side):
        """輪郭線（黒）の、内側のふちの x（行ごとの中央値）"""
        dk = (img[rows, :, :3].mean(-1) < 70) & (img[rows, :, 3] > 200)
        if side < 0:
            v = [xl - 20 + np.where(r_[xl - 20:xl + 40])[0].max() for r_ in dk if r_[xl - 20:xl + 40].any()]
        else:
            v = [xr - 40 + np.where(r_[xr - 40:xr + 21])[0].min() for r_ in dk if r_[xr - 40:xr + 21].any()]
        return float(np.median(v))
    ext = [float(np.clip(inner(col, -1) - inner(st, -1), 0, 12)), float(np.clip(inner(st, 1) - inner(col, 1), 0, 12))]
    yy_ = np.arange(H, dtype=np.float32)
    tt_ = np.clip((yy_ - (NY + RAMP + 20)) / max(TY1 - (NY + RAMP + 20), 1), 0, 1)
    fall = (1 - tt_ * tt_ * (3 - 2 * tt_)) * (yy_ >= y0)                                        # つなぎ目の少し下まで 1、thick_y1 で 0
    add = np.zeros((H, W), np.float32)
    for side, E in zip((-1, 1), ext):
        half = np.zeros((H, W), np.float32)
        if side < 0: half[:, :cx_] = dark[:, :cx_]
        else: half[:, cx_:] = dark[:, cx_:]
        for k in range(1, int(np.ceil(E)) + 1):
            wk = np.clip(E * fall - (k - 1), 0, 1)[:, None]
            add = np.maximum(add, np.roll(half, -side * k, axis=1) * wk)                         # 内へ（左の線は右へ、右の線は左へ）
    pm_ = EX.premult(np.clip(st, 0, 255).astype(np.uint8)).astype(np.float32)
    pm_ = pm_ * (1 - add[..., None]) + np.float32([2, 1, 2, 255])[None, None, :] * add[..., None]
    st = EX.unpremult(np.clip(pm_, 0, 255)).astype(np.float32)
    print("   首の輪郭線: 内側のふちを、左 %.1f・右 %.1f 画素、内へ延ばした（y %d までに 0 へ。柱の線の太さに合わせる）" % (ext[0], ext[1], TY1))
    # 首の付け根（肩へ広がる所）の肌は、首の絵へ移す。服（体の絵）は、その手前に重なる。
    # 肌を 体の絵に残すと、あごの下の影（首の絵の上にだけ描く。castShadow）が、付け根の手前で切れる（下を向くと、影が 付け根まで届く）。
    #   首の絵に足す物: 描かせた絵の、肌（明るい肌と、輪郭線の内側の 濃い肌色のふち）・その外形の輪郭線・服の下に敷く肌色（服が 横へ動いても、すき間が開かないように）
    #   体の絵から抜く物: 肌（輪郭線は、両方に残す。重なって見える）
    YB, XH = int(rd.get("skin_y1", NY + 240)), int(rd.get("skin_half", 226))
    zone2 = np.zeros((H, W), bool); zone2[NY:YB, cx_ - XH:cx_ + XH] = True
    R_, G_, B_, A_ = st[..., 0], st[..., 1], st[..., 2], st[..., 3]
    skinlike = (A_ > 200) & (R_ > 195) & (R_ - G_ >= 45) & (R_ - G_ <= 115) & (B_ >= 95)
    skinlike[:y0] = False; skinlike[YB:] = False
    nl_, lab_ = cv2.connectedComponents(skinlike.astype(np.uint8), connectivity=4)
    S_ = lab_ == lab_[NY + 5, cx_]                                                          # 首のまん中と つながった肌
    opq = A_ > 127
    nearbg = cv2.dilate((~opq).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21))) > 0
    line_ = (st[..., :3].mean(-1) < 70) & opq & nearbg & (cv2.dilate(S_.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (29, 29))) > 0)
    nmask = cv2.morphologyEx((S_ | line_).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)) > 0
    nmask &= zone2
    inner_ = (cv2.erode(opq.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))) > 0) & zone2   # 服の外形のふちから 12 画素より内側
    fl = np.zeros_like(st)
    fl[inner_] = np.float32([lit[0], lit[1], lit[2], 255])
    fl[nmask] = st[nmask]
    flp = EX.premult(np.clip(fl, 0, 255).astype(np.uint8)).astype(np.float32)
    ya = np.clip((np.arange(H, dtype=np.float32) - NY) / max(RAMP, 1), 0, 1)[:, None]
    colp = EX.premult(np.clip(col, 0, 255).astype(np.uint8)).astype(np.float32)
    flp *= ya[..., None]
    neckp = flp + colp * (1 - flp[..., 3:4] / 255.0)
    Image.fromarray(EX.unpremult(np.clip(neckp, 0, 255))).save(os.path.join(WORK, JOBS[PT["neck"]["out"]]["out"] + "_placed.png"))
    print("   首の付け根の肌 %d 画素・外形の輪郭線 %d 画素・服の下に敷く肌色 %d 画素を、首の絵へ足した（y %d〜%d）" % (
        int((S_ & zone2).sum()), int((line_ & zone2).sum()), int((inner_ & ~nmask).sum()), NY, YB))
    st[..., 3] *= 1 - cv2.GaussianBlur(S_.astype(np.float32), (0, 0), 0.8)
    # 首の柱のぶんを抜く
    cut = np.ones((H, W), np.float32)
    cut[:, xl - PAD:xr + PAD + 1] = ya
    cut[:y0] = 1
    st[..., 3] *= cut
    out = EX.premult(np.clip(st, 0, 255).astype(np.uint8)).astype(np.float32)
    print("えり無しの首元 %s を、%d,%d-%d,%d へ はめた。肌の色 %s → %s（%d 画素）。首の柱のぶん（x %d〜%d・y %d より上）を抜いた" % (
        rd["job"], x0, y0, x1, y1, [int(v) for v in glit], [int(v) for v in lit], int(near.sum()), xl - PAD, xr + PAD, NY))
    sl = (slice(y0, y1 + 40), slice(x0, x1))
    Image.fromarray(np.hstack([gray(body[sl], 200), gray(out[sl], 200)])).resize(((x1 - x0), (y1 + 40 - y0) // 2), Image.LANCZOS).save(os.path.join(CHECK, "bp_redraw.png"))
    return out


def neck_column(body, W, H):
    """首を、えりの下まで 同じ太さの柱にして書き出し、えりの輪郭線と影を、体の絵（前もって掛けた色）の下へ移して返す"""
    nk = PT["neck"]
    N = load(nk["src"] + "_3x.png").astype(np.float32)
    a = N[..., 3] > 127
    Y0, Y1, KY1, BAND, EDGE = int(nk["y0"]), int(nk.get("y1", H)), int(nk["keep_y1"]), int(nk.get("band", 34)), int(nk.get("edge", 30))
    # 首の細い所（えりに はさまれた所）の、左右の端
    nl, nr = [], []
    for y in range(Y0 + 110, KY1 - 10):
        r = np.where(a[y])[0]
        if len(r):
            nl.append(r.min()); nr.append(r.max())
    nl, nr = int(np.median(nl)), int(np.median(nr))
    lit = np.median(N[Y0 + 110:KY1 - 10, nl + BAND + 12:nr - BAND - 12, :3].reshape(-1, 3), axis=0)   # 明るい肌の色
    if nk.get("flat"):
        # あごの下の影（首の絵に描き込まれた、濃い肌色の面）を消す。影は、エンジンが、顔の形から毎フレーム描く（model.json の castShadow。顔を動かすと、ついてくる）。
        # 影の色の面と、そのふちの数画素（輪郭線との境目の、中間の色）に、明るい肌 ÷ 影 の比を掛けて、明るい肌の色を上限にする（輪郭線は、黒いまま残る）
        up = N[:Y0 + 60]
        d_lit = np.sqrt(((up[..., :3] - lit[None, None, :]) ** 2).sum(-1))
        cand = (up[..., 3] > 250) & (d_lit > 28) & (up[..., :3].mean(-1) > 110)
        sh = np.median(up[..., :3][cand].reshape(-1, 3), axis=0)
        zone = cv2.dilate((np.sqrt(((up[..., :3] - sh[None, None, :]) ** 2).sum(-1)) < 26).astype(np.uint8) * (up[..., 3] > 127), np.ones((11, 11), np.uint8)) > 0
        ratio = lit / np.maximum(sh, 1)
        fixed = np.minimum(up[..., :3] * ratio[None, None, :], lit[None, None, :])
        fixed = np.where(zone[..., None], fixed, up[..., :3])
        # 影の境目だった所に、うすい筋が残る（拡大のときの、にじみ）。影のまわりで、明るい肌に近い色は、明るい肌の色にそろえる
        near = cv2.dilate(zone.astype(np.uint8), np.ones((31, 31), np.uint8)) > 0
        snap = near & (np.sqrt(((fixed - lit[None, None, :]) ** 2).sum(-1)) < 36)
        up[..., :3] = np.where(snap[..., None], lit[None, None, :], fixed)
        print("首: あごの下の影を消した（影の色 %s → 明るい肌 %s。%d 画素）。エンジンで掛ける色（castShadow の color）は %s" % (
            [int(v) for v in sh], [int(v) for v in lit], int(zone.sum()), [round(float(v), 3) for v in sh / lit]))
    prof = np.median(N[Y0 - 30:Y0 - 6], axis=0)                              # y0 のすぐ上の、横の並び
    xs = np.where(prof[:, 3] > 127)[0]
    xl, xr = int(xs.min()), int(xs.max())
    x = np.arange(W)
    win = np.clip((np.minimum(x - xl, xr - x) - EDGE) / 10.0, 0, 1)[:, None]  # 端から EDGE 画素より内側は、明るい肌の色
    P = prof.copy()
    P[:, :3] = P[:, :3] * (1 - win) + lit[None, :] * win
    P[:, 3] = np.where((x >= xl) & (x <= xr), 255.0, prof[:, 3])
    new = N.copy()
    new[Y0:Y1] = P[None, :, :]
    for k in range(8):                                                       # y0 の上 8 画素で、もとの絵から、延ばした柱へ移る
        t = (k + 1) / 9.0
        new[Y0 - 8 + k] = N[Y0 - 8 + k] * (1 - t) + P * t
    # まん中は、もとの絵のまま（あごの影の先など）
    YK = Y0 - 8
    # 残す幅: えりの影（細い所の左右 BAND 画素）より内側。えりが始まる高さ（y0 + 12〜30）より上は、えりの線のすぐ内側まで（あごの影の両端を、切らない）
    tt = np.clip((np.arange(YK, KY1) - (Y0 + 12)) / 18.0, 0, 1)
    tt = (tt * tt * (3 - 2 * tt))[:, None]
    k0 = nl + 14 + (BAND - 10) * tt
    k1 = nr - 14 - (BAND - 10) * tt
    wk = np.clip(np.minimum(x[None, :] - k0, k1 - x[None, :]) / 8.0, 0, 1)[:, :, None]                                                              # もとの絵から 柱へ移る行でも、まん中は、もとの絵のまま（あごの影が、横一文字に切れる）
    wy = np.clip((KY1 - np.arange(YK, KY1)) / 10.0, 0, 1)[:, None, None]
    ok = (N[YK:KY1, :, 3:4] > 250)
    w_ = wk * wy * ok
    new[YK:KY1] = new[YK:KY1] * (1 - w_) + N[YK:KY1] * w_
    out = JOBS[nk["out"]]["out"] + "_placed.png"
    Image.fromarray(np.clip(new, 0, 255).astype(np.uint8)).save(os.path.join(WORK, out))
    NECK_INFO.update(xl=xl, xr=xr, lit=lit)
    if not nk.get("collar", True):
        print("首: y %d より下を、幅 %d〜%d の柱にした（明るい肌の色 %s）→ %s" % (Y0, xl, xr, [int(v) for v in lit], out))
        return body
    # えりの輪郭線と影: 首の細い所の左右 BAND 画素（明るい肌の色と違うぶんだけ、不透明にする）と、えりの上の角の黒い線
    D = np.zeros_like(N)
    dist = np.sqrt(((N[..., :3] - lit[None, None, :]) ** 2).sum(-1))
    lum = N[..., :3].mean(-1)
    am = np.clip((dist - 12) / 45.0, 0, 1) * (N[..., 3] / 255.0)
    dk = np.clip((46 - lum) / 14.0, 0, 1) * (N[..., 3] / 255.0)       # 黒い線だけ（首を延ばして塗ってあった、茶色の塗りは拾わない）
    rows = slice(Y0, KY1 + 8)
    for c0, c1 in ((nl - 8, nl + BAND), (nr - BAND, nr + 8)):
        D[rows, c0:c1, :3] = N[rows, c0:c1, :3]
        D[rows, c0:c1, 3] = am[rows, c0:c1] * 255
    rows = slice(Y0, Y0 + 95)
    for c0, c1 in ((xl + 13, nl - 8), (nr + 8, xr - 12)):                     # 首そのものの輪郭線（端から 13 画素）は、移さない（首に残る）
        D[rows, c0:c1, :3] = N[rows, c0:c1, :3]
        D[rows, c0:c1, 3] = np.maximum(D[rows, c0:c1, 3], dk[rows, c0:c1] * 255)
    Dp = EX.premult(np.clip(D, 0, 255).astype(np.uint8)).astype(np.float32)
    k0, k1 = int(k0[-1, 0]), int(k1[-1, 0])
    print("首: y %d より下を、幅 %d〜%d の柱にした（細い所は %d〜%d だった。明るい肌の色 %s）。えりの輪郭線と影 %d 画素を、体の絵の下へ移した → %s" % (
        Y0, xl, xr, nl, nr, [int(v) for v in lit], int((D[..., 3] > 127).sum()), out))
    # 確認の絵: もとの首 + 体 / 作り直した首 + 体 / 作り直した首 / 移した線
    bx = (xl - 90, Y0 - 120, xr + 90, min(Y1, H) + 10)
    sl = (slice(bx[1], bx[3]), slice(bx[0], bx[2]))
    Np, newp = EX.premult(N.astype(np.uint8)).astype(np.float32), EX.premult(np.clip(new, 0, 255).astype(np.uint8)).astype(np.float32)
    body2 = over(body, Dp)
    row = np.hstack([gray(over(body, Np)[sl], 200), gray(over(body2, newp)[sl], 200), gray(newp[sl], 200), gray(Dp[sl], 200)])
    Image.fromarray(row).save(os.path.join(CHECK, "bp_neck.png"))
    d_ = np.abs(gray(over(body, Np)[sl], 200).astype(np.float32) - gray(over(body2, newp)[sl], 200).astype(np.float32)).max(-1)
    print("   止まった絵の差（もとの首 + 体 と、作り直した首 + 体）: 30 を超える画素 %.2f%%・平均 %.2f。確認の絵: %s" % (100 * (d_ > 30).mean(), d_.mean(), os.path.join(CHECK, "bp_neck.png")))
    return body2


def split_rear(body, W, H):
    """体の絵（前もって掛けた色）の、首の後ろを回っている所を、別の絵にして書き出す。体の絵からは、そこを抜いて返す"""
    rr = PT["rear"]
    Y, OV = int(rr["y"]), int(rr.get("overlap", 8))
    x0, x1 = rr.get("x", [0, W])
    st = EX.unpremult(np.clip(body, 0, 255)).astype(np.float32)             # まっすぐの色
    # 切り分ける高さ。首のそばでは、前のえりの、上のふちの線に沿わせる（"curve": [[x, y], …]。線は、前のえりの側に残す）。
    # 水平に切ると、えりの後ろのふちの切れ端が、前のえりの上に残って、ひねったとき、首の上に乗って見えた
    cv = rr.get("curve")
    ycut = np.full(W, Y, np.float32) if not cv else np.interp(np.arange(W), [c_[0] for c_ in cv], [c_[1] for c_ in cv]).astype(np.float32)
    yy = np.arange(H, dtype=np.float32)[:, None]
    in_rear, in_front = yy < (ycut[None, :] + OV), yy >= ycut[None, :]
    rear = st * in_rear[..., None]
    op = rear[..., 3] > 127
    cx = (int(x0) + int(x1)) // 2
    n = 0
    for y in range(0, int(ycut.max()) + OV):                                 # 首のあった穴を、左右の色でつなぐ
        row = op[y, int(x0):int(x1)]
        if not row.any() or row[cx - int(x0)]:
            continue
        lx = np.where(row[:cx - int(x0)])[0]
        rx = np.where(row[cx - int(x0):])[0]
        if not len(lx) or not len(rx):
            continue
        xl, xr = int(x0) + int(lx.max()), cx + int(rx.min())
        if rr.get("max_gap") and xr - xl > int(rr["max_gap"]):
            continue                                                          # 首のあった穴より広い すき間（バンドの下の、何も無い所）は、つながない
        ins = int(rr.get("inset", 22))                                       # 穴のふちの、輪郭線・影を避けて、少し内側の色を取る
        cl, cr = rear[y, max(xl - ins, 0), :3], rear[y, min(xr + ins, W - 1), :3]
        t = np.linspace(0, 1, xr - xl + 9, dtype=np.float32)[:, None]
        rear[y, xl - 4:xr + 5, :3] = cl[None, :] * (1 - t) + cr[None, :] * t
        rear[y, xl - 4:xr + 5, 3] = 255
        n += 1
    out = JOBS[rr["out"]]["out"] + "_placed.png"
    Image.fromarray(np.clip(rear, 0, 255).astype(np.uint8)).save(os.path.join(WORK, out))
    body = body * in_front[..., None]
    print("首の後ろ: y %d より上（重なり %d 画素）を %s にした。首のあった穴を 左右の色でつないだ行 %d 行" % (Y, OV, out, n))
    return body


def main():
    base = load(PT["base"] + "_3x.png")
    H, W = base.shape[:2]
    body = EX.premult(base).astype(np.float32)
    orig = body.copy()
    # 小物より手前にある、体の側の物: もとの絵の画素を、そのまま別の絵にする。下に敷く体でも、その中は変えない
    keep = np.zeros((H, W), np.float32)
    fronts = np.zeros_like(body)
    for fr in PT.get("front") or []:
        pmask = poly_mask(fr["poly"], W, H)
        piece = orig * pmask[..., None]
        save(piece, JOBS[fr["job"]]["out"] + "_placed.png")
        keep = np.maximum(keep, pmask)
        fronts = over(piece, fronts)
        ys_, xs_ = np.where(pmask > 0.5)
        print("手前の物 %s %s: 範囲 %d,%d-%d,%d（3 倍の絵）" % (fr["job"], JOBS[fr["job"]]["out"], xs_.min(), ys_.min(), xs_.max() + 1, ys_.max() + 1))
    for f in PT["fills"]:
        under, box = place(f["under"], W, H)
        parts = np.zeros_like(body)
        for n in f["parts"]:
            comps = place_parts(n, W, H)
            if (PT.get("despeckle") or {}).get(n):
                comps = [despeckle(c_, PT["despeckle"][n], "%s 塊 %d" % (n, k_ + 1)) for k_, c_ in enumerate(comps)]
            pm = np.zeros_like(body)
            for c_ in comps:
                pm = over(c_, pm)
            save(pm, JOBS[n]["out"] + "_placed.png")
            ids = (PT.get("split") or {}).get(n)
            if ids:
                for c_, m in zip(comps, ids):                                              # 左から順に
                    save(c_, JOBS[m]["out"] + "_placed.png")
                    ys_, xs_ = np.where(c_[..., 3] > 127)
                    print("   分けた: %s → %s  範囲 %d,%d-%d,%d（3 倍の絵）" % (n, JOBS[m]["out"], xs_.min(), ys_.min(), xs_.max() + 1, ys_.max() + 1))
            parts = over(pm, parts)
        # はめる範囲: 小物の形を GROW 画素 広げた所。見本の箱の中（端の 6 画素は除く）で、描かせた絵が届いている所だけ
        obj = fill_holes((parts[..., 3] > 76).astype(np.uint8))                              # 穴のあいた小物でも、穴の中まで、取った跡の絵にする
        m = cv2.dilate(obj, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * GROW + 1, 2 * GROW + 1)))
        inbox = np.zeros((H, W), np.uint8); inbox[box[1] + 6:box[3] - 6, box[0] + 6:box[2] - 6] = 1
        m &= inbox
        # もとの絵の小物が、はめる範囲の外に残っていないか: 範囲のすぐ外（40 画素まで）で、もとの絵と、取った跡の絵が大きく違う所を数える
        ring = (cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (81, 81))) > 0) & (m == 0) & (inbox > 0)
        diff = np.abs(orig[..., :3] - under[..., :3]).max(-1) + np.abs(orig[..., 3] - under[..., 3])
        strong = cv2.morphologyEx(((diff > 90) & ring).astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))   # 細い線のずれは除く
        dist = cv2.distanceTransform((m == 0).astype(np.uint8), cv2.DIST_L2, 3)
        far = dist[strong > 0]
        print("   はめる範囲: %d 画素（小物 %d 画素を %d 画素 広げた）。範囲の外に残った、大きく違う所: %d 画素（範囲からの遠さ 最大 %.0f）" % (
            int(m.sum()), int(obj.sum()), GROW, int(strong.sum()), float(far.max()) if len(far) else 0))
        mf = cv2.GaussianBlur(cv2.dilate(m, np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), FEATHER)
        mf = np.clip(mf * 1.15, 0, 1) * inbox
        mf = np.maximum(mf, (cv2.erode(m, np.ones((3, 3), np.uint8)) > 0).astype(np.float32))   # 範囲の内側は、全部 取った跡の絵にする
        mf = mf * (1 - keep)                                                                 # 手前の物の中は、もとの絵のまま
        body = body * (1 - mf[..., None]) + under * mf[..., None]
        # 確認の絵
        ys, xs = np.where(m > 0)
        bx = [max(0, xs.min() - 90), max(0, ys.min() - 90), min(W, xs.max() + 90), min(H, ys.max() + 90)]
        sl = (slice(bx[1], bx[3]), slice(bx[0], bx[2]))
        re = over(fronts, over(parts, body))
        row = np.hstack([gray(orig[sl]), gray(body[sl]), gray(re[sl]), gray(parts[sl], 90)])
        im = Image.fromarray(row)
        if im.width > 3600:
            im = im.resize((3600, int(im.height * 3600 / im.width)), Image.LANCZOS)
        im.save(os.path.join(CHECK, "bp_%s.png" % f["under"]))
        dd = np.clip(np.abs(gray(orig[sl]).astype(np.float32) - gray(re[sl]).astype(np.float32)).max(-1) * 3, 0, 255).astype(np.uint8)
        edge = cv2.morphologyEx(m[sl], cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
        vis = np.dstack([dd, dd, dd]); vis[edge] = (0, 200, 255)
        Image.fromarray(vis).save(os.path.join(CHECK, "bp_%s_diff.png" % f["under"]))
        print("   確認の絵: %s" % os.path.join(CHECK, "bp_%s.png" % f["under"]))
    if PT.get("neck"):
        body = neck_column(body, W, H)
    if PT.get("redraw"):
        body = redraw(body, W, H)
    if PT.get("rear"):
        body = split_rear(body, W, H)
    if PT.get("backfill"):
        backfill(W, H)
    out = JOBS[PT["out"]]["out"] + "_placed.png"
    save(body, out)
    ch = np.abs(body - orig).max(-1) > 2
    print("%s: もとの体の絵と違う画素は %.2f%%（%d 画素）" % (out, 100.0 * ch.mean(), int(ch.sum())))


if __name__ == "__main__":
    main()
