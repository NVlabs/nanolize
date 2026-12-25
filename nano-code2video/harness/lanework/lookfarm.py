#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The look after the farm (config key `film_look`): scene-linear EXR frames beside the farm's pictures, and one pass of
kit/lensfilm over them before the scene's film is encoded. An optional path: without the key nothing here runs,
the farm writes the pictures it writes today and the film is encoded from them.

Config (the run's config.json; a film gives it to its scenes through scene_cfg):
    film_look            absent, null, false or "": off.
                         "none": on, with the neutral look: each shot's display transform and nothing else.
                         a path to the film's LOOK.json, or the look itself as an object: on, with that look
                         (kit/cards/lensfilm.md; every value comes from the film's own bible).
                         Not look_pass, look_judges or look_variants: those belong to the finish stage.
    film_look_jobs       frames finished at once in the pass (default 16; never more than the cores of the task)
    film_look_min        minutes the pass may take, its wait for a node included (default: from the number of
                         frames, their size and the cores a CPU node has; 15 at least, 60 at most)
    film_look_px_bytes   bytes a pixel of a frame may need on disk on this path (default 7: up to 4 for the EXR,
                         measured on a 4K frame that was not denoised, and up to 3 for the finished picture; the
                         farm's own picture is kept beside them)
    film_look_margin_gb  free space that must remain beyond that estimate (default 10)
    film_look_camera     the small camera of the shots in the pass (kit/camlike.py). Absent: a shot whose file carries
                         a camera (contract `camera_kind`, or its author called camlike.apply) is finished as that
                         camera: its exposure follows its frames. "off": no shot is. A kind's name or an object
                         {"kind": ..., "exposure": {...}, "process": {...}}: every shot is finished as that camera.

With the path on:
  farm worker   (pworker.py calls open_shot and save_exr) the lens and film layer of the scene's compositor, the
                nodes FILM_lens_* of kit/filmlook.py, is left out of the render, since kit/lensfilm adds lens and
                film once for the whole film; per frame RUN/farm/exr/NNNN.exr (RGB, half float, ZIP, scene-linear)
                is published before the picture and its receipt; per shot RUN/farm/exr/<SID>.json holds the
                scene's own colour management and the seed of its grain.
  guard()       before the farm opens: room for the EXR frames and the finished pictures on the run's file system,
                or the scene waits (Refused, with the ways on).
  apply()       after the farm's frames are admitted: one CPU code task runs kit/lensfilm over the EXR frames; its
                pictures are admitted like the farm's own and put into RUN/farm/out, and the farm's pictures go to
                RUN/farm/plain (nothing is deleted). A pass that fails leaves RUN/farm/out as the farm wrote it:
                the film is then encoded from those pictures and the record says so.
                A pass that is stopped (its clock, a node that ends) leaves the pictures it finished: its second try has
                the whole clock again and finishes only the others.
  more()        after the film stage: the frames the farm has published since get the same look (see below).
  note()        the record (RUN/farm/look.json) under `look` in the record of stage 7-film.

The extra frames of a shot (config `handle`: frames before its first and after its last one, under the shot's own
picture numbers) are frames like any other here: the worker writes their EXR, the guard counts them, the pass
finishes the ones that are published when it starts, and a missing one fails nothing. They come when they come,
also after the pass: such a picture is the farm's own among finished ones, so aside() moves it to RUN/farm/plain
(apply, more and note do that), and apply or more finishes it with one more task. Whoever reads extra frames from
RUN/farm/out long after the scene (a film's cut) should call more() or aside() first.

By hand, outside the scheduler (a CPU job; Blender's Python for `apply`). RUN is a scene's run or a variant of one
(RUN/variants/NAME):
    python3 lanework/lookfarm.py status  RUN
    python3 lanework/lookfarm.py restore RUN                       the farm's own pictures back into farm/out
    PY lanework/lookfarm.py apply RUN [--jobs N]                   the pass the run's config asks for, after its task failed: pictures
                                                                   that task finished are taken over; then let the run go on (gate.py --resume)
    PY lanework/lookfarm.py apply RUN --look LOOK.json|none [--jobs N]      another look on the same EXR frames
RUN may be the folder of a variant (RUN/variants/NAME): its frames are checked with the size its own plan.json names.
"""
import hashlib
import json
import os
import shutil
import sys
import time
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
if __name__ == '__main__':               # started by its path in the install (a copy in a task folder is only imported)
    sys.path.insert(0, str(HERE))  # the install root: c2vtree.py and the folders it answers for
    import c2vtree  # noqa: E402,F401
LENS = 'FILM_lens'                       # the names of the compositor nodes that kit/filmlook.py lens() makes
OFF = (None, False, '')


# ---------------------------------------------------------------- the key
def spec(cfg):
    """None when the path is off; else "none", a path, or the look as an object."""
    v = (cfg or {}).get('film_look')
    if isinstance(v, str):
        v = v.strip()
    return None if v in OFF else v


def on(cfg):
    return spec(cfg) is not None


import fileio
from fileio import read_json_none as _read


def _read_text(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def camera(text, cfg):
    """Config `film_look_camera`: the look as the pass gets it, with the small camera of the shots as its `camera`
    (kit/lensfilm camera_of). Without the key the look is the text it was."""
    v = (cfg or {}).get('film_look_camera')
    if v is False:                                        # camlike.after() reads False as off: the same here
        v = 'off'
    if v in OFF:
        return text
    return json.dumps(dict(json.loads(text) if text is not None else {}, camera=v), sort_keys=True)


def _write(path, obj):
    fileio.write_json(path, obj, tmp='.%s.%d', mkdir=False, end='\n', indent=1)


# ---------------------------------------------------------------- in the farm worker (Blender)
def worker_on(farm):
    """Is the path on for the run this farm belongs to? A run without config.json has it off; a config that cannot
    be read is an error, because one worker that renders the other way would mix two kinds of picture in a shot."""
    if (_read(Path(farm) / 'plan.json') or {}).get('look_after'):
        return True                           # workers joining an open farm must render it the same way
    path = Path(farm).parent / 'config.json'
    return on(json.loads(path.read_text())) if path.exists() else False


def strip_lens(scene):
    """Take the lens and film layer out of the scene's compositor and close the gap it leaves, in memory only.
    Returns (nodes removed, nodes left). A layer that is not wired as kit/filmlook.py wires it (somebody changed
    it) cannot be taken out safely: it stays, the shot is rendered with it, and the records say so."""
    nt = scene.node_tree if scene.use_nodes else None
    mine = [n for n in nt.nodes if n.name.startswith(LENS)] if nt else []
    if not mine:
        return 0, 0
    entry, last = nt.nodes.get(LENS + '_in'), nt.nodes.get(LENS + '_out')
    src = entry.inputs[0].links[0].from_socket if entry and entry.inputs[0].is_linked else None
    targets = [link.to_socket for link in last.outputs[0].links] if last else []
    if src is None or not targets:
        return 0, len(mine)
    for n in mine:
        nt.nodes.remove(n)
    for t in targets:
        nt.links.new(src, t)
    return len(mine), 0


def open_shot(scene, farm, sid):
    """The worker has opened a shot's file: leave the scene's lens layer out and write RUN/farm/exr/<SID>.json."""
    farm = Path(farm)
    removed, left = strip_lens(scene)
    vs, ds = scene.view_settings, scene.display_settings
    view = dict(display=ds.display_device, view_transform=vs.view_transform, look=vs.look, exposure=float(vs.exposure), gamma=float(vs.gamma),
                use_curve_mapping=bool(vs.use_curve_mapping), use_white_balance=bool(getattr(vs, 'use_white_balance', False)))
    (farm / 'exr').mkdir(exist_ok=True)
    made = _read(farm.parent / 'ask.json') or {}    # another view of a scene (variant.py): the grain and the weave of the scene's own frames
    owner = Path(str(made['run'])) if farm.parent.parent.name == 'variants' and made.get('run') else farm.parent
    name = ((_read(owner / 'sched.json') or {}).get('second') or {}).get('image_name', owner.name)
    rec = dict(shot=sid, view=view, seed=zlib.crc32(('%s/%s' % (name, sid)).encode()), lens_nodes_removed=removed, lens_nodes_left=left)
    cam = _read_text(scene.get('c2v_camlike'))            # a shot filmed by a small camera (kit/camlike.py): the pass finishes it as that camera
    if isinstance(cam, dict):
        rec['camlike'] = cam
    if _read(farm / 'exr' / ('%s.json' % sid)) != rec:
        _write(farm / 'exr' / ('%s.json' % sid), rec)
    return rec


def save_exr(scene, farm, fid, wid, local, *, digest=False):
    """The frame that was just rendered, scene-linear, as RUN/farm/exr/NNNN.exr (RGB, half float, ZIP): the same
    render result as the picture, saved a second time. Returns its size in bytes, or (size, SHA-256) on request.
    The output settings of the scene are put back as they were."""
    import bpy
    s = scene.render.image_settings
    keep = [(k, getattr(s, k)) for k in ('file_format', 'color_mode', 'color_depth', 'compression')]
    name = '%04d' % fid
    tmp = Path(local) / ('%s.%s.exr' % (name, wid))
    tmp.unlink(missing_ok=True)
    try:
        s.file_format = 'OPEN_EXR'
        s.color_mode, s.color_depth, s.exr_codec = 'RGB', '16', 'ZIP'
        bpy.data.images['Render Result'].save_render(str(tmp), scene=scene)
    finally:
        for k, v in keep:
            setattr(s, k, v)
    size = tmp.stat().st_size
    if size < 400:
        raise RuntimeError('no EXR written for frame %d' % fid)
    if digest:
        import evidence
        sha = evidence.digest(tmp)     # this worker's render, before a copy of a slow chunk can replace it
    out = Path(farm) / 'exr'
    out.mkdir(exist_ok=True)
    shutil.copyfile(tmp, out / ('.%s.%s.exr' % (name, wid)))
    os.replace(out / ('.%s.%s.exr' % (name, wid)), out / (name + '.exr'))
    tmp.unlink(missing_ok=True)
    return (size, sha) if digest else size


def farm_picture(farm, name):
    """The farm's own picture NAME: in farm/plain once a look is applied (farm/out then holds the finished one), else
    in farm/out. The worker judges an extra frame of a shot against the shot's own frames as it rendered them."""
    p = Path(farm) / 'plain' / name
    return p if p.is_file() else Path(farm) / 'out' / name


# ---------------------------------------------------------------- in the scheduler
def _exr(farm):
    n = b = 0
    try:
        for e in os.scandir(Path(farm) / 'exr'):
            if e.name.endswith('.exr') and not e.name.startswith('.'):
                n, b = n + 1, b + e.stat().st_size
    except OSError:
        pass
    return n, b


def _handle(shot, cfg):
    """The extra frames asked for before the first and after the last frame of a shot, as the scheduler reads them
    (sched.py handle_of): the shot's own `handle`, else the config's."""
    try:
        h = shot.get('handle')
        return max(0, int((cfg.get('handle') or 0) if h is None else h))
    except (TypeError, ValueError):
        return 0


def guard(run, farm, contracts, res, cfg, refuse, now=None, free=None, log=print, groups=None):
    """Before the farm opens with the path on: is there room for what it will write? Raises REFUSE (the
    scheduler's Refused: the scene waits) when the file system of the run has less free than the estimate plus the
    margin. Every frame the plan will ask for counts, the extra frames of the shots (config `handle`) too, though
    some of those may never be rendered. Returns the estimate, or None when the path is off or the farm is done."""
    plan = _read(Path(farm) / 'plan.json') if (Path(farm) / 'open').exists() else None
    if not on(cfg) and plan and plan.get('look_after'):
        if now is not None:
            now['stage'] = '6-farm'
        raise refuse('the farm opened without the lens layer: restore film_look before resuming')
    if not on(cfg) or (Path(run) / 'stage' / '6-farm.json').exists():
        return None
    if plan:
        groups = plan['groups']
    if groups is not None:
        own = [int(g['frames']) for g in groups]
        extra = [int(g.get('handle') or 0) for g in groups]
    else:                                                 # as the plan will be written (sched.py stage_farm, farmprice.plan_handles)
        import farmprice
        shots = json.loads(Path(contracts).read_text())['shots']
        picks = len(cfg.get('farm_frames') or [])
        own = [picks or int(s['frames']) for s in shots]
        extra = [0] * len(own) if picks else farmprice.fit_handles(own, [_handle(s, cfg) for s in shots])
    frames = sum(own) + 2 * sum(extra)
    need = frames * int(res[0]) * int(res[1]) * float(cfg.get('film_look_px_bytes', 7.0))
    margin = float(cfg.get('film_look_margin_gb', 10.0)) * 2 ** 30
    have = _exr(farm)[1]
    free = shutil.disk_usage(run).free if free is None else free
    est = dict(frames=frames, extra_frames=2 * sum(extra), need_bytes=int(need), written_bytes=have, free_bytes=int(free), margin_bytes=int(margin))
    gb = 2.0 ** 30
    count = '%d frames%s' % (frames, ' (%d of them extra frames of the shots)' % est['extra_frames'] if est['extra_frames'] else '')
    if free + have < need + margin:
        if now is not None:
            now['stage'] = '6-farm'
        disable = '' if plan or groups is not None else (
            ', or take the path off ("film_look": null in config.json: the farm then renders with the scene\'s own lens layer)')
        raise refuse('the look after the farm needs about %.1f GB for %s (EXR and finished pictures) and %.0f GB must stay free: '
                     'the file system of the run has %.1f GB free' % (need / gb, count, margin / gb, free / gb),
                     resume=['make room on the file system of %s (%.1f GB more)%s, or change film_look_margin_gb / film_look_px_bytes there; then '
                             'python3 %s %s --resume' % (run, (need + margin - free - have) / gb, disable, HERE / 'gate.py', run)])
    log('look after the farm: about %.1f GB for %s, %.1f GB free' % (need / gb, count, free / gb))
    return est


def _variant(run):
    """Is this folder another view of a scene (RUN/variants/NAME, made by variant.py) and not a scene run?"""
    return Path(run).parent.name == 'variants' and (Path(run) / 'ask.json').is_file()


def _receipts(folder):
    """The frames a farm folder holds: {file stem: receipt}."""
    out = {}
    for p in sorted(Path(folder).glob('*.json')):
        r = _read(p)
        if not p.name.startswith('.') and isinstance(r, dict) and 'frame' in r and 'shot' in r:
            out[p.stem] = r
    return out


def _look_text(s, run):
    """The look as the text of a JSON object (None for "none"), and how the record names it."""
    if isinstance(s, dict):
        return json.dumps(s, sort_keys=True), 'in config.json'
    if str(s).lower() == 'none':
        return None, 'none'
    path = Path(s) if os.path.isabs(str(s)) else Path(run) / str(s)
    d = json.loads(path.read_text())
    if not isinstance(d, dict):
        raise ValueError('%s is not a JSON object of look parameters' % path)
    return json.dumps(d, sort_keys=True), str(path)


def warnings(farm):
    """What whoever reads the record should know about the frames the look was applied to."""
    out = []
    for p in sorted((Path(farm) / 'exr').glob('*.json')):
        r = _read(p)
        if isinstance(r, dict) and r.get('lens_nodes_left') and 'view' in r:
            out.append('shot %s kept its own lens layer (%d nodes that are not wired as the kit wires them): lens effects are in its frames twice'
                       % (r.get('shot'), r['lens_nodes_left']))
    return out


def _swap(farm, src, stems, was):
    """Put the finished pictures of SRC into farm/out. What is there goes to farm/plain when it is the farm's own
    picture, else to farm/was/WAS (the look before). Each step is a rename; a pass that was interrupted goes on."""
    farm, src = Path(farm), Path(src)
    plain, aside = farm / 'plain', farm / 'was' / str(was or 'earlier')
    plain.mkdir(exist_ok=True)
    for st in stems:
        for ext in ('.png', '.json'):
            new, cur = src / (st + ext), farm / 'out' / (st + ext)
            if not new.exists():
                continue                                  # moved before the interruption
            if cur.exists():
                keep = plain / (st + ext)
                if keep.exists():
                    aside.mkdir(parents=True, exist_ok=True)
                    keep = aside / (st + ext)
                os.replace(cur, keep)
            os.replace(new, cur)


def resume_swap(farm, cfg, groups):
    """An interrupted exchange can leave the picture and receipt in different folders.
    Finish the journalled moves before admission. Leave the marker for apply until admission succeeds."""
    import lib
    farm = Path(farm)
    prev = _read(farm / 'look.json') or {}
    if prev.get('state') != 'swapping':
        return
    if not on(cfg) or _key(camera(_look_text(spec(cfg), farm.parent)[0], cfg), dict(groups=groups)) != prev.get('pass_key'):      # (the look as the pass got it: with its camera)
        raise lib.QuestionChanged('film look or shots changed during frame publication')
    _swap(farm, prev['src'], prev['stems'], prev.get('was'))
    for stem in prev['stems']:
        if (_read(farm / 'out' / (stem + '.json')) or {}).get('look_id') != prev['look_id']:
            raise lib.QuestionChanged('missing or different look receipt for ' + stem)


def restore(farm, log=print):
    """Take the look off: the farm's own pictures back into farm/out, the finished ones to farm/was/<id>."""
    farm = Path(farm)
    rec = _read(farm / 'look.json') or {}
    plain, aside = farm / 'plain', farm / 'was' / str(rec.get('id') or 'earlier')
    n = 0
    for p in sorted(plain.glob('*.json')) if plain.is_dir() else ():
        for ext in ('.png', '.json'):
            keep, cur = plain / (p.stem + ext), farm / 'out' / (p.stem + ext)
            if not keep.exists():
                continue
            if cur.exists():
                aside.mkdir(parents=True, exist_ok=True)
                os.replace(cur, aside / (p.stem + ext))
            os.replace(keep, cur)
        n += 1
    if n or rec:
        _write(farm / 'look.json', dict(rec, state='restored', restored=n, restored_at=time.time(), finished=str(aside) if n else None))
    log('look after the farm: %d of the farm\'s own pictures are back in %s' % (n, farm / 'out'))
    return n


def _key(text, plan):
    """Which look on which shots. The frames a farm publishes later belong to the same pass."""
    return hashlib.sha256(json.dumps([text, [g.get('sha256') for g in plan['groups']]]).encode()).hexdigest()[:12]


def _ident(text, stems, plan):
    return hashlib.sha256(json.dumps([text, stems, [g.get('sha256') for g in plan['groups']]]).encode()).hexdigest()[:12]


def _report(src, stems):
    """The summary of a pass that finished exactly the frames it was given."""
    rep = _read(Path(src) / 'lensfilm_run.json')
    if not isinstance(rep, dict) or rep.get('frames') != len(stems) or rep.get('missing'):
        held = sum(len(s.get('held') or []) for s in (rep or {}).get('shots') or [])     # a small camera's frames whose exposure history has a hole
        raise RuntimeError('the pass finished %s of %d frames%s' % ((rep or {}).get('frames'), len(stems), ' (%d held back: frames between '
                           'the shot\'s first and them were never metered; they are finished when those have come)' % held if held else ''))
    if any(k not in rep for k in ('look_id', 'neutral', 'shots', 'jobs', 'wall_s', 'cpu_s_per_frame', 'bytes')):
        raise RuntimeError('incomplete lensfilm_run.json')
    return rep


def _meters(farm, src):
    """What the meter of a small camera saw of each frame of its shot (kit/camlike.py, SID.meter.npz) is kept beside
    the EXR frames: frames finished later, or again, get the exposure of the same history. Before the pictures are
    exchanged, so that a scheduler stopped in between starts again with it."""
    for p in sorted(Path(src).glob('*.meter.npz')):
        tmp = Path(farm) / 'exr' / ('.%s.%d' % (p.name, os.getpid()))
        shutil.copyfile(p, tmp)
        os.replace(tmp, Path(farm) / 'exr' / p.name)


def _good(folder, stems, farm_receipts, res):
    """Finished pictures that the farm's evidence does not look at (the extra frames of a shot): each is the frame
    its farm receipt names, a whole picture of the right size, and the file its own receipt describes."""
    import evidence
    same = ('frame', 'shot', 'f', 'blend_sha256')
    for st in stems:
        path, rec, was = Path(folder) / (st + '.png'), _read(Path(folder) / (st + '.json')) or {}, farm_receipts[st]
        evidence.require([rec.get(k) for k in same] == [was.get(k) for k in same] and rec.get('size') == list(res) and path.is_file()
                         and not path.is_symlink() and rec.get('sha256') == evidence.digest(path), 'bad finished picture ' + str(path))
        evidence.png(path, list(res))


def _validate(src, plan, res, stems, frames):
    """Check a candidate before accepting its task or changing the farm."""
    import evidence
    src = Path(src)
    rep = _report(src, stems)
    evidence.farm(src / 'frames', plan['groups'], list(res))
    own = {'%04d' % (1000 * i + f) for i, g in enumerate(plan['groups'], 1) for f in (g.get('pick') or range(1, int(g['frames']) + 1))}
    _good(src / 'frames', [st for st in stems if st not in own], frames, res)
    return rep


def _admit(farm, src, plan, res, rec, stems, was, frames, rep=None):
    """Publish a checked pass. A pass made by hand still needs its checks here."""
    farm, src = Path(farm), Path(src)
    if rep is None:
        rep = _validate(src, plan, res, stems, frames)
    _meters(farm, src)
    files, size = _exr(farm)
    rec = dict(rec, state='applied', look_id=rep['look_id'], neutral=rep['neutral'], frames=rep['frames'], shots=rep['shots'], jobs=rep['jobs'],
               pass_s=rep['wall_s'], cpu_s_per_frame=rep['cpu_s_per_frame'], finished_bytes=rep['bytes'], exr_files=files, exr_bytes=size,
               farm_pictures=str(farm / 'plain'), warnings=warnings(farm), at=time.time())
    _write(farm / 'look.json', dict(rec, state='swapping', stems=stems, src=str(src / 'frames'), was=was))
    _swap(farm, src / 'frames', stems, was)
    _write(farm / 'look.json', rec)
    _told(farm)
    return rec


def _told(farm, error=None):
    """The scene's delivery record (deliver.py) says that the film goes without its look, so that the last line of the
    scene and of its film say it and not only farm/look.json; the sentence goes when a later start applies the look.
    A missing delivery record must not be mistaken for a successful pass."""
    import deliver
    where = Path(farm).parent / 'film'
    if error is None:
        deliver.have('film look', where)
    else:
        deliver.lack('film look', 'the film look was not applied: the film is made from the farm\'s own pictures', error, where)


def _told_later(farm, n=0, error=None):
    """The same for frames that came after the pass (the extra frames of a shot): the ones a later pass could not
    finish stay out of the film, and the scene says so until a later start finishes them."""
    import deliver
    where = Path(farm).parent / 'film'
    if error is None:
        deliver.have('film look of later frames', where)
    else:
        deliver.lack('film look of later frames', '%d extra frames of the shots did not get the film look and are not in the film' % n, error, where)


def _failed(farm, label, error, log, stops=False):
    files, size = _exr(farm)
    rec = dict(state='failed', look=label, error=str(error)[:600], exr_files=files, exr_bytes=size, at=time.time(),
               film='not made: a shot of this scene is filmed by a small camera, and the pass that is that camera failed' if stops else
                    'encoded from what farm/out held before this pass: the farm\'s own pictures, without the scene\'s lens layer and '
                    'without a look, unless a look was applied before')
    log('look after the farm: FAILED, %s:' % ('the scene stops here' if stops else 'the film is made from the farm\'s own pictures'), rec['error'][:300])
    try:
        _write(Path(farm) / 'look.json', rec)
    except OSError:
        pass
    if stops:
        import deliver
        deliver.lack('film look', 'the film is waiting for its camera pass', rec['error'], Path(farm).parent / 'film')
    else:
        _told(farm, rec['error'])
    return rec


CORES, LONGEST = 8, 60.0     # the CPU node this task may land on (supply.py, kind `cpu`): its cores, and a clock that such a node (90 min) still
                             # takes when it is half an hour old (agent.claim leaves a task that may outlast the node to another one)


def minutes(frames, res, cfg):
    """The clock of the pass. More frames at once than the node has cores are no faster, whatever film_look_jobs says."""
    jobs = min(CORES, max(1, int(cfg.get('film_look_jobs', 16))))
    return float(cfg.get('film_look_min') or min(LONGEST, max(15.0, 10.0 + 1.5 * frames * 30.0 * (res[0] * res[1] / 8.3e6) / jobs / 60.0)))


def _camera_inputs(farm, key, stems):
    """Fingerprint the exact inputs of the initial pass, including all frames used by its meter."""
    import evidence
    from lib import QuestionChanged
    try:
        sidecars = set()
        files = {}
        for st in stems:
            receipt = farm / 'out' / (st + '.json')
            sidecars.add(json.loads(receipt.read_bytes())['shot'])
            files[st] = [evidence.digest(receipt), evidence.digest(farm / 'exr' / (st + '.exr'))]
        shots = {sid: evidence.digest(farm / 'exr' / (sid + '.json')) for sid in sorted(sidecars)}
    except (OSError, KeyError, ValueError) as exc:
        raise QuestionChanged('missing input to camera pass') from exc
    return dict(pass_key=key, stems=stems, frames=files, shots=shots)


def _pass(farm, cfg, res, name, ident, text, stems, receipts, task, wait, validate):
    """Return the task that passed, its output folder and the verified report."""
    import lib
    farm = Path(farm)
    jobs = max(1, int(cfg.get('film_look_jobs', 16)))
    request = _read(farm / 'camera.inputs.json') if receipts == farm / 'out' else None
    _write(farm / ('look_%s.frames.json' % ident), request or stems)
    files = [(farm / 'plan.json', 'plan.json'), (farm / ('look_%s.frames.json' % ident), 'frames.json')]
    if text is not None:
        _write(farm / ('look_%s.json' % ident), json.loads(text))
        files.append((farm / ('look_%s.json' % ident), 'look.json'))
    cmd = ('cd ~/work && mkdir -p out/frames && ~/blender/4.5/python/bin/python3.11 ~/kit/lensfilm/lensfilm.py run . --plan plan.json '
           '--exr exr --receipts frames --frames frames.json --out out/frames --reports out --look %s --jobs %d '
           '--before before/attempt-*/out/frames > out/log.txt 2>&1'
           % ('look.json' if text is not None else 'none', jobs))
    (task or lib.code_task)(name, files, cmd, ngpu=0, minutes=minutes(len(stems), res, cfg), ro=['%s:exr' % (farm / 'exr'), '%s:frames' % receipts])
    done = (wait or lib.wait)([name])[name]
    # a pass that ran and failed is run once more (config finish_retry), and its last words are read from the folder
    # of the attempt: `work` does not point there after a failure, so the log this function used to quote was never found.
    # The second try sees the folder of the first one as ~/work/before and takes over the pictures it finished
    import deliver
    name, got, why = deliver.finish(cfg, {0: name}, wait or lib.wait, lambda k: dict(what='the film look'), recs={name: done},
                                    inspect=lambda k, out: validate(out), where=Path(farm).parent / 'film', before='before')[0]
    if got is None:
        raise RuntimeError('the pass ended with %s%s: %s' % (done.get('rc'), ' (no node ran it in time)' if done.get('lost') else '', why))
    return name, lib.C.S / name / 'work' / 'out', got


def aside(farm, log=print):
    """With a look applied, farm/out holds finished pictures and the farm's own are in farm/plain. A picture the farm
    publishes after the pass (the extra frames of a shot come when they come, also after the scene has ended) is the
    farm's own: it goes to farm/plain, so that nobody reads two kinds of picture from farm/out. Renames only; never
    raises. Returns how many pictures were moved. `apply` finishes them later; until then they are missing in
    farm/out, which an extra frame may be."""
    farm, n = Path(farm), 0
    try:
        rec = _read(farm / 'look.json') or {}
        if rec.get('state') != 'applied':
            return 0
        for st, r in _receipts(farm / 'out').items():
            if r.get('look_id') != rec.get('look_id'):
                for ext in ('.png', '.json'):             # the picture first: a receipt alone shows nothing
                    if (farm / 'out' / (st + ext)).exists():
                        os.replace(farm / 'out' / (st + ext), farm / 'plain' / (st + ext))
                n += 1
        if n:
            log('look after the farm: %d pictures the farm published after the pass are set aside in %s' % (n, farm / 'plain'))
    except OSError as e:
        log('look after the farm: pictures published after the pass could not be set aside:', repr(e)[:200])
    return n


def waiting(farm):
    """The frames in farm/plain that have no finished picture in farm/out: {file stem: the farm's receipt}."""
    farm = Path(farm)
    out = _receipts(farm / 'out')
    return {st: r for st, r in _receipts(farm / 'plain').items() if st not in out}


def _later(farm, cfg, res, prev, text, plan, task, wait, log):
    """The look is on and the farm has published since: those pictures are set aside, and the ones with an EXR get
    the same look from one more task of their own. A task that fails leaves them aside and the record as it was."""
    farm = Path(farm)
    try:
        aside(farm, log)
        late = waiting(farm)
        stems = sorted((st for st in late if (farm / 'exr' / (st + '.exr')).is_file()), key=lambda st: late[st]['frame'])
    except OSError as e:
        log('look after the farm: the frames that came after the pass could not be listed:', repr(e)[:200])
        return prev
    if not stems:
        return prev
    ident = _ident(text, stems, plan)
    name, later = 'look_' + ident, dict(prev.get('later') or {})
    import lib
    import deliver

    def validate(src):
        rep = _report(src, stems)
        if rep['look_id'] != prev.get('look_id'):
            raise RuntimeError('the pass applied look %s, the pictures in %s have look %s' % (rep['look_id'], farm / 'out', prev.get('look_id')))
        _good(src / 'frames', stems, late, res)
        return rep

    try:
        t0 = time.time()
        _, src, rep = _pass(farm, cfg, res, name, ident, text, stems, farm / 'plain', task, wait, validate)
        _meters(farm, src)
        files, size = _exr(farm)
        later[name] = dict(state='applied', frames=len(stems), first=late[stems[0]]['frame'], last=late[stems[-1]]['frame'],
                           pass_s=rep['wall_s'], waited_s=round(time.time() - t0, 1), at=time.time())
        rec = dict(prev, frames=int(prev.get('frames') or 0) + len(stems), finished_bytes=int(prev.get('finished_bytes') or 0) + rep['bytes'],
                   exr_files=files, exr_bytes=size, later=later)
        # late pictures are installed under the same journal as the first pass: a stop between two renames is finished at the next start
        _write(farm / 'look.json', dict(rec, state='swapping', stems=stems, src=str(src / 'frames'), was=None))
        _swap(farm, src / 'frames', stems, None)
        log('look after the farm: the same look on %d frames that came after the pass (%s to %s)' % (len(stems), stems[0], stems[-1]))
        _told_later(farm)
    except (lib.QuestionChanged, deliver.RecordError):
        raise
    except Exception as e:
        from lib import QuestionChanged
        if isinstance(e, QuestionChanged) or (_read(farm / 'look.json') or {}).get('state') == 'swapping':
            raise
        if (later.get(name) or {}).get('state') == 'failed':
            return prev                                   # the same task, read again at a later start: said before
        later[name] = dict(state='failed', frames=len(stems), error=repr(e)[:400], at=time.time(),
                           pictures='set aside in %s, not in the film: restore and apply by hand finish them' % (farm / 'plain'))
        rec = dict(prev, later=later)
        log('look after the farm: %d frames that came after the pass stay aside in %s:' % (len(stems), farm / 'plain'), repr(e)[:300])
        _told_later(farm, len(stems), repr(e)[:300])
    _write(farm / 'look.json', rec)
    return rec


def recover_swap(farm):
    """Complete a journalled installation before anyone checks PNG and receipt pairs."""
    farm = Path(farm)
    prev = _read(farm / 'look.json') or {}
    if prev.get('state') == 'swapping':
        _swap(farm, prev['src'], prev['stems'], prev.get('was'))
        prev = {k: v for k, v in prev.items() if k not in ('stems', 'src', 'was')}
        prev['state'] = 'applied'
        _write(farm / 'look.json', prev)
    return prev


def apply(run, farm, cfg, res, task=None, wait=None, log=print, refuse=None):
    """After the farm's frames are admitted and before the film is encoded. Returns the record (RUN/farm/look.json),
    or None when the path is off. Changed questions propagate. A failed pass leaves farm/out as the farm wrote it;
    where a shot is filmed by a small camera it also stops the scene (REFUSE is the scheduler's error for a scene
    that waits; without it a RuntimeError), because the farm left that camera's exposure out of the render.
    Called again when the look is already on (a later start of the scheduler, `more`), it finishes only the frames
    the farm has published since: the extra frames of a shot."""
    from lib import QuestionChanged
    manifest = Path(farm) / 'camera.inputs.json'
    frozen = None
    if manifest.exists():
        frozen = _read(manifest)
        if not on(cfg) or not isinstance(frozen, dict) or not frozen.get('stems'):
            raise QuestionChanged('camera pass disabled or lost its input record')
    if not on(cfg):
        if (_read(Path(farm) / 'plan.json') or {}).get('look_after'):
            raise QuestionChanged('film_look disabled after the farm opened without its lens layer')
        return None
    import lib
    import deliver
    farm, label = Path(farm), str(spec(cfg))[:200]
    required = bool(frozen)
    text = False
    try:
        prev = recover_swap(farm)
        text, label = _look_text(spec(cfg), run)
        text = camera(text, cfg)
        plan = json.loads((farm / 'plan.json').read_text())
        key = _key(text, plan)
        if frozen and frozen.get('pass_key') != key:
            raise QuestionChanged('camera look or farm plan changed')
        if prev.get('pass_key') == key and prev.get('state') == 'restored':
            return prev                                   # taken off by hand: it stays off
        if prev.get('pass_key') == key and prev.get('state') == 'applied':
            _told(farm)
            return _later(farm, cfg, res, prev, text, plan, task, wait, log)      # a restart of the scheduler, or frames that came later
        frames = _receipts(farm / 'out')                  # every frame that is published now, the extra frames of a shot among them
        stems = frozen['stems'] if frozen else sorted(frames, key=lambda st: frames[st]['frame'])
        if frozen and frozen != _camera_inputs(farm, key, stems):
            raise QuestionChanged('camera pass inputs changed')
        ident = _ident(text, stems, plan)
        gone = [st for st in stems if not (farm / 'exr' / (st + '.exr')).is_file()]
        shots = sorted({frames[st]['shot'] for st in stems})
        nojson = [s for s in shots if not (farm / 'exr' / ('%s.json' % s)).is_file()]
        # Missing inputs can prevent the camera manifest itself being written.
        # A farm render without the exposure layer is still unsafe in that case.
        import camkind
        scene = Path(run)
        if _variant(scene):
            scene = scene.parent.parent
        declared = camkind.kinds_of(scene / 'hand/contracts.json')
        expected = {s for s in shots if s.upper() in declared}
        setting = (_read_text(text) or {}).get('camera')
        required = required or bool(expected) or setting is not None
        carried = {s for s in shots if (_read(farm / 'exr' / (s + '.json')) or {}).get('camlike')}
        required = required or bool(carried)
        # A named override can supply the camera itself (camlike.after).
        override = setting.get('kind') if isinstance(setting, dict) else setting
        if expected - carried and override not in camkind.KINDS:
            raise RuntimeError('missing camera settings for ' + ', '.join(sorted(expected - carried)))
        if not stems or gone or nojson:
            raise RuntimeError('%d of %d frames have no EXR in %s%s' % (len(gone), len(stems), farm / 'exr',
                                                                      '; no view settings for ' + ', '.join(nojson) if nojson else ''))
        if not frozen and required:
            # Record the frame set before handing out a task. Any later handles go through _later.
            if prev.get('state') == 'applied':
                raise QuestionChanged('camera requested after an earlier pass was applied')
            frozen = _camera_inputs(farm, key, stems)
            _write(manifest, frozen)
        if frozen and (_read_text(text) or {}).get('camera') == 'off':
            if carried:                                   # their layer was left out of the render: "off" would deliver them as lit
                raise RuntimeError('"film_look_camera" is off, and %s filmed by a small camera whose exposure only this pass gives'
                                   % ', '.join(sorted(carried)))
        name, t0 = 'look_' + ident, time.time()
        name, src, rep = _pass(farm, cfg, res, name, ident, text, stems, farm / 'out', task, wait,
                               lambda out: _validate(out, plan, res, stems, frames))
        if frozen and frozen != _camera_inputs(farm, key, stems):
            raise QuestionChanged('camera pass inputs changed while it ran')
        rec = _admit(farm, src, plan, res, dict(id=ident, pass_key=key, look=label, task=name, waited_s=round(time.time() - t0, 1)), stems,
                     prev.get('id') if prev.get('state') == 'applied' else None, frames, rep)
        log('look after the farm: %s on %d frames in %.0f s (%.1f s of one core a frame); the farm\'s pictures are in %s' % (
            'display transform only' if rec['neutral'] else 'look ' + rec['look_id'], rec['frames'], rec['pass_s'], rec['cpu_s_per_frame'], farm / 'plain'))
        return rec
    except (lib.QuestionChanged, lib.release.Mismatch, deliver.RecordError):
        raise
    except BaseException as e:
        if isinstance(e, QuestionChanged) or not isinstance(e, (Exception, SystemExit)):
            raise                                         # the scheduler is being stopped: the next start goes on
        if (_read(farm / 'look.json') or {}).get('state') == 'swapping':
            restore(farm, log)                            # never a film of two kinds of picture; if this fails too, the scene stops here
        rec = _failed(farm, label, repr(e), log, stops=required or manifest.exists())
        if required or manifest.exists():
            # A shot that is filmed by a small camera is not that shot without it: the film is not encoded from frames
            # no camera finished. A normal resume reuses even failed completions.
            hint = ' ' + BY_HAND % run if frozen else ''
            raise (refuse or RuntimeError)('the camera pass after the farm failed, and the film is not made from frames no camera finished: %s%s'
                                           % (repr(e)[:300], hint)) from e
        return rec


def more(run, farm, cfg, res, task=None, wait=None, log=print):
    """At the end of the scene: the extra frames that came while the film was made get the look that is on, by
    one more task. Does nothing unless a look is applied (a pass that failed is not tried again here)."""
    if on(cfg) and (_read(Path(farm) / 'look.json') or {}).get('state') == 'applied':
        return apply(run, farm, cfg, res, task, wait, log)
    return None


def note(run, farm, cfg, log=print):
    """After stage 7-film: what the path did, under `look` in that stage's record. Pictures the farm published
    since the last pass are set aside first (aside), and the record counts the frames that wait for the look.
    Never raises."""
    try:
        aside(farm, log)
        rec = _read(Path(farm) / 'look.json')
        if not on(cfg) and not rec:
            return None
        rec = dict(rec or dict(state='nothing done'), key=str(spec(cfg))[:200] if on(cfg) else None)
        if rec.get('state') == 'applied' and (Path(farm) / 'plain').is_dir():
            rec['waiting'] = len(waiting(farm))           # frames in farm/plain without a finished picture: the next apply finishes them
        stage = Path(run) / 'stage' / '7-film.json'
        cur = _read(stage)
        if isinstance(cur, dict) and cur.get('look') != rec:
            cur['look'] = rec
            _write(stage, cur)
        return rec
    except Exception as e:
        log('look after the farm: not noted:', repr(e)[:300])
        return None


# ---------------------------------------------------------------- by hand
BY_HAND = ('A resume reuses ended tasks, so it does not try the pass again. For a transient failure on unchanged inputs, run the Blender Python on '
           'lookfarm.py apply %s (--jobs: the cores of the node) before resuming: it finishes the pass this run asked for.')


def frame_size(run, cfg):
    """The size of the frames in RUN/farm for a pass made by hand: the size the folder's own scheduler checks its pass
    with. A scene run says it in its contract or its config. Another view of a scene (RUN/variants/NAME, variant.py)
    has neither and may be smaller than the scene it was made from, so its size is read from its own plan.json and
    never from the scene's. Asked before a picture is made: a pass that could not be checked at its end is not begun."""
    run = Path(run)
    if _variant(run):
        res, where = (_read(run / 'plan.json') or {}).get('resolution'), 'plan.json ("resolution")'
    else:
        res, where = (_read(run / 'hand' / 'contracts.json') or {}).get('resolution') or cfg.get('res'), 'hand/contracts.json ("resolution") or config.json ("res")'
    if not (isinstance(res, list) and len(res) == 2 and all(type(x) is int and x > 0 for x in res)):
        raise SystemExit('%s does not say the size of its frames in %s: nothing was done' % (run, where))
    return res


def by_hand(run, look, jobs, log=print):
    """A look on the EXR frames of a run whose farm is done, outside the scheduler: kit/lensfilm runs in this process
    (Blender's Python), the same check and the same exchange of pictures follow. look None: the look of the run's
    config, on the very frames a camera pass was asked for (farm/camera.inputs.json), so that the scheduler finds its
    own pass done when it goes on. Pictures that the run's tasks for this pass, or this command before, finished are
    taken over."""
    sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(HERE / 'kit' / 'lensfilm'))
    import lensfilm
    run = Path(run).resolve()
    farm = run / 'farm'
    cfg = _read(run / 'config.json') or {}
    res = frame_size(run, cfg)
    prev = _read(farm / 'look.json') or {}
    if prev.get('state') == 'swapping':
        raise SystemExit('the scheduler was exchanging pictures when it stopped: start it again first (%s)' % (farm / 'look.json'))
    going = [p for sub in ('todo', 'run') for p in sorted((run / 'q' / sub).glob('c_look_*'))
             if not (run / 'q' / 'done' / (p.name[2:].partition('.json')[0] + '.json')).exists()]
    if going:                                        # it would find other pictures under its hands when it ends
        raise SystemExit('a pass of this run has not ended yet: wait for it, or remove %s when no node works on it any more. Nothing was done' % going[0])
    text, label = _look_text((spec(cfg) or 'none') if look is None else look, run)
    text = camera(text, cfg)
    plan = json.loads((farm / 'plan.json').read_text())
    key = _key(text, plan)
    frames = _receipts(farm / 'out')
    stems = only = sorted(frames, key=lambda st: frames[st]['frame'])
    asked = _read(farm / 'camera.inputs.json') or {}
    if asked.get('pass_key') == key and prev.get('state') != 'applied':
        # the pass the scheduler asked for and did not get: the frames its record names and no others (a small camera's
        # exposure follows them), as long as they are what they were
        if asked != _camera_inputs(farm, key, asked['stems']):
            raise SystemExit('the frames of the camera pass are not the ones it was asked for (%s): nothing was done' % (farm / 'camera.inputs.json'))
        stems, only = asked['stems'], asked
    ident = _ident(text, stems, plan)
    src = farm / ('byhand_' + ident)
    t0 = time.time()
    lensfilm.run(run, lensfilm.load_look(text), jobs, out=src / 'frames', reports=src, only=only,
                 before=[src / 'frames'] + sorted((run / 's').glob('look_*/attempt-*/out/frames')))      # (a pass over other frames, too: each picture says what it is made of)
    rec = _admit(farm, src, plan, res, dict(id=ident, pass_key=key, look=label, task='by hand', waited_s=round(time.time() - t0, 1)), stems,
                 prev.get('id') if prev.get('state') == 'applied' else None, frames)
    log('look %s on %d frames; the scene\'s own film and a film cut from this scene are not made again by this' % (rec['look_id'], rec['frames']))
    return rec


def main(argv):
    if len(argv) < 2 or argv[0] not in ('status', 'restore', 'apply'):
        print(__doc__)
        return 2
    run = Path(argv[1]).resolve()
    if argv[0] == 'status':
        rec = _read(run / 'farm' / 'look.json')
        files, size = _exr(run / 'farm')
        late = [st for st, r in _receipts(run / 'farm' / 'out').items() if (rec or {}).get('state') == 'applied' and r.get('look_id') != rec.get('look_id')]
        print(json.dumps(dict(key=spec(_read(run / 'config.json') or {}), record=rec, exr_files=files, exr_bytes=size,
                              not_finished_in_out=sorted(late), waiting_in_plain=sorted(waiting(run / 'farm'))), indent=1))
    elif argv[0] == 'restore':
        restore(run / 'farm')
    else:
        look = argv[argv.index('--look') + 1] if '--look' in argv else None
        jobs = int(argv[argv.index('--jobs') + 1]) if '--jobs' in argv else 4
        by_hand(run, look, jobs)
    return 0


if __name__ == '__main__':
    import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
    sys.exit(main(sys.argv[1:]))
