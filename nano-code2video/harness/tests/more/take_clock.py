# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Exercise reel.main with controlled seek and render costs, including a discarded pass."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import patch

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401
from take import reel


def schedule(seek_seconds, cost):
    with tempfile.TemporaryDirectory() as tmp:
        folder, clock = Path(tmp), [0.0]
        r = Obj(fps=24, fps_base=1, resolution_x=3840, resolution_y=2160, image_settings=Obj(), use_motion_blur=False)
        sc = Obj(render=r, frame_end=960, camera='camera', timeline_markers=[], cycles=Obj(), update_tag=lambda: None)

        def seek(frame):
            clock[0] += seek_seconds
            sc.frame = frame

        def render(write_still):
            clock[0] += cost(sc.frame)
            Path(r.filepath).write_text(str(sc.frame))
            return {'FINISHED'}

        def sheet(path, files, frames, tile, cols, ff, top):
            path.write_text('sheet')
            return [cols * tile[0], -(-len(files) // cols) * tile[1]]

        def film(folder, frames, n, fps, dest, *args):
            dest.write_text('movie')
            return n

        sc.frame_set = seek
        bpy = Obj(context=Obj(scene=sc), data=Obj(filepath=str(folder / 'scene_s1.blend')), ops=Obj(render=Obj(render=render)))
        modules = dict(bpy=bpy, shutter=Obj(), cuda_setup=Obj(enable_cuda=lambda sc: []), idpass=Obj(FFMPEG='unused'))
        args = ['blender', '--', '--shot', 'S1', '--minutes', '12', '--samples', '16']
        with patch.dict(sys.modules, modules), patch.object(sys, 'argv', args), patch.object(sys, 'path', list(sys.path)), \
             patch.multiple(reel, started=lambda: 0.0, time=Obj(time=lambda: clock[0]), watchdog=lambda _: None,
                            make_sheet=sheet, make_film=film):
            log = io.StringIO()
            with contextlib.redirect_stdout(log):
                rc = reel.main()
            assert rc == 0, log.getvalue()
            return json.loads((folder / 'check/reel.json').read_text())


class Budget(unittest.TestCase):
    def test_coarsest(self):
        m = schedule(0, lambda f: 12)
        self.assertEqual(m['every'], 24)
        self.assertEqual(len(m['frames']), 41)

    def test_seek(self):
        self.assertEqual(schedule(1, lambda f: 1)['seconds_per_frame'], 2)

    def test_discard(self):
        coarse = set(reel.reel_frames(960, 16))
        m = schedule(0, lambda f: 2 if f in coarse else 15)
        self.assertEqual(m['every'], 16)
        self.assertTrue(set(m['cut_short']) <= set(m['frames']), m['cut_short'])


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
