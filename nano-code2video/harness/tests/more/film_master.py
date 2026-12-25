# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The encode of a master and the check that reads it back: pictures, sound to the sample, BT.709 and its tags.
Also the scene scheduler's own film (sched.stage_film), which uses the same two functions."""
from _film import *

work = root / 'm'
work.mkdir()
pics = pictures(48)
for i, b in enumerate(pics, 1):
    (work / ('%06d.png' % i)).write_bytes(b)
snd = noise(2.0, -18)
master.save_wav(work / 'a.wav', snd)
peak = float(np.abs(snd).max())

# 1. the encode: all pictures, 2,000 sample pairs for each, the four colour tags, the size
rec = master.encode(ff, work / '%06d.png', work / 'a.wav', work / 'new.mp4', 48, 18, fade=master.fades(2.0))
assert rec['rc'] == 0, rec
chk = master.check(ff, work / 'new.mp4', 48, size=[256, 144], source_peak=peak)
assert chk['ok'], chk
assert chk['frames'] == 48 and chk['pairs'] == 48 * 2000 and chk['colour'] == master.WANT_COLOUR and chk['size'] == [256, 144], chk
rec = master.encode(ff, work / '%06d.png', work / 'a.wav', work / 'wide.mp4', 48, 20, width=640)
assert rec['rc'] == 0 and master.check(ff, work / 'wide.mp4', 48, size=[640, 360], source_peak=peak)['ok']

# 2. the command the harness used before: no tag is written, and the muxer may drop the tail of the sound (it does
#    on most runs, not on all: the old command's result is not the same every time); the check says what it finds
old = [ff, '-y', '-loglevel', 'error', '-framerate', '24', '-i', str(work / '%06d.png'), '-i', str(work / 'a.wav'), '-vf', 'format=yuv420p',
       '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-af', 'apad', '-c:a', 'aac', '-b:a', '192k', '-shortest',
       '-movflags', '+faststart', str(work / 'old.mp4')]
subprocess.run(old, check=True)
chk = master.check(ff, work / 'old.mp4', 48, source_peak=peak)
said = ' | '.join(chk['problems'])
assert not chk['ok'] and 'colour tags' in said, chk
short = 48 * 2000 - chk['pairs']
assert 0 <= short < 2048 and (short == 0) == ('sample pairs' not in said), chk    # the tail the muxer dropped, if it did: under two sound frames
print('old command:', said)
# a sound that is short for certain: one sound frame less than the pictures need, written with the new command
master.save_wav(work / 'short.wav', snd[:48 * 2000 - 1024])
assert master.encode(ff, work / '%06d.png', work / 'short.wav', work / 'short.mp4', 48, 18)['rc'] == 0
chk = master.check(ff, work / 'short.mp4', 48, source_peak=peak)
assert not chk['ok'] and 'sample pairs' in ' '.join(chk['problems']) and chk['pairs'] < 48 * 2000, chk

# 3. what else the check refuses
assert 'pictures' in ' '.join(master.check(ff, work / 'new.mp4', 47, source_peak=peak)['problems'])
assert 'size' in ' '.join(master.check(ff, work / 'new.mp4', 48, size=[1920, 1080])['problems'])
mute = [ff, '-y', '-loglevel', 'error', '-framerate', '24', '-i', str(work / '%06d.png'), '-vf', master.picture_filter(), '-c:v', 'libx264', '-crf', '18',
        '-pix_fmt', 'yuv420p'] + master.TAGS + [str(work / 'mute.mp4')]
subprocess.run(mute, check=True)
assert 'no sound stream' in ' '.join(master.check(ff, work / 'mute.mp4', 48)['problems'])
assert master.check(ff, work / 'mute.mp4', 48, sound=False)['ok']
master.save_wav(work / 'zero.wav', np.zeros((96000, 2), np.float32))
assert master.encode(ff, work / '%06d.png', work / 'zero.wav', work / 'zero.mp4', 48, 18)['rc'] == 0
assert 'silent' in ' '.join(master.check(ff, work / 'zero.mp4', 48, source_peak=peak)['problems'])
assert master.check(ff, work / 'zero.mp4', 48, source_peak=0.0)['ok']       # a scene without sound: silence is what was meant
assert not master.check(ff, work / 'nothing.mp4', 48)['ok']
(work / 'broken.mp4').write_bytes((work / 'new.mp4').read_bytes()[:6000])
assert not master.check(ff, work / 'broken.mp4', 48)['ok']

