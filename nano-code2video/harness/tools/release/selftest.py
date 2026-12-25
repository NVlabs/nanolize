#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Self-test of the release tools: python3 tools/release/selftest.py

In a temporary folder (TMPDIR, else the system's):

1. scan.py passes a clean folder, and catches one planted example of every rule in a folder that is clean but
   for that example; a missing licence file is reported as pending and does not fail; an allow entry lets a
   binary file through up to its size limit and no further.
2. scan.py on a repository: a one-commit snapshot passes; an untracked file, a second commit and a personal
   address in the author line are each caught.
3. snapshot.py: the snapshot of a small repository holds what the lists leave, one commit on `main`, a manifest
   without the source commit; two runs give the same tree and commit; a map row is appended for each; it refuses
   an output folder that is not empty, an unknown commit, a changed checkout, a missing list, a missing version.
4. verify_snapshot.sh passes that snapshot and fails after a file of it was changed; the light checks of the
   project are skipped in a tree that has none of them, and one that sits at another place than expected fails.

The planted examples are put together while the test runs, so that this file holds none of them and passes the
scan itself. Prints one line per check and `SELFTEST PASS` or `SELFTEST FAIL: N`; the exit code is 0 for PASS."""
import gzip
import io
import json
import os
import shutil
import string
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
           GIT_AUTHOR_NAME='nano code2video harness release', GIT_AUTHOR_EMAIL='c2v@localhost', GIT_COMMITTER_NAME='nano code2video harness release',
           GIT_COMMITTER_EMAIL='c2v@localhost')
failed = []
SL = '/'
AT = '@'
RANDOM = ''.join((string.ascii_letters + string.digits)[(i * 37 + 11) % 62] for i in range(40))


def check(name, good, why=''):
    print('%s  %s%s' % ('ok  ' if good else 'FAIL', name, '' if good else ': ' + str(why)[:600]))
    if not good:
        failed.append(name)


def sh(*cmd, cwd=None):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, cwd=cwd, env=ENV)


def scan(folder, *more):
    out = folder.parent / (folder.name + '.scan.json')
    p = sh(PY, HERE / 'scan.py', folder, '--json', out, '--quiet', *more)
    return p.returncode, (json.loads(out.read_text()) if out.exists() else {}), p.stdout + p.stderr


def clean(folder):
    """A small tree that the scan passes."""
    folder.mkdir(parents=True)
    (folder / 'README.md').write_text('# demo\n\nThe box sees %shome/c2v/work. Write to someone%sexample.org.\n' % (SL, AT))
    (folder / 'VERSION').write_text('0.0.1\n')
    for name in ('NOTICE', 'THIRD_PARTY_LICENSES.md', 'LICENSE'):
        (folder / name).write_text('text\n')
    (folder / 'job.sh').write_text('#!/bin/bash\n#SBATCH -A ACCOUNT\n#SBATCH -p PARTITION\necho "$HOME"\n')
    os.chmod(folder / 'job.sh', 0o755)
    (folder / 'tool.py').write_text('token_budget = 200000\nname = "a_long_name_of_a_setting_2"\n')
    return folder


def put(folder, path, data, mode=None):
    p = folder / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode())
    if mode:
        os.chmod(p, mode)


def zipped(name, data):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        z.writestr(name, data)
    return b.getvalue()


PNG = b'\x89PNG\r\n\x1a\n' + bytes(range(256))
PRIVATE = 'zebra' + '-cluster'
# (rule, what, [(path, content, mode)])
PLANTS = [
    ('home-path', 'a home path', [('a.py', 'ROOT = "%shome%salice/run"\n' % (SL, SL), None)]),
    ('home-path', 'a home path of another system', [('a.md', 'see C:' + '\\Users\\' + 'alice\\x\n', None)]),
    ('cluster-path', 'a path on a shared file system', [('a.sh', '#!/bin/bash\ncd %slustre%sfs1/group\n' % (SL, SL), None)]),
    ('cluster-path', 'a mounted path', [('a.md', 'kept under %smnt%sshare/x\n' % (SL, SL), None)]),
    ('cluster-path', 'the bare root of a file system', [('a.sh', '#!/bin/bash\nbwrap --tmpfs %s\n' % (SL + 'lustre'), None)]),
    ('email', 'an address', [('a.md', 'ask alice%scorp-mail.io\n' % AT, None)]),
    ('secret', 'a private key', [('a.txt', '-' * 5 + 'BEGIN RSA PRIVATE KEY' + '-' * 5 + '\nabc\n', None)]),
    ('secret', 'a provider key', [('a.py', 'k = "sk-' + 'ant-' + RANDOM + '"\n', None)]),
    ('secret', 'an Authorization header', [('a.sh', '#!/bin/bash\ncurl -H "Authorization' + ': Bearer ' + RANDOM + '" x\n', None)]),
    ('secret', 'a random value under a telling name', [('a.json', '{"api_key": "%s"}\n' % RANDOM[:28], None)]),
    ('secret', 'a long random string in an assignment', [('a.py', 'x = "%s"\n' % RANDOM, None)]),
    ('secret', 'a password in a URL', [('a.md', 'https:' + '//bob:' + 'hunter2pw' + AT + 'host.example.org/x\n', None)]),
    ('credential-file', 'a key file', [('keys/id_' + 'rsa', 'x\n', None)]),
    ('credential-file', 'a login file', [('home/auth' + '.json', '{}\n', None)]),
    ('empty-placeholder', 'an empty file named like a secret', [('api_token.txt', '', None)]),
    ('private-config', 'the settings of one site', [('site.json', '{}\n', None)]),
    ('slurm-account', 'an account on a job line', [('a.sh', '#!/bin/bash\n#SBATCH' + ' -A proj_alpha\n', None)]),
    ('slurm-account', 'an account on a command line', [('a.md', 'run `sbatch -' + 'A proj_alpha job.sh`\n', None)]),
    ('slurm-partition', 'a partition on a job line', [('a.sh', '#!/bin/bash\n#SBATCH' + ' --partition=gpu_fast\n', None)]),
    ('binary-file', 'a binary file', [('blob.bin', bytes(range(256)) * 4, None)]),
    ('large-file', 'a large text file', [('big.txt', ('x' * 99 + '\n') * 11000, None)]),
    ('file-type', 'a type that is not listed', [('notes.xyz', 'text\n', None)]),
    ('run-data', 'a job ID in a note', [('notes.md', 'GPU job ' + '7' * 8, None)]),
    ('run-data', 'a recorded job in a fixture', [('tests/data/x_replay.json', '{"job":"' + '8' * 8 + '"}', None)]),
    ('run-data', 'a real clock in compressed ballots', [('tests/data/x_ballots.json.gz', gzip.compress(b'[1700000000.1]'), None)]),
    ('run-data', 'a film', [('out/shot.mp4', b'\0\0\0\x18ftypmp42' + bytes(64), None)]),
    ('run-data', 'the event log of a run', [('run/events.jsonl', '{"t": 1}\n', None)]),
    ('run-data', 'a folder of frames', [('frames/%04d.png' % i, PNG, None) for i in range(1, 10)]),
    ('stray-file', 'a cache', [('__pycache__/a.cpython-311.pyc', b'\0\1\2', None)]),
    ('stray-file', 'a job log', [('slurm-123.out', 'done\n', None)]),
    ('odd-mode', 'a file anyone may write', [('a.txt', 'x\n', 0o666)]),
    ('odd-mode', 'an executable that is no script', [('a.txt', 'x\n', 0o755)]),
    ('private-pattern', 'a private name in a line', [('a.md', 'made on %s\n' % PRIVATE, None)]),
    ('private-pattern', 'a private name in a file name', [(PRIVATE + '.md', 'x\n', None)]),
    ('private-pattern', 'a private name in binary data', [('a.png', PNG + PRIVATE.encode() + b'\0', None)]),
    ('private-pattern', 'a private name in a gzip file', [('a.json.gz', gzip.compress(('{"host": "%s"}' % PRIVATE).encode(), mtime=0), None)]),
    ('private-pattern', 'a private name in a zip member', [('a.npz', zipped('x.txt', 'at ' + PRIVATE), None)]),
]


def test_scan(tmp):
    patterns = tmp / 'private.txt'
    patterns.write_text('# test\n%s\n' % PRIVATE.replace('-', '[-]'))
    rc, doc, out = scan(clean(tmp / 'clean'), '--patterns', patterns)
    check('scan: a clean folder passes', rc == 0 and doc.get('result') == 'PASS' and not doc.get('pending'), out)
    for n, (rule, what, files) in enumerate(PLANTS):
        folder = clean(tmp / ('plant%02d' % n))
        for path, data, mode in files:
            put(folder, path, data, mode)
        rc, doc, out = scan(folder, '--patterns', patterns)
        planted = {f[0].split('/')[0] for f in files}
        away = [f for f in doc.get('failures', []) if f['path'].split('!')[0].split('/')[0] not in planted]
        check('scan: %s is caught (%s)' % (what, rule), rc == 1 and rule in doc.get('failures_by_rule', {}) and not away, out)
    folder = clean(tmp / 'link')
    os.symlink('README.md', folder / 'also.md')
    rc, doc, out = scan(folder)
    check('scan: a symbolic link is caught (symlink)', rc == 1 and list(doc['failures_by_rule']) == ['symlink'], out)
    folder = clean(tmp / 'pending')
    (folder / 'LICENSE').unlink()
    rc, doc, out = scan(folder)
    check('scan: a missing LICENSE is pending, not a failure', rc == 0 and doc['pending'] == ['LICENSE is missing'], out)
    folder = clean(tmp / 'allow')
    put(folder, 'art/dot.png', PNG)
    allow = tmp / 'allow.txt'
    allow.write_text('binary-file art/*.png max=4096  # a test picture\n')
    rc, doc, out = scan(folder, '--allow', allow)
    check('scan: an allow entry lets a binary file through', rc == 0 and len(doc['let_through']) == 1, out)
    allow.write_text('binary-file art/*.png max=100  # a test picture\n')
    rc, doc, out = scan(folder, '--allow', allow)
    check('scan: ... but not over its size limit', rc == 1 and doc['failures_by_rule'] == {'binary-file': 1}, out)
    allow.write_text('binary-file art/*.png\n')
    rc, doc, out = scan(folder, '--allow', allow)
    check('scan: an allow entry without a reason is refused', rc == 2, out)


def test_repo(tmp):
    repo = clean(tmp / 'repo')
    sh('git', 'init', '-q', '--initial-branch=main', repo)
    sh('git', 'add', '-A', cwd=repo)
    sh('git', 'commit', '-q', '-m', 'nano code2video harness v0.0.1 Research Preview', cwd=repo)
    rc, doc, out = scan(repo)
    check('scan: a one-commit snapshot passes', rc == 0 and doc['read_as'].startswith('snapshot') and doc['repository']['commits'] == '1', out)
    (repo / 'left.md').write_text('x\n')
    rc, doc, out = scan(repo)
    check('scan: an untracked file is caught (untracked-file)', rc == 1 and doc['failures_by_rule'] == {'untracked-file': 1}, out)
    sh('git', 'add', '-A', cwd=repo)
    sh('git', 'commit', '-q', '-m', 'more', cwd=repo)
    rc, doc, out = scan(repo)
    check('scan: a second commit is caught (history)', rc == 1 and list(doc['failures_by_rule']) == ['history'], out)
    rc, doc, out = scan(repo, '--checkout')
    check('scan: --checkout reads the tracked files and leaves the history alone', rc == 0 and doc['read_as'].startswith('checkout'), out)
    repo = clean(tmp / 'repo2')
    sh('git', 'init', '-q', '--initial-branch=main', repo)
    sh('git', 'add', '-A', cwd=repo)
    sh('git', '-c', 'user.name=Alice', 'commit', '-q', '--author', 'Alice <alice%scorp-mail.io>' % AT, '-m', 'one', cwd=repo)
    rc, doc, out = scan(repo)
    check('scan: an address in the author line is caught (commit-meta)', rc == 1 and list(doc['failures_by_rule']) == ['commit-meta'], out)


def test_snapshot(tmp):
    src = tmp / 'src'
    for path, data, mode in [('VERSION', '1.2.3\n', None), ('run.sh', '#!/bin/bash\necho hi\n', 0o755), ('lib/a.py', 'A = 1\n', None),
                             ('docs/x.md', '# x\n', None), ('drop/internal.md', 'not for others\n', None), ('assets/big.bin', bytes(range(256)), None),
                             ('tools/release/exclude.txt', '# test\ndrop/\n', None)]:
        put(src, path, data, mode)
    sh('git', 'init', '-q', '--initial-branch=work', src)
    sh('git', 'add', '-A', cwd=src)
    sh('git', 'commit', '-q', '-m', 'first', cwd=src)
    (src / 'lib/a.py').write_text('A = 2\n')
    sh('git', 'commit', '-q', '-am', 'second', cwd=src)
    head = sh('git', 'rev-parse', 'HEAD', cwd=src).stdout.strip()
    private = tmp / 'private_list.txt'
    private.write_text('assets/*.bin\n')
    table = tmp / 'internal' / 'MAP.md'
    snap = [PY, HERE / 'snapshot.py', src, 'work']
    one, two = tmp / 'snap1', tmp / 'snap2'
    p = sh(*snap, one, '--exclude', private, '--map', table)
    check('snapshot: runs', p.returncode == 0, p.stdout + p.stderr)
    if p.returncode:
        return
    files = sorted(str(f.relative_to(one)) for f in one.rglob('*') if f.is_file() and '.git' not in f.relative_to(one).parts)
    check('snapshot: holds what the lists leave', files == ['RELEASE_MANIFEST.json', 'VERSION', 'docs/x.md', 'lib/a.py', 'run.sh', 'tools/release/exclude.txt'], files)
    text = (one / 'RELEASE_MANIFEST.json').read_text()
    doc = json.loads(text)
    check('snapshot: public name and release title', doc['name'] == 'nano code2video harness'
          and doc['title'] == 'nano code2video harness v1.2.3 Research Preview', doc['title'])
    check('snapshot: the manifest lists every file and no source commit or local path',
          [f['path'] for f in doc['files']] == [f for f in files if f != 'RELEASE_MANIFEST.json'] and doc['version'] == '1.2.3'
          and head not in text and head[:10] not in text and str(tmp) not in text and {f['mode'] for f in doc['files']} == {'644', '755'}, text)
    log = sh('git', 'log', '--format=%an <%ae> %s|%P', cwd=one).stdout.strip()
    check('snapshot: one commit on main, neutral author, fixed message', log == 'nano code2video harness release <c2v%slocalhost> nano code2video harness v1.2.3 Research Preview|' % AT
          and sh('git', 'rev-parse', '--abbrev-ref', 'HEAD', cwd=one).stdout.strip() == 'main', log)
    check('snapshot: the content is the tree the manifest records',
          sh('git', 'rev-parse', 'HEAD:lib/a.py', cwd=one).stdout == sh('git', 'rev-parse', 'HEAD:lib/a.py', cwd=src).stdout, '')
    p = sh(*snap, two, '--exclude', private, '--map', table)
    ids = [sh('git', 'rev-parse', 'HEAD', 'HEAD^{tree}', cwd=d).stdout for d in (one, two)]
    check('snapshot: a second run gives the same tree and commit', p.returncode == 0 and ids[0] == ids[1] and len(ids[0]) > 80, ids)
    rows = [line for line in table.read_text().splitlines() if line.startswith('| 20')] if table.exists() else []
    check('snapshot: the map has a row for each run, with the source commit', len(rows) == 2 and all(head in r and 'work' in r for r in rows)
          and len(list((table.parent / 'MAP.records').glob('*.json'))) >= 1, rows)
    p = sh(*snap, one)
    check('snapshot: refuses an output folder that is not empty', p.returncode == 2 and 'not empty' in p.stderr, p.stderr)
    p = sh(PY, HERE / 'snapshot.py', src, 'no-such-commit', tmp / 'snap3')
    check('snapshot: refuses an unknown commit', p.returncode == 2 and 'not found' in p.stderr and not (tmp / 'snap3').exists(), p.stderr)
    p = sh(*snap, tmp / 'snap3', '--exclude', tmp / 'no-such-list.txt')
    check('snapshot: refuses a list that does not exist', p.returncode == 2 and 'not found' in p.stderr and not (tmp / 'snap3').exists(), p.stderr)
    p = sh(PY, HERE / 'snapshot.py', src, 'HEAD~1', tmp / 'snap3', '--version', '9.9.9')
    check('snapshot: refuses a --version that is not the VERSION of the commit', p.returncode == 2, p.stderr)
    (src / 'docs/x.md').write_text('# changed\n')
    p = sh(*snap, tmp / 'snap3')
    check('snapshot: refuses a checkout with changes', p.returncode == 2 and 'changes' in p.stderr and not (tmp / 'snap3').exists(), p.stderr)
    sh('git', 'checkout', '-q', '--', '.', cwd=src)
    sh('git', 'rm', '-q', 'VERSION', cwd=src)
    sh('git', 'commit', '-q', '-m', 'third', cwd=src)
    p = sh(*snap, tmp / 'snap3')
    check('snapshot: refuses a commit without a version', p.returncode == 2 and 'VERSION' in p.stderr, p.stderr)
    rc, doc, out = scan(one)
    check('scan: the snapshot is read as a repository of one commit', rc == 0 and doc['repository']['commits'] == '1'
          and sorted(doc['pending']) == ['LICENSE is missing', 'NOTICE is missing', 'THIRD_PARTY_LICENSES.md is missing'], out)
    p = sh('bash', HERE / 'verify_snapshot.sh', one, '--no-tree-checks')
    check('verify: the snapshot passes', p.returncode == 0 and p.stdout.strip().endswith('VERIFY PASS'), p.stdout + p.stderr)
    (two / 'lib/a.py').write_text('A = 3\n')
    sh('git', 'commit', '-q', '-am', 'changed behind the manifest', cwd=two)
    p = sh('bash', HERE / 'verify_snapshot.sh', two, '--no-tree-checks')
    check('verify: a snapshot changed behind its manifest fails', p.returncode == 1 and 'VERIFY FAIL' in p.stdout, p.stdout + p.stderr)
    p = sh('bash', HERE / 'verify_snapshot.sh', one)
    check('verify: a tree without the light checks of the project skips them and passes',
          p.returncode == 0 and p.stdout.count('\nskip  ') == 3 and p.stdout.strip().endswith('VERIFY PASS'), p.stdout + p.stderr)
    moved = tmp / 'moved'
    for path, data in [('VERSION', '1.2.3\n'), ('lib/configref.py', 'print("0 differences")\n'), ('tools/release/exclude.txt', '# test\n')]:
        put(moved, path, data)
    sh('git', 'init', '-q', '--initial-branch=work', moved)
    sh('git', 'add', '-A', cwd=moved)
    sh('git', 'commit', '-q', '-m', 'a check that left its place', cwd=moved)
    p = sh(PY, HERE / 'snapshot.py', moved, 'work', tmp / 'snap4')
    q = sh('bash', HERE / 'verify_snapshot.sh', tmp / 'snap4')
    check('verify: a light check that is in the tree but not at its place fails, it is not skipped',
          p.returncode == 0 and q.returncode == 1 and 'lib/configref.py' in q.stdout and q.stdout.count('\nskip  ') == 2
          and q.stdout.strip().endswith('VERIFY FAIL: 1 checks failed'), p.stderr + q.stdout + q.stderr)


def main():
    tmp = Path(tempfile.mkdtemp(prefix='c2v-release-selftest-'))
    try:
        test_scan(tmp)
        test_repo(tmp)
        test_snapshot(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('SELFTEST FAIL: %d' % len(failed) if failed else 'SELFTEST PASS')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
