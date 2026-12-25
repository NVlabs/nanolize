# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Hand a builder a small choice from the library before it starts, then collect its answer."""
import math
import re
from collections import Counter

from fileio import read_json, write_json_sorted
from kit import stock


def words(text):
    # Sets often use underscores, names in a brief use spaces, and inventories count plurals.
    terms = re.findall('[a-z]{3,}', text.lower())
    skip = set('and the for all not has have are with from that this each one two its into out over under'.split())

    def singular(w):
        if w.endswith(('ches', 'shes', 'xes', 'sses')):
            return w[:-2]
        if w.endswith('ies') and len(w) > 4:
            return w[:-3] + 'y'
        return w[:-1] if len(w) > 3 and w.endswith('s') and not w.endswith('ss') else w
    return {singular(w) for w in terms if w not in skip}


def catalogue(root):
    items = read_json(root / 'index.json')
    if not isinstance(items, dict) or not isinstance(items.get('items'), list):
        return [], 'The library index could not be read.'
    entries = []
    for it in stock.unique(items['items']).values():
        if it.get('kind') not in ('pbr', 'model', 'atlas') or not stock.allowed(it):
            continue
        if not isinstance(it.get('tags', []), list) or not isinstance(it.get('group', ''), str):
            continue
        terms = words(it['id'].removeprefix('acg_'))
        tags = words(' '.join(t for t in it.get('tags', []) if isinstance(t, str))) | words(it.get('group', ''))
        entries.append((it, terms, tags, words(str(it.get('desc', '')))))
    return entries, '' if entries else 'No items with an allowed source page and licence.'


def choose(region, entries, root):
    """A name or group must fit one demand. Tags and description can order the choices."""
    parts = [words(i['thing']) for i in region['inventory']] + [words(region['title'])]
    brief = words(region['brief'])
    context = brief.union(*parts)
    counts = Counter(w for _, names, tags, _ in entries for w in names | tags)
    groups = {}
    for item, names, _, _ in entries:
        for w in names:
            groups.setdefault(w, set()).add(item.get('group'))

    rank = []
    for item, names, tags, desc in entries:
        group = words(item.get('group', ''))
        # For a compound prop name retain its final noun. A surface may name its fibre first.
        key = names if item['kind'] == 'pbr' else words(item['id'].rstrip('_0123456789').rsplit('_', 1)[-1])
        specific = {w for w in key & names if len(groups[w]) == 1}
        choices = []
        # A brief may mention dozens of things belonging to other builders. Use it for materials.
        # For props and cut-outs with an inventory, require support from the title or a listed thing.
        demands = parts + [brief] if item['kind'] == 'pbr' or not region['inventory'] else parts
        for demand in demands:
            match = set()
            if group and group <= demand:
                match.update(group)
            if names and names <= demand:
                match.update(names)
            elif demand is not brief and len(names & demand) >= len(names - demand):
                # A partial name needs a word unique to the group and at least as many words present as missing.
                match.update(specific & demand)
            if match:
                choices.append((demand is brief, -len(match), -len((names | tags) & demand), sorted(match)))
        if choices:
            *priority, match = min(choices)
            score = sum(math.log1p(len(entries) / counts[w]) for w in sorted((names | tags) & context))
            rank.append((priority, -score, -len(desc & context), not stock.scale(item)['measured'], item['id'], match, item))
    out, used, covered = [], set(), Counter()
    for limit in (1, 2):                           # cover distinct requests, then one alternative per term
        for _, _, _, _, name, match, item in sorted(rank):
            if name in used or all(covered[w] >= limit for w in match):
                continue
            path = root / 'thumbs' / item['kind'] / (name + '.jpg')
            if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
                continue
            try:
                stock.locations(root, item)
            except (OSError, ValueError, RuntimeError):
                continue
            rec = dict(stock.describe(item), match=match, what=item.get('desc'), thumbnail='scout/' + path.name)
            out.append((rec, path))
            used.add(name)
            covered.update(match)
            if len(out) == 6:                         # one small list to inspect before the first pass
                return out
    return out


def enabled(cfg):
    if cfg.get('asset_scout', False) is not True:
        return False
    if cfg.get('assets') is not True:
        raise ValueError('asset_scout needs assets: true')
    return True


def prepare(run, regions, cfg):
    if not enabled(cfg):
        return {}
    import lanerun                                 # only when asked: a tree without the lanes still starts
    root = lanerun.assets_dir(cfg)
    entries, why = catalogue(root)
    offers = {}
    for r in regions:
        picked = choose(r, entries, root)
        page = run / 'scout' / (r['id'] + '.json')
        write_json_sorted(page, dict(package=r['id'], candidates=[x for x, _ in picked],
                                     reason=why or ('' if picked else 'No match with files and a thumbnail.')))
        offers[r['id']] = [(page, 'scout/list.json')] + [(p, x['thumbnail']) for x, p in picked]
    return offers


def note(files):
    if not files:
        return ''
    page = read_json(files[0][0])
    if not page['candidates']:
        return '\n\nLibrary scout. ' + page['reason'] + '\n'
    return """

**Library scout.** Open `scout/list.json` and its thumbnails before your first pass.
The shortlist for your inventory is %s. Each entry gives the matched words, source page,
licence and size in metres. A model's size is the bounding box of its largest piece.
For surfaces check the width against a known dimension in the shot, especially where `measured` is false.
Only `extent_m` gives both axes. Check whether a scan shows several joined pieces.
Preserve the structure and silhouette first. Compare a crop at 1:1 before keeping a scan.
Use `~/kit/cards/assets.md` for placement and scale.

Also write `out/choices.json`, one entry per candidate, keyed by the exact id. Each
value is "used" or "not used because " followed by your reason. Reject all if none fits.
""" % ', '.join(x['id'] for x in page['candidates'])


def collect(offers, builders, got):
    """Keep the answers with the offers. Failure to answer never counts as a rejection or as use."""
    if not offers:
        return {}
    rows = {}
    for folder in builders.values():
        page = read_json(folder / 'inputs/scout/list.json')
        pid = page['package']
        reply = read_json(folder / 'work/out/choices.json') if got[pid] != 'failed' else None
        if not isinstance(reply, dict):
            reply = {}
        for entry in page['candidates']:
            answer = reply.pop(entry['id'], None)
            valid = isinstance(answer, str) and (answer == 'used' or re.fullmatch(r'not used because\s+\S.*', answer, re.S))
            entry['decision'] = answer if valid else 'unanswered'
        if reply:
            page['unexpected_ids'] = sorted(reply)
        rows[pid] = page
    return dict(asset_scout=rows)
