# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""2D design sequences: what may be shown, what the font file can paint, and frames delivered as the farm delivers them."""
import shutil
import sys

from _gfx import BROWSER, FONT, FONT_LICENCE, ff, flat_png, py, read, root, run, tiny_font, tree, write

import capture
import facts
import fonts
import gfxlib
import seq

FACTS = '''# Facts
- The relay mast is **48 m** tall and stands on Signal Hill (survey of 1962).
- The line is 2,179 km long; a message took about 40 minutes end to end.
- One turn of the Earth: circumference of 40,075 km, one turn in 24 h.
'''
ok_rows = [
    dict(id='mast', text='Relay mast, 48 m', basis='sourced', names=['Signal Hill'], quote='The relay mast is 48 m tall and stands on Signal Hill'),
    dict(id='line', text='2 179 km of line', basis='sourced', names=[], quote='The line is 2,179 km long'),
    dict(id='spin', text='about 1,670 km/h', basis='derived', names=[], **{'from': ['circumference of 40,075 km', 'one turn in 24 h']},
         expr='40075 / 24', how='circumference divided by the day', round_to=10, approx_word='about'),
    dict(id='mood', text='Before dawn', basis='plain'),
]
rows, bad = facts.check(ok_rows, FACTS)
assert not bad and [r['mark'] for r in rows] == ['sourced', 'sourced', 'derived', 'plain'], bad
def refused(row, word):
    _, b = facts.check([row], FACTS)
    assert b and word in ' '.join(b), (row, b)
refused(dict(id='a', text='Relay mast, 84 m', basis='sourced', names=[], quote='The relay mast is 48 m tall'), 'not in the quoted passage')
refused(dict(id='a', text='Relay mast, 48 m', basis='sourced', names=[], quote='the mast measures 48 m'), 'not in the fact sheet word for word')
refused(dict(id='a', text='Relay mast, 48 m', basis='sourced', names=['Beacon Hill'], quote='The relay mast is 48 m tall'), 'name "Beacon Hill"')
refused(dict(id='a', text='48 m', basis='plain'), 'needs a source')
refused(dict(id='a', text='about 1,700 km/h', basis='derived', names=[], **{'from': ['circumference of 40,075 km', 'one turn in 24 h']},
             expr='40075 / 24', how='x', round_to=10, approx_word='about'), 'gives 1669')
refused(dict(id='a', text='1,670 km/h', basis='derived', names=[], **{'from': ['circumference of 40,075 km', 'one turn in 24 h']},
             expr='40075 / 24', how='x', round_to=10), 'must say so')
refused(dict(id='a', text='about 1,670 km/h', basis='derived', names=[], **{'from': ['circumference of 40,075 km']},
             expr='40075 / 24', how='x', round_to=10, approx_word='about'), 'neither in the "from" passages')
refused(dict(id='a', text='about 1,670 km/h', basis='derived', names=[], **{'from': ['one turn in 24 h']}, expr='__import__("os")', how='x'), 'cannot be computed')
_, b = facts.check(ok_rows[:1], '')
assert b and 'no fact sheet' in b[0]
assert [str(n) for n, _, _ in facts.numbers('1973-06-30 at 05:42, 2,179.5 km, 3,5 and 12 000')] == ['1973', '6', '30', '5', '42', '2179.5', '3.5', '12000']

# a font file answers: which characters, how wide
tf = tiny_font(root / 'tiny.ttf')
f = fonts.Font(tf)
assert f.missing('Relay mast, 48 m') == [] and f.missing('中继站 48 m') == ['中', '站', '继'], f.missing('中继站 48 m')
assert abs(f.width('ABCD', 100) - 240) < 1e-6 and abs(f.cap_px(100) - 70) < 1e-6
g = fonts.Font(FONT)                                           # a real font file (OFL, its licence text beside it)
assert not g.missing('Relay mast, 48 m') and g.missing('中继站') and 400 < g.width('Relay mast, 48 m', 100) < 900 and 60 < g.cap_px(100) < 80
run([py, tree / 'kit/graphic/fonts.py', 'check', tf, 'Relay 48'])
assert 'MISSING' in run([py, tree / 'kit/graphic/fonts.py', 'check', tf, '中'], ok=False)

