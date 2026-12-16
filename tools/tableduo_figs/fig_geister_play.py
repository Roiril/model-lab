# -*- coding: utf-8 -*-
"""ガイスターの卓で、uHand が駒の上のほうをつまみ、向かいの人がそれを見ている 1 枚。明るい部屋で描く。

人・手の骨と姿勢の道具は models/deep-sea-adventure/render_teaser.py、駒の配置は tdf_common.py、
手の形は tools/uhand_geister_shot の v10（駒の上のほうをつまむ形）を使う。右手の模型を反転せずに置く。
人は -Y の席、手は +Y の席。カメラは +X の側に置くと、手の親指の側（駒をつまんでいる所）が見える。

blender --background --python tools/tableduo_figs/fig_geister_play.py -- --view side [--out PATH]
    [--size 2400x1350] [--samples N] [--cam x,y,z --look x,y,z --lens mm] [--cell 0.5,0.5] [--yaw 度]
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ML, "models", "deep-sea-adventure"), os.path.join(ML, "tools", "uhand_geister_shot")):
    sys.path.insert(0, p)

import bpy
import numpy as np
from mathutils import Matrix, Vector

if "--" not in sys.argv:
    sys.argv.append("--")
if "--seat" not in sys.argv:
    sys.argv += ["--seat", "0.50"]

import render_teaser as T  # 人と手を組む。海底探検の駒は下で消す
import tdf_common as C
import scene as SC         # 親指と人差し指の関節を別々に曲げる差し替えもここで入る
import anim_build as AB

S = T.S
arg, vec = C.arg, C.vec
sc = bpy.context.scene
TOP = C.TOP

# 構図。yaw は手を駒のまわりに回す角度（大きいほど、カメラへ指先が向いてつまむ所が見える）
VIEWS = {
    # 卓の横。人が左、手が右で向かい合う
    "side": dict(cam=(1.02, 0.00, 1.14), look=(0.0, -0.095, 0.945), lens=39, fstop=5.6, yaw=30),
    # 低く寄る。手と駒が大きく、左の奥に人の顔
    "close": dict(cam=(0.64, 0.31, 1.03), look=(-0.02, -0.085, 0.935), lens=32, fstop=4.0, yaw=40),
    # 手の席の斜め後ろから。手の向こうに、こちらを向いた人
    "diag": dict(cam=(0.72, 0.62, 1.24), look=(0.02, -0.12, 0.925), lens=40, fstop=5.6, yaw=45),
    # 人の肩越し。手がこちらへ伸びてくる
    "shoulder": dict(cam=(0.82, -0.52, 1.23), look=(-0.02, -0.035, 0.925), lens=32, fstop=5.6, yaw=0),
}
v = VIEWS[arg("--view", "side")]

# ---------------------------------------------------------------- 前の場面の駒・卓・椅子を消す
drop = [o for o in bpy.data.objects if o.parent is None and ".glb" in o.name] + [S.table, S.chair0, S.chair1]
for root in drop:
    for o in [*root.children_recursive, root]:
        bpy.data.objects.remove(o, do_unlink=True)

# ---------------------------------------------------------------- ガイスター
# 手の形は実寸の駒（高さ 50mm）で決めた。手と駒を同じ倍率にして、つまみ方を変えずに卓での大きさだけを決める
GS = float(arg("--scale", "1.4"))
pitch = C.place_geister(TOP, 0, 0, staged=True) * GS / 1.6
shrink = Matrix.Translation((0, 0, TOP)) @ Matrix.Scale(GS / 1.6, 4) @ Matrix.Translation((0, 0, -TOP))
for o in bpy.data.objects:
    if o.name.startswith("Geister_"):
        o.matrix_world = shrink @ o.matrix_world
bpy.context.view_layer.update()
ghosts = [o for o in bpy.data.objects if o.name.startswith("Geister_ghost")]


def base_of(g):
    mn, mx = C.world_bounds(C.meshes_of(g))
    return Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z)), mx.z - mn.z


# つまむのは手の側（+Y の席）の駒。--cell のます（盤の中心から数えたますの数）へ動かした瞬間にする
cell = [float(v) for v in arg("--cell", "1.5,0.5").split(",")]
spot = Vector((cell[0] * pitch, cell[1] * pitch, 0))
back = Vector((spot.x, spot.y + pitch))     # ガイスターの 1 手は 1 ます。すぐ後ろのますの駒を前へ進める
piece = min(ghosts, key=lambda g: (base_of(g)[0].xy - back).length)
if (base_of(piece)[0].xy - back).length > pitch * 0.3:
    raise SystemExit(f"[play] ます {cell} の 1 つ後ろに駒が無い")
b0, ph = base_of(piece)
spot.z = b0.z
for g in ghosts:    # 行き先のますに別の駒が居れば退ける
    if g is not piece and (base_of(g)[0].xy - spot.xy).length < pitch * 0.6:
        raise SystemExit(f"[play] ます {cell} はほかの駒がいる: {g.name}")
piece.matrix_world = Matrix.Translation(spot - b0) @ piece.matrix_world
bpy.context.view_layer.update()
print(f"[play] ます {pitch * 1000:.1f}mm / 駒の高さ {ph * 1000:.1f}mm")

# ---------------------------------------------------------------- 手: v10 の形で、駒に両方の指先が接するように置く
V10 = dict(index=0.94, little=-0.15, thumb=1.0, tprox=14, ttip=65, ipip=10, idip=60, lift=10, pitch=-10, roll=20)
d = SC.fingers(V10["index"], 0.0, V10["little"])
d.update(thumb=V10["thumb"])
SC._INDEX_PIP["deg"], SC._INDEX_PIP["dip"] = V10["ipip"], V10["idip"]
SC._THUMB["prox"], SC._THUMB["tip"] = V10["tprox"], V10["ttip"]
arm = S.arm_h
arm.matrix_world = Matrix.Identity(4)
AB.apply_pose(arm, S.rest_h, d)
bpy.context.view_layer.update()
R = Matrix(SC.hand_rot(V10["pitch"], V10["roll"]).tolist()).to_4x4()
verts = {}
for o in S.uh_objs:
    if o.type != "MESH":
        continue
    M = np.array(R @ o.matrix_world)
    verts[o.name] = np.array([v.co[:] for v in o.data.vertices]) @ M[:3, :3].T + M[:3, 3]
lift = -min(float(a[:, 2].min()) for a in verts.values()) + SC.CLEAR + V10["lift"] / 1000
for a in verts.values():
    a[:, 2] += lift

# 駒の高さごとの半径
gv = np.array([(o.matrix_world @ v.co)[:] for o in C.meshes_of(piece) for v in o.data.vertices]) - np.array(spot)
gv, ph = gv / GS, ph / GS     # ここから手の座標（実寸）で解く
prof = np.zeros(int(math.ceil(ph * 1000)) + 2)
np.maximum.at(prof, np.clip((gv[:, 2] * 1000).astype(int), 0, len(prof) - 1), np.hypot(gv[:, 0], gv[:, 1]))
prof = np.maximum.reduce([prof, np.roll(prof, 1), np.roll(prof, -1)])
TOUCH = ("uh_thumb_tip", "uh_index_tip")
c0 = np.mean([verts[k][np.argmin(verts[k][:, 2])][:2] for k in TOUCH], axis=0)
near = {k: v[(v[:, 2] <= ph) & (np.hypot(*(v[:, :2] - c0).T) < 0.06)] for k, v in verts.items()}
near = {k: v for k, v in near.items() if len(v)}


def gaps(c):
    return {k: float((np.hypot(v[:, 0] - c[0], v[:, 1] - c[1])
                      - prof[np.clip((v[:, 2] * 1000).astype(int), 0, len(prof) - 1)]).min()) for k, v in near.items()}


def cost(c):
    g = gaps(c)
    return sum((g[k] * 1000) ** 2 for k in TOUCH) + sum(min(0.0, x) ** 2 for x in g.values()) * 1e7


best = min((SC.nm2(cost, c0 + 0.012 * np.array([math.cos(a), math.sin(a)]), 0.004, 80)
            for a in np.linspace(0, 2 * math.pi, 8, endpoint=False)), key=lambda r: r[1])
c = best[0]
print("[play] 隙間 " + ", ".join(f"{k} {v * 1000:+.2f}mm" for k, v in sorted(gaps(c).items(), key=lambda kv: kv[1])[:5]))
# 手の座標では指が +X を向く。手の席（+Y）から人（-Y）へ向けるので -90 度。--yaw で甲の見え方を変える
G = (Matrix.Translation(spot) @ Matrix.Rotation(math.radians(-90 + float(arg("--yaw", v["yaw"]))), 4, "Z")
     @ Matrix.Scale(GS, 4) @ Matrix.Translation((-c[0], -c[1], 0)))
arm.matrix_world = G @ Matrix.Translation((0, 0, lift)) @ R
bpy.context.view_layer.update()
hand_c = Vector(arm.matrix_world @ arm.pose.bones["index_prox"].head)

# 手がほかの駒に当たっていないか（駒の外接箱で見る）
for g in ghosts:
    if g is piece:
        continue
    b, h = base_of(g)
    for o in S.uh_objs:
        if o.type != "MESH":
            continue
        M = o.matrix_world
        n = sum(1 for v in o.data.vertices if (w := M @ v.co).z < b.z + h and (w.xy - b.xy).length < 0.008 * GS)
        if n:
            print(f"[play] 当たり {o.name} と {g.name} ({b.x / pitch:+.1f},{b.y / pitch:+.1f})")

# ---------------------------------------------------------------- 人: 乗り出して手元を見る。片手は自分の駒のそばに置く
NEAR, FAR = "Right", "Left"   # カメラは +X 側。人の右手がカメラに近い
for nm, dd in (("Spine", (0, 0.28, 1)), ("Spine1", (0, 0.42, 1)), ("Spine2", (0, 0.52, 1)), ("Neck", (0, 0.50, 1))):
    S.aim(nm, dd)


def rest_hand(side, tip, dr, nrm, curls):
    dr = Vector(dr).normalized()
    wrist = Vector(tip) - dr * 0.17
    for _ in range(4):
        T.reach(side, wrist, elbow_min=0.035)
        n = T.orient_hand(side, dr, nrm)
        for f, k in zip(("Index", "Middle", "Ring", "Pinky"), (0.8, 1.0, 1.1, 1.2)):
            T.curl(side, f, [a * k for a in curls], dr, n)
        med = (T.bpos(side + "HandIndex1") - T.bpos(side + "HandPinky1")).normalized()
        for k, (cd, cm, cn) in enumerate(((0.65, 0.65, 0.20), (0.85, 0.40, 0.25), (0.92, 0.20, 0.30)), 1):
            T.S.aim(f"{side}HandThumb{k}", dr * cd + med * cm + n * cn)
        wrist += Vector(tip) - T.bpos(side + "HandMiddle3", tail=True)
    print(f"[play] {side} 指先のずれ {(T.bpos(side + 'HandMiddle3', tail=True) - Vector(tip)).length * 1000:.0f}mm "
          f"最下点 {T.low_point(side) * 1000:+.0f}mm")


rest_hand(FAR, (-0.24, -0.15, TOP + 0.012), (0.55, 0.83, -0.04), (0, 0, -1), (6, 14, 22))
# カメラに近い手は腿の上に下ろす
S.aim(NEAR + "Arm", (0.10, 0.10, -1.0))
S.aim(NEAR + "ForeArm", (-0.10, 0.80, -0.60))
dl = Vector((-0.20, 0.95, -0.25)).normalized()
nl = T.orient_hand(NEAR, dl, (0, 0, -1))
for f, degs in (("Index", (10, 28, 40)), ("Middle", (12, 32, 44)), ("Ring", (14, 36, 48)), ("Pinky", (16, 40, 52))):
    T.curl(NEAR, f, degs, dl, nl)

eye = (T.bpos("LeftEye") + T.bpos("RightEye")) / 2
gz = (spot + Vector((0, 0, 0.06 + float(arg("--gaze-up", "0.0")))) - eye).normalized()
gz = (gz + Vector((0, 0, float(arg("--chin", "0.05"))))).normalized()   # 目だけで見下ろす分、顔は少し起こす
up = (Vector((0, 0, 1)) - gz * gz.z).normalized()
S.aim("Head", up)
eye = (T.bpos("LeftEye") + T.bpos("RightEye")) / 2
T.spin("Head", up, T.signed(eye - T.bpos("Head"), gz, up))
bpy.context.view_layer.update()
head_c = T.bpos("Head") + Vector((0, 0.03, 0.08))

# ---------------------------------------------------------------- 材質: アプリの撮影用の色にそろえる
def srgb(*v):
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in v)


def tint(m, rgb, gray=1.0, gain=1.0):
    """柄の明暗だけを残して色を替える。"""
    nt = m.node_tree
    b = C.bsdf_of(m)
    ln = b.inputs["Base Color"].links
    if not ln:
        return
    src = ln[0].from_socket
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.inputs["Saturation"].default_value = 1 - gray
    hs.inputs["Value"].default_value = gain
    nt.links.new(src, hs.inputs["Color"])
    mx = nt.nodes.new("ShaderNodeMixRGB")
    mx.blend_type = "MULTIPLY"
    mx.inputs["Fac"].default_value = 1.0
    mx.inputs["Color2"].default_value = (*rgb, 1)
    nt.links.new(hs.outputs[0], mx.inputs["Color1"])
    nt.links.new(mx.outputs[0], b.inputs["Base Color"])


for m in S.remy_mats:
    n = m.name.lower()
    if "hair" in n:
        tint(m, (0.13, 0.095, 0.075), gain=1.0)
    elif "top" in n:
        tint(m, srgb(0.47, 0.58, 0.76), gain=3.4)
    elif "body" in n:
        b = C.bsdf_of(m)
        b.inputs["Roughness"].default_value = 0.5
        C.set_in(b, ("Subsurface Weight", "Subsurface"), 0.08)
        if "Subsurface Radius" in b.inputs:
            b.inputs["Subsurface Radius"].default_value = (0.010, 0.004, 0.002)
    print("[play] 人の材質", m.name)
for g in ghosts:
    for o in C.meshes_of(g):
        for sl in o.material_slots:
            C.bsdf_of(sl.material).inputs["Roughness"].default_value = 0.5
for name, rgb, rough in (("uh_acrylic", (0.016, 0.017, 0.020), 0.32), ("uh_servo", (0.020, 0.021, 0.024), 0.42),
                         ("uh_alu", (0.030, 0.031, 0.035), 0.5)):
    m = bpy.data.materials.get(name)
    if m:
        C.bsdf_of(m).inputs["Base Color"].default_value = (*rgb, 1)
        C.bsdf_of(m).inputs["Roughness"].default_value = rough

# ---------------------------------------------------------------- 卓・椅子・部屋
wood = C.wood_mat(light=srgb(0.82, 0.73, 0.64), dark=srgb(0.74, 0.64, 0.55), rough=0.5, coat=0.05, grain=0.7)
frame = C.wood_mat("td_frame", light=srgb(0.62, 0.54, 0.47), dark=srgb(0.54, 0.46, 0.39), rough=0.55, coat=0.0, grain=0.6)
C.build_table(wood, leg_mat=frame)
hips = T.bpos("Hips")
C.build_chair(frame, (hips.x, hips.y - 0.03), seat=hips.z - 0.105)
C.build_chair(frame, (0, 0.66), seat=0.47, yaw=180)
ROOM, HT = 5.2, 2.7
wall = C.flat_mat("wall", srgb(*[float(v) for v in arg("--wall", "0.80,0.795,0.785").split(",")]), 0.95)
floor = C.flat_mat("floor", srgb(0.60, 0.595, 0.585), 0.9)
C.rbox("floor", (0, 0, -0.01), (ROOM, ROOM, 0.02), floor, bevel=0)
for nm, loc, size in (("n", (0, ROOM / 2, HT / 2), (ROOM, 0.02, HT)), ("s", (0, -ROOM / 2, HT / 2), (ROOM, 0.02, HT)),
                      ("e", (ROOM / 2, 0, HT / 2), (0.02, ROOM, HT)), ("w", (-ROOM / 2, 0, HT / 2), (0.02, ROOM, HT))):
    C.rbox("wall_" + nm, loc, size, wall, bevel=0)

# ---------------------------------------------------------------- 光: 上からの広い面と、人の席から見て左前の主光
K = float(arg("--light", "1.0"))
C.world((1.0, 0.985, 0.96), float(arg("--ambient", "0.35")))
C.light("top", "AREA", (0, 0.1, 2.6), 42 * K, 2.4, target=(0, 0, TOP), color=(1, 0.985, 0.96))
C.light("key", "AREA", (1.25, 0.75, 2.1), 26 * K, 0.8, target=(0, -0.1, 0.95), color=(1, 0.965, 0.92))
HAND = [o for o in S.uh_objs if o.type == "MESH"]
C.only(C.light("hand_rim", "AREA", (-0.8, 0.5, 1.5), 7 * K, 0.9, target=tuple(hand_c), spread=80), HAND, "ll_hand")

# ---------------------------------------------------------------- カメラ
cam = vec("--cam", ",".join(map(str, v["cam"])))
look = vec("--look", ",".join(map(str, v["look"])))
C.camera(cam, look, float(arg("--lens", v["lens"])), fstop=float(arg("--fstop", v["fstop"])),
         focus=spot + Vector((0, 0, ph * GS * 0.6)))
C.setup_render("play", arg("--size", "2400x1350"), samples=int(arg("--samples", "256")),
               exposure=float(arg("--exposure", "0")), look=arg("--agx-look", "AgX - Medium High Contrast"))
C.render("play", arg("--out", os.path.join(ML, "exports", "table-duo-figs", "geister-play.png")))
