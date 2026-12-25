# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The author of a revised shot and its judges read the same note, and the author the guide of the film that is made now.

A delivered stand-in scene of a film is continued with a note whose condition stands at its end, behind more than 1500
characters. As it was, the judges' question broke off before it, and the author found the guide the scene was first
made by in the set. Checked on the prompts and folders of the sessions as they were handed out: every judge of the
revision has the whole note, and the author has this film's guide, with the delivered set's modules left alone."""
from _revise import *

base = root('revise_note')
old, new = base / 'then', base / 'now'
for d, text in ((old, 'No words are laid on the picture.\n'), (new, 'The client asks for the names of the steps on the picture. These words hold.\n\nNo words are laid on the picture.\n')):
    d.mkdir()
    (d / 'BIBLE.md').write_text(text)
    (d / 'shared.py').write_text('CLAY = (0.4, 0.2, 0.1)  # %s\n' % d.name)
files = lambda d: [str(d / 'BIBLE.md'), str(d / 'shared.py')]
src = delivered(base, config=dict(shared=files(old)))
assert (src / 'set/BIBLE.md').read_text() == (old / 'BIBLE.md').read_text(), 'the delivered set has no guide of its own: the test would see nothing'
note = 'The clay on the wheel is dry: wet it. ' + 'The slip gathers at the base and runs over the fingers. ' * 35 + 'If it cannot be wet everywhere, leave the rim as it was.'
assert len(note) > 1500
run = base / 'run'
rc, out = scene(run, continued(run, src, shared=files(new)), notes=dict(S1=note), votes={'*': ['after', 'tie']})
assert rc == 0 and (run / 'stop.flag').exists(), out[-3000:]
seats = [n for n in tasks(run) if re.fullmatch(r'rj[a-z]_S1_(f[123]|strip)_[01]', n)]
assert len(seats) == 8, tasks(run)
for n in seats:
    prompt = (run / 's' / n / 'PROMPT.md').read_text()
    assert note in prompt, '%s does not see the end of the note: %s' % (n, prompt[prompt.find('The note:'):][-700:])
work = run / 's' / 'S1rva'
assert (work / 'inputs/NOTE.md').read_text().strip() == note, (work / 'inputs/NOTE.md').read_text()[-300:]
assert (work / 'inputs/out/BIBLE.md').read_text() == (new / 'BIBLE.md').read_text(), (work / 'inputs/out/BIBLE.md').read_text()
assert (work / 'inputs/out/shared.py').read_text() == (old / 'shared.py').read_text(), 'the set would be built with another module than the delivered one'
print('one note for the author and the judges: OK')
