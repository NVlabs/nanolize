# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Assembles the scene for one shot: base + packages (+ finish) (+ surface) (+ motion) (+ look) (+ cams) (+ shot).
Given; its interface is fixed.

    blender -b --factory-startup -t 8 -P out/build.py -- [--shot S1] [--only ID[,ID...]] [--no-look] [--no-cams]
            [--no-surface] [--no-motion] [--no-shot] [--preview] [--frame N] [--crop X0 Y0 X1 Y1] [--width W]
            [--samples N] [--save] [--children N]

  base.build_base()             shared scene, render settings, sky, cameras, stand-in boxes (collections PROXY_<ID>)
  region_<id>.build()           one package each, in the order of regions.json; on success PROXY_<ID> is deleted
  finish.finish()               optional: the integrator's fixes to the set
  surface.apply()               optional: a pass over the materials of the whole set
  motion.apply()                optional: a pass that makes the set move (secondary motion on what is there)
  look.apply()                  optional: lighting and look of the whole scene
  cams.apply()                  optional: camera setups that replace those of base.py
  base.setup_shot(SID)          makes that shot's camera active and sets its frame range (1..N)
  shot_<sid>.apply()            optional, only with --shot SID: the shot package (camera work, light balance, ...)

  # BEGIN CAMERA
  camlike.from_contract()       only for a shot whose entry in contracts.json has `camera_kind`: the shot's camera
                                becomes that small camera (~/kit/camlike.py), unless the shot's files made it one
  # END CAMERA
  shutter.decide()              only with --shot SID and without --no-shot: the motion blur of the shot, as the lock
                                will fix it (the shot's `shutter` in contracts.json; else what the shot's files
                                switched on; else the default of contracts.json; see ~/kit/shutter.py). The saved
                                file carries it.

