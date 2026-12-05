# -*- coding: utf-8 -*-
"""チビの目のキーの絵の、目尻の側を整える（実験 54）。keyshape.py eye を 2 枚のシートとも走らせた「あと」に走らせる。

  python eyekey_fix.py <チビの作業フォルダ> [前の色の幅で切り出した key フォルダの控え]

  2 つめ（あれば）: 下まつげの絵の元にする絵。色の幅を広げて切り出すと（--lash-rb 140 --lash-lum 150）、下まつげのとげの芯が、帯の側に取られて、
  とげが中抜けになる（閉じた目の絵では、下まつげに黒い点が出る）。前の色の幅（--lash-rb 90 --lash-lum 125）で切り出した key フォルダを、
  作業フォルダの key_src_rb90 に取ってあり、それを渡す（下まつげの絵と、閉じた目の絵の、帯より下を、そこから取る）。

やること（key/ の絵だけを書き換える。線 T・B・L は変えない）:
  チビの絵は、まつげの帯が、目尻から下へ回って、下まぶたの線までつながっている（黒 → 赤茶）。この「目尻から下へ回る線」が、
  まつげの帯の絵（開きに合わせて縦に伸び縮みする）に入っていると、半目で、白目のふちから離れて、まっすぐ縦に切れた黒いかたまりに見えた。
  目尻の線の絵（eye_corner。開きが 9 割を切ると消える）に入っていると、半目で、線が消えて、白目とのあいだに肌色のすき間が出た。
  → 目尻の側で、帯の下のふち（B）より下にある所を、ぜんぶ、下まつげの絵（eye_under。いつも描く・下まぶたについていく）へ移す。
     ほかのコマ（半目・にらみ・ジト目 …）の帯の絵からは、同じ所を消す（eye_under が、どの形のときも、その線を受け持つ）。
     eye_corner は、空にする。
  エンジンの側は、model.json の keyEyeUnderPin（char.json に書く）で、eye_under の、開きの線が無い列（目尻の外）を、
  目全体の開き具合で、縦に縮める（半目で、線が、帯の下から、なめらかに短くなる。閉じると、畳まれて消える）。

走らせるのは、切り出し直した直後に 1 回だけ（2 回走らせると、移した絵が、もう一度重なる）。作り・順・やり直し方は NOTES.md の実験 54。
"""
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image

ZONE = 40      # 目尻の側と見なす幅（キーの絵の画素。開きの線が始まる列 xa から、目頭の側へ）
PAD = 2        # 帯の下のふち B から、これより下を移す
RAMP = 6       # 移した絵の上の端は、境目より、この高さだけ上から、透明 → 不透明に立ち上げる（帯の絵と重ねて、つなぎ目に、すき間を作らない。
               # 絵のいちばん上の行が不透明だと、エンジンが、その行を上へ引き伸ばして、黒い板が出る）。帯の絵は、境目で、きっぱり切る