# 4. the matrix: the file reads right as BT.709, and the old one as BT.601 (same binary for both directions)
def psnr(mp4, matrix):
    out = work / ('dec_%s_%s' % (Path(mp4).stem, matrix))
    out.mkdir()
    subprocess.run([ff, '-v', 'error', '-i', str(mp4), '-vf', 'scale=in_color_matrix=%s:in_range=tv,format=rgb24' % matrix, '-f', 'rawvideo', str(out / 'raw')], check=True)
    got = np.frombuffer((out / 'raw').read_bytes(), np.uint8).astype(np.float64)
    src = subprocess.run([ff, '-v', 'error', '-framerate', '24', '-i', str(work / '%06d.png'), '-vf', 'format=rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True)
    want = np.frombuffer(src.stdout, np.uint8).astype(np.float64)
    assert len(got) == len(want), (len(got), len(want))
    return 10 * np.log10(255 ** 2 / np.mean((got - want) ** 2))

subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-i', str(work / '%06d.png'), '-vf', master.picture_filter(), '-c:v', 'libx264', '-crf', '10',
                '-pix_fmt', 'yuv420p'] + master.TAGS + [str(work / 'new_nofade.mp4')], check=True)
subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-i', str(work / '%06d.png'), '-vf', 'format=yuv420p', '-c:v', 'libx264', '-crf', '10',
                '-pix_fmt', 'yuv420p', str(work / 'old_nofade.mp4')], check=True)
n709, n601 = psnr(work / 'new_nofade.mp4', 'bt709'), psnr(work / 'new_nofade.mp4', 'bt601')
o709, o601 = psnr(work / 'old_nofade.mp4', 'bt709'), psnr(work / 'old_nofade.mp4', 'bt601')
print('PSNR new as 709 %.2f, as 601 %.2f; old as 709 %.2f, as 601 %.2f' % (n709, n601, o709, o601))
assert n709 > n601 + 1.0, 'the new encode is not BT.709'
assert o601 > o709 + 1.0, 'the old encode was expected to be BT.601'

# 5. sound of another length or format is fitted to the picture, not padded by the muxer
long = noise(2.2, -18, seed=3)
master.save_wav(work / 'long.wav', long)
fit = master.exact_wav(work / 'long.wav', work / 'fit.wav', 48)
assert fit['off'] == len(long) - 96000 and len(master.read_wav(work / 'fit.wav')) == 96000
subprocess.run([ff, '-y', '-v', 'error', '-i', str(work / 'long.wav'), '-ac', '1', '-ar', '44100', str(work / 'mono.wav')], check=True)
try:
    master.exact_wav(work / 'mono.wav', work / 'fit2.wav', 48)
except AssertionError:
    pass
else:
    raise AssertionError('a mono 44.1 kHz file was read as if it were 48 kHz stereo')
master.exact_wav(work / 'mono.wav', work / 'fit2.wav', 48, ff)
assert len(master.read_wav(work / 'fit2.wav')) == 96000

# 6. the scene scheduler's film: same encode, same check, and a failed check is a failed stage
write(run / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1))
s = module('sched')
write(s.HAND / 'contracts.json', dict(shots=[dict(id='S1', frames=20), dict(id='S2', frames=16)], resolution=[256, 144], fps=24))
write(s.FARM / 'plan.json', dict(groups=[dict(sid='S1', frames=20), dict(sid='S2', frames=16)]))
(s.FARM / 'out').mkdir(parents=True, exist_ok=True)
(s.FARM / 'records').mkdir(exist_ok=True)
p = 0
for gi, n in enumerate((20, 16)):
    for k in range(1, n + 1):
        (s.FARM / 'out' / ('%04d.png' % ((gi + 1) * 1000 + k))).write_bytes(pics[p])
        p += 1
(run / 'sound').mkdir(exist_ok=True)
master.save_wav(run / 'sound' / 'ambience.wav', noise(1.5 + .1, -20))        # a tenth of a second too long: allowed, and cut
res = s.stage_film({})
assert res['frames'] == 36 and res['sound']['ok'] and res['sound']['fit']['off'] == 4800, res['sound']
for name in ('film_4k.mp4', 'film_1080.mp4'):
    v = res['files'][name]
    assert v['rc'] == 0 and v['check']['frames'] == 36 and v['check']['pairs'] == 72000 and v['check']['colour'] == master.WANT_COLOUR, v
    assert pairs_in(run / 'film' / name) == 72000
assert res['files']['film_1080.mp4']['check']['size'] == [1920, 1080]
(run / 'sound' / 'ambience.wav').rename(run / 'sound' / 'ambience.away.wav')   # a scene without a track: said, and the master still has a sound stream
res = s.stage_film({})
assert not res['sound']['ok'] and res['files']['film_4k.mp4']['rc'] == 0 and res['files']['film_4k.mp4']['check']['pairs'] == 72000, res
real = master.check
master.check = lambda *a, **k: dict(real(*a, **k), ok=False, problems=['sound of 71104 sample pairs, 36 pictures need 72000 (-896)'])
try:
    s.stage_film({})
except RuntimeError as e:
    assert 'encoding failed' in str(e) and (run / 'film' / 'encode_failed.json').exists(), e
else:
    raise AssertionError('a master that failed its check passed the stage')
master.check = real
print('ok')
