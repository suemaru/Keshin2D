"""瞳の立体感の「決めのコマ」（エンジンの コードは 変えない）。

エンジンで 撮った 3 枚（瞳を 消した絵・瞳を 1 色で 白目いっぱいに した絵 2 色）から、白目の 見える所と、上に 重なる物（まつげ・まぶたの影）の
重なり方を 画素ごとに 求め、好きな 瞳の絵を あとから 重ねる。今の 瞳を 重ね直すと、エンジンの 絵と 同じに なる（calib で 確かめる）。

  python -I iris3d_mock.py prep  <モデルのフォルダ（models）>          … 写しの モデル chiwa_i3dn・chiwa_i3dm・chiwa_i3dg を 作る
  python -I iris3d_mock.py clean <モデルのフォルダ（models）>          … 写しを 消す
  python -I iris3d_mock.py calib <作業フォルダ> <撮った絵のフォルダ>   … 置き場所を 合わせて、今の瞳を 重ね直した 絵と エンジンの 絵を 比べる
  python -I iris3d_mock.py make  <作業フォルダ> <撮った絵のフォルダ> <出力フォルダ>   … 止めた絵と 動画を 作る

撮った絵のフォルダには、regress.py shoot で 撮った <写しの名前>/<姿勢>.png を 置く（cur = 今の chiwa・n・m・g）。
"""
import json
import os
import shutil
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import iris3d_tex as TX   # noqa: E402

S = 1200                                   # 撮る 大きさ（正方形）
VIEWS = {                                  # 姿勢の 名前: (zoom, cx, cy)
    "both": (3.0, 1500, 790),              # 両目の 拡大
    "one": (6.0, 1332, 785),               # 画面左の目（7 倍ほど）
    "face": (0.96, 1309, 928),             # ふだんの 映し方（チワの view）
}
POSE = "yaw=0&hair=1&sim=4"
MCOL = np.array([255, 0, 255], np.float32)  # 1 色の 瞳（その 1）
GCOL = np.array([0, 255, 0], np.float32)    # 1 色の 瞳（その 2）
EYES = (("瞳ベースR", "白目R"), ("瞳ベースL", "白目L"))
GX, GY0 = 20.0, 13.0 * 0.15                # 目線 1 で 横 20 画素・基準の 目線 0.15 で 縦 1.95 画素（js/avatar.js:1495）

# 候補: (番号, 名前, 地・光の 組（a = 中の白は 地 / b = 中の白も 光）, 瞳孔の遅れ kIn, 光の先行 kHl)。None = 今（分けない）
CANDS = [
    (1, "今", None, 0, 0),
    (2, "弱（瞳孔 1 割遅れ・光 1.5 割先）", "a", 0.10, 0.15),
    (3, "中（動画に近い。1.5 割・2.5 割）", "a", 0.15, 0.25),
    (4, "強（3 割・4.5 割）", "a", 0.30, 0.45),
    (5, "中・丸も瞳孔と一緒（i の形を保つ）", "a", 0.15, -0.15),
    (6, "中・瞳孔の中の白も光として動かす", "b", 0.15, 0.25),
]


# ---------------------------------------------------------------- 写しの モデル
def prep(mdir):
    src = os.path.join(mdir, "chiwa")
    m = json.load(open(os.path.join(src, "model.json"), encoding="utf-8"))
    by = {L["name"]: L for L in m["layers"]}
    for suf, col in (("n", None), ("m", MCOL), ("g", GCOL)):
        dst = os.path.join(mdir, "chiwa_i3d" + suf)
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        mm = json.load(open(os.path.join(dst, "model.json"), encoding="utf-8"))
        for iris_nm, white_nm in EYES:
            L = next(x for x in mm["layers"] if x["name"] == iris_nm)
            wl = by[white_nm]
            if col is None:
                img = np.zeros((L["h"], L["w"], 4), np.uint8)
            else:
                # 白目を すっかり 覆う 大きさに 広げる（瞳が 動いても 白目の 全部で 重なり方が 分かる）
                L["x"], L["y"], L["w"], L["h"] = wl["x"] - 30, wl["y"] - 30, wl["w"] + 60, wl["h"] + 60
                img = np.zeros((L["h"], L["w"], 4), np.uint8)
                img[..., :3] = col.astype(np.uint8)
                img[..., 3] = 255
            Image.fromarray(img, "RGBA").save(os.path.join(dst, "parts", L["src"]))
        json.dump(mm, open(os.path.join(dst, "model.json"), "w", encoding="utf-8"), ensure_ascii=False)
        hs, hd = os.path.join(mdir, "..", "hands", "chiwa"), os.path.join(mdir, "..", "hands", "chiwa_i3d" + suf)
        if os.path.isdir(hs):   # 手のギミックの 絵（無いと 読み込みに 失敗する）
            if os.path.exists(hd):
                shutil.rmtree(hd)
            shutil.copytree(hs, hd)
        print("作った:", dst)


