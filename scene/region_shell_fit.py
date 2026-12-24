"""region_shell_fit.py: what is fitted into the shell of region_shell.py: padding, looms, ties, stickers, seats and
belts, footrest, extinguisher, roof vent, the camera's mount, and what use has left (mud, worn paint, touch-up,
dust, tape, a rag).  `S` is the module region_shell (its helpers and constants); everything is in the car frame.
One function per kind; build_all() runs each through S._part so that one failure is said and the rest stands.
"""
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector

import base
import world as W
from fitout import parts, wear
from fitout.parts import via

# ---- counts and seeds ---------------------------------------------------------------------------------------------
SEED = 97
TIE_TAILS_UNCUT = 15            # ties whose tail was never cut
N_EXTRA_TIES = 26
STICKER_WORDS = {               # invented words only
    "scrut": ["TARN VALLEY", "STAGES", "SCRUTINEERED", "OK 24"],
    "barcode": ["CAGE K-0417", "HOLMFIRTH TUBE"],
    "noise": ["NOISE", "96 dB(A)", "PASSED"],
    "vent": ["PULL", "TO OPEN"],
    "ext": ["EXT. CHECK", "10 / 26"],
    "seat": ["SEAT SHELL", "VALID TO 2029"],
    "tow": ["JACK HERE"],
}


def _unit(v):
    v = Vector(v)
    return v.normalized()


def _perp(axis, toward):
    a = _unit(axis)
    t = Vector(toward)
    t = t - a * t.dot(a)
    return t.normalized()


# =================================================================================================================
def build_padding(S, frame, N):
    """foam sleeves and arch pads where a helmet can reach (driver's side), each closed by cable ties"""
    D = S.D
    made = []
    jobs = [
        ("pad_roof_rail_L", [S._lerp(N["AtL"], N["RrL"], 0.18), S._lerp(N["AtL"], N["RrL"], 0.60)], dict(section='arch', side=(0, -0.7, -0.7), ties=4, color=(.054, .054, .058), skin='vinyl')),
        ("pad_hoop_leg_L", [S._at_z(N["HfL"], N["HcL"], 0.88), S._at_z(N["HfL"], N["HcL"], 1.08)], dict(section='arch', side=(1, -0.4, 0), ties=3, color=(.05, .05, .052))),
        ("pad_header_L", [(S.CAGE_TOP[0], 0.14, S.CAGE_TOP[2]), (S.CAGE_TOP[0], 0.47, S.CAGE_TOP[2])], dict(ties=[0.07, 0.36, 0.63, 0.93], color=(.064, .063, .066), tail=.014, skin='vinyl')),
        ("pad_roof_v_L", [S._lerp(N["Hm"], N["AtL"], 0.22), S._lerp(N["Hm"], N["AtL"], 0.70)], dict(section='arch', side=(0, 0, -1), ties=4, color=(.056, .056, .060), skin='vinyl')),
        ("pad_door_bar_L", [S._lerp(N["DaHiL"], N["DxL"], 0.18), S._lerp(N["DaHiL"], N["DxL"], 0.88)], dict(ties=4, color=(.20, .20, .19), tail=.03)),
    ]


    for i, (name, path, kw) in enumerate(jobs):
        ties = kw.get('ties', 2)
        ties = ties if isinstance(ties, int) else len(ties)
        o = parts.padding(path, D, thick=.018, seed=SEED + i, name=S.P_ + name, collection=S._col(), **kw)
        made.append(o)
        S._REPORT["ties"] = S._REPORT.get("ties", 0) + ties


    for o, (name, path, kw) in zip(list(made), jobs):
        try:
            _round_pad_ends(o, Vector(path[0]), Vector(path[-1]))
        except Exception as e:
            S._log("pad ends of %s not rounded: %r" % (name, e))


    try:
        rp = D / 2 + 0.018
        a, b = N["AkL"], N["AtL"]
        L = (Vector(b) - Vector(a)).length
        ax = _unit(Vector(b) - Vector(a))
        pieces = (("pad_a_leg_L_lo", 0.600, 0.7345, "foam_a", (-0.25, -0.70, -0.65), 0.45, (0.38,), 0.0012, 1.0),
                  ("pad_a_leg_L", 0.7385, 0.910, "foam_b", (-0.45, -0.55, -0.70), -0.60, (0.20, 0.73), -0.0016, 2.3))
        tails = iter((0.024, 0.0, 0.029))
        for i, (nm, t0, t1, mk, slit, twist, tie_at, off, ph) in enumerate(pieces):
            tie_d = [(t0 + (t1 - t0) * f) * L for f in tie_at]
            made.append(_foam_sleeve(S, nm, a, b, t0, t1, rp, S.M(mk), SEED + 85 + i, slit, twist, tie_d, off, ph))
            for j, d in enumerate(tie_d):
                c = Vector(a) + ax * d
                nrm = _perp(ax, (-0.7, -0.1 - 0.5 * j, -0.6 + 0.9 * i))
                parts.tie(tuple(c), axis=tuple(ax), radius=rp - 0.0047, normal=tuple(nrm), tail=next(tails), color=(0.27, 0.26, 0.23) if (i, j) == (1, 0) else 'black', width=.0048,
                          seed=SEED + 88 + 3 * i + j, name=S.P_ + "%s_tie_%d" % (nm, j), collection=S._col())
                S._REPORT["ties"] = S._REPORT.get("ties", 0) + 1
        for k, (dt, dr, w) in enumerate(((-0.004, 0.0002, 0.019), (0.0035, 0.0008, 0.019), (0.0005, 0.0014, 0.018))):
            _tape_band(S, "pad_tape_%d" % k, a, b, 0.7365 + dt, rp + dr, 0.0, (-0.6, -0.5, -0.3), w, S.M("tape_blue"), SEED + 81 + k,
                       skew=(0.0042, -0.0030, 0.0052)[k], wrinkle=0.0007)


        S._REPORT["pad_wear"] = 3
        S._REPORT["tape"] = S._REPORT.get("tape", 0) + 3
    except Exception as e:
        S._log("PART FAILED: pad of the left A-leg: %r" % (e,))


    try:
        d1 = _unit(Vector(N["AtL"]) - Vector(N["AkL"]))
        d2 = _unit(Vector(N["RrL"]) - Vector(N["AtL"]))
        for k, far in enumerate(("HtR", "Hm")):
            _weld_ring(S, "weld_bead_L%d" % k, N["HtL"], _unit(d1 + d2), _unit(Vector(N[far]) - Vector(N["HtL"])), S.R, S.M("weld"), SEED + 95 + k)
        S._REPORT["weld_beads"] = 2
    except Exception as e:
        S._log("PART FAILED: weld beads: %r" % (e,))
    S._REPORT["padding"] = len(made)
    return made


def _on_tube_vias(a, b, shares, side, tube_d, tails=(), kind='tie'):
    """places along the straight tube a-b, on the side given, as ties round the line and the tube"""
    a, b = Vector(a), Vector(b)
    ax = (b - a).normalized()
    s = _perp(ax, side)
    out = []
    for i, t in enumerate(shares):
        c = a + (b - a) * t
        kw = dict(tail=tails[i % len(tails)]) if tails else {}
        out.append(via(kind, tuple(c + s * (tube_d / 2)), tuple(s), tube=tube_d, **kw))
    return out


def build_looms(S, frame, N):
    """nine runs of wiring: along the cage tubes under ties, along tunnel and sill in P-clips"""
    D, col, made = S.D, S._col(), []
    T = dict(short=.006, long=.034, mid=.018)

    def run(name, path, **kw):
        try:
            o = parts.loom(path, name=S.P_ + name, collection=col, **kw)
            made.append(o)
            return o
        except Exception as e:
            S._log("loom %s failed: %r" % (name, e))
            return None
    # 1 the hero: up the right A-leg, the side that faces the lens, then along the header bar
    ak, at = Vector(N["AkR"]), Vector(N["AtR"])
    v = _on_tube_vias(ak, at, (0.10, 0.27, 0.45, 0.62, 0.80), (-0.75, 0.55, -0.2), D, tails=(T['short'], T['long'], T['short'], T['mid'], T['long']))
    hb = _on_tube_vias((S.CAGE_TOP[0], -0.50, S.CAGE_TOP[2]), (S.CAGE_TOP[0], -0.05, S.CAGE_TOP[2]), (0.0, 0.45, 1.0), (-0.5, 0, -0.85), D, tails=(T['short'], T['long']))
    run("loom_a_leg_R", [tuple(ak + Vector((-0.035, 0.03, -0.045)))] + v + hb + [(S.CAGE_TOP[0] - 0.03, 0.03, S.CAGE_TOP[2] - 0.035)],
        wires=9, wrap='tape', seed=SEED + 1)
    S._REPORT["ties"] = S._REPORT.get("ties", 0) + 8
    # 2 a thinner one beside it in braided sleeve (aerial lead), tied at other places
    v = _on_tube_vias(ak, at, (0.16, 0.40, 0.70), (-0.2, 0.9, -0.4), D, tails=(T['mid'], T['short'], T['long']))
    run("loom_aerial_R", [tuple(ak + Vector((-0.02, 0.05, -0.03)))] + v + [tuple(at + Vector((-0.06, 0.012, -0.022)))], wires=3, wrap='sleeve', seed=SEED + 2)
    S._REPORT["ties"] += 3
    # 3 left A-leg, on the pane's side of the tube (hardly seen)
    akl, atl = Vector(N["AkL"]), Vector(N["AtL"])
    v = _on_tube_vias(akl, atl, (0.12, 0.33, 0.52), (0.4, -0.2, -0.9), D, tails=(T['short'], T['mid'], T['short']))
    run("loom_a_leg_L", [tuple(akl + Vector((-0.03, -0.03, -0.04)))] + v + [tuple(S._lerp(N["AkL"], N["AtL"], 0.585) + np.array((-0.012, -0.012, -0.018)))], wires=5, wrap='sleeve', seed=SEED + 3)
    S._REPORT["ties"] += 3
    # 4 along the right roof rail back to the hoop
    v = _on_tube_vias(N["AtR"], N["RrR"], (0.20, 0.38, 0.56, 0.72, 0.86), (0, 0.8, -0.6), D, tails=(T['short'], T['short'], T['long'], T['short'], T['mid']))
    run("loom_roof_rail_R", [tuple(at + Vector((-0.07, 0.02, -0.02)))] + v + [tuple(Vector(N["RrR"]) + Vector((0.035, 0.03, -0.10)))], wires=7, wrap='sleeve', seed=SEED + 4)
    S._REPORT["ties"] += 5
    # 5 down the hoop's right leg
    v = _on_tube_vias(N["HcR"], N["HfR"], (0.14, 0.32, 0.50, 0.68, 0.86), (1, 0.3, 0), D, tails=(T['short'], T['mid'], T['short'], T['short'], T['long']))
    run("loom_hoop_R", [tuple(Vector(N["HcR"]) + Vector((0.03, 0.02, -0.07)))] + v + [tuple(Vector(N["HfR"]) + Vector((0.06, 0.04, 0.03)))], wires=7, wrap='sleeve', seed=SEED + 5)
    S._REPORT["ties"] += 5
    # 6 the camera's lead along the right roof diagonal to the mount
    v = _on_tube_vias(N["AtR"], N["Hm"], (0.10, 0.36, 0.62), (0, 0.3, -0.95), D, tails=(T['short'], T['long'], T['short']))
    try:
        o = parts.cable([tuple(at + Vector((-0.04, 0.03, -0.03)))] + v + [(W.MOUNT_JOINT[0] + 0.02, W.MOUNT_JOINT[1] - 0.01, W.MOUNT_JOINT[2] + 0.035)],
                        d=.0045, color='black', name=S.P_ + "camera_lead", collection=col, seed=SEED + 6)
        made.append(o)
        S._REPORT["ties"] += 3
    except Exception as e:
        S._log("camera lead failed: %r" % (e,))
    # 7, 8 along the tunnel's flanks in P-clips, 9 along the right sill
    hw = W.TUNNEL_HALF_W
    for s, nm, n_w, wr in ((-1, "R", 11, 'sleeve'), (1, "L", 6, 'sleeve')):
        nrm = (0, s * 0.94, 0.34)
        vs = [via('p', (x, s * (hw + 0.012), W.TUNNEL_TOP_Z - 0.055), nrm) for x in (-0.55, -0.30, -0.04, 0.20, 0.44)]
        run("loom_tunnel_" + nm, [(-0.80, s * (hw + 0.03), S.FZ + 0.03)] + vs + [(0.66, s * (hw + 0.05), W.TUNNEL_TOP_Z + 0.02)], wires=n_w, wrap=wr, seed=SEED + 7 + (s > 0))
        S._REPORT["pclips"] = S._REPORT.get("pclips", 0) + 5
    vs = [via('p', (x, -S.HALF, S.FZ + 0.085), (0, 1, 0)) for x in (-0.50, -0.22, 0.06, 0.34, 0.60)]
    run("loom_sill_R", [(-0.70, -S.HALF + 0.02, S.FZ + 0.05)] + vs + [(0.80, -S.HALF + 0.03, S.FZ + 0.16)], wires=9, wrap='sleeve', seed=SEED + 9)
    S._REPORT["pclips"] += 5
    S._REPORT["looms"] = len(made)
    return made


