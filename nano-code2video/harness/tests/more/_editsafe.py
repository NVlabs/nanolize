# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Shared by the editsafe tests: a small film (_film.py) that runs through film.main() with a stand-in editor, and
the spare pictures of a shot taken out of a farm and put back. Not a test itself."""
from _film import *  # noqa: F401,F403

part = lambda c, a, b: dict(clip=c, **{'from': a, 'to': b})


def stand_in(f, answers, seen):
    """Every session of the film is a stand-in: editor session k writes answers[k] (the last one again after that).
    seen: gets one entry per session. The scenes are registered in the pool, so film.main() finds them ended."""
    def session(name, text, role, files=(), **kw):
        d = run / 's' / name
        out = d / 'work' / 'out'
        out.mkdir(parents=True)                     # a session that is still there under this name is an error, as for the real one
        seen.append(dict(name=name, role=role, text=text, files=[rel for _, rel in files]))
        write(out / 'edit.json', answers[min(len(seen), len(answers)) - 1])
        return d
    f.new_session = session
    f.submit = lambda *a, **k: None
    f.wait = lambda names: {n: dict(rc=0) for n in names}
    f.code_task = lambda name, *a, **k: run / 's' / name
    f.evidence.admit = lambda d, *a: True
    f.judge = lambda *a, **k: None
    f.judged = lambda rows, **k: {r[0]: None for r in rows}
    f.KIT = root / 'no_kit'
    lib.init = lambda *a: None
    (root / 'runs.txt').write_text(''.join(str(root / n) + '\n' for n in f.CFG['scene_runs']))


def spare_ids(j, n, h):
    """The picture numbers of the spare frames of shot j (from 0) of n frames: h before frame 1 and h after the last."""
    return [(j + 1) * 1000 + x for k in range(1, h + 1) for x in (1 - k, n + k)]


def take(d, ids):
    """Take pictures with their receipts out of the farm of scene run d. Returns what put() puts back."""
    got = {}
    for fid in ids:
        for ext in ('.png', '.json'):
            p = d / 'farm' / 'out' / ('%04d%s' % (fid, ext))
            got[p] = p.read_bytes()
            p.unlink()
    return got


def put(got):
    for p, b in got.items():
        p.write_bytes(b)


def reason():
    return (lib.read_json(run / 'blocked.json') or {}).get('reason')
