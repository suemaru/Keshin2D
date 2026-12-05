# -*- coding: utf-8 -*-
"""eyekey_tone.py <work folder>

Tone down the vivid red in the cut-out eye keys (key/eye_*.png) to the base picture's colour.
The eye sheets (61, 63, 65) were drawn with redder lower lashes / eye corners than 00_base
(sheet: about RGB 230,60,70. base: dark red-brown, about 135,52,58). At 7x zoom the model showed
bright red hairs around the eyes. The crease line is handled by char.json key_eye_crease_tint.

Run once after keyshape.py and before pipeline.py model. The originals are kept in key/_orig_tone/
(the script always reads from there, so running it twice gives the same result).
"""
import sys, os, glob, shutil
import numpy as np
from PIL import Image

work = sys.argv[1]
kd = os.path.join(work, 'key')
bk = os.path.join(kd, '_orig_tone')
os.makedirs(bk, exist_ok=True)
TARGET = np.array([135.0, 52.0, 58.0])
n_all = 0
for f in sorted(glob.glob(os.path.join(kd, 'eye_*.png'))):
    name = os.path.basename(f)
    if name in ('eye_crease.png',) or name.startswith('eye_white'):
        continue
    o = os.path.join(bk, name)
    if not os.path.isfile(o):
        shutil.copy2(f, o)
    im = np.array(Image.open(o).convert('RGBA')).astype(np.float32)
    c = im[..., :3]
    w = np.clip((c[..., 0] - c[..., 2] - 70.0) / 60.0, 0, 1) * np.clip((c[..., 0] - 150.0) / 50.0, 0, 1)
    n = int(((w > 0.5) & (im[..., 3] > 127)).sum())
    n_all += n
    im[..., :3] = c * (1 - w[..., None]) + TARGET * w[..., None]
    Image.fromarray(np.clip(im, 0, 255).astype(np.uint8), 'RGBA').save(f)
    print('%-22s %6d px' % (name, n))
print('total', n_all)