def clean(mdir):
    for suf in "nmg":
        for d in (os.path.join(mdir, "chiwa_i3d" + suf), os.path.join(mdir, "..", "hands", "chiwa_i3d" + suf)):
            if os.path.exists(d):
                shutil.rmtree(d)
                print("消した:", os.path.normpath(d))


def poses():
    return ";".join("%s=%s&zoom=%g&cx=%g&cy=%g" % (k, POSE, z, cx, cy) for k, (z, cx, cy) in VIEWS.items())


# ---------------------------------------------------------------- 重ね方
def load_f(p):
    return np.asarray(Image.open(p).convert("RGB")).astype(np.float32)


class Stage:
    """1 つの 映し方の、白目の 見える所（K）と、上に 重なる物を 除いた 下地（X）"""

    def __init__(self, shots, view):
        self.view = view
        self.B = load_f(os.path.join(shots, "n", view + ".png"))
        Rm = load_f(os.path.join(shots, "m", view + ".png"))
        Rg = load_f(os.path.join(shots, "g", view + ".png"))
        self.cur = load_f(os.path.join(shots, "cur", view + ".png"))
        d = Rm - Rg
        K = (d[..., 0] / 255 - d[..., 1] / 255 + d[..., 2] / 255) / 3
        self.K = np.clip(K, 0, 1)[..., None]
        self.X = self.B + self.K * MCOL - Rm        # = (1 − 上の物)・白目の見える割合・下地
        z, cx, cy = VIEWS[view]
        self.k = S * z / 2120.0                      # エンジンの 映し方: 半分の高さ = 1060 ÷ zoom（js/avatar.js の VIEW）
        self.cx, self.cy = cx, cy
        self.off = np.zeros(2)                       # 置き場所の 補正（モデルの 画素。calib で 決める）

    def compose(self, texs):
        """texs = [(乗算済み RGBA のテクスチャ（モデルの 1 画素 = 1 テクセル）, (x, y)= テクスチャの 左上の モデル座標), …]"""
        out = self.B.copy()
        H, W = out.shape[:2]
        if not hasattr(self, "roi"):     # 白目の まわりだけ 計算する（速さ）
            m_ = cv2.dilate((self.K[..., 0] > 0.001).astype(np.uint8), np.ones((9, 9), np.uint8))
            ys_, xs_ = np.nonzero(m_)
            self.roi = (ys_.min(), ys_.max() + 1, xs_.min(), xs_.max() + 1)
        r0, r1, c0, c1 = self.roi
        ys, xs = np.mgrid[r0:r1, c0:c1].astype(np.float32)
        mx = (xs + 0.5 - W / 2) / self.k + self.cx - self.off[0]
        my = (ys + 0.5 - H / 2) / self.k + self.cy - self.off[1]
        for tex, (x0, y0) in texs:
            P = sample(tex, mx - x0 - 0.5, my - y0 - 0.5, self.k)
            a = P[..., 3:4] / 255
            out[r0:r1, c0:c1] += self.K[r0:r1, c0:c1] * P[..., :3] - a * self.X[r0:r1, c0:c1]
        return np.clip(out, 0, 255)