# a design folder, from the template
S = tree / 'kit' / 'graphic' / 'seq.py'
d = root / 'design'
run([py, S, 'new', d, '--size', '640x360'])
(root / 'FACTS.md').write_text(FACTS)
(d / 'fonts').mkdir()
shutil.copyfile(FONT, d / 'fonts' / 'Text.ttf')
shutil.copyfile(FONT_LICENCE, d / 'fonts' / 'LICENCE.txt')
des = read(d / 'design.json')
des.update(shots=[dict(id='S1', frames=6, title='the line'), dict(id='S2', frames=4, title='the mast')],
           fonts=[dict(family='Text', file='fonts/Text.ttf', licence='fonts/LICENCE.txt')])
write(d / 'design.json', des)
write(d / 'texts.json', [dict(r, shot='S1', font='Text', px=20) for r in ok_rows])
out = run([py, S, 'check-design', d, '--facts', root / 'FACTS.md'], ok=False)
assert 'run `seq.py sync`' in out, out
run([py, S, 'sync', d])
assert 'design OK' in run([py, S, 'check-design', d, '--facts', root / 'FACTS.md'])
okrec = read(d / 'DESIGN_OK.json')
assert okrec['ok'] and okrec['derived'] == ['spin'] and len(okrec['bundle_sha256']) == 64
def broken(change, word, restore=True):
    keep = {p: p.read_bytes() for p in d.rglob('*') if p.is_file()}
    change()
    o = run([py, S, 'check-design', d, '--facts', root / 'FACTS.md'], ok=False)
    assert word in o, (word, o)
    if restore:
        for p in list(d.rglob('*')):
            if p.is_file() and p not in keep:
                p.unlink()
        for p, raw in keep.items():
            p.write_bytes(raw)
def with_text(**kw):
    rows = read(d / 'texts.json')
    rows[0].update(kw)
    write(d / 'texts.json', rows)
    run([py, S, 'sync', d])
broken(lambda: with_text(text='Relay mast, 84 m'), 'not in the quoted passage')
broken(lambda: with_text(px=5), 'type is not read')
broken(lambda: with_text(text='中继站 48 m'), 'empty boxes')
broken(lambda: (d / 'shots.js').write_text((d / 'shots.js').read_text() + '\nvar r = Math.random();\n'), 'a random number')
broken(lambda: (d / 'extra.css').write_text('p { transition: all 1s; }'), 'a CSS transition')
broken(lambda: flat_png(d / 'img' / 'found.png', (8, 8)), 'neither listed under "own"')
broken(lambda: (d / 'fonts' / 'LICENCE.txt').write_text('short'), 'no licence text')
broken(lambda: write(d / 'design.json', dict(des, shots=[dict(id='S1', frames=1200)])), 'more than 999 frames')
assert 'design OK' in run([py, S, 'check-design', d, '--facts', root / 'FACTS.md'])

# deliver: the farm's numbering and receipts, accepted by the film's own admission check. The painter is replaced
# by one that writes flat pictures, so that this part runs on a machine without the browser.
def fake(page, out, frames, size, jobs=1, name='f_%04d.png', force=False, browser=None, **kw):
    out.mkdir(parents=True, exist_ok=True)
    for fr in frames:
        run([ff, '-nostdin', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x%02x4060:s=%dx%d' % (fr * 20, size[0], size[1]),
             '-frames:v', '1', '-pix_fmt', 'rgba', str(out / (name % fr))])
    return {}
