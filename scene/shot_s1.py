"""Camera metering, vegetation visibility and weather-specific adjustments."""
import json
import os
import sys

import bpy

for _p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"),):
    if _p not in sys.path:
        sys.path.insert(0, _p)


EXPOSURE = [[1, 1.613], [13, 0.464], [25, -0.043], [37, 0.106], [49, 0.699], [73, 1.001], [97, 1.700], [121, 1.428], [145, 0.501], [169, -0.106], [193, 0.784], [217, 1.523], [241, 2.632], [289, 2.630], [313, 1.835], [337, 1.728], [361, 1.895], [385, 0.421], [409, 0.628], [433, 0.688], [481, 0.769], [505, 0.901], [529, 1.323], [553, 1.429], [577, 0.959], [601, 0.798], [649, 0.698], [673, 0.629], [697, 0.436], [709, 0.614], [721, 0.723], [733, 0.867], [745, 1.077], [757, 1.276], [763, 1.430], [769, 1.625], [793, 1.887], [841, 1.979], [865, 2.060], [889, 1.774], [901, 2.013], [913, 2.026], [937, 2.212], [960, 2.138]]            # [[frame, stops], ...]
ANCHOR_S = 300.0         # seconds the saving build may spend on anchoring the level (the kit's own budget is 420)

# ---------------------------------------------------------------------------------------------------------------
# Light of this shot. The look's three panels (LOOK_fill_*) carry the sky into the cabin as DIFFUSE light only
# (they are hidden from glossy rays so that no white card stands in the visor): what they light has no sheen and
# no glint from them. The S1 lamps below give back the part of that same sky that a panel cannot: its mirror
# image in what is polished (GLOSSY only: no diffuse light is added, nothing gets brighter that is matt).
# All are children of RIG_car without keys on the object; their strength follows the look's own keys on
# LOOK_fill_screen (the rooms of the road), so the cabin still dims under the spruce.
LIGHTS_ON = False
LIGHTS = dict(
    # name: kind, place in the car frame, aim, size (m), watts, colour, diffuse, glossy
)


def _car_matrix(loc, aim, along=(0.0, 1.0, 0.0)):
    from mathutils import Matrix, Vector
    z = (-Vector(aim)).normalized()
    a = Vector(along)
    x = (a - z * a.dot(z)).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(loc)
    return m


def _follow_rooms(ld, share):
    """Key a lamp's strength as SHARE of the look's windscreen panel, frame by frame where that one is keyed."""
    ref = bpy.data.objects.get('LOOK_fill_screen')
    e0 = ld.energy
    if ref is None or ref.data.animation_data is None or ref.data.animation_data.action is None:
        return 0
    import craft
    fcs = [fc for fc in craft.curves(ref.data) if fc.data_path == 'energy']
    if not fcs:
        return 0
    base = max(1e-9, max(kp.co[1] for kp in fcs[0].keyframe_points))
    n = 0
    for kp in fcs[0].keyframe_points:
        ld.energy = e0 * kp.co[1] / base
        ld.keyframe_insert('energy', frame=kp.co[0])
        n += 1
    for fc in craft.curves(ld):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    ld.energy = e0
    return n


def _lights(scene, spec=None):
    """The S1_* lamps (at most six). Called again it replaces them."""
    import settings
    for o in [o for o in bpy.data.objects if o.name.startswith('S1_') and o.type == 'LIGHT']:
        bpy.data.objects.remove(o, do_unlink=True)
    for ld in [ld for ld in bpy.data.lights if ld.name.startswith('S1_') and ld.users == 0]:
        bpy.data.lights.remove(ld)
    spec = LIGHTS if spec is None else spec
    car = bpy.data.objects.get('RIG_car')
    if car is None or not spec:
        return []
    dry = settings.get('weather', 'rain') == 'dry'
    level = 1.55 if dry else 1.0                      # the look's own share of the panels in dry weather (look.py LOOKS fill)
    coll = bpy.data.collections.get('S1') or bpy.data.collections.new('S1')
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    made = []
    for name, d in list(spec.items())[:6]:
        ld = bpy.data.lights.new(name, d.get('kind', 'AREA'))
        if ld.type == 'AREA':
            ld.shape = 'RECTANGLE'
            ld.size, ld.size_y = d['size']
            ld.spread = d.get('spread', 2.2)
        elif ld.type == 'SPOT':
            ld.shadow_soft_size = d['size'][0]
            ld.spot_size, ld.spot_blend = d.get('cone', 0.9), d.get('blend', 0.6)
        else:
            ld.shadow_soft_size = d['size'][0]
        ld.energy = d['watts'] * level
        ld.color = d.get('color', (1.0, 1.0, 1.0))
        try:
            ld.cycles.max_bounces = d.get('bounces', 2)
        except Exception:
            pass
        o = bpy.data.objects.new(name, ld)
        coll.objects.link(o)
        o.parent = car
        o.matrix_local = _car_matrix(d['loc'], d['aim'], d.get('along', (0.0, 1.0, 0.0)))
        o.visible_camera = False
        o.visible_diffuse = bool(d.get('diffuse', False))
        o.visible_glossy = bool(d.get('glossy', True))
        o.visible_transmission = False
        o.visible_volume_scatter = False
        keys = _follow_rooms(ld, 1.0)
        made.append(name)
        print("SHOT S1 light %s: %s %.2f W at %s in the car frame, diffuse %s, glossy %s, %d keys of strength (the rooms)"
              % (name, ld.type, ld.energy, tuple(round(v, 2) for v in d['loc']), o.visible_diffuse, o.visible_glossy, keys))
    return made


