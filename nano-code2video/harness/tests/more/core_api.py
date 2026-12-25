# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Names the scene and film drivers lend to other programs, by reader.

Keep this declaration outside the running programs. Neither driver can be imported
without starting to read a run. Check the source, including reads inside methods
that the stand-in scenes may never call.
"""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import c2vtree  # noqa: E402

API = {
    'sched': {
        'lanerun.Lanes': """
            CFG FARM FTOTAL HAND Q REF RUN RX RY S
            budgets_text code_task copy_into daily jprompt judge judged log prod role scene session
            shared_files stage stage_film stage_ref votes_for wait write_json""",
        'revise.Revise': """
            CFG COMPOSE FARM HAND KITX LANES NOTES RUN RX RY Refused S SET TIME
            aside author code_task compare count cut daily empty evidence farm_event forecast
            forecast_from handle_of judged lib lock lock_files locked log new_failures picks pilots prod proof_id
            protect_of read_json rest_of role said scene second_family second_wave session shared_files
            shot_files shot_modules silent stage take tell_silent view_file wait write_json""",
        'soundlane.Sound': """
            CFG FARM FF HAND KITX LANES REF ROLES RUN Refused SET
            code_task deliver evidence jprompt log prod read_json role scene session timeline""",
        'simlane.Sim': """
            CFG FMAX FREE FTOTAL HAND KITX REF RUN Refused S SET
            code_task evidence files_of has_ref prod role scene session wait""",
        'mediumlane.Medium': 'CFG HAND KITX RUN Refused SET code_task handle_of judge prod scene session wait',
        'closure.Closure': """
            CFG COMPOSE HAND RUN RX RY SCENE_LINE TIME
            author code_task compare daily fix_verdict handle_of judged lock_files locked log
            new_failures prod read_json role scene session shot_modules silent take tell_silent""",
        'qcact.Scene': """
            CFG FARM HAND LANES REVISE RUN RX RY S code_task farm_evidence log stage""",
        'timejudge.Scene': 'CFG FARM HAND KITX RUN SCENE_TEXT code_task hand jprompt judged nframes wait',
        'realcheck.Real': 'CFG NOTES REF REVISE ROLES RUN log',
        'compose.Scene': 'CFG HAND KITX RUN Refused S SET SIM SOUND code_task log wait',
        'hard.start': 'S mods_of set_task',
        'hard.choose': 'CFG RUN S SET SIM jprompt pieces set_report',
        'flow.candidates': 'CANDS CFG author lock shot_modules wait',
        'flow.receive': 'CFG wait',
        'flow.Repairs': 'CFG CLOSURE HAND RUN RX RY code_task lock log new_failures nframes wait',
        'ahead.start': """
            CFG FARM HAND REVISE RUN RX RY Refused farm_book farm_inputs farm_layout handle_of log picks take""",
        'ahead.groups_for': 'CFG REVISE Refused picks take',
        'ahead.join': 'CFG FARM RUN RX RY log',
        'owner_stage.Owner': """
            CFG COMPOSE HAND RUN Refused S SET SIM
            aside check_seats code_task fix_refusal jprompt lock lock_files locked mods_of prod reset_set role
            scene session shot_modules stage""",
        'owner_review.collect': 'QUESTIONS REAL RUN preferred view_file',
        'owner_review.findings': 'QUESTIONS preferred view_file',
        'owner_review.route': 'CFG RUN jprompt',
        'figureplan.revision': 'HAND KITX handle_of read_json',
    },
    'film': {
        'revfilm.Revision': """
            CFG FF JUDGE MUSIC N PART POOL REF ROLES RUN SCALE SHARED ScenesBlocked TEXT
            animatic beat_len check_edl clips_of editsafe evidence fill film_timeline frame_of has_music
            has_ref judge judged lanerun lib log music_frames new_session pinned read_json required slate
            source_order stage_music submit timelib wait""",
        'qcact.film': 'CFG POOL RUN film_timeline log',
        'change_recut.differing': 'evidence frame_of read_json',
        'change_recut.distinct': 'CFG',
        'change_recut.visible': 'FF evidence',
    },
    # Two other dictionaries in the same readers. Neither name belongs to sched.
    'realcheck.main': {'realcheck.Real': 'COLLECT'},
    'kit/soundgrain': {'soundlane.Sound.tables': 'tables'},
}


NAMED = {'hard': 'versions'}                # the name under which sched imports a module, where it is another
# Functions that get the scheduler's names from a reader (owner_stage.Owner, revise.Revise) and not from the scheduler: readers too.
VIA = {'sched': ('owner_review.collect', 'owner_review.findings', 'owner_review.route', 'figureplan.revision'),
       # the same for the film's names: revfilm.Revision gives them to the functions of the film comparison with `change`
       'film': ('change_recut.differing', 'change_recut.distinct', 'change_recut.visible')}
# Functions that are given the namespace by a reader and read it themselves (their names are declared with them).
HANDED = ('inspect', 'ask', 'groups_for', 'receive', 'flow.receive', 'flow.Repairs', 'findings', 'question', 'distinct') + VIA['sched'] + VIA['film']


def source(name):
    path = c2vtree.find(name + '.py')
    return ast.parse(path.read_text(), filename=str(path))


def bindings(tree):
    """Only names bound at module level. A local of the same name cannot help."""
    names = set()
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            names.update(a.asname or a.name.split('.')[0] for a in n.names)
        elif isinstance(n, ast.Assign):
            for target in n.targets:
                names.update(x.id for x in ast.walk(target) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store))
    return names


def assignments(fn):
    """The names of local copies of self.ns or self.g, including 'f, cfg = self.ns, self.cfg'."""
    for n in ast.walk(fn):
        if isinstance(n, ast.Assign):
            for target in n.targets:
                if isinstance(target, ast.Tuple) and isinstance(n.value, ast.Tuple):
                    yield from zip(target.elts, n.value.elts)
                else:
                    yield target, n.value


def key(node, where):
    assert isinstance(node, ast.Constant) and isinstance(node.value, str), (where, node.lineno, 'dynamic key', ast.unparse(node))
    return node.value


def reads(fn, fields, owned):
    """Follow assignments within a method. Flag unfamiliar uses of the dictionary."""
    aliases = set(fields)
    if fn.name == '__init__':
        aliases.add(fn.args.args[1].arg)
    copies = set()
    for target, value in assignments(fn):
        if ast.unparse(value) in aliases:
            aliases.add(ast.unparse(target))
            copies.add(value)
    parents = {x: n for n in ast.walk(fn) for x in ast.iter_child_nodes(n)}
    for n, parent in parents.items():
        if owned and isinstance(n, ast.Call) and ast.unparse(n.func) in ('getattr', 'hasattr') and ast.unparse(n.args[0]) == 'self':
            attr = key(n.args[1], fn.name)
            if attr not in owned:
                yield n, attr
        if not isinstance(n, (ast.Name, ast.Attribute)) or not isinstance(n.ctx, ast.Load):
            continue
        if owned and isinstance(n, ast.Attribute) and ast.unparse(n.value) == 'self' and n.attr not in owned:
            yield n, n.attr
        if ast.unparse(n) not in aliases:
            continue
        if isinstance(parent, ast.Subscript):
            assert isinstance(parent.ctx, ast.Load), (fn.name, n.lineno, 'namespace write')
            if fn.name == '__getattr__' and ast.unparse(parent.slice) == fn.args.args[1].arg:
                continue  # qcact.Scene forwards the self attributes counted above.
            yield n, key(parent.slice, fn.name)
        elif isinstance(parent, ast.Attribute) and parent.attr == 'get':
            yield n, key(parents[parent].args[0], fn.name)
        elif isinstance(parent, ast.Call) and ast.unparse(parent.func) in ('_film', 'repair_orders', 'exec'):
            continue  # qcact passes ns down to these two helpers. Sound.tables loads the kit.
        elif isinstance(parent, ast.Call) and ast.unparse(parent.func) in HANDED:
            continue  # the names these read are declared with the function itself
        else:
            assert n in copies, (fn.name, n.lineno, ast.unparse(parent))


def handed(fn, mod):
    """A function that is given the namespace, and the functions of its module it hands the namespace on to."""
    local = {f.name: f for f in mod.body if isinstance(f, ast.FunctionDef)}
    found, todo = [], [fn]
    while todo:
        f = todo.pop()
        if f not in found:
            found.append(f)
            todo += [local[c.func.id] for c in ast.walk(f) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                     and c.func.id in local and c.args and ast.unparse(c.args[0]) == 'ns']
    return found


def inspect(driver, plug, mod):
    """Yield provider, name and line. Only the film functions of qcact take the film namespace."""
    entry = plug.split('.')[1]
    obj = next(n for n in mod.body if getattr(n, 'name', None) == entry)
    if isinstance(obj, ast.FunctionDef) and driver == 'sched':
        for fn in handed(obj, mod):
            for n, k in reads(fn, {'ns'}, set()):
                yield driver, plug, k, n.lineno
        return
    if isinstance(obj, ast.FunctionDef) and plug in VIA.get('film', ()):
        for n, k in reads(obj, {obj.args.args[0].arg}, set()):       # change_recut calls the film's names `f`, as revfilm does
            yield driver, plug, k, n.lineno
        return
    if isinstance(obj, ast.FunctionDef):
        for fn in mod.body:
            if isinstance(fn, ast.FunctionDef) and fn.args.args and fn.args.args[0].arg == 'ns':
                for n, k in reads(fn, {'ns'}, set()):
                    yield 'film', plug, k, n.lineno
        return
    methods = {n.name: n for n in obj.body if isinstance(n, ast.FunctionDef)}
    owned = set()
    if '__getattr__' in methods:
        owned = methods.keys() | {n.attr for n in ast.walk(obj) if isinstance(n, ast.Attribute)
                                  and isinstance(n.ctx, ast.Store) and ast.unparse(n.value) == 'self'}
    for fn in methods.values():
        for n, k in reads(fn, {'self.ns', 'self.g', 'ns'}, owned):
            if plug == 'soundlane.Sound' and fn.name == 'tables' and ast.unparse(n) == 'ns':
                yield 'kit/soundgrain', plug + '.tables', k, n.lineno
            elif plug == 'realcheck.Real' and k == 'COLLECT':
                # The flag is absent in a scene. It must be an optional lookup.
                assert any(isinstance(g, ast.Attribute) and g.value is n and g.attr == 'get' for g in ast.walk(fn)), k
                yield 'realcheck.main', plug, k, n.lineno
            else:
                yield driver, plug, k, n.lineno


def provided(name):
    if name == 'realcheck.main':
        main = next(n for n in source('realcheck').body if getattr(n, 'name', None) == 'main')
        call = next(c for c in ast.walk(main) if isinstance(c, ast.Call) and ast.unparse(c.func) == 'Real')
        return {kw.arg for kw in call.args[0].keywords}
    return bindings(source(name))


def consumers(tree):
    """A hook gets either globals() directly or the driver's live view of it."""
    assert any(isinstance(n, ast.ImportFrom) and n.module == 'types'
               and any(a.name == 'MappingProxyType' and a.asname == '_Context' for a in n.names)
               for n in tree.body)
    parents = {x: n for n in ast.walk(tree) for x in ast.iter_child_nodes(n)}
    views, plugs = [], set()
    for n, p in parents.items():
        if isinstance(n, ast.Name) and n.id == '_context':
            if isinstance(n.ctx, ast.Store):
                views.append(ast.unparse(p))
                continue
        elif isinstance(n, ast.Call) and ast.unparse(n.func) == 'globals':
            if isinstance(p, ast.Call) and ast.unparse(p.func) == '_Context':
                continue
        else:
            continue
        aside = isinstance(p, ast.Call) and ast.unparse(p.func) == 'aside'      # aside(f, globals(), ...) calls f
        assert isinstance(p, ast.Call) and len(p.args) > aside and p.args[aside] is n, (n.lineno, ast.unparse(p))
        plugs.add(ast.unparse(p.args[0] if aside else p.func))
    assert views == ['_context = _Context(globals())'], views
    return plugs


