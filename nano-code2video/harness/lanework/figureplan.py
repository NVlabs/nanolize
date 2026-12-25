# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The optional figure question at hand-over and when a revision asks for a person.

The library and kit are checked where the scheduler sees them. Inside a production session
the same question runs against ~/assets and ~/kit. Leave the ordinary people lane alone.
"""
import json
from pathlib import Path

import c2vtree
import kits


def on(cfg):
    return kits._set((cfg or {}).get('figure_kit', False))


def note(name, cfg):
    if name not in ('LEAD.md', 'SOLO.md', 'TAKESOLO.md') or not on(cfg):
        return ''
    import lanes
    choices = []
    if lanes.flag(cfg, 'people'):
        choices.append('recorded silhouettes')
        if kits._set(cfg.get('assets')):
            choices.append('the dressed adult')
    if kits._set(cfg.get('operator_kit')):
        choices.append('the seated operator')
    return ('\n\n**Plan each human figure.** Read `~/kit/cards/figure.md` and try its question before fixing '
            'a lens, a duration or the positions of things a hand must reach. This scene allows %s. '
            'Give each captured person a `figure` in its role. Put seated work in `figures` by package. '
            'The hand-over checks them. Keep each body, both hands and their contacts with one author. '
            'If a view cannot be made, say why and change the staging only where the brief allows it.\n'
            % (', '.join(choices) or 'none of the figure tools'))


def _sources(kit, cfg, seated=False):
    import lanerun
    assets = lanerun.assets_dir(cfg)
    if not (kit / 'people/routing.py').is_file():
        raise ValueError('the kit of this run has no figure planner')
    # The scheduler runs its own Python. Do not import code from a scene's custom kit
    # or approve a layout against a different planner from the one its sessions use.
    own = c2vtree.ROOT / 'kit'
    if kit.resolve() != own:
        files = ['people/routing.py']
        if seated:
            files += ['operate/' + p + '.py' for p in ('__init__', 'feasible', 'body', 'plan')]
        for rel in files:
            if (kit / rel).read_bytes() != (own / rel).read_bytes():
                raise ValueError('the scene kit and scheduler have different figure planners in ' + rel)
    return dict(kit=kit, library=assets / 'mocap', hand=assets / 'closeup/hand_hm08_L.npz')


def _allowed(report, cfg):
    if not report['ok']:
        raise ValueError(report['why'])
    if report['stack'] == 'dressed' and not kits._set(cfg.get('assets')):
        raise ValueError('the dressed figure needs assets for the CC0 body and hands')


def _operators(cc, kitx):
    """Every target that calls for the operator kit needs its layout before a builder gets it.
    A recorded person may be clothed too. Its target names the role, which already has a plan."""
    offers = [g for k in kits.declared(kitx) if k['name'] == 'operate' for g in k['gives']]
    roles = cc.get('people', {}).get('roles', [])
    for shot in cc['shots']:
        recorded = ['PEOPLE_%s_' % r['id'] for r in roles if not r.get('shots') or shot['id'] in r['shots']]
        for t in shot.get('targets', []):
            if not any(kits.matches(g, t.get('risk'), t.get('what', '')) for g in offers):
                continue
            part = t.get('part', '')
            if any((part + '_').startswith(prefix) for prefix in recorded):
                continue
            if part.split('_', 1)[0].upper() not in cc.get('figures', {}):
                return '%s: %s calls for an operator plan in figures by package id, or a recorded PEOPLE_<id> target' % (
                    shot['id'], part or t.get('what'))


def contract(path, cc, cfg, kitx, handle, regions):
    """Refuse the lead's hand-over with a reason the next try can use. Check after shot lengths settle."""
    if not on(cfg):
        if any('figure' in r for r in cc.get('people', {}).get('roles', [])):
            return 'a role with a figure request needs figure_kit'
        return
    from kit.people import routing
    import lanes
    who = 'figure plan'
    try:
        raw = json.loads(Path(path).read_text())
        if raw.get('people') is not None or cfg.get('people_brief'):
            if not lanes.flag(cfg, 'people'):
                raise ValueError('captured figures need people on in this scene')
            roles = cc.get('people', {}).get('roles', [])
            if not roles or len(roles) != len(raw['people']['roles']):
                raise ValueError('give every person a role id, a place and shots kept in this scene')
            ids = set()
            for role in roles:
                if not isinstance(role['id'], str):
                    raise ValueError('give each role a text id')
                who = role['id']
                if who in ids:
                    raise ValueError('duplicate person id')
                ids.add(who)
                shots = [s for s in cc['shots'] if not role.get('shots') or s['id'] in role['shots']]
                report = routing.cast(role, **_sources(kitx, cfg), frames=max(s['frames'] + handle(s) for s in shots))
                _allowed(report, cfg)
                if report['kind'] == 'clip' and role['figure'].get('at', 1) <= max(map(handle, shots)):
                    raise ValueError('choose a later first frame (at) to cover the leading handle')
                role.update(stack=report['stack'], limits=report['limits'])
        if 'figures' in raw:
            who = 'figures'
            if not isinstance(raw['figures'], dict):
                raise ValueError('give seated requests by package id')
            cc['figures'] = {}
            for who, q in raw['figures'].items():
                if not who.strip() or (regions and who not in {r['id'] for r in regions}):
                    raise ValueError('use the package id of the builder responsible for the seated figure')
                report = routing.route(q, **_sources(kitx, cfg, seated=True))
                _allowed(report, cfg)
                if report['stack'] != 'operate':
                    raise ValueError('place captured figures in people.roles')
                if not kits._set(cfg.get('operator_kit')):
                    raise ValueError('seated work needs operator_kit')
                cc['figures'][who] = dict(request=q, plan=report)
        if kits._set(cfg.get('operator_kit')):
            return _operators(cc, kitx)
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as e:
        return '%s: %s' % (who, e)


