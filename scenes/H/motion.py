"""Secondary motion of MOCR-2 (pass mo2). Everything lives in the file: keyframes and F-curve modifiers only.

Layers (each in its own try):
  1. scopes   : every lit console tube that nobody animated gets its own page-refresh rhythm (steady, medium speed)
  2. glow     : the blue desk glow lamp(s) that nobody animated breathe with the tubes; tired keyset lamps waver
  3. lamps    : groups of incandescent event lamps on the outer consoles change state and stay so (quick, small)
  4. projection: the four side screens breathe slowly with their arc lamps, each on its own (slow, large)
"""
import math
import random
import sys

import bpy


F0, F1 = -30, 260          # keyed range; shots run 1..216 at most


def _animated(idblock):
    ad = getattr(idblock, 'animation_data', None)
    return bool(ad and ad.action and len(ad.action.fcurves))


def _fcurves(idblock):
    ad = idblock.animation_data
    return list(ad.action.fcurves) if ad and ad.action else []


def _principled(mat):
    if not mat or not mat.node_tree:
        return None
    for n in mat.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            return n
    return None



def _pages(key, lo, hi, least, quiet=None):
    """Key points (frame, factor) of a display that redraws its page now and then: it holds, sags for a frame or
    two, comes back a little hot and settles at a new level. Period and phase come from the name, so every tube
    has its own; `quiet` is a frame window in which nothing is redrawn."""
    rng = random.Random(sum(ord(c) * (i + 3) for i, c in enumerate(key)))
    f = F0 + rng.uniform(0, 30)
    level = rng.uniform(lo + .05, hi - .05)
    pts = [(F0 - 5, level)]
    while f < F1:
        if quiet and quiet[0] - 10 <= f <= quiet[1]:
            f = quiet[1] + rng.uniform(2, 14)
        new = rng.uniform(lo, hi)
        if abs(new - level) < least:                       # a change that is seen: a fifth or more
            new = level + (least * 1.3 if level < (lo + hi) / 2 else -least * 1.3)
        pts += [(f, level), (f + 1.5, level * .5 + .5 * min(level, new) * .6), (f + 3.5, new * 1.10), (f + 9.0, new)]
        level = new
        f += rng.choice((19, 23, 29, 31, 37, 41, 47)) + rng.uniform(-3, 3)
    return pts


def _smooth(idblock):
    for fc in _fcurves(idblock):
        for k in fc.keyframe_points:
            k.interpolation = 'BEZIER'
            k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'


# ------------------------------------------------------------------ 1. scopes
def _scopes():
    """A tube redraws its page: a short sag, a brighter fresh field, then it settles to a new level and holds.
    Each tube has its own period (19 to 47 frames, none dividing another for long) and phase."""
    n = 0
    seen = set()
    for ob in bpy.context.scene.objects:
        if not ob.name.startswith('SCOPES_CRT'):
            continue
        for slot in ob.material_slots:
            mat = slot.material
            if not mat or mat.name in seen or 'EMIT' not in mat.name:
                continue
            seen.add(mat.name)
            if _animated(mat.node_tree) or _animated(mat):
                continue                                   # the builder's own refresh: leave it
            p = _principled(mat)
            if p is None:
                continue
            sock = p.inputs['Emission Strength']
            if sock.is_linked or sock.default_value < 1e-4:
                continue                                   # standby tubes stay dark
            base = sock.default_value
            for fr, v in _pages(mat.name, .55, 1.25, .24):
                sock.default_value = base * v
                sock.keyframe_insert('default_value', frame=fr)
            _smooth(mat.node_tree)
            sock.default_value = base
            n += 1
    print('MOTION scopes: %d tubes refresh on their own rhythm' % n)


# ------------------------------------------------------------------ 2. glow and tired lamps
def _glow():
    import craft
    n = 0
    for ob in bpy.context.scene.objects:
        if ob.type != 'LIGHT' or not ob.name.startswith('SCOPES_LAMP'):
            continue
        if _animated(ob.data) or _animated(ob):
            continue
        base = ob.data.energy
        # the glow under the hood follows a page change; nothing is redrawn while the key goes down (f8 to f30)
        for fr, v in _pages(ob.name, .72, 1.28, .2, quiet=(8, 30)):
            ob.data.energy = base * v
            ob.data.keyframe_insert('energy', frame=fr)
        ob.data.energy = base
        _smooth(ob.data)
        n += 1
    m = 0
    for mat in bpy.data.materials:
        if mat.name.startswith('KEYSETS_EMIT_Tired') and mat.node_tree and not _animated(mat.node_tree):
            p = _principled(mat)
            if p and not p.inputs['Emission Strength'].is_linked and p.inputs['Emission Strength'].default_value > 0:
                craft.flicker_socket(mat.node_tree, p.inputs['Emission Strength'], .5, 6.0, seed=m + 2)
                m += 1
    print('MOTION glow: %d blue desk-glow lamps breathe, %d tired keyset lamp materials waver' % (n, m))


