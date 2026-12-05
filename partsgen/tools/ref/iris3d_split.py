"""瞳の原画を「地」と「光」に分ける（画像生成なし）。

  python -I partsgen/tools/ref/iris3d_split.py <作業フォルダ（chiwa）> [<出力フォルダ>] [--export a|b]

--export a を 付けると、base_a・hl_a を <作業フォルダ>/29_iris_3d_base.png・29_iris_3d_hl.png にも 置く（書き出しが 地と 光の 2 層を 足す。
実験 38 で 作者が 選んだのは a = 瞳孔の中の白は 地）。置かなければ、書き出しは 前と 同じ。

<作業フォルダ>/30_iris_base.png（瞳を 1 つ 大きく描いた絵）から、次を <出力フォルダ>（既定は <作業フォルダ>/_iris3d）に 書く:
  base_a.png … 地（クリーム色の丸と 左上の点を 抜き、丸の下に隠れていた 瞳孔の上の輪と こげ茶を 描き足した物）。瞳孔の中の白は 残す
  hl_a.png   … 光（クリーム色の丸と 点）。base_a の上に 重ねると、もとの絵に 戻る
  base_b.png … 地（base_a から、瞳孔の中の白も 抜いて、黒く 埋めた物）
  hl_b.png   … 光（丸・点・瞳孔の中の白）。base_b の上に 重ねると、もとの絵に 戻る
  split.json … 測った値（丸・瞳孔・中の白の だ円、色）と、重ね直したときの もとの絵との 違い

作り方（チワの瞳は、色の はっきりした 塗り分け。丸の下は むらの無い こげ茶）:
  - 丸・中の白・点は、明るい所の かたまりから 見つけ、だ円を 当てはめる
  - 瞳孔の黒い輪の 外のふちは、丸に かかっていない所の ふちに だ円を 当てはめる（丸の下の 上の輪を、その だ円で 描く）
  - 光の 濃さは、ふちの 明るさの 混ざり方（もとの明るさ − 地の明るさ）÷（光の明るさ − 地の明るさ）で 求める。内側は 1
"""
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")

LUMW = np.array([0.299, 0.587, 0.114], np.float32)


def load(p):
    return np.asarray(Image.open(p).convert("RGBA")).astype(np.float32)


def save(p, rgb, a):
    out = np.dstack([np.clip(rgb, 0, 255), np.clip(a * 255, 0, 255)]).round().astype(np.uint8)
    Image.fromarray(out, "RGBA").save(p)


def comps(mask, min_area=20):
    n, lab, st, cen = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    return [(i, st[i], cen[i]) for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= min_area]


def fit_ellipse(mask):
    cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=len)
    (cx, cy), (w, h), ang = cv2.fitEllipse(c)
    return dict(cx=float(cx), cy=float(cy), a=float(w) / 2, b=float(h) / 2, ang=float(ang))


