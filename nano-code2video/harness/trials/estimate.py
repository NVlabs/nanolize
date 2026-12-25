#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a trial scene will use, worked out from what an archived scene used, with the arithmetic shown.

    python3 trials/estimate.py CONFIG.json [CONFIG.json ...] [--packages N] [--prices JSON] [--gpu-usd 3.29]

The baseline is trials/baseline_booth.json: the scene `booth` of round 3 as usage.py counted it, per role. Each role
is scaled by the number its sessions grow with (packages, shots, candidates per shot, pairs to compare), read from
the config; a key the config leaves out has the default of the programs (read from them by configref.py).

  --packages N   the number of packages; the lead decides it, the config only gives the most (`max_packages`),
                 which is what the estimate takes when this is not given: an upper bound
  --prices JSON  {"input": $, "cached_input": $, "output": $} per million Codex tokens; the default is what the cost
                 report of the film of 2026-12-19 used. Fable is counted in dollars as its CLI reported them.
  --gpu-usd X    dollars per GPU hour (the same report: 3.29)

What the estimate cannot know, and says so in its output: how many packages the lead makes; how the judge calls of
the new report-only steps (cold reading of the plan, close looks, control twins) add up, for which it adds a flat
allowance; how long a frame of a new subject renders. It is a number to decide a start with, not a forecast.
Standard library only; it reads files and starts nothing."""
import ast
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import configref  # noqa: E402

PRICES = dict(input=8.0, cached_input=0.40, output=40.0)
INLINE = 0.109 / 0.209        # a Claude judge with its pictures inline against one that opens them with Read (measured by the judge smoke test)
NEW_FABLE, NEW_CODEX = 0.15, 0.02   # allowance for the report-only steps the baseline did not have: share of the judge cost, share of the Codex tokens
BLUR = 2.7                          # a frame with motion blur against one without (kit/AGENTS.md, measured on this GPU)


def default(found, key, fallback):
    e = found.get(('config', key))
    try:
        return ast.literal_eval(e['default'])
    except Exception:
        return fallback


def drivers(cfg, found, packages=None):
    get = lambda k, fb: cfg[k] if k in cfg else default(found, k, fb)
    variants = get('look_variants', None)
    return dict(shots=get('max_shots', 3), cands=get('shot_cands', 2), dp=get('dp', 0), surface=get('surface', 0), motion=get('motion', 0),
                variants=(len(variants) if variants else 3) if get('look_pass', False) else 0,
                packages=packages or get('max_packages', 14), research=bool(get('research', False)),
                hero_second=1 if get('hero_second', 'claude') == 'claude' and get('fable', True) else 0,
                frames=get('frames_total', None) or get('frames', 0), judge_inline=bool(get('judge_inline', True)), fable=bool(get('fable', True)),
                shutter=get('shutter', 0), handle=int(get('handle', 0) or 0))


def units(d):
    pairs = lambda n: n * (n - 1) // 2
    return {'one': 1, 'research': int(d['research']), 'hero_second': d.get('hero_second', 1), 'packages': d['packages'], 'dp': d['dp'], 'surface': d['surface'],
            'motion': d['motion'], 'shots': d['shots'], 'shots*cands': d['shots'] * d['cands'], 'shots*pairs(cands)': d['shots'] * pairs(d['cands']),
            'shots*pairs(dp)': d['shots'] * pairs(d['dp']), 'shots*pairs(surface+1)': d['shots'] * pairs(d['surface'] + 1) if d['surface'] else 0,
            'shots*pairs(motion+1)': d['shots'] * pairs(d['motion'] + 1) if d['motion'] else 0, 'shots*variants': d['shots'] * d['variants']}


def estimate(cfg, base, found, packages=None, prices=PRICES, gpu_usd=3.29, out=print):
    d = drivers(cfg, found, packages)
    b = dict(base['config'], hero_second=1)
    ub, ut = units(b), units(d)
    out('  the scene: %d shots, %d frames, %d candidates per shot, %d camera proposals, %d surface and %d motion passes, %d finishes, at most %d packages, research %s'
        % (d['shots'], d['frames'], d['cands'], d['dp'], d['surface'], d['motion'], d['variants'], d['packages'], 'on' if d['research'] else 'off'))
    out('  the baseline: %d shots, %d frames, %d candidates, %d packages' % (b['shots'], b['frames'], b['cands'], b['packages']))
    out('  %-22s %-24s %7s  %10s %10s  %9s %9s' % ('role', 'grows with', 'factor', 'base M in', 'here M in', 'base $F', 'here $F'))
    tot = dict(inp=0.0, cached=0.0, outp=0.0, fable=0.0, judges=0.0, sessions=0.0)
    for role, e in base['roles'].items():
        g = e['grows_with']
        f = ut[g] / ub[g] if ub[g] else 0.0
        usd = e['claude_usd'] * f * (1 if d['fable'] else 0)
        if role.startswith('judge') and d['judge_inline'] and not b.get('judge_inline'):
            usd *= INLINE
        tot['inp'] += e['codex'][0] * f
        tot['cached'] += e['codex'][1] * f
        tot['outp'] += e['codex'][2] * f
        tot['fable'] += usd
        tot['judges'] += usd if role.startswith('judge') else 0
        tot['sessions'] += (e['codex_sessions'] + e['claude_sessions']) * f
        out('  %-22s %-24s %3d/%-3d  %10.1f %10.1f  %9.2f %9.2f' % (role, g, ut[g], ub[g], e['codex'][0] / 1e6, e['codex'][0] * f / 1e6, e['claude_usd'], usd))
    inp, cached, outp = (tot[k] * (1 + NEW_CODEX) for k in ('inp', 'cached', 'outp'))
    fable = tot['fable'] + NEW_FABLE * tot['judges']
    out('  sum of the roles: Codex input %.0f M (cached %.0f M), output %.2f M; Fable $%.1f (judges $%.1f of it%s)'
        % (tot['inp'] / 1e6, tot['cached'] / 1e6, tot['outp'] / 1e6, tot['fable'], tot['judges'],
           ', at %.2f of the baseline price per call: pictures inline' % INLINE if d['judge_inline'] else ''))
    out('  + %.0f %% Codex and + %.0f %% of the judge cost for the report-only steps the baseline did not have (an allowance, not a measurement)'
        % (100 * NEW_CODEX, 100 * NEW_FABLE))
    codex_usd = ((inp - cached) * prices['input'] + cached * prices['cached_input'] + outp * prices['output']) / 1e6
    out('  Codex: %.2f billion input tokens (%.1f %% cached), %.2f million output tokens' % (inp / 1e9, 100 * cached / inp if inp else 0, outp / 1e6))
    out('         at $%g, $%g (cached) and $%g per million: (%.1f x %g + %.0f x %g + %.2f x %g) = $%.0f'
        % (prices['input'], prices['cached_input'], prices['output'], (inp - cached) / 1e6, prices['input'], cached / 1e6, prices['cached_input'],
           outp / 1e6, prices['output'], codex_usd))
    out('  Fable: $%.0f' % fable)
    # time: the stages before the farm run on session clocks, which the trial config does not shorten
    sm = base['stage_minutes']
    before = sum(v for k, v in sm.items() if k not in ('6-farm', '7-film') and (k != '0-ref' or d['research']))
    per_frame = base['farm']['render_gpu_h'] * 3600 / base['farm']['frames']
    by_shot = base['farm']['render_s_per_frame_by_shot'].values()
    blur = BLUR if d['shutter'] and not b.get('shutter') else 1.0      # the baseline's shots had no blur unless their authors set it
    frames = d['frames'] + 2 * d['handle'] * d['shots']                # a handle is rendered before and after every shot
    farm_h, farm_lo, farm_hi = (frames * s / 3600 for s in (per_frame * blur, min(by_shot), max(by_shot) * blur))
    out('  time: the stages before the farm took %.0f min in the baseline and run on the same session clocks here; the farm and the film add 5 to 30 min, '
        'the close looks at most 10: about %.1f to %.1f h' % (before, (before + 5) / 60, (before + 40) / 60))
    wall = (before + 30) / 60
    out('  GPU, frames: %d frames' % frames + (' (%d and a handle of %d on both sides of %d shots)' % (d['frames'], d['handle'], d['shots']) if d['handle'] else '')
        + ' x %.0f s (the baseline mean; its shots: %.0f to %.0f s)%s = %.1f GPU h (%.1f to %.1f)'
        % (per_frame, min(by_shot), max(by_shot),
           ' x %.1f for motion blur, on by default now (the low end: shots as fast as the fastest of the baseline, without blur)' % blur if blur > 1 else '',
           farm_h, farm_lo, farm_hi))
    peak = base['peak_sessions'] * tot['sessions'] / (base['totals']['codex_sessions'] + base['totals']['claude_sessions'])
    nodes = max(1, math.ceil(peak / 48))
    lo, hi = nodes * 8 * (before / 60), (nodes + 1) * 8 * wall
    out('  GPU, sessions: the baseline peaked at %d sessions at once; scaled by the number of sessions that is about %.0f here: %d node of 8 GPUs '
        '(6 sessions per GPU) for the %.1f h before the farm = %.0f GPU h; %.0f if the supply orders one more node ahead of the peak'
        % (base['peak_sessions'], peak, nodes, before / 60, lo, hi))
    gpu_lo, gpu_hi = lo + farm_lo, hi + farm_hi + 2
    out('  GPU in all: %.0f to %.0f GPU h (farm jobs are whole jobs: 2 GPU h more at most for their start), $%.0f to $%.0f at $%g'
        % (gpu_lo, gpu_hi, gpu_lo * gpu_usd, gpu_hi * gpu_usd, gpu_usd))
    return dict(codex_input=inp, codex_cached=cached, codex_output=outp, codex_usd=codex_usd, fable_usd=fable, gpu_h=(gpu_lo, gpu_hi), hours=((before + 5) / 60, (before + 40) / 60),
                drivers=d)


def main():
    args = sys.argv[1:]

    def opt(name, conv, dflt):
        if name in args:
            i = args.index(name)
            v = conv(args[i + 1])
            del args[i:i + 2]
            return v
        return dflt
    packages, prices, gpu_usd = opt('--packages', int, None), opt('--prices', json.loads, PRICES), opt('--gpu-usd', float, 3.29)
    if not args:
        sys.exit(__doc__)
    base = json.loads((HERE / 'baseline_booth.json').read_text())
    found = configref.scan()
    print('baseline: %s' % base['what'])
    print('          Codex %.3f billion input tokens (%.1f %% cached), %.2f million output; Fable $%.2f; frames %.2f GPU h; %d sessions at the peak'
          % (base['totals']['codex'][0] / 1e9, 100 * base['totals']['codex'][1] / base['totals']['codex'][0], base['totals']['codex'][2] / 1e6,
             base['totals']['claude_usd'], base['farm']['render_gpu_h'], base['peak_sessions']))
    res = []
    for a in args:
        print('\n%s' % a)
        res.append(estimate(json.loads(Path(a).read_text()), base, found, packages, prices, gpu_usd))
    if len(res) > 1:
        print('\nall %d runs: Codex %.2f billion input tokens, $%.0f; Fable $%.0f; %.0f to %.0f GPU h one after the other'
              % (len(res), sum(r['codex_input'] for r in res) / 1e9, sum(r['codex_usd'] for r in res), sum(r['fable_usd'] for r in res),
                 sum(r['gpu_h'][0] for r in res), sum(r['gpu_h'][1] for r in res)))
        print('          in one pool at the same time they share the session nodes: about %.1f to %.1f h in all instead of %.1f to %.1f'
              % (max(r['hours'][0] for r in res), max(r['hours'][1] for r in res) + 0.2, sum(r['hours'][0] for r in res), sum(r['hours'][1] for r in res)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
