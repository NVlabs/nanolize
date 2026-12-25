# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The quality check finds planted defects of every kind it names, stays silent on clean takes (a calm one, a
busy one, a slow change of light), keeps its three uses and its output contract, and never fails a run.

    python kits_qc.py TREE        exit 0 = pass
Everything is made here: small frames from numpy, files through ffmpeg; nothing outside a temporary folder is read."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit' / 'qc'))
import qc  # noqa: E402
import qc_media as media  # noqa: E402

W, H, FPS = 384, 216, 24
ff = media.ffmpeg()
tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
rng = np.random.default_rng(7)


def field(seed, w=W + 400, h=H + 200):
    """A picture with soft tones and hard-edged shapes, larger than a frame so that a camera can travel on it."""
    r = np.random.default_rng(seed)
    coarse = r.uniform(40, 170, (h // 40 + 2, w // 40 + 2, 3))
    img = np.kron(coarse, np.ones((40, 40, 1)))[:h, :w]
    for _ in range(3):                                   # soften the blocks into tones
        img = (img + np.roll(img, 9, 0) + np.roll(img, -9, 0) + np.roll(img, 9, 1) + np.roll(img, -9, 1)) / 5.0
    for _ in range(60):
        x, y, a, b = r.integers(0, w - 30), r.integers(0, h - 30), r.integers(6, 30), r.integers(6, 30)
        img[y:y + b, x:x + a] += r.uniform(-45, 45, 3)
    return np.clip(img, 5, 250)


def take(seed, n, pan=0.0, noise=1.5, ramp=0.0):
    """N frames: a camera on a picture (PAN pixels a frame), a small thing crossing it, grain, a slow change of light."""
    base = field(seed)
    out = []
    for t in range(n):
        ox, oy = int(round(pan * t)), int(round(pan * t * 0.4))
        f = base[60 + oy:60 + oy + H, 100 + ox:100 + ox + W].copy()
        f[150:162, 20 + 4 * t:32 + 4 * t] = (210, 190, 60)        # the thing that moves
        f *= 1.0 + ramp * t
        f += rng.normal(0, noise, f.shape)
        out.append(np.clip(np.rint(f), 0, 255).astype(np.uint8))
    return out


def blur(img, k=7):
    a = img.astype(np.float32)
    for ax in (0, 1):
        a = sum(np.roll(a, s, ax) for s in range(-(k // 2), k // 2 + 1)) / k
    return np.clip(np.rint(a), 0, 255).astype(np.uint8)


def write_pngs(frames, folder, first):
    folder.mkdir(parents=True, exist_ok=True)
    raw = b''.join(f.tobytes() for f in frames)
    subprocess.run([ff, '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', '25', '-i', 'pipe:0',
                    '-start_number', str(first), str(folder / '%04d.png')], input=raw, check=True)


def run_qc(*argv):
    p = subprocess.run([sys.executable, str(tree / 'kit' / 'qc' / 'qc.py')] + [str(a) for a in argv], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def load(out):
    d = json.loads((Path(out) / 'qc.json').read_text())
    assert d['advice_only'] is True and d['thresholds'] == {**qc.DEFAULTS, **{k: d['thresholds'][k] for k in d['thresholds']}}
    assert set(d['thresholds']) == set(qc.DEFAULTS), 'every threshold is reported'
    assert (Path(out) / 'qc.md').is_file() and (Path(out) / 'sheet.jpg').stat().st_size > 2000, 'report and sheet are written'
    print('--', Path(out).name, d['picture']['shots_from'], d['picture']['frames'], 'frames')
    for f in d['findings']:
        print('  ', f['id'], f['severity'], f['kind'], f.get('shot'), f.get('shot_frames'), f.get('frames'), f.get('time'), f.get('where'), f.get('measure'))
    return d


def kinds(d, shot=None, review=True):
    return sorted((f['kind'], tuple(f.get('shot_frames', ()))) for f in d['findings']
                  if (shot is None or f.get('shot') == shot) and (f['severity'] == 'review') == review and f['kind'] != 'missing_frame')


# ---------------------------------------------------------------- a scene: six takes on a farm
N = 60
calm = take(1, N)
busy = take(2, N, pan=3.0, noise=5.0)
light = take(3, N, ramp=0.004)

s4 = take(4, N)                                           # black, repeat, soft
s4[19][:] = 0
s4[30] = s4[29].copy()
s4[44] = blur(s4[44])
s5 = take(5, N)                                           # a local flash, a dip of the whole picture, a step that stays
s5[14][40:80, 200:260] = np.clip(s5[14][40:80, 200:260].astype(int) + 14, 0, 255)
s5[27] = np.clip(s5[27].astype(int) - 7, 0, 255).astype(np.uint8)
for t in range(40, N):
    s5[t][100:150, 60:130] = np.clip(s5[t][100:150, 60:130].astype(int) + 9, 0, 255)
s6 = take(6, N)                                           # a small place that changes gain every 6 frames
for t in range(N):
    if (t // 6) % 2:
        s6[t][30:62, 300:340] = np.clip(s6[t][30:62, 300:340].astype(int) + 3, 0, 255)

run = root / 'run'
groups = [('S1', calm), ('S2', busy), ('S3', light), ('S4', s4), ('S5', s5), ('S6', s6)]
for gi, (sid, frames) in enumerate(groups):
    write_pngs(frames, run / 'farm' / 'out', (gi + 1) * 1000 + 1)
(run / 'farm' / 'plan.json').write_text(json.dumps(dict(groups=[dict(sid=s, frames=N) for s, _ in groups])))
(run / 'hand').mkdir()
(run / 'hand' / 'contracts.json').write_text(json.dumps(dict(fps=FPS, resolution=[W, H], shots=[dict(id=s, frames=N) for s, _ in groups])))
os.rename(run / 'farm' / 'out' / '3033.png', root / 'taken-3033.png')          # one frame the farm never wrote

rc, text = run_qc('scene', run, root / 'q-scene', '--jobs', '2', '--features', root / 'scene.npz')
assert rc == 0, text
d = load(root / 'q-scene')
assert d['picture']['frames'] == 6 * N - 1 and d['picture']['shots_from'] == 'farm plan'
for clean in ('S1', 'S2', 'S3', 'S3#2'):
    assert kinds(d, clean) == [], 'a clean take is not reported: %s %s' % (clean, kinds(d, clean))
assert [f for f in d['findings'] if f['kind'] == 'missing_frame' and f['measure']['file'] == '3033.png'], 'the missing frame is named'
assert kinds(d, 'S4') == [('black_frame', (20, 20)), ('repeated_frame', (31, 31)), ('soft_frame', (45, 45))], kinds(d, 'S4')
k5 = kinds(d, 'S5')
assert k5 == [('flash', (15, 15)), ('flash', (28, 28)), ('step', (40, 41))], k5
flash = next(f for f in d['findings'] if f.get('shot') == 'S5' and f['shot_frames'] == [15, 15])
l, t, r, b = flash['where']
assert l <= 210 / W and r >= 250 / W and t <= 50 / H and b >= 70 / H and (r - l) < 0.4, 'the place of the flash is given: %s' % flash['where']
assert flash['measure']['codes'] > 8 and flash['frames'] == [4 * N - 1 + 15, 4 * N - 1 + 15] and flash['files'][0] == '5015.png'
dip = next(f for f in d['findings'] if f.get('shot') == 'S5' and f['shot_frames'] == [28, 28])
assert dip['measure']['whole_picture_codes'] < -5
k6 = kinds(d, 'S6')
assert [k for k, _ in k6] == ['periodic_step'], k6
per = next(f for f in d['findings'] if f['kind'] == 'periodic_step')
assert per['measure']['period'] == 6 and per['measure']['events'] >= 6 and per['where'][0] >= 0.6, per
assert all('why' in f and 'advice' in f and f['id'].startswith('Q') for f in d['findings'])

# the same measures, other thresholds: nothing is decoded again, and a threshold moves a finding
before = (root / 'scene.npz').stat().st_mtime_ns
rc, text = run_qc('scene', run, root / 'q-scene2', '--features', root / 'scene.npz', '--set', 'pop_codes=40', '--set', 'flash_codes=40', '--no-sheet')
assert rc == 0, text
d2 = json.loads((root / 'q-scene2' / 'qc.json').read_text())
assert (root / 'scene.npz').stat().st_mtime_ns == before and d2['thresholds']['pop_codes'] == 40.0
assert not [f for f in d2['findings'] if f['kind'] == 'flash'] and [f for f in d2['findings'] if f['kind'] == 'step'], 'thresholds are configurable'
assert not (root / 'q-scene2' / 'sheet.jpg').exists() and d2['sheets'] == []
rc, text = run_qc('scene', run, root / 'q-bad', '--set', 'no_such_threshold=1')
assert rc != 0 and 'unknown threshold' in text

# ---------------------------------------------------------------- one take: a folder of frames, a candidate's short run
short = root / 'cand'
write_pngs(calm[:12], short, 1)
rc, text = run_qc('shot', short, root / 'q-shot', '--name', 'cand')
assert rc == 0, text
d = load(root / 'q-shot')
assert d['picture']['frames'] == 12 and kinds(d) == [] and d['picture']['shots_from'] == 'one take'
bad = root / 'cand2'
frames = [f.copy() for f in calm[:12]]
frames[6][:] = 0
write_pngs(frames, bad, 1)
(bad / '0010.png').write_bytes((bad / '0010.png').read_bytes()[:900])           # a file cut short
rc, text = run_qc('shot', bad, root / 'q-shot2')
assert rc == 0, 'findings never fail the run: %s' % text
d = load(root / 'q-shot2')
got = kinds(d)
assert ('black_frame', (7, 7)) in got and any(k == 'unreadable_frame' for k, _ in got), got

# ---------------------------------------------------------------- a film: sequence of links, edit list, master, sound
film = root / 'film'
(film / 'seq').mkdir(parents=True)
order = [(1, range(1, N + 1)), (2, range(1, N + 1)), (4, range(1, N + 1))]        # calm, busy, the take with defects
n = 0
for g, rng_f in order:
    for f in rng_f:
        n += 1
        os.symlink(run / 'farm' / 'out' / ('%04d.png' % (g * 1000 + f)), film / 'seq' / ('%06d.png' % n))
(film / 'edl.json').write_text(json.dumps(dict(frames=n, clips=[dict(clip='A.S1', scene='run', frames=N), dict(clip='A.S2', scene='run', frames=N),
                                                              dict(clip='A.S4', scene='run', frames=N)])))
rate = 48000
sound = rng.normal(0, 0.02, (int(rate * n / FPS), 2)).astype(np.float32)
sound[int(1.0 * rate):int(1.12 * rate)] = 0.0                                    # a drop-out of 120 ms
cut_s = 2 * N / FPS
sound[int(cut_s * rate):] *= 10.0                                                # +20 dB from the second cut on
sound = sound[:len(sound) - rate // 2]                                           # and half a second too short
files = sorted((film / 'seq').iterdir())
swap = list(files)
swap[70], swap[71] = swap[71], swap[70]                                          # two frames of the busy take change places
swap[100] = files[170]                                                           # and one frame comes from another shot
(root / 'a.f32').write_bytes(sound.tobytes())
enc = subprocess.Popen([ff, '-nostdin', '-v', 'error', '-y', '-f', 'png_pipe', '-framerate', str(FPS), '-i', 'pipe:0',
                        '-f', 'f32le', '-ar', str(rate), '-ac', '2', '-i', str(root / 'a.f32'),
                        '-vf', 'fade=t=in:st=0:d=0.3,fade=t=out:st=%.3f:d=0.4' % (n / FPS - 0.4), '-c:v', 'libx264', '-crf', '12', '-pix_fmt', 'yuv420p',
                        '-c:a', 'pcm_s16le', str(film / 'film_4k.mov')], stdin=subprocess.PIPE)
for f in swap:
    enc.stdin.write(f.read_bytes())
enc.stdin.close()
assert enc.wait() == 0, 'test master could not be encoded'

rc, text = run_qc('film', film, root / 'q-film', '--jobs', '2')
assert rc == 0, text
d = load(root / 'q-film')
assert d['picture']['shots_from'] == 'edit list' and [s['id'] for s in d['picture']['shots']] == ['A.S1', 'A.S2', 'A.S4']
assert kinds(d, 'A.S1') == [] and kinds(d, 'A.S2') == [], 'clean takes stay clean in a film'
assert kinds(d, 'A.S4') == [('black_frame', (20, 20)), ('repeated_frame', (31, 31)), ('soft_frame', (45, 45))], kinds(d, 'A.S4')
m = d['masters'][0]
assert m['file'] == 'film_4k.mov' and m['size'] == [W, H] and m['frames'] == n and m['against_frames']['compared'] == n
assert m['against_frames']['fade_in_frames'] >= 3 and m['against_frames']['fade_out_frames'] >= 3, m['against_frames']
assert m['sound']['rate'] == rate and m['sound']['channels'] == 2
mk = sorted((f['kind'], tuple(f.get('frames', ()))) for f in d['findings'] if f['kind'].startswith('master_'))
assert ('master_untagged', ()) in mk, mk
assert [k for k in mk if k[0] == 'master_frame_slip'] == [('master_frame_slip', (71, 72))], mk
assert [k for k in mk if k[0] == 'master_frame_differs'] == [('master_frame_differs', (101, 101))], mk
sk = [f for f in d['findings'] if f['kind'].startswith('sound_')]
gap = [f for f in sk if f['kind'] == 'sound_gap']
assert len(gap) == 1 and abs(gap[0]['time'][0] - 1.0) < 0.03 and 90 <= gap[0]['measure']['ms'] <= 130, gap
jump = [f for f in sk if f['kind'] == 'sound_jump']
assert len(jump) == 1 and jump[0]['at_cut'] and abs(jump[0]['time'][0] - cut_s) < 0.05 and 17 < jump[0]['measure']['db'] < 23, jump
length = [f for f in sk if f['kind'] == 'sound_length']
assert len(length) == 1 and abs(length[0]['measure']['differ_frames'] + FPS / 2) < 0.6, length
assert len(sk) == 3, [f['kind'] for f in sk]
assert any(f.get('sheet_row') for f in d['findings'] if f['kind'] == 'sound_gap') and any(f.get('sheet_row') for f in d['findings'] if f['kind'] == 'black_frame')

# without an edit list the shots come from where the frames link to; a tagged master is read as tagged
os.rename(film / 'edl.json', root / 'edl.json')
os.rename(film / 'film_4k.mov', root / 'old.mov')
sub = subprocess.run([ff, '-nostdin', '-v', 'error', '-y', '-framerate', str(FPS), '-i', str(film / 'seq' / '%06d.png'),
                      '-vf', 'scale=out_color_matrix=bt709:out_range=tv,setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv',
                      '-c:v', 'libx264', '-crf', '12', '-pix_fmt', 'yuv420p', str(film / 'film_1080.mp4')])
assert sub.returncode == 0
rc, text = run_qc('film', film, root / 'q-film2')
assert rc == 0, text
d = load(root / 'q-film2')
assert d['picture']['shots_from'] == 'frame links' and [s['frames'] for s in d['picture']['shots']] == [N, N, N], d['picture']['shots']
m = d['masters'][0]
assert m['colour']['matrix'] == 'bt709' and m['colour']['primaries'] == 'bt709' and m['colour']['transfer'] == 'bt709', m['colour']
got = sorted(f['kind'] for f in d['findings'] if f['kind'].startswith(('master_', 'sound_')))
assert got == ['sound_missing'], got

# a film file alone: cuts are found from the picture, and the takes are judged as before. These test frames are
# so small that a tile is one block of the codec, whose steps from frame type to frame type are larger than in
# any real master; the two floors of visibility are raised for this file, which is what --set is for
rc, text = run_qc('shot', film / 'film_1080.mp4', root / 'q-file', '--cuts', 'auto', '--set', 'pop_codes=5', '--set', 'period_codes=5')
assert rc == 0, text
d = load(root / 'q-file')
print([(s['id'], s['first'], s['frames']) for s in d['picture']['shots']])
assert d['picture']['shots_from'] == 'cuts found in the picture' and [s['frames'] for s in d['picture']['shots']] == [N, N, N], d['picture']['shots']
got = [(f['kind'], tuple(f['frames'])) for f in d['findings'] if f['severity'] == 'review']
assert ('black_frame', (2 * N + 20, 2 * N + 20)) in got and ('soft_frame', (2 * N + 45, 2 * N + 45)) in got, got
assert not [g for g in got if g[1][0] <= 2 * N], 'no finding in the clean takes of the encoded film: %s' % got
print('kits_qc: all checks passed')
