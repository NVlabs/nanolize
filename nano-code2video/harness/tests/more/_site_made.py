# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A site file of made-up values for the tests of the site settings (site_isolation.py, site_missing.py).

made(folder) gives the content: every path lies below `folder`, every name says that it is made up, and no value
is one of a real cluster (aliases: the optional `box.aliases`, left out unless given). write(folder) writes it as
folder/site.json, makes the files and folders a shell program looks for (a stand-in bwrap that prints its arguments, an ffmpeg, a claude binary, the Blender folder, the hidden
filesystem root) and gives (path of the file, content). strings(site) gives every string value of a site file's
content, for a test that says "none of these appears"."""
import json
import os
import sys
from pathlib import Path


def made(folder, kinds, aliases=None):
    b = Path(folder)
    req = {}
    for i, k in enumerate(kinds):
        gpus = int(''.join(c for c in k if c.isdigit()) or 0)
        req[k] = dict(request=('-p madeq-%s,madeq-any --gres=gpu:%d -c %d --mem=%dG' % (k, gpus, 3 * gpus, 7 * gpus)) if gpus
                      else '-p madeq-a,madeq-b -c 3 --mem=5G', minutes=11 + i)
    site = dict(
        slurm=dict(account='made-account', cpu_partitions='madeq-a,madeq-b', clock=str(b / 'made-clock' / 'last_request'),
                   job_logs=str(b / 'made-joblogs'), kinds=req),
        blender=dict(dir=str(b / 'made-blender'), gpu_cache=str(b / 'made-gpu-cache')),
        tools=dict(ffmpeg=str(b / 'made-tools' / 'ffmpeg'), codex_package=str(b / 'made-codex'), bwrap=str(b / 'made-tools' / 'bwrap'),
                   claude=str(b / 'made-tools' / 'claude'), notes=''),
        logins=dict(codex=str(b / 'made-logins' / 'codex' / 'auth.json'), claude=str(b / 'made-logins' / 'claude' / '.credentials.json')),
        home=str(b / 'made-home'),
        box=dict(hide=[str(b / 'made-shared')]),
        models=dict(codex='made-codex-model', claude='made-claude-model'))
    if aliases is not None:                     # box.aliases is optional: earlier names of the session's home
        site['box']['aliases'] = list(aliases)
    return site


def write(folder, kinds, aliases=None):
    b = Path(folder)
    site = made(b, kinds, aliases)
    for d in ('made-blender', 'made-gpu-cache', 'made-codex/codex-resources', 'made-tools', 'made-logins/codex', 'made-logins/claude',
              'made-home', 'made-shared', 'made-joblogs', 'bin'):
        (b / d).mkdir(parents=True, exist_ok=True)
    (b / 'made-tools' / 'bwrap').write_text('#!/bin/sh\n# stand-in: the command line the box was given, one argument a line\nprintf \'%s\\n\' "$@"\n')
    (b / 'made-tools' / 'ffmpeg').write_text('#!/bin/sh\necho made-ffmpeg\n')
    (b / 'made-tools' / 'claude').write_text('#!/bin/sh\necho made-claude\n')
    (b / 'bin' / 'python3').write_text('#!/bin/sh\nexec "%s" "$@"\n' % sys.executable)      # the shell programs call `python3`
    for f in ('made-tools/bwrap', 'made-tools/ffmpeg', 'made-tools/claude', 'bin/python3'):
        os.chmod(b / f, 0o755)
    p = b / 'site.json'
    p.write_text(json.dumps(site, indent=1))
    return p, site


def strings(site):
    out = set()

    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if not str(k).startswith('_'):
                    walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, str) and v:
            out.add(v)

    walk(site)
    return out
