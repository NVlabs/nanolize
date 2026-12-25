# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The tree names no cluster and no person: what belongs to one site is in the site file, outside the tree.

Read from the text of every tracked file (the files `git ls-files` names; in a copy without .git, every file but the
two the test driver puts at the root, the site file in force and the private list). Nothing is imported or run.

1. no home path other than /home/c2v, the virtual home a session sees inside the sandbox
2. no root of a cluster's shared file system
3. no concrete account in an `#SBATCH -A` line (the account comes from the site file when a job is sent)
4. no e-mail address
5. none of the private patterns of this site, when it has a list: the file named by the environment variable
   C2V_FORBIDDEN, else `forbidden_patterns.txt` beside the site file (one Python regular expression a line, `#` starts
   a comment). The patterns are looked for in every line, in the printable strings of binary files and in the file
   names. The list itself is never in the tree: a tracked site.json or forbidden_patterns.txt is a failure.

A place that must keep such a text as it is (a licence note that ships with third-party material) is in ALLOW with its
reason."""
import os
import re
import subprocess
import sys
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
ASIDE = {'.git', '__pycache__'}
DRIVER = {'site.json', 'forbidden_patterns.txt'}          # at the root only: put there for a run, never tracked
ROOTS = ('lustre', 'gpfs', 'beegfs', 'fsx', 'weka', 'vast')
RULES = [
    ('a home path other than the sandbox home', re.compile(r'(?<![A-Za-z0-9_.~}-])/home/(?!c2v(?![A-Za-z0-9_-]))[A-Za-z0-9_][A-Za-z0-9_.-]*')),
    ('the root of a shared file system', re.compile(r'(?<![A-Za-z0-9_.~-])/(?:%s)(?![A-Za-z0-9_.-])' % '|'.join(ROOTS))),
    ('a concrete account in an #SBATCH line', re.compile(r'^\s*#SBATCH\s+(?:-A|--account)(?:\s+|=)(?![<$@{])\S+')),
    ('an e-mail address', re.compile(r'[A-Za-z0-9][A-Za-z0-9._%+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,6}(?![A-Za-z0-9])')),
]
# (file, rule) -> why the text stays
ALLOW = {
    ('tests/data/gfx/mocap/bvh/READMEFIRST.txt', 'an e-mail address'):
        'the note that ships with the public-domain motion-capture conversion; it is the licence record and is kept as shipped',
}
STRINGS = re.compile(rb'[\x20-\x7e]{6,}')


def tracked():
    if (tree / '.git').exists():
        p = subprocess.run(['git', '-C', str(tree), 'ls-files', '-z'], capture_output=True)
        names = [n for n in p.stdout.decode(errors='replace').split('\0') if n]
        if p.returncode == 0 and names:
            both = sorted(set(names) & DRIVER)
            assert not both, 'tracked, and it must never be: %s (the site file and the private list stay outside the tree)' % both
            return sorted(n for n in names if (tree / n).is_file()), 'git ls-files'
    out = []
    for folder, dirs, files in os.walk(tree):
        dirs[:] = sorted(d for d in dirs if d not in ASIDE)
        rel = Path(folder).relative_to(tree)
        out += [str(rel / f) for f in sorted(files) if not (rel == Path('.') and f in DRIVER) and not f.endswith(('.pyc', '.pyo'))]
    return out, 'every file of the copy'


def private():
    named = os.environ.get('C2V_FORBIDDEN')
    site = Path(os.environ.get('C2V_SITE') or tree / 'site.json').expanduser()
    f = Path(named).expanduser() if named else site.parent / 'forbidden_patterns.txt'
    if named:
        assert f.is_file(), 'C2V_FORBIDDEN names %s, which is no file' % f
    if not f.is_file():
        return [], None
    pats = []
    for i, line in enumerate(f.read_text().split('\n'), 1):
        if line.strip() and not line.startswith('#'):
            pats.append((i, re.compile(line.strip())))
    return pats, f


names, how = tracked()
assert len(names) > 300, 'only %d files found (%s): this is not the tree' % (len(names), how)
pats, pfile = private()
hits, counts, binaries = [], {}, 0


def look(name, where, text):
    for rule, rx in RULES:
        if rx.search(text) and (name, rule) not in ALLOW:
            hits.append('%s:%s: %s: %s' % (name, where, rule, rx.search(text).group(0)[:60]))
            counts[rule] = counts.get(rule, 0) + 1
    for i, rx in pats:
        if rx.search(text):
            hits.append('%s:%s: private pattern of line %d of the list' % (name, where, i))      # the list is private: neither the pattern nor the text is printed
            counts['a private pattern'] = counts.get('a private pattern', 0) + 1


used = set()
for name in names:
    data = (tree / name).read_bytes()
    for i, rx in pats:
        if rx.search(name):
            hits.append('%s: the file name holds the private pattern of line %d of the list' % (name, i))
            counts['a private pattern'] = counts.get('a private pattern', 0) + 1
    if b'\0' in data[:8192]:
        binaries += 1
        for m in STRINGS.finditer(data):
            look(name, 'binary', m.group(0).decode('latin-1'))
        continue
    for n, line in enumerate(data.decode('utf-8', errors='replace').split('\n'), 1):
        before = len(hits)
        look(name, n, line)
        if len(hits) == before:
            used |= {(name, rule) for rule, rx in RULES if (name, rule) in ALLOW and rx.search(line)}
stale = sorted(set(ALLOW) - used)
assert not stale, 'ALLOW names a place that no longer holds such a text: %s' % stale
if hits:
    print('\n'.join(hits[:60]))
    files = sorted({h.split(':')[0] for h in hits})
    print('... %d places in %d files: %s' % (len(hits), len(files), ', '.join('%d x %s' % (c, r) for r, c in sorted(counts.items()))))
assert not hits, ('the tree holds %d places that name a cluster or a person (the first are printed above): a value of one site belongs '
                  'in the site file (docs/SITE.md), a path inside the sandbox is under /home/c2v' % len(hits))
print('site_clean ok: %d files (%s), %d of them binary, %d rules, %s' % (
    len(names), how, binaries, len(RULES), '%d private patterns of %s' % (len(pats), pfile.name) if pfile else 'no private list at this site'))
