# -*- coding: utf-8 -*-
"""録画（livecap.mjs の出力フォルダ）を 切って つないで、ダイジェストの動画に する。区間ごとに 速さを 変えられる（タメは ゆっくり・ツメは 速く）。

  使い方: digest.py <編集の表.json> <出力.mp4>
  編集の表: { "fps": 60, "dir": "録画フォルダの 親", "clips": [ ["録画の名前", 始まりの秒, 終わりの秒, 速さ], … ] }
    秒は、その録画の 録りはじめからの秒（frames.json の times）。速さ 1 = そのまま・0.5 = 半分の速さ・1.2 = 少し 速く。
    速さを [はじめ, おわり] と 書くと、その区間の中で なだらかに 変える。区間の つなぎ目は、そのまま 切り替える（カット）
  録画は、1 秒 60 コマで 録っておく（node livecap.mjs … --fps 60）。ゆっくりに しても、コマが 足りる
"""
import sys, os, json, shutil, subprocess
import numpy as np, cv2
sys.stdout.reconfigure(encoding="utf-8")
conf = json.load(open(sys.argv[1], encoding="utf-8"))
out = sys.argv[2]
fps = conf.get("fps", 60)
base = conf["dir"]
recs = {}
def rec(name):
    if name not in recs:
        d = os.path.join(base, name)
        times = np.array(json.load(open(os.path.join(d, "frames.json"), encoding="utf-8"))["times"], np.float64)
        recs[name] = (d, times)
    return recs[name]
def frame(name, t):
    d, times = rec(name)
    i = int(np.clip(np.searchsorted(times, t), 0, len(times) - 1))
    if i > 0 and abs(times[i - 1] - t) < abs(times[i] - t):
        i -= 1
    return cv2.imdecode(np.fromfile(os.path.join(d, "f%05d.jpg" % i), np.uint8), cv2.IMREAD_COLOR)

raw = os.path.splitext(out)[0] + "_raw.mp4"
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
vw, n, log = None, 0, []
for c in conf["clips"]:
    name, t0, t1, sp = c[0], float(c[1]), float(c[2]), c[3] if len(c) > 3 else 1
    s0, s1 = (sp if isinstance(sp, list) else [sp, sp])
    t, k0 = t0, n
    while t < t1:
        im = frame(name, t)
        if vw is None:
            h, w = im.shape[:2]; w -= w % 2; h -= h % 2
            for cc in ("mp4v", "avc1"):
                vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*cc), fps, (w, h))
                if vw.isOpened():
                    break
        vw.write(im[:h, :w]); n += 1
        x = (t - t0) / max(1e-6, t1 - t0)
        t += (s0 + (s1 - s0) * x) / fps
    log.append("%-8s %5.2f〜%5.2f 秒  速さ %s  → %.2f 秒" % (name, t0, t1, sp, (n - k0) / fps))
vw.release()
ff = shutil.which("ffmpeg")
if ff:
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", raw, "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", out], check=True)
    os.remove(raw)
else:
    os.replace(raw, out)
print("\n".join(log))
print(out, "%dx%d" % (w, h), "%d コマ" % n, "%.1f 秒" % (n / fps), "%.1f MB" % (os.path.getsize(out) / 1e6))
