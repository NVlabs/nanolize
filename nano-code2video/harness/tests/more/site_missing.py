# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Without its site settings a program stops and says so: nothing falls back to a value built into the tree.

The site file is the one named by C2V_SITE, else site.json at the root of the checkout (siteconf.py, docs/SITE.md).
Each case below is a process of its own, and each must end non-zero with the one message that begins
`c2v site settings:` and no traceback:

1. no site file: C2V_SITE names a file that is not there; and, in a copy of siteconf.py alone, no C2V_SITE and no
   site.json beside it. The message says which file was looked for and what to copy.
2. a site file that lacks one key (every key of siteconf.KEYS in turn, and one kind of node): the message names it.
   A key that may be left out (siteconf.OPTIONAL: box.aliases) is not missed; when it is there, an entry that is no
   folder below /home, is the session's home or lies in it, is named twice or is a placeholder is refused.
3. a site file in which one value is still a placeholder (`<...>`), and the template site/site.example.json as it is.
4. the programs, with no site file: the shell programs that read the settings (box.sh, box2.sh, head.sh,
   tests/box3.sh, tests/ck.sh, tools/job.sh) and the Python programs (imported or started as they are used). A
   shell program makes nothing before it stops, and a box runs nothing (its standard output is empty).

A complete site file of made-up values is accepted (the same programs go on), so the refusals are the file's."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
sys.path.insert(0, str(tree / 'tests' / 'more'))
import siteconf  # noqa: E402
import _site_made  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix='site_missing-'))
good_path, good = _site_made.write(tmp / 'good', siteconf.KINDS)
MSG = 'c2v site settings:'
ENV = {k: v for k, v in os.environ.items() if k != siteconf.ENV}
ENV['PATH'] = '%s:%s' % (tmp / 'good' / 'bin', ENV.get('PATH', '/usr/bin:/bin'))        # `python3` of the shell programs: this interpreter


def run(cmd, site, cwd=None):
    env = dict(ENV)
    if site is not None:
        env[siteconf.ENV] = str(site)
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env=env, cwd=str(cwd or tmp), timeout=120)


def refused(p, what, *words):
    said = [l for l in p.stderr.split('\n') if l.startswith(MSG)]
    assert p.returncode != 0, '%s: ended with 0; it said: %s' % (what, (p.stdout + p.stderr)[-400:])
    assert len(said) == 1 and 'Traceback' not in p.stderr, '%s: not the one message that begins "%s": %s' % (what, MSG, p.stderr[-600:])
    for w in words:
        assert w in said[0], '%s: the message does not say %r: %s' % (what, w, said[0][:600])
    return said[0]


def variant(name, change):
    site = json.loads(good_path.read_text())
    change(site)
    p = tmp / ('%s.json' % name)
    p.write_text(json.dumps(site))
    return p


def drop(key):
    def change(site):
        group, _, k = key.partition('.')
        if k:
            del site[group][k]
        else:
            del site[group]
    return change


def hold(key, value):
    def change(site):
        group, _, k = key.partition('.')
        if k:
            site[group][k] = value
        else:
            site[group] = value
    return change


conf = [sys.executable, tree / 'siteconf.py']
# ---------------------------------------------------------------- the made-up file is accepted
p = run(conf, good_path)
assert p.returncode == 0 and MSG not in p.stderr, p.stdout + p.stderr
p = run(conf + ['sh'], good_path)
assert p.returncode == 0 and 'SITE_ACCOUNT=made-account' in p.stdout, p.stdout + p.stderr

# ---------------------------------------------------------------- 1. no site file
none = tmp / 'none' / 'site.json'
for mode in ([], ['sh'], ['digest'], ['path']):
    p = run(conf + mode, none)
    if mode == ['path'] and p.returncode == 0:
        assert p.stdout.strip() == str(none), p.stdout          # naming the file does not need it
        continue
    m = refused(p, 'siteconf.py %s without a site file' % ' '.join(mode), str(none), 'site.example.json')
    assert not p.stdout.strip(), 'siteconf.py %s printed values without a site file: %s' % (' '.join(mode), p.stdout[:300])
alone = tmp / 'alone'
alone.mkdir()
shutil.copy(tree / 'siteconf.py', alone / 'siteconf.py')
p = run([sys.executable, alone / 'siteconf.py', 'sh'], None)
refused(p, 'a copy of siteconf.py with no site.json beside it', str(alone / 'site.json'))
assert not p.stdout.strip(), p.stdout[:300]
p = run([sys.executable, '-c', 'import sys; sys.path.insert(0, %r); import siteconf; print(siteconf.site().account)' % str(alone)], None)
refused(p, 'siteconf.site() with no site file')
assert not p.stdout.strip(), 'a value came from somewhere: %s' % p.stdout[:300]

# ---------------------------------------------------------------- 2. a key is missing
for key in siteconf.KEYS:
    refused(run(conf, variant('no-' + key, drop(key))), 'a site file without %s' % key, '`%s` is missing' % key)
kind = siteconf.KINDS[1]
refused(run(conf, variant('no-kind', lambda s: s['slurm']['kinds'].pop(kind))), 'a site file without the kind %s' % kind, 'slurm.kinds.%s' % kind)
refused(run(conf, variant('odd-key', hold('tools.made_up_key', 'x'))), 'a site file with a key that is none', 'tools.made_up_key')
p = variant('not-json', lambda s: None)
p.write_text('{"slurm": ')
refused(run(conf, p), 'a site file that is not JSON', str(p))

