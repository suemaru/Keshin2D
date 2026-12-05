# -*- coding: utf-8 -*-
"""「生きている感」の動きを、数字とグラフで見る。

  node partsgen/tools/ref/livecap.mjs chiwa <録画フォルダ> <台本> --q "hair=1&talkdemo=1&life=1" --probe
  ../.venv/Scripts/python.exe -I partsgen/tools/ref/lifestat.py <録画フォルダ> [出力.png]

probe.json（1 秒に約 60 回の、実際に描いた 頭の向き・目の開き・口の横曲げ・声の大きさ）を読んで、
- うなずき（顔の上下の、下への振れ）の回数と大きさ、かしげの範囲
- 目の開きの範囲と、開いている間（まばたきを除く）のばらつき、左右の差、まばたきの回数
- 口の横曲げの範囲と、向きが変わった回数
を出し、時間の流れのグラフを書く。
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw

sys.stdout.reconfigure(encoding="utf-8")
if len(sys.argv) < 2:
    sys.exit(__doc__)
d = sys.argv[1]
rows = [r for r in json.load(open(os.path.join(d, "probe.json"), encoding="utf-8")) if r[1] and r[1].get("life")]
if not rows:
    sys.exit("probe.json に、生きている感の値がありません（--probe を付けて録る）")
t = np.array([r[0] for r in rows])
L = {k: np.array([float(r[1]["life"].get(k) or 0) for r in rows]) for k in ("yaw", "pitch", "roll", "eyeR", "eyeL", "skew", "smile", "brow", "env", "vol", "by", "gx", "gy", "iris", "tilt", "breath", "browR", "browL", "flat")}
T = t[-1] - t[0]
print("記録 %d 個  %.1f 秒  生きている感: %s" % (len(t), T, "入" if rows[len(rows) // 2][1]["life"].get("on") else "切"))


def dips(v, thr, sign=-1):
    """v が、まわりより thr 以上、下（sign=-1）へ振れた回数と、その大きさ"""
    out, base, peak, inside = [], v[0], 0.0, False
    sm = np.convolve(v, np.ones(45) / 45, mode="same")     # ゆっくりした流れ（約 0.75 秒の平均）
    x = sign * (v - sm)
    for i in range(len(x)):
        if x[i] > thr:
            inside = True; peak = max(peak, x[i])
        elif inside and x[i] < thr * 0.4:
            out.append(peak); inside = False; peak = 0.0
    return out


nod = dips(L["pitch"], 0.8)
print("頭の上下: 範囲 %+.1f〜%+.1f  うなずき %d 回（%.2f 回/秒）  大きさ 中央値 %.1f・最大 %.1f" % (L["pitch"].min(), L["pitch"].max(), len(nod), len(nod) / T, np.median(nod) if nod else 0, max(nod) if nod else 0))
print("体の上下: 範囲 %+.1f〜%+.1f（＋が上）" % (L["by"].min(), L["by"].max()))
print("かしげ: 範囲 %+.1f〜%+.1f   左右: 範囲 %+.1f〜%+.1f" % (L["roll"].min(), L["roll"].max(), L["yaw"].min(), L["yaw"].max()))
eo = (L["eyeR"] + L["eyeL"]) / 2
op = eo > 0.6                                     # 開いている間（まばたきを除く）
bl = int(np.sum((eo[1:] < 0.3) & (eo[:-1] >= 0.3)))
# まばたきの種類: 目の開きが 0.66 を下回ってから、戻るまでを 1 回と数える（細めた目は 0.7 より上なので、入らない）。底が 0.3 より上なら「途中まで」。0.45 秒より長く閉じていたら「長い」
# （笑って閉じた目・表情で閉じた目も、長い方に入る）。前のまばたきから 0.5 秒以内なら「続けて」
ev, inside, t_in, lo = [], False, 0.0, 1.0
for i in range(len(eo)):
    if not inside and eo[i] < 0.66:
        inside, t_in, lo = True, t[i], eo[i]
    elif inside:
        lo = min(lo, eo[i])
        if eo[i] >= 0.66:
            ev.append((t_in, t[i], lo)); inside = False
half = sum(1 for a, b, m in ev if m >= 0.3 and b - a < 0.45)
longs = sum(1 for a, b, m in ev if b - a >= 0.45)
full = sum(1 for a, b, m in ev if m < 0.3 and b - a < 0.45)
chain = sum(1 for i in range(1, len(ev)) if ev[i][0] - ev[i - 1][1] < 0.5 and ev[i][1] - ev[i][0] < 0.45 and ev[i - 1][1] - ev[i - 1][0] < 0.45)
gaps = [ev[i][0] - ev[i - 1][1] for i in range(1, len(ev))]
print("まばたき: %d 回 = ぱち %d・途中まで %d・長い %d   続けて来たもの %d 回   間隔 %.1f〜%.1f 秒（中央値 %.1f）"
      % (len(ev), full, half, longs, chain, min(gaps) if gaps else 0, max(gaps) if gaps else 0, float(np.median(gaps)) if gaps else 0))
print("目の開き（開いている間）: 範囲 %.2f〜%.2f  平均 %.2f  標準偏差 %.3f   まばたき %d 回   左右の差 最大 %.3f" % (eo[op].min(), eo[op].max(), eo[op].mean(), eo[op].std(), bl, np.abs(L["eyeR"] - L["eyeL"])[op].max()))
sk = L["skew"]
flips = int(np.sum((np.sign(sk[1:]) != np.sign(sk[:-1])) & (np.abs(sk[1:]) > 0.05)))
print("口の横曲げ: 範囲 %+.2f〜%+.2f  絶対値の平均 %.2f  向きが変わった回数 %d" % (sk.min(), sk.max(), np.abs(sk).mean(), flips))
gz = np.hypot(np.gradient(L["gx"], t), np.gradient(L["gy"], t))
print("視線: 左右 %+.2f〜%+.2f  上下 %+.2f〜%+.2f   すばやく動いた回数（1 秒に 1.5 より速い） %d" % (L["gx"].min(), L["gx"].max(), L["gy"].min(), L["gy"].max(), int(np.sum((gz[1:] > 1.5) & (gz[:-1] <= 1.5)))))
br = L["breath"]
# 呼吸の山: ならした値の、前後 1 秒でいちばん高い所（深い息が混ざっても、ふつうの息を数え落とさないよう、高さの条件は ゆるく）
_sm = np.convolve(br, np.ones(9) / 9, mode="same"); _w = max(3, int(round(1.0 / max(np.median(np.diff(t)), 1e-3))))
pk = sum(1 for i in range(_w, len(_sm) - _w) if _sm[i] > 0.3 * _sm.max() and _sm[i] == _sm[i - _w:i + _w + 1].max()) if br.max() > 0 else 0
print("呼吸: 山 %d 個（%.1f 秒に 1 回）  深さ %.2f〜%.2f   瞳の大きさ %+.2f〜%+.2f   目の傾き %+.2f〜%+.2f   片眉 %.2f / %.2f   口の線のゆるみ 最大 %.2f"
      % (pk, T / max(pk, 1), np.percentile(br, 5), br.max(), L["iris"].min(), L["iris"].max(), L["tilt"].min(), L["tilt"].max(), L["browR"].max(), L["browL"].max(), L["flat"].max()))
print("声の大きさ: 最大 %.2f  話している割合 %.0f%%" % (L["env"].max(), 100 * np.mean(L["env"] > 0.1)))

if len(sys.argv) > 2:
    W, H, PAD = 1500, 118, 54
    tr = [("声の大きさ", [("env", (60, 60, 60))], 0, 1), ("頭の上下（うなずき = 下へ）", [("pitch", (200, 60, 40))], None, None), ("かしげ / 左右", [("roll", (40, 110, 200)), ("yaw", (150, 150, 150))], None, None),
          ("体の上下（跳ねる = 上へ）", [("by", (230, 120, 30))], None, None),
          ("目の開き（右 / 左）", [("eyeR", (20, 140, 70)), ("eyeL", (160, 200, 60))], 0, 1.25),
          ("視線（左右 / 上下。下が +）", [("gx", (30, 90, 200)), ("gy", (200, 90, 150))], -0.8, 0.8),
          ("瞳の大きさ / 目の傾き", [("iris", (200, 120, 0)), ("tilt", (90, 60, 160))], -0.5, 0.5),
          ("呼吸", [("breath", (60, 150, 170))], 0, None), ("口の横曲げ", [("skew", (170, 60, 170))], -1, 1), ("眉 / 笑い目 / 片眉", [("brow", (120, 90, 40)), ("smile", (230, 150, 40)), ("browR", (150, 150, 150)), ("browL", (90, 90, 90))], None, None)]
    img = Image.new("RGB", (W, PAD // 2 + H * len(tr)), (255, 255, 255))
    dr = ImageDraw.Draw(img)
    try:
        from PIL import ImageFont
        font = ImageFont.truetype("meiryo.ttc", 14)
    except Exception:
        font = None
    for i, (name, ks, lo, hi) in enumerate(tr):
        y0 = PAD // 2 + i * H
        vals = np.concatenate([L[k] for k, _ in ks])
        a = lo if lo is not None else min(vals.min(), -0.5); b = hi if hi is not None else max(vals.max(), 0.5)
        if b - a < 1e-6:
            b = a + 1
        dr.rectangle([PAD, y0 + 6, W - 8, y0 + H - 8], outline=(210, 210, 210))
        if a < 0 < b:
            yz = y0 + H - 8 - (0 - a) / (b - a) * (H - 14)
            dr.line([PAD, yz, W - 8, yz], fill=(225, 225, 225))
        for s in range(int(T) + 1):
            xs = PAD + (s / T) * (W - 8 - PAD)
            dr.line([xs, y0 + 6, xs, y0 + H - 8], fill=(238, 238, 238))
            if i == len(tr) - 1:
                dr.text((xs + 2, y0 + H - 22), "%d" % s, fill=(120, 120, 120), font=font)
        for k, col in ks:
            pts = [(PAD + (t[j] - t[0]) / T * (W - 8 - PAD), y0 + H - 8 - (L[k][j] - a) / (b - a) * (H - 14)) for j in range(len(t))]
            dr.line(pts, fill=col, width=2)
        dr.text((PAD + 6, y0 + 8), "%s   [%.2f 〜 %.2f]" % (name, a, b), fill=(40, 40, 40), font=font)
    os.makedirs(os.path.dirname(os.path.abspath(sys.argv[2])), exist_ok=True)
    img.save(sys.argv[2])
    print(sys.argv[2])
