# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Files shared by the schedulers, tools and workers. Standard library only.

Keep the readers' different error policies. The versions ending in _p also
keep the keyword p= of the programs that use it. The writers differ in the
name of the temporary file, creation of the folder and the bytes written.
write_json takes these differences as arguments. Each caller passes its own.
"""
import hashlib
import json
import os
from pathlib import Path


# Any exception gives the default, including a bad path argument.
def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return default


def read_json_p(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return default


# Only file and decoding errors give the default.
def read_json_io(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default


def read_json_io_p(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


def read_json_none(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


# A file that holds something other than a JSON object is no record.
def read_json_dict(path):
    try:
        v = json.loads(Path(path).read_text())
        return v if isinstance(v, dict) else None
    except (OSError, ValueError):
        return None


def is_json_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float('inf')


# Whole or not at all. tmp names the temporary file from the file's name and the process id, mkdir makes the
# folder first, end is written after the JSON text, and the other arguments go to json.dumps.
def write_json(path, obj, tmp='.%s.%d.tmp', mkdir=True, end='', **how):
    path = Path(path)
    if mkdir:
        path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(tmp % (path.name, os.getpid()))
    part.write_text(json.dumps(obj, **how) + end)
    os.replace(part, path)


def write_json_sorted(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name('.' + path.name + '.tmp')
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True))
    tmp.replace(path)


def write_json_line(path, obj):
    tmp = Path(str(path) + '.tmp%d' % os.getpid())
    tmp.write_text(json.dumps(obj, indent=1) + '\n')
    os.replace(tmp, path)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