# ... but a key that may be left out is not missed (box.aliases), and what it holds is checked when it is there
assert 'box.aliases' in siteconf.OPTIONAL and 'aliases' not in good['box'], 'the made-up site file is the one without the optional key'
H = '/home/'                                    # (in two parts: no other home path is written out in the tree, site_clean.py)
p = run(conf, variant('alias-ok', hold('box.aliases', [H + 'made-earlier', H + 'made-older/name'])))
assert p.returncode == 0 and MSG not in p.stderr, p.stdout + p.stderr
p = run(conf, variant('alias-none', hold('box.aliases', [])))
assert p.returncode == 0 and MSG not in p.stderr, p.stdout + p.stderr
for n, bad in enumerate((H + 'made-earlier', [siteconf.HOME], [siteconf.HOME + '/inside'], ['/tmp/made-elsewhere'], [H + 'made/../other'],
                         [H + 'made-earlier/'], [H + 'made-earlier', H + 'made-earlier'], [H + 'made-earlier', H + 'made-earlier/below'],
                         ['<EARLIER HOME>'], [7])):
    refused(run(conf, variant('alias-bad%d' % n, hold('box.aliases', bad))), 'box.aliases = %r' % (bad,), '`box.aliases`')

# ---------------------------------------------------------------- 3. a placeholder is left
strings = [k for k, (kind_, empty) in siteconf.KEYS.items() if kind_ is str]
assert len(strings) >= 12, strings
for key in strings:
    refused(run(conf, variant('ph-' + key, hold(key, '<FILL IN: %s>' % key))), 'a site file whose %s is a placeholder' % key, '`%s`' % key, 'placeholder')
refused(run(conf, variant('ph-kind', lambda s: s['slurm']['kinds'][kind].update(request='-p <PARTITIONS> --gres=gpu:8'))),
        'a kind whose request is a placeholder', 'slurm.kinds.%s' % kind, 'placeholder')
refused(run(conf, variant('ph-hide', hold('box.hide', ['<SHARED FILE SYSTEM>']))), 'box.hide with a placeholder', 'box.hide')
example = tree / 'site' / 'site.example.json'
assert example.is_file(), 'the template %s is not in the tree' % example
refused(run(conf, example), 'the template site/site.example.json as it is', 'placeholder')
assert set(json.loads(example.read_text())) - {k for k in json.loads(example.read_text()) if k.startswith('_')} == set(good), \
    'the template has other groups than a complete site file: %s' % sorted(json.loads(example.read_text()))

# ---------------------------------------------------------------- 4. the programs
work = tmp / 'work'
shells = [('node/box.sh', ['w', 'h', 'c', 'true']), ('node/box2.sh', ['w', 'h', 'c', 'true']), ('tests/box3.sh', ['w', 'h', 'c', 'true']),
          ('node/head.sh', ['pool', '5']), ('tests/ck.sh', [tree, 'site-missing']), ('tools/job.sh', ['--print', 'tests/ck.sh', tree])]
for name, args in shells:
    assert (tree / name).is_file(), '%s is not in the tree' % name
    assert 'siteconf.py' in (tree / name).read_text(), '%s does not read the site settings (it waits for its package)' % name
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    for d in ('w', 'h', 'c', 'pool'):
        (work / d).mkdir()
    before = sorted(str(q.relative_to(work)) for q in work.rglob('*'))
    env_root = dict(C2V_ROOT=str(work / 'root'))
    p = subprocess.run(['bash', str(tree / name)] + [str(a) for a in args], capture_output=True, text=True, cwd=str(work), timeout=120,
                       env=dict(ENV, **env_root, **{siteconf.ENV: str(none)}))
    refused(p, '%s without a site file' % name, str(none))
    assert 'box' not in name or not p.stdout.strip(), '%s wrote on its standard output without a site file: %s' % (name, p.stdout[:300])
    after = sorted(str(q.relative_to(work)) for q in work.rglob('*'))
    assert after == before, '%s made something before it stopped: %s' % (name, sorted(set(after) - set(before)))
modules = ['lib', 'ask', 'hold', 'supply', 'notify']
for mod in modules:
    assert 'siteconf' in c2vtree.find(mod + '.py', tree).read_text(), '%s.py does not read the site settings (it waits for its package)' % mod
    p = run([sys.executable, '-c', 'import sys; sys.path.insert(0, %r); import c2vtree, %s' % (str(tree), mod)], none)
    refused(p, 'import %s without a site file' % mod, str(none))
programs = [('pool/mkrun.py', ['--help']), ('node/mkchome.py', [tmp / 'chome']), ('pool/supply.py', [tmp / 'pool', 'status'])]
for name, args in programs:
    assert 'siteconf' in (tree / name).read_text(), '%s does not read the site settings (it waits for its package)' % name
    p = run([sys.executable, tree / name] + list(args), none)
    refused(p, '%s without a site file' % name, str(none))
assert not (tmp / 'chome').exists() and not (tmp / 'pool').exists(), 'a program made something without a site file'
# ... and with one key missing the same programs stop the same way
short = variant('short', drop('tools.ffmpeg'))
p = subprocess.run(['bash', str(c2vtree.find('box.sh', tree)), 'w', 'h', 'c', 'true'], capture_output=True, text=True, cwd=str(work), env=dict(ENV, **{siteconf.ENV: str(short)}))
refused(p, 'box.sh with a site file that lacks tools.ffmpeg', '`tools.ffmpeg` is missing')
refused(run([sys.executable, '-c', 'import sys; sys.path.insert(0, %r); import c2vtree, lib' % str(tree)], short), 'import lib with a site file that lacks tools.ffmpeg',
        '`tools.ffmpeg` is missing')
shutil.rmtree(tmp, ignore_errors=True)
print('site_missing ok: no site file, %d missing keys, %d placeholders, the template, %d shell programs, %d modules and %d programs: each stops with "%s"'
      % (len(siteconf.KEYS) + 1, len(strings) + 2, len(shells), len(modules), len(programs), MSG))
