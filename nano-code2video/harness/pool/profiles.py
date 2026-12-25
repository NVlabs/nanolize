# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Expand a launch profile once, before checking and pinning the run. A restart reads ordinary settings."""
import json
import math

from fileio import is_json_number
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
from runnames import FILM


# Keep the bounds next to the switches. These are the limits in deliver, closure and pilots.
MASTERS = dict(master_peak='fix', master_peak_tries=2, master_peak_most_db=3.0)
CLOSE = dict(pilot_close_render=True, pilot_probe_min=6, pilot_render_min=15)
TEAM = dict(closure='act', closure_rounds=1, closure_sessions=2, closure_drop=2, closure_triage_min=8,
            pilot_optical=True, real_check='notes')


def scene_settings(settings):
    if settings.get('mode') == 'solo' and not settings.get('adopt'):
        return {**MASTERS, **settings}
    scene = {**MASTERS, **CLOSE, 'selfcheck': True}
    if not settings.get('adopt'):
        scene.update(TEAM)
    scene.update(settings)

    # The wait starts at the lock. Allow the probe and then its judges their full clocks, plus
    # one poll (pilots.close_look sleeps ten seconds between looks). Round up to whole minutes.
    clocks = [scene['pilot_probe_min'], scene['pilot_render_min'] if scene['pilot_close_render'] else 0,
              scene.get('judge_min', 6)]
    if not all(is_json_number(n) and n >= 0 and math.isfinite(60 * n) for n in clocks):
        raise ValueError('pilot_probe_min, pilot_render_min and judge_min must be finite nonnegative minutes')
    wait = math.ceil(sum(clocks) + 10 / 60)
    first = scene.setdefault('pilot_close_wait_min', wait)
    if not is_json_number(first) or first < 0 or not math.isfinite(60 * first):
        raise ValueError('pilot_close_wait_min must be finite nonnegative minutes')
    if scene.get('closure') == 'act':
        scene.setdefault('closure_wait_min', wait)
    return scene


def expand(cfg, script, profile):
    """Return the name and the settings for config.json. Only the run being launched takes a profile."""
    name = profile if profile is not None else cfg.get('profile', 'base')
    if name not in ('base', 'film'):
        raise ValueError('profile must be base or film')
    cfg.pop('profile', None)
    for key in ('scene_cfg', 'graphic_cfg'):
        if isinstance(cfg.get(key), dict) and 'profile' in cfg[key]:
            raise ValueError('put profile at the top level, outside ' + key)
    if name == 'base':
        return name, cfg
    if script == 'sched.py':
        return name, scene_settings(cfg)
    if script != FILM:
        raise ValueError('the film profile is for sched.py and film.py')
    if not isinstance(cfg.get('scene_cfg', {}), dict):
        raise ValueError('scene_cfg must be an object')
    # film.stage_scenes overlays graphic_cfg on scene_cfg. Its explicit overrides win there too.
    film = {**MASTERS, 'edit_wait_min': 0, 'timeline': True, **cfg}
    scene = scene_settings(cfg.get('scene_cfg', {}))
    if film.get('adopt'):
        # Revision.carried can otherwise restore an old pilots="off" or qc=false after this launch
        # has accepted a different list. Spell out the defaults the profile relies on in a continuation.
        scene = dict(dict(finish_retry=1, qc=True, qc_act='off', qc_wait_min=10, judge_min=6, fix_keep=.9,
                          pilot_close=scene.get('pilots', 'report'), pilot_close_judges=3, pilot_probe=True,
                          revise_close='report'), **scene)
    film['scene_cfg'] = scene
    return name, film


def delivery_off(settings):
    import deliver
    import qcact
    off = {}
    if not deliver.retries(settings):
        off['finish_retry'] = 'no second try of a failed delivery task'
    if deliver.mode(settings, log=lambda *a: None) != 'fix':
        off['master_peak'] = 'no repair of a master over its ceiling'
    elif not deliver.most_db(settings) or int(settings.get('master_peak_tries', 2)) <= 0:
        off['master_peak'] = 'no gain or no retries after encoding'
    if qcact.mode(settings) != 'act':
        off['qc_act'] = 'no action on quality findings' if settings.get('qc', True) else 'qc is disabled'
    return off


