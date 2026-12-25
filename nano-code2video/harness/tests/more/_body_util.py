# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Helpers of the body_* tests (the leading underscore keeps the test job from running this file)."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
asset = tree / "tests" / "data" / "closeup" / "hand_hm08_L.npz"
os.environ["C2V_CLOSEUP_HAND"] = str(asset)
sys.path.insert(0, str(tree / "kit"))
tmp = tempfile.TemporaryDirectory()
work = Path(tmp.name)

HEAD = '''
import sys, os
sys.path.insert(0, %r)
os.environ["C2V_CLOSEUP_HAND"] = %r
import bpy, numpy as np
from mathutils import Matrix, Vector
''' % (str(tree / "kit"), str(asset))


def blender(body, *args, autoexec_off=True, src=None, timeout=600):
    """Run a script in headless Blender; returns its output. The script must print lines the test reads."""
    script = work / ("s%d.py" % len(list(work.glob("s*.py"))))
    script.write_text(HEAD + body)
    cmd = ["blender", "-b"] + (["--disable-autoexec"] if autoexec_off else []) + ["-t", "4", "--python-exit-code", "1"]
    cmd += [str(src)] if src else ["--factory-startup"]
    cmd += ["-P", str(script), "--", *map(str, args)]
    p = subprocess.run(cmd, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
    assert p.returncode == 0, p.stdout[-3000:]
    return p.stdout


def values(out, key):
    """The numbers after `key` on the output line that starts with it."""
    for line in out.splitlines():
        if line.startswith(key):
            return [float(x) for x in line[len(key):].split()]
    raise AssertionError("no line %r in:\n%s" % (key, out[-2000:]))
