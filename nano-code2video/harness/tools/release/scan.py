#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The gate of a release snapshot: look through a folder for what must not be published.

    python3 tools/release/scan.py DIR [--patterns FILE ...] [--allow FILE ...] [--json OUT] [--checkout] [--quiet]

DIR is a snapshot made by snapshot.py (every file on disk is read, and the repository itself is checked), or,
with --checkout, the working folder of a candidate (only the files git tracks are read; the checks of the
repository are left out). A folder that is no repository is read whole.

Rules that fail the scan (the exit code is 0 only when none of them has a finding that is not let through):

  home-path          an absolute path of a person's home; the sandbox home named in the settings is no finding
  cluster-path       an absolute path on a shared file system: a path below one of the roots of the settings, or
                     the bare root of a file system that is named there
  email              an e-mail address (documentation domains are let through)
  secret             a private key, a key or token of a common provider, an Authorization header, a password in a
                     URL, a long random string in an assignment. The value is never printed.
  credential-file    a file named like a login, key or token file
  empty-placeholder  an empty file with a name that says secret, token, key or login
  private-config     the settings file of one site, the settings folder of a local tool
  slurm-account      a concrete account on an #SBATCH line or after sbatch/srun/salloc
  slurm-partition    a concrete partition on an #SBATCH line
  binary-file        a file that is not text and is not let through by an allow entry, or is over its size limit
  large-file         a text file over the size limit
  file-type          a text file of a type that is not on the list of the settings
  run-data           render output and run data: films, sound, caches, scene files, folders of numbered frames,
                     the event log and scheduler files, recorded job numbers and real clocks in replay fixtures
  stray-file         caches and what editors and jobs leave behind; a repository inside the tree
  symlink            a symbolic link
  odd-mode           a special file, set-id or sticky bits, writable by everyone, executable without "#!", a submodule
  private-pattern    a match of a private pattern (--patterns), in a line, a file name, the readable strings of a
                     binary file, or the author and message of the snapshot's commit
  untracked-file     a file of a snapshot that its commit does not hold as it is: untracked, ignored or changed
  history            a snapshot whose repository is more than one commit: further commits, refs that point
                     elsewhere, a shallow or grafted history, objects that no commit reaches
  commit-meta        an e-mail address or a path of the rules above in the author or message of the commit

Reported apart, never as a failure:

  owner decision pending   VERSION, NOTICE, THIRD_PARTY_LICENSES.md or LICENSE is missing
  notes                    pictures that carry metadata blocks, tags, empty files, text that is not UTF-8, ...

Private patterns are not kept in the tree. Each --patterns file has one regular expression per line (Python
`re`, tried on every line; a line that starts with "#" is a comment); the same line given twice counts once.

A finding that is right to keep is let through by an allow entry: tools/release/scan_allow.txt beside this
file, and every file given with --allow. One entry per line:

    RULE  PATH-PATTERN  [match=REGEX]  [max=BYTES]  [sha256=HEX]  # why

RULE is one of the names above, PATH-PATTERN a pattern of pathlist.py; match= limits the entry to findings whose
matched text the expression is found in, sha256= to one content of the file, max= is the size limit of a
binary-file entry (default: binary_max_bytes of the settings). The reason after "#" is required. What was let
through is listed in the report with its reason; an entry that let nothing through is named too.

A .gz file and the members of a zip archive (.zip, .npz) are opened and read like files. Other archives are
binary files that nothing looks into.

