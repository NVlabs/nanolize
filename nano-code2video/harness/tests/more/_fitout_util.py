# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Helpers of the fitout_* tests (the leading underscore keeps the test job from running this file)."""
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
tmp = tempfile.TemporaryDirectory()
work = Path(tmp.name)

HEAD = '''
import sys, json, math
sys.path.insert(0, %r)
import bpy, numpy as np
from mathutils import Matrix, Vector
from fitout import parts
from fitout.parts import via


def co(ob):
    """World positions of an object's vertices as the renderer will have them."""
    e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = e.to_mesh()
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', v)
    e.to_mesh_clear()
    M = np.array(ob.matrix_world)
    return v.reshape(-1, 3).astype(float) @ M[:3, :3].T + M[:3, 3]
''' % str(tree / "kit")


def blender(body, *args, src=None, timeout=800):
    """Run a script in headless Blender with scripts in files switched off; returns what it printed."""
    script = work / ("s%d.py" % len(list(work.glob("s*.py"))))
    script.write_text(HEAD + body)
    cmd = ["blender", "-b", "--disable-autoexec", "-t", "4", "--python-exit-code", "1"]
    cmd += [str(src)] if src else ["--factory-startup"]
    cmd += ["-P", str(script), "--", *map(str, args)]
    p = subprocess.run(cmd, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
    if p.returncode != 0:                                            # show the error itself, not only the output's end
        i = p.stdout.rfind('Traceback')
        raise AssertionError(p.stdout[i:i + 3000] if i >= 0 else p.stdout[-3000:])
    return p.stdout


def rows(out, key):
    """The words after `key` on every output line that starts with it."""
    got = [line[len(key):].split() for line in out.splitlines() if line.startswith(key)]
    assert got, "no line %r in:\n%s" % (key, out[-2000:])
    return got
