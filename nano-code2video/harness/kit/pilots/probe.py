# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Where named things are in a locked shot, and whether they can be seen there. Report only.

    blender -b scene_SID.blend --python-exit-code 1 -P ~/kit/pilots/probe.py -- SPEC.json OUT_DIR

SPEC (written by pilots.py): {width, proofs: [frames], elements: [{k, part, words, frames}],
                              targets: [{i, part, mode, via, window, min_px}], optical, tile_delta,
                              render, full: [frames], render_s}
An element or a target is the set of objects whose names start with `part` (the PKG_object convention); with
`words`, only those of them whose names hold one of the words, when there are any.

Elements (the close look): on the proof frames inside the element's time window (the nearest one when none is
inside), the share of the frame its objects cover and the box around them, from a one-sample ID render.
With `render` (config pilot_close_render) an element that has a window is looked for inside it (its first, middle
and last frame, and the proof frames in it), and the place of every element is rendered at the film's size on the
frame where it is largest, unless the lock has that frame at full size (`full`): OUT_DIR/look_<k>.png, a whole
frame of which only that place is rendered, named in the element's record as `picture`. `render_s` bounds the
time for these pictures; an element that gets none keeps what the proof frames say of it.
Targets (named targets): at both ends and the middle of the window,
    direct      share of the frame covered, seen from 0.001
    small       pixels covered, as pixels of a 3840x2160 frame, seen from min_px
    reflection, glass, volume    the picture with and without the part at 256x144: seen when at least three
                                 4x4 tiles change their mean brightness by more than tile_delta (needs `optical`)