def build_ties(S, frame, N):

    rnd = random.Random(SEED + 20)
    D = S.D
    spots = []
    tubes = [("AkR", "AtR"), ("AkL", "AtL"), ("AtL", "AtR"), ("AtR", "RrR"), ("AtL", "RrL"), ("Hm", "AtR"), ("Hm", "AtL"), ("DaHiR", "DxR"),
             ("DaLoR", "DhHiR"), ("DaLoL", "DhHiL"), ("HbL", "HbR"), ("HfR", "HcR"), ("HfL", "HcL")]
    n = 0
    uncut = 0
    for i in range(N_EXTRA_TIES):
        a, b = tubes[i % len(tubes)]
        t = rnd.uniform(0.12, 0.88)
        p = S._lerp(N[a], N[b], t)
        ax = _unit(Vector(N[b]) - Vector(N[a]))
        tail = rnd.uniform(.025, .055) if uncut < TIE_TAILS_UNCUT - 6 and rnd.random() < 0.5 else rnd.choice((0.0, .004, .008))
        uncut += tail > .02
        nrm = _perp(ax, (rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 0.2)))
        try:
            parts.tie(p, axis=tuple(ax), radius=D / 2 + 0.0004, normal=tuple(nrm), tail=tail, color='natural' if rnd.random() < 0.12 else 'black',
                      width=rnd.choice((.0036, .0048, .0048)), seed=SEED + i, name=S.P_ + "tie_%02d" % i, collection=S._col())
            n += 1
        except Exception as e:
            S._log("tie %d failed: %r" % (i, e))
            break
    S._REPORT["ties"] = S._REPORT.get("ties", 0) + n
    S._REPORT["uncut"] = uncut + 6          # six long tails are on the looms' ties (T['long'])
    return n


def _tape_band(S, name, a, b, t, tube_r, loom_d, side, width, mat, seed, skew=0.0015, wrinkle=0.00035):
    """a wrap of tape round a loom and the tube a-b it lies on, at share t: it hugs both (an oval), wrinkled, with
    a short lifted end"""
    rnd = random.Random(seed)
    a, b = Vector(a), Vector(b)
    ax = (b - a).normalized()
    c = a + (b - a) * t
    u = _perp(ax, side)                                                    # towards the loom
    v = ax.cross(u)
    n = 32
    secs = []
    for k, off in enumerate((-width / 2, -width / 6, width / 6, width / 2)):
        ring = []
        for i in range(n):
            ang = 2 * math.pi * i / n
            cu, sv = math.cos(ang), math.sin(ang)
            # the belt round two circles: the tube, and the loom lying on it at +u
            bulge = max(0.0, cu) ** 1.5 * loom_d * 0.92
            rr = tube_r + 0.0007 + bulge + wrinkle * math.sin(5 * ang + rnd.random() * 6) + (0.0003 if k in (1, 2) else 0.0)
            ring.append(tuple(c + ax * (off + skew * math.sin(ang + seed)) + (u * cu + v * sv) * rr))
        secs.append(ring)
    o = S._loft(name, secs, mat, caps=False, smooth=True)
    ang = rnd.uniform(1.6, 4.6)                                            # the end, on the far side from the loom
    d0 = u * math.cos(ang) + v * math.sin(ang)
    d1 = ax.cross(d0)
    p0 = c + d0 * (tube_r + 0.0012)
    S._ribbon(name + "_end", [p0, p0 + d1 * 0.005 + d0 * 0.0008, p0 + d1 * 0.010 + d0 * 0.003], width * 0.9, ax, mat, thick=0.0003)
    return o


def build_tape(S, frame, N):
    """tape wrapped round a chafing loom (5), two of them yellow electrical tape, the rest grey cloth"""
    D = S.D
    jobs = [("AkR", "AtR", 0.36, "tape_grey", .048, (-0.75, 0.55, -0.2), .011), ("AkR", "AtR", 0.71, "tape_yellow", .019, (-0.75, 0.55, -0.2), .011),
            ("AtR", "RrR", 0.45, "tape_grey", .040, (0, 0.8, -0.6), .009), ("HcR", "HfR", 0.41, "tape_grey", .048, (1, 0.3, 0), .009),
            ("AkL", "AtL", 0.24, "tape_yellow", .019, (0.4, -0.2, -0.9), .007)]
    for i, (a, b, t, m, w, side, ld) in enumerate(jobs):
        _tape_band(S, "tape_wrap_%d" % i, N[a], N[b], t, D / 2, ld, side, w, S.M(m), SEED + 30 + i)
    S._REPORT["tape"] = len(jobs)


def _tube_patch(S, name, a, b, t, r, length, arc, toward, mat, seed):
    """a scuffed place on a tube: a patch of its skin with a ragged outline, a hair above the paint"""
    rnd = random.Random(seed)
    a, b = Vector(a), Vector(b)
    ax = (b - a).normalized()
    c = a + (b - a) * t
    u = _perp(ax, toward)
    v = ax.cross(u)
    nu, nv = 14, 7
    V, F = [], []
    for i in range(nu):
        f = i / (nu - 1)
        half = arc * (0.35 + 0.65 * math.sin(math.pi * f) ** 0.6) * (1 + rnd.uniform(-0.25, 0.25))
        sh = rnd.uniform(-0.15, 0.15) * arc
        for j in range(nv):
            g = j / (nv - 1) * 2 - 1
            ang = sh + half * g
            V.append(tuple(c + ax * ((f - 0.5) * length) + (u * math.cos(ang) + v * math.sin(ang)) * (r + 0.00035)))
    for i in range(nu - 1):
        for j in range(nv - 1):
            p = i * nv + j
            F.append((p, p + 1, p + nv + 1, p + nv))
    return S._obj(name, V, F, mat, smooth=True)


def build_scuffs(S, frame, N):
    """paint gone from the tubes: where the helmet touches (3), where belts and boots rub (door bars, harness bar)"""
    D = S.D
    r = D / 2
    jobs = [  # (a, b, share, length, arc, toward, material)
        ("AtL", "RrL", 0.36, 0.070, 0.55, (0, -1, -0.6), "bare"),          # helmet: roof rail forward of the padding's end
        ("Hm", "AtL", 0.76, 0.055, 0.45, (0, 0, -1), "bare"),              # helmet: roof diagonal
        ("AkL", "AtL", 0.52, 0.060, 0.50, (-1, -0.4, 0), "primer"),        # helmet / hand: A-leg
        ("AkR", "AtR", 0.52, 0.085, 0.60, (-0.8, 0.5, 0), "primer_dim"),
        ("AkR", "AtR", 0.545, 0.030, 0.25, (-0.8, 0.5, 0.1), "bare"),      #   and its bright middle
        ("AkR", "AtR", 0.17, 0.045, 0.40, (-0.7, 0.6, 0.3), "primer_dim"),
        ("DaHiR", "DxR", 0.5, 0.11, 0.7, (0, 1, 0.6), "primer"),           # boots on the door bars
        ("DaLoR", "DhHiR", 0.3, 0.09, 0.6, (0, 1, 0.7), "bare"),
        ("DaLoL", "DhHiL", 0.42, 0.12, 0.7, (0, -1, 0.7), "primer"),
        ("DaLoL", "DhHiL", 0.44, 0.05, 0.3, (0, -1, 0.8), "bare"),
        ("HbL", "HbR", 0.20, 0.08, 0.9, (1, 0, 0.5), "bare"),              # belts round the harness bar
        ("HbL", "HbR", 0.33, 0.08, 0.9, (1, 0, 0.5), "primer"),
    ]
    for i, (a, b, t, ln, arc, tw, m) in enumerate(jobs):
        _tube_patch(S, "scuff_%02d" % i, N[a], N[b], t, r, ln, arc, tw, S.M(m), SEED + 50 + i)


    rnd = random.Random(SEED + 77)
    n_chip = 0
    for (a, b, lo, hi, tw, cnt) in (("AkL", "AtL", 0.33, 0.592, (-0.69, -0.72, -0.06), 22), ("AkR", "AtR", 0.22, 0.93, (-0.80, 0.55, 0.0), 12)):
        for i in range(cnt):
            t = rnd.uniform(lo, hi)
            ln = rnd.uniform(0.002, 0.008)
            twd = (tw[0] + rnd.uniform(-0.5, 0.5), tw[1] + rnd.uniform(-0.5, 0.5), tw[2] + rnd.uniform(-0.7, 0.7))
            _tube_patch(S, "chip_%s%02d" % (a[-1], i), N[a], N[b], t, r + 0.0001, ln, rnd.uniform(0.03, 0.11), twd,
                        S.M("bare" if rnd.random() < 0.07 else "chip"), SEED + 700 + n_chip)
            n_chip += 1
    S._REPORT["chips"] = n_chip
    S._REPORT["scuffs"] = len(jobs)
    S._REPORT["helmet_scratches"] = 3