real = capture.capture
capture.capture = fake
farm = root / 'farm'
plan = seq.deliver(d, farm)
capture.capture = real
assert [(g['sid'], g['frames']) for g in plan['groups']] == [('S1', 6), ('S2', 4)] and plan['derived'] == ['spin']
con = seq.contracts(d)                                         # what the film reads beside the plan: same shots, same lengths
assert [(s['id'], s['frames']) for s in con['shots']] == [(g['sid'], g['frames']) for g in plan['groups']] and con['resolution'] == [640, 360]
run([py, S, 'contracts', d, root / 'contracts.json'])
assert read(root / 'contracts.json') == con
names = sorted(p.name for p in (farm / 'out').glob('*.png'))
assert names == ['%04d.png' % n for n in list(range(1001, 1007)) + list(range(2001, 2005))], names
assert gfxlib.png_info(farm / 'out' / '1001.png') == dict(size=[640, 360], depth=8, alpha=False)
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence  # noqa: E402
assert evidence.farm(farm / 'out', plan['groups'], [640, 360])
# ... and as the scheduler admits a delivered sequence before it becomes a scene's frames (lanerun.sequence_ok)
import lanerun  # noqa: E402
job = root / 'job'
job.mkdir()
shutil.copyfile(root / 'contracts.json', job / 'contracts.json')
(job / 'farm').symlink_to(farm)
lane = lambda total: lanerun.Lanes(dict(RX=640, RY=360, FTOTAL=total, CFG=dict(max_shots=2)))
got = lane(10).sequence_ok(job)
assert got['frames'] == 10 and got['shots'] == 2 and got['derived'] == ['spin'] and got['bundle'] == plan['bundle_sha256'], got
try:
    lane(9).sequence_ok(job)
    raise AssertionError('a sequence longer than the scene allows was admitted')
except ValueError:
    pass
cmd = lanerun.sequence_cmd(True, True)
assert 'check-design out/design --facts ref/FACTS.md --archive ref/archive/MANIFEST.json' in cmd and 'seq.py' in cmd and 'contracts out/design out/contracts.json' in cmd and 'deliver out/design out/farm' in cmd, cmd
rec = read(farm / 'out' / '2003.json')
assert rec['shot'] == 'S2' and rec['f'] == 3 and rec['blend_sha256'] == okrec['bundle_sha256'] and rec['kind'] == 'design2d'
(farm / 'out' / '2003.png').write_bytes((farm / 'out' / '2002.png').read_bytes())
try:
    evidence.farm(farm / 'out', plan['groups'], [640, 360])
    raise AssertionError('a swapped frame passed the admission check')
except ValueError:
    pass
(d / 'shots.js').write_text((d / 'shots.js').read_text() + '\n// changed after the check\n')
try:
    seq.deliver(d, root / 'farm2')
    raise AssertionError('a folder that changed after the check was delivered')
except ValueError as exc:
    assert 'changed after the check' in str(exc)