OPEN_PIC = ("open", "o70", "o50", "o20", "wide")   # エンジンが、開いた目の絵を変形して描く形（js/keyshape.js の pic）
SPECK_OUT = 60   # 目尻（xa）より、これ以上外から始まる切れ端は、消す
SPECK_MIN = 100  # これより小さい切れ端は、消す（画素）
HOLE_K = 7       # 下まつげの絵の、これより幅の狭い穴・切れ込みは、埋める（画素）
CLOSED_UP = 6    # 閉じた目の絵は、帯の下のふちの、この高さ上から下を、前の切り出しに合わせる（目頭の側 2 割は、新しい切り出しのまま）
CLOSED = ("closed", "smileClosed", "shut")   # 閉じた目（B = L）。触らない


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    wd = sys.argv[1]
    kd = os.path.join(wd, "key")
    j = json.load(open(os.path.join(kd, "eye.json"), encoding="utf-8"))
    xa = int(j["xr"][0])
    src = sys.argv[2] if len(sys.argv) > 2 else None                # 前の色の幅で切り出した key フォルダの控え
    usrc = os.path.join(src or kd, "eye_under.png")
    under = np.array(Image.open(usrc).convert("RGBA")).astype(np.float32)
    corner = np.array(Image.open(os.path.join(kd, "eye_corner.png")).convert("RGBA")).astype(np.float32)
    H, W = under.shape[:2]
    xs = np.arange(W)
    zone = xs < xa + ZONE
    yy = np.arange(H)[:, None]

    def over(dst, src):
        """src を dst の上に重ねる（ふつうの重ね方）"""
        a = src[:, :, 3:4] / 255.0
        b = dst[:, :, 3:4] / 255.0
        oa = a + b * (1 - a)
        rgb = np.where(oa > 0, (src[:, :, :3] * a + dst[:, :, :3] * b * (1 - a)) / np.maximum(oa, 1e-6), 0)
        return np.concatenate([rgb, oa * 255.0], axis=2)

    # 目頭の少し上に、離れて残る赤い点（前の色の幅で切り出した絵の、切れ端）を消す
    Bo = np.array(j["keys"]["open"]["B"], np.float32)
    Box = Bo[np.clip(xs - xa, 0, len(Bo) - 1)]
    speck = (xs[None, :] > xa + 0.85 * len(Bo)) & (yy < Box[None, :])
    under[speck] = 0

    def specks(im, nm):
        """帯の絵の、離れた切れ端を消す: 目尻より外にある物（すぐ横の、顔の輪郭線を拾った物。笑顔で、目尻から左下へ細い線が出た）と、ごく小さい物"""
        a = (im[:, :, 3] > 24).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(a, connectivity=8)
        if n <= 2:
            return 0
        big = 1 + int(np.argmax(st[1:, 4]))
        drop = [i for i in range(1, n) if i != big and (st[i, 0] < xa - SPECK_OUT or st[i, 4] < SPECK_MIN)]
        if drop:
            im[np.isin(lab, drop)] = 0
        return len(drop)

    moved = 0
    for nm, k in j["keys"].items():
        p = os.path.join(kd, "eye_%s.png" % nm)
        if not os.path.exists(p):
            continue
        im = np.array(Image.open(p).convert("RGBA")).astype(np.float32)
        nd = specks(im, nm)
        if nm in CLOSED or k.get("closed"):
            # 閉じた目: 帯の下のふちより下は、前の色の幅で切り出した絵に合わせる（広い色の幅は、下まつげの芯を、黒い点として拾う）
            op = os.path.join(src, "eye_%s.png" % nm) if src else None
            if op and os.path.exists(op):
                old = np.array(Image.open(op).convert("RGBA")).astype(np.float32)
                Bc = np.array(k["B"], np.float32)[np.clip(xs - xa, 0, len(k["B"]) - 1)]
                low = (yy > Bc[None, :] - CLOSED_UP) & (xs[None, :] >= xa) & (xs[None, :] < xa + len(k["B"]) * 0.8)
                nd += int((low & (im[:, :, 3] != old[:, :, 3])).sum() > 0)
                im[low] = old[low]
            if nd:
                Image.fromarray(im.clip(0, 255).astype(np.uint8), "RGBA").save(p)
                print("%-12s 離れた切れ端 %d 個を消した" % (nm, nd))
            continue
        B = np.array(k["B"], np.float32)
        Bx = B[np.clip(xs - xa, 0, len(B) - 1)]                      # 列ごとの、帯の下のふち（xa より外は、端の値）
        y0 = Bx[None, :] + PAD
        m = (yy > y0) & zone[None, :] & (im[:, :, 3] > 0)
        if nm not in OPEN_PIC:
            m &= xs[None, :] >= xa                                    # 自分の絵で描く形は、目尻の外（はねの下側）を、自分の絵に残す
        if not m.any():
            continue
        if nm == "open":
            yb = Bx[None, :]                                          # 帯の下のふちで、不透明になりきる（帯の絵は、エンジンが、ふちより下を畳むことがある）
            piece = im * ((yy > yb - RAMP) & zone[None, :] & (im[:, :, 3] > 0))[:, :, None]
            t = np.clip((yy - (yb - RAMP)) / RAMP, 0, 1)
            piece[:, :, 3] *= t * t                                   # 上の端は、透明から立ち上げる
            under = over(under, piece)                                # 開いた目のぶんだけ、下まつげの絵へ移す
            moved = int(m.sum())
        cut = m                                                       # 帯の絵は、境目で切る
        im[cut] = 0
        specks(im, nm)                                                # 切ったあとに残る、小さな切れ端も消す
        Image.fromarray(im.clip(0, 255).astype(np.uint8), "RGBA").save(p)
        print("%-12s 目尻の下へ回る所 %d 画素を、帯の絵から外した" % (nm, int(cut.sum())))
    # 目尻の線の絵（消える絵）の、目尻の側も、下まつげの絵へ（下に敷く）。残りは、空にする（目頭の側の、離れた赤い点も、ここで消える）
    cz = corner * zone[None, :, None]
    if cz[:, :, 3].max() > 0:
        under = over(cz, under)
    # 移した絵と、目尻の線の絵の、つなぎ目に残る小さな穴（白目・肌が透ける点）を、まわりの色で埋める
    u8 = under.clip(0, 255).astype(np.uint8)
    solid = (u8[:, :, 3] >= 128).astype(np.uint8)
    closed = cv2.morphologyEx(solid, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (HOLE_K, HOLE_K)))
    fill = (closed > 0) & (solid == 0) & zone[None, :] & (yy > Box[None, :] + PAD)   # 切れ込み・穴（幅が HOLE_K より狭い物）
    if fill.any():
        rgb = cv2.inpaint(np.ascontiguousarray(u8[:, :, :3]), (u8[:, :, 3] < 128).astype(np.uint8) * 255, 3, cv2.INPAINT_TELEA)
        u8[fill, :3] = rgb[fill]
        u8[fill, 3] = 255
        print("下まつげの絵の小さな穴 %d 画素を埋めた" % int(fill.sum()))
    under = u8.astype(np.float32)
    Image.fromarray(u8, "RGBA").save(os.path.join(kd, "eye_under.png"))
    Image.fromarray(np.zeros_like(corner).astype(np.uint8), "RGBA").save(os.path.join(kd, "eye_corner.png"))
    print("eye_under.png に %d 画素を移した。eye_corner.png は空にした" % moved)


if __name__ == "__main__":
    main()