def _peeled(S, name, c, normal, up, w, h, mat, seed, curl=0.6):
    """an old sticker with one corner come away and curled"""
    nrm, upv = _unit(normal), _unit(up)
    upv = (upv - nrm * upv.dot(nrm)).normalized()
    rt = upv.cross(nrm)
    c = Vector(c)
    nu, nv = 10, 8
    V, F = [], []
    for i in range(nu):
        for j in range(nv):
            x, y = (i / (nu - 1) - 0.5) * w, (j / (nv - 1) - 0.5) * h
            d = max(0.0, (x / w + y / h) - 0.12) * curl                    # distance past the fold line, towards one corner
            lift = 0.0005 + d * d * 0.62 * min(w, h)                       # a curled corner 5 to 15 mm off the face, no more
            back = d * 0.4 * min(w, h)
            V.append(tuple(c + rt * (x - back) + upv * (y - back) + nrm * lift))
    for i in range(nu - 1):
        for j in range(nv - 1):
            p = i * nv + j
            F.append((p, p + nv, p + nv + 1, p + 1))
    o = S._obj(name, V, F, mat, smooth=True)
    S._blob(name + "_glue", c + rt * (w * 0.33) + upv * (h * 0.33), nrm, (w * 0.22, h * 0.2), S.M("glue"), seed, lift=0.0002)
    return o


def build_stickers(S, frame, N):
    """seven printed things with invented words (the kit sets the type), three old ones half peeled"""
    col, n = S._col(), 0
    ak, at = Vector(N["AkR"]), Vector(N["AtR"])
    ax = (at - ak).normalized()
    face = _perp(ax, (-0.85, 0.5, 0.1))                                    # the side of the right A-leg that looks at the lens
    jobs = [
        ("sticker_scrut", 'wrap', STICKER_WORDS["scrut"], dict(at=tuple(ak + (at - ak) * 0.885), axis=tuple(ax), around=S.D + .001, normal=tuple(face), size=(.062, .060),
                                                                color=(.80, .42, .03), ink=(.02, .02, .02))),
        ("sticker_barcode", 'wrap', STICKER_WORDS["barcode"], dict(at=tuple(ak + (at - ak) * 0.80), axis=tuple(ax), around=S.D + .001, normal=tuple(face), size=(.085, .034),
                                                                    code='bar')),
        ("sticker_noise", 'sticker', STICKER_WORDS["noise"], dict(at=(0.842, -S.HALF + 0.0008, S.GB[1] - 0.08), normal=(0, 1, 0), turn=4.0, size=(.055, .04))),
        ("sticker_vent", 'sticker', STICKER_WORDS["vent"], dict(at=(S.VENT_C[0] + 0.115, S.VENT_C[1] + 0.06, S.RZ + 0.0045), normal=(0, 0, -1), turn=186.0, size=(.05, .03), header='NOTICE')),
        ("sticker_ext", 'label', STICKER_WORDS["ext"], dict(at=(0.30, -(W.TUNNEL_HALF_W + 0.0245), W.TUNNEL_TOP_Z - 0.05), normal=(0, -0.94, 0.34), turn=-3.0, size=(.06, .032))),
        ("sticker_seat", 'label', STICKER_WORDS["seat"], dict(at=(W.CODRIVER_SEAT_H[0] - 0.212, W.CODRIVER_SEAT_H[1] + 0.05, 0.86), normal=(1, 0, 0.15), turn=2.0, size=(.07, .035))),
        ("sticker_jack", 'sticker', STICKER_WORDS["tow"], dict(at=(0.60, -S.HALF + 0.0008, 0.215), normal=(0, 1, 0), turn=-2.0, size=(.06, .022))),
    ]
    for name, kind, text, kw in jobs:
        try:
            o = parts.mark(kind, text, name=S.P_ + name, collection=col, seed=SEED + n, **kw)
            n += 1
        except Exception as e:
            S._log("sticker %s failed: %r" % (name, e))
    S._REPORT["stickers"] = n
    # half peeled: on the right door top by the pillar, on the header, on the tunnel
    _peeled(S, "sticker_peeled_0", (0.56, -(S.HALF + 0.030), S.BELT_Z + 0.0004), (0, 0, 1), (1, 0.15, 0), 0.07, 0.045, S.M("sticker_old"), 1)
    up, nrm = Vector(W.GLASS_UP), Vector(W.GLASS_NORMAL)
    _peeled(S, "sticker_peeled_1", Vector((S.GT[0], -0.36, S.GT[1])) + up * 0.058 - nrm * 0.071, tuple(-nrm * 0.75 - up * 0.66), (0, 1, 0), 0.05, 0.06, S.M("sticker_old"), 2, curl=0.8)
    _peeled(S, "sticker_peeled_2", (0.52, -0.045, W.TUNNEL_TOP_Z + 0.022), (-0.29, 0, 0.957), (0.2, 1, 0), 0.045, 0.06, S.M("sticker_old"), 3, curl=0.5)
    S._REPORT["peeled"] = 3


def _open1d(v, zs, r):

    n = len(zs)
    e, o = np.empty(n), np.empty(n)
    for i in range(n):
        d = zs - zs[i]
        m = np.abs(d) <= r
        e[i] = np.min(v[m] - np.sqrt(np.maximum(0.0, r * r - d[m] ** 2)))
    for i in range(n):
        d = zs - zs[i]
        m = np.abs(d) <= r
        o[i] = np.max(e[m] + np.sqrt(np.maximum(0.0, r * r - d[m] ** 2)))
    return np.minimum(o, v)


def _gauss1d(v, zs, sigma):
    out = np.empty(len(zs))
    for i in range(len(zs)):
        w = np.exp(-0.5 * ((zs - zs[i]) / sigma) ** 2)
        out[i] = float(np.sum(w * v) / np.sum(w))
    return out


