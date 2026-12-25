# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The picture against the data on a rendered scene: does the check tell a picture that the data moves from one that
something else shakes (kit/proofs.py frames_check, kit/prooftrack.py; Blender on the CPU, no GPU).

    python proof_picture.py TREE        exit 0 = pass

The scene (tests/more/_proof_scene.py): a camera on a mount that stands on two springs, a weight on an arm, a floor
strewn with boxes. A program integrates mount and arm; the saved shot S2 has them keyed from the program's data, on
the scene's clock (24 frames of S1 come before it).

  the plain file    no rendered frames exist, so a burst of 40 frames is rendered where the channels move most; the
                    regions of the frame follow the data (correlation 0.8 or more, lag under a fifth of a frame,
                    size of the motion within a tenth), the contract's target among them; none is "moved by
                    something else"
  the shaken file   the same data and the same keys, and the camera turns a little at random at every frame, keyed
                    by hand: no region follows the data, most are "moved by something else", the verdict is False
  one channel only  --channel cam on the command line: the other channel is held and named as held
  a sampled reel    a lock that has only every 4th frame is not measured: the error says why
  a whole reel      a lock whose reel holds every frame (JPEG files) is measured on it, with no burst
Nothing here is about any film."""
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
sys.path.insert(0, str(tree / 'tests' / 'more'))
import _proof_scene as ps  # noqa: E402
import proofs  # noqa: E402
import telemetry  # noqa: E402

exe = proofs.find_blender()
assert exe, 'no blender on this node'
tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)


def check(kind):
    t0 = time.time()
    out = ps.build(exe, sys.executable, root / kind, 'S2', shake=dict(shaken=True, trembling=0.0005).get(kind, False), pane=kind == 'pane')
    res = proofs.frames_check(out, 'S2', out=root / kind / 'check', burst=40, burst_width=320, burst_samples=4, keep=False)
    print('%s: built and checked in %.0f s' % (kind, time.time() - t0))
    print(res['says'])
    return out, res


# ---------------------------------------------------------------- the data moves the picture
out, res = check('plain')
rows = res['rows']
verdicts = [r['verdict'] for r in rows]
assert res['ok'] is True and res['pairs'] == 39 and len(rows) == 13, (res['ok'], res.get('pairs'), verdicts)
assert verdicts.count('goes with the data') >= 8 and 'moved by something else' not in verdicts and 'does not follow' not in verdicts, verdicts
for r in rows:
    if r['verdict'] == 'goes with the data':
        assert r['corr'] >= 0.8 and abs(r['lag_frames']) < 0.2 and abs(r['scale'] - 1) < 0.1, r['region']
target = [r for r in rows if r['what'].startswith('target BOB')]
assert len(target) == 1 and target[0]['verdict'] == 'goes with the data' and target[0]['corr'] > 0.95 and 'BOB' in target[0]['things'], target
assert res['track']['channels']['applied'] == ['cam', 'swing'] and res['track']['channels']['free'] == ['load'] and res['track']['frames_before'] == 24
assert 'a burst' in res['says'] or 'burst rendered' in res['says'], res['says']
track = json.loads((root / 'plain' / 'check' / 'track.json').read_text())
assert track['burst']['size'] == [320, 180] and len(track['burst']['frames']) == 40 and track['held'] >= 2 and track['data']['t0'] == -0.1
first = telemetry.read_png(Path(track['burst']['dir']) / ('%04d.png' % track['burst']['frames'][0]))
assert first.shape == (180, 320, 3) and first.std() > 20                                  # a picture with something in it
rep = proofs.report(root / 'plain' / 'check', [res], title='picture')
md = (root / 'plain' / 'check' / 'PROOF.md').read_text()
assert rep['ok'] is True and 'goes with the data' in md and any(f.endswith('.png') for f in rep['files'])
print('plain: %d of %d regions follow the data (correlation %.3f to %.3f); the target %.4f, lag %.3f frames, scale %.3f' % (
    verdicts.count('goes with the data'), len(rows), min(r['corr'] for r in rows if r['ok']), max(r['corr'] for r in rows if r['ok']),
    target[0]['corr'], target[0]['lag_frames'], target[0]['scale']))

# ---------------------------------------------------------------- the same rendered frames against a prediction that is not theirs
pics = {int(f): str(Path(track['burst']['dir']) / ('%04d.png' % f)) for f in track['burst']['frames']}


def smaller(tr, g):
    """The prediction with every path 1 / g times as large about its own middle: the picture then moves g times as far as predicted."""
    out = json.loads(json.dumps(tr))
    for reg in out['regions']:
        for key in ('data', 'file'):
            pts = [q for q in reg[key] if q is not None]
            if pts:
                cx, cy = sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)
                reg[key] = [None if q is None else [cx + (q[0] - cx) / g, cy + (q[1] - cy) / g] for q in reg[key]]
    return out


r12 = proofs.picture(pics, smaller(track, 1.2), keep=False)
v12 = [r['verdict'] for r in r12['rows']]
assert r12['ok'] is False and 'goes with the data' not in v12 and v12.count("the data's motion at another size") >= 6, [(r['verdict'], r['corr'], r['gain']) for r in r12['rows']]
sizes = [r['gain'] for r in r12['rows'] if r['verdict'].endswith('size')]
assert all(1.1 < g < 1.32 for g in sizes), sizes
print('the rendered motion 1.2 times the predicted: %d of %d regions "at another size" (%.3f to %.3f times), none follows' % (len(sizes), len(v12), min(sizes), max(sizes)))
off = {f: pics[f + 1] for f in sorted(pics)[:-1]}          # each rendered frame under the number of the one before
r1 = proofs.picture(off, track, keep=False)
v1 = [r['verdict'] for r in r1['rows']]
assert r1['ok'] is False and 'goes with the data' not in v1 and v1.count("the data's motion at another time") >= 6, [(r['verdict'], r['agreement'], r['lag_frames']) for r in r1['rows']]
lags = [r['lag_frames'] for r in r1['rows'] if r['verdict'].endswith('time')]
assert all(abs(abs(x) - 1) < 0.25 for x in lags), lags
print('the rendered frames one frame off: %d of %d regions "at another time" (%.2f to %.2f frames), none follows' % (len(lags), len(v1), min(lags), max(lags)))

# ---------------------------------------------------------------- something else moves it
out2, res2 = check('shaken')
verdicts2 = [r['verdict'] for r in res2['rows']]
assert res2['ok'] is False and 'goes with the data' not in verdicts2 and verdicts2.count('moved by something else') >= 8, verdicts2
assert all(r['corr_file'] >= 0.8 > r['corr'] for r in res2['rows'] if r['verdict'] == 'moved by something else')
assert 'moved by something else' in res2['says'] and res2['track']['channels']['applied'] == ['cam', 'swing']
print('shaken: %d of %d regions are moved by something else (correlation with the data %.2f to %.2f, with the file %.3f to %.3f)' % (
    verdicts2.count('moved by something else'), len(verdicts2), min(r['corr'] for r in res2['rows']), max(r['corr'] for r in res2['rows']),
    min(r['corr_file'] for r in res2['rows']), max(r['corr_file'] for r in res2['rows'])))

# ---------------------------------------------------------------- the camera by itself, the file against the data alone
# A tremble of a tenth of the data's motion, keyed by hand on the camera. A picture cannot tell that from its own error;
# the camera of the file against the camera the bound channels alone give is exact, and says it.
cam = res['camera']
assert cam['verdict'] == 'moved by the data alone' and cam['ok'] is None and cam['far']['left'] <= cam['far']['may'], cam
assert proofs.camera_result(cam, 'S2')['ok'] is True
assert res2['camera']['ok'] is False and res2['camera']['verdict'] == 'moved by something else', res2['camera']     # the large shake as well
out4, res4 = check('trembling')
cam4 = res4['camera']
assert cam4['ok'] is False and cam4['verdict'] == 'moved by something else' and cam4['far']['left'] > 3 * cam4['far']['may'], cam4
assert res4['ok'] is False and 'NOT THE DATA' in res4['says'], res4['says']
rep4 = proofs.report(root / 'trembling' / 'rep', [proofs.camera_result(cam4, 'S2'), res4], title='picture')
assert rep4['ok'] is False and rep4['failed'] == ['The camera against the data: S2', res4['title']], rep4
assert 'NOT THE DATA' in (root / 'trembling' / 'rep' / 'PROOF.md').read_text()
print('trembling (a tenth of the data\'s motion, keyed on the camera): the camera by itself has %s px a frame beside the data, %s px may be (%.1f times); '
      'the regions: %s' % (proofs.num(cam4['far']['left'], 3), proofs.num(cam4['far']['may'], 3), cam4['times'],
                           ', '.join('%d %s' % ([r['verdict'] for r in res4['rows']].count(v), v) for v in sorted({r['verdict'] for r in res4['rows']}))))

# ---------------------------------------------------------------- a pane before the lens
# The camera carries a clear pane 6 cm before its lens. Every ray of the tracker meets it first, and a point on it stands
# still in the frame: nothing would be predicted anywhere. The tracker looks through it and says so.
out5, res5 = check('pane')
verdicts5 = [r['verdict'] for r in res5['rows']]
assert res5['ok'] is True and verdicts5.count('goes with the data') >= 8 and 'nothing to compare' not in verdicts5, verdicts5
assert any('looked through and not at: PANE' in n for n in res5['track']['notes']), res5['track']['notes']
assert not any('PANE' in r['things'] for r in res5['rows'])
print('a pane before the lens: %d of %d regions go with the data; %s' % (verdicts5.count('goes with the data'), len(verdicts5), res5['track']['notes']))

# ---------------------------------------------------------------- the command line, one channel
p = subprocess.run([sys.executable, str(tree / 'kit' / 'proofs.py'), 'frames', str(out), '--shot', 'S2', '--channel', 'cam', '--out', str(root / 'cli'),
                    '--burst', '24'], capture_output=True, text=True, timeout=600)
assert p.returncode == 0 and (root / 'cli' / 'PROOF.md').is_file() and (root / 'cli' / 'proof.json').is_file(), (p.stdout + p.stderr)[-1500:]
got = json.loads((root / 'cli' / 'proof.json').read_text())['results'][0]
assert got['track']['channels']['applied'] == ['cam'] and got['track']['channels']['held'] == ['swing'] and 'held: swing' in got['says'], got['says']
assert got['pairs'] == 23 and '| region |' in p.stdout

# ---------------------------------------------------------------- a reel of every 4th frame is not measured
lock = root / 'reel' / 'out'
shutil.copytree(out, lock)
(lock / 'check' / 'reel').mkdir(parents=True)
frames = list(range(1, 49, 4)) + [48]
for f in frames:
    shutil.copyfile(Path(track['burst']['dir']) / ('%04d.png' % track['burst']['frames'][0]), lock / 'check' / 'reel' / ('f%04d.jpg' % f))
(lock / 'check' / 'reel.json').write_text(json.dumps(dict(every=4, frames=frames, size=[320, 180], samples=16)))
loc = proofs.locate(lock, 'S2')
assert not loc['pictures'] and 'every 4th frame' in loc['note'] and loc['frames_before'] == 24 and loc['frames'] == 48, loc
try:
    proofs.frames_check(lock, 'S2', out=root / 'reel' / 'check', burst=0, keep=False)
    raise AssertionError('a sampled reel was measured')
except ValueError as e:
    assert 'every 4th frame' in str(e), e

# ---------------------------------------------------------------- a reel that holds every frame is measured (JPEG files)
ff = telemetry.find_ffmpeg()
assert ff, 'no ffmpeg on this node'
lock1 = root / 'reel1' / 'out'
shutil.copytree(out, lock1)
(lock1 / 'check' / 'reel').mkdir(parents=True)
a, b = track['burst']['frames'][0], track['burst']['frames'][-1]
subprocess.run([ff, '-v', 'error', '-y', '-start_number', str(a), '-i', str(Path(track['burst']['dir']) / '%04d.png'), '-pix_fmt', 'yuvj420p',
                '-q:v', '2', '-start_number', str(a), str(lock1 / 'check' / 'reel' / 'f%04d.jpg')], check=True, timeout=300)
names = ['reel/f%04d.jpg' % f for f in range(a, b + 1)]                   # the record as the reel's own program writes it: its files with their SHA-256
reel = dict(shot='S2', length=48, fps=24, every=1, frames=list(range(a, b + 1)), size=[320, 180], samples=4,
            sha256={n: proofs.digest(lock1 / 'check' / n) for n in names})
(lock1 / 'check' / 'reel.json').write_text(json.dumps(reel))
res3 = proofs.frames_check(lock1, 'S2', out=root / 'reel1' / 'check', burst=0, keep=False)
v3 = [r['verdict'] for r in res3['rows']]
assert res3['pictures']['kind'] == 'reel' and res3['pairs'] == 39 and res3['ok'] is True, (res3['pictures'], res3.get('pairs'), v3)
assert v3.count('goes with the data') >= 8 and 'moved by something else' not in v3, v3      # small JPEG pictures may cost a region or two
print('a reel of every frame (JPEG, 320 x 180): %d of %d regions follow the data, none is moved by something else' % (
    v3.count('goes with the data'), len(v3)))
shutil.copyfile(lock1 / 'check' / names[20], lock1 / 'check' / names[10])                # one frame of the reel is changed afterwards
loc = proofs.locate(lock1, 'S2')
assert loc['kind'] == 'reel' and len(loc['pictures']) == 39 and a + 10 not in loc['pictures'] and 'not the bytes' in loc['note'], (len(loc['pictures']), loc['note'])
print('proof_picture ok')