RINSE = ((0, 0.30), (45, 0.30), (75, 0.20), (110, 0.10), (160, 0.045), (206, 0.02), (278, 0.01), (373, 0.006))   # (frames after the wash, weight)


def _rinse(scene, table=None):
    mat = bpy.data.materials.get('GLASS_water_film')
    if mat is None or mat.node_tree is None:
        print("SHOT S1 rinse: no water skin on the pane (dry, or no GLASS): nothing to rinse")
        return None
    hit = []
    for nd in mat.node_tree.nodes:                       # found by what it does, not by its name: dirt (wet_d) x weight
        if nd.bl_idname == 'ShaderNodeMath' and nd.operation == 'MULTIPLY' and nd.inputs[0].is_linked and not nd.inputs[1].is_linked:
            src = nd.inputs[0].links[0].from_node
            if src.bl_idname == 'ShaderNodeAttribute' and src.attribute_name == 'wet_d':
                hit.append(nd)
    if len(hit) != 1:
        print("SHOT S1 rinse: THE FILM'S WEIGHT WAS NOT FOUND in GLASS_water_film (%d nodes): the pane stays blind after the ford" % len(hit))
        return None
    nd = hit[0]
    table = RINSE if table is None else table
    import base
    import channels
    out = os.path.dirname(os.path.abspath(base.__file__))
    D, me = channels.load(os.path.join(out, 'data')), channels.shot(out, 'S1')
    washes = sorted(float(e['t']) * me['fps'] - me['before'] + 1.0 for e in D.events('wash'))
    washes = [f for f in washes if scene.frame_start <= f <= scene.frame_end]
    if not washes:
        print("SHOT S1 rinse: the data has no wash in this shot")
        return None
    nt = mat.node_tree
    sock = nd.inputs[1]
    path = sock.path_from_id('default_value')
    if nt.animation_data is not None and nt.animation_data.action is not None:
        import craft
        for fc in [fc for fc in craft.curves(nt) if fc.data_path == path]:
            for i in range(len(fc.keyframe_points) - 1, -1, -1):
                fc.keyframe_points.remove(fc.keyframe_points[i])
    full = float(table[0][1])
    keys = [(float(scene.frame_start), full)]
    for f in washes:
        keys += [(f + a, v) for a, v in table]
    keys = sorted((f, v) for f, v in keys if f <= scene.frame_end)
    if keys[-1][0] < scene.frame_end:
        last = washes[-1]
        t = [(last + a, v) for a, v in table]
        for (f0, v0), (f1, v1) in zip(t, t[1:]):
            if f0 <= scene.frame_end <= f1:
                keys.append((float(scene.frame_end), v0 + (v1 - v0) * (scene.frame_end - f0) / (f1 - f0)))
    for f, v in keys:
        sock.default_value = v
        sock.keyframe_insert('default_value', frame=f)
    import craft
    for fc in craft.curves(nt):
        if fc.data_path == path:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
            fc.update()
    sock.default_value = full
    print("SHOT S1 rinse: the film the ford leaves outside the arc is rinsed by the rain (weight of GLASS_water_film %s): %s"
          % (nd.name, ', '.join('%d: %.3f' % (round(f), v) for f, v in keys)))
    return keys


GRAIN = dict(floor=0.00008)      # the camera's own: noise 0.004 (kept), floor 0.0003; empty: the camera's values stay