def _scratched(m, amount=0.20):

    if m.get("r2_scratched"):
        return m
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nrm = b.inputs["Normal"].links[0].from_socket if b.inputs["Normal"].links else None
    rgh = b.inputs["Roughness"].links[0].from_socket if b.inputs["Roughness"].links else None
    for rot, sc, th0 in (((0.0, 0.42, 0.0), 1.0, 0.60), ((0.3, -0.85, 0.0), 1.5, 0.64), ((0.0, 1.35, 0.4), 0.7, 0.66)):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = rot
        mp.inputs["Scale"].default_value = (5.0 * sc, 700.0 * sc, 700.0 * sc)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        no = nt.nodes.new("ShaderNodeTexNoise")
        no.inputs["Scale"].default_value = 1.0
        no.inputs["Detail"].default_value = 2.0
        nt.links.new(mp.outputs["Vector"], no.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = th0
        mr.inputs["From Max"].default_value = th0 + 0.06
        nt.links.new(no.outputs["Fac"], mr.inputs["Value"])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.invert = True
        bp.inputs["Strength"].default_value = amount
        bp.inputs["Distance"].default_value = 0.0002
        nt.links.new(mr.outputs["Result"], bp.inputs["Height"])
        if nrm is not None:
            nt.links.new(nrm, bp.inputs["Normal"])
        nrm = bp.outputs["Normal"]
        if rgh is not None:
            ad = nt.nodes.new("ShaderNodeMath")
            ad.operation = 'MULTIPLY_ADD'
            ad.inputs[1].default_value = 0.14
            ad.use_clamp = True
            nt.links.new(mr.outputs["Result"], ad.inputs[0])
            nt.links.new(rgh, ad.inputs[2])
            rgh = ad.outputs[0]
    nt.links.new(nrm, b.inputs["Normal"])
    if rgh is not None:
        nt.links.new(rgh, b.inputs["Roughness"])
    m["r2_scratched"] = 1
    return m


def _round_pad_ends(o, p0, p1, taper=0.016, shrink=0.34):

    if o is None or getattr(o, "type", None) != 'MESH':
        return
    ax = (p1 - p0).normalized()
    L = (p1 - p0).length
    Mw = o.matrix_basis.copy()
    Mi = Mw.inverted()
    for v in o.data.vertices:
        w = Mw @ v.co
        d = (w - p0).dot(ax)
        e = min(d, L - d)
        if e < taper:
            k = 1.0 - shrink * (1.0 - max(0.0, e) / taper) ** 2
            radial = (w - p0) - ax * d
            v.co = Mi @ (p0 + ax * d + radial * k)
    o.data.update()


def _foam_sleeve(S, name, a, b, t0, t1, rp, mat, seed, slit_toward, twist, tie_d, offset, phase):

    rnd = random.Random(seed)
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    ax = (b - a).normalized()
    u = _perp(ax, slit_toward)
    v = ax.cross(u)
    rel = np.concatenate([np.linspace(-0.26, 0.26, 19), np.linspace(0.26, 2 * math.pi - 0.26, 46)[1:-1]])
    ln = (t1 - t0) * L
    n_len = max(24, int(ln / 0.0035))
    cut0, cut1 = rnd.uniform(-0.05, 0.05) * 3.2, rnd.uniform(-0.07, 0.07) * 2.6
    secs = []
    for i in range(n_len + 1):
        f = i / n_len
        d = t0 * L + ln * f
        e = min(f, 1.0 - f) * ln
        rr = rp - 0.0050 * max(0.0, 1.0 - e / 0.0075) ** 2
        for tp in tie_d:
            rr -= 0.0030 * math.exp(-((d - tp) / 0.0032) ** 2) + 0.0034 * math.exp(-((d - tp) / 0.010) ** 2)
            rr += 0.0011 * math.exp(-((abs(d - tp) - 0.019) / 0.008) ** 2)
        rr += 0.0009 * math.sin(d * 55.0 + phase * 3.0) * min(1.0, e / 0.01)   # a length of foam is never a turned cylinder
        ph0 = twist * (f - 0.5) + 0.05 * math.sin(f * 7.0 + phase)
        oa = phase + 0.8
        c = a + ax * d + (u * math.cos(oa) + v * math.sin(oa)) * offset
        ring = []
        for q in rel:
            ang = ph0 + q
            dq = q if q < math.pi else q - 2 * math.pi
            r = rr * (1.0 - 0.035 * math.sin(ang + phase) ** 2) + 0.0005 * math.sin(3 * ang + f * 9.0 + phase)
            r -= 0.0070 * math.exp(-(dq / 0.055) ** 2)                             # the slit
            r += 0.0009 * math.exp(-((abs(dq) - 0.13) / 0.06) ** 2)                # its lips stand a little proud
            skew = (cut0 * (1.0 - f) + cut1 * f) * math.cos(ang) * rr * max(0.0, 1.0 - e / 0.02)
            ring.append(tuple(c + ax * skew + (u * math.cos(ang) + v * math.sin(ang)) * r))
        secs.append(ring)
    o = S._loft(name, secs, mat, caps=True, smooth=True)
    try:
        o.data.materials.append(S.M("foam_core"))
        for pl in list(o.data.polygons)[-2:]:
            pl.material_index = 1
            pl.use_smooth = False
    except Exception as e_:
        S._log("foam core of %s: %r" % (name, e_))
    return o


def _weld_ring(S, name, node, t_main, m, r, mat, seed):

    rnd = random.Random(seed)
    node, tA, m = Vector(node), _unit(t_main), _unit(m)
    e1 = _perp(m, tA)
    e2 = m.cross(e1)
    mp = m - tA * m.dot(tA)
    pts, rad = [], []
    n = 220
    for i in range(n + 1):
        ph = 2 * math.pi * i / n
        w = (e1 * math.cos(ph) + e2 * math.sin(ph)) * (r + 0.0006)
        wp = w - tA * w.dot(tA)
        A, B, C = mp.dot(mp), 2 * wp.dot(mp), wp.dot(wp) - (r + 0.0006) ** 2
        disc = B * B - 4 * A * C
        if A < 1e-9 or disc < 0:
            continue
        t = (-B + math.sqrt(disc)) / (2 * A)
        pts.append(node + w + m * t)
        rad.append(0.0043 * (1.0 + 0.24 * math.sin(i * 2 * math.pi / 3.2) + 0.12 * rnd.uniform(-1, 1)))
    if len(pts) < 20:
        raise ValueError("no saddle line")
    return S._tube(name, pts, rad, mat, n=8, caps=False)


def _twill(m, cell=0.0019):

    if m.get("r2_twill"):
        return m
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0.0, 0.785, 0.0)
    mp.inputs["Scale"].default_value = (1.0 / cell, 0.0, 1.0 / cell)       # laid on the flank, not cut through it
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    wn = nt.nodes.new("ShaderNodeTexNoise")                                # the cloth is pulled out of true over the wing: the ribs wander
    wn.inputs["Scale"].default_value = 9.0
    wn.inputs["Detail"].default_value = 1.0
    nt.links.new(tc.outputs["Object"], wn.inputs["Vector"])
    wv = nt.nodes.new("ShaderNodeVectorMath"); wv.operation = 'MULTIPLY_ADD'
    wv.inputs[1].default_value = (2.4, 0.0, 2.4)
    nt.links.new(wn.outputs["Color"], wv.inputs[0])
    nt.links.new(mp.outputs["Vector"], wv.inputs[2])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(wv.outputs[0], sep.inputs[0])

    def math_(op, a, b_=None, clamp=False):
        nd = nt.nodes.new("ShaderNodeMath"); nd.operation = op; nd.use_clamp = clamp
        for k, x in enumerate((a, b_)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                nd.inputs[k].default_value = x
            else:
                nt.links.new(x, nd.inputs[k])
        return nd.outputs[0]
    fu, fv = math_('FLOOR', sep.outputs["X"]), math_('FLOOR', sep.outputs["Z"])
    over = math_('LESS_THAN', math_('FLOORED_MODULO', math_('ADD', fu, fv), 4.0), 1.5)       # 1: the tow that runs along Z lies on top here
    gu = math_('LESS_THAN', math_('FRACT', sep.outputs["X"]), 0.11)       # the resin line beside a tow, across its run
    gv = math_('LESS_THAN', math_('FRACT', sep.outputs["Z"]), 0.11)
    gap = nt.nodes.new("ShaderNodeMix"); gap.data_type = 'FLOAT'
    nt.links.new(over, gap.inputs["Factor"]); nt.links.new(gv, gap.inputs["A"]); nt.links.new(gu, gap.inputs["B"])
    pn = nt.nodes.new("ShaderNodeTexNoise")                                # where the lay-up shows more and where the gel coat hides it
    pn.inputs["Scale"].default_value = 17.0
    pn.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], pn.inputs["Vector"])
    show = nt.nodes.new("ShaderNodeMapRange")
    show.inputs["From Min"].default_value = 0.30
    show.inputs["From Max"].default_value = 0.72
    show.inputs["To Min"].default_value = 0.25
    show.inputs["To Max"].default_value = 1.0
    nt.links.new(pn.outputs["Fac"], show.inputs["Value"])
    tone = nt.nodes.new("ShaderNodeMapRange")                              # the two directions of tow
    tone.inputs["To Min"].default_value = -0.16
    tone.inputs["To Max"].default_value = 0.30
    nt.links.new(over, tone.inputs["Value"])
    lum = math_('ADD', math_('MULTIPLY', math_('SUBTRACT', tone.outputs["Result"], math_('MULTIPLY', gap.outputs["Result"], 0.30)), show.outputs["Result"]), 1.0)
    if b.inputs["Base Color"].links:
        col = b.inputs["Base Color"].links[0].from_socket
        gr = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(lum, gr.inputs["Red"])
        nt.links.new(lum, gr.inputs["Green"])
        nt.links.new(math_('MULTIPLY', lum, 0.90), gr.inputs["Blue"])
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
        mx.inputs["Factor"].default_value = 1.0
        nt.links.new(col, mx.inputs["A"])
        nt.links.new(gr.outputs[0], mx.inputs["B"])
        nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
    if b.inputs["Roughness"].links:
        rg = b.inputs["Roughness"].links[0].from_socket
        nt.links.new(math_('ADD', math_('MULTIPLY', math_('MULTIPLY', over, show.outputs["Result"]), 0.08), rg, clamp=True), b.inputs["Roughness"])
    m["r2_twill"] = 1
    return m


