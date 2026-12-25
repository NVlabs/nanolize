#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""How the small fixtures in tests/data/films/ were made: the numbers of archived films that the film tests
replay (which scenes, which shots of how many frames, the editor's cut, the cut that was encoded, the beat grid).
No picture, no sound, no text of any film, and no name of any music file.

    python3 tests/data/collect.py RUNS_FOLDER OUT_FOLDER NAME=POOL/FILM[:REAL_BEATS.json] ...

Run by hand outside the test sandbox (the sandbox does not see the archive); the tests read only the JSON files."""
import json
import sys
from pathlib import Path


def rj(p, d=None):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return d


runs, out = Path(sys.argv[1]), Path(sys.argv[2])
for a in sys.argv[3:]:
    name, where = a.split('=', 1)
    where, _, real = where.partition(':')
    film = runs / where
    cfg, show = rj(film / 'config.json', {}), rj(film / 'stage' / '1-show.json', {})
    n = len(show.get('scenes') or []) or len(cfg['scene_runs'])
    scenes = []
    for run in cfg['scene_runs'][:n]:
        shots = (rj(film.parent / run / 'hand' / 'contracts.json', {}) or {}).get('shots') or []
        groups = (rj(film.parent / run / 'farm' / 'plan.json', {}) or {}).get('groups') or []
        scenes.append(dict(run=run, shots=[dict(id=s['id'], frames=s['frames']) for s in shots], groups=[dict(sid=g['sid'], frames=g['frames']) for g in groups]))
    grid = rj(film / 'music' / 'beats.json')
    keep = ('seconds', 'tempo_bpm', 'beats_per_bar', 'analysed', 'beats', 'bars')
    cut = rj(film / 'stage' / '3-cut.json', {}) or {}
    edl = rj(film / 'film' / 'edl.json') or dict(clips=cut.get('parts'), frames=cut.get('frames'))
    fx = dict(name=name, config={k: cfg[k] for k in ('free', 'seconds', 'editor', 'tempo', 'music_seconds') if k in cfg}, scene_runs=cfg['scene_runs'][:n],
              show=dict(scenes=[dict(seconds=s.get('seconds'), kind=s.get('kind')) for s in show.get('scenes') or []], music_to=show.get('music_to')),
              scenes=scenes, edit=(rj(film / 'edit' / 'edit.json') or {}).get('clips'),
              edl=dict(clips=[{k: p[k] for k in ('clip', 'from', 'to', 'frames') if k in p} for p in edl.get('clips') or []], frames=edl.get('frames'), by=edl.get('by')),
              beats=dict({k: grid[k] for k in keep if k in grid}, file=None) if grid else None, on_beat=cut.get('on_beat'))
    if real:
        fx['real_beats'] = dict({k: v for k, v in rj(real).items() if k in keep}, file='music')
    out.mkdir(parents=True, exist_ok=True)
    (out / (name + '.json')).write_text(json.dumps(fx, separators=(',', ':')))
    print(name, len(scenes), 'scenes,', sum(len(s['shots']) for s in scenes), 'shots,', len(fx['edit'] or []), 'entries in the edit,',
          len(fx['edl']['clips']), 'parts,', (out / (name + '.json')).stat().st_size, 'bytes')