The lists the generic rules read are in scan_settings.json beside this file (--settings names another).
Standard library and git only; one process."""
import argparse
import bisect
import gzip
import hashlib
import io
import json
import math
import os
import re
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True           # no cache folder beside these tools: they may be run from inside a snapshot
sys.path.insert(0, str(HERE))
import pathlist  # noqa: E402

FAIL_RULES = ('home-path', 'cluster-path', 'email', 'secret', 'credential-file', 'empty-placeholder', 'private-config',
              'slurm-account', 'slurm-partition', 'binary-file', 'large-file', 'file-type', 'run-data', 'stray-file',
              'symlink', 'odd-mode', 'private-pattern', 'untracked-file', 'history', 'commit-meta')
BINARY_TEXT_RULES = ('home-path', 'cluster-path', 'email', 'secret', 'private-pattern')
MAGIC = [(b'\x89PNG\r\n\x1a\n', 'PNG picture'), (b'\xff\xd8\xff', 'JPEG picture'), (b'\x1f\x8b', 'gzip data'),
         (b'PK\x03\x04', 'zip archive'), (b'\x93NUMPY', 'NumPy array'), (b'\x00\x01\x00\x00', 'TrueType font'),
         (b'OTTO', 'OpenType font'), (b'wOF', 'web font'), (b'\x7fELF', 'ELF program'), (b'%PDF', 'PDF document'),
         (b'GIF8', 'GIF picture'), (b'RIFF', 'RIFF media'), (b'BLENDER', 'Blender scene'), (b'\x76\x2f\x31\x01', 'OpenEXR picture'),
         (b'SQLite format 3', 'SQLite database'), (b'\x80\x04', 'Python pickle'), (b'\x28\xb5\x2f\xfd', 'zstd data'),
         (b'BZh', 'bzip2 data'), (b'\xfd7zXZ', 'xz data'), (b'7z\xbc\xaf', '7z archive')]
LOWER = {c: c + 32 for c in range(65, 91)}
SECRETS = [
    ('private key block', r'-{5}BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-{5}', None, ('PRIVATE KEY',)),
    ('provider key (sk-ant)', r'(?<![\w-])sk-ant-[A-Za-z0-9_-]{20,}', None, ('sk-ant-',)),
    ('provider key (sk-)', r'(?<![\w-])sk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{20,}', 'mixed', ('sk-',)),
    ('GitHub token', r'(?<![\w-])(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{22,})', None, ('ghp_', 'gho_', 'ghu_', 'ghs_', 'ghr_', 'github_pat_')),
    ('AWS access key id', r'(?<![A-Za-z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Za-z0-9])', None, ('AKIA', 'ASIA')),
    ('Google API key', r'(?<![\w-])AIza[0-9A-Za-z_-]{35}', None, ('AIza',)),
    ('Slack token', r'(?<![\w-])xox[abeoprs]-[A-Za-z0-9-]{10,}', None, ('xox',)),
    ('Slack webhook', r'hooks\.slack\.com/services/[A-Za-z0-9/]{20,}', None, ('hooks.slack.com',)),
    ('Hugging Face token', r'(?<![\w-])hf_[A-Za-z0-9]{30,}', None, ('hf_',)),
    ('JSON web token', r'(?<![\w-])eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}', None, ('eyJ',)),
    ('key with a provider prefix', r'(?<![\w-])[a-z]{2,10}(?:api|key|tok|pat)[-_]([A-Za-z0-9_-]{24,})', 'random', ('api-', 'api_', 'key-', 'key_', 'tok-', 'tok_', 'pat-', 'pat_')),
    ('Authorization header', r'(?i)\bAuthorization\b["\']?[ \t]*[:=][ \t]*["\']?(?:Bearer|Basic|Token)[ \t]+([^\s"\'<>{}$%]{8,})', 'given', ('authorization',)),
    ('bearer token', r'\bBearer[ \t]+([A-Za-z0-9._~+/-]{20,}={0,2})', 'given', ('Bearer',)),
    ('password in a URL', r'[a-z][a-z0-9+.-]*://[^\s/:@"\']+:([^\s/:@"\']{3,})@', 'given', ('://',)),
]                    # (name, expression, how the value is judged, words of which one must be in a text before the expression is tried)


class Stop(Exception):
    pass


def entropy(s):
    """Bits per character of a string (Shannon)."""
    if not s:
        return 0.0
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in (s.count(ch) for ch in set(s)))


def alternatives(words):
    return '|'.join(re.escape(w) for w in sorted(words, key=len, reverse=True))


def what_is(data):
    for magic, name in MAGIC:
        if data.startswith(magic):
            return name
    return 'binary data'


def is_binary(data):
    head = data[:8192]
    if b'\0' in head:
        return True
    odd = sum(1 for b in head if b < 9 or 13 < b < 32 and b != 27)
    return bool(head) and odd / len(head) > 0.10


class Scanner:
    def __init__(self, settings, patterns, allows):
        S = self.S = settings
        self.patterns = patterns                     # [(text, compiled)]
        self.allows = allows                         # [dict(rule, glob, fits, match, max, sha256, why, source, used)]
        self.findings, self.notes, self.pending = [], [], []
        self.seen = set()
        self.digests, self.sizes = {}, {}
        self.counts = dict(files=0, text=0, binary=0, bytes=0, members=0)
        self.placeholder = set(S['placeholder_words'])
        self.home = re.compile(r'(?<![\w.~$}-])/(?:%s)/([A-Za-z0-9_][A-Za-z0-9._-]*)' % alternatives(S['home_roots']))
        self.winhome = re.compile(r'(?<![A-Za-z])[A-Za-z]:\\{1,2}Users\\{1,2}([^\\\s"\'<>|]+)')
        self.cluster = re.compile(r'(?<![\w.~$}>*-])/(?:(?:%s)(?![\w.-])|(?:%s)(?=/[\w.$-]))'
                                  % (alternatives(S['cluster_fs_names']), alternatives(S['cluster_roots'])))
        self.email = re.compile(r'(?<![\w.%+@/-])[A-Za-z0-9][A-Za-z0-9._%+-]*@(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+([A-Za-z]{2,24})(?![\w-])')
        self.email_ok = [re.compile(p) for p in S['email_allowed']]
        self.not_tld = set(S['email_not_tld'])
        self.job_number = re.compile(r'(?i)\bjobs?[ \t#:]+\d{7,}\b|\b(?:slurm|dry)-\d{7,}\b')
        self.replay_value = re.compile(r'"job"\s*:\s*"?\d{6,}\b|(?<=[\[:,])\s*1[6-9]\d{8}(?:\d{3})?\b')
        self.sbatch_account = re.compile(r'#SBATCH[ \t]+(?:-A|--account)(?:[ \t]+|=)([^\s#\'"\\,;)]+)')
        self.sbatch_partition = re.compile(r'#SBATCH[ \t]+(?:-p|--partition)(?:[ \t]+|=)([^\s#\'"\\;)]+)')
        self.cmd_account = re.compile(r'\b(?:sbatch|srun|salloc)\b[^\n]*?[ \t](?:-A|--account)(?:[ \t]+|=)([^\s\'"#,)\]]+)')
        self.secrets = [(name, re.compile(rx), how, words) for name, rx, how, words in SECRETS]
        self.stems = sorted({re.match(r'[a-z]+', w).group(0) for w in S['secret_words']})    # the plain start of each word
        self.home_words = ['/%s/' % r for r in S['home_roots']]
        self.cluster_words = ['/%s/' % r for r in S['cluster_roots']] + ['/' + r for r in S['cluster_fs_names']]
        self.named = re.compile(r'(?i)(?<![A-Za-z0-9_.-])([A-Za-z0-9_.-]*(?:%s)[A-Za-z0-9_.-]*)["\']?[ \t]*(?::|=(?!=))[ \t]*["\']?([A-Za-z0-9+/_~.-]{20,}={0,2})'
                                % '|'.join(S['secret_words']))
        self.unnamed = re.compile(r'[:=][ \t]*["\']([A-Za-z0-9+/_-]{32,}={0,2})["\']')
        self.frame = re.compile(r'^.*?\d{3,}$')
        self.cred = pathlist.PathList().add('credential', S['credential_names'])
        self.private_config = pathlist.PathList().add('config', S['private_config'])
        self.stray = pathlist.PathList().add('stray', S['stray_names'])
        self.secret_name = re.compile('(?i)' + alternatives(S['placeholder_name_words']))

    # ------------------------------------------------------------------ findings

    def add(self, rule, path, line, text, detail='', shown=None):
        key = (rule, path, line, detail if rule == 'private-pattern' else '')
        if key in self.seen:
            return
        self.seen.add(key)
        self.findings.append(dict(rule=rule, path=path, line=line, detail=detail, match=text,
                                  text=text if shown is None else shown))

    def note(self, kind, text):
        self.notes.append((kind, text))

    def is_placeholder(self, value):
        v = value.strip('"\'')
        return (not v or bool(re.search(r'[$<>{}%@*]|\.\.\.', v)) or v in self.placeholder
                or bool(re.fullmatch(r'[A-Z][A-Z0-9_]*', v)) or bool(re.fullmatch(r'(.)\1*', v)))

    @staticmethod
    def mixed(v):
        return bool(re.search(r'\d', v)) and bool(re.search(r'[A-Za-z]', v))

    def random_like(self, v, floor):
        """A value that reads like a key and not like a name, a path or an expression of a program."""
        if self.is_placeholder(v) or not self.mixed(v) or entropy(v) < floor:
            return False
        if v.startswith(('/', './', '../', '~')) or re.search(r'(?:^|/)[\w.-]+\.[A-Za-z]{1,5}$', v) and '/' in v:
            return False                                                             # a path
        if re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+', v):                      # a.b.c: an attribute of a program
            return False
        if re.fullmatch(r'[a-z_][a-z0-9_]*', v) or re.fullmatch(r'[a-z][a-z0-9-]*', v) or re.fullmatch(r'[A-Z_][A-Z0-9_]*', v):
            return False                                                             # a name in one case
        if re.fullmatch(r'[\d.+-]+(?:[eE][\d+-]+)?', v) or re.fullmatch(r'v?\d+(?:\.\d+)+[\w.-]*', v):
            return False                                                             # a number, a version
        return True

    # ------------------------------------------------------------------ text

    def scan_text(self, path, text, rules=None, binary=False):
        """Every rule that reads lines, on one text. With binary=True the text is the readable strings of a binary file."""
        starts = [0] + [m.end() for m in re.finditer('\n', text)]

        def at(pos):
            n = bisect.bisect_right(starts, pos)
            end = starts[n] - 1 if n < len(starts) else len(text)
            return (0 if binary else n), text[starts[n - 1]:end]

        def snip(line, pos_in_line, width=150):
            if len(line) <= width:
                return line.strip()
            a = max(0, pos_in_line - width // 2)
            return ('…' if a else '') + line[a:a + width].strip() + '…'

        def put(rule, m, detail='', secret=False):
            if rules and rule not in rules:
                return
            n, line = at(m.start())
            shown = ('(value not shown: %d characters)' % len(m.group(0))) if secret else snip(line, m.start() - starts[bisect.bisect_right(starts, m.start()) - 1])
            self.add(rule, path, n, m.group(0), detail, shown=('%s %s' % (detail, shown)).strip() if secret else shown)

        def tried(rx, words, where=None):
            """The matches of an expression, tried only on a text that holds one of its words."""
            return rx.finditer(text) if any(w in (where or text) for w in words) else ()

        low = text.translate(LOWER)                    # ASCII only, so that a place in `low` is the same place in `text`
        for m in tried(self.home, self.home_words):
            if m.group(1) not in self.S['home_allowed_names']:
                put('home-path', m)
        for m in tried(self.winhome, ('Users',)):
            if m.group(1) not in self.S['home_allowed_names']:
                put('home-path', m)
        for m in tried(self.cluster, self.cluster_words):
            put('cluster-path', m)
        for m in tried(self.email, ('@',)):
            if m.group(1).lower() not in self.not_tld and not any(p.fullmatch(m.group(0)) for p in self.email_ok):
                put('email', m)
        for name, rx, how, words in self.secrets:
            for m in tried(rx, words, low if name == 'Authorization header' else None):
                v = m.group(m.lastindex or 0)
                if how == 'mixed' and not self.mixed(v) or how == 'random' and not self.random_like(v, self.S['entropy_named']) \
                        or how == 'given' and self.is_placeholder(v):
                    continue
                put('secret', m, name, secret=True)
        if not binary:
            lines = set()                              # the lines that hold a telling word; only they are read closely
            for stem in self.stems:
                pos = low.find(stem)
                while pos >= 0:
                    lines.add(bisect.bisect_right(starts, pos) - 1)
                    pos = low.find(stem, starts[bisect.bisect_right(starts, pos)] if bisect.bisect_right(starts, pos) < len(starts) else len(low))
            for i in sorted(lines):
                for m in self.named.finditer(text, starts[i], starts[i + 1] if i + 1 < len(starts) else len(text)):
                    if self.random_like(m.group(2), self.S['entropy_named']):
                        put('secret', m, 'long random value given to "%s"' % m.group(1)[:40], secret=True)
            for m in self.unnamed.finditer(text):
                v = m.group(1)
                if re.search('[a-z]', v) and re.search('[A-Z]', v) and self.random_like(v, self.S['entropy_any']):
                    put('secret', m, 'long random string in an assignment', secret=True)
            for m in tried(self.job_number, ('job', 'slurm-', 'dry-'), low):
                put('run-data', m, 'recorded job number', secret=True)
            # Replay clocks use a synthetic epoch. Also inspect decompressed ballots.
            if path.startswith('tests/data/') and path.endswith(('_replay.json', '_ballots.json.gz!gunzip', '_ballots.json', 'farm_open.json')):
                for m in self.replay_value.finditer(text):
                    put('run-data', m, 'recorded job or wall-clock time', secret=True)
            for m in tried(self.sbatch_account, ('#SBATCH',)):
                if not self.is_placeholder(m.group(1)):
                    put('slurm-account', m)
            for m in tried(self.cmd_account, ('sbatch', 'srun', 'salloc')):
                if not self.is_placeholder(m.group(1)):
                    put('slurm-account', m)
            for m in tried(self.sbatch_partition, ('#SBATCH',)):
                if not all(self.is_placeholder(v) for v in m.group(1).split(',')):
                    put('slurm-partition', m)
        for source, rx in self.patterns:
            for m in rx.finditer(text):
                if m.group(0):
                    put('private-pattern', m, source)

    def scan_content(self, path, data, top=True):
        """One file's bytes, or the bytes of a member of an archive (top=False)."""
        if is_binary(data):
            self.counts['binary' if top else 'members'] += 1
            strings = '\n'.join(m.group(0).decode('ascii') for m in re.finditer(rb'[\x20-\x7e]{6,}', data))
            self.scan_text(path, strings, rules=BINARY_TEXT_RULES, binary=True)
            self.look_into(path, data)
            return True
        self.counts['text' if top else 'members'] += 1
        try:
            text = data.decode('utf-8')
        except UnicodeDecodeError:
            text = data.decode('utf-8', errors='replace')
            self.note('encoding', '%s: text that is not UTF-8' % path)
        self.scan_text(path, text)
        return False

    def look_into(self, path, data):
        limit = self.S['container_max_bytes']
        if data.startswith(b'\x1f\x8b') and '!' not in path:
            try:
                inner = gzip.GzipFile(fileobj=io.BytesIO(data)).read(limit + 1)
            except (OSError, EOFError) as e:
                return self.note('archive', '%s: gzip data that cannot be opened (%s)' % (path, e))
            if len(inner) > limit:
                return self.note('archive', '%s: more than %d bytes inside; not read' % (path, limit))
            self.scan_content(path + '!gunzip', inner, top=False)
        elif data.startswith(b'PK\x03\x04') and '!' not in path:
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    for info in z.infolist():
                        if info.is_dir():
                            continue
                        if info.file_size > limit:
                            self.note('archive', '%s!%s: more than %d bytes; not read' % (path, info.filename, limit))
                            continue
                        for source, rx in self.patterns:
                            for m in rx.finditer(info.filename):
                                self.add('private-pattern', '%s!%s' % (path, info.filename), 0, m.group(0), source, shown='(in the name of the member)')
                        self.scan_content('%s!%s' % (path, info.filename), z.read(info), top=False)
            except (zipfile.BadZipFile, OSError, RuntimeError) as e:
                self.note('archive', '%s: a zip archive that cannot be opened (%s)' % (path, e))
        if data.startswith(b'\xff\xd8\xff'):
            blocks, i = [], 2                          # the segments before the picture data: APPn blocks and comments
            while i + 4 <= len(data) and data[i] == 0xFF and data[i + 1] != 0xDA:
                n = int.from_bytes(data[i + 2:i + 4], 'big')
                seg = data[i + 4:i + 2 + n]
                kind = {0xE1: 'EXIF' if seg.startswith(b'Exif') else 'XMP' if seg.startswith(b'http') else 'APP1',
                        0xE2: 'ICC profile' if seg.startswith(b'ICC_PROFILE') else 'APP2', 0xED: 'IPTC',
                        0xFE: 'comment "%s"' % ''.join(chr(b) if 32 <= b < 127 else ' ' for b in seg[:60]).strip()}.get(data[i + 1])
                if kind:
                    blocks.append(kind)
                i += 2 + max(n, 2)
            if blocks:
                self.note('picture-metadata', '%s: %s' % (path, ', '.join(blocks[:8])))
        elif data.startswith(b'\x89PNG'):
            blocks = [n.decode() for n in (b'tEXt', b'iTXt', b'zTXt', b'eXIf', b'iCCP', b'tIME') if n in data]
            if blocks:
                self.note('picture-metadata', '%s: %s' % (path, ', '.join(blocks)))

    # ------------------------------------------------------------------ files

    def scan_file(self, rel, full):
        st = os.lstat(full)
        name = rel.rsplit('/', 1)[-1]
        ext = os.path.splitext(name)[1].lower()
        self.counts['files'] += 1
        for source, rx in self.patterns:
            for m in rx.finditer(rel):
                self.add('private-pattern', rel, 0, m.group(0), source, shown='(in the path)')
        if self.cred.match(rel):
            self.add('credential-file', rel, 0, name, shown='a file named like a login, key or token file')
        if self.private_config.match(rel):
            self.add('private-config', rel, 0, name, shown='settings of one site or of a local tool')
        if self.stray.match(rel):
            self.add('stray-file', rel, 0, name, shown='a cache or a leftover')
        if ext in self.S['run_data_extensions'] or name in self.S['run_data_names']:
            self.add('run-data', rel, 0, name, shown='render output or run data (%s)' % (ext or name))
        if stat.S_ISLNK(st.st_mode):
            return self.add('symlink', rel, 0, os.readlink(full), shown='symbolic link to %s' % os.readlink(full))
        if not stat.S_ISREG(st.st_mode):
            return self.add('odd-mode', rel, 0, name, shown='not a regular file')
        if st.st_mode & 0o7000 or st.st_mode & 0o002:
            self.add('odd-mode', rel, 0, name, shown='mode %o (set-id, sticky or writable by everyone)' % stat.S_IMODE(st.st_mode))
        self.counts['bytes'] += st.st_size
        self.sizes[rel] = st.st_size
        if st.st_size > self.S['container_max_bytes']:
            return self.add('large-file', rel, 0, name, shown='%d bytes: too large to read; not scanned' % st.st_size)
        data = Path(full).read_bytes()
        self.digests[rel] = hashlib.sha256(data).hexdigest()
        if st.st_mode & 0o111 and not data.startswith(b'#!'):
            self.add('odd-mode', rel, 0, name, shown='executable, but does not start with "#!"')
        if not data.strip():
            if self.secret_name.search(name) or self.cred.match(rel):
                self.add('empty-placeholder', rel, 0, name, shown='an empty file with a name that says secret, key or login')
            else:
                self.note('empty', rel)
        if self.scan_content(rel, data):
            self.add('binary-file', rel, 0, name, shown='%s, %d bytes, sha256 %s' % (what_is(data), len(data), self.digests[rel]))
        else:
            if ext not in self.S['text_extensions'] and name not in self.S['text_names']:
                self.add('file-type', rel, 0, name, shown='text of a type that is not on the list (%s), %d bytes' % (ext or 'no extension', len(data)))
            if len(data) > self.S['text_max_bytes']:
                self.add('large-file', rel, 0, name, shown='text of %d bytes (limit %d)' % (len(data), self.S['text_max_bytes']))

    def scan_folders(self, files):
        frames = {}
        for rel in files:
            folder, _, name = rel.rpartition('/')
            stem, ext = os.path.splitext(name)
            if ext.lower() in self.S['frame_extensions'] and self.frame.match(stem):
                frames[folder] = frames.get(folder, 0) + 1
        for folder, n in sorted(frames.items()):
            if n >= self.S['frame_folder_min']:
                self.add('run-data', (folder or '.') + '/', 0, folder, shown='a folder of %d numbered frames' % n)

    def expected(self, files):
        have = set(files)
        for name, forms in self.S['expected_files'].items():
            if not any(f in have for f in forms):
                self.pending.append('%s is missing' % name)

    # ------------------------------------------------------------------ the repository of a snapshot

    def scan_repo(self, root):
        def git(*args):
            env = dict(os.environ, GIT_OPTIONAL_LOCKS='0', LC_ALL='C')
            return subprocess.run(['git', '-C', str(root)] + list(args), capture_output=True, text=True, env=env).stdout

        for row in git('status', '--porcelain', '--ignored', '--untracked-files=all', '-z').split('\0'):
            if row:
                state = {'??': 'untracked', '!!': 'ignored'}.get(row[:2], 'not as the commit holds it (%s)' % row[:2].strip())
                self.add('untracked-file', row[3:], 0, row[3:], shown=state)
        for row in git('ls-files', '-s', '-z').split('\0'):
            if row.startswith('160000'):
                self.add('odd-mode', row.split('\t', 1)[1], 0, 'submodule', shown='a submodule')
        n = git('rev-list', '--count', '--all').strip() or '0'
        if n != '1':
            self.add('history', '.git', 0, n, shown='%s commits can be reached from the refs of the repository; a snapshot has one' % n)
        if git('rev-list', '--count', 'HEAD').strip() not in ('1', ''):
            self.add('history', '.git', 0, 'HEAD', detail='head', shown='the commit of HEAD has parents')
        if git('rev-parse', '--is-shallow-repository').strip() == 'true' or (Path(root) / '.git/info/grafts').exists():
            self.add('history', '.git', 0, 'shallow', detail='shallow', shown='the history is cut (shallow or grafted): what lies behind the cut cannot be seen')
        refs = git('for-each-ref', '--format=%(refname)').split()
        if [r for r in refs if r.startswith('refs/replace/')]:
            self.add('history', '.git', 0, 'replace', detail='replace', shown='replace refs hide the real history')
        loose = [line for line in git('fsck', '--unreachable', '--no-reflogs', '--no-progress').splitlines() if line.startswith('unreachable')]
        if loose:
            self.add('history', '.git', 0, 'unreachable', detail='unreachable', shown='%d objects that no commit reaches (an amended or dropped commit); make the snapshot again' % len(loose))
        tags = [r for r in refs if r.startswith('refs/tags/')]
        if tags:
            self.note('repository', 'tags: %s' % ', '.join(t[10:] for t in tags))
        heads = [r[11:] for r in refs if r.startswith('refs/heads/')]
        if heads != ['main']:
            self.note('repository', 'branches: %s (a snapshot has `main` only)' % (', '.join(heads) or 'none'))
        meta = git('log', '-1', '--format=author %an <%ae>%ncommitter %cn <%ce>%n%B')
        before = len(self.findings)
        self.scan_text('.git (commit)', meta, rules=('home-path', 'cluster-path', 'email', 'secret', 'private-pattern'))
        for f in self.findings[before:]:
            if f['rule'] != 'private-pattern':
                f['detail'], f['rule'] = f['rule'], 'commit-meta'
        return dict(commits=n, head=git('rev-parse', 'HEAD').strip(), tree=git('rev-parse', 'HEAD^{tree}').strip(),
                    author=meta.splitlines()[0][7:] if meta else '', subject=git('log', '-1', '--format=%s').strip())

    # ------------------------------------------------------------------ allow entries

    def apply_allows(self):
        failures, allowed = [], []
        for f in self.findings:
            outer = f['path'].split('!')[0].rstrip('/') or '.'
            for a in self.allows:
                if a['rule'] != f['rule'] or not a['fits'](outer):
                    continue
                if a['match'] and not a['match'].search(f['match'] or ''):
                    continue
                if a['sha256'] and a['sha256'] != self.digests.get(outer):
                    continue
                if f['rule'] in ('binary-file', 'large-file') and self.sizes.get(outer, 0) > a['max']:
                    f['text'] += '; over the limit of its allow entry (%d bytes)' % a['max']
                    continue
                a['used'] += 1
                allowed.append(dict(f, why=a['why'], entry='%s %s' % (a['rule'], a['glob'])))
                break
            else:
                failures.append(f)
        return failures, allowed


