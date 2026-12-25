# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""CPU code task. A single request as JSON, a single bake, no scene files or author code.

    blender -b --factory-startup --disable-autoexec -t 8 --python-exit-code 1 -P ~/kit/medium/bake.py -- request.json

The node binds check/manifest.json and, on a trial, check/strip.png to the successful attempt.
"""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bpy
from mathutils import Vector
import reel
from medium import files, measure, play


def studio(item, folder):
    """One oblique view across the flow, fitted to the domain. The strike boxes themselves give scale."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    spec = item['spec']
    sc.render.engine, sc.cycles.device = 'CYCLES', 'CPU'
    sc.cycles.samples = reel.TEST_SAMPLES
    sc.cycles.use_denoising = True
    sc.render.fps = spec['fps']
    sc.render.resolution_x = sc.render.resolution_y = 256     # the long edge of the optical pilot
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.world = bpy.data.worlds.new('studio')
    sc.world.color = (.05, .05, .05)
    play.objects(dict(item, part='Trial'), folder)
    for obstacle in spec['strikes']:
        a, b = map(Vector, obstacle['box'])
        bpy.ops.mesh.primitive_cube_add(size=1, location=(a + b) / 2)
        bpy.context.object.dimensions = b - a
    a, b = map(Vector, spec['box'])
    center, size = (a + b) / 2, max(b - a)
    vx, vy, _ = spec['velocity']
    across = Vector((vy, -vx, 0))
    if not across.length:
        across = Vector((0, -1, 0))
    across.normalize()
    side = Vector((-across.y, across.x, 0))
    up = Vector((0, 0, 1))
    # Look slightly up at a rising jet to see it meet a ceiling, down at a fall to see the ground.
    # Fit all eight corners in the image.
    slope = -.25 if spec['regime'] == 'gas' and spec['velocity'][2] > 0 else .25
    eye = (across + slope * up).normalized()
    bpy.ops.object.camera_add(location=center + 3 * size * eye)
    sc.camera = cam = bpy.context.object
    cam.rotation_euler = (-eye).to_track_quat('-Z', 'Y').to_euler()
    cam.data.type = 'ORTHO'
    cam.data.clip_start, cam.data.clip_end = size / 100, size * 10
    cam.data.ortho_scale = max(sum(abs(x * y) for x, y in zip(axis, b - a)) for axis in (side, side.cross(eye)))
    # Scale the two softboxes with the set. Backlight for scattering, a strip reflected by liquid.
    for off, power in ((up - across + side, 120), (up + across - side, 40)):
        bpy.ops.object.light_add(type='AREA', location=center + size * off)
        light = bpy.context.object
        light.rotation_euler = (-off).to_track_quat('-Z', 'Y').to_euler()
        light.data.energy, light.data.size = power * size**2, size
    return sc


def strip(item, folder):
    sc = studio(item, folder)
    spec = item['spec']
    first, last = item['window']
    # The requested moment, with context at turn-on, turn-off and the end of the shot.
    n = spec['last'] + spec['first'] - 1
    context = {1, n} | {f for f in spec['emit'] if 1 <= f <= n}
    other = [f for f in range(first, last + 1) if f not in context]
    frames = sorted(context | set(reel.spread(other, reel.TILES - len(context))))
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        paths = []
        for f in frames:
            sc.frame_set(f)
            paths.append(Path(tmp) / ('%04d.png' % f))
            sc.render.filepath = str(paths[-1])
            bpy.ops.render.render(write_still=True)
        size = reel.make_sheet(folder / 'strip.png', paths, frames, [256, 256], min(len(frames), reel.COLS), 'ffmpeg')
    return dict(frames=frames, size=size, sha256=reel.digest(folder / 'strip.png'))


def main():
    req = json.loads(Path(sys.argv[-1]).read_text())
    spec = req['spec']
    folder = Path('out/check').absolute()
    folder.mkdir(parents=True)
    if spec['regime'] == 'grains':
        from medium import grains as solver
    else:
        from medium import flow as solver
    start = time.monotonic()
    rows = solver.bake(spec, folder)
    doc = dict(spec=spec, frames=rows, measured=measure(spec, rows),
               blender=bpy.app.version_string, solver_sha256=reel.digest(Path(solver.__file__)),
               seconds=round(time.monotonic() - start, 2),
               files={n: reel.digest(folder / n) for n in files(spec)})
    doc['bytes'] = sum((folder / n).stat().st_size for n in doc['files'])
    print('MEDIUM', spec['regime'], doc['measured'], doc['seconds'], 's', doc['bytes'], 'bytes', flush=True)
    if req.get('preview'):
        doc['strip'] = strip(dict(req['preview'], spec=spec), folder)
    (folder / 'manifest.json').write_text(json.dumps(doc, sort_keys=True, allow_nan=False, indent=1))


if __name__ == '__main__':
    main()
