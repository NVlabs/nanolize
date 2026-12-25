# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film without a beat grid may grow by `revise_grow` too: seconds, as the settings and the director's text say.

The cut of such a film counts frames, and took the number of seconds for a number of frames: a film that was allowed two
seconds grew by two frames, and what the new length of one shot added came off shots that nobody had named. A film
without music here, one shot of which gets two seconds longer: every other part plays whole."""
import re

from _revfilm import *

cut = delivered_film()                               # A.S1 96, A.S2 48, B.S1 96, B.S2 96, C.S1 48, C.S2 96
shutil.rmtree(FILM / 'music')
(FILM / 'stage/0-music.json').unlink()
write(FILM / 'config.json', {k: v for k, v in lib.read_json(FILM / 'config.json').items() if k not in ('tempo', 'music_seconds')})
note = dict(note='The clay comes up too quickly: stay on the hands until the wall of the pot stands.', kind='longer', stage='motion', frames=144)
f, asked = revision(cfg=dict(cut_judges=0, revise_grow=2), plan=dict(scenes=[dict(scene='B', notes=dict(S1=note))], keep='The light.'))
f.KIT = root / 'no_kit'
f.REV.adopt()
show = f.REV.show()
assert 'beyond the 2 seconds the film may grow' in re.sub(r'\s+', ' ', asked[0]['text']), 'the director is not told by how much the film may grow'
write(run / 'stage/1-show.json', show)
sc, reg = run_scenes(f, show, revised={'rB': ['S1']}, frames={'rB': {'S1': 144}})
assert not isinstance(sc, Exception) and f.REV.grid() is None, sc
flat = lambda edl: [(p['clip'], p['from'], p['to']) for p in edl]
whole = [(c, a, 144 if c == 'B.S1' else b) for c, a, b in flat(cut)]
got = f.REV.edit(show, sc)
assert flat(got['edl']) == whole, 'the film may grow by two seconds, and parts nobody named are shorter: %s' % [x for x in flat(got['edl']) if x not in whole]
assert got['revision']['frames'] == 528 and not got['revision']['trims'], got['revision']
print('a film without a beat grid grows by seconds: OK')
