# チビの 演技の顔（大泣き・仰天・激怒）の 絵を そろえる（画像生成は 使わない）。
#   口の 差し替え 3 枚と 涙の玉は、チワの 絵（太い線の 単純な形）を、チビの 口・目の 位置に 合わせて 写す。
#   怒った瞳（28_iris_angry.png）は、先に partsgen/tools/ref/gekido_iris.py <チビの作業フォルダ> で 描く。
# 使い方: python acts_make.py <チワの作業フォルダ> <チビの作業フォルダ>
import sys, json, io
import numpy as np, cv2
sys.stdout.reconfigure(encoding="utf-8")
SRC, DST = sys.argv[1], sys.argv[2]
def imread(p): return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
def imwrite(p, im): cv2.imencode(".png", im)[1].tofile(p)
# 口: まん中を、チワの 口のまん中（1503, 1000）から チビの 口のまん中（1507, 1016）へ。大きさは MK 倍（まん中を 中心に）
C0, C1 = (1503.0, 1000.0), (1507.0, 1016.0)
# 仰天の口は、チワの 大きさの ままだと、チビの あごを はみ出して 首まで 掛かる（あごが 平らで、口から あごまでが 短い）
for nm, MK in (("仰天", 0.74), ("激怒", 1.1), ("大泣き", 0.9)):
    im = imread("%s/80_mouth_%s.png" % (SRC, nm)); at = json.load(open("%s/80_mouth_%s.json" % (SRC, nm)))
    if MK != 1.0: im = cv2.resize(im, None, fx=MK, fy=MK, interpolation=cv2.INTER_LANCZOS4)
    x = C1[0] + (at["x"] - C0[0]) * MK; y = C1[1] + (at["y"] - C0[1]) * MK
    imwrite("%s/80_mouth_%s.png" % (DST, nm), im); json.dump({"x": int(round(x)), "y": int(round(y))}, open("%s/80_mouth_%s.json" % (DST, nm), "w"))
    print(nm, im.shape[1], im.shape[0], int(round(x)), int(round(y)))
# 涙の玉: チワの 目（白目の 下の端 y 860・外の端 x 1184）から チビの 目（下の端 920・外の端 1139）へ。左右は 顔の まん中（1500）から 外へ TX 倍・全体を TK 倍
im = imread(SRC + "/80_over_涙玉.png"); at = json.load(open(SRC + "/80_over_涙玉.json"))
TK, TX, DY = 1.25, 1.12, 52
h, w = im.shape[:2]
big = cv2.resize(im, None, fx=TK * TX, fy=TK, interpolation=cv2.INTER_LANCZOS4)
cx, cy = at["x"] + w / 2.0, at["y"] + h / 2.0
x = 1500 + (cx - 1500) - big.shape[1] / 2.0; y = cy + DY - big.shape[0] / 2.0
imwrite(DST + "/80_over_涙玉.png", big); json.dump({"x": int(round(x)), "y": int(round(y))}, open(DST + "/80_over_涙玉.json", "w"))
print("涙玉", big.shape[1], big.shape[0], int(round(x)), int(round(y)))