def load_settings(path):
    S = json.loads(Path(path).read_text())
    for key in ('home_roots', 'cluster_roots', 'cluster_fs_names', 'text_extensions', 'expected_files', 'credential_names', 'binary_max_bytes'):
        if key not in S:
            raise Stop('settings %s: no "%s"' % (path, key))
    return S


def load_patterns(files, root):
    out, seen = [], set()
    for f in files:
        p = Path(f).resolve()
        if not p.is_file():
            raise Stop('pattern file not found: %s' % f)
        if p == root or root in p.parents:
            raise Stop('a private pattern file inside the folder that is scanned: %s' % f)
        for n, line in enumerate(p.read_text().splitlines(), 1):
            s = line.strip()
            if not s or s.startswith('#') or s in seen:
                continue
            seen.add(s)
            try:
                out.append((s, re.compile(s, re.MULTILINE)))
            except re.error as e:
                raise Stop('%s line %d: not a regular expression (%s)' % (f, n, e))
    return out


def load_allows(files, default_max):
    out = []
    for f in files:
        for n, line in enumerate(Path(f).read_text().splitlines(), 1):
            s = line.strip()
            if not s or s.startswith('#'):
                continue
            body, _, why = s.partition(' #')
            words = body.split()
            if len(words) < 2 or not why.strip():
                raise Stop('%s line %d: an allow entry is RULE PATH-PATTERN [match=.. max=.. sha256=..] # why' % (f, n))
            a = dict(rule=words[0], glob=words[1], match=None, max=default_max, sha256=None, why=why.strip(), source='%s:%d' % (Path(f).name, n), used=0)
            if a['rule'] not in FAIL_RULES:
                raise Stop('%s line %d: no rule named %r' % (f, n, a['rule']))
            try:
                a['fits'] = pathlist.matcher(a['glob'])
                for w in words[2:]:
                    key, _, value = w.partition('=')
                    if key == 'match':
                        a['match'] = re.compile(value)
                    elif key == 'max':
                        a['max'] = int(value)
                    elif key == 'sha256' and re.fullmatch('[0-9a-f]{64}', value):
                        a['sha256'] = value
                    else:
                        raise ValueError('unknown option %r' % w)
            except (ValueError, re.error) as e:
                raise Stop('%s line %d: %s' % (f, n, e))
            out.append(a)
    return out