Modules are looked for next to this file, then in ./live/ (other sessions' current files, where that folder exists).
Without --shot, --preview renders the middle frame of every shot; with --shot SID it renders the first, middle
and last frame of that shot. Every run writes out/preview/build_report.json.
Every picture this script renders is a still, to be looked at for detail: it is rendered without motion blur, as the
stills of the lock are, whatever the scene has switched on. The scene itself is not changed by that.
--preview without --shot sets up every shot in a Blender of its own, at most --children at a time (default: the
`preview_children` of contracts.json, else 4).
"""
import importlib
import importlib.util
import json
import os
import shutil
import sys

# Only source is release-pinned. Do not read or write adjacent timestamp caches.
sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True
import time
import traceback

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(HERE, 'live')
for _p in ('/home/c2v/kit', HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
if os.path.isdir(LIVE) and LIVE not in sys.path:
    sys.path.append(LIVE)
PREVIEW = os.path.join(HERE, 'preview')

import samehash  # noqa: E402
samehash.start()                                    # hash() of a text is the same in every build (~/kit/samehash.py)


def options():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    o = dict(shot=None, only=None, look=True, cams=True, surface=True, motion=True, shotmod=True, preview=False, frame=None, crop=None, width=None,
             samples=48, save=False, views=False, strips=False, seconds=40, children=None)
    i = 0
    while i < len(a):
        k = a[i]
        if k in ('--views', '--strips'):
            o[k[2:]] = o['save'] = True
            i += 1
        # BEGIN VERSIONS
        elif k == '--version':
            o['version'] = (a[i + 1], int(a[i + 2]))
            i += 3
        # END VERSIONS
        elif k == '--seconds':
            o['seconds'] = int(a[i+1])
            i += 2
        elif k == '--shot':
            o['shot'] = a[i + 1].strip().upper(); i += 2
        elif k == '--only':
            o['only'] = [s.strip().upper() for s in a[i + 1].split(',') if s.strip()]; i += 2
        elif k == '--no-look':
            o['look'] = False; i += 1
        elif k == '--no-cams':
            o['cams'] = False; i += 1
        elif k == '--no-surface':
            o['surface'] = False; i += 1
        elif k == '--no-motion':
            o['motion'] = False; i += 1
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
        # BEGIN TIME
        elif k == '--keep-blends':               # a paired strip may be asked of every proposal and shot
            o['save'] = o['keep_blends'] = True; i += 1
        # END TIME
        elif k == '--save':
            o['save'] = True; i += 1
        elif k == '--children':
            o['children'] = int(a[i + 1]); i += 2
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
    # BEGIN COMPOSE
    if notices:
        notices.owner(key)
    # END COMPOSE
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
    # BEGIN OWNER
    # A set preview still tests every package together. A shot leaves out even the stand-ins of other shots.
    outside = set()
    if ids and o['shot'] and o['shotmod']:
        outside = {rid for rid, r in zip(ids, regs) if r.get('only_shots') and o['shot'] not in r['only_shots']}
    # END OWNER
    for rid in ids:
        e = dict(id=rid)
        rep['packages'].append(e)
        name = 'region_' + rid.lower()
        # BEGIN OWNER
        if rid in outside:
            e.update(status='outside shot', standins_removed=drop_collection('PROXY_' + rid))
            continue
        # END OWNER
        if o['only'] is not None and rid not in o['only']:
            e['status'] = 'skipped, stand-ins kept'; continue
        if find(name + '.py') is None:
            e['status'] = 'missing, stand-ins kept'; continue
        # BEGIN COMPOSE
        if notices:
            notices.owner(rid)
        # END COMPOSE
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


def cam_frames(as_lock):
    """The frames at which a camera's path is reported. as_lock: the frames at which the lock will check this shot's
    camera (kit/reel.py camera_frames: for a long take the places of its grid), counted in the scene's own range;
    else the first, the middle and the last frame."""
    sc = bpy.context.scene
    if not as_lock:
        return [sc.frame_start, (sc.frame_start + sc.frame_end) // 2, sc.frame_end]
    spec = importlib.util.spec_from_file_location('kit_reel', os.path.join('/home/c2v/kit', 'reel.py'))   # by its path, as shutter.py below
    reel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reel)
    return [sc.frame_start + f - 1 for f in reel.camera_frames(sc.frame_end - sc.frame_start + 1, load_json('contracts.json')[0])]


def cam_path(as_lock):
    """Where the active camera is, and its lens. A view of the set (as_lock) reads it at the frames the lock checks:
    the scheduler writes the contract of a chosen camera from this path, and a contract is checked at the instants
    it was written from. A build with the shot module keeps the three frames it always had: nobody writes a
    contract from it, and on a heavy set every change of frame costs seconds."""
    sc = bpy.context.scene
    cam, out = sc.camera, []
    if cam is None:
        return out
    for f in cam_frames(as_lock):
        sc.frame_set(f)
        if sc.camera != cam:
            raise RuntimeError('camera changed at frame %d' % f)
        out.append(dict(frame=f, location=[round(x, 3) for x in cam.matrix_world.translation], lens=round(cam.data.lens, 2)))
    return out


def setup_shot(rep, base, sid, with_module):
    e = dict(id=sid)
    # BEGIN COMPOSE
    if notices:
        notices.owner('base', sid)
    # END COMPOSE
    rep.setdefault('shots', []).append(e)
    try:
        base.setup_shot(sid)
        sc = bpy.context.scene
        e.update(ok=sc.camera is not None, camera=sc.camera.name if sc.camera else None,
                 frames=[sc.frame_start, sc.frame_end])
        if rep.get('cams') and rep['cams'].get('ok'):
            f0, sub0 = sc.frame_current, sc.frame_subframe
            try:                                    # measuring the camera must not leave the scene at the last frame
                e['path'] = cam_path(not with_module)
            finally:
                sc.frame_set(f0, subframe=sub0)
                if not sc.camera or sc.camera.name != e['camera']:
                    raise RuntimeError('camera changed restoring setup')
    except Exception:
        e.update(ok=False, error=traceback.format_exc())
        return False
    if with_module and find('shot_%s.py' % sid.lower()) is not None:
        # BEGIN COMPOSE
        if notices:
            notices.owner('shot_' + sid.lower(), sid)
        # END COMPOSE
        t = time.time()
        try:
            importlib.import_module('shot_' + sid.lower()).apply()
            sc = bpy.context.scene
            rep['shot'] = dict(ok=True, seconds=round(time.time() - t, 1), camera=sc.camera.name if sc.camera else None,
                               frames=[sc.frame_start, sc.frame_end])
        except Exception:
            rep['shot'] = dict(ok=False, error=traceback.format_exc())
    # BEGIN CAMERA
    try:
        con, err = load_json('contracts.json')
        row = next((s for s in (con or {}).get('shots', []) if isinstance(s, dict) and str(s.get('id', '')).upper() == sid.upper()), {})
        if str(row.get('camera_kind') or '').strip().lower() not in ('', 'none'):
            row['camera_kind'] = str(row['camera_kind']).strip().lower()
            spec = importlib.util.spec_from_file_location('kit_camlike', os.path.join('/home/c2v/kit', 'camlike.py'))
            camlike = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(camlike)
            make = camlike.from_contract if with_module else camlike.preview_lens
            e['camera_kind'] = make(bpy.context.scene, con, sid)
            if not with_module and 'path' in e:
                frame, sub = sc.frame_current, sc.frame_subframe
                try:
                    e['path'] = cam_path(True)
                finally:
                    sc.frame_set(frame, subframe=sub)
    except Exception:
        e.update(ok=False, error=traceback.format_exc())
        return False
    # END CAMERA
    if with_module:
        # The motion blur of the shot, by the rule the lock applies (shutter.py): what this build shows and saves
        # is what the lock will find. A set-up without the shot module is a view of the set and is left alone.
        try:
            # by its path: a file of that name next to this one is not the kit's
            spec = importlib.util.spec_from_file_location('kit_shutter', os.path.join('/home/c2v/kit', 'shutter.py'))
            shutter = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(shutter)
            con, err = load_json('contracts.json')
            e['shutter'] = dict(error=err) if err else shutter.decide(bpy.context.scene, con, sid)
        except Exception:
            e['shutter'] = dict(error=traceback.format_exc())
    return e['ok']


def render(path, frame, samples, width=None, crop=None):
    import cuda_setup
    sc = bpy.context.scene
    cuda_setup.enable_cuda(sc)
    r = sc.render
    keep = (r.resolution_percentage, sc.cycles.samples, r.use_border, r.use_crop_to_border, r.filepath, r.use_motion_blur)
    camera = sc.camera
    sc.frame_set(frame)
    if sc.camera != camera:
        raise RuntimeError('camera changed at frame %d' % frame)
    resolution = r.resolution_x, r.resolution_y
    if width:
        r.resolution_x, r.resolution_y = width, round(width * resolution[1] / resolution[0])
        r.resolution_percentage = 100
    sc.cycles.samples = min(sc.cycles.samples, samples)
    if crop:
        x0, y0, x1, y1 = crop
        r.use_border, r.use_crop_to_border = True, True
        r.border_min_x, r.border_max_x = min(x0, x1), max(x0, x1)
        r.border_min_y, r.border_max_y = 1 - max(y0, y1), 1 - min(y0, y1)
    r.image_settings.file_format = 'PNG'
    r.filepath = path
    r.use_motion_blur = False                       # a still is for detail; the scene has its shutter again below
    t = time.time()
    bpy.ops.render.render(write_still=True)
    r.resolution_x, r.resolution_y = resolution
    r.resolution_percentage, sc.cycles.samples, r.use_border, r.use_crop_to_border, r.filepath, r.use_motion_blur = keep
    return round(time.time() - t, 1)


def snapshot_for_lead():
    """In the lead's workspace, keep a copy of the last set of files that built: used if the final ones are broken."""
    role = os.path.join(os.path.dirname(HERE), 'ROLE')
    if not (os.path.exists(role) and open(role).read().strip().startswith(('lead', 'solo'))):
        return
    good = os.path.join(HERE, '.good')
    os.makedirs(good, exist_ok=True)
    for f in ('base.py', 'regions.json', 'contracts.json', 'CONTRACT.md', 'SYNOPSIS.md'):
        if os.path.exists(os.path.join(HERE, f)):
            shutil.copy(os.path.join(HERE, f), os.path.join(good, f))


def isolated(o):
    """S1a. A fresh factory startup for each setup, including interactive previews."""
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    import re
    import subprocess
    import tempfile

    root, kit = Path(HERE), Path('/home/c2v/kit')
    children = ['preview'] + [k for k in ('views', 'strips') if o[k]]
    sources = [f for f in root.iterdir() if f.is_file() and not f.name.startswith('.')
               and f.suffix not in ('.blend', '.blend1', '.log') and f.name != 'setstats.json']
    assets = [p for p in root.iterdir() if p.is_dir() and not p.name.startswith('.')
              and p.name not in ('live', 'preview', 'strips', 'views', 'check', '__pycache__')]
    blender = [bpy.app.binary_path, '-b', '--disable-autoexec', '-t', '8', '--python-exit-code', '1']
    with tempfile.TemporaryDirectory(dir=root, prefix='.preview-') as tmp:
        stage = Path(tmp)
        for sub in children:
            if (root / sub).exists():
                (root / sub).rename(stage / ('old-' + sub))
            (stage / sub).mkdir()
        shots, err = shot_list()
        ids = [s['id'] for s in shots]
        if err or not ids or len(ids) != len(set(ids)) or any(not re.fullmatch('[A-Z0-9]+', sid) for sid in ids):
            raise ValueError(err or 'invalid shot list')
        con = load_json('contracts.json')[0]
        w, h = con.get('resolution', [3840, 2160])
        n = o['children'] if o['children'] is not None else con.get('preview_children', 4)
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 32:
            raise ValueError('preview children: %r' % (n,))

        def proof(s):
            sid, mid = s['id'], (1+s['frames'])//2
            d = stage / ('shot-' + sid)
            d.mkdir()
            for src in sources:
                shutil.copyfile(src, d / src.name)
            for src in assets:
                shutil.copytree(src, d / src.name, symlinks=True)
            if os.path.isdir(LIVE):
                (d / 'live').symlink_to(LIVE)
            opts = ['--shot', sid, '--no-shot', '--frame', str(mid), '--width', str(o['width'] or 960),
                    '--samples', str(o['samples'])]
            opts += ['--no-' + k for k in ('look', 'cams', 'surface', 'motion') if not o[k]]
            if o['only'] is not None:
                opts += ['--only', ','.join(o['only'])]
            if o['save']:
                opts.append('--save')
            with (root / ('build_' + sid + '.log')).open('w') as log:
                def run(cmd):
                    subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True)
                run(blender + ['--factory-startup', '-P', d / 'build.py', '--'] + opts)
                rep = json.loads((d / 'preview/build_report.json').read_text())
                setup, = rep['shots']
                pic = '%s_f%03d.png' % (sid, mid)
                if (not rep['base']['ok'] or rep['shot'] is not None or not setup['ok'] or setup['id'] != sid
                        or setup['camera'] != 'CAM_' + sid or setup['frames'] != [1,s['frames']] or set(rep['renders']) != {pic}):
                    raise RuntimeError('invalid set setup for ' + sid)
                (d / 'preview' / pic).replace(stage / 'preview' / pic)
                blend = d / ('scene_%s.blend' % sid.lower())
                if o['views']:
                    run(blender + [blend, '-P', kit / 'setview.py', '--', sid, str(w), str(h), str(o['seconds']), '2'])
                # BEGIN VERSIONS
                # The guard still needs the middle frame. A vote may need another moment of one shot.
                at = o.get('version')
                if at and at[0] == sid and at[1] != mid:
                    run(blender + [blend, '-P', kit / 'setview.py', '--', sid, str(w), str(h), str(o['seconds']), '2', str(at[1])])
                if o['strips'] and at and at[0] != sid:
                    (d / 'strips').mkdir()
                elif o['strips']:
                    extra = [str(at[1])] if at else []
                    run(blender + [blend, '-P', kit / 'strip.py', '--', sid, str(min(960,w)), '48', str(max(5,o['seconds']//2))] + extra)
                # OLD: if o['strips']:
                    # OLD: run(blender + [blend, '-P', kit / 'strip.py', '--', sid, str(min(960,w)), '48', str(max(5,o['seconds']//2))])
                # END VERSIONS
                    sd = d / 'strips'
                    inputs = [x for k in (1,2,3) for x in ('-i', sd / ('%s_%d.png' % (sid,k)))]
                    run(['ffmpeg','-loglevel','error','-y'] + inputs + ['-filter_complex','hstack=3','-q:v','3',sd / (sid+'.jpg')])
                for sub in children[1:]:
                    for f in (d / sub).iterdir():
                        f.replace(stage / sub / f.name)
                if len(children) > 1 and s is shots[-1]:
                    run(blender + [blend, '-P', kit / 'setstats.py'])
                    (d / 'setstats.json').replace(stage / 'setstats.json')
                if o['save'] and (len(children) == 1 or s is shots[-1]):
                    blend.replace(stage / blend.name)
                # BEGIN COMPOSE
                elif o['save'] and notices:          # every shot goes to the check of the assembled scene
                    blend.replace(stage / blend.name)
                # END COMPOSE
                # BEGIN TIME
                elif o.get('keep_blends'):
                    blend.replace(stage / blend.name)
                # END TIME
                if o['frame'] is not None and s is shots[0]:
                    extra = ['--frame', str(o['frame'])]
                    if o['crop']:
                        extra += ['--crop', *map(str, o['crop'])]
                    elif o['width']:
                        extra += ['--width', str(o['width'])]
                    run(blender + ['--factory-startup','-P',d / 'build.py','--'] + opts[:3] + extra + opts[7:])
                    more = json.loads((d / 'preview/build_report.json').read_text())
                    if not more.get('renders'):
                        raise RuntimeError('missing requested frame')
                    rep['renders'].update(more['renders'])
                    # BEGIN COMPOSE
                    if notices:
                        notices.combine(rep, [rep, more])
                    # END COMPOSE
                    for f in (d / 'preview').glob('*.png'):
                        f.replace(stage / 'preview' / f.name)
            shutil.rmtree(d)
            return rep

        with ThreadPoolExecutor(max_workers=n) as pool:
            reports = list(pool.map(proof, shots))
        def modules(rep):
            return ([(e['id'], e['status']) for e in rep['packages']],
                    [(rep.get(k) or {}).get('ok') for k in ('finish','surface','motion','look','cams')])
        result = reports[-1]
        if any(modules(r) != modules(result) for r in reports):
            raise RuntimeError('set modules differ between shots')
        result.update(per_shot=True, shots=[r['shots'][0] for r in reports],
                      renders={k:v for r in reports for k,v in r['renders'].items()})
        # BEGIN COMPOSE
        if notices:
            notices.combine(result, reports)
        # END COMPOSE
        (stage / 'preview/build_report.json').write_text(json.dumps(result, indent=1))
        for f in list(stage.glob('*.blend')) + list(stage.glob('*.json')) + [stage / sub for sub in reversed(children)]:
            f.replace(root / f.name)
        if o['only'] is None and not any(r.get('regions_error') for r in reports):
            snapshot_for_lead()


def main():
    o = options()
    # BEGIN COMPOSE
    global notices
    notices, contract = None, load_json('contracts.json')[0]
    if isinstance(contract, dict) and 'compose' in contract:
        spec = importlib.util.spec_from_file_location('compose_warn', '/home/c2v/kit/compose_warn.py')
        notices = sys.modules['compose_warn'] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(notices)
        notices.begin(o['shot'])
    # END COMPOSE
    if o['preview'] and not o['shot']:
        return isolated(o)
    os.makedirs(PREVIEW, exist_ok=True)
    out = os.path.join(PREVIEW, 'build_report.json')
    rep, base = build(o)
    if not rep['base']['ok']:
        # BEGIN COMPOSE
        if notices:
            notices.finish(rep)
        # END COMPOSE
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
    for key in ('finish', 'surface', 'motion', 'look', 'cams'):
        if rep.get(key):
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
    if o['save'] and o['shot'] and not (rep.get('shots') and rep['shots'][-1].get('ok')):
        print('BUILD not saved: shot %s could not be set up' % o['shot'])
    elif o['save']:
        import cuda_setup
        cuda_setup.enable_cuda(sc)
        camera = sc.camera
        sc.frame_set(sc.frame_start)
        if not camera or sc.camera != camera:
            raise RuntimeError('camera changed at save')
        try:
            bpy.ops.file.pack_all()
        except Exception as e:
            print('BUILD pack_all:', e)
        p = os.path.join(HERE, 'scene_%s.blend' % o['shot'].lower() if o['shot'] else 'scene.blend')
        bpy.ops.wm.save_as_mainfile(filepath=p, compress=True)
        rep['saved'] = os.path.basename(p)
        print('BUILD saved', p)
    # BEGIN COMPOSE
    if notices:
        notices.finish(rep)
    # END COMPOSE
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