def _grain(scene, spec=None):
    import camlike
    spec = GRAIN if spec is None else spec
    try:
        rec = json.loads(scene.get(camlike.PROP) or 'null')
    except Exception:
        rec = None
    if not spec or not rec or not isinstance(rec.get('process'), dict):
        print("SHOT S1 grain: %s" % ("left as the camera has it" if not spec else "no camera record in this build: nothing set"))
        return None
    was = (rec['process'].get('noise'), rec['process'].get('floor'))
    for k in ('noise', 'floor'):
        if k in spec:
            rec['process'][k] = float(spec[k])
    gain = float((rec.get('shutter') or {}).get('gain', 1.0))
    nt, node = camlike._gain_node(scene)
    var = nt.nodes.get(camlike.NODE + 'noise_var') if nt is not None else None
    if var is not None:                                   # the layer's one node of the sensor's law (as camlike.from_contract writes it)
        var.inputs[1].default_value = rec['process']['noise'] ** 2 * 0.18 * gain
        var.inputs[2].default_value = (rec['process']['floor'] * gain) ** 2
    scene[camlike.PROP] = json.dumps(rec, sort_keys=True)
    print("SHOT S1 grain: the camera's sensor noise %s / floor %s -> %s / %s (gain %.2f; layer node %s)"
          % (was[0], was[1], rec['process']['noise'], rec['process']['floor'], gain, 'set' if var is not None else 'not there'))
    return rec['process']


BALANCE = {}             # name of a lamp of the look: factor on its strength (all its keys)


def _balance(scene, spec=None):
    """Scale lamps of the look for this shot (their keys keep their shape). Looked up by name; what is missing is skipped."""
    import craft
    spec = BALANCE if spec is None else spec
    for name, k in spec.items():
        o = bpy.data.objects.get(name)
        if o is None or o.type != 'LIGHT':
            print("SHOT S1 balance: %s is not there, skipped" % name)
            continue
        if o.get('s1_scaled'):                                # called again: from the look's own values
            k = k / float(o['s1_scaled'])
        ld = o.data
        ld.energy *= k
        for fc in craft.curves(ld):
            if fc.data_path == 'energy':
                for kp in fc.keyframe_points:
                    kp.co[1] *= k
                    kp.handle_left[1] *= k
                    kp.handle_right[1] *= k
                fc.update()
        o['s1_scaled'] = float(o.get('s1_scaled', 1.0)) * k
        print("SHOT S1 balance: %s x %.2f" % (name, float(o['s1_scaled'])))


def _camera(scene):
    return scene.camera or bpy.data.objects.get("CAM_S1")


def _fields(scene, cam):

    import base
    from flora import scatter
    C = base.course_of()
    f = scatter.fields()
    if f:
        scatter.keep(f, [cam], on=C)
    return C


def _exposure(scene, anchor=None):
    """Key the camera's exposure from EXPOSURE (see there). Without a camera record (a build without cams.py) or
    without readings nothing is done and the build keys the exposure itself, as it always did."""
    import numpy as np
    import camlike
    try:
        rec = json.loads(scene.get(camlike.PROP) or 'null')
    except Exception:
        rec = None
    import settings
    wet = settings.get('weather', 'rain') == 'rain'          # the readings are of the film's weather: a dry build meters itself
    if not EXPOSURE or not rec or not rec.get('layer') or not wet:
        print("SHOT S1 exposure: left to the build (%s)" % ("no readings stored" if not EXPOSURE else "no camera layer yet" if wet else "the stored readings are the rain's"))
        return None
    f = np.array([p[0] for p in EXPOSURE], float)
    v = np.array([p[1] for p in EXPOSURE], float)
    wanted = {int(a): float(b) for a, b in zip(f, v)}
    anchor = ('--save' in sys.argv) if anchor is None else anchor
    said = "as stored"
    if anchor:
        n = scene.frame_end - scene.frame_start + 1
        got = camlike.expose(scene, most=n, fill_s=0.0, budget_s=ANCHOR_S)      # the kit's own readings of the set as it is now
        m = sorted((int(a), float(b)) for a, b in got['wanted'])
        mf = np.array([a for a, _ in m], float)
        off = np.array([b for _, b in m], float) - np.interp(mf, f, v)
        # One number for the whole take (the median): a reading the build took right at a change of light differs
        # from the stored curve by the width of the stored grid, and must not pull its neighbours with it.
        shift = float(np.median(off)) if len(off) >= 5 else 0.0     # too few readings say nothing about the level
        wanted = {int(a): float(b + shift) for a, b in zip(f, v)}
        wanted.update({a: b for a, b in m})                  # where this build metered, its own reading stands
        said = "anchored on %d readings of this build (they differ from the stored by %+.2f .. %+.2f stops, median %+.2f, which is added)" % (
            len(m), float(off.min()), float(off.max()), shift)
    out = camlike.expose(scene, wanted=wanted)
    print("SHOT S1 exposure: %d readings %s; keys %+.2f .. %+.2f stops" % (len(EXPOSURE), said, out['stops_min'], out['stops_max']))
    return out


