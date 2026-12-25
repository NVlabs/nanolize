#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Make a release snapshot: one commit of a repository as a new repository with a single commit and no history.

    python3 tools/release/snapshot.py SOURCE_REPO COMMIT OUT_DIR [--exclude FILE ...] [--map FILE]
                                      [--version X.Y.Z] [--date YYYY-MM-DD] [--branch NAME]
                                      [--author-name NAME --author-email MAIL] [--allow-untracked]

What it does, in order:

1. Reads the tracked files of COMMIT with `git archive`. Nothing of the working folder is read, and the source
   repository is not written to.
2. Drops the paths the exclusion lists name: tools/release/exclude.txt as COMMIT holds it, then every list given
   with --exclude (private lists that stay outside the tree). The forms of a list are described in pathlist.py.
3. Checks every file it kept against the commit (the git blob id), so that an attribute of the source repository
   that rewrites files on export cannot change the content unseen.
4. Writes RELEASE_MANIFEST.json: version, date, every file with its size, mode and SHA-256, and the git tree
   hash of the files it lists. The manifest names neither the source commit nor any path outside the snapshot.
5. Makes a new repository in OUT_DIR on the branch `main` with one commit, message `nano code2video harness vX.Y.Z Research Preview`.
6. With --map, appends one row to that file (kept outside the snapshot): when, version, source repository, branch
   and commit, snapshot path, commit and tree, the exclusion lists with their SHA-256. A record with the dropped
   paths is written beside it.

It refuses to run when OUT_DIR exists and is not empty, when COMMIT is not found, when the source checkout has
changes (also untracked files, unless --allow-untracked), when a list given with --exclude does not exist, and
when the commit has no VERSION file and no --version is given. Nothing is published: the snapshot stays on disk.

The same commit, lists, version and date give the same tree hash and the same commit id:
- a git tree holds names, modes and content only; modes are set to 644 or 755 as the source commit records them;
- the manifest is written with its files in byte order of their paths and holds no time of day and no local path;
- the date is the day (UTC) of the source commit unless --date names another, and the snapshot's commit is dated
  00:00:00 UTC of that day; the settings of the machine's git (user, line endings, hooks, ignore files) are not read.
