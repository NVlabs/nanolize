"""Apply the sampling budget and shutter settings for one 4K shot."""
import json
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'kit'))
import cuda_setup  # noqa: E402

args = sys.argv[sys.argv.index('--') + 1:]
SCENE, SID = args[0], args[1].upper()
PROFILE = json.loads((ROOT / 'reference/shots.json').read_text())[SCENE + '.' + SID]
LOCK = PROFILE['lock']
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
if PROFILE['kit'] != 'manual':
    import shutter
    shutter.decide(sc, con, SID)
sc.update_tag()
sc.frame_set(1)
if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=args[2], compress=True):
    raise RuntimeError('Blender did not save the shot')
print('LOCK saved', bpy.data.filepath, 'frames 1..%d' % N, 'samples', c.samples, 'time limit %.3f s' % c.time_limit)