With `medium`, volume targets always use the paired measurement of kit/medium/visibility.py instead.
Elements in medium.bursts get a numbered sequence of the same place with the file's own shutter.
It writes OUT_DIR/probe.json (with `render` also the pictures, and the file once before them) and changes nothing
else. It ends with code 0 also when a measurement fails: the failure is in the file, per item, as status "failed"
(never as "not seen"); a picture that could not be made is `render_error` in the element's record.
"""
import json
import os
import re
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import idpass  # noqa: E402

args = sys.argv[sys.argv.index('--') + 1:]
SPEC, OUT = json.load(open(args[0])), args[1]
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
FIRST, LAST = sc.frame_start, sc.frame_end
R = dict(elements={}, targets={}, errors=[], frames=[FIRST, LAST])


def tokens(name):
    return set(re.findall(r'[a-z]+(?:-[a-z]+)*', name.lower()))


def members(part, words=None):
    obs = [o for o in sc.objects if o.type != 'CAMERA' and o.name.upper().startswith(str(part).upper())]
    if words:
        w = set(x.lower() for x in words)
        hit = [o for o in obs if tokens(o.name) & w]
        obs = hit or obs
    return obs


def clamp(f):
    return max(FIRST, min(LAST, int(f)))


def window(w):
    if isinstance(w, list) and len(w) == 2:
        return clamp(min(w)), clamp(max(w))
    if isinstance(w, int):
        return clamp(w), clamp(w)
    return FIRST, LAST


def samples(w):
    a, b = window(w)
    return sorted({a, (a + b) // 2, b})


def optical():
    """With and without each such target, small and with few samples, before the ID settings replace the look."""
    r, c = sc.render, sc.cycles
    keep = (r.resolution_x, r.resolution_y, r.resolution_percentage, c.samples, r.use_compositing)
    r.resolution_x, r.resolution_y, r.resolution_percentage = 256, 144, 100
    c.samples = max(1, min(c.samples, 16))
    r.use_compositing = False
    r.image_settings.file_format = 'PNG'
    delta = float(SPEC.get('tile_delta', .04))

    def tiles(path):
        r.filepath = path
        bpy.ops.render.render(write_still=True)
        a = idpass.luma(idpass.load(path))
        return a[:144, :256].reshape(36, 4, 64, 4).mean(axis=(1, 3))
    for t in SPEC.get('targets', []):
        if t.get('mode') not in ('reflection', 'glass', 'volume'):
            continue
        rec = R['targets'][str(t['i'])] = dict(part=t['part'], mode=t['mode'], via=t.get('via'), threshold=dict(tiles=3, delta=delta), samples=[])
        try:
            obs = members(t['part'])
            if not obs:
                raise ValueError('no object is named ' + str(t['part']))
            for f in samples(t.get('window')):
                sc.frame_set(f)
                on = tiles(os.path.join(OUT, 'opt_on.png'))
                hid = [o.hide_render for o in obs]
                for o in obs:
                    o.hide_render = True
                off = tiles(os.path.join(OUT, 'opt_off.png'))
                for o, h in zip(obs, hid):
                    o.hide_render = h
                n = int((np.abs(on - off) > delta).sum())
                rec['samples'].append(dict(frame=f, tiles=n, seen=n >= 3))
            rec.update(status='measured', seen=all(s['seen'] for s in rec['samples']))
        except Exception as e:
            rec.update(status='failed', error=repr(e)[:300])
    r.resolution_x, r.resolution_y, r.resolution_percentage, c.samples, r.use_compositing = keep


def id_maps():
    """One ID render for each frame that is asked about."""
    r = sc.render
    full = r.resolution_x * r.resolution_y * (r.resolution_percentage / 100.0) ** 2
    w = int(SPEC.get('width', 960))
    h = max(2, int(round(w * r.resolution_y / r.resolution_x / 2)) * 2)
    r.resolution_x, r.resolution_y = w, h
    els = SPEC.get('elements', [])
    tgs = [t for t in SPEC.get('targets', []) if t.get('mode') in ('direct', 'small')]
    names, cls = ['other'], {}
    for it in els + tgs:                 # every object that is asked about is a class of its own: items may share objects
        obs = members(it['part'], it.get('words'))
        it['_objects'], it['_class'] = len(obs), []
        for o in obs:
            if o.name not in cls:
                cls[o.name] = len(names)
                names.append('o%d' % len(names))
            it['_class'].append(cls[o.name])
    proofs = [clamp(f) for f in SPEC.get('proofs') or [FIRST, (FIRST + LAST) // 2, LAST]]
    want = {}
    render = bool(SPEC.get('render'))
    for e in els:
        a, b = window(e.get('frames'))
        inside = [f for f in proofs if a <= f <= b]
        e['_proofs'] = inside or [min(proofs, key=lambda f: abs(f - (a + b) / 2))]      # where the lock has a picture of it
        # with `render` an element that has frames of its own is looked for there: its place is rendered (crops)
        e['_frames'] = sorted(set(inside + samples(e.get('frames')))) if render and e.get('frames') else e['_proofs']
        for f in set(e['_frames'] + e['_proofs']):
            want.setdefault(f, []).append(e)
    for t in tgs:
        t['_frames'] = samples(t.get('window'))
        for f in t['_frames']:
            want.setdefault(f, [])
    if not want:
        return
    idpass.prepare(sc, medium='medium' in SPEC)
    # A clear thing that is asked about itself (a pane, a lens, a tank's wall) is looked through by the count like
    # every clear thing, and was found nowhere. Each gets a map of its own on which it stays the surface it is,
    # behind whatever other clear thing lies before it; what stands behind it is still found on the common map.
    glass = {o.name: cls[o.name] for o in sc.objects if o.name in cls and not o.hide_render and idpass.clear(o)}
    maps, own = {}, {}

    def show(names_, on):
        for n in names_:
            sc.objects[n].hide_render = not on
    for f in sorted(want):
        try:
            sc.frame_set(f)
            mine = {}
            for n, c in glass.items():
                mine[c] = idpass.count(sc, os.path.join(OUT, 'idc_%04d.exr' % f), names, lambda o: cls.get(o.name, 0), w, h, solid=(n,))[1] == c
                show(glass, True)                   # the count hid the other clear things: those asked about come back
            show(glass, False)
            _, m = idpass.count(sc, os.path.join(OUT, 'id_%04d.exr' % f), names, lambda o: cls.get(o.name, 0), w, h)
            maps[f], own[f] = m, mine
        except Exception as e:
            R['errors'].append('frame %d: %s' % (f, repr(e)[:200]))
        show(glass, True)

    def seen(c, f):
        m = np.isin(maps[f], c)
        for i in set(c) & set(own[f]):
            m = m | own[f][i]
        n = int(m.sum())
        if not n:
            return dict(frame=f, share=0.0, px_uhd=0, box=None)
        ys, xs = np.where(m)
        return dict(frame=f, share=n / m.size, px_uhd=int(round(n / m.size * 3840 * 2160)),
                    box=[float(xs.min() / w), float(ys.min() / h), float((xs.max() + 1) / w), float((ys.max() + 1) / h)])
    todo = []
    for e in els:
        rec = R['elements'][str(e['k'])] = dict(part=e['part'], objects=e['_objects'], window=list(window(e.get('frames'))))
        got = [seen(e['_class'], f) for f in e['_frames'] if f in maps]
        if not e['_objects']:
            rec.update(status='failed', error='no object is named ' + str(e['part']))
        elif not got:
            rec.update(status='failed', error='no ID render for its frames')
        else:
            best = max(got, key=lambda s: s['share'])
            if render:      # a frame the lock has at full size is as good when the element is about as large there: no render
                best = next((s for s in got if s['frame'] in (SPEC.get('full') or []) and s['share'] >= .9 * best['share'] > 0), best)
            if render and best['box'] and best['frame'] not in (SPEC.get('full') or []):
                # Its place on that frame is still to be rendered. Until the picture is there the record says what the
                # proof frames say (what it says without `render`), so that a probe that is stopped leaves that.
                new = dict(rec, status='measured', samples=got, **best)
                old = [seen(e['_class'], f) for f in e['_proofs'] if f in maps]
                if old:
                    rec.update(status='measured', samples=old, **max(old, key=lambda s: s['share']))
                else:
                    rec.update(status='failed', error='no ID render for its proof frames, and its place was not rendered')
                todo.append((str(e['k']), new))
            else:
                rec.update(status='measured', samples=got, **best)
    for t in tgs:
        thr = dict(share=.001) if t['mode'] == 'direct' else dict(px_uhd=int(t.get('min_px') or 64))
        rec = R['targets'][str(t['i'])] = dict(part=t['part'], mode=t['mode'], objects=t['_objects'], threshold=thr)
        got = [seen(t['_class'], f) for f in t['_frames'] if f in maps]
        if not t['_objects'] or len(got) < len(t['_frames']):
            rec.update(status='failed', error='no object is named ' + str(t['part']) if not t['_objects'] else 'ID render missing')
            continue
        for s in got:
            s.pop('box')
            s['seen'] = s['share'] >= thr['share'] if 'share' in thr else s['px_uhd'] >= thr['px_uhd']
        rec.update(status='measured', samples=got, seen=all(s['seen'] for s in got))
    R['full_pixels'] = full
    return todo


def place(box, pad=.25, least=.12, more=.02):
    """The part of the frame that pilots.crop cuts for a box (its padding, its least size, kept inside the frame),
    and a little more on every side, as fractions of the frame from the top left."""
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    w = min(1.0, max((box[2] - box[0]) * (1 + 2 * pad), least) + more)
    h = min(1.0, max((box[3] - box[1]) * (1 + 2 * pad), least) + more)
    x0, y0 = max(0.0, min(1 - w, cx - w / 2)), max(0.0, min(1 - h, cy - h / 2))
    return x0, y0, min(1.0, x0 + w), min(1.0, y0 + h)


def crops(todo):
    """SPEC render. todo: [(element, its record where it is largest inside its frames)]. The saved file is opened
    again (the ID pass changed the scene), and the place of each element is rendered on that frame as the lock
    renders its proofs: the film's size, the file's samples, no motion blur, the file's time limit in proportion to
    the area. Only that place is rendered, in a picture of the whole frame, so that what the file does to the whole
    picture after the render stays where it belongs. An element whose picture is not made keeps its record."""
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=bpy.data.filepath, use_scripts=False)
    s = bpy.context.scene
    import cuda_setup
    R['gpu'] = cuda_setup.enable_cuda(s)
    r, c = s.render, s.cycles
    r.resolution_percentage = 100
    r.use_motion_blur = False
    r.use_border, r.use_crop_to_border = True, False
    r.image_settings.file_format = 'PNG'
    limit = c.time_limit
    for k, new in todo:
        try:
            if time.time() - t0 > float(SPEC.get('render_s') or 900):
                raise RuntimeError('no time was left for it (render_s)')
            x0, y0, x1, y1 = place(new['box'])
            r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, 1 - y1, 1 - y0
            c.time_limit = max(limit * (x1 - x0) * (y1 - y0), 8) if limit else 0
            s.frame_set(new['frame'])
            s.update_tag()                          # (as the lock does: a Cycles setting alone does not tag the scene)
            name ='look_%s.png' % re.sub(r'[^A-Za-z0-9_-]', '_', k)
            r.filepath = os.path.join(OUT, name)
            t = time.time()
            bpy.ops.render.render(write_still=True)
            if not os.path.isfile(os.path.join(OUT, name)):
                raise RuntimeError('no picture was written')
            R['elements'][k] = dict(new, picture=name, rendered=[x0, y0, x1, y1], render_s=round(time.time() - t, 1))
        except Exception as e:
            R['elements'][k]['render_error'] = repr(e)[:300]


def save():
    tmp = os.path.join(OUT, '.probe.json.tmp')
    with open(tmp, 'w') as f:
        json.dump(R, f, indent=1, sort_keys=True)
    os.replace(tmp, os.path.join(OUT, 'probe.json'))


bursts = []
if 'medium' in SPEC:
    try:
        from medium import probe
        bursts = probe.measure(sc, SPEC, OUT, R, members, samples)
    except Exception as e:
        R['errors'].append('the medium probe: ' + repr(e)[:300])
for t in SPEC.get('targets', []):
    if t.get('mode') in ('reflection', 'glass', 'volume') and not SPEC.get('optical'):
        R['targets'][str(t['i'])] = dict(part=t['part'], mode=t['mode'], status='not measured',
                                         error='the with-and-without render is switched off (pilot_optical)')
todo = []
try:
    if SPEC.get('optical'):
        optical()
    todo = id_maps() or []
except Exception as e:
    R['errors'].append(repr(e)[:300])
save()
if bursts:
    try:
        probe.render(SPEC, OUT, bursts, place)
    except Exception as e:
        R['errors'].append('the medium pictures: ' + repr(e)[:300])
    save()
if todo:                                # the measurements are written first: a probe that is stopped while it renders has left them
    try:
        crops(todo)
    except Exception as e:
        R['errors'].append('the pictures of the elements: ' + repr(e)[:300])
    save()
print('probe: %d elements, %d targets, %d errors' % (len(R['elements']), len(R['targets']), len(R['errors'])))