def scene_off(settings, research=False):
    """Name the checks which can change a decision or reach an author in this kind of scene."""
    import closure
    import lanes
    import pilots
    import qcact
    import realcheck
    from pathlib import Path

    off = delivery_off(settings)
    adopt = settings.get('adopt')
    solo = settings.get('mode') == 'solo' and not adopt
    if 'qc_act' not in off:
        qc = qcact.settings(settings)
        if not qc['wait']:
            off['qc_wait_min'] = 'no wait for the quality check of the farm frames'
        if not (solo or adopt or qc['early_wait']):
            off['qc_early_wait_min'] = 'no wait for the preview check of a long take before fixes'
        if adopt or settings.get('film_look') or lanes.any_on(settings) or not qc['again']:
            off['qc_again'] = 'no automatic rerender with adoption, a film look, a lane or zero frames'
    if settings.get('sound') == 'follow' and settings.get('sound_silent_ok'):
        off['sound_silent_ok'] = 'the clip may go out without its requested sound'
    if settings.get('data'):
        if not settings.get('motion_review'):
            off['motion_review'] = 'simulation data can freeze without a motion vote'
        if settings.get('sim_fallback'):
            off['sim_fallback'] = 'provisional motion may go through when no simulation passes'
    if solo:
        return off                                   # no team fix or revision stage
    if 'fix_keep' in settings and settings['fix_keep'] <= 0:
        off['fix_keep'] = 'a fix or revision may lose all the visible pieces'
    if not settings.get('selfcheck'):
        off['selfcheck'] = 'authors are not asked for a final check'
    close = (pilots.on(settings, 'close') and int(settings.get('pilot_close_judges', 3)) > 0
             and settings.get('judge_min', 6) > 0 and settings.get('pilot_close_wait_min', 10) > 0)
    probe = settings.get('pilot_probe', True)
    if not (close and probe and settings.get('pilot_close_render') and settings.get('pilot_render_min', 15) > 0):
        off['pilot_close_render'] = 'no window renders for the close look'
    if adopt:
        off['closure'] = 'a continued scene uses revise_close instead'
        off['real_check'] = 'the photograph check skips a continued scene'
        if settings.get('revise_close') != 'gate' or not close:
            off['revise_close'] = 'no close-look veto on a revision'
        elif not settings.get('fable', True) or settings.get('no_codex'):
            off['revise_close'] = 'the veto needs two judge families'
        return off
    if (settings.get('r2_guard') or 'both') not in ('both', 'pieces') or ('r2_keep' in settings and settings['r2_keep'] <= 0):
        off['r2_guard'] = 'no refusal for a package diminished in the second build'
    minutes, scale = settings.get('fix_min', 10), float(settings.get('time_scale', 1))
    if (round(minutes * scale) if scale != 1 else minutes) <= 0:
        off['fix_min'] = 'no author time to act on the review'
    if closure.mode(settings) != 'act':
        off['closure'] = 'no action on the ledger'
    else:
        if not settings.get('closure_triage_min', 8):
            off['closure'] = 'zero minutes for triage'
        elif 'fix_min' in off or not settings.get('closure_wait_min', 10):
            off['closure'] = 'no fix time or no wait for the second look'
        if not settings.get('closure_sessions', 2):
            off['closure_sessions'] = 'no additional author sessions for open findings'
        if not settings.get('closure_rounds', 1):
            off['closure_rounds'] = 'no additional round of fixing after a rejection'
    if not (pilots.on(settings, 'targets') and probe and settings.get('pilot_optical')):
        off['pilot_optical'] = 'no with-and-without renders for optical targets'
    if settings.get('real_check') != 'notes':
        off['real_check'] = 'no photograph notes for the authors'
    elif not research and (settings.get('ref') or not settings.get('research')):
        pack = settings.get('ref')
        if not pack or len(realcheck.pack_pictures(Path(pack) / 'img')) < realcheck.MIN_PHOTOS:
            off['real_check'] = 'no pack with at least %d pictures' % realcheck.MIN_PHOTOS
    return off


def checks_off(settings, script):
    import editsafe
    if script == 'sched.py':
        off = scene_off(settings)
        if not settings.get('adopt') and not editsafe.on(settings):
            off['shot_readings'] = 'no lock check of registered readings'
        return off
    if script != FILM:
        raise ValueError('preflight is for sched.py and film.py')
    import lanerun
    import lanes
    import revfilm
    film = dict(settings, **revfilm.film_cfg(settings))
    off = delivery_off(film)
    if not editsafe.sources_on(film):
        off['edit_wait_min'] = 'edit sources are not frozen'
    elif not is_json_number(film['edit_wait_min']) or film['edit_wait_min'] < 0:
        raise ValueError('edit_wait_min must be finite nonnegative minutes')
    if film.get('allow_partial_film') is True:
        off['edit_sources'] = 'a partial film skips the checks of delivered frames and live edit sources'
    if not film.get('timeline'):
        off['timeline'] = 'no check of named moments'
    if not editsafe.film_on(film):
        off['timeline_runs'] = 'no check of reading order across cuts'
    scene = dict(film.get('scene_cfg') or {})
    if film.get('adopt'):
        scene['adopt'] = film['adopt']              # the continued scenes, not sequences made anew
    if film.get('no_codex'):
        scene['no_codex'] = True
    if film.get('nolimit'):
        scene['time_scale'] = film.get('time_scale', 1.0)   # stage_scenes sets the team's clock
    built = dict(scene, **lanerun.scene_cfg(film, dict(kind='set')))
    off.update({'scene_cfg.' + k: v for k, v in scene_off(built, film.get('research')).items()})
    if film.get('graphic') or lanes.film_updates(film):
        graphic = {**scene, 'mode': 'solo', **(film.get('graphic_cfg') or {})}
        graphic.update(lanerun.scene_cfg(film, dict(kind='graphic')))
        for k, v in scene_off(graphic, film.get('research')).items():
            if off.get('scene_cfg.' + k) != v:
                off['graphic_cfg.' + k] = v
    return off


def lines(record):
    return ['Profile %s. Checks off: %s' % (record['profile'], ', '.join(record['accept_off']) or 'none')] + [
        '  %s: %s' % (k, reason) for k, reason in sorted(record['off'].items())]


def preflight(cfg, script, name):
    """A waiver belongs to this launch only. Keep it out of settings a later revision can inherit."""
    for key in ('scene_cfg', 'graphic_cfg'):
        if isinstance(cfg.get(key), dict) and 'accept_off' in cfg[key]:
            raise ValueError('put accept_off at the top level, outside ' + key)
    if name == 'base' and 'accept_off' not in cfg:
        return None
    accepted = cfg.pop('accept_off', [])
    if not isinstance(accepted, list) or not all(isinstance(k, str) for k in accepted):
        raise ValueError('accept_off must be a list of check names')
    off = checks_off(cfg, script)
    record = dict(profile=name, accept_off=sorted(off), off=off)
    if sorted(accepted) != sorted(off):
        raise ValueError('\n'.join(lines(record) + ['To run with exactly these checks off set "accept_off": ' + json.dumps(sorted(off))]))
    return record
