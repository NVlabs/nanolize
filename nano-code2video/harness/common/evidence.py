# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The only admission path for rendered task results. Everything is checked against the request."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess

import lib


def require(ok, what):
    if not ok:
        raise ValueError(what)


def admit(d, inspect=lambda out: out.is_dir()):
    """Return the inspected result or None. Only the holder of the claim publishes a generation.
    A task that has not ended (no record of its end in q/done) has no result yet: that is not a rejection, and a
    caller that asks every few seconds while it waits gets None without a line in the log."""
    try:
        try:
            text = (d.parents[1] / 'q/done' / (d.name + '.json')).read_text()
        except FileNotFoundError:
            return None
        rec = json.loads(text)
        require(rec['name'] == d.name and type(rec['rc']) is int and rec['rc'] == 0 and not rec.get('lost') and not rec.get('is_error'), 'task exit')
        task = read(d.parents[1] / 'tasks' / (d.name + '.json'))
        require(task['name'] == d.name and task['kind'] == rec['kind'] and Path(task['dir']) == d, 'wrong task')
        require(task['question'] == rec['question'] == lib.task_question(d, task['kind'], task), 'wrong question')
        gen = rec['generation']
        require(gen not in ('inputs','..','.') and Path(gen).name == gen and os.readlink(d / 'work') == gen, 'wrong attempt')
        require(not (d / gen).is_symlink() and not (d / gen / 'out').is_symlink() and (d / gen / 'out').is_dir(), 'missing generation')
        if 'proof_files' in rec or task.get('proof'):
            files = lib.release.proof_items(d / gen / 'out')
            require(rec.get('proof_files') == lib.release.digest(files.items()), 'changed proof files')
            if task.get('proof'):
                import flow
                flow.receipts(d / gen / 'out', task['proof'], files)
        return inspect(d / gen / 'out')
    except (lib.QuestionChanged, OSError, ValueError, KeyError, IndexError, AttributeError, TypeError, ArithmeticError, subprocess.SubprocessError) as exc:
        lib.log('rejecting evidence', d.name, str(exc)[:300])
        return None


def png(path, size):
    # Reject empty IDAT, a second image, or dimensions differing from the receipt.
    import struct
    with path.open('rb') as f:
        require(f.read(8) == bytes.fromhex('89504e470d0a1a0a'), path)
        require(f.read(8) == bytes.fromhex('0000000d49484452'), path)
        require(f.read(8) == struct.pack('>II', *size), path)
        f.seek(9, 1)
        data = 0
        while True:
            header = f.read(8)
            require(len(header) == 8, path)
            length, tag = struct.unpack('>I4s', header)
            if tag == b'IEND':
                require(data and length == 0 and f.read(5) == bytes.fromhex('ae426082'), path)
                break
            if tag == b'IDAT':
                data += length
            f.seek(length + 4, 1)


def picture(path, size):
    # Force full decoding, including error propagation. A plausible header alone is insufficient.
    require(path.is_file() and not path.is_symlink(), path)
    with path.open('rb') as f:
        is_png = path.suffix == '.png'
        require(f.read(2) == (b'\x89P' if is_png else b'\xff\xd8'), path)
        f.seek(-8 if is_png else -2, 2)
        require(f.read() == (b'IEND\xaeB`\x82' if is_png else b'\xff\xd9'), path)
    if is_png:
        png(path, size)
    ff = lib.FF if Path(lib.FF).is_file() else 'ffmpeg'
    p = subprocess.run([ff, '-nostdin', '-v', 'error', '-xerror', '-err_detect', 'crccheck+explode', '-threads', '1',
                        *([] if is_png else ['-f', 'mjpeg']), '-i', path, '-frames:v', '2', '-pix_fmt', 'gray', '-c:v', 'pgm', '-f', 'image2pipe', '-'],
                       capture_output=True, timeout=45, check=True)
    w, h = size
    header = ('P5\n%d %d\n255\n' % (w, h)).encode()
    require(not p.stderr and p.stdout.startswith(header) and len(p.stdout) == len(header) + w*h, path)


