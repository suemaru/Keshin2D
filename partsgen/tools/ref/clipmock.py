# -*- coding: utf-8 -*-
"""演技「ひょこっ＋動画」（実験 50）の 仮の動画を作る（本物の動画が 届く前に、差し込む仕組みと 流れを 見るため）。画像生成は 使わない。

  python clipmock.py <出力フォルダ> [--size 1080] [--fps 30]

作る物（<出力フォルダ>/）:
  test_alpha.webm … 背景が 透明（VP9 の 透過・音は Opus）
  test_green.mp4  … 緑一色の 背景（H.264・音は AAC。ビューアが 緑を 抜く 確かめ用）
中身（3.6 秒）: 何もいない → 丸い影（目が 2 つ）が 左から 走り込む → 大きく 跳ねる → 右へ 走って 向きを 変え、左へ → 小さく 跳ねて 下へ 飛び込む → 何もいない。
効果音: 走る足音・跳ねる「ぴょん」・着地・飛び込む「ひゅーん」。ffmpeg が 要る。
"""
import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--size", type=int, default=1080)
ap.add_argument("--fps", type=int, default=30)
o = ap.parse_args()
S, FPS, DUR = o.size, o.fps, 3.6
K = S / 1080.0                       # 1080 の 絵で 決めた 値を、大きさに 合わせる
FLOOR, R = 900 * K, 118 * K          # 床の 高さ・丸い影の 半径
os.makedirs(o.out, exist_ok=True)


