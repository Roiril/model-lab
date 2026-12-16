# -*- coding: utf-8 -*-
"""uHand が駒の上のほうをつまむ形（uhand_geister_shot の v10）を、アプリの手に移すための JSON に書き出す。

アプリでは駒が実物より大きい（高さ 80mm。手は実物の約 1.1 倍）。手の大きさに直した駒に両方の指先が接するように、
v10 から親指と人差し指の開きだけを動かす。読むのは table-duo-vr の TableDuoShootFigure。

blender --background --python tools/tableduo_figs/export_pinch_pose.py -- --out PATH [--hand 1.1] [--piece 80]
"""
import itertools
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ML, "tools", "uhand_geister_shot"))

import bpy
import numpy as np

import scene as SC  # kin.py の場所もここで通る
import kin

argv = sys.argv[sys.argv.index("--") + 1:]
opt = dict(zip(argv[::2], argv[1::2]))
HAND, PIECE = float(opt.get("--hand", "1.1")), float(opt.get("--piece", "80"))
V10 = dict(index=0.94, little=-0.15, tprox=14, ttip=65, ipip=10, idip=60, lift=10, pitch=-10, roll=20)
TOUCH = ("thumb_tip", "index_tip")

S = SC.Scene()
for pb in S.arm.pose.bones:
    pb.matrix_basis.identity()
bpy.context.view_layer.update()
verts = {o.name[3:]: np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices]) * 1000 for o in S.uh}
k = PIECE / (S.ghost_h * 1000) / HAND          # 実物の駒を、手の座標で何倍にするか
prof = S.prof * 1000 * k
height = PIECE / HAND
R = SC.hand_rot(V10["pitch"], V10["roll"])


def shape(index, tprox, ttip, ipip):
    d = SC.fingers(index, 0.0, V10["little"])
    d["thumb"] = 1.0
    SC._INDEX_PIP["deg"], SC._INDEX_PIP["dip"] = ipip, V10["idip"]
    SC._THUMB["prox"], SC._THUMB["tip"] = tprox, ttip
    return kin.pose(d)


def placed(W, names):
    out = {}
    for n in names:
        M = np.array(W.get(n, kin.ident()), dtype=float)
        out[n] = (verts[n] @ M[:3, :3].T + M[:3, 3]) @ R.T
    return out


def gaps(v, c):
    g = {}
    for n, p in v.items():
        p = p[(p[:, 2] <= height) & (p[:, 2] >= 0)]
        if len(p):
            i = np.clip((p[:, 2] / k).astype(int), 0, len(prof) - 1)
            g[n] = float((np.hypot(p[:, 0] - c[0], p[:, 1] - c[1]) - prof[i]).min())
    return g


def solve(args, grip, names):
    """grip: 指先の一番低い所の高さ [mm]。"""
    W = shape(*args)
    v = placed(W, names)
    dz = grip - min(v[n][:, 2].min() for n in TOUCH)
    for p in v.values():
        p[:, 2] += dz
    c0 = np.mean([v[n][np.argmin(v[n][:, 2])][:2] for n in TOUCH], axis=0)

    def cost(c):
        g = gaps(v, c)
        return sum(g.get(n, 50.0) ** 2 for n in TOUCH) + 10 * sum(min(0.0, x) ** 2 for x in g.values())

    best = min((SC.nm2(cost, c0 + 10 * np.array([math.cos(a), math.sin(a)]), 4.0, 60)
                for a in np.linspace(0, 2 * math.pi, 4, endpoint=False)), key=lambda r: r[1])
    return best[1], best[0], dz, W, v


near = ("thumb_tip", "thumb_prox", "index_tip", "index_mid", "index_prox", "middle_tip", "middle_mid")
full = [n for n in verts]
found = []
grip = height * 0.50
for di, tp, tt, ip in itertools.product((0.94, 0.88, 0.82, 0.76, 0.70), (14, 8, 2, -4), (65, 55, 45), (10, 20)):
    try:
        e, c, dz, W, v = solve((di, tp, tt, ip), grip, near)
    except ValueError:
        continue
    far = abs(di - .94) * 60 + abs(tp - 14) + abs(tt - 65) * 0.5 + abs(ip - 10) * 0.5     # v10 からの離れ
    found.append((0.0 if e < 0.2 else e, far, e, (di, tp, tt, ip)))
found.sort(key=lambda r: r[:2])
for f in found[:5]:
    print("[pose] 候補", [round(x, 2) for x in f[:3]], f[3])
args = found[0][3]
e, c, dz, W, v = solve(args, grip, full)
print("[pose] 選んだ形", args, "隙間 " + ", ".join(f"{n} {x:+.2f}mm" for n, x in sorted(gaps(v, c).items(), key=lambda kv: kv[1])[:6]),
      f"手の最下点 {min(p[:, 2].min() for p in v.values()):.1f}mm（駒の高さ {height:.1f}mm）")
heads = {n: b[1] for n, b in kin.bones().items()}
names = list(heads)
place = np.eye(4)
place[:3, :3] = R
place[:3, 3] = (-c[0], -c[1], dz)
out = dict(bones=names, rest=[float(x) for n in names for x in heads[n]],
           mats=[float(x) for n in names for x in np.array(W.get(n, kin.ident()), dtype=float)[:3].ravel()],
           place=[float(x) for x in place[:3].ravel()])
with open(opt["--out"], "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f)
print("[pose]", opt["--out"])