def derive(cmd, size):
    """Local child renders get the same exit, freshness and pixel checks as queued work."""
    dest = Path(cmd[-1])
    dest.unlink(missing_ok=True)
    try:
        subprocess.run(cmd, check=True, timeout=120, capture_output=True)
        picture(dest, size)
        return True
    except (OSError, ValueError, subprocess.SubprocessError):
        dest.unlink(missing_ok=True)
        return False


def digest(path):
    with path.open('rb') as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
        return h.hexdigest()


def saved(path, report):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size >= 1000 and
            digest(path) == report['blend_sha256'], path)


def farm_frame(folder, group, fid, f, resolution):
    # The worker decoded this exact PNG in stats(), before publishing its receipt.
    path = folder / ('%04d.png' % fid)
    rec = read(path.with_suffix('.json'))
    require((rec['frame'], rec['shot'], rec['f']) == (fid, group['sid'], f)
            and rec.get('blend_sha256') == group.get('sha256', group.get('blend_sha256'))
            and rec['size'] == resolution and path.is_file() and not path.is_symlink()
            and rec['sha256'] == digest(path), 'bad farm evidence ' + str(path))
    require(bool(rec.get('adopted_from')) == (group.get('adopted') is not None), 'frame %s: taken over from a delivered scene or rendered here, not as the plan says' % path.name)
    png(path, resolution)
    return rec


def farm(folder, groups, resolution):
    # A group with `adopted` holds the frames of a delivered scene that this run continues (adopt.py): no worker of
    # this run rendered them. Each is checked like any other frame, and together they must be the pictures the adoption
    # record lists (`frames_sha256`, written into the plan from that record): a frame that was changed fails on its
    # digest, one that was exchanged together with its receipt fails here.
    receipts = []
    for i, group in enumerate(groups, 1):
        adopted, mine = group.get('adopted'), []
        for f in group.get('pick') or range(1, group['frames'] + 1):
            fid = 1000*i + f
            rec = farm_frame(folder, group, fid, f, resolution)
            receipts.append((fid, rec['sha256']))
            mine.append([fid, str(rec['sha256'])])
        if adopted is not None:
            require(isinstance(adopted, dict) and not group.get('pick') and lib.fingerprint(mine) == adopted.get('frames_sha256'),
                    'the frames of %s are not the delivered frames of the adoption record' % group['sid'])
    return lib.fingerprint([groups, receipts])


