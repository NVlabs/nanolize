# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Both shots survive the set preview. Run the scheduler's paired preview and audit command on each saved file."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *
import camkind
import timejudge

s = module()
shots = scene(s, two=True)
s.CFG.update(time_preview_min=1, film_look=dict(exposure=.5))
s.KITX = kit()
for on in (True, False):
    with camkind.build(kit(), on) as p:
        assert b'--keep-blends' not in p.read_bytes()
        assert (b'camlike.from_contract' in p.read_bytes()) == on
with s.build_files() as files:
    base, = [p for p, name in files if name == 'out/build.py']
    assert b'--keep-blends' in base.read_bytes()
    shutil.copyfile(base, s.SET / 'build.py')
blend(s.SET / 'build.py', '--preview', '--samples', 1, '--children', 1, '--width', 128, '--strips', s.TIME.keep().strip())
for shot in shots:
    sid = shot['id']
    b = s.SET / ('scene_%s.blend' % sid.lower())
    assert b.is_file()
    e = dict(name='test_' + sid, frames=shot['frames'], blend=b, provisional=True)
    d = s.TIME.begin(sid, e)
    out = execute(d)
    record(d, kind='cmd', qc_files=lib.release.folder(out))
    r = timejudge.admitted(d, lambda folder: timejudge.inspect(folder, sid, e))
    assert r and r['coverage']['observed'] == 5 and r['coverage']['expected'] == shot['frames']
    assert r['preview']['look_id'] and len(r['preview']['pair']) == 5
    p = lib.read_json(out / 'time/preview.json')
    assert p['provisional'] and set(p['exposure'].values()) == {.5}
    print(sid, p['pair'], 'of', p['length'])
print('provisional delivery strips passed')
