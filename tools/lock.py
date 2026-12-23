"""Lock step of one shot file: writes the render settings of the delivered film into the saved scene.

    blender -b --factory-startup --disable-autoexec out/build/LA.S1/base.blend -t 8 -P tools/lock.py -- LA S1 locked.blend

The original process timed a full-size render to set a per-shot budget.
Read those limits from reference/blends/<scene>.<shot>.json so the build does not
need calibration renders. Actual sampling can vary with GPU and workload.

The output is ready to render or to receive the selected lighting pass."""
import json
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'kit'))
import cuda_setup  # noqa: E402

args = sys.argv[sys.argv.index('--') + 1:]
SCENE, SID = args[0], args[1].upper()
LOCK = json.loads((ROOT / 'reference' / 'blends' / f'{SCENE}.{SID}.json').read_text())['lock']
con = json.loads((ROOT / 'scenes' / SCENE / 'contracts.json').read_text())
shot = [s for s in con['shots'] if str(s['id']).upper() == SID][0]
N = int(shot['frames'])

sc = bpy.context.scene
r, c = sc.render, sc.cycles
print('LOCK devices', cuda_setup.enable_cuda(sc))          # Cycles, GPU, one tile per frame
sc.frame_start, sc.frame_end = 1, N
r.fps, r.fps_base = int(con.get('fps', 24)), 1.0
r.resolution_x, r.resolution_y, r.resolution_percentage = 3840, 2160, 100
r.compositor_device = 'CPU'
r.use_persistent_data = True
r.use_border = False
r.use_crop_to_border = False
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
r.image_settings.color_depth = '8'
r.image_settings.compression = 15
if hasattr(c, 'denoising_use_gpu'):
    c.denoising_use_gpu = True
c.samples = int(LOCK['samples'])                           # upper bound; sampling stops at the time limit, and
c.time_limit = float(LOCK['time_limit'])                   # earlier wherever the scene's noise threshold is met
import shutter
shutter.decide(sc, con, SID)
sc.update_tag()
sc.frame_set(1)
if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=args[2], compress=True):
    raise RuntimeError('Blender did not save the shot')
print('LOCK saved', bpy.data.filepath, 'frames 1..%d' % N, 'samples', c.samples, 'time limit %.3f s' % c.time_limit)
