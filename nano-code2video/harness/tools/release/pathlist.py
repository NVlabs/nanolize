# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Path lists of the release tools: which paths of a tree a list names.

A list is a text file with one pattern per line. Blank lines and lines that start with "#" are skipped. Paths are
relative to the root of the tree, written with "/".

    docs/draft.md         that file
    notes/                the folder and everything below it
    /site.json            a leading "/" ties a pattern to the root of the tree
    *.blend               a pattern without "/" is tried on every part of a path: the file name and each folder name
    kit/**/cache/*.bin    with "/" it is tried on the whole path: "*" and "?" stay inside one part, "**" crosses parts

A pattern that names a folder takes everything below it. There is no negation: a list can only take paths away
(snapshot.py) or let findings through (scan.py), and a later line never undoes an earlier one.
Standard library only."""
import re


def read(text):
    """The patterns of a list file's text, in order."""
    return [s for s in (line.strip() for line in text.splitlines()) if s and not s.startswith('#')]


def _part(glob):
    """One pattern as the text of a regular expression; "*" and "?" do not cross "/"."""
    out, i = [], 0
    while i < len(glob):
        c = glob[i]
        if glob.startswith('**/', i):
            out.append('(?:.*/)?')
            i += 3
        elif glob.startswith('**', i):
            out.append('.*')
            i += 2
        elif c == '*':
            out.append('[^/]*')
            i += 1
        elif c == '?':
            out.append('[^/]')
            i += 1
        elif c == '[' and ']' in glob[i + 2:]:
            j = glob.index(']', i + 2)
            body = glob[i + 1:j]
            out.append('[' + ('^' + body[1:] if body[0] == '!' else body).replace('\\', '\\\\') + ']')
            i = j + 1
        else:
            out.append(re.escape(c))
            i += 1
    return ''.join(out)


def matcher(pattern):
    """A function path -> bool for one pattern."""
    folder = pattern.endswith('/')
    body = pattern.strip('/')
    if not body:
        raise ValueError('empty pattern: %r' % pattern)
    if '/' in body or pattern.startswith('/'):
        whole = re.compile('^(?:%s)%s$' % (_part(body), '/.*' if folder else '(?:/.*)?'))
        return lambda path: bool(whole.match(path))
    name = re.compile('^(?:%s)$' % _part(body))

    def by_part(path):
        parts = path.split('/')
        return any(name.match(p) for p in (parts[:-1] if folder else parts))
    return by_part


class PathList:
    """Patterns with the list each came from. match(path) gives the first (label, pattern) that names the path."""

    def __init__(self):
        self.rules = []

    def add(self, label, patterns):
        for p in patterns:
            self.rules.append((label, p, matcher(p)))
        return self

    def match(self, path):
        for label, pattern, fits in self.rules:
            if fits(path):
                return label, pattern
        return None
