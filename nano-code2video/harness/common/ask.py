#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""How judges are asked. Used on both sides: by lib.py (the schedulers) and by agent.py (the nodes).

1. Pictures inside the message. A Claude judge used to open its pictures with a Read tool, and the model sometimes
   sent its answer in the same message as the Read calls: an answer about pictures it had not seen (154 of 1,856
   ballots of nine scenes). Now the pictures are part of the judge's first and only message (`claude -p
   --input-format stream-json --tools ""`): there is nothing to open and no moment before the pictures. The node
   builds the message from the session's files (first_message) and keeps a receipt, log/sent[.N].json, outside the
   sandbox; a ballot counts only if the receipt names exactly the pictures of its question (delivered).
   Measured on 50 real comparisons each way: 3.8 s against 6.1 s, a third of the cost, the same first choice in 47.
   Pictures larger than MAX_PX on the long side or MAX_BYTES are reduced with ffmpeg first, every picture of the
   call the same way (1920 x 1080 is the largest size the measurement covered).

2. The same picture twice. When the two pictures of a pair differ by less than SAME_MEAN in mean and by at most
   SAME_PEAK at any pixel (absolute difference of the colour channels, weighed to luma, 0..255), nobody is asked: the
   seat gets the answer "tie" on every question of its schema, marked identical. See difference() and tie_answer().
   Measured on the 4,273 archived pairs of twelve films (tests/more/_calibrate.py): the default (0.10, 2) marks 84
   pairs, all in two films; of the 91 judges who had those pictures 88 answered tie. A peak of 8 would mark 134
   pairs and 12 of 170 judges chose a side; the mean alone, 171 pairs and 30 of 216: a small, clear difference in
   one place is a difference, and the peak is what keeps it. No pair of the archive is the same file twice.

3. Controls. A small share of pair seats (control_share) gets a twin whose two sides are one and the same picture.
   The honest answer is tie; L or R is the judge's side bias. Control answers go to RUN/reports/controls.jsonl and
   to no decision.

4. Short calls and the price of the prompt cache. The Claude CLI writes what it sends into the prompt cache at the
   one-hour price unless FORCE_PROMPT_CACHING_5M=1 is set; the five-minute price is lower, and a cache entry is
   only of use to the next request of the same session. A session that cannot leave five minutes between two of
   its requests therefore loses nothing at the lower price: see short_call(). Nothing about the request changes,
   only what the write is billed at. Long sessions that run commands keep the one-hour price: a render between
   two of their requests can outlast five minutes, and the next request would then write everything again.
   Measured with six real judge calls through box.sh (tests/more/_bill_tier.py, CLI 2.1.353): the same question
   wrote 4,901 tokens at the one-hour price without the variable ($0.094 and $0.121) and 4,901 at the five-minute
   price with it ($0.061 and $0.084, 35 % and 30 % less; the rest of each bill is its answer). A judge at the
   one-hour price read nothing of an earlier judge's cache in three of three calls, 17 s and 7 min after it; the
   one judge at the five-minute price that followed another within 15 s read 4,027 of its 4,901 tokens from that
   one's cache ($0.017). So the shorter life takes nothing away between two waves of judges, as far as six calls
   show. The result of every Fable session says which price it paid: usage.cache_creation in q/done/NAME.json.

    python3 common/ask.py diff A B                 the difference of two pictures as measured here
    python3 common/ask.py controls RUN [RUN ...]   what the controls of these runs measured, per model
Standard library only; pictures are read and reduced with ffmpeg."""
import base64
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401
import siteconf  # noqa: E402

FF = siteconf.site().ffmpeg
MEDIA = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif'}
INLINE_HEAD = 'The pictures are attached to this message, in this order: %s.\n\n'
MAX_PX = 1920              # long side of a picture that is sent as it is
MAX_BYTES = 3500000        # ... and its size (base64 adds a third)
SAME_MEAN, SAME_PEAK = 0.10, 2
CONTROL_SHARE = 0.05
CACHE_5M = 'FORCE_PROMPT_CACHING_5M'   # set to 1, the Claude CLI writes its prompt cache at the five-minute price
CACHE_LIFE_S = 300
READ_ONLY = {'Read', 'Glob', 'Grep'}   # tools that return at once: a session with only these never waits on a command


def ffmpeg():
    return FF if Path(FF).is_file() else 'ffmpeg'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def size_of(raw):
    """(width, height) of a PNG or JPEG, or None."""
    try:
        if raw[:8] == b'\x89PNG\r\n\x1a\n':
            return struct.unpack('>II', raw[16:24])
        if raw[:2] == b'\xff\xd8':
            i = 2
            while i + 9 < len(raw):
                if raw[i] != 0xFF:
                    return None
                m = raw[i + 1]
                if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h, w = struct.unpack('>HH', raw[i + 5:i + 9])
                    return w, h
                i += 2 + struct.unpack('>H', raw[i + 2:i + 4])[0]
    except (struct.error, IndexError):
        pass
    return None


def reduce(raw, max_px=MAX_PX, max_bytes=MAX_BYTES):
    """The picture as a JPEG that fits the limits, or None when ffmpeg cannot read it."""
    for q in (2, 4, 7, 12, 20):
        try:
            p = subprocess.run([ffmpeg(), '-nostdin', '-v', 'error', '-threads', '1', '-i', 'pipe:0', '-frames:v', '1', '-vf',
                                "scale=w='min(iw,%d)':h='min(ih,%d)':force_original_aspect_ratio=decrease:flags=lanczos" % (max_px, max_px),
                                '-pix_fmt', 'yuvj444p', '-q:v', str(q), '-f', 'mjpeg', 'pipe:1'], input=raw, capture_output=True, timeout=120)
        except (OSError, subprocess.SubprocessError):
            return None
        if p.returncode or not p.stdout:
            return None
        if len(p.stdout) <= max_bytes:
            return p.stdout
    return None


def first_message(text, work, images, max_px=MAX_PX, max_bytes=MAX_BYTES):
    """The one message of a judge whose pictures are inside it, as a line of stream-json, and the receipt of what
    was put into it: for each picture its name, the digest of the file and of what was sent."""
    pics = []
    for name in images:
        raw = (Path(work) / name).read_bytes()
        pics.append((name, raw, MEDIA.get(Path(name).suffix.lower()), size_of(raw)))
    over = any(m is None or len(raw) > max_bytes or dim is None or max(dim) > max_px for _, raw, m, dim in pics)
    content, receipt = [dict(type='text', text=text)], []
    for name, raw, media, dim in pics:
        sent = raw
        if over:                                    # all pictures of one question are treated alike
            sent, media = reduce(raw, max_px, max_bytes), 'image/jpeg'
            if sent is None:
                raise ValueError('picture cannot be read or reduced: ' + name)
        content += [dict(type='text', text=name + ':'),
                    dict(type='image', source=dict(type='base64', media_type=media, data=base64.b64encode(sent).decode()))]
        receipt.append(dict(name=name, sha256=sha(raw), bytes=len(raw), size=list(dim) if dim else None, sent_sha256=sha(sent),
                            sent_bytes=len(sent), media_type=media, reduced=over))
    line = json.dumps(dict(type='user', message=dict(role='user', content=content))) + '\n'
    return line, dict(pictures=receipt, message_sha256=sha(line.encode()), max_px=max_px)


def delivered(d, rec, files, ans):
    """True when this judge's one message held exactly the pictures of its question, it had no tool to look anywhere
    else, and the answer counted is the one it gave. d: the session folder; rec: its record in q/done; files: the
    picture names in order; ans: the answer read from the session.
    The receipt is written by the node, outside the sandbox, from the same bytes it put into the message; the
    digests it names must be those of the question (attachments.json, which ballot() has checked against the
    scheduler's own files)."""
    try:
        i = 10 * int(rec.get('attempt', 0)) + int(rec.get('tries', 1)) - 1
        suffix = '.%d' % i if i else ''
        receipt = json.loads((Path(d) / 'log' / ('sent%s.json' % suffix)).read_text())
        attached = json.loads((Path(d) / 'attachments.json').read_text())
        pics = receipt['pictures']
        if [p['name'] for p in pics] != list(files) or not files:
            return False
        if any(attached.get(p['name']) != p['sha256'] or not p['sent_bytes'] for p in pics):
            return False
        results, ok = 0, False
        with open(Path(d) / 'log' / ('events%s.jsonl' % suffix)) as stream:
            for line in stream:
                e = json.loads(line)
                kind = e.get('type')
                if kind == 'system' and e.get('subtype') == 'init' and [t for t in e.get('tools') or [] if t != 'StructuredOutput']:
                    return False                    # it had a tool: this was not the call that carries its pictures
                if kind == 'assistant':
                    for part in (e.get('message') or {}).get('content') or []:
                        if isinstance(part, dict) and part.get('type') == 'tool_use' and part.get('name') != 'StructuredOutput':
                            return False
                if kind == 'result':
                    results += 1
                    ok = not e.get('is_error') and e.get('structured_output') == ans
        return results == 1 and ok
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


# ---------------------------------------------------------------- the same picture twice
def difference(a, b):
    """(mean, peak, share) of the difference between two pictures of the same size: per pixel the absolute
    difference of each colour channel, weighed to luma, on the scale 0..255. mean over all pixels; peak the largest
    pixel; share the part of the pixels above 8. None when the sizes differ or a picture cannot be read: then the
    pair is not called the same."""
    try:
        p = subprocess.run([ffmpeg(), '-nostdin', '-v', 'error', '-threads', '1', '-i', str(a), '-i', str(b), '-lavfi',
                            '[0:v]format=gbrp[a];[1:v]format=gbrp[b];[a][b]blend=all_mode=difference,format=gray', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gray', 'pipe:1'],
                           capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    raw = p.stdout
    if p.returncode or not raw:
        return None
    return sum(raw) / len(raw), max(raw), len(raw.translate(None, bytes(range(9)))) / len(raw)


def same(m, mean=SAME_MEAN, peak=SAME_PEAK):
    return m is not None and m[0] < float(mean) and m[1] <= int(peak)


def tie_answer(schema, text):
    """"No difference" in the terms of a judge's schema: tie on every choice, the text in every free field. None
    when the schema has a choice without tie or a field of another kind: such a question is always asked."""
    try:
        if schema['type'] != 'object':
            return None
        out = {}
        for k in schema['required']:
            p = schema['properties'][k]
            if 'enum' in p:
                if 'tie' not in p['enum']:
                    return None
                out[k] = 'tie'
            elif p.get('type') == 'string':
                out[k] = text
            else:
                return None
        return out if any(v == 'tie' for v in out.values()) else None
    except (KeyError, TypeError):
        return None


def short_call(task):
    """True for a Claude task that is one short call: no two of its requests can be five minutes apart, so the
    five-minute price of the prompt cache costs it nothing. Decided by what the task is, not by its name:
      - it is asked once: no further pass is added to it (topup) and it is not a session without a deadline;
      - and either its tools are named and none of them runs anything (no tool at all, or only tools that read: a
        judge, a critic, a reader of a plan), or its whole time, grace included, is five minutes at most.
    An author, a showrunner, an editor or a research session has the full tool set and tens of minutes: False."""
    if task.get('kind') != 'claude' or task.get('topup') or task.get('nolimit'):
        return False
    tools = task.get('tools')
    if tools is not None and not set(str(tools).replace(',', ' ').split()) - READ_ONLY:
        return True
    try:
        whole = float(task['minutes']) * 60 + float(task.get('grace') or 0)
    except (KeyError, TypeError, ValueError):
        return False
    return whole <= CACHE_LIFE_S


def cache_env(task, env):
    """Set or take away the five-minute price in the environment of the process that starts a Claude session. Only a
    task that was marked for it when it was handed out (lib.submit, config claude_cache_5m) and that is a short call
    gets it; from every other session the variable is taken away, whatever the node's own environment holds."""
    env.pop(CACHE_5M, None)
    if task.get('cache_5m') and short_call(task):
        env[CACHE_5M] = '1'
    return env


def is_control(name, share=CONTROL_SHARE):
    """Whether the seat of this name gets a control twin, and which of its two pictures the twin shows (0 or 1).
    Decided by the name alone, so that a scheduler that starts again decides the same."""
    h = hashlib.sha256(name.encode()).hexdigest()
    return int(h[:8], 16) % 10000 < float(share) * 10000, int(h[8:10], 16) % 2


def controls(runs):
    """Per model: how the judges answered when both sides were the same picture."""
    out = {}
    for run in runs:
        seen = {}
        try:
            for line in open(Path(run) / 'reports' / 'controls.jsonl', errors='replace'):
                try:
                    r = json.loads(line)
                    seen[r['control']] = r             # a scheduler that started again may have written a line twice
                except (ValueError, KeyError):
                    pass
        except OSError:
            continue
        for r in seen.values():
            m = out.setdefault(r.get('model', '?'), dict(asked=0, no_answer=0, questions=0, tie=0, L=0, R=0))
            m['asked'] += 1
            a = r.get('answer')
            if not isinstance(a, dict):
                m['no_answer'] += 1
                continue
            for v in a.values():
                if v in ('tie', 'L', 'R'):
                    m['questions'] += 1
                    m[v] += 1
    for m in out.values():
        m['side_share'] = round((m['L'] + m['R']) / m['questions'], 3) if m['questions'] else None
        m['left_of_sides'] = round(m['L'] / (m['L'] + m['R']), 3) if m['L'] + m['R'] else None
    return out


def main():
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == 'diff':
        m = difference(a[1], a[2])
        print('cannot be compared (different sizes, or not a picture)' if m is None else
              'mean %.4f  peak %d  share above 8: %.5f  -> %s (limits: mean under %g, peak at most %d)' % (
                  m[0], m[1], m[2], 'the same picture' if same(m) else 'different', SAME_MEAN, SAME_PEAK))
    elif len(a) >= 2 and a[0] == 'controls':
        print(json.dumps(controls(a[1:]), indent=1))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
