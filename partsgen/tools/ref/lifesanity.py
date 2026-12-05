# -*- coding: utf-8 -*-
"""録画の数値に、おかしな所が無いかを、機械的に調べる。

  python lifesanity.py <録画フォルダ（livecap.mjs --probe の出力）>

調べること: 計算の破綻（数として読めない値）・範囲の外・目が閉じたまま・目のちらつき・急な飛び・
笑った目の量が、絵の入れ替わる途中で止まっていないか・録画そのものの コマ飛び。

**これが全部 ok でも、見た目の合格ではない。** 「崩れていない・急な飛びが無い」が分かるだけで、
「揺れすぎていない」「自然に見える」は、分からない（揺れの回数は ringstat.py。最後は、コマを見て、人に動かして見てもらう）。
"""
import json
import os
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8")

# 表情そのものが、目を閉じる物（この間は、「目が閉じたまま」に数えない）
CLOSED_EXPR = ("笑顔", "閉じ目", "にしし", "ぎゅっ", "やったー")
# 値の範囲（lean・sq・eyePop・mouthPop・irisK は、1 = そのまま）
LIM = {"yaw": (-30, 30), "pitch": (-25, 25), "roll": (-45, 45), "eyeR": (0, 1.25), "eyeL": (0, 1.25), "skew": (-1, 1), "smile": (0, 1),
       "gx": (-1, 1), "gy": (-1, 1), "iris": (-1, 1), "tilt": (-1, 1), "lean": (0.94, 1.06),
       "sq": (0.90, 1.11), "eyePop": (0.93, 1.31), "mouthPop": (0.91, 1.39), "irisK": (0.44, 1.21)}
# 1/60 秒あたりの変化の、目安（これより大きいと、飛んで見える）
JUMP = (("yaw", 4.0), ("pitch", 4.0), ("roll", 4.0), ("skew", 0.35), ("lean", 0.012))


def spans(t, cond):
    """cond が続いた時間（秒）の一覧。"""
    out, a = [], None
    for i in range(len(t)):
        if cond[i] and a is None:
            a = t[i]
        if not cond[i] and a is not None:
            out.append(t[i] - a)
            a = None
    return out


def main():
    rows = [r for r in json.load(open(os.path.join(sys.argv[1], "probe.json"), encoding="utf-8")) if r[1] and r[1].get("life")]
    t = np.array([r[0] for r in rows])
    keys = [k for k, v in rows[0][1]["life"].items() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    L = {k: np.array([float(r[1]["life"].get(k) or 0) for r in rows]) for k in keys}
    ex = [r[1].get("expr") for r in rows]
    bad = 0

    def say(ok, msg):
        nonlocal bad
        print(("ok  " if ok else "NG  ") + msg)
        bad += 0 if ok else 1

    # 録画そのものの コマ飛び（PC が ひっかかった所）。あると、下の「急な飛び」が、動きのせいでなくても出る。録り直す
    dt = np.diff(t)
    hit = [(float(t[i]), float(dt[i])) for i in np.where(dt > 0.07)[0]]
    say(not hit, "録画の コマ飛びは、%s（数値の記録の間が 0.07 秒を超えた所。いちばん長い間は %.3f 秒）" % (
        "無し" if not hit else "、".join("%.1f 秒の所で %.2f 秒" % h for h in hit[:5]) + "。動きのせいではない。録り直す", dt.max()))
    say(all(np.isfinite(L[k]).all() for k in keys), "どの値も、数として読める（%d 個の値 × %d 回）" % (len(keys), len(t)))
    for k, (a, b) in LIM.items():
        if k in L:
            say(L[k].min() >= a - 1e-6 and L[k].max() <= b + 1e-6, "%s は %.2f〜%.2f の中（%.3f〜%.3f）" % (k, a, b, L[k].min(), L[k].max()))
    # 目が閉じたままの時間（表情で閉じている間は除く）
    eo = np.maximum(L["eyeR"], L["eyeL"])
    sp = spans(t, (eo < 0.2) & ~np.array([e in CLOSED_EXPR for e in ex]))
    say(not sp or max(sp) < 0.75, "両目が閉じたままの時間は、最長 %.2f 秒（%d 回。目を閉じて笑う 0.3〜0.55 秒を含む）" % (max(sp) if sp else 0, len(sp)))
    # ちらつき: 1 秒の窓の中で、目の開きが 0.5 をまたいだ回数
    cr = np.abs(np.diff((eo > 0.5).astype(int)))
    worst = max((cr[(t[1:] >= s) & (t[1:] < s + 1.0)].sum() for s in np.arange(t[0], t[-1] - 1, 0.25)), default=0)
    say(worst <= 6, "目の開け閉めが、1 秒のうちに、いちばん多い所で %d 回（ぱちぱちぱち で 6 回）" % worst)
    # 急な飛び
    for k, th in JUMP:
        d = np.abs(np.diff(L[k])) / np.maximum(dt * 60, 0.5)
        say(d.max() < th, "%s の、1/60 秒あたりの変化は、最大 %.3f（目安 %.3f より小さい）" % (k, d.max(), th))
    # 笑った目の量が、開いた目の絵と 細めた目の絵が入れ替わる途中で、止まっていないか
    sm = L["smile"]
    runs = spans(t, (sm > 0.42) & (sm < 0.58))
    say(not runs or max(runs) < 0.16, "笑った目の量が、絵の入れ替わる途中（0.42〜0.58）にある時間は、最長 %.2f 秒（%d 回）" % (max(runs) if runs else 0, len(runs)))
    print("おかしな所: %d 個" % bad)


if __name__ == "__main__":
    main()