# ------------------------------------------------------------------ 3. event lamps
def _lamps():
    """A few groups of incandescent event lamps on the outer consoles change state, and two or three call lamps
    flash at about one a second. Incandescent: they come up in three frames and die away in four or five."""
    sc = bpy.context.scene
    hero = [o.matrix_world.translation.copy() for o in sc.objects if o.name.startswith(('TALK_Key', 'LIFE_Rim'))]
    cand = []
    for ob in sc.objects:
        if not ob.name.startswith('KEYSETS_') or ob.type != 'MESH' or ob.data.users > 1 or _animated(ob):
            continue
        if any(t in ob.name for t in ('GUIDO', 'FLIGHT', 'CAPCOM', 'CAP_')):
            continue                                        # the stations of the action keep their lamps
        t = ob.matrix_world.translation
        if any((h.x - t.x) ** 2 + (h.y - t.y) ** 2 < 1.6 ** 2 for h in hero):
            continue
        for i, slot in enumerate(ob.material_slots):
            m = slot.material
            if not m or not m.name.startswith('KEYSETS_EMIT_') or 'Loop' in m.name or 'Edge' in m.name:
                continue
            if not m.node_tree or _animated(m.node_tree):
                continue
            p = _principled(m)
            if p is None or p.inputs['Emission Strength'].is_linked or p.inputs['Emission Strength'].default_value <= 0:
                continue
            cand.append((ob.name, i))
            break
    cand.sort()
    rng = random.Random(29)
    rng.shuffle(cand)
    n_flash = n_step = 0
    used = set()
    for name, i in cand:
        if n_flash + n_step >= 11:
            break
        ob = sc.objects.get(name)
        if ob is None or name in used:
            continue
        used.add(name)
        m = ob.material_slots[i].material.copy()
        m.name = 'MOTION_' + ob.material_slots[i].material.name
        ob.material_slots[i].material = m
        sock = _principled(m).inputs['Emission Strength']
        on = sock.default_value
        off = on * .12
        k = n_flash + n_step
        if False and k % 4 == 3:                                      # a call lamp that flashes, 25 to 31 frames a cycle
            per = (25, 29, 31)[n_flash % 3]
            ph = rng.randrange(per)
            for f0 in range(F0 - ph, F1, per):
                for df, v in ((0, off), (3, on), (per * .5, on), (per * .5 + 5, off)):
                    sock.default_value = v
                    sock.keyframe_insert('default_value', frame=f0 + df)
            n_flash += 1
        else:                                               # a group that goes out, or comes on, and stays so
            state = rng.random() < .75
            f = rng.uniform(6, 26) + 9 * (k % 5)
            sock.default_value = on if state else off
            sock.keyframe_insert('default_value', frame=F0)
            while f < F1:
                sock.default_value = on if state else off
                sock.keyframe_insert('default_value', frame=f)
                state = not state
                sock.default_value = on if state else off
                sock.keyframe_insert('default_value', frame=f + (3 if state else 5))
                f += rng.choice((43, 53, 61, 71)) + rng.uniform(-4, 4)
            n_step += 1
        sock.default_value = on
        _smooth(m.node_tree)
    print('MOTION lamps: %d event-lamp groups change state, %d call lamps flash' % (n_step, n_flash))


# ------------------------------------------------------------------ 4. projection
def _projection():
    """The side tables are thrown by arc-lamp projectors behind the screens: each breathes a little, slowly and
    on its own (it only ever gets dimmer than it was built, so the plots in the middle keep the eye)."""
    import craft
    n = 0
    seen = set()
    for ob in bpy.context.scene.objects:
        if not ob.name.startswith('WINGS_') or ob.type != 'MESH':
            continue
        for slot in ob.material_slots:
            m = slot.material
            if not m or m.name in seen or not m.node_tree:
                continue
            seen.add(m.name)
            if 'EMIT' not in m.name:
                continue                                    # frames and edges are not projected
            nt = m.node_tree
            out = next((x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL' and x.is_active_output), None)
            if out is None or not out.inputs['Surface'].is_linked or nt.nodes.get('MOTION_arc'):
                continue
            src = out.inputs['Surface'].links[0].from_socket
            dark = nt.nodes.new('ShaderNodeEmission')
            dark.inputs['Strength'].default_value = 0.0
            mix = nt.nodes.new('ShaderNodeMixShader')
            mix.name = 'MOTION_arc'
            mix.location = (out.location.x - 180, out.location.y + 140)
            dark.location = (out.location.x - 380, out.location.y + 260)
            nt.links.new(src, mix.inputs[1])
            nt.links.new(dark.outputs[0], mix.inputs[2])
            nt.links.new(mix.outputs[0], out.inputs['Surface'])
            mix.inputs[0].default_value = .15
            mix.inputs[0].keyframe_insert('default_value', frame=1)
            fc = next((f for f in _fcurves(nt) if 'MOTION_arc' in f.data_path), None)
            if fc is not None:
                mod = fc.modifiers.new('NOISE')
                mod.strength, mod.scale, mod.phase, mod.depth = .36, (23.0, 31.0, 27.0, 37.0)[n % 4], n * 41.7 + 3.0, 1
            n += 1
    print('MOTION projection: %d side screens breathe with their arc lamps' % n)


def apply():
    """Make the set that is in the scene move."""
    for fn in (_scopes, _glow, _lamps, _projection):
        try:
            fn()
        except Exception as e:                                # never stop the build
            print('MOTION %s skipped: %r' % (fn.__name__, e))