def sample(tex, u, v, k):
    """テクスチャを 画面の 画素で 読む（なめらか）。縮めて 映すときは、ミップマップ（2 倍ずつ 縮めた 絵）の 間を とる（エンジンと 同じ）"""
    def rm(t, uu, vv):
        return cv2.remap(t, uu.astype(np.float32), vv.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if k >= 1:
        return rm(tex, u, v)
    lod = np.log2(1 / k)
    l0 = int(np.floor(lod)); fr = lod - l0
    levels = [tex]
    for _ in range(l0 + 1):
        t = levels[-1]
        h2, w2 = max(1, t.shape[0] // 2), max(1, t.shape[1] // 2)
        levels.append(cv2.resize(t[:h2 * 2, :w2 * 2], (w2, h2), interpolation=cv2.INTER_AREA))
    def at(l):
        s = 2 ** l
        return rm(levels[l], (u + 0.5) / s - 0.5, (v + 0.5) / s - 0.5)
    return at(l0) * (1 - fr) + at(l0 + 1) * fr


# ---------------------------------------------------------------- 瞳の 絵（候補ごと）
class Iris:
    def __init__(self, work, mdir):
        self.fit = json.load(open(os.path.join(work, "_iris3d", "tex_fit.json"), encoding="utf-8"))
        info = json.load(open(os.path.join(work, "_iris3d", "split.json"), encoding="utf-8"))
        x0, x1, y0, y1 = self.fit["crop"]
        self.crop = (x0, x1, y0, y1)
        ld = lambda n: TX.premult(TX.load_rgba(os.path.join(work, n), TX.ALPHA_FULL)[y0:y1, x0:x1])
        self.orig = ld("30_iris_base.png")
        self.lay = {"a": (ld(os.path.join("_iris3d", "base_a.png")), ld(os.path.join("_iris3d", "hl_a.png"))),
                    "b": (ld(os.path.join("_iris3d", "base_b.png")), ld(os.path.join("_iris3d", "hl_b.png")))}
        ir = info["iris"]
        self.c = (ir["cx"] - x0, ir["cy"] - y0)
        self.r = (0.9 * ir["a"], 0.9 * ir["b"])     # フチの 内側（0.9R）
        cw = x1 - x0
        f = self.fit["瞳ベースR"]
        self.m2s = (f["nw"] / cw) * (TX.SMALL[0] / TX.CANVAS[0])   # 原画の 1 画素 = モデルの 何画素
        H, W = self.orig.shape[:2]
        self.grid = np.mgrid[0:H, 0:W].astype(np.float32)
        m = json.load(open(os.path.join(mdir, "chiwa", "model.json"), encoding="utf-8"))
        self.box = {L["name"]: (L["x"], L["y"]) for L in m["layers"] if L["name"] in ("瞳ベースR", "瞳ベースL")}

    def wfield(self, flip):
        yy, xx = self.grid
        cx = (self.orig.shape[1] - self.c[0]) if flip else self.c[0]
        e = np.sqrt(((xx - cx) / self.r[0]) ** 2 + ((yy - self.c[1]) / self.r[1]) ** 2)
        t = np.clip((e - 0.5) / 0.5, 0, 1)
        return 1 - t * t * (3 - 2 * t)              # 瞳孔の かたまり（0.5 の内）= 1・フチ（1）= 0

    def tex(self, cand, g, eye):
        """eye = '瞳ベースR'（画面左）か '瞳ベースL'。g = 目線（横）。テクスチャ（乗算済み）と 左上の 座標"""
        f = self.fit[eye]
        flip = f["flip"]
        fl = (lambda a: a[:, ::-1].copy()) if flip else (lambda a: a)
        _, _, kind, kin, khl = cand
        if kind is None:
            P = fl(self.orig)
        else:
            base, hl = (fl(x) for x in self.lay[kind])
            gpx = GX * g
            dpup = -kin * gpx / self.m2s            # 原画の 画素
            dhl = khl * gpx / self.m2s
            if abs(dpup) > 1e-6:
                w = self.wfield(flip)
                yy, xx = self.grid
                base = cv2.remap(base, xx - dpup * w, yy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            if abs(dhl) > 1e-6:
                Mt = np.float32([[1, 0, dhl], [0, 1, 0]])
                hl = cv2.warpAffine(hl, Mt, (hl.shape[1], hl.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            ah = hl[..., 3:4] / 255
            P = hl + (1 - ah) * base
        T = TX.to_model(P, f["nw"], f["nh"], f["px0"], f["py0"], tuple(f["box"]))
        T = np.floor(np.clip(T, 0, 255))           # 書き出しと 同じ 丸め（切り捨て）。α を 掛けた形で 持つ（エンジンも 読むときに 掛ける）
        return T, (f["box"][0], f["box"][1])


def eye_texs(iris, cand, g):
    out = []
    for nm, _ in EYES:
        T, (x0, y0) = iris.tex(cand, g, nm)
        out.append((T, (x0 + GX * g, y0 + GY0)))
    return out


# ---------------------------------------------------------------- 合わせる
def calib(work, shots, mdir):
    iris = Iris(work, mdir)
    res = {}
    for v in VIEWS:
        st = Stage(shots, v)
        texs = eye_texs(iris, CANDS[0], 0.0)
        # 瞳の 見えている所（今 − 瞳なし）で 比べる
        mask = (np.abs(st.cur - st.B).max(axis=2) > 6)
        # おおよその ずれ: 瞳の 見えている所の 重心（画面）を、今の 瞳だけを 重ねた 絵の 重心と 比べる
        mj = json.load(open(os.path.join(mdir, "chiwa", "model.json"), encoding="utf-8"))
        W_ = st.B.shape[1]
        cs = []
        for key in ("eyeR", "eyeL"):
            ix, iy = mj["curves"][key]["iris"]
            sx_, sy_ = (ix - st.cx) * st.k + W_ / 2, (iy + GY0 - st.cy) * st.k + W_ / 2
            if 0 <= sx_ < W_ and 0 <= sy_ < W_:
                cs.append((sx_, sy_))
        yy, xx = np.nonzero(mask)
        if v == "one":   # 画面左の目だけ
            sel = xx < W_ * 0.75
            yy, xx = yy[sel], xx[sel]
        ex_ = np.mean([c[0] for c in cs]); ey_ = np.mean([c[1] for c in cs])
        c_dx, c_dy = (xx.mean() - ex_) / st.k, (yy.mean() - ey_) / st.k
        print(v, "おおよその ずれ（モデルの画素）:", round(c_dx, 1), round(c_dy, 1))
        best = None
        for dy in np.arange(round(c_dy) - 8, round(c_dy) + 3.01, 1.0):   # 瞳の上は まつげに 隠れるので、重心は 下へ 片寄る
            for dx in np.arange(round(c_dx) - 3, round(c_dx) + 3.01, 1.0):
                st.off = np.array([dx, dy])
                o = st.compose(texs)
                e = np.abs(o - st.cur)[mask].mean()
                if best is None or e < best[0]:
                    best = (e, dx, dy)
        e, dx, dy = best
        for ddy in np.arange(-0.75, 0.76, 0.25):
            for ddx in np.arange(-0.75, 0.76, 0.25):
                st.off = np.array([dx + ddx, dy + ddy])
                o = st.compose(texs)
                ee = np.abs(o - st.cur)[mask].mean()
                if ee < best[0]:
                    best = (ee, dx + ddx, dy + ddy)
        e, dx, dy = best
        st.off = np.array([dx, dy])
        o = st.compose(texs)
        d = np.abs(o - st.cur).max(axis=2)
        res[v] = dict(off=[float(dx), float(dy)], mean_err_iris=float(e), max_diff=float(d.max()),
                      p99=float(np.percentile(d[mask], 99)), over3=int((d > 3).sum()), iris_px=int(mask.sum()))
        print(v, res[v])
    json.dump(res, open(os.path.join(shots, "calib.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- 絵を 作る
FONT = None


def font(sz):
    for p in (r"C:\Windows\Fonts\meiryob.ttc", r"C:\Windows\Fonts\meiryo.ttc", r"C:\Windows\Fonts\YuGothB.ttc", r"C:\Windows\Fonts\msgothic.ttc"):
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def label(img, text, sz=26):
    im = Image.fromarray(img.astype(np.uint8))
    d = ImageDraw.Draw(im)
    f = font(sz)
    tw = d.textlength(text, font=f)
    d.rectangle([0, 0, tw + 16, sz + 12], fill=(20, 20, 20))
    d.text((8, 4), text, fill=(255, 255, 255), font=f)
    return np.asarray(im)


def crop_of(st, x0, y0, x1, y1):
    """モデルの 座標の 範囲を、その 映し方の 画面の 画素で 切り出す 範囲に"""
    W = st.B.shape[1]
    sx = lambda x: int(round((x + st.off[0] - st.cx) * st.k + W / 2))
    sy = lambda y: int(round((y + st.off[1] - st.cy) * st.k + W / 2))
    return sy(y0), sy(y1), sx(x0), sx(x1)


def split_sheet(iris, path):
    """分けた絵の 確かめ（モデルの 瞳の絵と 同じ 格子・7 倍）: 今 / 地 / 光 / 重ね直し（a = 中の白は 地・b = 中の白も 光）"""
    f = iris.fit["瞳ベースR"]
    to = lambda P: TX.to_model(P, f["nw"], f["nh"], f["px0"], f["py0"], tuple(f["box"]))
    def show(T, bg=(128, 128, 128)):
        a = T[..., 3:4] / 255
        o = T[..., :3] + (1 - a) * np.array(bg, np.float32)
        return np.kron(np.clip(o, 0, 255), np.ones((7, 7, 1)))
    cells = [label(show(to(iris.orig)), "今の 瞳（L052 と 同じ）", 22)]
    for kind in "ab":
        base, hl = iris.lay[kind]
        ah = hl[..., 3:4] / 255
        nm = "中の白は 地" if kind == "a" else "中の白も 光"
        cells += [label(show(to(base)), "地（%s）" % nm, 22), label(show(to(hl), (60, 60, 60)), "光（%s・暗い灰色の上）" % nm, 22),
                  label(show(to(hl + (1 - ah) * base)), "重ね直し（%s）" % nm, 22)]
    r1 = np.concatenate(cells[:4], axis=1)
    r2 = np.concatenate([np.full_like(cells[0], 255)] + cells[4:], axis=1)
    Image.fromarray(np.concatenate([r1, r2], axis=0).astype(np.uint8)).save(path)


def make(work, shots, outd, mdir):
    os.makedirs(outd, exist_ok=True)
    cal = json.load(open(os.path.join(shots, "calib.json"), encoding="utf-8"))
    iris = Iris(work, mdir)
    split_sheet(iris, os.path.join(outd, "i3d_split_x7.png"))
    stg = {v: Stage(shots, v) for v in VIEWS}
    for v, s in stg.items():
        s.off = np.array(cal[v]["off"])
    frames = {}

    # 1) 止めた絵: 画面左の目（7 倍ほど）× 候補 × 目線（少し右・右いっぱい・左いっぱい）
    st = stg["one"]
    y0, y1, x0, x1 = crop_of(st, 1170, 672, 1434, 872)
    gz = [(0.5, "目線 少し右（0.5）"), (1.0, "目線 右いっぱい（1）"), (-1.0, "目線 左いっぱい（−1）")]
    rows = []
    for c in CANDS:
        cells = []
        for g, gl in gz:
            o = st.compose(eye_texs(iris, c, g))[y0:y1, x0:x1]
            cells.append(label(o, "%d %s ／ %s" % (c[0], c[1], gl), 22))
        rows.append(np.concatenate(cells, axis=1))
    sheet = np.concatenate(rows, axis=0)
    Image.fromarray(sheet.astype(np.uint8)).save(os.path.join(outd, "i3d_keyframes_eye.png"))

    # 2) 止めた絵: ふだんの 映し方（顔）× 今・中・強・丸も一緒 × 右いっぱい・左いっぱい
    st = stg["face"]
    y0, y1, x0, x1 = crop_of(st, 1060, 560, 1960, 1060)
    rows = []
    for ci in (0, 2, 3, 4):
        c = CANDS[ci]
        cells = []
        for g, gl in ((1.0, "右いっぱい"), (-1.0, "左いっぱい")):
            o = st.compose(eye_texs(iris, c, g))[y0:y1, x0:x1]
            o = cv2.resize(o, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)   # 画素の 粒が 見えるよう 2 倍（ぼかさない）
            cells.append(label(o, "%d %s ／ %s（ふだんの大きさ × 2）" % (c[0], c[1].split("（")[0], gl), 22))
        rows.append(np.concatenate(cells, axis=1))
    Image.fromarray(np.concatenate(rows, axis=0).astype(np.uint8)).save(os.path.join(outd, "i3d_keyframes_face.png"))

    # 3) 動画: 両目の 拡大 × 6 候補。目線を 右 → 左 → 正面 → 会話くらいの 小さな動き
    st = stg["both"]
    y0, y1, x0, x1 = crop_of(st, 1165, 660, 1850, 880)
    keys = [(0.0, 0), (0.5, 0), (0.75, 1), (1.6, 1), (1.95, -1), (2.8, -1), (3.05, 0), (3.6, 0),
            (3.75, 0.3), (4.2, 0.3), (4.35, -0.25), (4.8, -0.25), (4.95, 0.15), (5.4, 0.15), (5.55, 0), (6.2, 0)]
    fps = 30
    n = int(keys[-1][0] * fps)
    fdir = os.path.join(outd, "_frames")
    os.makedirs(fdir, exist_ok=True)
    for f in os.listdir(fdir):
        os.remove(os.path.join(fdir, f))
    for i in range(n):
        t = i / fps
        for j in range(len(keys) - 1):
            if keys[j][0] <= t <= keys[j + 1][0]:
                u = (t - keys[j][0]) / max(keys[j + 1][0] - keys[j][0], 1e-6)
                u = u * u * (3 - 2 * u)
                g = keys[j][1] + (keys[j + 1][1] - keys[j][1]) * u
                break
        cells = []
        for c in CANDS:
            o = st.compose(eye_texs(iris, c, g))[y0:y1, x0:x1]
            o = cv2.resize(o, (o.shape[1] * 3 // 4, o.shape[0] * 3 // 4), interpolation=cv2.INTER_AREA)
            cells.append(label(o, "%d %s" % (c[0], c[1]), 20))
        rw = [np.concatenate(cells[k:k + 2], axis=1) for k in (0, 2, 4)]
        fr = np.concatenate(rw, axis=0)
        fr = label(fr, "目線 %+.2f   （時刻 %.1f 秒）" % (g, t), 24) if False else fr
        im = Image.fromarray(fr.astype(np.uint8))
        d = ImageDraw.Draw(im)
        txt = "目線 %+.2f" % g
        ft = font(26)
        tw = d.textlength(txt, font=ft)
        d.rectangle([im.width - tw - 20, 0, im.width, 40], fill=(20, 20, 20))
        d.text((im.width - tw - 10, 5), txt, fill=(255, 230, 120), font=ft)
        if im.width % 2 or im.height % 2:
            im = im.crop((0, 0, im.width - im.width % 2, im.height - im.height % 2))
        im.save(os.path.join(fdir, "f%04d.png" % i))
    mp4 = os.path.join(outd, "i3d_keyframes_motion.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", os.path.join(fdir, "f%04d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", mp4], check=True)
    print("書いた:", os.path.join(outd, "i3d_keyframes_eye.png"), os.path.join(outd, "i3d_keyframes_face.png"), mp4)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "prep":
        prep(sys.argv[2])
    elif cmd == "clean":
        clean(sys.argv[2])
    elif cmd == "poses":
        print(poses())
    elif cmd == "calib":
        calib(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "make":
        make(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