def list_files(root, checkout):
    """(paths relative to root, kind of folder)."""
    is_repo = (root / '.git').exists()
    if checkout:
        if not is_repo:
            raise Stop('--checkout needs the root of a git checkout: %s' % root)
        out = subprocess.run(['git', '-C', str(root), 'ls-files', '-z'], capture_output=True, text=True,
                             env=dict(os.environ, GIT_OPTIONAL_LOCKS='0')).stdout
        return sorted(p for p in out.split('\0') if p and os.path.lexists(root / p)), 'checkout (tracked files only)'
    files = []
    for folder, dirs, names in os.walk(root):
        rel = os.path.relpath(folder, root).replace(os.sep, '/')
        rel = '' if rel == '.' else rel + '/'
        if not rel:
            dirs[:] = [d for d in dirs if d != '.git']
        for d in list(dirs):
            if os.path.islink(os.path.join(folder, d)):
                files.append(rel + d)
            elif d == '.git':
                files.append(rel + d + '/')
                dirs.remove(d)
        files += [rel + n for n in names if not (not rel and n == '.git')]
    return sorted(files), 'snapshot (a repository)' if is_repo else 'folder (no repository)'


def report(sc, failures, allowed, info, out=sys.stdout, quiet=False):
    def p(s=''):
        print(s, file=out)

    c = sc.counts
    p('release scan of %s' % info['dir'])
    p('read as      %s' % info['kind'])
    if info.get('repo'):
        r = info['repo']
        p('repository   %s commit(s); HEAD %s; tree %s; author %s; message "%s"' % (r['commits'], r['head'][:12], r['tree'][:12], r['author'], r['subject']))
    p('files        %d (%d text, %d binary, %d members of archives), %d bytes' % (c['files'], c['text'], c['binary'], c['members'], c['bytes']))
    p('patterns     %d private patterns from %d file(s)' % (len(sc.patterns), info['pattern_files']))
    p('allow        %d entries from %d file(s)' % (len(sc.allows), info['allow_files']))
    p()
    by = {}
    for f in failures:
        by.setdefault(f['rule'], []).append(f)
    p('FAILURES: %d findings in %d files' % (len(failures), len({f['path'].split('!')[0] for f in failures})))
    for rule in FAIL_RULES:
        if rule in by:
            p('  %-18s %5d findings in %4d files' % (rule, len(by[rule]), len({f['path'].split('!')[0] for f in by[rule]})))
    p()
    p('OWNER DECISION PENDING: %d' % len(sc.pending))
    for s in sc.pending:
        p('  ' + s)
    p()
    p('LET THROUGH by allow entries: %d findings' % len(allowed))
    for a in sc.allows:
        p('  %5d  %s %s  # %s%s' % (a['used'], a['rule'], a['glob'], a['why'], '' if a['used'] else '   (let nothing through: is the entry still needed?)'))
    kinds = {}
    for kind, text in sc.notes:
        kinds.setdefault(kind, []).append(text)
    p()
    p('NOTES: %d' % len(sc.notes))
    for kind, texts in sorted(kinds.items()):
        p('  %s (%d)%s' % (kind, len(texts), ': ' + '; '.join(texts) if len(texts) <= 3 or not quiet and len(texts) <= 60 else ''))
    if not quiet and failures:
        p()
        p('--- failures: file:line: rule: what was found (line 0: the file itself, its name, or its binary content) ---')
        for rule in FAIL_RULES:
            for f in by.get(rule, []):
                extra = ' [%s]' % f['detail'] if f['detail'] and f['rule'] in ('private-pattern', 'commit-meta') else ''
                p('%s:%d: %s%s: %s' % (f['path'], f['line'], f['rule'], extra, f['text']))
    p()
    p('RESULT %s: %d failures, %d owner decisions pending, %d let through, %d notes'
      % ('FAIL' if failures else 'PASS', len(failures), len(sc.pending), len(allowed), len(sc.notes)))