def thumbnail(w, h, width):
    return width, 2 * ((width * h + w) // (2 * w))  # ffmpeg scale=W:-2


def crop(path, box, w, h):
    require(all(type(x) is int for x in box), path)
    x, y, r, b = box
    size = min(960, w, h)
    require(0 <= x < r <= w and 0 <= y < b <= h and r-x == b-y == size, path)
    picture(path, (size, size))


def read(p):
    return json.loads(p.read_text())


NOTED = set()


def exact(folder, names):
    """Every named file is there, and nothing else that could pass for evidence (a picture or a report). Any other
    file in the folder (a note, a log somebody copied in) is no evidence: it is ignored, and said once in the log."""
    present = {p.name for p in folder.iterdir()}
    sidecars = {n for n in present - set(names) if Path(n).suffix.lower() not in lib.release.PROOF_TYPES}
    if sidecars and str(folder) not in NOTED:
        NOTED.add(str(folder))
        lib.log('files that are no evidence, ignored in', folder, sorted(sidecars)[:5])
    require(present - sidecars == set(names), 'unexpected or missing files in ' + str(folder))


def strip_frames(n, frame):
    """The request to strip.py for one moving package. A two-frame shot repeats its last frame."""
    require(n >= 2 and 1 <= frame <= n, 'strip outside shot')
    first = max(1, min(frame - 1, n - 2))
    return [first, first + 1, min(n, first + 2)]


def set_view(folder, sid, frame, ids, w, h, files, out):
    v = read(folder / (sid+'.json'))
    require(v['shot'] == sid and v['frame'] == frame and not v.get('error') and set(v['packages']) == set(ids), sid)
    files += [sid+'.json', sid+'.png', sid+'_small.jpg']
    picture(folder / files[-2], (w,h))
    picture(folder / files[-1], thumbnail(w,h,min(1600,w)))
    if 'texture_check' in v:
        require(read(out / 'contracts.json').get('texture_check') is True and set(v['texture_check']) == set(ids), sid)
    for pid, row in v['packages'].items():
        counts = v['visible']['by_package'][pid]
        require(type(row['pieces_ge_64px']) is int and row['pieces_ge_64px'] >= 0 and 0 <= row['pixel_share'] <= 1
                and all(row[k] == counts[k] for k in ('pieces_ge_64px', 'pixel_share')), pid)
        for i, c in enumerate(row['crops'], 1):
            require(c['file'] == '%s_%s_%d.png' % (pid,sid,i), pid)
            files.append(c['file'])
            crop(folder / c['file'], c['box'], w,h)
        for i, c in enumerate(v.get('texture_check', {}).get(pid, {}).get('findings', []), 1):
            require(c['file'] == '%s_%s_texture_%d.png' % (pid,sid,i), pid)
            files.append(c['file'])
            crop(folder / c['file'], c['box'], w,h)
    return v


def previews(out, shots, ids, w, h, width, views, strips, version=None):
    rep = read(out / 'preview/build_report.json')
    require(rep['per_shot'] is True and rep['base']['ok'] is True and not rep.get('shot') and not rep.get('regions_error'), 'build failed')
    require([s['id'] for s in rep['shots']] == [s['id'] for s in shots] and shots, 'shot list')
    require([p['id'] for p in rep['packages']] == ids, 'package list')
    if version:
        require(views and any(s['id'] == version[0] and 1 <= version[1] <= s['frames'] for s in shots), 'version outside shot')
    pics, files, strip_files, results = [], [], [], {}
    for s, built in zip(shots, rep['shots']):
        sid, n = s['id'], s['frames']
        mid = (1+n)//2
        require(built['ok'] is True and built['camera'] == 'CAM_'+sid and built['frames'] == [1,n], sid)
        pic = '%s_f%03d.png' % (sid, mid)
        pics.append(pic)
        picture(out / 'preview' / pic, (width, round(width*h/w)))
        if views:
            folder = out / 'views'
            results[sid] = set_view(folder, sid, mid, ids, w, h, files, out)
            if version and version[0] == sid:
                at = results[sid]
                if version[1] != mid:
                    files.append('at')
                    extra = []
                    at = set_view(folder / 'at', sid, version[1], ids, w, h, extra, out)
                    exact(folder / 'at', extra)
        if strips and (not version or version[0] == sid):
            folder = out / 'strips'
            info = read(folder / (sid+'.json'))
            frames = strip_frames(n, version[1]) if version else [1,mid,n]
            require(info['shot'] == sid and info['frames'] == frames and type(info['python_drivers']) is int
                    and not info.get('error') and not info.get('change_error'), sid)
            x = min(960,w)
            strip_files += [sid+'.json', sid+'.jpg']
            picture(folder / (sid+'.jpg'), (3*x, round(x*h/w)))
            for i in (1,2,3):
                strip_files.append('%s_%d.png' % (sid,i))
                picture(folder / strip_files[-1], (x,round(x*h/w)))
    exact(out / 'preview', pics + ['build_report.json'])
    for key in ('finish','surface','motion','look','cams'):
        if rep.get(key) is not None:
            require(type(rep[key]['ok']) is bool, key)
    require(set(rep['renders']) == set(pics), 'preview manifest')
    if views:
        exact(out / 'views', files)
    if strips:
        exact(out / 'strips', strip_files)
    stats = {}
    if views or strips:
        stats = read(out / 'setstats.json')
        require(set(stats['packages']) == set(ids + ['other']) and type(stats['total']['objects']) is int, 'set stats')
        require(rep['saved'] == 'scene_%s.blend' % shots[-1]['id'].lower() and (out / rep['saved']).stat().st_size >= 1000, 'saved set')
    secs = sum((item or {}).get('seconds', 0) for item in rep['packages'] +
               [rep.get(k) for k in ('base','finish','surface','motion','look')])
    require(math.isfinite(secs), 'duration')
    result = dict(rep=rep, views=results, build_s=round(secs, 1), stats=stats, out=out,
                  loaded={e['id']: e['status'] for e in rep['packages']})
    if version:
        result['at'] = at
    return result


def lock(out, sid, n, w, h, need_module, hand=None, *, movie=True, resized=False):
    """A vote needs the whole lock. Before the reel, or for an unvoted setting variant, check
    everything up to the movie against the saved file the queue actually read."""
    rep = read(out / 'preview/build_report.json')
    ck = out / 'check'
    chk = read(ck / 'check.json')
    setup, = rep['shots']
    require(rep['base']['ok'] is True and setup['id'] == chk['shot'] == sid and setup['ok'] is True, 'shot setup')
    require(not need_module or rep['shot']['ok'] is True, 'shot module missing or failed')
    expected = rep['shot'] if need_module else setup
    require(expected['camera'] == chk['as_delivered']['camera'], 'wrong lock camera')
    require(not chk['errors'] and chk['rules']['not_black'] is True and isinstance(chk['rules_failed'], list), 'check failed')
    required = ('time_ok not_black frames_ok fps_ok resolution_ok camera_ok dof_ok camera_zone_ok '
                'subject_in_frame_ok lens_ok something_moves_ok no_python_drivers_ok must_see_ok motion_ok').split()
    require(all(type(chk['rules'][key]) is bool for key in required), 'missing technical verdict')
    shot, = [s for s in read(out / 'contracts.json')['shots'] if s['id'] == sid]
    if shot.get('camera_kind'):
        cam = chk.get('camera_kind') or {}
        built = setup.get('camera_kind') or {}
        require(chk['rules'].get('camera_kind_ok') is True and cam.get('ok') is True
                and cam.get('kind') == built.get('kind') == shot['camera_kind']
                and not built.get('error') and not (built.get('keyed') or {}).get('error'), 'invalid contract camera')
    require({str(pid).upper() for pid in shot.get('must_see', [])} <= chk['must_see'].keys() and
            all(type(v) in (float, int) and 0 <= v <= 1 for v in chk['must_see'].values()), 'invalid must-see report')
    for counts in (chk['visible'], chk['moving']):
        require(type(counts['pieces_ge_64px']) is int and counts['pieces_ge_64px'] >= 0, 'missing statistics')
    require(chk['rules_failed'] == sorted(k for k,v in chk['rules'].items() if v is not True), 'rule list mismatch')
    require(0 < chk['timing']['est_frame_s'] < math.inf, 'timing')
    blur = chk.get('shutter')                       # the lock's decision on motion blur (kit/shutter.py), where it reports one
    if blur is not None:
        con = read(out / 'contracts.json')
        num = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 2 else None
        own, default = num(shot.get('shutter')), num(con.get('shutter'))
        now = blur.get('now') if isinstance(blur, dict) else None
        require(isinstance(now, dict) and type(now.get('on')) is bool and blur.get('why') in ('contract', 'author', 'default', 'none'),
                'invalid shutter report')
        if own is not None:                         # the shot's entry names it: the file has exactly that, whatever the author set
            require(blur['why'] == 'contract' and now['on'] == (own > 0) and (own == 0 or abs(now.get('shutter', -1) - own) < 1e-6),
                    'shutter differs from the contract')
        elif blur['why'] == 'author':               # the author's own motion blur: on, and as it was found
            require(now['on'] is True and blur.get('changed') is False, 'the author\'s shutter was changed')
        elif default:                               # the scene has a default: no shot goes on without motion blur
            require(blur['why'] == 'default' and now['on'] is True, 'shot without the default motion blur')
        else:                                       # nothing asks: the file is as authored
            require(blur['why'] == 'none' and blur.get('changed') is False, 'shutter changed without a rule')
        # The proof stills are rendered without motion blur; the record must say which way they differ from the file,
        # because the judges are told and the finish compares against a frame of its own where they do.
        require(blur.get('proofs') == ('off' if now['on'] else 'as_file'), 'proofs and file disagree about motion blur')
        require(chk['timing'].get('motion_blur') is now['on'], 'time test without the shutter of the file')
    require(rep['saved'] == 'scene_%s.blend' % sid.lower(), 'saved shot')
    if resized:
        # samecam saves in place after comparison. The queue receipts below name the earlier file.
        cam = read(out / 'samecam.json')
        require(not movie and cam['same'] is True and cam['was'] == [w, h] and cam['resized'], 'resized shot')
        saved(out / rep['saved'], cam)
    else:
        saved(out / rep['saved'], chk)
    mid = (1+n)//2
    frames = [1, max(2,round(1+(n-1)/3)), min(n-1,round(1+2*(n-1)/3)), n]
    import take                                     # a long take (take.py): stills along its whole length, and its reel
    cfg = read(Path(hand).parent / 'config.json') if hand and not movie else None
    long = take.plan(n, sid, hand=hand, cfg=cfg)               # None for any other shot: then nothing below differs
    if not movie and long:
        ledger = read(out / 'lock_receipts.json')
        require(ledger['receipts'] and ledger['pin']['shot'] == sid and ledger['pin']['blend_sha256'] == chk['blend_sha256'],
                'checked another shot than the proof queue')
        require(not take.files(long).intersection(os.listdir(ck)), 'unexpected reel before the vote')
    require(not resized or long, 'resize without a checked take')
    frames = long['grid'] if long else frames
    require(chk['proofs']['strip.png']['frames'] == frames, 'strip frames')
    names = {'strip.png'}
    for f, scale in take.stills(long) if long else [(1,2),(mid,1),(n,2),(frames[1],4),(frames[2],4)]:
        name = ('small_f%03d.png' if scale == 4 else 'proof_f%03d.png') % f
        names.add(name)
        size = [w//scale,h//scale]
        require(chk['proofs'][name]['size'] == size, name)
        picture(ck / name, size)
    for tag in 'clrsb':
        name = 'crop_%s.png' % tag
        names.add(name)
        crop(ck / name, chk['proofs'][name]['box'], w,h)
    require(set(chk['proofs']) == names, 'proof manifest')
    exact(ck, names | {'mid_small.jpg','check.json'} | (take.files(long) if movie else set()))
    picture(ck / 'mid_small.jpg', thumbnail(w,h,min(1600,w)))
    q = max(2,w//4)
    picture(ck / 'strip.png', take.strip_size(long, w, h) if long else (2*q, 2*thumbnail(w//4,h//4,q)[1]))
    if movie:
        take.admit(ck, chk, long, w, h)             # the plan, the three timed frames, the reel whole and unchanged
    elif long:
        take.admit_stills(ck, chk, long)
    return rep, chk


def finish(out, source, spec, w, h):
    rep = read(out / (source.name+'.json'))
    require(not rep['errors'] and rep['spec'] == spec and 0 < rep['mid_frame_s'] < math.inf, 'finish report')
    shots = read(source.parent / 'contracts.json')['shots']
    n, = [s['frames'] for s in shots if 'scene_%s.blend' % s['id'].lower() == source.name]
    require(rep['optics_verified'] is True and rep['optics_frames'] == n, 'unverified finish optics')
    require('protect' not in spec or rep.get('protect') == spec['protect'], 'finish checked against another protection list')
    require(rep['source_sha256'] == digest(source), 'wrong source lock')
    import simlane                                  # a data-led shot: the finish's own file was held to the data again (True for every other shot)
    require(simlane.finish_ok(rep, source.parent), 'the finish moved what the data drives')
    saved(out / source.name, rep)
    ck = out / 'check'
    picture(ck / 'mid.png', (w,h))
    picture(ck / 'mid_small.jpg', thumbnail(w,h,min(1600,w)))
    for tag in 'cs':
        picture(ck / ('crop_%s.png' % tag), (min(960,w,h),)*2)
    return rep
