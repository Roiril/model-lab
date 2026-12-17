# -*- coding: utf-8 -*-
"""uHand が親指と人差し指の腹で駒をはさみ、ほかの 3 本を開いた形を、アプリの手に移すための JSON に書き出す。

駒を卓から持ち上げて見る場面用。関節の角度と、手に対する駒の位置と傾きを一緒に解く。求める形は次のとおり。
  - 両方の指先の腹が、駒の同じ高さで、軸をはさんで反対側に当たる
  - どちらの指先も、駒に沿って足元の側を向く
  - 指の曲げは、実機の連動（指 1 本にサーボ 1 つ）からなるべく離れない。銀の板もほとんど伸び縮みさせない
駒の軸を上に立てた座標で書き出す。傾けて持ち上げるのは table-duo-vr の TableDuoShootFigure（-tdvFigLift / -tdvFigTilt）。

blender --background --python tools/tableduo_figs/export_lift_pose.py -- --out PATH
    [--hand 1.129] [--piece 80] [--grip 0.64] [--fan 中指,薬指,小指] [--starts 24]
    [--init 解けた値 10 個]   前に出た「関節」の行。付けると探さずに、そこから詰めるだけにする
"""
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
HAND, PIECE = float(opt.get("--hand", "1.129")), float(opt.get("--piece", "80"))
GRIP = float(opt.get("--grip", "0.64"))
FAN = [float(x) for x in opt.get("--fan", "0.22,0.04,-0.12").split(",")]
rng = np.random.default_rng(1)

S = SC.Scene()
for pb in S.arm.pose.bones:
    pb.matrix_basis.identity()
bpy.context.view_layer.update()
verts = {o.name[3:]: np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices]) * 1000 for o in S.uh}
k = PIECE / (S.ghost_h * 1000) / HAND          # 実物の駒を、手の座標で何倍にするか
prof = S.prof * 1000 * k
height = PIECE / HAND
heads = {n: (np.array(b[1]), np.array(b[2])) for n, b in kin.bones().items()}
unit = lambda v: v / np.linalg.norm(v)
TIPS = ("thumb_tip", "index_tip")


def pad(name, bend):
    """寸法図の姿勢での指先の向き、腹の向き、腹の真ん中。bend は指を曲げる回転の軸。"""
    d = unit(heads[name][1] - heads[name][0])
    n = unit(np.cross(bend, d))
    v = verts[name]
    along = v @ d
    v = v[(along > along.max() - 12) & (along < along.max() - 3)]
    return d, n, v[np.argsort(v @ n)[-12:]].mean(axis=0)


PADS = {"thumb_tip": pad("thumb_tip", np.array(kin.thumb_frame()[2])), "index_tip": pad("index_tip", np.array([1.0, 0, 0]))}
near = {n: verts[n][::3] for n in ("thumb_prox", "index_mid", "index_prox", "index_link", "middle_tip", "middle_mid", "hand")}


def joints(q):
    index, ipip, idip, tprox, dtip = q[:5]
    d = dict(zip(("index", "middle", "ring", "little"), [index] + FAN))
    d["thumb"] = 1.0
    SC._INDEX_PIP["deg"], SC._INDEX_PIP["dip"] = ipip, idip
    SC._THUMB["prox"], SC._THUMB["tip"] = tprox, 0.87 * tprox + dtip     # 0.87 は実機の連動の比
    return {n: np.array(m, dtype=float) for n, m in kin.pose(d).items()}


def move(M, p):
    return p @ M[:3, :3].T + M[:3, 3]


def frame(W, q):
    """駒の足元と軸。指先の腹どうしの真ん中と、指先の向きから決めて、q[5:] だけずらす。"""
    p = {n: move(W[n], PADS[n][2]) for n in TIPS}
    d = {n: W[n][:3, :3] @ PADS[n][0] for n in TIPS}
    across = unit(p["index_tip"] - p["thumb_tip"])
    up = -(d["thumb_tip"] + d["index_tip"])
    up = unit(up - across * (up @ across))
    side = np.cross(up, across)
    up = unit(up + across * q[8] + side * q[9])
    mid = (p["thumb_tip"] + p["index_tip"]) / 2 + across * q[5] + side * q[6]
    return mid - up * (height * GRIP + q[7]), up, p, d


def gap(p, foot, up):
    """駒の表面からの距離 [mm]。負なら中に入っている。"""
    r = p - foot
    h = r @ up
    rad = np.linalg.norm(r - np.outer(h, up), axis=1)
    top = prof[int(len(prof) * 0.7)]
    side = rad - prof[np.clip((h / k).astype(int), 0, len(prof) - 1)]
    dome = np.hypot(rad, h - (height - top)) - top
    return np.where(h > height - top, dome, np.where(h < 0, np.hypot(np.maximum(side, 0), h), side))


