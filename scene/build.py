"""Assembles the scene for one shot: base + packages (+ finish) (+ look) (+ shot). Given; its interface is fixed.

    blender -b --factory-startup -t 8 -P out/build.py -- [--shot S1] [--only ID[,ID...]] [--no-look] [--no-shot]
            [--preview] [--frame N] [--crop X0 Y0 X1 Y1] [--width W] [--samples N] [--save]

  base.build_base()             shared scene, render settings, sky, cameras, stand-in boxes (collections PROXY_<ID>)
  region_<id>.build()           one package each, in the order of regions.json; on success PROXY_<ID> is deleted
  finish.finish()               optional: the integrator's fixes to the set
  look.apply()                  optional: lighting and look of the whole scene
  base.setup_shot(SID)          makes that shot's camera active and sets its frame range (1..N)
  shot_<sid>.apply()            optional, only with --shot SID: the shot package (camera work, light balance, ...)

Modules are looked for next to this file, then in ./live/ (other sessions' current files, where that folder exists).
Without --shot, --preview renders the middle frame of every shot; with --shot SID it renders the first, middle
and last frame of that shot. Every run writes out/preview/build_report.json.
"""
import importlib
import json
import os
import shutil
import sys
import time
import traceback

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(HERE, 'live')
for _p in (os.path.join(os.path.dirname(HERE), 'kit'), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
if os.path.isdir(LIVE) and LIVE not in sys.path:
    sys.path.append(LIVE)
PREVIEW = os.path.join(HERE, 'preview')


def options():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    o = dict(shot=None, only=None, look=True, shotmod=True, preview=False, frame=None, crop=None, width=None,
             samples=48, save=False)
    i = 0
    while i < len(a):
        k = a[i]
        if k == '--shot':
            o['shot'] = a[i + 1].strip().upper(); i += 2
        elif k == '--only':
            o['only'] = [s.strip().upper() for s in a[i + 1].split(',') if s.strip()]; i += 2
        elif k == '--no-look':
            o['look'] = False; i += 1
        elif k == '--no-shot':
            o['shotmod'] = False; i += 1
        elif k == '--preview':
            o['preview'] = True; i += 1
        elif k == '--frame':
            o['frame'] = int(a[i + 1]); i += 2
        elif k == '--crop':
            o['crop'] = [float(x) for x in a[i + 1:i + 5]]; i += 5
        elif k == '--width':
            o['width'] = int(a[i + 1]); i += 2
        elif k == '--samples':
            o['samples'] = int(a[i + 1]); i += 2
        elif k == '--save':
            o['save'] = True; i += 1
        else:
            raise SystemExit('build.py: unknown option ' + k)
    return o


def find(name):
    for d in (HERE, LIVE):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return None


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


def shot_list():
    con, err = load_json('contracts.json')
    if err:
        return [], err
    try:
        return [dict(id=str(s['id']).upper(), frames=int(s['frames'])) for s in con['shots']], None
    except Exception as e:
        return [], 'contracts.json is not valid: %s' % e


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
    rep = dict(base=dict(ok=False), packages=[], finish=None, look=None, shot=None)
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
    if o['look']:
        optional(rep, 'look', 'look', 'apply')
    return rep, base


def setup_shot(rep, base, sid, with_module):
    e = dict(id=sid)
    rep.setdefault('shots', []).append(e)
    try:
        base.setup_shot(sid)
        sc = bpy.context.scene
        e.update(ok=sc.camera is not None, camera=sc.camera.name if sc.camera else None,
                 frames=[sc.frame_start, sc.frame_end])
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


def render(path, frame, samples, width=None, crop=None):
    import cuda_setup
    sc = bpy.context.scene
    cuda_setup.enable_cuda(sc)
    r = sc.render
    keep = (r.resolution_percentage, sc.cycles.samples, r.use_border, r.use_crop_to_border, r.filepath)
    sc.frame_set(frame)
    if width:
        r.resolution_percentage = max(1, round(width * 100 / r.resolution_x))
    sc.cycles.samples = min(sc.cycles.samples, samples)
    if crop:
        x0, y0, x1, y1 = crop
        r.use_border, r.use_crop_to_border = True, True
        r.border_min_x, r.border_max_x = min(x0, x1), max(x0, x1)
        r.border_min_y, r.border_max_y = 1 - max(y0, y1), 1 - min(y0, y1)
    r.image_settings.file_format = 'PNG'
    r.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    r.resolution_percentage, sc.cycles.samples, r.use_border, r.use_crop_to_border, r.filepath = keep
    return round(time.time() - t, 1)


def snapshot_for_lead():
    """In the lead's workspace, keep a copy of the last set of files that built: used if the final ones are broken."""
    role = os.path.expanduser('~/work/ROLE')
    if not (os.path.exists(role) and open(role).read().strip().startswith(('lead', 'solo'))):
        return
    good = os.path.join(HERE, '.good')
    os.makedirs(good, exist_ok=True)
    for f in ('base.py', 'regions.json', 'contracts.json', 'CONTRACT.md', 'SYNOPSIS.md'):
        if os.path.exists(os.path.join(HERE, f)):
            shutil.copy(os.path.join(HERE, f), os.path.join(good, f))


def main():
    o = options()
    os.makedirs(PREVIEW, exist_ok=True)
    out = os.path.join(PREVIEW, 'build_report.json')
    rep, base = build(o)
    if not rep['base']['ok']:
        json.dump(rep, open(out, 'w'), indent=1)
        print('BUILD base.build_base() failed:\n' + rep['base']['error'])
        sys.exit(1)
    print('BUILD base ok in %ss' % rep['base']['seconds'])
    for e in rep['packages']:
        print('BUILD %-8s %s%s' % (e['id'], e['status'], ' (%ss, %s objects, %s polygons)' % (e['seconds'], e['objects'], e['polygons']) if e['status'] == 'loaded' else ''))
        if 'error' in e:
            print(e['error'])
    if rep.get('regions_error'):
        print('BUILD ' + rep['regions_error'])
    for key in ('finish', 'look'):
        if rep[key]:
            print('BUILD %s.py %s' % (key, 'ok in %ss' % rep[key]['seconds'] if rep[key]['ok'] else 'FAILED:\n' + rep[key]['error']))
    shots, err = shot_list()
    if err:
        rep['contracts_error'] = err
        print('BUILD ' + err)
    rep['renders'] = {}
    todo = []                      # (shot id, frames to render)
    if o['shot']:
        n = dict((s['id'], s['frames']) for s in shots).get(o['shot'])
        ok = setup_shot(rep, base, o['shot'], o['shotmod'])
        sc = bpy.context.scene
        if rep['shot']:
            print('BUILD shot_%s.py %s' % (o['shot'].lower(), 'ok in %ss' % rep['shot']['seconds'] if rep['shot']['ok'] else 'FAILED:\n' + rep['shot']['error']))
        if not ok:
            print('BUILD base.setup_shot(%r) failed:\n%s' % (o['shot'], rep['shots'][-1].get('error', 'no camera')))
        else:
            a, b = sc.frame_start, sc.frame_end
            if n and b != n:
                print('BUILD warning: shot %s has frames %d..%d but the contract says %d frames' % (o['shot'], a, b, n))
            if o['preview']:
                todo.append((o['shot'], [a, (a + b) // 2, b]))
            if o['frame'] is not None:
                todo.append((o['shot'], [o['frame']]))
    else:
        all_ok = bool(shots)
        for s in shots:
            # each shot is set up in turn; without --shot no shot package is applied
            ok = setup_shot(rep, base, s['id'], False)
            all_ok = all_ok and ok
            if not ok:
                print('BUILD base.setup_shot(%r) failed:\n%s' % (s['id'], rep['shots'][-1].get('error', 'no camera')))
                continue
            sc = bpy.context.scene
            mid = (sc.frame_start + sc.frame_end) // 2
            if o['preview']:
                rep['renders'].update(do_renders(o, s['id'], [mid], preview=True))
            if o['frame'] is not None and s is shots[0]:
                rep['renders'].update(do_renders(o, s['id'], [o['frame']], preview=False))
        if all_ok and o['only'] is None and 'regions_error' not in rep:
            snapshot_for_lead()
    for sid, frames in todo:
        rep['renders'].update(do_renders(o, sid, frames, preview=frames.__len__() == 3 and o['preview']))
    sc = bpy.context.scene
    rep['totals'] = dict(objects=len(bpy.data.objects), lights=sum(ob.type == 'LIGHT' for ob in bpy.data.objects),
                         polygons=sum(len(ob.data.polygons) for ob in bpy.data.objects if ob.type == 'MESH' and ob.data),
                         resolution=[sc.render.resolution_x, sc.render.resolution_y], samples=sc.cycles.samples,
                         fps=sc.render.fps, camera=sc.camera.name if sc.camera else None)
    print('BUILD totals', rep['totals'])
    if o['save']:
        import cuda_setup
        cuda_setup.enable_cuda(sc)
        sc.frame_set(sc.frame_start)
        try:
            bpy.ops.file.pack_all()
        except Exception as e:
            print('BUILD pack_all:', e)
        p = os.path.join(HERE, 'scene_%s.blend' % o['shot'].lower() if o['shot'] else 'scene.blend')
        bpy.ops.wm.save_as_mainfile(filepath=p, compress=True)
        rep['saved'] = os.path.basename(p)
        print('BUILD saved', p)
    json.dump(rep, open(out, 'w'), indent=1)


def do_renders(o, sid, frames, preview):
    res = {}
    if bpy.context.scene.camera is None:
        print('BUILD no camera for %s: nothing rendered' % sid)
        return res
    for f in frames:
        if preview:
            p = os.path.join(PREVIEW, '%s_f%03d.png' % (sid, f))
            res[os.path.basename(p)] = render(p, f, o['samples'], width=o['width'] or 960)
        else:
            c = o['crop']
            tag = ('_crop_%03d_%03d_%03d_%03d' % tuple(round(v * 100) for v in c)) if c else ''
            p = os.path.join(PREVIEW, '%s_f%03d%s.png' % (sid, f, tag))
            res[os.path.basename(p)] = render(p, f, o['samples'], width=None if c else o['width'], crop=c)
        print('BUILD rendered %s in %ss' % (p, res[os.path.basename(p)]))
    return res


main()
