# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A reader for every part of the elected middle proof. Never reduce a tile to get a reading."""
import subprocess
from pathlib import Path

import ask
import lib
import pilots
from fileio import read_json as read, sha256_file, write_json_sorted as write

EDGE = 960                   # The full-size crops in kit/shotcheck.py. RGB fits ask.MAX_BYTES.
SCHEMA = 'tile_schema.json'


def boxes(w, h, edge=EDGE):
    """Integer partitions. Share the remainder so there is no narrow strip along an edge."""
    cols, rows = (w + edge - 1) // edge, (h + edge - 1) // edge
    for j in range(rows):
        for i in range(cols):
            yield [i * w // cols, j * h // rows, (i + 1) * w // cols, (j + 1) * h // rows]


def cut(src, dst, box):
    """Exact pixel bounds including odd dimensions. The pilot crops round widths down to even."""
    x, y, r, b = box
    p = subprocess.run([ask.ffmpeg(), '-nostdin', '-v', 'error', '-y', '-threads', '1', '-i', str(src),
                        '-filter_threads', '1', '-vf', 'format=rgb24,crop=%d:%d:%d:%d' % (r-x, b-y, x, y),
                        '-frames:v', '1', '-map_metadata', '-1', '-threads', '1', str(dst)],
                       capture_output=True, text=True, timeout=120)
    if p.returncode:
        raise ValueError(p.stderr[-200:])
    data = dst.read_bytes()
    if ask.size_of(data) != (r-x, b-y) or len(data) > ask.MAX_BYTES:
        raise ValueError('tile would need resizing')
    return ask.sha(data)


def place(box):
    x, y, r, b = box
    return '%d x %d at (%d, %d)' % (r-x, b-y, x, y)


def review(shot):
    seen, issues, gaps = 0, [], []
    for tile in shot['tiles']:
        box = tile['box']
        answer = tile.get('answer') or {}
        if answer.get('view') == 'seen':
            seen += (box[2] - box[0]) * (box[3] - box[1])
            for f in answer['issues']:
                issues.append('- %s, %s. %s The viewer needs to see %s' % (place(box), f['where'], f['evidence'], f['outcome']))
        else:
            gaps.append(place(box))
    w, h = shot['size']
    shot.update(pixels=w*h, seen=seen)
    lines = ['\n## Frame %d at full size\n' % shot['frame'],
             'Readers saw %d of %d pixels in tiles. Positions start at the top left of the frame.' % (seen, w*h)]
    if gaps:
        lines.append('No reading for ' + ', '.join(gaps) + '.')
    return '\n'.join(lines + issues) + '\n'


def check(run, cfg, shots, elected):
    """One advisory seat per tile. Freeze the answers before a fix can read them."""
    if not cfg.get('frame_tiles'):
        return {}
    folder = run / 'tiles'
    folder.mkdir(exist_ok=True)
    path = folder / 'report.json'
    old = read(path, {}) if path.exists() else None
    report, seats = {}, []
    w, h = cfg['res']
    model = lib.seat('claude' if cfg['fable'] else 'codex')
    cap = int(cfg.get('judge_max_px', ask.MAX_PX)) if model == 'claude' and cfg.get('judge_inline', True) else ask.MAX_PX
    for s in shots:
        sid = s['id']
        if sid not in elected:
            continue
        v, mid = elected[sid], (1 + s['frames']) // 2
        src = Path(v['dir']) / 'check' / ('proof_f%03d.png' % mid)
        row = report[sid] = dict(version=v['name'], frame=mid, size=[w, h], original=sha256_file(src), tiles=[])
        for i, box in enumerate(boxes(w, h)):
            name = 'tile_%s_%d' % (v['name'], i)
            dst = folder / (name + '.png')
            tile = dict(name=name, box=box, model=model)
            row['tiles'].append(tile)
            prompt = lib.fill((lib.JUDGE / 'TILE.md').read_text(), INTENT=s.get('intent', ''),
                              PLACE='This tile is %s from the top left of a %d x %d picture.' % (place(box), w, h))
            seat = (name, prompt, [(dst, 'tile.png')], SCHEMA, model)
            if old is not None:
                saved = old[sid]['tiles'][i]
                if 'skipped' in saved:
                    tile['skipped'] = saved['skipped']
                else:
                    tile['digest'] = sha256_file(dst)
                    tile['answer'] = pilots.checked_ballot(run, *seat)
                continue
            try:
                if max(box[2] - box[0], box[3] - box[1]) > cap:
                    raise ValueError('judge_max_px would reduce this tile')
                tile['digest'] = cut(src, dst, box)
                lib.judge(*seat[:4], cfg['judge_min'], model, advisory=True)
            except (OSError, subprocess.SubprocessError, ValueError, lib.NoHome) as exc:
                tile.pop('digest', None)
                tile['skipped'] = str(exc)
                continue
            seats.append(seat)
    answers = lib.judged(seats, again=False) if seats else {}
    for row in report.values():
        for tile in row['tiles']:
            if tile['name'] in answers:
                tile['answer'] = answers[tile['name']]
    notes = {sid: review(r) for sid, r in report.items()}
    if old is not None and old != report:
        raise lib.QuestionChanged('changed evidence in the full-size tiles')
    write(path, report)
    lib.log('pixels with a full-size reading', {sid: (r['seen'], r['pixels']) for sid, r in report.items()})
    return notes
