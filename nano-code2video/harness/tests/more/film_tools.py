# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The two tools that work on a film outside the pool, run as programs: cut it again with the driver's own code
(tools/recut.py), then put music on the finished cut without encoding the picture again (tools/addmusic.py)."""
import tempfile

from _film import *

f, show, sc = film_run([[48, 36], [36, 48]], cfg=dict(tempo=120, music_seconds=20, editor=True))
assert f.stage_music()['ok']
out = Path(tempfile.mkdtemp())                       # outside the pool
part = lambda c, a, b: dict(clip=c, **{'from': a, 'to': b})
write(out / 'my_edit.json', dict(clips=[part('A.S1', 1, 48), part('B.S1', 1, 36), part('A.S2', 1, 36), part('B.S2', 1, 48)]))
true = clicks(out / 'song.wav', 126.0, 20.0)
py = sys.executable


def tool(*args, ok=True):
    p = subprocess.run([py, *map(str, args)], capture_output=True, text=True, timeout=600)
    assert (p.returncode == 0) == ok, p.stdout[-1500:] + p.stderr[-1500:]
    return p.stdout + p.stderr

# the pool is only read: a target inside it is refused
assert 'outside the pool' in tool(tree / 'tools' / 'recut.py', root, 'run', root / 'recut', '--ffmpeg', ff, ok=False)
# cut again in the showrunner's order, then with an edit and the music that arrived late
text = tool(tree / 'tools' / 'recut.py', root, 'run', out / 'order', '--only', '4k', '--ffmpeg', ff, '--no-qc')
rec = json.loads((out / 'order' / 'cut.json').read_text())
assert (out / 'order' / 'done.flag').exists() and rec['cut_by'] == 'order' and rec['frames'] == 168 and rec['files']['film_4k.mp4']['rc'] == 0, text
text = tool(tree / 'tools' / 'recut.py', root, 'run', out / 'cut', '--edit', out / 'my_edit.json', '--music', out / 'song.wav', '--only', '4k', '--ffmpeg', ff, '--no-qc')
rec = json.loads((out / 'cut' / 'cut.json').read_text())
assert rec['cut_by'] == 'editor' and rec['conform']['done'] and rec['frames'] < 168 and rec['sound']['music'], text
assert rec['files']['film_4k.mp4']['check']['pairs'] == rec['frames'] * 2000 and (out / 'cut' / 'mix.wav').exists()
assert not (run / 'film').exists() and not (run / 'stage' / '3-cut.json').exists()      # nothing was written into the pool
text = tool(tree / 'tools' / 'recut.py', root, 'run', out / 'plain', '--music', out / 'song.wav', '--no-conform', '--only', '4k', '--ffmpeg', ff, '--no-qc')
assert json.loads((out / 'plain' / 'cut.json').read_text())['frames'] == 168
write(out / 'bad_edit.json', dict(clips=[dict(clip='Z.S9')]))
assert 'not a valid cut' in tool(tree / 'tools' / 'recut.py', root, 'run', out / 'bad', '--edit', out / 'bad_edit.json', '--ffmpeg', ff, ok=False)

# music on the finished cut in order: the picture stream is copied, the sound is the picture's length to the sample
text = tool(tree / 'tools' / 'addmusic.py', out / 'song.wav', out / 'music', 'order=' + str(out / 'order'), '--only', '4k', '--tempo', 120, '--ffmpeg', ff)
rep = json.loads((out / 'music' / 'report.json').read_text())
assert (out / 'music' / 'done.flag').exists() and rep['films']['order']['cuts'] == 3 and rep['films']['order']['mix']['ambience_db'] == -14.0, text
assert abs(rep['music']['tempo'] - 126) < 1.5 and rep['films']['order']['4k']['check']['pairs'] == 336000 and rep['films']['order']['4k']['check']['problems'] == []
chk = master.check(ff, out / 'music' / 'order_4k_music.mp4', 168, size=[256, 144], source_peak=1.0)
assert chk['ok'], chk
v = lambda p: subprocess.run([ff, '-v', 'error', '-i', str(p), '-map', '0:v:0', '-c', 'copy', '-f', 'md5', '-'], capture_output=True, text=True).stdout
assert v(out / 'music' / 'order_4k_music.mp4') == v(out / 'order' / 'film_4k.mp4') != ''
assert (out / 'music' / 'music' / 'BEATS.md').exists() and not any(p.name == 'song.wav' for p in (out / 'music').rglob('*'))     # the music is read where it lies
text = tool(tree / 'tools' / 'addmusic.py', out / 'song.wav', out / 'only_report', 'order=' + str(out / 'order'), '--analyse', '--ffmpeg', ff)
assert (out / 'only_report' / 'report.json').exists() and not list((out / 'only_report').glob('*.mp4'))
print('ok')
