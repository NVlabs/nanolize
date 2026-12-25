# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The same code builds the same scene: Python's hash() of a text.

Python salts the hash of a text anew in every process. A package that seeds its random numbers with hash('third shelf'),
or that walks a set of names, therefore builds another scene in every Blender: the version a judge saw is not the one
the lock builds, and nothing that was measured on one build holds for the next. A fixed PYTHONHASHSEED ends that, but
Blender's own Python reads no environment unless Blender is started with --python-use-system-env, and the salt is
chosen before any script runs. So the build script calls start() first: it starts the same Blender once more, with the
same command line and the salt fixed at 0. That costs one more start of an empty Blender (half a second) for each
build, and nothing else differs in the second process: the user's own packages and PYTHONPATH stay out, as they are
by default.

This is about the salt only. Code that seeds from the clock, from os.urandom or from random without a seed still
builds another scene each time, and hash() of a text still differs between Python versions: a seed that is a number,
or zlib.crc32 of a name, is the better habit."""
import os
import sys

MARK = 'C2V_SAMEHASH'      # set for the second process alone: it never starts a third


def start():
    """Returns in a process whose hash of a text is fixed; else this process becomes that one."""
    again = os.environ.pop(MARK, None)
    if not sys.flags.hash_randomization:
        return
    try:
        with open('/proc/self/cmdline', 'rb') as f:     # the command as it was given (sys.argv may have lost options by now)
            argv = [os.fsdecode(x) for x in f.read().split(b'\0')[:-1]]
    except OSError:
        argv = []
    if again or not argv:
        print('BUILD note: this Python keeps its own salt for hash(): a build that depends on hash() or on the order of a set differs from run to run', flush=True)
        return
    import bpy
    env = {k: v for k, v in os.environ.items() if not k.startswith('PYTHON') or k == 'PYTHONDONTWRITEBYTECODE'}
    env.update({'PYTHONHASHSEED': '0', 'PYTHONNOUSERSITE': '1', MARK: '1'})
    try:
        os.rmdir(bpy.app.tempdir)                       # the first process does not come to its own end
    except OSError:
        pass
    sys.stdout.flush()
    sys.stderr.flush()
    os.execve(bpy.app.binary_path, argv[:1] + ['--python-use-system-env'] + argv[1:], env)
