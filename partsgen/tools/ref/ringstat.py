# -*- coding: utf-8 -*-
"""揺れの「回数」を数える（ゼリーのように、何度も揺れていないか）。

  python ringstat.py <録画フォルダ（livecap.mjs --probe の出力）> [--win 秒] [--all]

表情を切り替えたあとの決まった秒数（初期値 2.0 秒）について、頭・体・顔の形の値が、
「向きを変えた回数」（山と谷の数）を数える。目に見えない小さな揺れは、数えない（値ごとの しきい値）。

  目安: ぴょん（行って・戻る）は 2。タメ（先に逆へ）が付くと 3。「プルンと 1 回」は、ここまで。
        5 を超えたら、ゼリーのように見える。

--all を付けると、切り替えの無い録画（話している・黙っている）で、全体の 1 秒あたりの回数も出す。
"""
import json
import os
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8")

# 値の名前: (しきい値, 表示名, 何も無いときの値)
SIG = {
    "sq": (0.006, "頭の伸び縮み", 1.0),
    "by": (2.0, "体の上下", 0.0),
    "roll": (0.5, "かしげ", 0.0),
    "yaw": (0.5, "左右の向き", 0.0),
    "pitch": (0.7, "うなずき", 0.0),
    "eyePop": (0.02, "目の大きさ", 1.0),
    "mouthPop": (0.02, "口の大きさ", 1.0),
    # 肩の受け（tune.shoulder）: 肩の高さ = 体の上下 + 肩だけの ずれ（下の main で作る）。ずれ だけを数えると、体に遅れてついていく ふつうの動きも、行き来に数えてしまう
    "shLh": (2.0, "左の肩の高さ", 0.0),
    "shRh": (2.0, "右の肩の高さ", 0.0),
}


def turns(t, x, th):
    """向きを変えた所（山・谷）。th より小さい戻りは、向きを変えたと見なさない。"""
    out = []
    if len(x) < 3:
        return out
    d, ext, ie = 0, x[0], 0   # d: いま進んでいる向き（0 = まだ動いていない）
    for i in range(1, len(x)):
        if d == 0:
            if abs(x[i] - x[0]) > th:
                d, ext, ie = (1 if x[i] > x[0] else -1), x[i], i
        elif d * (x[i] - ext) > 0:
            ext, ie = x[i], i
        elif d * (ext - x[i]) > th:
            out.append((t[ie], ext))
            d, ext, ie = -d, x[i], i
    return out


def main():
    a = [v for v in sys.argv[1:] if not v.startswith("--")]
    win = 2.0
    if "--win" in sys.argv:
        win = float(sys.argv[sys.argv.index("--win") + 1])
        a = [v for v in a if v != sys.argv[sys.argv.index("--win") + 1]]
    rows = [r for r in json.load(open(os.path.join(a[0], "probe.json"), encoding="utf-8")) if r[1] and r[1].get("life")]
    t = np.array([r[0] for r in rows])
    val = {k: np.array([float(r[1]["life"].get(k, SIG[k][2]) or 0) for r in rows]) for k in SIG}
    for k, src in (("shLh", "shL"), ("shRh", "shR")):
        val[k] = val["by"] + np.array([float(r[1]["life"].get(src, 0) or 0) for r in rows])
    ex = [r[1].get("expr") for r in rows]
    print("録画 %.1f 秒・%d コマ" % (t[-1] - t[0], len(t)))
    worst = 0
    sw = [i for i in range(1, len(rows)) if ex[i] != ex[i - 1]]
    # 揺れ物（アホ毛・ピアス）: 振れ角（ラジアン）の、向きを変えた回数。--phys を付けたとき
    phys = {}
    if "--phys" in sys.argv:
        for q in (rows[0][2] or []):
            phys[q["id"]] = np.array([next((float(z.get("phi2", z.get("phi", 0))) for z in (r[2] or []) if z["id"] == q["id"]), 0.0) for r in rows])
    for n, i in enumerate(sw):
        t1 = min(t[i] + win, t[sw[n + 1]] if n + 1 < len(sw) else 1e9)
        m = (t >= t[i] - 0.02) & (t < t1)
        parts = []
        for k, (th, name, _) in SIG.items():
            c = len(turns(t[m], val[k][m], th))
            worst = max(worst, c)
            parts.append("%s %d%s" % (name, c, "!" if c > 4 else ""))
        for k, v in phys.items():
            parts.append("%s %d（振れ幅 %.0f°）" % (k, len(turns(t[m], v[m], 0.02)), np.degrees(v[m].max() - v[m].min())))
        print("%5.1f 秒 %-6s（%.1f 秒間）: %s" % (t[i], ex[i], t1 - t[i], "・".join(parts)))
    if sw:
        print("いちばん多い回数: %d（3 まで = プルンと 1 回。5 以上 = 何度も揺れている）" % worst)
    if "--all" in sys.argv or not sw:
        dur = max(t[-1] - t[0], 1e-6)
        print("全体（1 秒あたりの、向きを変えた回数）: " + "・".join(
            "%s %.2f" % (SIG[k][1], len(turns(t, val[k], SIG[k][0])) / dur) for k in SIG))


if __name__ == "__main__":
    main()
