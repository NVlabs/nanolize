# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One live library request per builder. The first reply stands through retries and later builds."""

import evidence
import scout
from fileio import read_json, write_json_sorted
from kit import stock


def enabled(cfg):
    if cfg.get('asset_supply', False) is not True:
        return False
    if cfg.get('assets') is not True or cfg.get('mode') == 'solo':
        raise ValueError('asset_supply needs a team scene and assets: true')
    return True


def mount(run, cfg, kw):
    if enabled(cfg):
        folder = run / 'supply'
        folder.mkdir(exist_ok=True)
        kw['ro'] = list(kw.get('ro') or []) + [str(folder) + ':supply']
    return kw


def note(pid, cfg):
    if not enabled(cfg):
        return ''
    return """

**Library request.** You can ask for one more material while you work. Early on, write a temporary
file and rename it to `out/request.json`, for example
`{"kind":"pbr","tags":["wood","oak"],"fallback":"paint grain along the boards"}`.
Use pbr, model or atlas. Every search term must match. Declare the substitute you can actually
build. Leave the request in place. The first reply stands. Keep working on the rest of your package.
Look in `~/work/supply/%s.json` after the next live update for a source, size, licence and file
hashes or a refusal with its reason. Never download anything yourself.

Inspect the item and check the scale. To use the reply, write e.g.
`import assets, supplied` and
`mat = supplied.take('%s', lambda name: assets.pbr('%s_board', name), paint_grain)`
where paint_grain takes no arguments. This records the choice or uses your named substitute on
refusal, changed files or a load failure. Call it once the reply exists. If you set the offer
aside, say why and what you made instead in REPORT.md.
""" % (pid, pid, pid)


def request(d, live):
    """Read one small regular file in the current attempt. The published request is never executed."""
    out = d / ('draft' if live else 'work') / 'out'
    path = out / 'request.json'
    if not path.exists() and not path.is_symlink():
        return None
    if (path.is_symlink() or not path.is_file() or out.is_symlink() or out.resolve().parents[1] != d.resolve()
            or path.stat().st_size > 4096):            # one short entry, at most one filesystem page
        return {}
    value = read_json(path)
    return value if isinstance(value, dict) else {}


def validate(ask):
    if not isinstance(ask.get('fallback'), str) or not ask['fallback'].strip():
        raise ValueError('name the fallback in request.json')
    tags = ask.get('tags')
    if (set(ask) != {'kind', 'tags', 'fallback'} or ask['kind'] not in ('pbr', 'model', 'atlas')
            or not isinstance(tags, list) or not tags or not all(isinstance(t, str) and scout.words(t) for t in tags)):
        raise ValueError('expected kind pbr, model or atlas, search words in tags and a fallback')


def find(ask, entries):
    wanted = scout.words(' '.join(ask['tags']))
    matches = []
    for item, names, tags, desc in entries:
        if item['kind'] == ask['kind'] and wanted <= names | tags | desc:
            scale = stock.scale(item)
            matches.append((len(wanted & (names | tags)), len(wanted & names), scale['measured'], item['id'], item))
    if not matches:
        raise ValueError('no match with a unique id, allowed source page and CC0 licence')
    return max(matches)[-1]


class Requests:
    def __init__(self, run, cfg, regions):
        self.run = run
        self.ids = [r['id'] for r in regions] if enabled(cfg) else []
        self.root = None
        if self.ids:
            import lanerun                         # only when asked: a tree without the lanes still starts
            self.root = lanerun.assets_dir(cfg)
        self.entries = None

    def answer(self, pid, ask):
        row = dict(package=pid, request=ask)
        try:
            validate(ask)
            if self.entries is None:
                self.entries, self.why = scout.catalogue(self.root)
            if self.why:
                raise ValueError(self.why)
            item = find(ask, self.entries)
            row.update(status='supplied', source=stock.describe(item), files=stock.files(self.root, item, evidence.digest))
        except (ValueError, TypeError, KeyError, OSError, RuntimeError) as e:
            row.update(status='refused', reason=str(e))
        return row

    def poll(self, dirs, final=False):
        rows = {}
        for pid, d in zip(self.ids, dirs.values()):
            path = self.run / 'supply' / (pid + '.json')
            if path.exists() and not final:
                continue
            done = (self.run / 'q/done' / (d.name + '.json')).is_file()
            ask = request(d, not done) if not done or evidence.admit(d) else None
            if not path.exists() and ask is not None:
                write_json_sorted(path, self.answer(pid, ask))
            if final and path.exists():
                row = rows[pid] = read_json(path)
                if ask != row['request']:
                    row['warning'] = 'the final builder did not leave the same request'
        return dict(asset_supply=rows) if self.ids else {}