def main(argv=None):
    ap = argparse.ArgumentParser(description='Look through a release snapshot for what must not be published.',
                                 epilog='The rules are described at the top of this file.')
    ap.add_argument('dir', metavar='DIR')
    ap.add_argument('--patterns', action='append', default=[], metavar='FILE', help='private patterns, one regular expression per line')
    ap.add_argument('--allow', action='append', default=[], metavar='FILE', help='further allow entries')
    ap.add_argument('--json', metavar='OUT', help='write every finding to this file')
    ap.add_argument('--checkout', action='store_true', help='DIR is a working checkout: read the tracked files only')
    ap.add_argument('--settings', default=str(HERE / 'scan_settings.json'))
    ap.add_argument('--quiet', action='store_true', help='print the counts, not every finding')
    args = ap.parse_args(argv)
    try:
        root = Path(args.dir).resolve()
        if not root.is_dir():
            raise Stop('not a folder: %s' % args.dir)
        S = load_settings(args.settings)
        allow_files = ([str(HERE / 'scan_allow.txt')] if (HERE / 'scan_allow.txt').is_file() else []) + args.allow
        sc = Scanner(S, load_patterns(args.patterns, root), load_allows(allow_files, S['binary_max_bytes']))
        files, kind = list_files(root, args.checkout)
        for rel in files:
            if rel.endswith('/'):
                sc.add('stray-file', rel, 0, '.git', shown='a repository inside the tree; not read')
            else:
                sc.scan_file(rel, str(root / rel))
        sc.scan_folders(files)
        sc.expected(files)
        info = dict(dir=args.dir, kind=kind, pattern_files=len(args.patterns), allow_files=len(allow_files))
        if kind.startswith('snapshot'):
            info['repo'] = sc.scan_repo(root)
        elif not args.checkout:
            sc.note('repository', 'no repository here: the checks of history and of untracked files were not made')
        failures, allowed = sc.apply_allows()
        report(sc, failures, allowed, info, quiet=args.quiet)
        if args.json:
            counts = {}
            for f in failures:
                counts[f['rule']] = counts.get(f['rule'], 0) + 1
            by_pattern = {}
            for f in failures:
                if f['rule'] == 'private-pattern':
                    by_pattern[f['detail']] = by_pattern.get(f['detail'], 0) + 1
            doc = dict(result='FAIL' if failures else 'PASS', read_as=kind, repository=info.get('repo'), counts=sc.counts,
                       failures_by_rule=counts, private_pattern_findings=by_pattern, pending=sc.pending,
                       notes=[list(n) for n in sc.notes],
                       allow_entries=[dict(rule=a['rule'], path=a['glob'], why=a['why'], source=a['source'], used=a['used']) for a in sc.allows],
                       failures=[{k: f[k] for k in ('rule', 'path', 'line', 'detail', 'text')} for f in failures],
                       let_through=[{k: f[k] for k in ('rule', 'path', 'line', 'detail', 'text', 'why', 'entry')} for f in allowed])
            Path(args.json).write_text(json.dumps(doc, indent=1) + '\n')
        return 1 if failures else 0
    except Stop as e:
        print('scan.py: %s' % e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