def ell_rho(e, H, W):
    """だ円で 正規化した 半径（1 = ふち）と、中心からの距離"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx, dy = xx - e["cx"], yy - e["cy"]
    t = np.deg2rad(e["ang"])
    u = dx * np.cos(t) + dy * np.sin(t)
    v = -dx * np.sin(t) + dy * np.cos(t)
    rho = np.sqrt((u / e["a"]) ** 2 + (v / e["b"]) ** 2)
    return rho, np.sqrt(dx * dx + dy * dy)


def ell_cover(e, H, W, aa=1.0):
    """だ円の中の 割合（ふちを aa 画素ほど なめらかに）"""
    rho, d = ell_rho(e, H, W)
    dist = (1 - rho) * d / np.maximum(rho, 1e-3)   # ふちまでの 距離（光線に沿って。だいたい）
    return np.clip(dist / aa + 0.5, 0, 1)


def smooth_brown(rgb, known):
    """ハイライトや瞳孔を除いた周囲のこげ茶色から、穴の中を段差なくなめらかに補完する（単色ベタ塗りの輪郭跡を防ぐ）"""
    m = known.astype(np.float32)
    acc = np.broadcast_to(np.median(rgb[known], axis=0), rgb.shape).astype(np.float32).copy()
    for sig in (128.0, 64.0, 32.0, 16.0, 8.0, 4.0, 2.0):
        num = cv2.GaussianBlur(rgb * m[..., None], (0, 0), sig)
        den = cv2.GaussianBlur(m, (0, 0), sig)[..., None]
        w = np.clip(den * 4.0, 0.0, 1.0)
        acc = (num / np.maximum(den, 1e-5)) * w + acc * (1.0 - w)
    bg = np.where(known[..., None], rgb, acc)
    for _ in range(40):
        bg = np.where(known[..., None], rgb, cv2.GaussianBlur(bg, (0, 0), 2.0))
    # 周囲のこげ茶のわずかな塗りムラ（紙目）を、フチや光から離れたきれいなこげ茶領域（x=320..440, y=260..380）から写してなじませる
    H, W = rgb.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    lp = cv2.GaussianBlur(rgb * m[..., None], (0, 0), 14.0) / np.maximum(cv2.GaussianBlur(m, (0, 0), 14.0)[..., None], 1e-5)
    grain_clean = np.where(known[..., None], rgb - lp, 0.0)
    xs = 320 + ((xx - 200) % 120)
    ys = 260 + ((yy - 200) % 120)
    grain = grain_clean[ys, xs]
    gw = (1.0 - cv2.GaussianBlur(m, (0, 0), 3.0))[..., None]
    return np.where(known[..., None], rgb, np.clip(bg + grain * gw, 0, 255))


def main():
    work = sys.argv[1]
    outd = sys.argv[2] if len(sys.argv) > 2 else os.path.join(work, "_iris3d")
    os.makedirs(outd, exist_ok=True)
    im = load(os.path.join(work, "30_iris_base.png"))
    H, W = im.shape[:2]
    rgb, A = im[..., :3], im[..., 3] / 255
    lum = rgb @ LUMW
    solid = A > 0.98

    # 瞳の外形（フチの内側だけを 対象にする）
    iris = fit_ellipse(A > 0.5)
    rho_i, _ = ell_rho(iris, H, W)
    inner = rho_i < 0.9   # 左上の点は フチ寄り（0.82）にある

    # 明るい かたまり: 丸（上）・中の白（下）・点（小さい）
    bright = (lum > 215) & solid & inner
    cs = sorted(comps(bright), key=lambda c: -c[1][cv2.CC_STAT_AREA])
    big2 = sorted(cs[:2], key=lambda c: c[2][1])   # 上 = 丸、下 = 中の白
    i_circ, i_core = big2[0][0], big2[1][0]
    dots = [c for c in cs[2:] if c[1][cv2.CC_STAT_AREA] < 400]
    _, lab, _, _ = cv2.connectedComponentsWithStats(bright.astype(np.uint8))
    circ = fit_ellipse(lab == i_circ)
    core = fit_ellipse(lab == i_core)

    # 色
    brown = np.median(rgb[solid & inner & (lum > 35) & (lum < 60) & (ell_rho(circ, H, W)[0] > 1.15)], axis=0)
    blackc = np.median(rgb[solid & inner & (lum < 25)], axis=0)
    cream = np.median(rgb[lab == i_circ], axis=0)
    white = np.median(rgb[lab == i_core], axis=0)

    # 瞳孔の 黒い輪の 外のふち: 黒の かたまりの ふちのうち、丸の近く（だ円の 1.12 倍の内）を 除いた点に だ円を当てる
    black = solid & inner & (lum < 25)
    bc = max(comps(black), key=lambda c: c[1][cv2.CC_STAT_AREA])
    _, blab, _, _ = cv2.connectedComponentsWithStats(black.astype(np.uint8))
    bm = (blab == bc[0]).astype(np.uint8)
    cnts, _ = cv2.findContours(bm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    pts = max(cnts, key=len)[:, 0, :].astype(np.float32)
    rho_c_pts = ell_rho(circ, H, W)[0][pts[:, 1].astype(int), pts[:, 0].astype(int)]
    keep = pts[rho_c_pts > 1.12]
    (pcx, pcy), (pw, ph), pang = cv2.fitEllipse(keep.reshape(-1, 1, 2))
    pup = dict(cx=float(pcx), cy=float(pcy), a=float(pw) / 2, b=float(ph) / 2, ang=float(pang))

    # 地 A: 丸の内と ふち（にじみの裾まで だ円の外へ 6 画素）・点の まわりを、周囲から補完した こげ茶で 埋めて、瞳孔の輪を 描く。
    # 丸の外の 見えている所は、もとの絵のまま（描き替えない）
    rho_c, _ = ell_rho(circ, H, W)
    rho_p, _ = ell_rho(pup, H, W)
    rho_k, _ = ell_rho(core, H, W)
    edge_c = 1 + 8.0 / min(circ['a'], circ['b'])
    zone_c = (rho_c < edge_c) & (rho_k > 1.06)
    zone_d = np.zeros((H, W), bool)
    for _, st, cen in dots:
        x0, y0, w, h = st[0], st[1], st[2], st[3]
        r = max(w, h) / 2 + 10
        yy, xx = np.mgrid[0:H, 0:W]
        zone_d |= (xx - cen[0]) ** 2 + (yy - cen[1]) ** 2 < r * r
    zone_d_pad = cv2.dilate(zone_d.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    known_brown = (
        solid & (rho_i < 0.89) & (rho_c >= edge_c)
        & (~zone_d_pad) & (rho_p > 1.08) & (lum > 24) & (lum < 62) & (rgb[..., 0] < 140)
    )
    brown_bg = smooth_brown(rgb, known_brown)
    cov_p = ell_cover(pup, H, W)
    cov_k = ell_cover(core, H, W)
    model_a = brown_bg.copy()
    ring = cov_p * (1 - cov_k)
    model_a = model_a * (1 - ring[..., None]) + blackc * ring[..., None]
    model_a = model_a * (1 - cov_k[..., None]) + white * cov_k[..., None]

    def unmix(zone, inside, lit, model, orig_base):
        """zone の中を「光（色 lit・濃さ a）」と「地」に分ける。inside は 光が 全部の所。
        光が かかっている所の 地は、描き足した 中身（model = こげ茶・瞳孔の輪・黒）そのもの にする（光が 滑ったとき、ふちの 跡が 線に 残らない）。
        ふちの 濃さ a は、もとの色 ≒ a・光 + (1 − a)・中身 に いちばん 合う 値（3 色の 最小二乗）。光が かかっていない所は、もとの絵のまま"""
        litc = np.broadcast_to(lit, rgb.shape).astype(np.float32)
        d_ = litc - model
        a = np.clip(((rgb - model) * d_).sum(2) / np.maximum((d_ * d_).sum(2), 1e-6), 0, 1)
        a = np.where(zone, a, 0)
        a = np.where(inside, 1.0, a)
        full = a >= 0.85   # これより濃い所は 光が全部として扱う（色は もとの絵）
        a = np.where(full, 1.0, a)
        a = np.where(a < 0.003, 0.0, a)
        hl = np.where(full[..., None], rgb, litc)
        base = np.where(((zone & (rho_p > 1.06)) | (a > 0))[..., None], model, orig_base)
        return a, hl, base

    # 地 A・光 A: 丸（中は 描き足した 瞳孔の輪と こげ茶）と 点（中は こげ茶）
    a_c, hl_c, base_a = unmix(zone_c, rho_c < 0.97, cream, model_a, rgb)
    dot_col = np.array([249, 222, 157], np.float32)
    if dots and np.any(zone_d & (lum > 150)):
        dot_col = np.max(rgb[zone_d & (lum > 150)], axis=0)
    a_d, hl_d, base_a = unmix(zone_d, zone_d & (lum > 120), dot_col, brown_bg, base_a)   # 点の中（明るい所）は 光が全部
    a_h = np.clip(a_c + a_d, 0, 1)
    hl_a = np.where((a_d > 0)[..., None], hl_d, hl_c)

    # 地 B・光 B: 中の白も 抜く（地は 黒い輪の色で 埋める）
    rho_k, _ = ell_rho(core, H, W)
    zone_k = rho_k < 1 + 5.0 / min(core['a'], core['b'])   # 白の ふちが だ円から 少し はみ出す（左側）ので 広めに
    a_k, hl_k, base_b = unmix(zone_k & (a_h == 0), rho_k < 0.95, white, np.broadcast_to(blackc, rgb.shape), base_a)
    a_hb = np.clip(a_h + a_k, 0, 1)
    hl_b = np.where((a_k > 0)[..., None], hl_k, hl_a)

    # 重ね直して、もとの絵との 違いを 見る（瞳の中だけ）
    def recomp(base, hl, ah):
        return hl * ah[..., None] + base * (1 - ah[..., None])
    err_a = np.abs(recomp(base_a, hl_a, a_h) - rgb)[solid].max(axis=1)
    err_b = np.abs(recomp(base_b, hl_b, a_hb) - rgb)[solid].max(axis=1)

    save(os.path.join(outd, "base_a.png"), base_a, A)
    save(os.path.join(outd, "hl_a.png"), hl_a, a_h * A)
    save(os.path.join(outd, "base_b.png"), base_b, A)
    save(os.path.join(outd, "hl_b.png"), hl_b, a_hb * A)
    info = dict(iris=iris, circle=circ, core=core, pupil=pup, dots=[[float(c[2][0]), float(c[2][1])] for c in dots],
                color=dict(brown=brown.tolist(), black=blackc.tolist(), cream=cream.tolist(), white=white.tolist(), dot=dot_col.tolist()),
                recompose_err=dict(a_max=float(err_a.max()), a_p99=float(np.percentile(err_a, 99)), a_over3=int((err_a > 3).sum()),
                                   b_max=float(err_b.max()), b_p99=float(np.percentile(err_b, 99)), b_over3=int((err_b > 3).sum())))
    json.dump(info, open(os.path.join(outd, "split.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(info, ensure_ascii=False, indent=1))
    if EXPORT:
        # 書き出し（pipeline.py の MODEL_ENV_RAW の IRIS_3D_BASE・IRIS_3D_HL）が 読む 名前で、作業フォルダの いちばん上に 置く
        k = EXPORT
        for src_, dst_ in (("base_%s.png" % k, "29_iris_3d_base.png"), ("hl_%s.png" % k, "29_iris_3d_hl.png")):
            Image.open(os.path.join(outd, src_)).save(os.path.join(work, dst_))
            print("書き出し用に 置いた:", os.path.join(work, dst_), "←", src_)


EXPORT = None

if __name__ == "__main__":
    if "--export" in sys.argv:   # --export a（瞳孔の中の白は 地）か b（中の白も 光）
        i_ = sys.argv.index("--export")
        EXPORT = sys.argv[i_ + 1]
        assert EXPORT in ("a", "b")
        del sys.argv[i_:i_ + 2]
    main()
