"""Replay the selected lighting and depth of field pass after locking a shot."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'kit'))

scene, SID, dest = sys.argv[sys.argv.index('--') + 1:]
info = json.loads((ROOT / 'reference/shots.json').read_text())[scene + '.' + SID]
sys.path.insert(0, str(ROOT / 'kit' / info['kit']))
import afteropen
afteropen.after_open()
import filmlook
SPEC = info['look']
OUT = Path(dest)
SRC = ROOT/'scenes'/scene
sc = bpy.context.scene
cam = sc.camera
rep = dict(spec=SPEC, world=[], lights=[], look={}, errors=[])
con = json.loads((SRC / 'contracts.json').read_text())
shot = [s for s in con['shots'] if str(s['id']).upper() == SID][0]


def scale_curves(idblock, path, k):
    """Scale the key frames of an animated value; True when there were any."""
    ad = getattr(idblock, 'animation_data', None)
    act = ad.action if ad else None
    n = 0
    try:
        for fc in (act.fcurves if act else []):
            if fc.data_path == path:
                for kp in fc.keyframe_points:
                    kp.co[1] *= k
                    kp.handle_left[1] *= k
                    kp.handle_right[1] *= k
                fc.update()
                n += 1
    except Exception as e:                                # a layered action without the old list of curves
        rep['errors'].append(repr(e))
    return n > 0


k = SPEC.get('ambient')
if k is not None:
    w = sc.world
    if w and w.use_nodes:
        nt = w.node_tree
        for n in list(nt.nodes):
            if n.type != 'BACKGROUND':
                continue
            s = n.inputs['Strength']
            if s.is_linked:                               # driven by other nodes: multiply what arrives
                src = s.links[0].from_socket
                m = nt.nodes.new('ShaderNodeMath')
                m.operation = 'MULTIPLY'
                m.inputs[1].default_value = k
                nt.links.new(src, m.inputs[0])
                nt.links.new(m.outputs[0], s)
                rep['world'].append([n.name, 'linked'])
            else:
                rep['world'].append([n.name, round(s.default_value, 4)])
                if not scale_curves(nt, 'nodes["%s"].inputs[1].default_value' % n.name, k):
                    s.default_value *= k
    dimmed = set()                                        # lamps can share one data block: it is dimmed once
    for o in bpy.data.objects:
        if o.type != 'LIGHT':
            continue
        L = o.data
        wide = max(getattr(L, 'size', 0.0), getattr(L, 'size_y', 0.0)) * max(abs(x) for x in o.scale) if L.type == 'AREA' else 0.0
        sky = L.type == 'SUN' or wide >= 3.0
        rep['lights'].append([o.name, L.type, round(L.energy, 2), round(wide, 2), sky])
        if sky and L.name not in dimmed:
            dimmed.add(L.name)
            if not scale_curves(L, 'energy', k):
                L.energy *= k
if SPEC.get('exposure'):
    sc.view_settings.exposure += float(SPEC['exposure'])
    rep['look']['exposure'] = sc.view_settings.exposure
stops = float(SPEC.get('dof_stops') or 0)
if stops and cam is not None:
    try:
        d = cam.data.dof
        floor = dict(wide=2.8, medium=2.0, close=1.8).get(SPEC.get('size'), 2.0)
        before = dict(use=bool(d.use_dof), fstop=round(d.aperture_fstop, 2))
        if d.use_dof:
            d.aperture_fstop = max(floor, d.aperture_fstop / 2 ** (stops / 2))
        elif shot.get('subject'):                         # focus follows the subject through the move
            e = bpy.data.objects.new('%s_FOCUS' % SID, None)
            e.location = Vector([float(x) for x in shot['subject']])
            sc.collection.objects.link(e)
            d.use_dof, d.focus_object = True, e
            d.aperture_fstop = max(floor, 4.0 / 2 ** (stops / 2))
        rep['look']['dof'] = dict(before=before, use=bool(d.use_dof), fstop=round(d.aperture_fstop, 2), floor=floor)
    except Exception as e:
        rep['errors'].append('dof: ' + repr(e))
if SPEC.get('lens'):
    try:
        if 'shutter' not in SPEC.get('protect', []):
            rep['look']['motion_blur'] = str(filmlook.motion_blur(sc, 0.5))[:200]
        rep['look']['lens'] = str(filmlook.lens(sc, vignette=float(SPEC.get('vignette', 0.22))))[:200]
        sc.render.compositor_device = 'CPU'
    except Exception as e:
        rep['errors'].append('lens: ' + repr(e))
if rep['errors']:
    raise RuntimeError(rep['errors'])
sc.frame_set(1)
if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True, copy=True):
    raise RuntimeError('Blender did not save the shot')
print('Applied', SPEC, 'to', scene, SID)