def revision(note, cfg, ns, shot):
    """One actor per hint. Reuse the delivered look when the note changes just the action."""
    from kit.people import routing
    asked = note['people']
    try:
        q = json.loads(asked)
        if not isinstance(q, dict) or not isinstance(q.get('id'), str) or not q['id'].strip():
            raise ValueError('give the figure request as JSON with its role id')
        who = q.pop('id')
        old = ns['read_json'](Path(ns['HAND']) / 'contracts.json', {}) or {}
        for r in (old.get('people') or {}).get('roles', []):
            if r.get('id') == who:
                for k in ('height', 'build', 'wear', 'tint', 'tone'):
                    if k in r.get('figure', {}):
                        q.setdefault(k, r['figure'][k])
        extra = ns['handle_of'](shot) if shot else 0
        report = routing.route(q, **_sources(Path(ns['KITX']), cfg), frames=note.get('length', 1) + extra)
        _allowed(report, cfg)
        if report['stack'] == 'operate':
            raise ValueError('a people hint can only revise a recorded performance')
        if report['kind'] == 'clip' and q.get('at', 1) <= extra:
            raise ValueError('at must leave room for the leading handle')
        return dict(asked=asked, state='on', request=dict(id=who, figure=q), plan=report)
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as e:
        return dict(asked=asked, state='refused', why=str(e))


def _found(req, stack, rep):
    seen = [f for f in rep.get('figures') or [] if isinstance(f, dict) and f.get('role') == req['id']]
    return (len(seen) == 1 and seen[0].get('stack') == stack and seen[0].get('figure') == req['figure']
            and seen[0].get('action') == req['figure']['action'] and seen[0].get('in_frame'))


def missing(cc, sid, rep):
    """A missing actor has no problems in a check of the actors actually present."""
    return ['%s: the planned figure and action were not found in frame' % r['id']
            for r in cc.get('people', {}).get('roles', [])
            if 'figure' in r and r.get('stack') and (not r.get('shots') or sid in r['shots']) and not _found(r, r['stack'], rep)]


def changed(pp, block, rep):
    """A bystander in the delivered file cannot stand in for the person the revision asked for."""
    if 'request' not in pp:
        # No plan was made: the switch is off. The kit would build a role with a figure request all the same,
        # so the revision's block gets the answer the lead's contract gets at the hand-over.
        if any('figure' in r for r in block['roles']):
            return 'a role with a figure request needs figure_kit'
        return
    req = pp['request']
    roles = block['roles']
    if len(roles) != 1 or roles[0]['id'] != req['id'] or roles[0].get('figure') != req['figure']:
        return 'the role in PEOPLE differs from the planned figure'
    if not _found(req, pp['plan']['stack'], rep):
        return 'the planned figure and action were not found in frame'