def cost(q, parts=None):
    out = 0.0
    for v, (lo, hi) in zip(q[:5], ((0, 1), (0, 25), (0, 45), (0, 46), (-12, 30))):
        out += 1e4 * (max(0, lo - v) / (hi - lo)) ** 2 + 1e4 * (max(0, v - hi) / (hi - lo)) ** 2
    try:
        W = joints(np.clip(q[:5], (0, 0, 0, 0, -12), (1, 25, 45, 46, 30)))
    except ValueError:
        return out + 1e5
    foot, up, p, d = frame(W, q)
    at = {}
    for n in TIPS:
        g = gap(move(W[n], verts[n]), foot, up).min()
        c = gap(p[n][None], foot, up)[0]
        along = float(-d[n] @ up)
        at[n] = r = p[n] - foot - up * ((p[n] - foot) @ up)
        out += 30 * g ** 2 + 2 * c ** 2 + 150 * max(0.0, 0.85 - along) ** 2 + 0.3 * ((p[n] - foot) @ up - height * GRIP) ** 2
        if parts is not None:
            parts[n] = f"すき間 {g:+.2f} 腹 {c:+.2f} 駒の軸との角 {math.degrees(math.acos(min(1, along))):.0f}°"
    facing = float(unit(at["thumb_tip"]) @ unit(at["index_tip"]))
    out += 40 * (facing + 1)
    for n, v in near.items():
        g = gap(move(W[n], v), foot, up).min()
        out += 5 * min(0.0, g - 1.5) ** 2
        if parts is not None and g < 8:
            parts[n] = f"{g:+.1f}"
    out += 0.01 * q[1] ** 2 + 0.003 * q[2] ** 2 + 0.01 * q[4] ** 2 + 0.2 * (q[5] ** 2 + q[6] ** 2) + 5 * (q[8] ** 2 + q[9] ** 2)
    if parts is not None:
        parts["向かい合い"] = f"{math.degrees(math.acos(max(-1, facing))):.0f}°"
        parts["手の向きと駒の軸"] = f"{math.degrees(math.acos(up[2])):.0f}°"
    return out


def descend(f, x, step, rounds):
    """Nelder-Mead。"""
    xs = [x] + [x + step * np.eye(len(x))[i] for i in range(len(x))]
    fs = [f(v) for v in xs]
    for _ in range(rounds):
        o = np.argsort(fs)
        xs, fs = [xs[i] for i in o], [fs[i] for i in o]
        c = np.mean(xs[:-1], axis=0)
        r = c + (c - xs[-1])
        fr = f(r)
        if fr < fs[0]:
            e = c + 2 * (c - xs[-1])
            fe = f(e)
            xs[-1], fs[-1] = (e, fe) if fe < fr else (r, fr)
        elif fr < fs[-2]:
            xs[-1], fs[-1] = r, fr
        else:
            t = c + 0.5 * ((r if fr < fs[-1] else xs[-1]) - c)
            ft = f(t)
            if ft < min(fr, fs[-1]):
                xs[-1], fs[-1] = t, ft
            else:
                xs = [xs[0]] + [xs[0] + 0.5 * (v - xs[0]) for v in xs[1:]]
                fs = [fs[0]] + [f(v) for v in xs[1:]]
    i = int(np.argmin(fs))
    return xs[i], fs[i]


step = np.array([0.08, 4, 6, 5, 5, 2, 2, 2, 0.1, 0.1])
lo, hi = np.array([0.4, 0, 0, 0, -8]), np.array([1.0, 15, 35, 46, 20])
init = [np.array([float(x) for x in opt["--init"].split(",")])] if "--init" in opt else None
first = [(q, cost(q)) for q in init] if init else [descend(cost, np.concatenate([lo + (hi - lo) * rng.random(5), np.zeros(5)]), step, 250) for _ in range(int(opt.get("--starts", "24")))]
first.sort(key=lambda r: r[1])
q, e = first[0]
for _ in range(4):
    q, e = descend(cost, q, step * 0.4, 300)
print("[pose] 上位", [round(float(r[1]), 1) for r in first[:6]], "→", round(e, 2))
parts = {}
cost(q, parts)
print("[pose] 関節", np.round(q, 2).tolist())
for n, t in parts.items():
    print("[pose]  ", n, t)

W = joints(q)
foot, up, pads, _ = frame(W, q)
forward = unit(np.array([0, 0, 1.0]) - up * up[2])      # 手首から指先への向き。駒の座標の +x に置く
R = np.array([forward, np.cross(up, forward), up])
place = np.column_stack([R, -R @ foot])
names = list(heads)
out = dict(bones=names, rest=[float(x) for n in names for x in heads[n][0]],
           mats=[float(x) for n in names for x in W.get(n, np.eye(4))[:3].ravel()],
           place=[float(x) for x in place.ravel()],
           pads=[float(x) for n in TIPS for x in R @ (pads[n] - foot)])       # 駒に当たる腹の位置。駒はこの 2 点を結ぶ軸で回せる
with open(opt["--out"], "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f)
print("[pose]", opt["--out"])