def cure_loom():
    import re
    import bpy
    import numpy as np
    from mathutils import Vector
    import channels
    UNIT, FREE, ROOM = 0.02, 0.515, 0.003             # the pass's unit and free height; room under the face; metres
    ob = bpy.data.objects
    car, loom, face = ob.get('RIG_car'), ob.get('DASH_loom'), ob.get('DASH_face')
    sk = loom.data.shape_keys if loom is not None else None
    act = sk.animation_data.action if sk is not None and sk.animation_data is not None else None
    if car is None or face is None or act is None:
        print("LOOMCURE: the pass moved no loom in this scene, nothing done")
        return 0
    group = sorted((o for o in ob if o.type == 'MESH' and re.match(r'^DASH_(loom|loom_tape_\d+|connectors|tie_\d+)$', o.name)),
                   key=lambda o: o.name)
    for o in group:                                   # what rode stiffly on the bundle: its delta keys go
        a = o.animation_data.action if o.animation_data is not None else None
        if a is not None and all(fc.data_path == 'delta_location' for fc in a.fcurves):
            o.animation_data_clear()
            o.delta_location = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    Ci = car.matrix_world.inverted()
    held = min((Ci @ face.matrix_world @ Vector(c)).z for c in face.bound_box) - ROOM
    src = {fc.data_path: fc for fc in act.fcurves}    # the bundle's keyed answer, one curve an axis
    done = 0
    for o in group:
        M = Ci @ o.matrix_world
        R = np.array(M.to_3x3())
        keys = o.data.shape_keys
        co = np.empty(len(o.data.vertices) * 3, dtype=np.float32)
        (o.data.vertices if keys is None else keys.reference_key.data).foreach_get('co', co)
        co = co.reshape(-1, 3).astype(np.float64)
        z = (co @ R.T + np.array(M.translation))[:, 2]
        t = np.clip((held - z) / (held - FREE), 0.0, 1.0)
        w = t * t * (3.0 - 2.0 * t)                   # 0 where it is held, 1 where it hangs free
        if keys is None:
            if float(w.max()) < 0.02:
                continue                              # held everywhere: it stands as it was built
            if o.data.users > 1:
                o.data = o.data.copy()
            o.shape_key_add(name="Basis", from_mix=False)
            keys = o.data.shape_keys
        Rinv = np.linalg.inv(R)
        for ax in range(3):
            name = "MO1_%s" % "xyz"[ax]
            fc = src.get('key_blocks["%s"].value' % name)
            if fc is None:
                continue
            kb = keys.key_blocks.get(name)
            if kb is None:                            # a tie, a tape: the loom's own keyed values, key for key
                kb = o.shape_key_add(name=name, from_mix=False)
                kb.slider_min, kb.slider_max = -10.0, 10.0
                k = np.empty(len(fc.keyframe_points) * 2, dtype=np.float32)
                fc.keyframe_points.foreach_get('co', k)
                channels._write(channels._curve(kb, 'value', -1), k[0::2].copy(), k[1::2].copy())
            kb.data.foreach_set('co', (co + UNIT * w[:, None] * Rinv[:, ax][None, :]).astype(np.float32).ravel())
        o.data.update()
        done += 1
    print("LOOMCURE: %d things of the loom follow the corrected field: held from z %.3f m up" % (done, held))
    return done


def apply():
    scene = bpy.context.scene
    cam = _camera(scene)
    C = _fields(scene, cam)
    _rinse(scene)
    _balance(scene)
    if LIGHTS_ON:
        _lights(scene)
    import settings
    rainy = settings.get('weather', 'rain') == 'rain'
    if rainy:
        _grain(scene)
    _exposure(scene)
    from flora import scatter
    scatter.check([cam], on=C)
    scatter.report()
    print("SHOT S1: applied")
    if rainy:
        cure_loom()
