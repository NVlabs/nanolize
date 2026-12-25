# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Cut the hand and a forearm stub out of the MakeHuman base body and write the library file the kit reads.

This runs once, when the library is made (plain Python with numpy, no Blender):

    python extract.py SRC OUT.npz

SRC holds three files taken unchanged from the MPFB2 extension zip, all released as CC0 by the MakeHuman team
(`data/3dobjs/base.obj`, `data/rigs/standard/rig.default.json`, `data/rigs/standard/weights.default.json`).
No program code of MPFB is used. What is written: the left hand in its own frame, in metres at the size of the
source body: the wrist joint at the origin, +X towards the fingers, +Z out of the back of the hand, +Y so that
the frame is right-handed (the thumb of this left hand is at -Y). `hand.py` mirrors it for a right hand.
"""
import json
import os
import sys

import numpy as np

# kit name -> bone of the MakeHuman "default" rig (finger1 is the thumb there)
BONES = [("forearm", "lowerarm02.L"), ("hand", "wrist.L"),
         ("thumb.1", "finger1-1.L"), ("thumb.2", "finger1-2.L"), ("thumb.3", "finger1-3.L")]
for _k, (_name, _m) in enumerate((("index", 1), ("middle", 2), ("ring", 3), ("little", 4))):
    BONES.append((_name + ".0", "metacarpal%d.L" % _m))
    for _j in (1, 2, 3):
        BONES.append(("%s.%d" % (_name, _j), "finger%d-%d.L" % (_k + 2, _j)))
ARM = ("lowerarm01.L", "lowerarm02.L", "upperarm01.L", "upperarm02.L")
STUB = 0.50          # share of the forearm (elbow to wrist) that is kept


def read_obj(path, surface="body"):
    V, VT, faces, fuv, groups, cur = [], [], [], [], {}, None
    with open(path) as fh:
        for line in fh:
            if line[:2] == "v ":
                p = line.split()
                V.append((float(p[1]), float(p[2]), float(p[3])))
            elif line[:3] == "vt ":
                p = line.split()
                VT.append((float(p[1]), float(p[2])))
            elif line[:2] == "g ":
                cur = line.split()[1]
            elif line[:2] == "f ":
                toks = [t.split("/") for t in line.split()[1:]]
                idx = [int(t[0]) - 1 for t in toks]
                if cur == surface:
                    faces.append(idx)
                    fuv.append([int(t[1]) - 1 if len(t) > 1 and t[1] else 0 for t in toks])
                elif cur and cur.startswith("joint-"):
                    groups.setdefault(cur, set()).update(idx)
    return np.array(V), np.array(VT), faces, fuv, groups


def unit(v):
    return v / np.linalg.norm(v)


def main(src, out):
    V, VT, faces, fuv, groups = read_obj(os.path.join(src, "base.obj"))
    V = np.stack([V[:, 0], -V[:, 2], V[:, 1]], axis=1) * 0.1      # MakeHuman decimetres, Y up -> metres, Z up
    rig = json.load(open(os.path.join(src, "rig.default.json")))
    wj = json.load(open(os.path.join(src, "weights.default.json")))
    assert wj.get("license") == "CC0", "the weights file no longer says CC0"

    def point(spec):
        if spec["strategy"] == "CUBE":
            return V[sorted(groups[spec["cube_name"]])].mean(0)
        if spec["strategy"] in ("MEAN", "VERTEX"):
            ids = spec.get("vertex_indices") or [spec["vertex_index"]]
            return V[ids].mean(0)
        raise ValueError("unknown joint strategy " + spec["strategy"])

    head = {k: point(rig[m]["head"]) for k, m in BONES}
    tail = {k: point(rig[m]["tail"]) for k, m in BONES}
    elbow = point(rig["lowerarm01.L"]["head"])
    wrist = head["hand"]
    head["forearm"] = elbow + (wrist - elbow) * (1.0 - STUB)

    # the hand's own frame
    x = unit(head["middle.1"] - wrist)
    across = head["index.1"] - head["little.1"]
    z = unit(np.cross(x, across))
    curl = sum(np.dot(tail[f + ".3"] - head[f + ".1"], z) for f in ("index", "middle", "ring", "little"))
    thumb = np.dot(tail["thumb.3"] - wrist, z)
    if curl > 0 and thumb > 0:
        z = -z                                   # fingers and thumb rest towards the palm, so +Z is the back
    elif (curl > 0) != (thumb > 0):
        print("note: finger curl and thumb disagree on the palm side (%.4f, %.4f); using the thumb" % (curl, thumb))
        if thumb > 0:
            z = -z
    y = np.cross(z, x)
    R = np.stack([x, y, z])                      # rows: world -> hand

    def loc(p):
        return (np.asarray(p) - wrist) @ R.T

    # which vertices: the left arm beyond the cut
    names = [m for _, m in BONES]
    wmap = wj["weights"]
    W = np.zeros((len(V), len(BONES)), dtype=np.float64)
    for bi, m in enumerate(names):
        a = np.array(wmap.get(m, []))
        if len(a):
            W[a[:, 0].astype(int), bi] = a[:, 1]
    for m in ARM:                                # the rest of the arm moves with the forearm stub
        if m == "lowerarm02.L":
            continue
        a = np.array(wmap.get(m, []))
        if len(a):
            W[a[:, 0].astype(int), 0] += a[:, 1]
    total = W.sum(1)
    P = loc(V)
    cut = loc(head["forearm"])[0]
    keep_v = (total > 0.5) & (P[:, 0] > cut)
    keep_f = [i for i, f in enumerate(faces) if all(keep_v[j] for j in f)]
    used = sorted({j for i in keep_f for j in faces[i]})
    remap = {j: k for k, j in enumerate(used)}
    Vh = P[used]
    Wh = W[used]
    Wh /= Wh.sum(1, keepdims=True)

    F = [[remap[j] for j in faces[i]] for i in keep_f]
    UV = [[VT[j] for j in fuv[i]] for i in keep_f]

    # close the cut with a fan so that the mesh is a closed skin
    edges = {}
    for f in F:
        for a, b in zip(f, f[1:] + f[:1]):
            edges[(a, b)] = edges.get((a, b), 0) + 1
    border = [(a, b) for (a, b) in edges if (b, a) not in edges]
    nxt = {a: b for a, b in border}
    loops, seen = [], set()
    for a in nxt:
        if a in seen:
            continue
        loop, c = [], a
        while c not in seen:
            seen.add(c)
            loop.append(c)
            c = nxt[c]
        loops.append(loop)
    Vh = list(map(tuple, Vh))
    Wl = [w for w in Wh]
    ncap = 0
    for loop in loops:
        c = np.mean([Vh[i] for i in loop], axis=0)
        ci = len(Vh)
        Vh.append(tuple(c))
        Wl.append(np.mean([Wl[i] for i in loop], axis=0))
        uvc = (0.0, 0.0)
        for a in loop:
            F.append([nxt[a], a, ci])            # reversed border edge keeps the outward winding
            UV.append([uvc, uvc, uvc])
            ncap += 1
    Vh = np.array(Vh)
    Wh = np.array(Wl)

    # four strongest bones per vertex
    order = np.argsort(-Wh, axis=1)[:, :4]
    ww = np.take_along_axis(Wh, order, axis=1)
    ww /= ww.sum(1, keepdims=True)

    bones = [k for k, _ in BONES]
    parent = []
    for k, m in BONES:
        p = rig[m]["parent"]
        pk = [kk for kk, mm in BONES if mm == p]
        parent.append(bones.index(pk[0]) if pk else -1)
    H = np.array([loc(head[k]) for k in bones])
    T = np.array([loc(tail[k]) for k in bones])
    length = float(np.linalg.norm(T[bones.index("middle.3")]))     # wrist joint to the tip of the middle finger
    np.savez_compressed(
        out,
        V=Vh.astype(np.float32),
        loop_vert=np.array([j for f in F for j in f], dtype=np.int32),
        loop_uv=np.array([uv for f in UV for uv in f], dtype=np.float32),
        face_len=np.array([len(f) for f in F], dtype=np.int8),
        wi=order.astype(np.int8), ww=ww.astype(np.float32),
        bones=np.array(bones), parent=np.array(parent, dtype=np.int8),
        head=H.astype(np.float32), tail=T.astype(np.float32),
        hand_length=np.float32(length), side=np.array("L"),
        source=np.array("MakeHuman hm08 base mesh, default rig and weights (CC0), from MPFB2 2.0.18"))
    print("vertices %d  faces %d (cap %d, %d border loop(s))  bones %d  hand length %.4f m  forearm stub %.3f m"
          % (len(Vh), len(F), ncap, len(loops), len(bones), length, -loc(head["forearm"])[0]))
    print("thumb tip y %.4f (negative = thumb side of this left hand), palm side check: curl %.4f thumb %.4f"
          % (T[bones.index("thumb.3")][1], curl, thumb))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