def _woven(m, pitch=0.00075):

    if m.get("r2_woven"):
        return m
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    k = 2.0 * math.pi / pitch
    yz = nt.nodes.new("ShaderNodeMath"); yz.operation = 'ADD'
    nt.links.new(sep.outputs["Y"], yz.inputs[0]); nt.links.new(sep.outputs["Z"], yz.inputs[1])
    outs = []
    for src, kk in ((sep.outputs["X"], k), (yz.outputs[0], k * 0.74)):
        mu = nt.nodes.new("ShaderNodeMath"); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = kk
        nt.links.new(src, mu.inputs[0])
        si = nt.nodes.new("ShaderNodeMath"); si.operation = 'SINE'
        nt.links.new(mu.outputs[0], si.inputs[0])
        outs.append(si.outputs[0])
    pr = nt.nodes.new("ShaderNodeMath"); pr.operation = 'MULTIPLY'
    nt.links.new(outs[0], pr.inputs[0]); nt.links.new(outs[1], pr.inputs[1])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.55
    bp.inputs["Distance"].default_value = 0.00025
    nt.links.new(pr.outputs[0], bp.inputs["Height"])
    if b.inputs["Normal"].links:
        nt.links.new(b.inputs["Normal"].links[0].from_socket, bp.inputs["Normal"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    if b.inputs["Base Color"].links:
        col = b.inputs["Base Color"].links[0].from_socket
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = -1.0
        mr.inputs["To Min"].default_value = 0.72
        mr.inputs["To Max"].default_value = 1.25
        nt.links.new(pr.outputs[0], mr.inputs["Value"])
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
        mx.inputs["Factor"].default_value = 1.0
        nt.links.new(col, mx.inputs["A"])
        gr = nt.nodes.new("ShaderNodeCombineColor")
        for nm in ("Red", "Green", "Blue"):
            nt.links.new(mr.outputs["Result"], gr.inputs[nm])
        nt.links.new(gr.outputs[0], mx.inputs["B"])
        nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
    m["r2_woven"] = 1
    return m


def _seat_dress(S, name, flank_pt, zs, tip_n, hwo, hw_l, bulge, hip):

    hx, hy, hz = hip
    s, e, rnd = -1, 0.0012, random.Random(SEED + 900)
    # the cloth: from the tip's face round the lip and 28 mm back along the flank, its hem turned under
    V, F = [], []
    rows = list(zs)                                                       # the shell's own stations: on fewer the gel coat came through the cloth at the rounded corner
    backs = (0.0035, 0.009, 0.015, 0.021, 0.0262, 0.0275)
    for dz in rows:
        tip, ho, hw = float(np.interp(dz, zs, tip_n)), float(np.interp(dz, zs, hwo)), float(np.interp(dz, zs, hw_l))
        rl = min(0.005, 0.8 * (ho - hw))
        cx, cy = tip - rl, hy + s * (ho - rl)
        wob = 0.0012 * math.sin(dz * 61.0) + 0.0008 * math.sin(dz * 173.0 + 1.0)      # a hand-sewn hem is not a ruled line
        for a in (0.0, 22.5, 45.0, 67.5, 90.0):
            V.append((cx + (rl + e) * math.cos(math.radians(a)), cy + s * (rl + e) * math.sin(math.radians(a)), hz + dz))
        for k, bk in enumerate(backs):
            last = k == len(backs) - 1
            p = flank_pt(dz, bk + (wob if k >= 3 else 0.0), s, lift=0.0001 if last else e * (1.0 + 0.25 * math.sin(dz * 240.0 + k)))
            V.append(tuple(p))
    nc = 5 + len(backs)
    for i in range(len(rows) - 1):
        for j in range(nc - 1):
            a = i * nc + j
            F.append((a, a + nc, a + nc + 1, a + 1))
    S._obj(name + "_cover_wrap", V, F, _woven(S.M("seat_cover")), smooth=True)
    # the seam: a row of stitches 6 mm inside the hem, two of them gone
    V, F = [], []
    for row in (0.0205, 0.0145):
      dz = -0.06 + row
      while dz < 0.80:
        ln = rnd.uniform(0.0026, 0.0032)
        if rnd.random() > 0.04:
            bk = row + 0.0012 * math.sin(dz * 61.0) + rnd.uniform(-0.0003, 0.0003)
            p0, p1 = flank_pt(dz, bk, s, lift=e + 0.00035), flank_pt(dz + ln, bk + rnd.uniform(-0.0002, 0.0002), s, lift=e + 0.00035)
            w = Vector((0.00045, 0, 0))
            n0 = len(V)
            V += [tuple(p0 - w), tuple(p0 + w), tuple(p1 + w), tuple(p1 - w)]
            F.append((n0, n0 + 3, n0 + 2, n0 + 1))
        dz += ln + rnd.uniform(0.0011, 0.0016)
    S._obj(name + "_cover_stitches", V, F, S.M("thread"), smooth=False)
    # the gel coat rubbed dull where belts and overalls drag over the wing (primer list): soft-edged, a shade lighter, no more
    for i, (dzq, bk, sz_) in enumerate(((0.470, 0.058, (0.021, 0.0090)), (0.452, 0.040, (0.013, 0.0086)), (0.488, 0.105, (0.026, 0.0095)))):
        S._blob(name + "_rub_%d" % i, flank_pt(dzq, bk, s), (0, s, 0.05), sz_, S.M("gel_rub"), SEED + 910 + i, lift=0.0004, rough=0.5, n=22,
                tangent=(1.0, 0.0, -0.35 + 0.3 * i))
    # dried flecks thrown up from the floor, and dust
    for i in range(7):
        dzq, bk = rnd.uniform(0.33, 0.47), rnd.uniform(0.035, 0.16)
        r0 = rnd.uniform(0.0008, 0.0026)
        S._blob(name + "_fleck_%d" % i, flank_pt(dzq, bk, s), (0, s, 0), (r0, r0 * rnd.uniform(0.6, 1.5)), S.M("mud_pale" if i % 3 == 0 else "mud"), SEED + 930 + i,
                dome=r0 * 0.3, n=14, rough=0.35)
    S._REPORT["seat_dress"] = 1


# =================================================================================================================
def _seat(S, name, hip, wing_front_x=None, seed=0, dress=False):
    """a winged composite bucket seat: shell lofted up the back, cloth facing, head wings lined with granular foam,
    harness slots, side mounts on the floor"""
    hx, hy, hz = hip
    shell, cloth, foam = S.M("seat_shell"), S.M("seat_cloth"), S.M("seat_foam")
    # height stations up the back: (z above hip, half width, wing depth forward, shell back offset)
    st = [(-0.10, 0.20, 0.30, 0.0), (0.00, 0.205, 0.30, 0.0), (0.10, 0.20, 0.20, 0.0), (0.22, 0.20, 0.15, 0.0), (0.34, 0.215, 0.17, 0.0),
          (0.44, 0.235, 0.20, 0.0), (0.50, 0.235, 0.18, 0.0), (0.545, 0.19, 0.10, 0.0), (0.60, 0.165, 0.12, 0.0), (0.66, 0.175, 0.15, 0.0),
          (0.74, 0.175, 0.15, 0.0), (0.80, 0.16, 0.12, 0.0), (0.83, 0.12, 0.05, 0.0)]


    sz = np.array([a[0] for a in st]); shw = np.array([a[1] for a in st])
    swd = []
    for dz, hw, wd, _ in st:
        xb = hx - 0.135 - 0.136 * dz
        if wing_front_x is not None and dz > 0.52:
            wd = min(wd, max(0.03, wing_front_x - xb))                     # head wings kept short of the lens's view
        swd.append(wd)
    zs = np.unique(np.concatenate([np.arange(sz[0], sz[-1] + 1e-9, 0.006), sz]))
    hw_l, wd_l = np.interp(zs, sz, shw), np.interp(zs, sz, np.array(swd))
    xb_a = hx - 0.135 - 0.136 * zs
    tip_l = xb_a + wd_l
    tip_n = _gauss1d(_open1d(tip_l, zs, 0.050), zs, 0.005)
    tip_n = tip_n - max(0.0, float(np.max(tip_n - tip_l))) - 0.0015
    th = 0.012
    hwo = np.maximum(_gauss1d(_open1d(hw_l, zs, 0.045), zs, 0.008) + th, hw_l + 0.005)
    K = 7

    def bulge(dzq):
        return 0.007 * (0.35 + 0.65 * math.sin(math.pi * min(1.0, max(0.0, (dzq - sz[0]) / (sz[-1] - sz[0])))) ** 0.5)

    def flank_pt(dzq, back, s=-1, lift=0.0):
        """a point on the outer flank of the wing on side s: at height dzq over the hip, `back` metres behind the lip"""
        tip, ho, hw = float(np.interp(dzq, zs, tip_n)), float(np.interp(dzq, zs, hwo)), float(np.interp(dzq, zs, hw_l))
        xb = hx - 0.135 - 0.136 * dzq
        rl = min(0.005, 0.8 * (ho - hw))
        x0, x1 = tip - rl, xb - 0.03
        t = min(1.0, max(0.0, back / max(1e-6, x0 - x1)))
        return Vector((x0 + (x1 - x0) * t, hy + s * (ho + bulge(dzq) * math.sin(math.pi * t) ** 0.8 + lift), hz + dzq))

    secs_out = []
    for i, dz in enumerate(zs):
        z, xb, tip, hw, ho = hz + dz, xb_a[i], tip_n[i], hw_l[i], hwo[i]
        rl = min(0.005, 0.8 * (ho - hw))
        bl = bulge(dz)

        def side(s):
            pts = []
            cx, cy = tip - rl, hy + s * (ho - rl)
            for a in (0.0, 30.0, 60.0, 90.0):
                pts.append((cx + rl * math.cos(math.radians(a)), cy + s * rl * math.sin(math.radians(a))))
            x0, x1 = tip - rl, xb - 0.03
            for k in range(1, K + 1):
                t = k / K
                pts.append((x0 + (x1 - x0) * t, hy + s * (ho + bl * math.sin(math.pi * t) ** 0.8)))
            pts.append((xb - 0.058, hy + s * (ho - th) * 0.90))
            pts.append((xb - 0.075, hy + s * (ho - th) * 0.6))
            return pts
        outer = side(-1) + [(xb - 0.085, hy)] + side(1)[::-1]
        inner = [(tip, hy + hw), (xb + 0.01, hy + hw - 0.01), (xb - 0.02, hy + hw * 0.55), (xb - 0.03, hy), (xb - 0.02, hy - hw * 0.55),
                 (xb + 0.01, hy - hw + 0.01), (tip, hy - hw)]
        secs_out.append([(x, y, z) for x, y in outer + inner])
    o = S._loft(name + "_shell", secs_out, _scratched(_twill(S.M("seat_gel"))) if dress else shell, smooth=True)
    S._bevel(o, 0.003)
    try:
        o.data.set_sharp_from_angle(angle=math.radians(50.0))
    except Exception as e:
        S._log("seat shell: sharp edges by angle failed: %r" % (e,))
    if dress:
        S._part("seat_dress", _seat_dress, S, name, flank_pt, zs, tip_n, hwo, hw_l, bulge, (hx, hy, hz))
    # the cushion and the thigh bolsters
    S._box(name + "_base", (hx - 0.14, hy - 0.215, hz - 0.20), (hx + 0.36, hy + 0.215, hz - 0.085), shell, bevel=0.012)
    S._box(name + "_cushion", (hx - 0.10, hy - 0.15, hz - 0.085), (hx + 0.34, hy + 0.15, hz - 0.055), cloth, bevel=0.012)
    for s in (1, -1):
        y0, y1 = sorted((hy + s * 0.155, hy + s * 0.215))
        S._box(name + "_bolster_%d" % (s > 0), (hx - 0.10, y0, hz - 0.085), (hx + 0.35, y1, hz + 0.02), cloth, bevel=0.015)
        # side mount: an alloy bracket bolted to the floor rail
        y0, y1 = sorted((hy + s * 0.222, hy + s * 0.228))
        S._box(name + "_mount_%d" % (s > 0), (hx - 0.12, y0, S.FZ + 0.004), (hx + 0.26, y1, hz - 0.10), S.M("alu"), bevel=0.001)
        S._rivets(name + "_mount_bolts_%d" % (s > 0), [(hx - 0.08, hy + s * 0.2285, hz - 0.14), (hx + 0.20, hy + s * 0.2285, hz - 0.14)], (0, s, 0), 0.007, S.M("zinc"))
        S._box(name + "_rail_%d" % (s > 0), (hx - 0.20, hy + s * 0.225 - 0.02, S.FZ), (hx + 0.30, hy + s * 0.225 + 0.02, S.FZ + 0.03), S.M("white"), bevel=0.002)
    S._REPORT["bolts"] = S._REPORT.get("bolts", 0) + 4
    # back cloth panel and the head lining of granular foam
    S._box(name + "_back_cloth", (hx - 0.165, hy - 0.16, hz + 0.02), (hx - 0.150, hy + 0.16, hz + 0.50), cloth, bevel=0.006, rot=Matrix.Rotation(-0.135, 3, 'Y'),
           pivot=(hx - 0.16, hy, hz))
    for s in (1, -1):
        xb = hx - 0.135 - 0.136 * 0.70
        wf = 0.15 if wing_front_x is None else max(0.03, wing_front_x - xb)
        y0, y1 = sorted((hy + s * 0.150, hy + s * 0.172))
        S._box(name + "_head_foam_%d" % (s > 0), (xb, y0, hz + 0.60), (xb + wf - 0.008, y1, hz + 0.81), foam, bevel=0.006)
    S._box(name + "_head_foam_back", (hx - 0.135 - 0.136 * 0.70 - 0.012, hy - 0.15, hz + 0.60), (hx - 0.135 - 0.136 * 0.70 + 0.010, hy + 0.15, hz + 0.81), foam, bevel=0.006)
    # harness slots: dark openings with a rubbed edge (two for the shoulders, two at the hips, one between the legs)
    for i, (dy, dz) in enumerate(((-0.085, 0.515), (0.085, 0.515))):
        xb = hx - 0.135 - 0.136 * dz
        S._box(name + "_slot_%d" % i, (xb - 0.09, hy + dy - 0.045, hz + dz - 0.014), (xb - 0.01, hy + dy + 0.045, hz + dz + 0.014), S.M("rubber"), bevel=0.004)
    S._box(name + "_slot_crotch", (hx + 0.12, hy - 0.03, hz - 0.09), (hx + 0.18, hy + 0.03, hz - 0.050), S.M("rubber"), bevel=0.004)
    return o


def build_seats(S, frame, N):
    _seat(S, "seat_driver", W.SEAT_H, wing_front_x=S.SEAT_HEADWING_FRONT_X, seed=1, dress=True)
    _seat(S, "seat_codriver", W.CODRIVER_SEAT_H, wing_front_x=None, seed=2)
    S._REPORT["seats"] = 2


def build_belts(S, frame, N):
    """the empty seat's six-point harness, buckled and lying loose: shoulder belts over the harness bar and down
    the back, lap belts across the cushion, two crotch straps, the round buckle on the cushion"""
    hx, hy, hz = W.CODRIVER_SEAT_H
    web = S.M("web_blue")
    hub = Vector((hx + 0.13, hy + 0.012, hz - 0.045))
    bar = Vector(N["HbR"])
    n = 0
    for i, dy in enumerate((-0.085, 0.085)):
        slot = Vector((hx - 0.135 - 0.136 * 0.515, hy + dy, hz + 0.515))
        pts = [Vector((S.HX + 0.03, hy + dy * 0.8, 0.875)), slot + Vector((-0.06, 0, 0.012)), slot + Vector((0.03, 0, -0.01)),
               slot + Vector((0.075, dy * 0.3, -0.20)), Vector((hx - 0.09, hy + dy * 0.9, hz + 0.06)), Vector((hx + 0.02, hy + dy * 0.6 + 0.02 * i, hz - 0.035)),
               hub + Vector((-0.03, dy * 0.25, 0.006))]
        S._ribbon("belt_shoulder_%d" % i, S._smooth_path(pts, 6), 0.075, (0, 1, 0), web, twist=0.25 * (1 if i else -1))
        # wrapped round the harness bar
        S._ribbon("belt_bar_wrap_%d" % i, [Vector((S.HX, hy + dy * 0.8, 0.86)) + Vector((math.cos(a), 0, math.sin(a))) * (S.R + 0.002) for a in np.linspace(-0.3, 5.2, 16)],
                  0.075, (0, 1, 0), web)
        S._box("belt_adjuster_%d" % i, (hx - 0.055, hy + dy * 0.9 - 0.045, hz + 0.075), (hx - 0.015, hy + dy * 0.9 + 0.045, hz + 0.087), S.M("alu"), bevel=0.002,
               rot=Matrix.Rotation(0.9, 3, 'Y'))
        n += 1
    for i, s in enumerate((-1, 1)):
        pts = [Vector((hx - 0.07, hy + s * 0.24, hz - 0.17)), Vector((hx - 0.02, hy + s * 0.215, hz + 0.03)), Vector((hx + 0.05, hy + s * 0.13, hz - 0.02)),
               hub + Vector((0.0, s * 0.03, 0.004))]
        S._ribbon("belt_lap_%d" % i, S._smooth_path(pts, 6), 0.05, (1, 0, 0), web, twist=0.3 * s)
        pts = [Vector((hx + 0.15, hy + s * 0.02, hz - 0.085)), Vector((hx + 0.17, hy + s * 0.03, hz - 0.045)), hub + Vector((0.03, s * 0.012, 0.004))]
        S._ribbon("belt_crotch_%d" % i, S._smooth_path(pts, 5), 0.044, (0, 1, 0), S.M("web_black"))
        n += 2
    try:
        parts.buckle('rotary', width=.05, points=6, at=tuple(hub), normal=(0.1, 0, 1), turn=20.0, name=S.P_ + "belt_buckle", collection=S._col())
    except Exception as e:
        S._log("buckle failed: %r" % (e,))
        S._disc("belt_buckle", hub, (0.1, 0, 1), 0.036, 0.018, S.M("alu"), n=24)
    # yellow woven labels high on the shoulder belts
    for i, dy in enumerate((-0.085, 0.085)):
        slot = Vector((hx - 0.135 - 0.136 * 0.515, hy + dy, hz + 0.515))
        S._box("belt_label_%d" % i, tuple(slot + Vector((0.052, -0.02, -0.11))), tuple(slot + Vector((0.054, 0.02, -0.07))), S.M("tape_yellow"), bevel=0)
    S._REPORT["harness"] = 1


def build_footwell(S, frame, N):
    """the co-driver's inclined drilled footrest plate, a heel bar, the hand-held extinguisher beside the tunnel, the rag"""
    col = S._col()
    # footrest: an alloy plate with rows of swaged holes, inclined on the toe board, on two folded brackets
    cx, cy = 0.80, -0.47
    nrm = Vector((-0.80, 0.0, 0.60)).normalized()
    c = Vector((cx, cy, S.FZ + 0.115))
    holes = [(x, y, .022, 'swage') for x in np.arange(-0.12, 0.121, 0.06) for y in np.arange(-0.07, 0.071, 0.07)]
    try:
        pl = parts.plate(size=(.36, .24), thickness=.003, holes=holes, corner=.012, material='alu', at=tuple(c), normal=tuple(nrm), turn=90.0,
                         name=S.P_ + "footrest_plate", collection=col)
        for sl in pl.material_slots:                                        # a used plate: dull, with the boots' dirt on it
            sl.material = S.M("alu_dull")
        try:
            f = parts.fasten(pl, 'corners', size='M6', head='button', seed=SEED, collection=col)
            S._REPORT["bolts"] = S._REPORT.get("bolts", 0) + 4
        except Exception as e:
            S._log("footrest fasten failed: %r" % (e,))
    except Exception as e:
        S._log("footrest plate (kit) failed: %r" % (e,))
        S._box("footrest_plate", (cx - 0.09, cy - 0.21, S.FZ + 0.02), (cx + 0.09, cy + 0.21, S.FZ + 0.024), S.M("alu"), rot=Matrix.Rotation(-0.93, 3, 'Y'))
    S._REPORT["footrest"] = 1
    for i, dy in enumerate((-0.15, 0.15)):
        S._box("footrest_bracket_%d" % i, (cx - 0.07, cy + dy - 0.015, S.FZ), (cx - 0.067, cy + dy + 0.015, S.FZ + 0.075), S.M("alu"), bevel=0.0008)
    S._tube("heel_bar", [(0.60, cy - 0.17, S.FZ + 0.022), (0.60, cy + 0.17, S.FZ + 0.022)], 0.011, S.M("alu"), n=12)
    # the driver's side has a plain plate too (hardly seen behind the wheel and the legs)
    S._box("footrest_driver", (0.74, 0.50, S.FZ + 0.02), (0.92, 0.66, S.FZ + 0.024), S.M("alu_dull"), rot=Matrix.Rotation(-0.93, 3, 'Y'), bevel=0.001)
    # the extinguisher: the kit's hand-held bottle lying in its bracket along the tunnel's right flank, valve forward,
    # under two steel bands (it lies in the bottom of the frame under the dash)
    ey = -(W.TUNNEL_HALF_W + 0.095)
    try:
        parts.stock('extinguisher', at=(0.57, ey, S.FZ + 0.001), normal=(0, 0, 1), turn=-90.0, d=.105, height=.33,
                    name=S.P_ + "extinguisher", collection=col)
    except Exception as e:
        S._log("extinguisher (kit) failed: %r" % (e,))
        S._tube("extinguisher", [(0.40, ey, S.FZ + 0.058), (0.70, ey, S.FZ + 0.058)], 0.052, S.M("red"), n=24)
        S._tube("extinguisher_neck", [(0.70, ey, S.FZ + 0.058), (0.75, ey, S.FZ + 0.058)], 0.016, S.M("zinc"), n=12)
    for i, x in enumerate((0.47, 0.63)):
        S._ribbon("extinguisher_band_%d" % i, [Vector((x, ey, S.FZ + 0.0585)) + Vector((0, math.cos(a_), math.sin(a_))) * 0.0548 for a_ in np.linspace(-0.6, math.pi + 0.6, 16)],
                  0.018, (1, 0, 0), S.M("zinc"), thick=0.001)
    S._REPORT["extinguisher"] = 1
    # the rag: stuffed between the driver's seat and the tunnel
    hx, hy, hz = W.SEAT_H
    S._blob("rag", (hx + 0.16, 0.135, S.FZ + 0.035), (0.15, -0.3, 1), (0.085, 0.035), S.M("rag"), SEED + 5, dome=0.075, n=22, rough=0.6)
    S._blob("rag_fold", (hx + 0.24, 0.128, S.FZ + 0.02), (0.4, -0.5, 1), (0.05, 0.03), S.M("rag"), SEED + 6, dome=0.045, n=18, rough=0.7)
    S._REPORT["rag"] = 1


def build_vent(S, frame, N):
    """the roof vent: a riveted frame under the skin and a flap on a hinge, a little open, with its pull knob"""
    cx, cy = S.VENT_C
    z = S.RZ + 0.027
    dark, alu = S.M("plastic"), S.M("alu_dark")
    w, l, h = 0.105, 0.075, 0.022
    for nm, lo, hi in (("f", (cx + l, cy - w, z - h), (cx + l + 0.008, cy + w, z)), ("r", (cx - l - 0.008, cy - w, z - h), (cx - l, cy + w, z)),
                       ("a", (cx - l, cy - w - 0.008, z - h), (cx + l, cy - w, z)), ("b", (cx - l, cy + w, z - h), (cx + l, cy + w + 0.008, z))):
        S._box("vent_frame_" + nm, lo, hi, alu, bevel=0.0015)
    S._box("vent_flap", (cx - l + 0.004, cy - w + 0.004, z - h - 0.004), (cx + l - 0.004, cy + w - 0.004, z - h), dark, bevel=0.002,
           rot=Matrix.Rotation(0.08, 3, 'Y'), pivot=(cx - l, cy, z - h))
    S._tube("vent_hinge", [(cx - l + 0.002, cy - w + 0.01, z - h - 0.002), (cx - l + 0.002, cy + w - 0.01, z - h - 0.002)], 0.004, S.M("zinc"), n=8)
    S._tube("vent_knob", [(cx + l - 0.02, cy, z - h - 0.014), (cx + l - 0.02, cy, z - h - 0.040)], [0.004, 0.009], dark, n=10)
    pts = [(cx + sx * (l + 0.004), cy + y, z - h - 0.0002) for sx in (-1, 1) for y in (-0.08, -0.027, 0.027, 0.08)] + \
          [(cx + x, cy + sy * (w + 0.004), z - h - 0.0002) for sy in (-1, 1) for x in (-0.05, 0.0, 0.05)]
    S._rivets("vent_rivets", pts, (0, 0, -1), 0.0042)
    S._REPORT["bolts"] = S._REPORT.get("bolts", 0) + len(pts)
    S._REPORT["vent"] = 1


def build_mount(S, frame, N):
    """the camera's own mount: a clamp on the right roof diagonal, a ball joint at MOUNT_JOINT, the arm that swings
    with the data (my object tracks RIG_mount; nothing of the rig is touched), and the camera's body on RIG_mount,
    hidden from the lens it carries"""
    col = S._col()
    j = Vector(W.MOUNT_JOINT)
    a, b = Vector(N["Hm"]), Vector(N["AtR"])
    ax = (b - a).normalized()
    t = max(0.03, min(0.97, (j - a).dot(ax) / (b - a).length))
    c = a + (b - a) * t
    try:
        parts.tube_clamp(tuple(c), tuple(ax), diameter=S.D, width=.03, fastener='M6', material='alu', color='black', up=(0, 0, -1), liner=True,
                         name=S.P_ + "mount_clamp", collection=col)
    except Exception as e:
        S._log("mount clamp (kit) failed: %r" % (e,))
        S._tube("mount_clamp", [c - ax * 0.016, c + ax * 0.016], S.D / 2 + 0.008, S.M("alu_dark"), n=20)
    S._tube("mount_stub", [c + (j - c).normalized() * (S.D / 2 + 0.006), j], 0.007, S.M("alu_dark"), n=12)
    ball = S._tube("mount_ball", [j + Vector((0, 0, 0.016 * math.cos(a_))) for a_ in np.linspace(0.05, math.pi - 0.05, 9)],
                   [0.016 * math.sin(a_) for a_ in np.linspace(0.05, math.pi - 0.05, 9)], S.M("rubber"), n=16)
    rig = bpy.data.objects.get("RIG_mount")
    cam = Vector(W.CAM_POS)
    L = (cam - j).length - 0.030
    arm = S._tube("mount_arm", [(0, 0, 0.012), (0, 0, L * 0.45), (0, 0, L * 0.47), (0, 0, L)], [0.0065, 0.0065, 0.009, 0.009], S.M("alu_dark"), n=12)
    S._tube("mount_arm_knuckle", [(0, -0.014, L * 0.46), (0, 0.014, L * 0.46)], 0.012, S.M("plastic"), n=12).parent = arm
    S._tube("mount_arm_thumbscrew", [(0, 0.014, L * 0.46), (0, 0.030, L * 0.46)], [0.006, 0.010], S.M("plastic"), n=8).parent = arm
    arm.location = j
    arm.rotation_mode = 'QUATERNION'
    arm.rotation_quaternion = (cam - j).to_track_quat('Z', 'Y')
    if rig is not None:
        con = arm.constraints.new('DAMPED_TRACK')                          # my object looks at the rig's; the rig is untouched
        con.target = rig
        con.track_axis = 'TRACK_Z'
        # the camera's body: behind the lens plane, on the mount, never seen by the lens it carries
        body = S._box("camera_body", (-0.036, -0.031, -0.021), (-0.006, 0.031, 0.023), S.M("camera"), bevel=0.003)
        body.parent = rig


        rise = Vector(W.LENS_POS) - cam
        body.location = rise
        body.rotation_euler = (0.0, -W.LENS_PITCH, W.LENS_YAW)
        body.visible_camera = False
        cage_ = S._box("camera_cradle", (-0.040, -0.035, -0.027), (-0.030, 0.035, -0.021), S.M("plastic"), bevel=0.002)
        cage_.parent = rig
        cage_.rotation_euler = (0.0, -W.CAM_PITCH, W.CAM_YAW)
        cage_.visible_camera = False


        from mathutils import Euler
        p0 = Euler((0.0, -W.CAM_PITCH, W.CAM_YAW)).to_matrix() @ Vector((-0.035, 0.0, -0.021))
        p1 = rise + Euler((0.0, -W.LENS_PITCH, W.LENS_YAW)).to_matrix() @ Vector((-0.024, 0.0, -0.021))
        if (p1 - p0).length > 0.004:
            riser = S._tube("mount_riser", [tuple(p0), tuple(p1)], 0.006, S.M("alu_dark"), n=12)
            riser.parent = rig
            riser.visible_camera = False
    S._REPORT["mount"] = 1


# =================================================================================================================
def build_disorder(S, frame, N):
    """what use has left on the shell: mud (wet under rain, dried under a dry sky), paint worn to primer where boots
    and belts rub, touch-up paint of another white, dust and dried mud in the corners"""
    rnd = random.Random(SEED + 70)
    hw = W.TUNNEL_HALF_W
    # --- mud: clods and smears in the footwells, on the sills, on the tunnel's flank by the boots (20)
    places = []
    for i in range(S.N_MUD):
        r = rnd.random()
        if r < 0.45:                                                       # co-driver's footwell and floor (in shot under the dash)
            p, n = (rnd.uniform(0.40, 0.78), rnd.uniform(-0.66, -0.18), S.FZ), (0, 0, 1)
        elif r < 0.60:                                                     # driver's footwell
            p, n = (rnd.uniform(0.35, 0.78), rnd.uniform(0.18, 0.66), S.FZ), (0, 0, 1)
        elif r < 0.80:                                                     # sills
            s = rnd.choice((-1, 1))
            p, n = (rnd.uniform(-0.3, 0.8), s * rnd.uniform(S.HALF + 0.005, S.HALF + 0.05), S.SILL_Z), (0, 0, 1)
        else:                                                              # the tunnel's top, kicked
            p, n = (rnd.uniform(0.30, 0.60), rnd.uniform(-0.07, 0.07), S._floor_z(0.45, 0.0) + 0.0), (-0.29, 0, 0.957)
        if n == (0, 0, 1) and abs(p[1]) < S.HALF:
            p = (p[0], p[1], S._floor_z(p[0], p[1]))
        elif n != (0, 0, 1):
            p = (p[0], p[1], S._floor_z(p[0], p[1]))
        on_tunnel = n != (0, 0, 1)
        if on_tunnel and abs(p[0] - 0.52) < 0.055 and abs(p[1] + 0.045) < 0.055:
            p = (p[0] - 0.10, p[1], S._floor_z(p[0] - 0.10, p[1]))
        clod = rnd.random() < 0.55 and not on_tunnel
        sz = (rnd.uniform(0.010, 0.026), rnd.uniform(0.008, 0.02)) if clod else (rnd.uniform(0.03, 0.08), rnd.uniform(0.015, 0.04))
        if on_tunnel:
            sz = (sz[0] * 0.6, sz[1] * 0.6)
        S._blob("mud_%02d" % i, p, n, sz, S.M("mud" if i % 3 else "mud_pale"), SEED + 100 + i, dome=rnd.uniform(0.003, 0.008) if clod else 0.0010, rough=0.45)
    # --- paint worn to primer, with bare metal in the middle of the worst (12 with the tubes' six: here the flat ones)
    flat = [((0.62, -0.50, None), (0, 0, 1), (0.07, 0.035)), ((0.55, -0.30, None), (0, 0, 1), (0.05, 0.03)), ((0.66, 0.45, None), (0, 0, 1), (0.06, 0.04)),
            ((0.20, -(S.HALF + 0.03), S.SILL_Z), (0, 0, 1), (0.16, 0.022)), ((0.25, S.HALF + 0.03, S.SILL_Z), (0, 0, 1), (0.20, 0.024)),
            ((0.45, 0.02, None), (-0.29, 0, 0.957), (0.06, 0.03))]
    for i, (p, n, sz) in enumerate(flat):
        z = S._floor_z(p[0], p[1]) if p[2] is None else p[2]
        S._blob("worn_primer_%d" % i, (p[0], p[1], z), n, sz, S.M("primer_red"), SEED + 200 + i, lift=0.0004, rough=0.55)
        if i % 2 == 0:
            S._blob("worn_bare_%d" % i, (p[0] + 0.004, p[1], z), n, (sz[0] * 0.45, sz[1] * 0.4), S.M("bare"), SEED + 220 + i, lift=0.0007, rough=0.6)
    # --- touch-up paint of another white, brushed on (6)
    tu = [((0.52, -0.56, None), (0, 0, 1), (0.05, 0.035)), ((0.70, -0.25, None), (0, 0, 1), (0.035, 0.05)), ((0.848, -S.HALF + 0.0003, 0.62), (0, 1, 0), (0.04, 0.03)),
          ((0.10, S.HALF + 0.03, S.SILL_Z), (0, 0, 1), (0.07, 0.02)), ((0.36, -0.06, None), (0, 0, 1), (0.045, 0.03)), ((-0.30, -(hw + 0.20), None), (0, 0, 1), (0.06, 0.04))]
    for i, (p, n, sz) in enumerate(tu):
        z = S._floor_z(p[0], p[1]) if p[2] is None else p[2]
        S._blob("touchup_%d" % i, (p[0], p[1], z), n, sz, S.M("touchup"), SEED + 300 + i, lift=0.0005, rough=0.25)
    # --- dust and dried mud drifted into the corners (10): long thin wedges where floor meets tunnel, sill and toe board
    for i in range(S.N_DUST):
        s = rnd.choice((-1, 1))
        if i % 3 == 0:
            p, sz = (rnd.uniform(-0.6, 0.7), s * (S.HALF - 0.012), S.FZ), (rnd.uniform(0.08, 0.2), 0.012)
        elif i % 3 == 1:
            p, sz = (rnd.uniform(-0.6, 0.6), s * (hw + 0.047), S.FZ), (rnd.uniform(0.08, 0.2), 0.011)
        else:
            p, sz = (S.TOE_X - 0.01, rnd.uniform(0.2, 0.65) * s, S.FZ), (0.016, rnd.uniform(0.06, 0.15))
        S._blob("dust_%02d" % i, p, (0, 0, 1), sz, S.M("dust"), SEED + 400 + i, dome=0.004, rough=0.3)
    S._REPORT.update(mud=S.N_MUD, primer=len(flat) + 6, touchup=len(tu), dust=S.N_DUST)


def build_pillar_trim(S, frame, N):
    """the small made things round the right screen pillar, the nearest of the shell to the lens: door seal, the pillar's
    spot-weld flange, a blanking plug, a tab with the map light's bare bracket, bolts"""
    rub = S.M("rubber")
    for s, k in ((1, "L"), (-1, "R")):
        # the door seal along the pillar's rear edge and across the top of the door opening
        pts = []
        for t in np.linspace(0.02, 1.0, 9):
            g, o, n = S._pillar_frame(s, float(t))
            pts.append(g + o * 0.112 - n * 0.055)
        pts += [Vector((x, s * (S._pane_y(S.RAIL_Z) + 0.006), S.RAIL_Z + 0.002)) for x in np.linspace(0.20, S.B_PILLAR_X + 0.04, 6)]

        wr = random.Random(SEED + (41 if s > 0 else 43))
        pts = [Vector(p) for p in S._smooth_path(pts, 5)]
        ph1, ph2 = wr.uniform(0, 6.28), wr.uniform(0, 6.28)
        for j, p in enumerate(pts):
            f = j / max(1, len(pts) - 1)
            p.y += s * (0.0016 * math.sin(f * 17.0 + ph1) + 0.0009 * math.sin(f * 41.0 + ph2))
            p.x += 0.0012 * math.sin(f * 23.0 + ph2) + 0.0035 * math.exp(-((f - 0.31) / 0.035) ** 2)
        S._tube("door_seal_" + k, pts, [0.008 * (1.0 + 0.07 * math.sin(j * 0.9 + ph1)) for j in range(len(pts))], rub, n=8)
        # spot welds along the pillar's inner flange: shallow dimples, unevenly spaced
        rnd = random.Random(SEED + (11 if s > 0 else 13))
        sp = []
        t = 0.06
        while t < 0.97:
            g, o, n = S._pillar_frame(s, t)
            sp.append(tuple(g + o * 0.040 - n * 0.0815))
            t += rnd.uniform(0.05, 0.085)
        g, o, n = S._pillar_frame(s, 0.5)
        S._rivets("pillar_spotwelds_" + k, sp, tuple(-n * 0.9 - o * 0.3), 0.0035, S.M("dark"))
        # a rubber blanking plug and an empty rivnut in the pillar's flank
        g, o, n = S._pillar_frame(s, 0.34)
        S._disc("pillar_plug_" + k, g + o * 0.085 - n * 0.088, tuple(-n * 0.55 + o * 0.5), 0.011, 0.003, rub, n=14)
        g, o, n = S._pillar_frame(s, 0.63)
        S._rivets("pillar_rivnut_" + k, [tuple(g + o * 0.083 - n * 0.089), tuple(g + o * 0.083 - n * 0.089 + Vector((-0.03, 0, 0.025)))], tuple(-n * 0.55 + o * 0.5), 0.0045, S.M("zinc"))
        S._REPORT["bolts"] = S._REPORT.get("bolts", 0) + 2
        # the anti-glare black was brushed over the body's white: it has chipped at the edges and where things knock it
        nface = 9 if s < 0 else 5
        for i in range(nface):
            t = rnd.uniform(0.08, 0.92)
            g, o, n = S._pillar_frame(s, t)
            w = 1.0 + 0.10 * (1 - t)
            if i % 3 == 0:                                                 # on the narrow inner face
                u = rnd.uniform(0.15, 0.85)
                p = g + o * ((0.060 + (0.022 - 0.060) * u) * w) + n * (-0.092 + (-0.070 + 0.092) * u)
                nn = -o * 0.5 - n * 0.866
            else:                                                          # on the wide face that looks back into the cabin
                u = rnd.choice((0.04, 0.08, 0.5, 0.93, 0.97, rnd.uniform(0.1, 0.9)))
                p = g + o * ((0.060 + (0.108 - 0.060) * u) * w) + n * (-0.092 + (-0.078 + 0.092) * u)
                nn = o * 0.28 - n * 0.96
            ax = (S._pillar_frame(s, 1.0)[0] - S._pillar_frame(s, 0.0)[0]).normalized()
            long = rnd.random() < 0.4
            S._blob("pillar_chip_%s%d" % (k, i), p, nn, (rnd.uniform(0.006, 0.018) if long else rnd.uniform(0.002, 0.006), rnd.uniform(0.0015, 0.004)),
                    S.M("white_clean" if i % 4 else "primer"), SEED + 500 + i + (50 if s > 0 else 0), lift=0.0006, rough=0.7, n=14, tangent=ax)
        # a strip of cloth tape left on the pillar's wide face (it held a lead once), one end lifting
        t0 = 0.40 if s < 0 else 0.66
        pts = []
        for j, tt in enumerate(np.linspace(t0, t0 + 0.085, 6)):
            g, o, n = S._pillar_frame(s, float(tt))
            w = 1.0 + 0.10 * (1 - tt)
            u = 0.45 + 0.05 * j / 5
            pts.append(g + o * ((0.060 + 0.048 * u) * w) + n * (-0.092 + 0.014 * u) + (o * 0.28 - n * 0.96) * (0.0006 + (0.0012 * max(0, j - 3) ** 1.5)))
        g, o, n = S._pillar_frame(s, t0)
        S._ribbon("pillar_tape_" + k, pts, 0.038, o, S.M("tape_grey"), thick=0.0004)
    # a note in marker on masking tape, on the right pillar where the co-driver would read it (tyre pressures of the day)
    try:
        from fitout import panels
        g, o, n = S._pillar_frame(-1, 0.57)
        w = 1.0 + 0.10 * (1 - 0.57)
        nn = (o * 0.28 - n * 0.96).normalized()
        ax = (S._pillar_frame(-1, 1.0)[0] - S._pillar_frame(-1, 0.0)[0]).normalized()
        p = g + o * ((0.060 + 0.048 * 0.52) * w) + n * (-0.092 + 0.014 * 0.52) + nn * 0.0009
        across = nn.cross(ax).normalized()
        note = panels.handwriting("F 1.9  R 1.8", tape_mm=(74.0, 24.0), tape='masking', seed=SEED, seen_m=1.0, name=S.P_ + "pillar_note",
                                  at=tuple(p), normal=tuple(nn), up=tuple(across), turn_deg=3.0, collection=S._col())
        S._REPORT["note"] = 1
    except Exception as e:
        S._log("handwritten note failed: %r" % (e,))
    # where forearms and hands rub the tops of the doors: the black gone dull and grey, two places a side
    for s, k in ((1, "L"), (-1, "R")):
        for i, (x, sz) in enumerate(((0.33, (0.09, 0.012)), (0.02, (0.06, 0.010)))):
            S._blob("door_top_rub_%s%d" % (k, i), (x, s * (S.HALF + 0.030), S.BELT_Z), (0, 0, 1), (sz[0], sz[1] * 1.7), S.M("primer"), SEED + 600 + i, lift=0.0003, rough=0.4)


def _card_rubbed(m):

    if m.get("r2_rubbed"):
        return m
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tc = nt.nodes.new("ShaderNodeTexCoord")
    fac = None
    for rot, sc, lo, hi, amt in (((0.0, 0.05, 0.0), (2.6, 1.0, 70.0), 0.63, 0.76, 0.30), ((0.0, -0.11, 0.0), (5.0, 1.0, 190.0), 0.66, 0.73, 0.42)):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = rot
        mp.inputs["Scale"].default_value = sc
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        no = nt.nodes.new("ShaderNodeTexNoise")
        no.inputs["Scale"].default_value = 1.0
        no.inputs["Detail"].default_value = 3.0
        no.inputs["Roughness"].default_value = 0.6
        nt.links.new(mp.outputs["Vector"], no.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = lo
        mr.inputs["From Max"].default_value = hi
        mr.inputs["To Max"].default_value = amt
        nt.links.new(no.outputs["Fac"], mr.inputs["Value"])
        if fac is None:
            fac = mr.outputs["Result"]
        else:
            mx = nt.nodes.new("ShaderNodeMath"); mx.operation = 'MAXIMUM'
            nt.links.new(fac, mx.inputs[0]); nt.links.new(mr.outputs["Result"], mx.inputs[1])
            fac = mx.outputs[0]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    gate = nt.nodes.new("ShaderNodeMapRange")                              # where a body reaches: from the knee up, most at the elbow
    gate.inputs["From Min"].default_value = 0.50
    gate.inputs["From Max"].default_value = 0.80
    gate.inputs["To Min"].default_value = 0.15
    gate.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["Z"], gate.inputs["Value"])
    mu = nt.nodes.new("ShaderNodeMath"); mu.operation = 'MULTIPLY'; mu.use_clamp = True
    nt.links.new(fac, mu.inputs[0]); nt.links.new(gate.outputs["Result"], mu.inputs[1])
    if b.inputs["Base Color"].links:
        col = b.inputs["Base Color"].links[0].from_socket
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'
        mix.inputs["B"].default_value = (0.082, 0.079, 0.073, 1.0)
        nt.links.new(col, mix.inputs["A"]); nt.links.new(mu.outputs[0], mix.inputs["Factor"])
        nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    if b.inputs["Roughness"].links:
        rg = b.inputs["Roughness"].links[0].from_socket
        ad = nt.nodes.new("ShaderNodeMath"); ad.operation = 'MULTIPLY_ADD'; ad.inputs[1].default_value = 0.35; ad.use_clamp = True
        nt.links.new(mu.outputs[0], ad.inputs[0]); nt.links.new(rg, ad.inputs[2])
        nt.links.new(ad.outputs[0], b.inputs["Roughness"])
    m["r2_rubbed"] = 1
    return m


def _pad_print(S, name, a, b, t_mid, r, text, seed, lean=0.45, turned=False, cap=5.5, ink=(0.30, 0.30, 0.285), wear_=0.72):
    """The maker's print on a length of cage padding: pad-printed words along the foam, rubbed thin, on the side the lens
    sees (leaning `lean` radians round the tube towards the windscreen's light). turned=True: the piece was put on the other
    way round, so its words stand on their heads."""
    a, b = Vector(a), Vector(b)
    ax = _unit(b - a)
    c = a + (b - a) * t_mid
    n = _perp(ax, Vector(W.LENS_POS) - c)
    w = ax.cross(n)
    if w.x < 0:
        w = -w
    nrm = (n * math.cos(lean) + w * math.sin(lean)).normalized()
    run = ax if turned else -ax
    return parts.mark('legend', text, at=tuple(c), axis=tuple(run), around=2.0 * r, normal=tuple(nrm), cap_mm=cap, along=True, ink=ink,
                      seed=seed, name=S.P_ + name, collection=S._col(), wear=wear_, seen_m=1.0)


def build_second_pass(S, frame, N):

    D = S.D
    rp = D / 2 + 0.018
    done = {}

    def each(key, fn):
        try:
            fn()
            done[key] = done.get(key, 0) + 1
        except Exception as e:
            S._log("second pass: %s failed: %r" % (key, e))
    # --- the maker's print on the two pieces of padding of the left A-leg (cut from one length: the words are cut too)
    a, b = N["AkL"], N["AtL"]
    each("pad_print", lambda: _pad_print(S, "pad_print_0", a, b, 0.8185, rp + 0.0026, "TARN 8857 A", SEED + 1001, lean=0.50, ink=(0.40, 0.40, 0.38), wear_=0.6))
    each("pad_print", lambda: _pad_print(S, "pad_print_1", a, b, 0.6905, rp + 0.0030, "A  TARN 88", SEED + 1002, lean=0.15, turned=True, wear_=0.9, ink=(0.17, 0.17, 0.16)))


    each("card_rub", lambda: _card_rubbed(S.M("composite")))


    def satin():
        cage = bpy.data.objects.get(S.P_ + "cage") or frame
        for sl in cage.material_slots:
            m = sl.material
            if m is None or "paint" not in m.name.lower() or m.get("r2_satin"):
                continue
            mc = m.copy()
            mc.name = S.P_ + "cage_paint_satin"
            pb = next(n for n in mc.node_tree.nodes if n.type == 'BSDF_PRINCIPLED' and n.inputs["Roughness"].links)
            src = pb.inputs["Roughness"].links[0].from_socket
            mu = mc.node_tree.nodes.new("ShaderNodeMath"); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = 0.70
            mc.node_tree.links.new(src, mu.inputs[0])
            mc.node_tree.links.new(mu.outputs[0], pb.inputs["Roughness"])
            mc["r2_satin"] = 1
            sl.material = mc
    each("cage_satin", satin)

    def skins():
        for key in ("foam_a", "foam_b"):
            pb = next(n for n in S.M(key).node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
            pb.inputs["Sheen Weight"].default_value = 0.10          # 0.25 read as pale velvet in the whole set: a moulded skin, not a flock
            pb.inputs["Sheen Roughness"].default_value = 0.45
            pb.inputs["Specular IOR Level"].default_value = 0.62
    each("foam_sheen", skins)
    S._REPORT["second_pass"] = dict(done)


def build_all(S, frame, N):
    for name, fn in (("padding", build_padding), ("looms", build_looms), ("ties", build_ties), ("tape", build_tape), ("scuffs", build_scuffs),
                     ("stickers", build_stickers), ("seats", build_seats), ("belts", build_belts), ("footwell", build_footwell),
                     ("vent", build_vent), ("mount", build_mount), ("disorder", build_disorder), ("pillar_trim", build_pillar_trim),
                     ("second_pass", build_second_pass)):
        S._part(name, fn, S, frame, N)