Another --date or another author changes the commit id and the manifest, never the content tree.
Standard library and git only."""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True           # no cache folder beside these tools: they may be run from inside a snapshot
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pathlist  # noqa: E402

NAME = 'nano code2video harness'
LABEL = 'Research Preview'
MANIFEST = 'RELEASE_MANIFEST.json'
TREE_LIST = 'tools/release/exclude.txt'
AUTHOR = (NAME + ' release', 'c2v@localhost')          # a neutral line; the real author line is the owner's decision
VERSION_RE = re.compile(r'\d+\.\d+\.\d+(?:[-+.][0-9A-Za-z.-]+)?')


class Refuse(Exception):
    pass


def quiet_env(extra=None):
    """An environment in which git reads no setting of this machine or person, and writes no lock it need not."""
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, GIT_CONFIG_NOSYSTEM='1',
               GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0', LC_ALL='C', TZ='UTC')
    env.update(extra or {})
    return env


def git(repo, *args, env=None, data=None, check=True, text=True):
    p = subprocess.run(['git', '-C', str(repo)] + list(args), input=data, capture_output=True, text=text, env=env or quiet_env())
    if check and p.returncode:
        raise Refuse('git %s failed: %s' % (' '.join(args[:2]), (p.stderr if text else p.stderr.decode(errors='replace')).strip()))
    return p


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def blob_id(data, algo):
    return hashlib.new(algo, b'blob %d\0' % len(data) + data).hexdigest()


def source_state(src, rev, allow_untracked):
    """The commit id, after the checks on the source repository."""
    if git(src, 'rev-parse', '--git-dir', check=False).returncode:
        raise Refuse('not a git repository: %s' % src)
    found = git(src, 'rev-parse', '--verify', '--quiet', rev + '^{commit}', check=False)
    if found.returncode:
        raise Refuse('source commit not found: %s' % rev)
    if git(src, 'rev-parse', '--is-bare-repository').stdout.strip() != 'true':
        changes = [line for line in git(src, 'status', '--porcelain', '--untracked-files=normal').stdout.splitlines()
                   if not (allow_untracked and line.startswith('??'))]
        if changes:
            raise Refuse('the source checkout has changes (%d); commit or remove them first:\n  %s'
                         % (len(changes), '\n  '.join(changes[:10])))
    return found.stdout.strip()


def branch_of(src, rev, commit, given):
    if given:
        return given
    if not git(src, 'rev-parse', '--verify', '--quiet', 'refs/heads/' + rev, check=False).returncode:
        return rev
    at = git(src, 'for-each-ref', '--points-at', commit, '--format=%(refname:short)', 'refs/heads').stdout.split()
    return ','.join(at) or '(no branch ends at this commit)'


def show(src, commit, path):
    """The bytes of a file of the commit, or None."""
    p = git(src, 'show', '%s:%s' % (commit, path), check=False, text=False)
    return None if p.returncode else p.stdout


def read_lists(src, commit, files):
    """[(label, sha256, patterns)]: the list in the tree first, then those of the command line."""
    lists = []
    inside = show(src, commit, TREE_LIST)
    if inside is not None:
        lists.append((TREE_LIST + ' (of the commit)', sha256(inside), pathlist.read(inside.decode())))
    for f in files:
        p = Path(f).resolve()
        if not p.is_file():
            raise Refuse('exclusion list not found: %s (a list that is named must exist; leave the option out to go without it)' % f)
        data = p.read_bytes()
        lists.append((str(p), sha256(data), pathlist.read(data.decode())))
    return lists


def extract(src, commit, out, rules):
    """Write the files of the commit that no list names. -> ({path: (mode, data)} as written, [(path, label, pattern)] dropped)."""
    kept, dropped = {}, []
    proc = subprocess.Popen(['git', '-C', str(src), 'archive', '--format=tar', commit], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, env=quiet_env())
    with tarfile.open(fileobj=proc.stdout, mode='r|') as tar:
        for m in tar:
            path = m.name.rstrip('/')
            parts = path.split('/')
            if m.isdir() or m.type in (tarfile.XGLTYPE, tarfile.XHDTYPE):
                continue
            if path.startswith('/') or '..' in parts or '.git' in parts or not path:
                raise Refuse('unsafe path in the commit: %r' % m.name)
            hit = rules.match(path)
            if hit:
                dropped.append((path, hit[0], hit[1]))
                continue
            dest = out / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            if m.issym():
                os.symlink(m.linkname, dest)
                kept[path] = ('link', m.linkname.encode())
            elif m.isreg():
                data = tar.extractfile(m).read()
                dest.write_bytes(data)
                mode = '755' if m.mode & 0o100 else '644'
                os.chmod(dest, int(mode, 8))
                kept[path] = (mode, data)
            else:
                raise Refuse('not a file, a folder or a link in the commit: %r' % m.name)
    err = proc.stderr.read().decode(errors='replace')
    if proc.wait():
        raise Refuse('git archive failed: %s' % err.strip())
    return kept, dropped


def compare(src, commit, kept, rules):
    """Every kept file is the blob the commit names, with its mode; nothing was added or lost on the way.
    -> [paths of submodules, which a snapshot cannot hold]."""
    algo = (git(src, 'rev-parse', '--show-object-format', check=False).stdout.strip() or 'sha1')
    listed, modules = set(), []
    for row in git(src, 'ls-tree', '-r', '-z', '--full-tree', commit).stdout.split('\0'):
        if not row:
            continue
        meta, path = row.split('\t', 1)
        mode, kind, oid = meta.split()
        if kind == 'commit':
            modules.append(path)
            continue
        if rules.match(path):
            continue
        listed.add(path)
        if path not in kept:
            raise Refuse('a file of the commit did not arrive (an export-ignore attribute?): %s' % path)
        got_mode, data = kept[path]
        want_mode = {'100644': '644', '100755': '755', '120000': 'link'}.get(mode)
        if got_mode != want_mode or blob_id(data, algo) != oid:
            raise Refuse('a file changed on export (an attribute of the source repository: export-subst, line endings?): %s' % path)
    extra = sorted(set(kept) - listed)
    if extra:
        raise Refuse('files arrived that the commit does not list: %s' % ', '.join(extra[:5]))
    return modules


def manifest_text(version, date, tree, kept):
    files = [dict(path=p, size=len(kept[p][1]), mode=kept[p][0], sha256=sha256(kept[p][1]))
             for p in sorted(kept, key=lambda s: s.encode())]
    doc = dict(format=1, name=NAME, version=version, title='%s v%s %s' % (NAME, version, LABEL), date=date, tree=tree,
               tree_is='the git tree (sha1) of the files listed here; this manifest is not one of them',
               file_count=len(files), total_bytes=sum(f['size'] for f in files), files=files)
    return json.dumps(doc, indent=1) + '\n'


def make_repo(out, version, date, author, kept):
    """One commit on `main`. -> (commit id, tree of the commit, tree of the content without the manifest)."""
    when = '%d +0000' % int(datetime.datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=datetime.timezone.utc).timestamp())
    env = quiet_env(dict(GIT_AUTHOR_NAME=author[0], GIT_AUTHOR_EMAIL=author[1], GIT_AUTHOR_DATE=when,
                         GIT_COMMITTER_NAME=author[0], GIT_COMMITTER_EMAIL=author[1], GIT_COMMITTER_DATE=when))
    plain = ['-c', 'core.autocrlf=false', '-c', 'core.fileMode=true', '-c', 'core.hooksPath=' + os.devnull,
             '-c', 'core.attributesFile=' + os.devnull, '-c', 'core.excludesFile=' + os.devnull, '-c', 'commit.gpgSign=false']
    empty = tempfile.mkdtemp(prefix='c2v-snapshot-')
    try:
        git(out, 'init', '-q', '--initial-branch=main', '--object-format=sha1', '--template=' + empty, env=env)
    finally:
        shutil.rmtree(empty, ignore_errors=True)
    git(out, *plain, 'add', '--force', '--all', env=env)
    content_tree = git(out, 'write-tree', env=env).stdout.strip()
    (out / MANIFEST).write_text(manifest_text(version, date, content_tree, kept))
    os.chmod(out / MANIFEST, 0o644)
    git(out, *plain, 'add', '--force', MANIFEST, env=env)
    git(out, *plain, 'commit', '-q', '--no-verify', '-m', '%s v%s %s' % (NAME, version, LABEL), env=env)
    git(out, 'prune', '--expire=now', env=env)       # the tree without the manifest was written to be measured; no commit holds it
    commit = git(out, 'rev-parse', 'HEAD', env=env).stdout.strip()
    tree = git(out, 'rev-parse', 'HEAD^{tree}', env=env).stdout.strip()
    held = dict(reversed(row.split('\t', 1)) for row in git(out, 'ls-tree', '-r', '-z', 'HEAD', env=env).stdout.split('\0') if row)
    if sorted(held) != sorted(list(kept) + [MANIFEST]):
        raise Refuse('the commit does not hold exactly the files that were written')
    for path, (_, data) in kept.items():             # no attribute file inside the tree rewrote a file on its way in
        if held[path].split()[2] != blob_id(data, 'sha1'):
            raise Refuse('the new repository holds other bytes than were written (an attribute file in the tree?): %s' % path)
    left = git(out, *plain, 'status', '--porcelain', '--ignored', env=env).stdout.strip()
    if left or git(out, 'rev-list', '--count', '--all', env=env).stdout.strip() != '1':
        raise Refuse('the new repository is not one clean commit: %s' % left[:300])
    return commit, tree, content_tree


def cell(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')


MAP_HEAD = """# Snapshot map (internal: never publish, never copy into a release tree)

