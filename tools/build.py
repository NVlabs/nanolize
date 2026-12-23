"""Build one shot using the original set, lighting and camera passes."""
import importlib
import json
import os
import sys
import time
import traceback

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCENE, SID, DEST = sys.argv[sys.argv.index('--') + 1:]
# Several set builders consult --shot at import time.
os.environ['C2V_SIMCACHE'] = os.path.join(os.path.dirname(os.path.abspath(DEST)), 'simcache')
sys.argv.extend(['--shot', SID])
HERE = os.path.join(ROOT, 'scenes', SCENE)
KIT = os.path.join(ROOT, 'kit')
VERSION = json.load(open(os.path.join(ROOT, 'reference', 'shots.json')))[SCENE + '.' + SID]['kit']
sys.path[:0] = [HERE, os.path.join(KIT, VERSION), KIT, os.path.join(KIT, 'people')]


if SCENE.startswith('L'):
    sys.path.insert(1, os.path.join(KIT, 'pad'))


def find(name):
    path = os.path.join(HERE, name)
    return path if os.path.exists(path) else None


def drop_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        return 0
    n = 0
    for ob in list(col.all_objects):
        bpy.data.objects.remove(ob, do_unlink=True); n += 1
    for c in list(col.children_recursive):
        bpy.data.collections.remove(c)
    bpy.data.collections.remove(col)
    return n


def polygons(names):
    n = 0
    for ob in bpy.data.objects:
        if ob.name in names and ob.type == 'MESH' and ob.data is not None:
            n += len(ob.data.polygons)
    return n


def load_json(name):
    p = find(name)
    if p is None:
        return None, name + ' is missing'
    try:
        return json.load(open(p)), None
    except Exception as e:
        return None, '%s is not valid: %s' % (name, e)


def optional(rep, key, module, func):
    """Import MODULE and call FUNC if the file exists; failures are reported and do not stop the build."""
    if find(module + '.py') is None:
        return
    t = time.time()
    try:
        getattr(importlib.import_module(module), func)()
        rep[key] = dict(ok=True, seconds=round(time.time() - t, 1))
    except Exception:
        rep[key] = dict(ok=False, error=traceback.format_exc())


def build(o):
    rep = dict(base=dict(ok=False), packages=[], finish=None, surface=None, motion=None, look=None, cams=None, shot=None)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    t = time.time()
    try:
        import base
        base.build_base()
        rep['base'] = dict(ok=True, seconds=round(time.time() - t, 1), objects=len(bpy.data.objects))
    except Exception:
        rep['base'] = dict(ok=False, error=traceback.format_exc())
        return rep, None
    regs, err = load_json('regions.json')
    ids = []
    if err:
        rep['regions_error'] = err
    else:
        try:
            ids = [str(r['id']).upper() for r in regs]
        except Exception as e:
            rep['regions_error'] = 'regions.json is not valid: %s' % e
    for rid in ids:
        e = dict(id=rid)
        rep['packages'].append(e)
        name = 'region_' + rid.lower()
        if o['only'] is not None and rid not in o['only']:
            e['status'] = 'skipped, stand-ins kept'; continue
        if find(name + '.py') is None:
            e['status'] = 'missing, stand-ins kept'; continue
        before = {ob.name for ob in bpy.data.objects}
        t = time.time()
        try:
            mod = importlib.import_module(name)
            mod.build()
            new = {ob.name for ob in bpy.data.objects} - before
            e.update(status='loaded', seconds=round(time.time() - t, 1), objects=len(new), polygons=polygons(new),
                     standins_removed=drop_collection('PROXY_' + rid))
        except Exception:
            e.update(status='error, stand-ins kept', error=traceback.format_exc(), seconds=round(time.time() - t, 1))
            for ob in list(bpy.data.objects):
                if ob.name not in before:
                    try:
                        bpy.data.objects.remove(ob, do_unlink=True)
                    except Exception:
                        pass
    optional(rep, 'finish', 'finish', 'finish')
    for key in ('surface', 'motion'):
        if o[key]:
            before = (len(bpy.data.materials), len(bpy.data.images), len(bpy.data.actions), len(bpy.data.objects))
            optional(rep, key, key, 'apply')
            if rep.get(key):
                now = (len(bpy.data.materials), len(bpy.data.images), len(bpy.data.actions), len(bpy.data.objects))
                rep[key]['added'] = dict(zip(('materials', 'images', 'actions', 'objects'), [b - a for a, b in zip(before, now)]))
    if o['look']:
        optional(rep, 'look', 'look', 'apply')
    if o['cams']:
        optional(rep, 'cams', 'cams', 'apply')
    return rep, base


def cam_path():
    """Where the active camera is at the first, the middle and the last frame of the shot, and its lens."""
    sc = bpy.context.scene
    cam, out = sc.camera, []
    if cam is None:
        return out
    for f in (sc.frame_start, (sc.frame_start + sc.frame_end) // 2, sc.frame_end):
        sc.frame_set(f)
        out.append(dict(frame=f, location=[round(x, 3) for x in cam.matrix_world.translation], lens=round(cam.data.lens, 2)))
    return out


def setup_shot(rep, base, sid, with_module):
    e = dict(id=sid)
    rep.setdefault('shots', []).append(e)
    try:
        base.setup_shot(sid)
        sc = bpy.context.scene
        e.update(ok=sc.camera is not None, camera=sc.camera.name if sc.camera else None,
                 frames=[sc.frame_start, sc.frame_end])
        if rep.get('cams') and rep['cams'].get('ok'):
            f0, sub0 = sc.frame_current, sc.frame_subframe
            try:                                    # measuring the camera must not leave the scene at the last frame
                e['path'] = cam_path()
            finally:
                sc.frame_set(f0, subframe=sub0)
    except Exception:
        e.update(ok=False, error=traceback.format_exc())
        return False
    if with_module and find('shot_%s.py' % sid.lower()) is not None:
        t = time.time()
        try:
            importlib.import_module('shot_' + sid.lower()).apply()
            sc = bpy.context.scene
            rep['shot'] = dict(ok=True, seconds=round(time.time() - t, 1), camera=sc.camera.name if sc.camera else None,
                               frames=[sc.frame_start, sc.frame_end])
        except Exception:
            rep['shot'] = dict(ok=False, error=traceback.format_exc())
    return e['ok']



rep, base = build(dict(only=None, surface=True, motion=True, look=True, cams=True))
if base is not None:
    setup_shot(rep, base, SID, True)
bad = [p['id'] for p in rep['packages'] if p['status'] != 'loaded']
bad += [k for k in ('base','finish','surface','motion','look','cams','shot') if rep.get(k) and not rep[k]['ok']]
if bad or rep.get('regions_error') or (SCENE != 'T' and not rep.get('shot')) or not rep['shots'][0]['ok']:
    print(json.dumps(rep, indent=1))
    raise RuntimeError(f'Incomplete set for {SCENE}/{SID}: {bad}')
import shutter
shutter.decide(bpy.context.scene, load_json('contracts.json')[0], SID)
import cuda_setup
sc = bpy.context.scene
cuda_setup.enable_cuda(sc)
sc.frame_set(sc.frame_start)
bpy.ops.file.pack_all()
if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=DEST, compress=True):
    raise RuntimeError('Blender did not save the shot')
print('Built', SCENE, SID, len(sc.objects), 'objects')
