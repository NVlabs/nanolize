# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Outside material enters only through a manifest that records its licence text; everything else is named and kept out."""
import shutil
import sys

from _gfx import blend, data, flat_png, py, read, root, run, tree, write

import archive

A = tree / 'kit' / 'archive' / 'archive.py'
pack = root / 'pack'
M = pack / 'MANIFEST.json'
(pack / 'files').mkdir(parents=True)
photo = flat_png(pack / 'files' / 'photo.png', (64, 36), '0x406080')
scan = flat_png(pack / 'files' / 'scan.png', (48, 48), '0x907050')
ticket = flat_png(pack / 'files' / 'ticket.png', (40, 20), '0xd0d0c0')
QUOTE = 'This image is in the public domain and may be used for any purpose without permission.'
base = ['--source-url', 'https://example.org/item/1', '--licence', 'Public domain', '--licence-url', 'https://example.org/rights',
        '--verified', 'item page and rights page, read 2026-12-20']
run([py, A, 'new', M, '--pack', 'test'])
run([py, A, 'add', M, photo, '--id', 'photo', '--kind', 'event', '--what', 'the yard at dawn', '--class', 'PD', '--quote', QUOTE] + base)
# refused: a licence with conditions the kit does not know, a quote too short to be the granting sentence, a file outside the pack
run([py, A, 'add', M, scan, '--id', 'scan', '--kind', 'related', '--what', 'a map', '--class', 'CC-BY-NC', '--quote', QUOTE] + base, ok=False)
run([py, A, 'add', M, scan, '--id', 'scan', '--kind', 'related', '--what', 'a map', '--class', 'PD', '--quote', 'free'] + base, ok=False)
outside = flat_png(root / 'outside.png', (32, 32))
run([py, A, 'add', M, outside, '--id', 'x', '--kind', 'event', '--what', 'x', '--class', 'PD', '--quote', QUOTE] + base, ok=False)
assert [i['id'] for i in read(M)['items']] == ['photo'], read(M)['items']
# an item read from an archived copy: passes for making the film, fails the release check
run([py, A, 'add', M, scan, '--id', 'scan', '--kind', 'related', '--what', 'a map of another year', '--class', 'CC0', '--quote', QUOTE,
     '--recheck', 'read on an archived copy of the page'] + base)
out = run([py, A, 'check', M])
assert 'WARNING scan: to be re-checked before public release' in out and '0 problems' in out, out
assert 'PROBLEM scan' in run([py, A, 'check', M, '--release'], ok=False)
# a reconstruction is the film's own work and says what it was drawn from
run([py, A, 'add', M, ticket, '--id', 'ticket', '--kind', 'reconstruction', '--what', 'a designed ticket', '--class', 'PD', '--quote', QUOTE] + base, ok=False)
run([py, A, 'add', M, ticket, '--id', 'ticket', '--kind', 'reconstruction', '--what', 'a designed ticket', '--class', 'OWN',
     '--quote', 'made for this film by its own code', '--based-on', 'FACTS.md: fare and date'] + base)
# an attribution licence: only where the film allows it
by = flat_png(pack / 'files' / 'by.png', (30, 30), '0x204020')
run([py, A, 'add', M, by, '--id', 'by', '--kind', 'event', '--what', 'a portrait', '--class', 'CC-BY', '--quote', QUOTE, '--credit', 'Photo: A. Person'] + base)
assert 'licence class' in run([py, A, 'check', M], ok=False)
run([py, A, 'check', M, '--allow', 'CC-BY'])
m = read(M)
m['items'] = [i for i in m['items'] if i['id'] != 'by']
write(M, m)
# what was held back is part of the record, with a reason in a sentence
run([py, A, 'reject', M, '--what', 'a stock photograph', '--url', 'https://example.org/stock/9', '--reason', 'The page states no licence and shows a watermark.'])
run([py, A, 'check', M])
m = read(M)
write(M, dict(m, rejected=m['rejected'] + [dict(what='x', url='https://example.org/y', reason='no')]))
assert 'rejected #2' in run([py, A, 'check', M], ok=False)
write(M, m)
# a changed file is no longer the file whose licence was read
raw = photo.read_bytes()
photo.write_bytes(raw[:-20] + bytes(20))
assert 'photo: content differs' in run([py, A, 'check', M], ok=False)
photo.write_bytes(raw)
run([py, A, 'check', M])
# use: every media file of a scene is an admitted item, byte for byte; the scene's own pictures are named
work = root / 'scene' / 'out'
work.mkdir(parents=True)
shutil.copyfile(photo, work / 'copied_name.png')
flat_png(work / 'made_by_code.png', (16, 16))
out = run([py, A, 'use', M, work], ok=False)
assert 'NOT IN THE MANIFEST' in out and 'made_by_code.png' in out and 'copied_name' not in out.split('used:')[0], out
assert 'used: photo' in run([py, A, 'use', M, work, '--own', 'made_by_code.png'])
assert archive.path_of(M, 'photo') == str(photo)
for bad in ('by', 'nothing'):
    try:
        archive.path_of(M, bad)
        raise AssertionError('path_of gave a file for ' + bad)
    except KeyError:
        pass
