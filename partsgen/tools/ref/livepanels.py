# -*- coding: utf-8 -*-
"""livecap.mjs で録った録画を、横に並べた動画にする（強さの見比べ用。2〜4 個）。
  python livepanels.py <出力.mp4> <録画フォルダ=ラベル> <録画フォルダ=ラベル> … [--crop x0,y0,x1,y1] [--cell 480] [--fps 30]
                       [--audio 声.wav --audio-at 秒]
いったん大きめの MP4 を書いてから、ffmpeg があれば、H.264 で小さくし直す。
--audio: 声のファイルを 動画に重ねる（実験 33。livecap.mjs --audio で 録った 口パクの 見比べ用）。--audio-at = 声のファイルの頭が、録画の 何秒か
（指定しなければ、前と同じ 音なしの 動画）。
"""
import argparse, json, os, shutil, subprocess, sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("items", nargs="+")
ap.add_argument("--crop", default="0.08,0.0,0.92,0.84"); ap.add_argument("--cell", type=int, default=480); ap.add_argument("--fps", type=int, default=30)
ap.add_argument("--t0", type=float, default=0.0); ap.add_argument("--t1", type=float, default=1e9)
ap.add_argument("--audio", default=""); ap.add_argument("--audio-at", type=float, default=0.0)
o = ap.parse_args()
crop = [float(v) for v in o.crop.split(",")]


def load(d):
    j = json.load(open(os.path.join(d, "frames.json"), encoding="utf-8"))
    times = j["times"] if isinstance(j, dict) else j
    files = sorted(f for f in os.listdir(d) if f.startswith("f") and f.endswith(".jpg"))
    n = min(len(times), len(files))
    return np.array(times[:n]), [os.path.join(d, f) for f in files[:n]]


def frame_at(times, files, t):
    i = min(max(int(np.searchsorted(times, t)), 0), len(files) - 1)
    im = Image.open(files[i]).convert("RGB")
    w, h = im.size
    im = im.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
    return im.resize((o.cell, round(o.cell * im.size[1] / im.size[0])), Image.LANCZOS)


recs = []
for it in o.items:
    d, _, lab = it.partition("=")
    t, f = load(d)
    recs.append((t, f, lab or os.path.basename(d)))
T = min(min(r[0][-1] for r in recs), o.t1)
try:
    font = ImageFont.truetype("meiryob.ttc", 24)
except Exception:
    font = ImageFont.load_default()
H = frame_at(recs[0][0], recs[0][1], 0).size[1]
GAP = 6
W = o.cell * len(recs) + GAP * (len(recs) - 1)
W2, H2 = W - W % 2, H - H % 2
raw = os.path.splitext(o.out)[0] + "_raw.mp4"
os.makedirs(os.path.dirname(os.path.abspath(o.out)), exist_ok=True)
vw = None
for cc in ("mp4v", "avc1"):
    vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*cc), o.fps, (W2, H2))
    if vw.isOpened():
        break
n = 0
for k in range(int(o.t0 * o.fps), int(T * o.fps)):
    t = k / o.fps
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(canvas)
    for i, (ts, fs, lab) in enumerate(recs):
        x = i * (o.cell + GAP)
        canvas.paste(frame_at(ts, fs, t), (x, 0))
        tw = d.textlength(lab, font=font)
        d.rounded_rectangle([x + 10, 10, x + tw + 30, 48], 8, fill=(20, 20, 26))
        d.text((x + 20, 14), lab, fill=(255, 255, 255), font=font)
    vw.write(cv2.cvtColor(np.asarray(canvas.crop((0, 0, W2, H2))), cv2.COLOR_RGB2BGR)); n += 1
vw.release()
ff = shutil.which("ffmpeg")
if ff:
    if o.audio:   # 声を 重ねる: 動画の 0 秒 = 録画の t0 秒。声の頭は 録画の audio-at 秒
        off = o.audio_at - int(o.t0 * o.fps) / o.fps
        # 頭の 無音は、音そのものに 入れる（-itsoffset で ずらすと、動画を つないだときに 無音が 落ちて ずれる）
        af = ("adelay=%d:all=1" % round(off * 1000)) if off >= 0 else ("atrim=start=%.3f,asetpts=PTS-STARTPTS" % -off)
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", raw, "-i", o.audio, "-map", "0:v", "-map", "1:a", "-af", af + ",apad", "-c:v", "libx264", "-preset", "slow", "-crf", "25", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "160k", "-t", "%.3f" % (n / o.fps), "-movflags", "+faststart", o.out], check=True)
    else:
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", raw, "-c:v", "libx264", "-preset", "slow", "-crf", "25", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", o.out], check=True)
    os.remove(raw)
else:
    os.replace(raw, o.out)
print(o.out, "%dx%d" % (W2, H2), "%d コマ" % n, "%.1f 秒" % (n / o.fps), "%.1f MB" % (os.path.getsize(o.out) / 1e6))