observed = {}
for driver in ('sched', 'film'):
    tree = source(driver)
    plugs = consumers(tree) | set(VIA.get(driver, ()))
    assert plugs == API[driver].keys(), (driver, 'namespace consumers changed', plugs ^ API[driver].keys())
    for plug in sorted(plugs):
        for provider, reader, name, line in inspect(driver, plug, source(NAMED.get(plug.split('.')[0], plug.split('.')[0]))):
            observed.setdefault((provider, reader), {})[name] = line

for provider, readers in API.items():
    declared = set()
    for reader, words in readers.items():
        expected = set(words.split())
        declared.update(expected)
        found = observed.pop((provider, reader), {})
        assert found.keys() == expected, (reader, 'undeclared (name, line)', sorted((k, found[k]) for k in found.keys() - expected),
                                          'unused', sorted(expected - found.keys()))
    missing = declared - provided(provider)
    assert not missing, (provider, 'not defined', sorted(missing))
    unit = 'name' if len(declared) == 1 else 'names'
    print('%s supplies %d %s to %s' % (provider, len(declared), unit, ', '.join(readers)))
assert not observed, observed

# Commands that read a stopped run import the scene driver with RUN as their own first argument.
for command, names in {
    'redo': 'CANDS CFG farm_inputs shot_modules',
    'second': 'CANDS CFG RUN farm_inputs locked new_failures shot_modules',
}.items():
    uses = {n.attr for n in ast.walk(source(command)) if isinstance(n, ast.Attribute) and ast.unparse(n.value) == 'scene'}
    assert uses == set(names.split()), (command, uses ^ set(names.split()))
    assert uses <= provided('sched'), (command, uses - provided('sched'))