One row per release snapshot made by `tools/release/snapshot.py --map`: which commit of which repository a
snapshot was made from. Rows are only appended. The record named in the last column lists the dropped paths.

| made (UTC) | version | source repository | source branch | source commit | snapshot path | snapshot commit | snapshot tree | content tree | files | dropped | exclusion lists (sha256) | author | manifest date | record |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
"""


def write_map(path, row, record):
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    folder = path.parent / (path.stem + '.records')
    folder.mkdir(exist_ok=True)
    name = '%s-%s.json' % (row['made'].replace(':', '').replace('-', ''), row['snapshot_commit'][:12])
    (folder / name).write_text(json.dumps(dict(row, **record), indent=1) + '\n')
    lists = '; '.join('%s (%s)' % (label, digest) for label, digest, _ in record['lists']) or 'none'
    cols = [row['made'], row['version'], row['source_repo'], row['source_branch'], row['source_commit'], row['snapshot_path'],
            row['snapshot_commit'], row['snapshot_tree'], row['content_tree'], row['files'], row['dropped'], lists,
            '%s <%s>' % tuple(row['author']), row['manifest_date'], folder.name + '/' + name]
    new = not path.exists() or not path.read_text().strip()
    with path.open('a') as f:
        if new:
            f.write(MAP_HEAD)
        f.write('| ' + ' | '.join(cell(c) for c in cols) + ' |\n')
    return folder / name


def run(args):
    src, out = Path(args.source).resolve(), Path(args.out).resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise Refuse('the output folder exists and is not empty: %s' % out)
    commit = source_state(src, args.commit, args.allow_untracked)
    top = git(src, 'rev-parse', '--show-toplevel', check=False).stdout.strip()
    if top and (out == Path(top) or Path(top) in out.parents):
        raise Refuse('the output folder is inside the source checkout: %s' % out)
    if args.map and (Path(args.map).resolve() == out or out in Path(args.map).resolve().parents):
        raise Refuse('the map must stay outside the snapshot: %s' % args.map)

    held = show(src, commit, 'VERSION')
    version = held.decode().strip() if held is not None else None
    if args.version and version and args.version != version:
        raise Refuse('--version %s is not the VERSION of the commit (%s)' % (args.version, version))
    version = version or args.version
    if not version:
        raise Refuse('the commit has no VERSION file; name the version with --version')
    if not VERSION_RE.fullmatch(version):
        raise Refuse('not a version: %r' % version)
    date = args.date or datetime.datetime.fromtimestamp(
        int(git(src, 'show', '-s', '--format=%ct', commit).stdout), datetime.timezone.utc).strftime('%Y-%m-%d')
    datetime.datetime.strptime(date, '%Y-%m-%d')
    author = (args.author_name or AUTHOR[0], args.author_email or AUTHOR[1])
    lists = read_lists(src, commit, args.exclude)
    rules = pathlist.PathList()
    for label, _, patterns in lists:
        rules.add(label, patterns)

    made_here = not out.exists()
    out.mkdir(parents=True, exist_ok=True)
    try:
        kept, dropped = extract(src, commit, out, rules)
        if not kept:
            raise Refuse('nothing is left of the commit after the exclusion lists')
        if MANIFEST in kept:
            raise Refuse('the commit already holds a %s' % MANIFEST)
        modules = compare(src, commit, kept, rules)
        snap_commit, tree, content_tree = make_repo(out, version, date, author, kept)
    except BaseException:
        if made_here:
            shutil.rmtree(out, ignore_errors=True)
        else:
            for p in out.iterdir():
                shutil.rmtree(p, ignore_errors=True) if p.is_dir() and not p.is_symlink() else p.unlink()
        raise

    links = sorted(p for p in kept if kept[p][0] == 'link')
    used = {}
    for path, label, pattern in dropped:
        used[(label, pattern)] = used.get((label, pattern), 0) + 1
    print('snapshot    %s' % out)
    print('version     %s (%s v%s %s), manifest date %s' % (version, NAME, version, LABEL, date))
    print('files       %d kept (%d bytes), %d dropped; manifest %s' % (len(kept), sum(len(d) for _, d in kept.values()), len(dropped), MANIFEST))
    for label, digest, patterns in lists:
        print('list        %s  sha256 %s  %d patterns, %d paths dropped' % (label, digest, len(patterns), sum(n for (la, _), n in used.items() if la == label)))
    for (label, pattern), n in sorted(used.items()):
        print('  dropped   %5d  by %r' % (n, pattern))
    if not lists:
        print('list        none: the commit has no %s and no --exclude was given' % TREE_LIST)
    for p in links:
        print('WARNING     a symbolic link was kept: %s' % p)
    for p in modules:
        print('WARNING     a submodule of the commit is not in the snapshot: %s' % p)
    print('author      %s <%s>%s' % (author[0], author[1], '  (the neutral default; the real author line is the owner\'s decision)' if author == AUTHOR else ''))
    print('tree        %s  (the snapshot commit)' % tree)
    print('content     %s  (the tree without %s, as the manifest records it)' % (content_tree, MANIFEST))
    print('commit      %s  on main' % snap_commit)
    if args.map:
        row = dict(made=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), version=version,
                   source_repo=str(src), source_branch=branch_of(src, args.commit, commit, args.branch), source_commit=commit,
                   snapshot_path=str(out), snapshot_commit=snap_commit, snapshot_tree=tree, content_tree=content_tree,
                   files=len(kept), dropped=len(dropped), author=list(author), manifest_date=date)
        record = dict(lists=[[label, digest, patterns] for label, digest, patterns in lists],
                      dropped_paths=[list(d) for d in dropped], links=links, submodules=modules)
        print('map         %s (row appended; record %s)' % (Path(args.map).resolve(), write_map(args.map, row, record).name))
    else:
        print('map         none (--map not given): this snapshot is recorded nowhere')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='Make a release snapshot (one commit, no history) of a commit of a repository.',
                                 epilog='The whole description is at the top of this file.')
    ap.add_argument('source', metavar='SOURCE_REPO')
    ap.add_argument('commit', metavar='COMMIT')
    ap.add_argument('out', metavar='OUT_DIR')
    ap.add_argument('--exclude', action='append', default=[], metavar='FILE', help='a further exclusion list (may be given more than once)')
    ap.add_argument('--map', metavar='FILE', help='append a row to this internal map (outside the snapshot)')
    ap.add_argument('--version', help='the version, for a commit without a VERSION file')
    ap.add_argument('--date', help='the date of the manifest and of the commit (default: the UTC day of the source commit)')
    ap.add_argument('--branch', help='the source branch to write into the map (default: found from COMMIT)')
    ap.add_argument('--author-name')
    ap.add_argument('--author-email')
    ap.add_argument('--allow-untracked', action='store_true', help='do not refuse for untracked files in the source checkout')
    args = ap.parse_args(argv)
    try:
        return run(args)
    except Refuse as e:
        print('snapshot.py: refused: %s' % e, file=sys.stderr)
        return 2
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        print('snapshot.py: failed: %s' % e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
