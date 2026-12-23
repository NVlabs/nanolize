"""Compares two descriptions written by tools/inspect_blend.py. Plain Python, no Blender needed.

    python3 tools/compare_blend.py reference/blends/LA.S1.json out/build/LA.S1/rebuilt.json

Prints what differs and ends with 'SAME' or 'DIFFERENT'. Numbers are compared with a relative tolerance of 1e-5."""
import json
import sys

a, b = (json.load(open(p)) for p in sys.argv[1:3])
diffs = []


def close(x, y):
    if isinstance(x, bool) or isinstance(y, bool) or not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
        return x == y
    return abs(x - y) <= 1e-5 * max(1.0, abs(x), abs(y))


def walk(x, y, path):
    # Blender's -t option overrides the saved thread count when it loads a file.
    if path == 'scene/render/threads':
        return
    if isinstance(x, dict) and isinstance(y, dict):
        for k in sorted(set(x) | set(y)):
            if k not in x or k not in y:
                diffs.append('%s/%s: only in the %s file' % (path, k, 'first' if k in x else 'second'))
            else:
                walk(x[k], y[k], path + '/' + str(k))
    elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
        for i, (u, v) in enumerate(zip(x, y)):
            walk(u, v, '%s[%d]' % (path, i))
    elif not close(x, y):
        diffs.append('%s: %r != %r' % (path, x, y))


for key in sorted(set(a) | set(b)):
    if key == 'file':
        continue
    walk(a.get(key), b.get(key), key)
for d in diffs[:60]:
    print('  ' + d)
if len(diffs) > 60:
    print('  ... and %d more' % (len(diffs) - 60))
print('%s vs %s: %s (%d differences)' % (sys.argv[1], sys.argv[2], 'DIFFERENT' if diffs else 'SAME', len(diffs)))
sys.exit(1 if diffs else 0)