text = run([py, A, 'credits', M])
assert 'To be re-checked before public release' in text and 'Held back (1)' in text and 'reconstruction, drawn from' in text, text
# the saved shot: what it loads from disk is compared with the pack
MAKE = '''
import bpy, sys
a = sys.argv[sys.argv.index('--') + 1:]
for p in a[1:]:
    bpy.data.images.load(p).use_fake_user = True
bpy.data.images.new('generated_by_code', 8, 8).use_fake_user = True
bpy.ops.wm.save_as_mainfile(filepath=a[0])
'''
good, bad = root / 'good.blend', root / 'bad.blend'
blend(MAKE, good, photo)
blend(MAKE, bad, photo, root / 'outside.png')
C = tree / 'kit' / 'archive' / 'blendcheck.py'
assert 'BLENDCHECK OK: 1 outside files, 0 not allowed' in blend(C, M, '--out', root / 'rep.json', src=good)
assert read(root / 'rep.json')['files'][0]['id'] == 'photo'
out = blend(C, M, src=bad, ok=False)
assert 'NOT IN THE MANIFEST' in out and 'outside.png' in out and 'BLENDCHECK FAIL' in out, out[-600:]
# a build packs what it loaded into the saved shot (kit/build.py). A packed file that came from a guarded folder is
# still that file: it must be an admitted item by its packed bytes. Without the guard a packed file passes, as before.
PACKED = MAKE.replace('bpy.ops.wm.save_as_mainfile', 'bpy.ops.file.pack_all()\nbpy.ops.wm.save_as_mainfile')
guard = root / 'refpack'
(guard / 'img').mkdir(parents=True)
found = flat_png(guard / 'img' / 'found.png', (24, 24), '0x208020')
shutil.copyfile(photo, guard / 'photo_copy.png')
p1, p2 = root / 'packed_ok.blend', root / 'packed_bad.blend'
blend(PACKED, p1, guard / 'photo_copy.png')
blend(PACKED, p2, guard / 'photo_copy.png', found)
assert 'BLENDCHECK OK: 1 outside files, 0 not allowed' in blend(C, M, '--guard', guard, '--out', root / 'rep2.json', src=p1)
row = read(root / 'rep2.json')['files'][0]
assert row['id'] == 'photo' and row['packed'] and row['by'] == 'manifest', row
out = blend(C, M, '--guard', guard, '--out', root / 'rep3.json', src=p2, ok=False)
assert 'NOT IN THE MANIFEST' in out and 'found.png' in out and ', packed)' in out and 'BLENDCHECK FAIL: 2 outside files, 1 not allowed' in out, out[-600:]
assert [r['ok'] for r in read(root / 'rep3.json')['files']] == [True, False] or [r['ok'] for r in read(root / 'rep3.json')['files']] == [False, True]
assert 'BLENDCHECK OK: 0 outside files, 0 not allowed' in blend(C, M, src=p2)
# the manifest of the test clips of the people kit is itself a valid pack, flagged for the release check
err, warn = archive.problems(data / 'mocap' / 'MANIFEST.json')
assert not err and len(warn) == 3 and all('archived copy' in w for w in warn), (err, warn)
print('gfx_archive ok')
