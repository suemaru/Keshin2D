# チビのクラゲちゃんの 演技の顔（仰天・激怒・大泣き）の 口の絵を そろえる（画像生成は 使わない）。
#   口の 差し替え 3 枚は、クラゲちゃんの 絵を、チビの 口の 位置と 大きさに 合わせて 写す。
#   怒った瞳・うるんだ瞳・涙の玉は、道具で 描く（下の「走らせる順」）。
# 使い方: python acts_make.py <クラゲちゃんの作業フォルダ> <チビの作業フォルダ>
# 走らせる順:
#   python partsgen/tools/ref/gekido_iris.py <チビの作業フォルダ>
#   python partsgen/tools/ref/naki_simple.py <チビの作業フォルダ> chibi_kurage
#   python partsgen/chars/chibi_kurage/acts_make.py <クラゲちゃんの作業フォルダ> <チビの作業フォルダ>
#   python partsgen/tools/pipeline.py model chibi_kurage
import sys, json
import numpy as np, cv2
sys.stdout.reconfigure(encoding="utf-8")
SRC, DST = sys.argv[1], sys.argv[2]
def imread(p): return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
def imwrite(p, im): cv2.imencode(".png", im)[1].tofile(p)
# 口のまん中: クラゲちゃん（1501, 1003）→ チビ（1502, 1023）。大きさは MK 倍（まん中を 中心に）
C0, C1 = (1501.0, 1003.0), (1502.0, 1023.0)
MKS = {"仰天": 0.62, "激怒": 0.95, "大泣き": 0.88}
for a in sys.argv[3:]:                      # 試すとき: 仰天=0.8 のように 書く
    k, v = a.split("="); MKS[k] = float(v)
for nm, MK in MKS.items():
    im = imread("%s/80_mouth_%s.png" % (SRC, nm)); at = json.load(open("%s/80_mouth_%s.json" % (SRC, nm)))
    if MK != 1.0: im = cv2.resize(im, None, fx=MK, fy=MK, interpolation=cv2.INTER_LANCZOS4)
    x = C1[0] + (at["x"] - C0[0]) * MK; y = C1[1] + (at["y"] - C0[1]) * MK
    imwrite("%s/80_mouth_%s.png" % (DST, nm), im); json.dump({"x": int(round(x)), "y": int(round(y))}, open("%s/80_mouth_%s.json" % (DST, nm), "w"))
    print(nm, im.shape[1], im.shape[0], int(round(x)), int(round(y)))
