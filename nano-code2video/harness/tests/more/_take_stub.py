# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""For the tests of a lock that stops: the reel's own program (kit/reel.main) run in a task's work folder without
Blender, on a clock the test controls, as tests/more/take_clock.py runs it. Every render costs `cost` seconds of that
clock; the task's clock is the DEADLINE file the node wrote into the work folder, and the reel is asked as a lock
asks it (--task). What it printed goes to out/build.log, as the lock's command sends it there."""
import contextlib
import io
import sys
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import patch


def reel_in(reel, work, cost, frames=48):
    """(exit code, what it printed) of the reel of a lock in this work folder."""
    out, clock = Path(work) / 'out', [0.0]
    r = Obj(fps=24, fps_base=1, resolution_x=256, resolution_y=144, image_settings=Obj(), use_motion_blur=False)
    sc = Obj(render=r, frame_end=frames, camera='camera', timeline_markers=[], cycles=Obj(), update_tag=lambda: None)

    def seek(frame):
        sc.frame = frame

    def render(write_still):
        clock[0] += cost
        Path(r.filepath).write_text(str(sc.frame))
        return {'FINISHED'}

    sc.frame_set = seek
    bpy = Obj(context=Obj(scene=sc), data=Obj(filepath=str(out / 'scene_s1.blend')), ops=Obj(render=Obj(render=render)))
    modules = dict(bpy=bpy, shutter=Obj(decide=lambda sc, con, sid: dict(why='file')), cuda_setup=Obj(enable_cuda=lambda sc: []),
                   idpass=Obj(FFMPEG='unused'))
    with patch.dict(sys.modules, modules), patch.object(sys, 'argv', ['blender', '--', '--shot', 'S1', '--task']), \
            patch.object(sys, 'path', list(sys.path)), \
            patch.multiple(reel, started=lambda: 0.0, time=Obj(time=lambda: clock[0]), watchdog=lambda _: None):
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            rc = reel.main()
    with open(out / 'build.log', 'a') as f:
        f.write(log.getvalue())
    return rc, log.getvalue()
