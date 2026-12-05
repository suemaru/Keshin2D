"""瞳の原画（1024 の 大きな絵）から、モデルの 瞳の絵（L052・L073 と 同じ 格子）を作る。

書き出しの道具（build2.py）と 同じ 2 回の 縮め方を まねる:
  1. 原画を、不透明な所（α > 127）で 切り抜き、INTER_AREA で (nw, nh) に 縮めて、3 倍の キャンバス（3072×4608）の (px0, py0) に 置く
  2. キャンバスの 全体を INTER_AREA で (2312, 3468) に 縮め、(ox, oy) = (347, −318) だけ ずらした 所が モデルの 座標
nw・nh・px0・py0 は、今の L052・L073 と 同じに なる 値を 探して 決める（fit）。

  python -I partsgen/tools/ref/iris3d_tex.py fit <作業フォルダ（chiwa）> <モデルのフォルダ>   … 置き方を 探して <作業フォルダ>/_iris3d/tex_fit.json に 書く
"""
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")

CANVAS = (3072, 4608)          # 3 倍の キャンバス（幅, 高さ）
SMALL = (2312, 3468)           # 縮めた キャンバス（round(3072 × 0.752673) など）
OFS = (347, -318)              # モデルの 座標 = 縮めた キャンバス + OFS


ALPHA_FULL = 250              # char.json の alpha_full（書き出しの道具は、原画の α が これ以上なら 255 にして 読む）


def load_rgba(p, full=None):
    im = np.asarray(Image.open(p).convert("RGBA")).astype(np.float32)
    if full:
        im[..., 3][im[..., 3] >= full] = 255
    return im


def to_u8(im):
    """書き出しの道具と 同じ 丸め（切り捨て）"""
    return np.clip(im, 0, 255).astype(np.uint8)


def premult(im):
    a = im[..., 3:4] / 255
    return np.concatenate([im[..., :3] * a, im[..., 3:4]], axis=2)


def crop_box(im):
    ys, xs = np.where(im[..., 3] > 127)
    return xs.min(), xs.max() + 1, ys.min(), ys.max() + 1


def area_w(n_src, src0, scale, j0, n_out):
    """縮める 重み（INTER_AREA と 同じ 面積の 重なり）。出力 j0..j0+n_out の 画素が、入力 src0..src0+n_src の 画素を どれだけ 含むか"""
    Wt = np.zeros((n_out, n_src), np.float64)
    for k in range(n_out):
        a0, a1 = (j0 + k) * scale, (j0 + k + 1) * scale
        i0, i1 = int(np.floor(a0)) - src0, int(np.ceil(a1)) - src0
        for i in range(max(0, i0), min(n_src, i1)):
            lo, hi = max(a0, src0 + i), min(a1, src0 + i + 1)
            if hi > lo:
                Wt[k, i] = (hi - lo) / scale
    return Wt


_WCACHE = {}


def _wts(n_src, src0, scale, j0, n_out):
    k = (n_src, src0, round(scale, 9), j0, n_out)
    if k not in _WCACHE:
        _WCACHE[k] = area_w(n_src, src0, scale, j0, n_out)
    return _WCACHE[k]


def stage1(pm_src_crop, nw, nh):
    return cv2.resize(pm_src_crop, (nw, nh), interpolation=cv2.INTER_AREA).astype(np.float64)


def stage2(sm, px0, py0, box):
    fx, fy = CANVAS[0] / SMALL[0], CANVAS[1] / SMALL[1]
    x, y, w, h = box
    Wx = _wts(sm.shape[1], px0, fx, x - OFS[0], w)
    Wy = _wts(sm.shape[0], py0, fy, y - OFS[1], h)
    tmp = np.tensordot(Wy, sm, axes=(1, 0))            # (h, nw, 4)
    out = np.tensordot(tmp, Wx, axes=(1, 1))           # (h, 4, w)
    return np.transpose(out, (0, 2, 1)).astype(np.float32)


def to_model(pm_src_crop, nw, nh, px0, py0, box):
    """乗算済みの 切り抜き（大きな絵）を、モデルの 座標の box = (x, y, w, h) の 格子へ"""
    return stage2(stage1(pm_src_crop, nw, nh), px0, py0, box)


def unpremult(pm):
    a = pm[..., 3:4] / 255
    rgb = np.where(a > 1e-4, pm[..., :3] / np.maximum(a, 1e-4), 0)
    return np.concatenate([rgb, pm[..., 3:4]], axis=2)


def fit(work, mdir):
    src = load_rgba(os.path.join(work, "30_iris_base.png"), ALPHA_FULL)
    x0, x1, y0, y1 = crop_box(src)
    crop = premult(src[y0:y1, x0:x1])
    m = json.load(open(os.path.join(mdir, "model.json"), encoding="utf-8"))
    by = {L["name"]: L for L in m["layers"]}
    res = {"crop": [int(x0), int(x1), int(y0), int(y1)]}
    for nm, flip in (("瞳ベースR", False), ("瞳ベースL", True)):
        L = by[nm]
        box = (L["x"], L["y"], L["w"], L["h"])
        T = load_rgba(os.path.join(mdir, "parts", L["src"]))
        Tp = premult(T)
        cr = crop[:, ::-1].copy() if flip else crop
        best = None
        # 大きさの 見当: 瞳の幅（α > 0.5）÷ 0.752673
        ys, xs = np.where(T[..., 3] > 127)
        wmod = xs.max() + 1 - xs.min()
        nw_c = int(round(wmod / 0.752673))
        gx = (box[0] + xs.min() - OFS[0]) / 0.752673   # 置き場所の 見当: 瞳の 左上（モデル）→ キャンバス
        gy = (box[1] + ys.min() - OFS[1]) / 0.752673
        for nw in range(nw_c - 4, nw_c + 5):
            sc = nw / cr.shape[1]
            for nh in sorted({int(round(cr.shape[0] * sc)) + d for d in (-1, 0, 1)}):
                sm = stage1(cr, nw, nh)
                for px0 in range(int(gx) - 4, int(gx) + 5):
                    for py0 in range(int(gy) - 4, int(gy) + 5):
                        P = stage2(sm, px0, py0, box)
                        e = np.abs(P - Tp).mean()
                        if best is None or e < best[0]:
                            best = (e, nw, nh, px0, py0)
        e, nw, nh, px0, py0 = best
        P = unpremult(to_model(cr, nw, nh, px0, py0, box))
        d = np.abs(to_u8(P).astype(np.float32) - T)
        res[nm] = dict(nw=nw, nh=nh, px0=px0, py0=py0, flip=flip, box=list(box), mean_err=float(e),
                       max_diff=float(d.max()), over1=int((d.max(axis=2) > 1).sum()))
        print(nm, res[nm])
    os.makedirs(os.path.join(work, "_iris3d"), exist_ok=True)
    json.dump(res, open(os.path.join(work, "_iris3d", "tex_fit.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


OFS_S = 0.752673

if __name__ == "__main__":
    if sys.argv[1] == "fit":
        fit(sys.argv[2], sys.argv[3])
