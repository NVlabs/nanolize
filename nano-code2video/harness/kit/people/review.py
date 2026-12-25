# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Native event crops and a tally of a blind reading. Advisory only. See REVIEW.md."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qc import qc_media
from telemetry import write_png


def proof(folder, frames, event, size, box):
    """frames maps consecutive frame numbers to full PNGs, size is the delivery (width, height).
    Keep one fixed box [left, top, right, bottom] in pixels so a sliding foot stays visible.
    Never substitute a neighbouring frame or enlarge a preview to stand for the native view.
    """
    numbers = sorted(frames)
    if (any(type(f) is not int for f in numbers) or type(event) is not int or event not in frames
            or not numbers[0] < event < numbers[-1] or numbers[-1] - numbers[0] + 1 != len(numbers)):
        raise ValueError('give consecutive frames before, at and after the event')
    width, height = size
    x, y, r, b = box
    if (any(type(k) is not int for k in (*size, *box)) or not 0 <= x < r <= width or not 0 <= y < b <= height):
        raise ValueError('box outside the native picture')
    paths = [Path(frames[f]).resolve() for f in numbers]
    if len(set(paths)) != len(paths):
        raise ValueError('the same file stands for two frames')
    for f, path in zip(numbers, paths):
        if qc_media.png_facts(path) != (width, height, True):
            raise ValueError('frame %d needs a complete native PNG: %s' % (f, path))
    crop = (x, y, r - x, b - y)
    views = qc_media.read_images(qc_media.ffmpeg(), paths, crop[2:], crop=crop)
    for f, view in zip(numbers, views):
        if view is None:
            raise ValueError('could not read frame %d' % f)
    folder = Path(folder)
    folder.mkdir(parents=True)                         # do not mix with an earlier reading
    write_png(folder / 'event.png', views[numbers.index(event)])
    write_png(folder / 'strip.png', np.hstack(views))
    record = dict(event=event, frames=numbers, size=size, box=box, files=list(map(str, paths)))
    (folder / 'view.json').write_text(json.dumps(record, indent=1))
    return record


def tally(cases, readers, items):
    """cases maps a blind id to (size band, 'photo' or 'render') or (band, 'bad', planted item).
    Give one dict per invited reader, {id: {item: 'pass' | 'fail' | 'unseen'}}. Keep absences.
    """
    if not items or len(set(items)) != len(items):
        raise ValueError('name each promised item once')
    for reader in readers:
        if reader.keys() - cases.keys():
            raise ValueError('answer to an unknown case')
    table = {}
    for name, (band, kind, *fault) in cases.items():
        if kind == 'bad':
            if len(fault) != 1 or fault[0] not in items:
                raise ValueError('name the planted fault for ' + name)
        elif kind not in ('photo', 'render') or fault:
            raise ValueError('unknown case type for ' + name)
        row = table.setdefault(band, {}).setdefault(kind, {'cases': 0, 'pass': 0, 'fail': 0, 'unseen': 0})
        row['cases'] += 1
        for reader in readers:
            reply = reader.get(name, {})
            if reply.keys() - set(items) or set(reply.values()) - {'pass', 'fail', 'unseen'}:
                raise ValueError('unknown item or verdict for ' + name)
            answers = [reply.get(k, 'unseen') for k in items]
            verdict = 'fail' if 'fail' in answers else 'unseen' if 'unseen' in answers else 'pass'
            row[verdict] += 1
            if fault:                                 # a failure elsewhere does not detect the plant
                row['detected'] = row.get('detected', 0) + int(reply.get(fault[0]) == 'fail')
        seen = row['pass'] + row['fail']
        row['pass_rate'] = row['pass'] / seen if seen else None
    return table