def ss(a, b, v):
    t = min(max((v - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def pose(t):
    """その瞬間の 丸い影: (見えるか, x, 足元の y, 横の倍率, 縦の倍率, 向き)。"""
    if t < 0.3 or t >= 3.25:
        return (False, 0, 0, 1, 1, 1)
    if t < 1.3:                       # 走り込む（小さく はずむ）
        x = -1.4 * R + (560 * K + 1.4 * R) * ss(0.3, 1.3, t) ** 0.8
        hop = abs(math.sin(math.pi * 2.6 * (t - 0.3)))
        return (True, x, FLOOR - 34 * K * hop, 1 + 0.05 * (1 - hop), 1 - 0.05 * (1 - hop), 1)
    if t < 1.9:                       # 大きく 跳ねる（上がる・落ちる 間だけ 縦に 伸びる・着地で つぶれる）
        u = (t - 1.3) / 0.6
        x = 560 * K + 140 * K * u
        y = FLOOR - 430 * K * 4 * u * (1 - u)
        sp = abs(1 - 2 * u)
        st = 1 + 0.22 * sp * (1 - ss(0.85, 1.0, u))
        sq = 1 + 0.25 * ss(0.9, 1.0, u)
        return (True, x, y, sq / st ** 0.5, st / sq, 1)
    if t < 2.7:                       # 右へ 走って 向きを 変え、左へ
        if t < 2.2:
            x, d = 700 * K + 180 * K * ss(1.9, 2.2, t), 1
        else:
            x, d = 880 * K - 500 * K * ss(2.2, 2.7, t), -1
        hop = abs(math.sin(math.pi * 3.2 * (t - 1.9)))
        land = 1 - ss(1.9, 2.05, t)   # 着地の つぶれが 戻る
        return (True, x, FLOOR - 28 * K * hop, 1 + 0.25 * land, 1 - 0.2 * land, d)
    u = (t - 2.7) / 0.55               # 小さく 跳ねて、下へ 飛び込む
    x = 380 * K - 50 * K * u
    y = FLOOR - 160 * K * math.sin(math.pi * min(u / 0.45, 1)) if u < 0.45 else FLOOR + (S + 3 * R - FLOOR) * ((u - 0.45) / 0.55) ** 1.6
    st = 1 + 0.35 * ss(0.4, 0.7, u)
    return (True, x, y, 1 / st ** 0.5, st, -1)


try:
    FONT = ImageFont.truetype("C:/Windows/Fonts/meiryo.ttc", int(64 * K))
except OSError:
    FONT = ImageFont.load_default()


def frame(t):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    vis, x, y, sx, sy, d = pose(t)
    if not vis:
        return im
    dr = ImageDraw.Draw(im)
    lift = max(0.0, (FLOOR - y) / (430 * K))
    sw = R * 1.1 * (1 - 0.5 * lift)       # 床の 影（高く 跳ぶと 小さく・薄く）
    if y < S + R:
        dr.ellipse([x - sw, FLOOR - 0.18 * sw, x + sw, FLOOR + 0.18 * sw], fill=(20, 10, 40, int(70 * (1 - 0.6 * lift))))
    w, h = R * sx, R * sy
    cy = y - h                             # 丸の まん中（足元から 半径ぶん 上）
    dr.ellipse([x - w - 6 * K, cy - h - 6 * K, x + w + 6 * K, cy + h + 6 * K], fill=(40, 28, 60, 255))   # ふち
    dr.ellipse([x - w, cy - h, x + w, cy + h], fill=(112, 86, 160, 255))
    for ex in (-0.32, 0.32):               # 目（向いている方へ 寄る）
        px, py = x + (ex + 0.22 * d) * w, cy - 0.18 * h
        dr.ellipse([px - 0.17 * w, py - 0.22 * h, px + 0.17 * w, py + 0.22 * h], fill=(255, 255, 255, 255))
        dr.ellipse([px + 0.06 * d * w - 0.08 * w, py - 0.1 * h, px + 0.06 * d * w + 0.08 * w, py + 0.1 * h], fill=(30, 20, 40, 255))
    dr.text((x, cy + 0.42 * h), "仮", font=FONT, fill=(255, 255, 255, 230), anchor="mm")
    return im


def tone(f0, f1, dur, amp, sr=48000, kind="sine"):
    n = int(dur * sr)
    tt = np.arange(n) / sr
    f = f0 + (f1 - f0) * tt / dur
    ph = 2 * np.pi * np.cumsum(f) / sr
    w = np.sin(ph) if kind == "sine" else np.sign(np.sin(ph)) * 0.6
    env = np.minimum(1, tt / 0.005) * np.exp(-tt / (dur * 0.45))
    return amp * w * env


def audio(path, sr=48000):
    a = np.zeros(int(DUR * sr))
    def put(t, s):
        i = int(t * sr)
        a[i:i + len(s)] += s[: max(0, len(a) - i)]
    steps = [0.3 + k / 2.6 for k in range(3)] + [1.9 + k / 3.2 for k in range(1, 3)]
    for t in steps:                         # 足音
        put(t, tone(220, 140, 0.05, 0.25))
    put(1.3, tone(400, 1300, 0.22, 0.45))   # ぴょん
    put(1.9, tone(160, 70, 0.12, 0.6))      # 着地
    put(2.95, tone(1400, 200, 0.45, 0.4))   # ひゅーん
    pcm = (np.clip(a, -1, 1) * 32000).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())


tmp = tempfile.mkdtemp(prefix="clipmock_")
try:
    n = int(round(DUR * FPS))
    for i in range(n):
        im = frame(i / FPS)
        im.save(os.path.join(tmp, "a%04d.png" % i))
        g = Image.new("RGBA", (S, S), (0, 255, 0, 255))
        g.alpha_composite(im)
        g.convert("RGB").save(os.path.join(tmp, "g%04d.png" % i))
    wav = os.path.join(tmp, "a.wav")
    audio(wav)
    run = lambda args: subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + args, check=True)
    run(["-framerate", str(FPS), "-i", os.path.join(tmp, "a%04d.png"), "-i", wav, "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p",
         "-crf", "32", "-b:v", "0", "-auto-alt-ref", "0", "-c:a", "libopus", "-b:a", "96k", "-shortest", os.path.join(o.out, "test_alpha.webm")])
    run(["-framerate", str(FPS), "-i", os.path.join(tmp, "g%04d.png"), "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-crf", "20", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", os.path.join(o.out, "test_green.mp4")])
    for f in ("test_alpha.webm", "test_green.mp4"):
        print("作った: %s（%.0f KB）" % (os.path.join(o.out, f), os.path.getsize(os.path.join(o.out, f)) / 1024))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