seq.encode(farm / 'paint' / plan['bundle_sha256'][:16] / 'S1', root / 'S1.mp4', name='f_%04d.png', width=320)
assert (root / 'S1.mp4').stat().st_size > 800
# a design that changed and was checked again is painted again: no picture of the older state is delivered
assert 'design OK' in run([py, S, 'check-design', d, '--facts', root / 'FACTS.md'])
calls = []
capture.capture = lambda *a, **k: (calls.append(1), fake(*a, **k))[1]
plan2 = seq.deliver(d, farm)
capture.capture = real
assert plan2['bundle_sha256'] != plan['bundle_sha256'] and len(calls) == 2 and read(farm / 'out' / '2003.json')['blend_sha256'] == plan2['bundle_sha256']
assert evidence.farm(farm / 'out', plan2['groups'], [640, 360])
# the fault bar of a page is found in the first row of a picture, whatever the PNG's row filter and depth
for k, (pix, depth) in enumerate((('rgb24', 8), ('rgba', 8), ('rgb48be', 16))):
    for colour, want in (('0xc000c0', True), ('0x808080', False), ('0xc000c1', True), ('0xc010c0', False)):
        pth = root / ('bar_%d_%s.png' % (k, colour))
        run([ff, '-nostdin', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=%s:s=64x36' % colour, '-frames:v', '1', '-pix_fmt', pix, pth])
        assert gfxlib.page_fault(pth) is want, (pix, colour)
assert gfxlib.page_fault(root / 'none.png') is False

# the browser: painted for real where there is one; a clear exit where there is none
C = tree / 'kit' / 'graphic' / 'capture.py'
if BROWSER:
    assert 'the same frame twice gives the same bytes' in run([py, C, '--probe'])
    (d / 'shots.js').write_text("""K.ready(function (g) {
  g.fillStyle = '#101418'; g.fillRect(0, 0, K.W, K.H);
  g.fillStyle = '#d8d2c4'; g.fillRect(K.W * 0.1, K.H * 0.4, K.W * 0.1 * K.f, K.H * 0.2);
  g.font = K.font('Text', 20); g.fillText(K.text('mast'), K.W * 0.1, K.H * 0.8);
});
""")
    run([py, S, 'sync', d])
    run([py, S, 'check-design', d, '--facts', root / 'FACTS.md'])
    run([py, S, 'render', d, root / 'pv', '--shot', 'S1', '--frames', '1,6', '--jobs', '2'])
    a, b = root / 'pv' / 'S1' / 'f_0001.png', root / 'pv' / 'S1' / 'f_0006.png'
    assert gfxlib.png_info(a)['size'] == [640, 360] and gfxlib.digest(a) != gfxlib.digest(b)
    p1, p6 = gfxlib.pixels(a, alpha=False), gfxlib.pixels(b, alpha=False)
    assert p1[180, 96].min() > 0.7 and p1[180, 200].max() < 0.2 and p6[180, 200].min() > 0.7 and p6[180, 500].max() < 0.2, 'frame number not drawn'
    assert not (p1[4, 40][0] > 0.6 and p1[4, 40][1] < 0.2), 'the page painted its fault bar'
    assert p1[270:292, 64:260].max() > 0.6, 'the text was not painted with the font file'
    run([py, S, 'render', d, root / 'pv2', '--shot', 'S1', '--frames', '6', '--jobs', '1'])
    assert gfxlib.digest(root / 'pv2' / 'S1' / 'f_0006.png') == gfxlib.digest(b), 'the same frame painted twice differs'
    plan = seq.deliver(d, root / 'farm3', jobs=2)
    assert evidence.farm(root / 'farm3' / 'out', plan['groups'], [640, 360])
    # previews follow the page: after an edit the same command paints again, without --force
    (d / 'shots.js').write_text((d / 'shots.js').read_text().replace('#d8d2c4', '#40a0ff'))
    run([py, S, 'render', d, root / 'pv', '--shot', 'S1', '--frames', '6', '--jobs', '1'])
    assert gfxlib.digest(b) != gfxlib.digest(root / 'pv2' / 'S1' / 'f_0006.png'), 'a preview of the older page was kept'
    # a page that cannot draw a frame is refused, and the faulted picture is kept for reading
    (d / 'shots.js').write_text((d / 'shots.js').read_text().replace("K.text('mast')", "K.text('not_there')"))
    out = run([py, S, 'render', d, root / 'pv3', '--shot', 'S1', '--frames', '1', '--jobs', '1'], ok=False)
    assert 'could not draw this frame' in out and (root / 'pv3' / 'S1' / 'f_0001.png.fault.png').is_file() and not (root / 'pv3' / 'S1' / 'f_0001.png').exists(), out
    print('gfx_graphic ok (painted with %s)' % BROWSER)
else:
    assert 'no headless browser' in run([py, C, '--probe'], ok=3)
    run([py, S, 'render', d, root / 'pv', '--shot', 'S1', '--frames', '1'], ok=3)
    print('gfx_graphic ok (SKIPPED the painting: no headless browser on this machine; checks, delivery and encoding ran)')
