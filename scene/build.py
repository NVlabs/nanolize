"""Build the rally shot with Blender and save its packed scene."""

import argparse
import importlib
import importlib.util
import json
import os
import sys

# Only source is release-pinned. Do not read or write adjacent timestamp caches.
sys.dont_write_bytecode = True
import time
import traceback

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))

KIT = os.path.join(HERE, "kit")
WATER = os.path.join(os.path.dirname(HERE), "water")
sys.path[:0] = [HERE, KIT, WATER]
os.environ["C2V_ASSETS_ALLOWED"] = "1"
import settings
import assets


def find(name):
    path = os.path.join(HERE, name)
    return path if os.path.isfile(path) else None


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
        if sc.camera != cam:
            raise RuntimeError('camera changed at frame %d' % f)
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
                if not sc.camera or sc.camera.name != e['camera']:
                    raise RuntimeError('camera changed restoring setup')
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
    # BEGIN CAMERA
    try:
        con, err = load_json('contracts.json')
        row = next((s for s in (con or {}).get('shots', []) if isinstance(s, dict) and str(s.get('id', '')).upper() == sid.upper()), {})
        if str(row.get('camera_kind') or '').strip().lower() not in ('', 'none'):
            row['camera_kind'] = str(row['camera_kind']).strip().lower()
            spec = importlib.util.spec_from_file_location('kit_camlike', os.path.join(KIT, 'camlike.py'))
            camlike = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(camlike)
            make = camlike.from_contract if with_module else camlike.preview_lens
            e['camera_kind'] = make(bpy.context.scene, con, sid)
            if not with_module and 'path' in e:
                frame, sub = sc.frame_current, sc.frame_subframe
                try:
                    e['path'] = cam_path()
                finally:
                    sc.frame_set(frame, subframe=sub)
    except Exception:
        e.update(ok=False, error=traceback.format_exc())
        return False
    # END CAMERA
    if with_module:


        try:
            # by its path: a file of that name next to this one is not the kit's
            spec = importlib.util.spec_from_file_location('kit_shutter', os.path.join(KIT, 'shutter.py'))
            shutter = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(shutter)
            con, err = load_json('contracts.json')
            e['shutter'] = dict(error=err) if err else shutter.decide(bpy.context.scene, con, sid)
        except Exception:
            e['shutter'] = dict(error=traceback.format_exc())
    return e['ok']


_spec = importlib.util.spec_from_file_location('kit_channels', os.path.join(KIT, 'channels.py'))   # by its path: out/ is ahead of the kit
_channels = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_channels)
setup_shot = _channels.around(setup_shot, HERE)
optional = _channels.before_cams(optional, HERE)


def main():
    parser = argparse.ArgumentParser(description="Build the 40-second rally scene")
    parser.add_argument("--shot", choices=["S1"], default="S1")
    parser.add_argument("--weather", choices=["rainy", "dry"], default="rainy")
    parser.add_argument("--save", action="store_true", help="Write the packed scene beside this script")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    contract, error = load_json("contracts.json")
    if error:
        raise RuntimeError(error)
    rainy = args.weather == "rainy"
    settings.for_build(contract, ["weather=rain" if rainy else "weather=dry"])
    if not os.path.isfile(os.path.join(HERE, "data", "channels.npz")):
        raise FileNotFoundError("Run scene/simulate.py with Blender's Python before building the scene.")
    assets.index()
    report, base = build(dict(only=None, surface=False, motion=True, look=True, cams=True))
    if "regions_error" in report:
        raise RuntimeError(report["regions_error"])
    for region in report["packages"]:
        if region["status"] != "loaded":
            raise RuntimeError(f'{region["id"]} failed: {region.get("error", region["status"])}')
        print("BUILD", region["id"], region["objects"], "objects", region["seconds"], "s", flush=True)
    for key in ("base", "finish", "motion", "look", "cams"):
        stage = report.get(key) or {}
        if not stage.get("ok"):
            raise RuntimeError(f'{key} failed: {stage.get("error", "module missing")}')
    if not setup_shot(report, base, args.shot, True):
        raise RuntimeError(report["shots"][-1].get("error", "Shot setup failed"))
    if not (report.get("shot") or {}).get("ok"):
        raise RuntimeError(report.get("shot") or "Missing shot")
    shutter = report["shots"][-1].get("shutter") or {}
    if "error" in shutter:
        raise RuntimeError(shutter["error"])
    scene = bpy.context.scene
    scene["c2v_settings"] = json.dumps(settings.values(), sort_keys=True)
    # Apply the final shot settings after metering. Bounds are in seconds of Cycles sampling.
    render = scene.render
    render.compositor_device = "CPU"
    render.use_persistent_data = True
    render.use_border = render.use_crop_to_border = False
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGB"
    render.image_settings.color_depth = "8"
    render.image_settings.compression = 15
    render.resolution_percentage = 100
    scene.cycles.samples = 2048
    scene.cycles.transparent_max_bounces = 51 if rainy else 40
    scene.cycles.time_limit = 366.5218200683594 if rainy else 353.6022033691406
    if hasattr(scene.cycles, "denoising_use_gpu"):
        scene.cycles.denoising_use_gpu = True
    polys = sum(len(ob.data.polygons) for ob in bpy.data.objects if ob.type == "MESH" and ob.data)
    print("BUILD totals", len(bpy.data.objects), "objects", polys, "polygons", scene.camera.name, scene.cycles.samples, "samples")
    if args.save:
        import cuda_setup
        cuda_setup.enable_cuda(scene)
        camera = scene.camera
        scene.frame_set(scene.frame_start)
        if not camera or scene.camera != camera:
            raise RuntimeError("Camera changed at save")
        bpy.ops.file.pack_all()
        path = os.path.join(HERE, "scene_s1.blend" if rainy else "scene_dry.blend")
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
        print("BUILD saved", path)


if __name__ == "__main__":
    main()
