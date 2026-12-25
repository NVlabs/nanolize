#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Revising a delivered scene from notes: what a scene run does when its config names a delivered scene (`adopt`).

A run made with `adopt` is the continuation of that scene. Its scheduler does not write, build, light or elect
anything again. It runs two stages in the place of `1-lead` ... `5b-look`, then the farm and the film as always:

  0-adopt     adopt.seed(): the contract, the set, the delivered version of every shot and every delivered frame
              are copied into the run, with the record that vouches for them (adopt.py).
  5-revise    for every shot that has a note (RUN/notes/<SHOT ID>.md): the delivered version is locked under this
              install; revise sessions (roles/REVISE.md) work from the delivered shot file; each revision is locked,
              passes the gates of a fix and is compared blind with the delivered version; the best one that passes
              the keep rule gets the delivered finish again and goes to the farm. A shot without a note is kept as
              delivered: no session, no render, its delivered frames stand.

The note. Free text, written before the run is registered by whoever makes the run. Its first lines may be hints,
one per line, `key: value`:

  candidates: N     how many revise sessions work on the note at the same time (default: config `fix_cands`; never
                    more than `fix_cands_max`). 0: no session; the delivered version is only locked here, so that
                    the lanes can work on it (graphics on the picture).
  stage: fix | motion | shot
                    how far the revision goes. fix (default): a correction of the delivered shot. motion: the note
                    is about how things move. shot: the shot may be staged again as its author would; the session
                    gets the clock of a shot author (`shot_min`), the others `revise_min`.
  risk: KIND, ...   the note is about an element of a kind that easily comes out wrong (hand, contact, face, body,
                    text, optics: the cards of judge/close). The shot is treated as if its contract tagged such an
                    element: the session is pointed to the kit for it, and the close look examines it in the
                    delivered version (its findings go to the session with the note) and in the revision.
  part: ID          the package the element of `risk` belongs to, when the note can name it
  unlock: GROUP, .. the protected groups this note may change (camera, shutter, aperture, focus). The only way to
                    unlock one: the words of the text never do
  less: ID, ID      the note asks that less of these packages be seen (made smaller, hidden, taken out). The gates that
                    guard against losing things leave them out: their `must_see` rule is released and their pieces
                    are not counted in the keep rule (lessnote.py). The only way to say it; what is lost of any
                    other package still throws the revision away
  frames: N         the shot gets a new length: N frames in the place of the delivered ones (longer or shorter). Only
                    with `stage: motion` or `stage: shot`, and within LEAST frames and `revise_length_max` times the
                    delivered length (never more than MOST frames: the pictures of a shot are numbered within a
                    thousand); otherwise the line is refused, the record says why and the part is worked at the
                    delivered length. The revisions of that part are built, locked, judged and rendered at N frames
                    from a contract of their own (revise/<SID>/contracts_<N>.json); the delivered version is always
                    locked and shown at its own length, and the judges are told that the two differ. While the
                    camera holds, a version of another length must begin and end where the delivered one did (place
                    and lens at the first and at the last frame; the way between is re-timed and not compared); with
                    `unlock: camera` it is free. When a version of the new length is kept, the run's contract
                    (hand/, set/) says the new length from then on, so the farm, the checks and the film read it;
                    the scene's sound is laid again so that every later shot keeps its sound in its place (the
                    longer shot's own sound is carried on, a shorter one's is cut); the delivered contract and track
                    are kept in the run's adopt/delivered/ (a folder no later revision copies), and
                    adopt/lengths.json says what was changed. When none is kept, everything stays at the
                    delivered length.
  people: TEXT      the note asks for people moved by motion capture in this shot (new ones, or figures of the
                    people kit that should move differently); TEXT says what is asked, in a few words. The session
                    is pointed to the people kit (~/kit/people, the baked actions of ~/assets/mocap), places the
                    figures from its own shot only and hands in the `people` block of its shot; the kit's own check
                    of the saved shot is one more gate of the revision. Needs `people` on in the scene's config and
                    the library in place: else the hint is refused, the record says why, and the session is told.

A second attempt. After a line `--- fallback ---` a note file may carry a fallback part: a note of its own, with its
own first lines and its own text; several are tried in their order. With config `revise_rounds` 2 or 3 (default 1:
the note alone) a shot none of whose revisions is kept takes one more round from its next fallback part: from the
delivered version again, its sessions (<SID>rv2a ...) told under their note what the gates and the judges said
against the revisions before, with the same gates and the same keep rule against the delivered version. Only that
shot takes the round, and at once, beside the finish of what the other shots keep; the farm opens when the last
round of the scene is through.

What holds. The camera, the motion blur, the focus and whatever else was protected when the shot was delivered hold
in a revision, unless the note unlocks them by name with the line `unlock`. Whoever writes the note (a revision
director, an operator) names what may change; the words of its text unlock nothing ("walk towards the camera" is
about a figure), so that a decision made earlier is not undone by accident. Where the text speaks of a protected
group that is not unlocked, the log and the record (`read`) say so: the reader sees what may have been meant. This
is measured on the two locks, not taken on trust: a revision that changed a protected group its note does not
unlock is thrown away, and the record says which group.

The keep rule. Every revision is compared with the delivered version on the three stills and the motion strip of
their locks, blind, sides swapped, by judges of both families (judge/REVISEJ.md). It is kept only if it wins "does
what the note asks" and does not lose "fits the film". Of several that pass, the one with the larger margin on the
first question, then on the second, then the earlier one. When none passes, the delivered version stands and the
record says why.

What the judges are shown. A change is kept only if it is seen in what the judges get, as a viewer sees it when the
film plays. A judge who cannot see it answers "cannot tell". Neither that nor a tie votes for the revision. The views follow the
change:
  between the stills   The locks also hold two small frames between the three stills. Where the two versions differ
                       most at one of them (FAR times more than at any of the three, and not next to one), that
                       frame is a fourth still (`q<frame>`). The measured difference at every moment is on record
                       (`differs`).
  movement             A note of the stage `motion`, or one that unlocks the camera, asks for something no still
                       shows (a tremble, a shake, a faster turn). For such a note the same MOTION_FRAMES consecutive
                       frames around the middle of the shot are rendered of the delivered version (once a shot)
                       and of every revision that reaches the vote, at MOTION_PERCENT % of the frame size with the
                       file's motion blur (kit/burst.py, one GPU task `mv_<version>` each, read-only on the lock).
                       kit/motionview.py measures the shift of each region of a 4 x 3 grid between consecutive
                       frames and takes out steady travel; what is left is the jump from frame to frame, in pixels
                       of the full frame (rms, largest, turns a second). The view (difference pictures of
                       consecutive frames and a chart, the same fixed scales for both versions) goes to judges of
                       its own with the numbers of both sides in their question (`motion` among the views). Their
                       votes count like those of any other view. The numbers decide nothing by themselves. If a
                       burst fails, the vote goes on with the stills alone and the record says so.
                       A burst is a few frames, on which a vibration of one fixed frequency and an irregular
                       tremble look alike. So the same task also follows a point of the scene in each region
                       over every frame of the shot, without a render (kit/track.py), and kit/motionview.py says
                       what the fast part of that movement is over the whole shot: how large, and whether it is
                       irregular or a regular vibration (`whole` in the numbers, one sentence `whole.line`, the
                       lowest band of the view). The judges of the motion view read that sentence for both
                       versions, and the record keeps it (`motion.whole`). Nothing is rejected by it.
The record of a candidate names the views it was shown on (`views`), the votes on "does what the note asks" view
by view (`asked_by_view`), and for the motion view the measured numbers of both versions (`motion`).

The record: RUN/revise.json (per shot: kept as delivered or revised, the candidates with their gates, votes and the
judges' reasons, every round of a note with fallback parts, the frames rendered, and the pictures of a before/after pair), the stage file, and one line per
shot in the film's event file (`revise`).

Nothing here is switched on without the config key: a run without `adopt` never calls into this file."""
import json
import math
import os
import re
import shlex
import shutil
import time
from pathlib import Path

import adopt
import c2vtree
import figureplan
import lessnote                                      # the hint `less: ID`: a loss the note asked for is not held against a revision

LETTERS = 'abc'
STAGES = ('fix', 'motion', 'shot')
VIEWS = ('f1', 'f2', 'f3', 'strip')
GROUPS = ('camera', 'shutter', 'aperture', 'focus')
# the words by which a note's text speaks of a protected group (for the record only: nothing is unlocked by them)
NAMES = dict(camera=('camera', 'lens', 'framing', 'shake'), shutter=('shutter', 'motion blur'),
             aperture=('aperture', 'depth of field', 'f-stop', 'fstop', 'bokeh'), focus=('focus',))
WAYS = dict(a='Take the note at its word: the smallest change that fully does what it asks.',
            b='Read the note for what it wants of the shot, and do that in the way that serves the shot best, even where '
              'this changes more than the smallest correction would.',
            c='Do what the note asks by another means than the obvious one (another technique, another element), so that '
              'the comparison has a real alternative.')
HEAD = re.compile(r'^\s*(candidates|stage|risk|part|unlock|people|frames|less)\s*:\s*(.*?)\s*$', re.I)
LEAST, MOST = 12, 900                                # the shortest and the longest a note can make its shot, in frames (the cut plays nothing under 12; a shot's pictures are numbered within a thousand)
LENGTH_MAX = 3.0                                     # config revise_length_max: a note can make its shot at most this many times its delivered length
PEOPLE_MODULE = 'shot_%s_people.py'                  # the helper module of a shot that holds its people block: PEOPLE = {...}
FALLBACK = re.compile(r'^[ \t]*-{3,}[ \t]*fallback[ \t]*-{3,}[ \t]*$', re.I | re.M)      # the line that begins a fallback part of a note file
ROUNDS = 3                                           # the most rounds one note can take (config revise_rounds)
DELIVERED = 'kept as delivered'
REVISED = 'revised'
MOTION_FRAMES, MOTION_PERCENT = 9, 50                # a burst (kit/burst.py): this many consecutive frames around the middle of the shot, at this share of the frame size
FAR = 1.5                                            # a frame between the three stills is shown as a still of its own when the versions differ there this many times more than in any of the three
SEEN = 1000.0                                        # a jump from one frame to the next of the frame's width / SEEN is about what a viewer begins to see when the film plays


def length_rule(n, was, stage, cfg=None):
    """None, or why a note cannot give its shot the length of n frames (was: its delivered length; stage: the
    stage of the note). The film level asks the same rule when it reads the director's plan."""
    if stage not in ('motion', 'shot'):
        return 'only a note of the stage `motion` or `shot` can change the length of its shot: a `fix` corrects the shot as it stands'
    try:
        cfg = cfg or {}
        most = float(cfg.get('revise_length_max', 3.0))
    except (TypeError, ValueError):
        most = LENGTH_MAX
    top = max(int(was), min(MOST, int(math.floor(most * int(was) + 1e-6))))
    if not LEAST <= int(n) <= top:
        return 'a shot of %d frames can get %d to %d frames (`revise_length_max` is %g times its length, and no shot is longer than %d frames)' % (
            was, LEAST, top, most, MOST)
    return None


def relay_sound(src, dst, rows, fps=24.0):
    """The sound of a scene whose shots changed their length. src: the delivered track, laid against the delivered
    shots one after the other; rows: [(delivered frames, frames now)] of the shots in their order; dst: the track
    laid against the shots as they are now. A shot that kept its length keeps its samples. A shorter shot loses the
    end of its piece, and its last hundredth of a second is blended into what came just before the next shot, so
    that the track does not jump there. A longer shot plays its piece and then carries its own sound on: the end of
    the piece backwards and forwards again, as often as it takes, which ends on the very sample the next shot's
    sound follows. What the track holds beyond the last shot stays at its end. Returns the samples written."""
    import wave
    import numpy as np
    with wave.open(str(src), 'rb') as w:
        ch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        if width != 2:
            raise ValueError('the track is not 16 bit')
        a = np.frombuffer(w.readframes(n), dtype='<i2').reshape(-1, ch).astype(np.float32)
    per = rate / float(fps)
    out, off = [], 0
    for was, now in rows:
        i0, i1 = min(len(a), int(round(off * per))), min(len(a), int(round((off + was) * per)))
        piece = a[i0:i1]
        want = int(round(now * per))
        off += was
        if now == was or not len(piece):
            out.append(piece if now == was else np.zeros((want, ch), np.float32))
        elif now < was:
            cutp = piece[:want].copy()
            k = min(int(rate / 100), len(cutp), len(piece) - len(cutp))
            if k > 1:
                t = np.linspace(0.0, 1.0, k, dtype=np.float32)[:, None]
                cutp[-k:] = cutp[-k:] * (1 - t) + piece[-k:] * t
            out.append(cutp)
        else:
            more = want - len(piece)
            turns = max(1, int(math.ceil(more / (2.0 * len(piece)))))
            m = more // (2 * turns)
            tail = piece[len(piece) - m:]
            ext = [piece] + [x for _ in range(turns) for x in (tail[::-1], tail)]
            rest = more - 2 * turns * m
            if rest:
                ext.append(np.repeat(piece[-1:], rest, axis=0))
            out.append(np.concatenate(ext))
    out.append(a[min(len(a), int(round(off * per))):])
    b = np.clip(np.concatenate(out), -32768, 32767).astype('<i2')
    tmp = Path(dst).with_name('.%s.%d.tmp' % (Path(dst).name, os.getpid()))
    with wave.open(str(tmp), 'wb') as w:
        w.setnchannels(ch)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(b.tobytes())
    os.replace(tmp, dst)
    return len(b)


# What a note releases besides the protected groups. The contract of a delivered shot says where its camera stood
# (a zone, a lens) and what had to be seen in the picture. A note that unlocks the camera asked for another camera;
# one that also opens the shot at the stage `shot` asked for another picture. Measured against the old contract,
# such a revision "newly fails" exactly the rules that describe the delivered picture, and it would be thrown away
# before anyone saw it. So those rules do not count against it: whether the new picture is right is what the vote
# on "does what the note asks" and "fits the film" decides. Every rule released is named in the record (`freed`).
RELEASED = {'camera': ('camera_zone_ok', 'lens_ok')}          # by the group a note unlocks
RESTAGED = ('subject_in_frame_ok', 'must_see_ok')             # by `stage: shot` with the camera unlocked; and every must_see:<part>


def released(rule, note):
    """Does this note release this rule of the delivered shot's contract (see RELEASED)?"""
    unlock = note.get('unlock') or []
    if any(rule in RELEASED.get(g, ()) for g in unlock):
        return True
    return note.get('stage') == 'shot' and 'camera' in unlock and (rule in RESTAGED or rule.startswith('must_see:'))


def moves(note):
    """Is what the note asks for movement, which a still cannot show? Its stage is `motion`, or it unlocks the camera."""
    return note.get('stage') == 'motion' or 'camera' in (note.get('unlock') or [])


def motion_numbers(m):
    """What the record keeps of the measurement of one burst (kit/motionview.py): lengths in pixels of the full frame."""
    out = {k: m[k] for k in ('shot_frames', 'percent', 'blur', 'shutter', 'of', 'measured', 'above_seen', 'seen_px', 'most', 'middle', 'least', 'median_rms',
                             'change') if k in (m or {})}
    if isinstance((m or {}).get('whole'), dict):     # the movement over every frame of the shot (kit/track.py), without the series of its chart
        out['whole'] = {k: v for k, v in m['whole'].items() if k not in ('trace', 'trace_slow')}
    elif (m or {}).get('whole_error'):
        out['whole'] = dict(error=str(m['whole_error'])[-200:])
    return out


def whole_line(m):
    """What was measured over the whole shot of one version, as a judge of the motion view reads it."""
    w = (m or {}).get('whole')
    return str(w['line']) if isinstance(w, dict) and w.get('line') else 'not measured over the whole shot'


def motion_line(m):
    """The measured numbers of one version's burst, as a judge of the motion view reads them."""
    m = m or {}
    most, mid, least = m.get('most'), m.get('middle'), m.get('least')
    if not most or not mid or not least:
        return 'no region of the picture could be measured (nothing in it has texture, or it moves too fast to follow)'
    return ('%d of the %d regions could be measured, and %d of them jump %.1f px rms or more; the region in the middle of them (%s) jumps %.1f px rms '
            'and %.1f px at its largest, and turns back %.0f times a second; the region that jumps most (%s) %.1f px rms and %.1f px at its largest; the '
            'steadiest (%s) %.1f px rms; the steady travel of the middle region is %.1f px a frame'
            % (m.get('measured') or 0, m.get('of') or 0, m.get('above_seen') or 0, m.get('seen_px') or 0.0, mid['region'], mid['rms'], mid['peak'],
               mid['reversals_per_s'], most['region'], most['rms'], most['peak'], least['region'], least['rms'], mid.get('travel') or 0.0))


def motion_text(n, left, right, rx, ry):
    """What a judge of the motion view is told in the place of the words on a still (the VIEW of judge/REVISEJ.md):
    what the two pictures are, how to read them, the measured numbers of each side, and what to answer from them."""
    a = left or right or {}
    f0, f1 = a.get('shot_frames') or [0, 0]
    pct = a.get('percent') or MOTION_PERCENT
    fl, fr = (left or {}).get('shot_frames'), (right or {}).get('shot_frames')
    which = 'For both versions the same %d consecutive frames (%d to %d of the %d of the shot) were rendered' % (a.get('frames') or MOTION_FRAMES, f0, f1, n)
    if fl and fr and list(fl) != list(fr):           # the two versions differ in length: each burst lies around the middle of its own version
        which = ('The two versions of the shot differ in length. Of each, %d consecutive frames around its own middle (LEFT frames %d to %d, RIGHT frames '
                 '%d to %d) were rendered' % (a.get('frames') or MOTION_FRAMES, fl[0], fl[1], fr[0], fr[1]))
    return ('Here each picture is not a frame of the shot. It is a motion view of one version: what moves from one frame to the next. ' + which + ' '
            'at %d x %d as the film is rendered. The four pictures above are each the '
            'difference between two consecutive frames, multiplied by %g: what does not move between the two frames is black, an edge that moves is a bright '
            'line, the wider the further it moved. A steady camera move or a thing that travels gives the same lines in all four; a tremble gives lines that '
            'differ from one to the next. The faint grid marks the regions in which the shift between consecutive frames was measured (rows a to c from the '
            'top, columns 1 to 4 from the left). The chart below shows, step by step through the burst, how far a region jumped beyond its steady travel: '
            'orange (sideways) and blue (up and down) for the region that jumps most, thin white for the region in the middle of the measured ones, grey '
            'for the steadiest; its dotted lines are %g px apart and it ends at %g px either way. All lengths are pixels of the full %d x %d frame. A jump '
            'of about %.1f px (a thousandth of the frame width) is where a viewer begins to see a tremble when the film plays; one well below that is not '
            'seen. A camera that trembles moves the whole picture, so most regions jump alike; a thing that trembles moves only the regions it is in. A '
            'region in which things move too fast to follow is not measured, and may be bright in the pictures of both versions. Measured in LEFT: %s. '
            'Measured in RIGHT: %s.%s For `asked`, judge the movement the note names from this view and these numbers: how large it is, where in the picture '
            'it is, how often it turns. Answer "tie" if the two move alike, or if neither shows a movement of the kind the note names that a viewer would '
            'see. For `fits`, answer "tie" unless the movement of one version would plainly harm the shot (a shake so strong that the subject is hard to '
            'follow, a jump that reads as an error).'
            % (rx * pct // 100, ry * pct // 100, a.get('gain') or 6, a.get('grid_px') or 2, a.get('span_px') or 8,
               rx, ry, rx / SEEN, motion_line(left), motion_line(right), whole_text(left, right)))


def slow_apart(left, right):
    """How far the slow parts of the two versions lie apart over the shot, peak to peak in pixels of the full frame:
    (near, far). None when one of them was not measured or they differ in length."""
    out = []
    for key in ('near', 'far'):
        a, b = ((((m or {}).get('whole') or {}).get('trace_slow') or {}).get(key) for m in (left, right))
        if not a or not b or len(a) != len(b):
            return None
        d = [(q[0] - p[0], q[1] - p[1]) for p, q in zip(a, b)]
        out.append(((max(x for x, _ in d) - min(x for x, _ in d)) ** 2 + (max(y for _, y in d) - min(y for _, y in d)) ** 2) ** 0.5)
    return out


def whole_text(left, right):
    """What the judges of the motion view are told about the whole shot ('' when neither version was measured over it)."""
    if not any(isinstance((m or {}).get('whole'), dict) for m in (left, right)):
        return ''
    apart = slow_apart(left, right)
    both = '' if apart is None else (' A shot may wander slowly in both versions alike (its camera move is not a steady travel); what one version has and '
                                     'the other has not is how far their slow parts lie apart: %.1f px peak to peak in the near part and %.1f px in the '
                                     'far part.' % tuple(apart))
    return (' A burst is a few frames, and on a few frames a vibration of one fixed frequency and the irregular tremble of air look alike. So each '
            'version was also followed over every frame of the shot, in the scene itself: one point of the scene in each region, the nearest third '
            'of them as "near" and the farthest third as "far", each without its own slow travel. The lowest band of each picture shows it from the '
            'first frame of the shot (left) to the last (right), with the same scale as the chart above it: orange (sideways) and blue (up and down) '
            'for near, white and grey for far, a tick at every second, the frames of the burst in the lighter column; the dim thin lines are how near '
            'wanders slowly beyond a steady travel. A movement is seen in two ways: as a fast shiver (the jump from frame to frame, which the burst '
            'measures) or as slow wandering of a clear size (the picture drifting by several pixels over a second or more, which only the whole shot '
            'shows; real footage from the air or from a hand has most of its size there). A version whose fast part is small and whose slow part is '
            'clear does move: the small numbers of its burst do not make it "none". Only where neither is there does nothing move. LEFT, %s. RIGHT, '
            '%s.%s Where the '
            'note asks for a movement of nature (air, water, a road, a camera in a hand, something alive), a movement that this line calls a regular '
            'vibration is not that movement, however well its size fits: do not prefer it for `asked` on its size alone, and for `fits` it is a harm, '
            'because a viewer reads it as a machine when the film plays. Where the note asks for the vibration of a machine, it is what was asked.'
            % (whole_line(left), whole_line(right), both))


def words(v):
    return [w.strip().lower() for w in re.split(r'[,;]', v) if w.strip()]


def mentioned(text):
    """The protected groups a note's text speaks of. Nothing is unlocked by it: only the line `unlock` does that.
    It is what the record shows beside a group that holds, so that a reader sees what the note may have meant."""
    low = str(text).lower()
    return [g for g in GROUPS if any(re.search(r'(?<![a-z])%s(?![a-z])' % re.escape(w), low) for w in NAMES[g])]


def brief(text, n):
    return text if len(text) <= n else text[:n].rsplit(' ', 1)[0] + ' ...'


def parse(text, default=1, ceiling=3):
    """A note file: the note (see one_part) with `fallbacks`, the parts after each line `--- fallback ---` in their
    order, each read as a note of its own (its own first lines as hints, its own text). A fallback part that asks
    for no session (no text, or `candidates: 0`) is left out, and `read` of the note says so."""
    first, *more = FALLBACK.split(str(text).replace('\r\n', '\n'))
    note = one_part(first, default, ceiling)
    note['fallbacks'] = []
    for i, t in enumerate(more, 1):
        p = one_part(t, default, ceiling)
        if p['candidates']:
            note['fallbacks'].append(p)
        else:
            note['read'].append('the fallback part %d asks for no session: it is left out' % i)
    return note


def one_part(text, default=1, ceiling=3):
    """A revision note: dict(text, candidates, stage, risk, part, unlock, people, frames, mentions, read). The hints are the
    first lines of the form `key: value` with a value that can be read; the first other line begins the text. A line
    that looks like a hint and cannot be read as one is text, and `read` says so. unlock: the groups of the line
    `unlock` and no other; mentions: the groups the text speaks of without that line. A note with the line `less`
    also carries `less`, the package ids of that line (lessnote.py); a note without it has no such key."""
    lines = str(text).replace('\r\n', '\n').split('\n')
    hints, said, i = {}, [], 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        m = HEAD.match(lines[i])
        if not m:
            break
        key, val = m[1].lower(), m[2]
        got = None
        if key == 'candidates' and re.fullmatch(r'\d{1,2}', val):
            got = int(val)
        elif key == 'stage' and val.lower() in STAGES:
            got = val.lower()
        elif key == 'risk' and words(val) and all(re.fullmatch(r'[a-z][a-z-]{1,20}', w) for w in words(val)):
            got = words(val)
        elif key == 'part' and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,30}', val):
            got = val.upper()
        elif key == 'unlock' and words(val) and all(w in GROUPS for w in words(val)):
            got = words(val)
        elif key == 'people' and val:
            got = ' '.join(val.split())[:600]
        elif key == 'frames' and re.fullmatch(r'\d{1,4}', val) and int(val) > 0:
            got = int(val)
        elif key == 'less':
            got = lessnote.ids(val)
        if got is None:
            said.append('the line "%s" is read as text, not as a hint' % lines[i].strip()[:80])
            break
        hints[key] = got
        i += 1
    body = '\n'.join(lines[i:]).strip() or hints.get('people') or ''      # a note that is only the line `people: ...` asks for just that
    n = hints.get('candidates', default)
    if n > ceiling:
        said.append('%d candidates were asked for; the ceiling is %d' % (n, ceiling))
    n = max(0, min(int(n), int(ceiling), len(LETTERS)))
    if not body and n:
        said.append('the note has no text: no session is started')
        n = 0
    unlock = [g for g in GROUPS if g in hints.get('unlock', [])]
    return dict(text=body, candidates=n, stage=hints.get('stage', 'fix'), risk=hints.get('risk', []), part=hints.get('part'),
                unlock=unlock, people=hints.get('people'), frames=hints.get('frames'), mentions=[g for g in mentioned(body) if g not in unlock], read=said,
                **({'less': hints['less']} if hints.get('less') else {}))


def people_literal(paths):
    """The people block a revision hands in: the literal `PEOPLE = {...}` at the top level of one of its shot's
    modules (the module `shot_<id>_people.py` first), read as data and never run. None when there is none."""
    import ast
    for p in sorted((Path(x) for x in paths), key=lambda p: (not p.stem.endswith('_people'), p.name)):
        try:
            body = ast.parse(p.read_text()).body
        except (OSError, SyntaxError, ValueError, RecursionError, MemoryError):
            continue
        for node in body:
            if isinstance(node, ast.Assign) and any(isinstance(x, ast.Name) and x.id == 'PEOPLE' for x in node.targets):
                try:
                    v = ast.literal_eval(node.value)
                except (ValueError, SyntaxError, TypeError, RecursionError, MemoryError):
                    continue
                if isinstance(v, dict):
                    return v
    return None


def people_block(v, sid):
    """A handed-in people block as the record keeps it: what the lane keeps of a contract's block (lanerun.
    people_block: usable roles, the library always the installed one), with every role in this shot and no other.
    None when it names no role that can be used here."""
    import lanerun
    if not isinstance(v, dict) or not isinstance(v.get('roles'), list):
        return None
    roles = [dict(r, shots=[sid]) for r in v['roles'] if isinstance(r, dict) and (not isinstance(r.get('shots'), list) or sid in r['shots'])]
    return lanerun.people_block(dict(v, roles=roles), [sid])


def people_verdict(rep, block):
    """Does a revision pass the people gate? rep: the report of the kit's check of its saved shot (kit/people/
    people.py check; None when there is none); block: its people block as people_block() gives it. Returns
    (passes, the words of the record, the number of figures, the problems)."""
    if not isinstance(rep, dict):
        return False, 'the people check did not run on it', 0, []
    bad = [str(x) for x in rep.get('problems') or []]
    n = len(rep.get('figures') or [])
    if bad:
        return False, 'the people check found %d problem%s in it (%s)' % (len(bad), 's' if len(bad) > 1 else '', bad[0][:200]), n, bad
    if not n:
        return False, 'the note asks for people and its saved shot has no figure of the people kit', 0, []
    if not block:
        return False, 'it hands in no people block that can be read (`PEOPLE = {...}`, a plain literal in a module of the shot)', n, []
    return True, '%d figures, no problem' % n, n, []


def changed(before, after, held, resized=False):
    """The protected groups among `held` whose values differ between two lock reports (check.json): what the lock
    measured of the camera at the first, the middle and the last frame, of the motion blur and of the lens.
    resized: the two versions differ in length (a note's line `frames`). Their frames have other numbers and their
    middles are other moments, so the camera is compared where the two can be compared: it must stand in the same
    place with the same lens at the first and at the last frame; the way between is re-timed and not compared."""
    a, b = before or {}, after or {}
    da, db = a.get('dof') or {}, b.get('dof') or {}
    cam = lambda c: [(e.get('frame'), e.get('location'), e.get('lens')) for e in c.get('camera_path') or []]
    if resized:
        ends = lambda c: [(e.get('location'), e.get('lens')) for e in (lambda rows: rows[:1] + rows[-1:] if len(rows) > 1 else rows)(c.get('camera_path') or [])]
        cam = ends
    out = []
    def optics(c, key):
        rows = [e[key] for e in c.get('camera_path') or [] if key in e]
        return rows[:1] + rows[-1:] if resized and len(rows) > 1 else rows
    if 'camera' in held and (cam(a) != cam(b) or optics(a, 'projection') != optics(b, 'projection')):
        out.append('camera')
    if 'shutter' in held and ((a.get('shutter') or {}).get('now') != (b.get('shutter') or {}).get('now')
                              or optics(a, 'readout') != optics(b, 'readout')):
        out.append('shutter')
    if 'aperture' in held and (da.get('use'), da.get('fstop')) != (db.get('use'), db.get('fstop')):
        out.append('aperture')
    if 'focus' in held and (da.get('use') or db.get('use')) and da.get('focus') != db.get('focus'):
        out.append('focus')
    return out


def observations(seats, got, spare=()):
    """An uninformative still for a motion note may still show how the shot fits."""
    out = {}
    for q in ('asked', 'fits'):
        views, same, asked, unknown = {}, 0, 0, 0
        for x in seats:
            name, view = x[0], x[6]
            a = got.get(name) or {}
            views.setdefault(view, 0)
            if a.get('identical'):
                same += 1
            elif name not in spare:
                asked += 1
                views[view] += a.get(q) in ('L', 'R', 'tie')
                unknown += a.get(q) == 'cannot tell'
        n = sum(views.values())
        out[q] = dict(status='not observed' if not n else 'partial' if n < asked else 'complete',
                      views=views, observed=n, asked=asked, cannot_tell=unknown, identical=same, spared=len(seats) - asked - same)
    return out


def verdict(asked, fits, empty):
    """Does a revision pass the keep rule? asked, fits: the counts [delivered, revision, ties] of the two questions
    (sched.Count); empty: sched.empty. Returns (passes, the words of the record)."""
    if getattr(asked, 'same', 0) and asked.same == asked.seats:
        return None, 'the same pictures as the delivered version: nothing was voted on'
    for question, votes in (('what the note asks', asked), ('how it fits the film', fits)):
        if empty(votes):
            return None, 'no valid ballot on %s (not observed): the delivered version stands' % question
    if asked[1] <= asked[0]:
        return False, 'the judges do not find that it does what the note asks (%d for the revision, %d for the delivered version, %d ties)' % (
            asked[1], asked[0], asked[2])
    if fits[1] < fits[0]:
        return False, 'it does what the note asks but fits the film less (%d for the revision, %d for the delivered version, %d ties)' % (
            fits[1], fits[0], fits[2])
    return True, 'passes the keep rule'


def best(rows):
    """Of the candidates that pass, the one to keep. rows: [(name, asked count, fits count)] in the order of their
    letters. The larger margin on "does what the note asks", then on "fits the film", then the earlier one."""
    if not rows:
        return None
    return sorted(rows, key=lambda r: (-(r[1][1] - r[1][0]), -(r[2][1] - r[2][0]), [x[0] for x in rows].index(r[0])))[0][0]


class Revise:
    """The revision of one adopted scene run. ns: the scheduler's own namespace (its globals), as lanerun.Lanes."""

    def __init__(self, ns):
        self.ns = ns
        self._rec = None
        self._len, self._con = {}, {}                # {version: its length in frames}, {version: the contract it is built with, when not the run's}
        self._fx = None                              # the result of the revise stage, once it is there

    # ------------------------------------------------------------ small things
    @property
    def cfg(self):
        return self.ns['CFG']

    @property
    def run(self):
        return Path(self.ns['RUN'])

    def on(self):
        return bool(self.cfg.get('adopt'))

    def log(self, *a):
        self.ns['log']('revise:', *a)

    def refuse(self, why, *ways):
        return self.ns['Refused'](why, resume=list(ways))

    def record(self):
        """The adoption record, read once per start of the scheduler. Without it the scene waits."""
        if self._rec is None:
            try:
                self._rec = adopt.record(self.run)
            except adopt.Problem as e:
                raise self.refuse(str(e))
        return self._rec

    def stands(self, f):
        """Do the delivered frames of this shot stand (f: its entry in the result of the revise stage)?"""
        return self.on() and not (f or {}).get('revised')

    def shots(self):
        return self.ns['read_json'](Path(self.ns['HAND']) / 'contracts.json')['shots']

    def base_name(self, sid):
        return sid + 'dl'                           # the delivered version, locked under this install: lock_<SID>dl

    def minutes(self, note):
        cfg = self.cfg
        return cfg['shot_min'] if note['stage'] == 'shot' else (cfg.get('revise_min') or cfg['fix_min'])

    def folder(self, sid):
        d = self.run / 'revise' / sid
        d.mkdir(parents=True, exist_ok=True)
        return d

    # ------------------------------------------------------------ notes
    def notes(self):
        """{shot id: the parsed note} for the shots of the contract that have a note file. A shot that the design
        lane is to print graphics on and that has no note is treated as one with a note that asks for no session:
        the lane works on a version that is locked here. Not a shot that is asked for the words it carried when it
        was delivered: its delivered print stands (lanerun.delivered_print), and nothing is locked for it."""
        cfg, out = self.cfg, {}
        ids = [s['id'] for s in self.shots()]
        folder = Path(self.ns['NOTES'])
        for sid in ids:
            p = folder / (sid + '.md')
            if p.is_file():
                try:
                    text = p.read_text()
                except (OSError, UnicodeDecodeError) as e:
                    raise self.refuse('the note %s cannot be read: %r' % (p, e))
                out[sid] = dict(parse(text, int(cfg.get('fix_cands', 1)), int(cfg.get('fix_cands_max', 3))), file=str(p),
                                sha256=self.ns['evidence'].digest(p))
        try:
            lanes = self.ns['LANES']
            for sid, t in sorted((lanes.safe('triggers', {}, lanes.triggers) or {}).items()) if lanes.on('design') else []:
                # (a shot that keeps its delivered frames and words keeps the delivered print: nothing is locked for it)
                if sid in ids and sid not in out and not lanes.safe('delivered print', {}, lanes.delivered_print, sid, t):
                    out[sid] = dict(parse('', 0), file=None, sha256=None, lane='graphics on the picture were asked for this shot')
        except Exception as e:
            self.log('the lanes could not be asked which shots they work on:', repr(e)[:200])
        strays = sorted(p.name for p in folder.glob('S*.md') if p.stem not in ids) if folder.is_dir() else []
        if strays:
            self.log('WARNING: notes for shots this scene does not have:', strays)
        return out

    def shot_view(self, shot, note):
        """The shot as the close look and the kits see it: with an element of each kind the note's `risk` names,
        beside what the contract tags itself."""
        have = {str(t.get('risk')).lower() for t in shot.get('targets') or [] if isinstance(t, dict) and t.get('risk')}
        more = [dict(risk=k, what='the %s the revision note is about' % k, **({'part': note['part']} if note.get('part') else {}))
                for k in note.get('risk') or [] if k not in have]
        return dict(shot, targets=list(shot.get('targets') or []) + more) if more else shot

    def holds(self, shot, e, note):
        """(the protected groups that hold in a revision of this shot, the ones its note unlocks, the other protected
        values): from the scene's list, the shot's contract and what was protected when it was delivered."""
        prot = self.ns['protect_of'](shot, dict(protect=e.get('protect') or []))
        free = [g for g in prot if g in GROUPS and g in note['unlock']]
        return [g for g in prot if g in GROUPS and g not in free], free, [p for p in prot if p not in GROUPS]

    # ------------------------------------------------------------ people by motion capture (the hint `people`)
    def people_of(self, note, shot=None):
        """What the hint `people` of a note comes to in this scene: dict(asked, state 'on') or dict(asked, state
        'refused', why). It needs what the people lane needs: the switch `people` of the scene's config, the kit
        and the baked library. Called only for a note that has the hint."""
        why = None
        try:
            import lanes
            import lanerun
            if not lanes.flag(self.cfg, 'people'):
                why = 'the config of this scene does not have `people` on'
            elif not (Path(self.ns['KITX']) / 'people' / 'people.py').is_file():
                why = 'the kit of this run has no people tool (kit/people)'
            else:
                missing = [Path(x).name for x, _ in lanes.needs(dict(people=True), lanerun.assets_dir(self.cfg))]
                if missing:
                    why = 'the motion-capture library is not in place (~/assets/%s: %s missing)' % (lanes.MOCAP, ', '.join(missing))
        except ImportError:
            why = 'this install has no people lane'
        except ValueError as e:                      # a misspelt switch
            why = str(e)
        if not why and figureplan.on(self.cfg):
            return figureplan.revision(note, self.cfg, self.ns, shot)
        return dict(asked=note['people'], state='refused', why=why) if why else dict(asked=note['people'], state='on')

    def people_task(self, name, sid, lock):
        """The lane's own people check on the saved shot of one revision: a CPU task, as the lane starts it."""
        import lanerun
        ns, blend = self.ns, Path(lock['blend'])
        task = 'ppl_' + name
        ns['code_task'](task, [(self._con.get(name) or Path(ns['HAND']) / 'contracts.json', 'out/contracts.json')], lanerun.people_check_cmd(blend.name, sid), ngpu=0,
                        minutes=ns['LANES'].opt('lane_check_min'), ro=['%s:src' % blend.parent])
        return task

    def people_gate(self, name, sid, lock, cand, pp):
        """The people gate of one revision, read from its check and its modules. Returns None when it passes, else
        the words of the record; cand['people'] gets what was found either way."""
        ns = self.ns
        task = 'ppl_' + name
        rep = ns['evidence'].admit(Path(ns['S']) / task, lambda out: ns['read_json'](out / 'people.json', None))
        block = people_block(people_literal(ns['shot_files'](lock['dir'], sid)), sid)
        ok, said, n, bad = people_verdict(rep, block)
        cand['people'] = dict(task=task, figures=n, problems=bad, roles=[str(r.get('id')) for r in (block or {}).get('roles') or []],
                              **({'block': block} if block else {}))
        return figureplan.changed(pp, block, rep) if ok else said + ('' if isinstance(rep, dict) else ': see s/%s/work/out/people.log' % task)

    # ------------------------------------------------------------ movement shown as movement, stills where the versions differ
    def motion_task(self, version, sid, lock, size):
        """A burst of one locked version (kit/burst.py): a few consecutive frames of its saved file at reduced size, on
        one GPU, and the motion view made from them. The lock's folder is read, not written."""
        ns, blend = self.ns, Path(lock['blend'])
        task = 'mv_' + version
        cmd = ('cd ~/work && mkdir -p out && blender -b --disable-autoexec src/%s -t 8 --python-exit-code 1 -P ~/kit/burst.py -- %s %d %d %d %d '
               '> out/burst.log 2>&1' % (blend.name, sid, ns['RX'], ns['RY'], MOTION_FRAMES, MOTION_PERCENT))
        frame_s = max(self.cfg['budget'][size] * (MOTION_PERCENT / 100.0) ** 2, 8)      # as the lock's reduced stills: the same samples a pixel
        # ... and, without a render, the path of the scene's points over every frame (kit/track.py, inside the same task): up to four minutes more
        ns['code_task'](task, [], cmd, minutes=max(8.0, (2 * MOTION_FRAMES * frame_s + 360) / 60.0) + 4.5, ro=['%s:src' % blend.parent])
        return task

    def motion_of(self, version):
        """The burst of one version as evidence: dict(dir, motion: the measurement) or None (the task failed, or left
        no view or no numbers)."""
        ns = self.ns
        d = Path(ns['S']) / ('mv_' + version)

        def read(out):
            m = ns['read_json'](out / 'check/motion.json', None)
            return m if isinstance(m, dict) and m.get('pairs') and (out / 'check/motion.png').is_file() else None
        m = ns['evidence'].admit(d, read)
        return dict(dir=str(d / 'work' / 'out'), motion=m) if m else None

    def motion_views(self, voting, base, post, by, now):
        """For the revisions that are voted on and whose note is about movement: a burst of the delivered version (one a
        shot, shared by its candidates and its rounds) and one of each such revision. Returns {revision: (the delivered
        burst, its own)}; a revision is missing where one of the two bursts failed, and is then judged on the stills alone."""
        want = [(sid, name) for sid, name, _c in voting if moves(now[sid][1])]
        if not want:
            return {}
        tasks = {}
        for sid in dict.fromkeys(sid for sid, _n in want):
            tasks[self.base_name(sid)] = self.motion_task(self.base_name(sid), sid, base[sid], by[sid]['size'])
        for sid, name in want:
            tasks[name] = self.motion_task(name, sid, post[name], by[sid]['size'])
        self.ns['wait'](list(tasks.values()))
        got = {v: self.motion_of(v) for v in tasks}
        return {name: (got[self.base_name(sid)], got[name]) for sid, name in want if got[self.base_name(sid)] and got[name]}

    def stills(self, before, after, n):
        """(the views of the locks' pictures on which a revision is compared, how much the two versions differ at each
        moment the locks show). The views are the three frames and the strip. The locks also hold two small frames
        between the stills (the strip's other two moments): where the versions differ most at one of them, FAR times
        more than at any of the three frames, and it is not next to one of them, that frame is one more still
        (`q<frame>`), so that a change which shows only between the stills is put before judges. The differences are the mean of the pictures' difference, 0..255."""
        ns = self.ns
        ask = ns['lib'].ask
        ask.FF = ns['lib'].FF
        moments = lambda lock: ((((lock.get('check') or {}).get('proofs') or {}).get('strip.png') or {}).get('frames') or [])[1:-1]
        between = ['q%d' % f for f in moments(before)] if moments(before) == moments(after) else []
        near = max(1, n // 12)                       # a frame this close to one of the three stills shows what that still shows
        apart = [k for k in between if min(abs(int(k[1:]) - f) for f in (1, (1 + n) // 2, n)) > near]
        d = {}
        for key in ['f1', 'f2', 'f3'] + between:
            a, b = ns['view_file'](before['dir'], key, before.get('frames') or n), ns['view_file'](after['dir'], key, after.get('frames') or n)
            m = ask.difference(a, b) if a.is_file() and b.is_file() else None
            if m is not None:
                d[key] = round(m[0], 3)
        keys = list(VIEWS)
        three = [d[k] for k in ('f1', 'f2', 'f3') if k in d]
        far = [k for k in apart if k in d]
        if len(three) == 3 and far:
            k = max(far, key=lambda x: d[x])
            if d[k] >= ask.SAME_MEAN and d[k] > FAR * max(three):
                keys.append(k)
        return keys, d

    def people_record(self, sid, r, f, ppl):
        """After the choice: the record of a shot whose note asked for people (in the round whose revision is kept, if
        that round's part of the note asked), and the lane's row of the shot: the check that was the gate of the kept
        revision is this shot's people check; the licence record counts from it."""
        states = {n: v for (s_, n), v in ppl.items() if s_ == sid and v.get('state') == 'on'}
        for st in states.values():
            for k in ('version', 'task', 'figures', 'block'):
                st.pop(k, None)
        row = None
        if f.get('revised'):
            c = self.cand(r, f['version'])
            st, got = states.get(c.get('round', 1)), c.get('people') or {}
            if st is not None:
                st.update(version=f['version'], task=got.get('task'), figures=got.get('figures'), block=got.get('block'))
                row = dict(task=got.get('task'), state='ok', figures=got.get('figures') or 0, problems=[], version=f['version'], block=got.get('block'))
        lanes = self.ns['LANES']
        lanes.safe('people of a revision', None, lanes.revised_people, sid, row)

    # ------------------------------------------------------------ the parts of a note and its rounds
    def round_limit(self):
        """How many rounds a note may take in this scene: config `revise_rounds` (1: the note alone), never more than ROUNDS."""
        try:
            n = int(self.cfg.get('revise_rounds') or 1)
        except (TypeError, ValueError):
            n = 1
        return max(1, min(n, ROUNDS))

    def part_name(self, rnd):
        return 'note' if rnd == 1 else 'fallback %d' % (rnd - 1)

    def version(self, sid, rnd, letter):
        return '%srv%s%s' % (sid, '' if rnd == 1 else rnd, letter)      # S2rva, S2rvb; in the second round S2rv2a

    def seat(self, rnd, letter):
        return 'rj%s%s' % ('' if rnd == 1 else rnd, letter)             # the judges of a revision: rja_..., in the second round rj2a_...

    def hints(self, note):
        return dict(candidates=note['candidates'], stage=note['stage'], risk=note['risk'], part=note['part'], unlock=note['unlock'],
                    **({'people': note['people']} if note.get('people') else {}), **({'frames': note['frames']} if note.get('frames') else {}),
                    **({'less': note['less']} if note.get('less') else {}))

    # ------------------------------------------------------------ a note that gives its shot another length (the line `frames`)
    def length(self, name, sid):
        """The length of one version of a shot, where it is not for the run's contract to say: a revision made at
        another length, and the delivered version, which keeps the delivered length whatever the contract says once
        a revision of another length is kept. None: as the contract says. After a restart the lengths are read from
        the adoption record and from what the revise stage kept."""
        if name in self._len:
            return self._len[name]
        try:
            e = self.record()['shots'].get(sid) or {}
            if name in (self.base_name(sid), e.get('version')):
                return int(e['frames'])
            fx = self.ns['read_json'](self.run / 'stage' / '5-revise.json', None) or {}
            f = (fx.get('shots') or {}).get(sid) or {}
            if f.get('version') == name and f.get('frames'):
                return int(f['frames'])
        except Exception:
            pass
        return None

    def length_for(self, sid, note, e, said):
        """The length at which the versions of this part of a note are made: the delivered one, or the one its line
        `frames` asks for when the rule admits it (length_rule); a line that is refused is said in `said`."""
        want, was = note.get('frames'), int(e['frames'])
        if not want or int(want) == was:
            return was
        why = length_rule(int(want), was, note['stage'], self.cfg)
        if not why and self.ns.get('COMPOSE') and self.ns['COMPOSE'].on:
            why = self.ns['COMPOSE'].truncates(sid, int(want))
        if why:
            said.append('the line `frames: %d` is refused: %s; this part is worked at the delivered length of %d frames' % (want, why, was))
            return was
        return int(want)

    def contract_at(self, sid, n):
        """The run's contract with this one shot at n frames: the contract the versions of another length are built,
        locked and checked with. Written once per shot and length."""
        path = self.folder(sid) / ('contracts_%d.json' % n)
        con = self.ns['read_json'](Path(self.ns['HAND']) / 'contracts.json')
        delivered = self.ns['read_json'](self.run / 'adopt' / 'delivered' / 'contracts.json', None)
        con = delivered if isinstance(delivered, dict) else con      # the lengths of the other shots as they were delivered
        for s in con['shots']:
            if s['id'] == sid:
                s['frames'] = int(n)
        self.ns['take'].resize(con, self.cfg)
        if self.ns['read_json'](path, None) != con:
            self.ns['write_json'](path, con)
        return path

    def files_for(self, name, files):
        """The files of a task that builds this version: with its own contract in the place of the run's, when it has one."""
        con = self._con.get(name)
        return [(con, rel) if con and Path(rel).name == 'contracts.json' else (p, rel) for p, rel in files]

    def apply_lengths(self, fx=None):
        """The run's contract and the scene's sound, as the lengths of the kept versions make them (fx: the result of
        the revise stage; None: everything as delivered). Called after the revise stage and wherever the run may
        have been seeded again; done twice, the second time changes nothing. The delivered contract and the
        delivered track are kept in adopt/delivered/ (contracts.json, ambience.wav: the run's own folder, which a
        run that continues this one does not copy, so that it starts from this run's lengths and its track as
        they are), and adopt/lengths.json names the files that differ from the adoption record for this reason,
        with their digests (adopt.check reads it)."""
        ns, rec = self.ns, self.record()
        hand, set_, snd = Path(ns['HAND']), Path(ns['SET']), self.run / 'sound' / 'ambience.wav'
        was = {sid: int(e['frames']) for sid, e in rec['shots'].items()}
        want = {sid: int(((fx or {}).get('shots') or {}).get(sid, {}).get('frames') or n) for sid, n in was.items()}
        note = self.run / 'adopt' / 'lengths.json'
        keep = self.run / 'adopt' / 'delivered'
        keep_con, keep_snd = keep / 'contracts.json', keep / 'ambience.wav'
        if want == was and not note.exists():
            return {}
        keep.mkdir(parents=True, exist_ok=True)
        con = ns['read_json'](hand / 'contracts.json')
        if not keep_con.exists():
            shutil.copyfile(hand / 'contracts.json', keep_con)
        if {s['id']: int(s['frames']) for s in con['shots']} != want:
            for s in con['shots']:
                s['frames'] = want[s['id']]
            ns['take'].resize(con, self.cfg)
        for d in (hand, set_):
            if ns['read_json'](d / 'contracts.json', None) != con:
                ns['write_json'](d / 'contracts.json', con)
        if snd.is_file() or keep_snd.is_file():
            if not keep_snd.exists():
                shutil.copyfile(snd, keep_snd)
            rows = [(was[s['id']], want[s['id']]) for s in con['shots']]
            try:
                if want == was:
                    shutil.copyfile(keep_snd, snd)
                else:
                    relay_sound(keep_snd, snd, rows)
            except Exception as e:                  # the film takes a track that is too short or missing as silence and says so
                self.log('the sound of the scene could not be laid against the new lengths:', repr(e)[:200])
        moved = {sid: [was[sid], want[sid]] for sid in was if want[sid] != was[sid]}
        files = {str(p.relative_to(self.run)): ns['evidence'].digest(p) for p in (hand / 'contracts.json', set_ / 'contracts.json', snd) if p.is_file()}
        said = dict(shots=moved, files=files)
        if ns['read_json'](note, None) != said:
            ns['write_json'](note, said)
            self.log('lengths: the contract and the sound of the run follow the kept versions:' if moved else
                     'lengths: the contract and the sound of the run are as delivered again', moved or '')
        return moved

    def part(self, sid, rnd, note, shot, e, ppl):
        """One part of a note as its round takes it: (the protected groups that hold, the ones it unlocks, the other
        protected values, what is to be said of it beyond its own `read`). The hint `people` of the part is settled
        here (ppl[(shot, round)]), and what is said is logged."""
        held, free, other = self.holds(shot, e, note)
        said = ['the text speaks of the %s, which holds: only a line `unlock: %s` among the hints lets a revision change it' % (g, g)
                for g in note.get('mentions') or [] if g in held]
        note['length'] = self.length_for(sid, note, e, said)      # the length its versions are made at
        if note.get('people'):
            ppl[(sid, rnd)] = self.people_of(note, shot)
            if ppl[(sid, rnd)]['state'] != 'on':
                said.append('the hint `people` is refused: %s' % ppl[(sid, rnd)]['why'])
                if figureplan.on(self.cfg) and rnd == 1 and not note.get('fallbacks') and note['text'] == note['people']:
                    note['candidates'] = 0             # the refused figure was the whole note
        for line in said:
            self.log('note of', sid + ('' if rnd == 1 else ' (%s)' % self.part_name(rnd)) + ':', line)
        return held, free, other, said

    def against(self, seats, got):
        """What the judges who preferred the delivered version wrote of one revision: at most three remarks, cut short."""
        out = []
        for x in seats:
            ans = got.get(x[0])
            text = ' '.join(str(self.ns['said'](ans) or '').split())
            if text and (self.ns['count']([(ans, x[5])], 'asked')[0] or self.ns['count']([(ans, x[5])], 'fits')[0]):
                text = brief(text, 200)
                if text not in out:
                    out.append(text)
        return out[:3]

    def earlier(self, r, note, rnd, against):
        """What a later round is told of the rounds before it, under its own note: what each was asked, and what the
        gates and the judges said against each of its revisions, quoted briefly."""
        out = ['', '---', '', 'Earlier attempts at this shot. None of their revisions was kept: the delivered shot is still the one in the film, '
               'and you start from it.', '']
        for k in range(1, rnd):
            part = note if k == 1 else note['fallbacks'][k - 2]
            out += ['Attempt %d worked from this note:' % k, ''] + ['> ' + line for line in brief(part['text'], 900).splitlines()] + ['']
            rows = [c for c in r.get('candidates') or [] if c.get('round', 1) == k]
            for c in rows:
                line = '- %s: %s.' % (c['name'], brief(' '.join(str(c.get('result') or 'no result').split()), 400).rstrip('.'))
                if against.get(c['name']):
                    line += ' Judges who preferred the delivered shot wrote: ' + '; '.join('"%s"' % x for x in against[c['name']]) + '.'
                out.append(line)
            out += [] if rows else ['- no revision was made']
            out.append('')
        return '\n'.join(out)

    # ------------------------------------------------------------ stage 0-adopt
    def stage_adopt(self):
        ns = self.ns
        try:
            rec = adopt.seed(self.run, cfg=self.cfg, kit=ns['KITX'], log=lambda *a: ns['log'](*a))
        except adopt.Problem as e:
            raise self.refuse('the delivered scene cannot be continued: %s' % e,
                              'when the cause is repaired: python3 %s %s --resume (the scene is seeded again; what was copied stays)'
                              % (c2vtree.ROOT / 'gate.py', self.run))
        self._rec = rec
        for line in rec.get('left') or []:
            self.log('not taken over:', line)
        notes = self.notes()
        for sid, n in notes.items():
            for line in n['read']:
                self.log('note of', sid + ':', line)
            for i, part in enumerate(n.get('fallbacks') or [], 1):
                for line in part['read']:
                    self.log('note of', sid + ' (fallback %d):' % i, line)
        return dict(source=rec['from'], record='adopt/record.json', record_sha256=ns['evidence'].digest(self.run / 'adopt' / 'record.json'),
                    shots={sid: dict(version=e['version'], frames=e['frames'], look=e.get('look')) for sid, e in rec['shots'].items()},
                    notes={sid: dict(candidates=n['candidates'], stage=n['stage']) for sid, n in notes.items()}, left=rec.get('left') or [])

    def forecast_start(self):
        """Before the sessions: the farm may be asked for every frame of the shots that have a note with a session, at
        the price the delivered frames had; about when the sessions and their locks are through."""
        ns, cfg, rec = self.ns, self.cfg, self.record()
        try:
            notes, rows, clock = self.notes(), [], 0
            for s in self.shots():
                n = notes.get(s['id'])
                if n and n['candidates']:
                    e = rec['shots'][s['id']]
                    secs = e.get('render_s') or (e.get('timing') or {}).get('est_frame_s') or cfg['budget'].get(s.get('size'), cfg['budget']['medium'])
                    rows.append((s['id'], len(ns['picks'](s)) or int(n.get('frames') or s['frames']), float(secs), 'estimate', 0))
                    parts = [n] + list(n.get('fallbacks') or [])[:self.round_limit() - 1]      # every round the note may take, should each be needed
                    clock = max(clock, sum(self.minutes(x) for x in parts) + (len(parts) - 1) * (2 * cfg['lock_min'] + 8))
            if rows:
                ns['forecast'](time.time() + 60 * (clock + 2 * cfg['lock_min'] + 8), rows=rows, stage='0-adopt', how='limits')
            else:
                ns['forecast'](time.time(), timing=[], stage='0-adopt', how='now')         # nothing is to be rendered
        except Exception as e:
            self.log('forecast at 0-adopt not written:', repr(e)[:200])

    def forecast_end(self, fx):
        ns = self.ns
        try:
            kept = {sid: f for sid, f in fx['shots'].items() if f.get('revised')}
            if kept:
                ns['forecast_from'](kept, time.time(), '5-revise', fx=fx)
            else:
                ns['forecast'](time.time(), timing=[], stage='5-revise', how='now')
        except Exception as e:
            self.log('forecast at 5-revise not written:', repr(e)[:200])

    def stages(self):
        """The stages of a continued scene before its farm. Returns what the farm takes: {shots: {sid: version}}."""
        ns = self.ns
        ns['stage']('0-adopt', self.stage_adopt)
        if not (self.run / 'stage' / '5-revise.json').exists():
            self.forecast_start()
        fx = ns['stage']('5-revise', self.stage_revise)
        self._fx = fx
        self.apply_lengths(fx)                       # a kept version of another length: the contract and the sound of the run follow it
        self.write_record(fx)
        self.forecast_end(fx)
        return fx

    # ------------------------------------------------------------ stage 5-revise
    def delivered_lock(self, sid):
        """This install's lock of the delivered version of a shot, from the modules the adoption record lists."""
        folder = adopt.modules(self.run, sid, self.record())
        if folder is None:
            raise self.refuse('the delivered modules of shot %s are not the ones the adoption record lists (adopt/shots/%s)' % (sid, sid),
                              'python3 %s %s --check says what differs' % (c2vtree.ROOT / 'drivers' / 'adopt.py', self.run))
        return folder, self.ns['locked'](self.base_name(sid), sid, source=folder)

    def finish_spec(self, shot, f):
        """The delivered finish as the look pass gets it for the revised file: the delivered spec, with the shot's
        size and what is protected now."""
        return dict(f['look_spec'], size=shot['size'], protect=self.ns['protect_of'](shot, f))

    def finish_name(self, sid, tag):
        return 'lk_%s_%s' % (sid, tag if re.fullmatch(r'[A-Za-z0-9]{1,16}', str(tag)) else 'delivered')

    def stage_revise(self):
        ns, cfg, rec = self.ns, self.cfg, self.record()
        S, RX, RY = Path(ns['S']), ns['RX'], ns['RY']
        read_json, log = ns['read_json'], self.log
        self.apply_lengths(None)                     # the stage starts from the delivered lengths (it may be made again after a kept change of length)
        shots = self.shots()
        by = {s['id']: s for s in shots}
        notes = self.notes()
        res = dict(shots={}, revise={}, source=rec['from'])
        for s in shots:                              # every shot begins as it was delivered
            sid, e = s['id'], rec['shots'][s['id']]
            res['shots'][sid] = dict(version=e['version'], adopted=True, revised=False, fixed=False, look=e.get('look'), look_spec=e.get('look_spec'),
                                     timing=e.get('timing'), **({'protect': list(e['protect'])} if e.get('protect') else {}))
            res['revise'][sid] = dict(state=DELIVERED, why='no note', version=e['version'], frames=s['frames'])
        # 1. the delivered version of every shot with a note, locked under this install
        folders = {}
        for sid in notes:
            folders[sid] = adopt.modules(self.run, sid, rec)
            if folders[sid] is None:
                self.delivered_lock(sid)             # raises: the scene waits
            self._len[self.base_name(sid)] = int(rec['shots'][sid]['frames'])
            ns['lock'](self.base_name(sid), sid, ns['shot_files'](folders[sid], sid), by[sid]['size'])
        ns['wait'](['lock_' + self.base_name(sid) for sid in notes])
        if ns.get('COMPOSE'):
            ns['COMPOSE'].locks([(sid, self.base_name(sid), None) for sid in notes])
        base, ppl = {}, {}                           # ppl: {(shot, round): what the hint `people` of that part of the note comes to}, only where a part has the hint
        for sid, note in notes.items():
            base[sid] = self.delivered_lock(sid)[1]
            if not base[sid]['valid']:
                raise self.refuse('the delivered version of shot %s does not lock under this install (%s): see s/lock_%s/work/out/build.log'
                                  % (sid, base[sid].get('why', '?'), self.base_name(sid)),
                                  'when the cause is repaired: python3 %s %s --resume (the lock is made again; the delivered frames are not touched)'
                                  % (c2vtree.ROOT / 'gate.py', self.run),
                                  'to keep this shot as delivered: move its note away (notes/%s.md), then --resume' % sid)
            f, r = res['shots'][sid], res['revise'][sid]
            f.update(blend=base[sid]['blend'], dir=base[sid]['dir'])
            held, free, other, said = self.part(sid, 1, note, by[sid], rec['shots'][sid], ppl)
            r.update(why='no session was asked for' if not note['candidates'] else None, note=note['file'], note_sha256=note['sha256'],
                     hints=self.hints(note), read=note['read'] + said, holds=held, may_change=free, protected=other,
                     **({'people': ppl[(sid, 1)]} if (sid, 1) in ppl else {}),
                     delivered=dict(version=rec['shots'][sid]['version'], lock='lock_' + self.base_name(sid), proof=base[sid].get('proof'),
                                    rules_failed=(base[sid]['check'] or {}).get('rules_failed')), candidates=[])
            if note.get('lane'):
                r['why'] = 'no note; locked here because %s' % note['lane']
            if note.get('fallbacks'):                # the note carries a further attempt: every round of the shot is on record
                r['rounds'] = []
        # 2. the close look at the delivered version of the shots whose notes are to be worked on: advisory, handed to the session
        todo = [sid for sid, n in notes.items() if n['candidates']]
        looks = ns['aside'](ns['pilots'].close_look, self.run, [(self.shot_view(by[sid], notes[sid]), base[sid]['dir']) for sid in todo],
                            read_json(Path(ns['HAND']) / 'regions.json') or [], cfg, task=ns['code_task'], log=ns['log']) or {} if todo else {}
        res['close_delivered'] = sorted(looks)
        limit = self.round_limit()
        # recs: the sessions; finish: {shot: the finish task of its kept revision, not yet taken}; against: {revision: what judges
        # wrote against it}; last: {shot: its last round}; entries: {(shot, round): the round's record, for a note with fallback parts}
        recs, finish, against, last, entries, tasked = {}, {}, {}, {}, {}, set()

        def wave(batch):
            """One round of these shots: [(shot, round, the part of its note that the round works from)]. Sessions,
            locks, gates, votes and the keep rule; the finish of what is kept is started and not waited for."""
            now = {sid: (rnd, note) for sid, rnd, note in batch}
            more = [(self.shot_view(by[sid], note), base[sid]['dir']) for sid, rnd, note in batch if rnd > 1 and sid not in looks and note.get('risk')]
            if more:                                 # a later part names a kind of element that the first did not: the delivered version is looked at now
                looks.update(ns['aside'](ns['pilots'].close_look, self.run, more, read_json(Path(ns['HAND']) / 'regions.json') or [], cfg,
                                         task=ns['code_task'], log=ns['log']) or {})
                res['close_delivered'] = sorted(looks)
            # 3. the revise sessions
            names = []
            for sid, rnd, note in batch:
                s, r = by[sid], res['revise'][sid]
                d = self.folder(sid)
                if rnd == 1:
                    held, free, other = self.holds(s, rec['shots'][sid], note)
                else:
                    held, free, other, said = self.part(sid, rnd, note, s, rec['shots'][sid], ppl)
                pp = ppl.get((sid, rnd)) or {}
                if 'rounds' in r:
                    entries[(sid, rnd)] = dict(round=rnd, part=self.part_name(rnd), candidates=[])
                    if rnd > 1:
                        entries[(sid, rnd)].update(hints=self.hints(note), read=note['read'] + said, holds=held, may_change=free, **({'people': pp} if pp else {}))
                    r['rounds'].append(entries[(sid, rnd)])
                page = d / ('NOTE.md' if rnd == 1 else 'NOTE%d.md' % rnd)
                if not page.exists():                # written once: a restart hands the sessions the same text
                    page.write_text(note['text'].rstrip() + '\n' + (looks.get(sid) or '') + (self.earlier(r, notes[sid], rnd, against) if rnd > 1 else ''))
                minutes = self.minutes(note)
                proofs = [(p, 'proof/' + p.name) for p in sorted((Path(base[sid]['dir']) / 'check').glob('*'))
                          if p.suffix in ('.png', '.jpg') and not p.name.startswith('small_')]
                proofs += ns['take'].proof_files(base[sid]['dir'])
                was_n = int(rec['shots'][sid]['frames'])
                new_n = int(note.get('length') or was_n)     # the length the versions of this part are made at
                own = self.contract_at(sid, new_n) if new_n != was_n else None
                for letter in LETTERS[:note['candidates']]:
                    name = self.version(sid, rnd, letter)
                    self._len[name] = new_n
                    if own:
                        self._con[name] = own
                    text = ns['role']('REVISE.md', SID=sid, LSID=sid.lower(), REVISE_MIN=minutes, MIDF=(1 + new_n) // 2, HANDLE=ns['handle_of'](s),
                                      WAS_FRAMES=was_n, NEW_FRAMES=new_n,
                                      FIX_KEEP=cfg['fix_keep'], WAY=WAYS[letter] if note['candidates'] > 1 else '',
                                      HOLDS=', '.join(held + other) or 'nothing', MAY_CHANGE=(', '.join(free) or 'none of them') + lessnote.words(note),
                                      FIGURE_REQUEST=json.dumps(pp.get('request')), FIGURE_KIND=pp.get('plan', {}).get('kind', ''),
                                      PEOPLE_ASK=pp.get('asked', ''), PEOPLE_WHY=pp.get('why', ''), ROUND=rnd,
                                      BURST_N=MOTION_FRAMES, BURST_W=RX * MOTION_PERCENT // 100, BURST_H=RY * MOTION_PERCENT // 100, RES_X=RX, RES_Y=RY,
                                      SEEN_PX='%.1f' % (RX / SEEN))
                    for tag in STAGES:
                        text = ns['cut'](text, 'R' + tag.upper(), keep=note['stage'] == tag)
                    text = ns['cut'](text, 'RMOVES', keep=moves(note))
                    text = ns['cut'](text, 'RLENGTH', keep=new_n != was_n)
                    text = ns['cut'](text, 'RSAMELEN', keep=new_n == was_n)
                    text = ns['cut'](text, 'RLENGTHHELD', keep=new_n != was_n and 'camera' in held)
                    text = ns['cut'](text, 'RPEOPLE', keep=pp.get('state') == 'on')
                    text = ns['cut'](text, 'RNOPEOPLE', keep=pp.get('state') == 'refused')
                    text = ns['cut'](text, 'RROUND', keep=rnd > 1)
                    text = ns['cut'](text, 'RWAY', keep=note['candidates'] > 1)
                    text = ns['cut'](text, 'RCLOSE', keep=bool(looks.get(sid)))
                    text += self.kit_note(s, note)
                    d_ = ns['session'](name, ns['scene']() + text, 'revise %s %s' % (sid, letter),
                                       files=self.with_guide(self.files_for(name, ns['lock_files'](sid, []))) + [(p, 'out/' + p.name) for p in ns['shot_files'](folders[sid], sid)]
                                       + [(page, 'NOTE.md')] + proofs)
                    ns['prod'](name, d_, minutes)
                    names.append((sid, name))
            # 4. lock each revision on publication, keep the order of the candidates for the vote
            import flow
            authors = {}
            for sid, name in names:
                cand = dict(name=name, **({'round': now[sid][0]} if 'rounds' in res['revise'][sid] else {}))
                res['revise'][sid]['candidates'].append(cand)
                authors[name] = sid, cand

            def handed_in(name):
                sid, cand = authors[name]
                mods = ns['shot_modules'](name, sid)
                before = {p.name: p.read_bytes() for p in ns['shot_files'](folders[sid], sid)}
                if ns['author'](name, sid) and mods and (set(before) != {p.name for p in mods} or any(before[p.name] != p.read_bytes() for p in mods)):
                    ns['lock'](name, sid, mods, by[sid]['size'])
                    cand['modules'] = sorted(p.name for p in mods)
                else:
                    cand['result'] = 'no change delivered'

            recs.update(flow.receive(ns, list(authors), handed_in))
            locks = [(sid, name, c) for name, (sid, c) in authors.items() if 'modules' in c]
            ns['wait'](['lock_' + name for _, name, _ in locks])
            if ns.get('COMPOSE'):
                ns['COMPOSE'].locks([(sid, name, self.base_name(sid)) for sid, name, _ in locks])
            # 5. the gates of a fix, and what the delivered version protects
            cmp_, post, later, left = {}, {}, [] if ns['second_wave']() else None, []
            for sid, name, cand in locks:
                post[name] = ns['locked'](name, sid)
                pre, note = base[sid], now[sid][1]
                if not post[name]['valid']:
                    cand['result'] = 'rejected: ' + post[name].get('why', '?')
                    continue
                added = ns['new_failures'](pre['check'], post[name]['check'])
                freed = [r for r in added if released(r, note) or lessnote.released(r, note, post[name]['check'])]
                if freed:                           # rules of the delivered shot's contract that this note's own hints release
                    cand['freed'], added = freed, [r for r in added if r not in freed]
                if added:
                    cand['result'] = 'rejected: newly failed rules %s' % added
                    continue
                n0 = ((pre['check'] or {}).get('visible') or {}).get('pieces_ge_64px') or 0
                n1 = ((post[name]['check'] or {}).get('visible') or {}).get('pieces_ge_64px') or 0
                n0, n1 = lessnote.pieces(cand, n0, n1, pre['check'], post[name]['check'], note)
                if n0 and n1 < cfg['fix_keep'] * n0:
                    cand['result'] = 'rejected: fewer things in the frame (%d visible pieces, delivered %d)' % (n1, n0)
                    continue
                moved = changed(pre['check'], post[name]['check'], self.holds(by[sid], rec['shots'][sid], note)[0],
                                resized=self._len.get(name, by[sid]['frames']) != int(rec['shots'][sid]['frames']))
                if moved:
                    cand['result'] = 'rejected: it changed what is protected and the note does not unlock (%s)' % ', '.join(moved)
                    continue
                if self._len.get(name) and self._len[name] != int(rec['shots'][sid]['frames']):
                    cand['frames'] = self._len[name]  # made at another length than the delivered shot
                left.append((sid, name, cand))
            # where the note asked for people: the kit's own check of the saved shot, one more gate (a CPU task per revision)
            asked = [(sid, name, cand) for sid, name, cand in left if (ppl.get((sid, now[sid][0])) or {}).get('state') == 'on']
            if asked:
                ns['wait']([self.people_task(name, sid, post[name]) for sid, name, _c in asked])
            voting = []
            for sid, name, cand in left:
                if any(name == x[1] for x in asked):
                    why = self.people_gate(name, sid, post[name], cand, ppl[(sid, now[sid][0])])
                    if why:
                        cand['result'] = 'rejected: ' + why
                        continue
                voting.append((sid, name, cand))
            # What the judges are shown. Stills: the three frames and the strip, and one more frame where the versions
            # differ most between them. Movement (a note of the stage `motion`, or one that unlocks the camera): a
            # burst of consecutive frames of both versions, as a view of its own with its measured numbers.
            if ns.get('TIME'):
                ns['TIME'].ready([(sid, e) for sid, name, _ in voting for e in (base[sid], post[name])])
            bursts = self.motion_views(voting, base, post, by, now)
            for sid, name, cand in voting:
                note, seat = now[sid][1], self.seat(now[sid][0], name[-1])
                keys, cand['differs'] = self.stills(base[sid], post[name], by[sid]['frames'])
                cmp_[name] = ns['compare'](seat, sid, base[sid], post[name], keys, 'REVISEJ.md', 'revisej_schema.json',
                                           later=later, hold=ns['second_family'], NOTE=self.judge_note(note))
                cand['views'] = list(keys)
                if moves(note) and name in bursts:
                    b0, b1 = bursts[name]
                    cmp_[name] = cmp_[name] + ns['compare'](seat, sid, dict(base[sid], **b0), dict(post[name], **b1), ['motion'], 'REVISEJ.md',
                                                            'revisej_schema.json', later=later, hold=ns['second_family'], NOTE=self.judge_note(note))
                    cand['views'].append('motion')
                    cand['motion'] = dict(tasks=['mv_' + self.base_name(sid), 'mv_' + name], delivered=motion_numbers(b0['motion']),
                                          revision=motion_numbers(b1['motion']),
                                          whole=dict(delivered=whole_line(b0['motion']), revision=whole_line(b1['motion'])))
                    res['revise'][sid]['delivered']['motion'] = motion_numbers(b0['motion'])
                elif moves(note):
                    cand['motion'] = dict(shown=False, why='a burst could not be made (see s/mv_%s/work/out/burst.log, s/mv_%s/work/out/burst.log): '
                                          'the movement was judged on the stills alone' % (self.base_name(sid), name))
            kept_back = {x[0] for x in later or []}
            got = ns['judged']([x[:5] for v in cmp_.values() for x in v if x[0] not in kept_back], minutes=cfg['judge_min'])

            if ns.get('TIME'):
                # A note can request a change of timing. Report the reading against the earlier plan.
                ns['TIME'].settle()
                for sid, name, _ in voting:
                    ns['TIME'].records(res['shots'][sid], [base[sid], post[name]])
            voted = {sid: [name for s_, name, _c in locks if s_ == sid and name in cmp_] for sid in now}

            def choice(g, sid):
                """The revision of this shot that passes the keep rule best with these answers, or None."""
                rows = []
                for name in voted[sid]:
                    a, f = self.counts(cmp_[name], g)
                    if verdict(a, f, ns['empty'])[0]:
                        rows.append((name, a, f))
                return best(rows)
            spared = {}
            if later:                                # the second family: asked only where an answer of theirs can change the choice
                spared = ns['rest_of'](got, later, [(sid, [([x for x in cmp_[name] if x[0] in kept_back], ('asked', 'fits')) for name in names_],
                                                      lambda g, sid=sid: choice(g, sid)) for sid, names_ in voted.items() if names_])
            # 6. the keep rule, the close look at what is kept, the delivered finish again
            passing = {}
            for sid, name, cand in locks:
                if name not in cmp_:
                    continue
                a, f = self.counts(cmp_[name], got)
                ok, said = verdict(a, f, ns['empty'])
                cand['coverage'] = observations(cmp_[name], got, kept_back if sid in spared else ())
                cand.update(votes=dict(asked=dict(delivered=a[0], revision=a[1], tie=a[2]), fits=dict(delivered=f[0], revision=f[1], tie=f[2]),
                                       **({'identical': a.same} if a.same else {}), **ns['silent'](got, cmp_[name])),
                            reasons=[ns['said'](got.get(x[0])) for x in cmp_[name]], result=said, passes=ok, proof=post[name].get('proof'))
                ns['tell_silent']('the revision ' + name, cand['votes'])
                cand['asked_by_view'] = {}
                for key in cand.get('views') or []:   # where the answer came from: the votes on "does what the note asks", view by view
                    v = self.counts([x for x in cmp_[name] if x[6] == key], got)[0]
                    cand['asked_by_view'][key] = dict(delivered=v[0], revision=v[1], tie=v[2])
                against[name] = self.against(cmp_[name], got)
                if ok:
                    passing.setdefault(sid, []).append((name, a, f))
            # The close look at the revision that would be kept, beside the one at the delivered version. It is a report
            # (config revise_close "gate": a revision in which every family rejects an element that was not rejected in
            # the delivered version is not kept, and the next one that passes is looked at).
            gate = cfg.get('revise_close') == 'gate'
            pending, keepers = {sid: list(rows) for sid, rows in passing.items()}, {}
            while pending:
                tries = {sid: best(rows) for sid, rows in pending.items()}
                self.look_at([(self.shot_view(by[sid], now[sid][1]), post[name]['dir']) for sid, name in tries.items()])
                for sid, name in tries.items():
                    close = self.close_levels(base[sid], post[name])
                    if gate and close and close.get('worse'):
                        self.cand(res['revise'][sid], name).update(close=close, result='passes the keep rule; not kept: the close look rejects in it what '
                                                                   'it did not reject in the delivered version (%s)' % ', '.join(close['worse']))
                        pending[sid] = [x for x in pending[sid] if x[0] != name]
                        if not pending[sid]:
                            pending.pop(sid)
                            ns['aside'](ns['pilots'].choose, self.run, sid, self.base_name(sid))      # the delivered version is the shot's again
                    else:
                        keepers[sid] = (name, close)
                        pending.pop(sid)
            for sid, (rnd, note) in now.items():
                r, s = res['revise'][sid], by[sid]
                entry = entries.get((sid, rnd))
                if entry is not None:
                    entry['candidates'] = [name for s_, name in names if s_ == sid]
                if sid in spared:
                    (r if rnd == 1 else entry)['spared'] = spared[sid]
                keep, close = keepers.get(sid) or (None, None)
                for name, _a, _f in passing.get(sid) or []:
                    if name != keep and self.cand(r, name).get('result') == 'passes the keep rule':
                        self.cand(r, name)['result'] = 'passes the keep rule; another candidate is kept'
                if keep is None:
                    r.update(state=DELIVERED, why=self.why_not(r))
                    if entry is not None:
                        entry.update(kept=None, why=self.why_not(dict(candidates=[c for c in r['candidates'] if c['name'] in entry['candidates']])))
                    continue
                self.cand(r, keep).update(result='kept', **({'close': close} if close else {}))
                e, f = rec['shots'][sid], res['shots'][sid]
                chk = post[keep]['check'] or {}
                f.update(version=keep, adopted=False, revised=True, blend=post[keep]['blend'], dir=post[keep]['dir'], proof=post[keep]['proof'],
                         timing=chk.get('timing'), look=None, look_spec=None, delivered=e['version'])
                d0, d1 = (base[sid]['check'] or {}).get('dof') or {}, chk.get('dof') or {}
                if (d0.get('use'), d0.get('fstop')) != (d1.get('use'), d1.get('fstop')):
                    f['protect'] = sorted(set(list(f.get('protect') or []) + ['aperture']))   # the revision set the depth of field: the finish leaves it alone
                if self.cand(r, keep).get('freed'):
                    f['freed'] = list(self.cand(r, keep)['freed'])   # the rules this note released: the farm's recheck releases the same ones
                r.update(state=REVISED, why='the revision does what the note asks and does not fit the film less', version=keep)
                if self._len.get(keep) and self._len[keep] != int(e['frames']):
                    f['frames'] = r['frames'] = self._len[keep]      # the shot has this length now: the farm renders it, the contract of the run will say it
                if entry is not None:
                    entry.update(kept=keep, why=r['why'])
                if e.get('look') and isinstance(e.get('look_spec'), dict):               # the delivered finish, again, without a vote
                    spec = self.finish_spec(s, dict(f, look_spec=e['look_spec']))
                    b = Path(f['blend'])
                    cmd = ("cd ~/work && mkdir -p out && blender -b --disable-autoexec src/%s -t 8 --python-exit-code 1 -P ~/kit/lookpass.py -- %s out/%s %s %d %d "
                           "> out/log.txt 2>&1" % (b.name, shlex.quote(json.dumps(spec)), b.name, sid, RX, RY))
                    task = self.finish_name(sid, e['look'])
                    if task in tasked:               # a revision of an earlier round had this finish and could not carry it
                        task += '_r%d' % rnd
                    tasked.add(task)
                    ns['code_task'](task, [], cmd, minutes=max(10.0, (cfg['budget'][s['size']] + 420) / 60.0), excl=True, ro=['%s:src' % b.parent],
                                    kit=ns['KITX'] if cfg.get('kit') else None)
                    finish[sid] = (task, spec, keep, rnd)

        def settle():
            """Wait for the finish of every kept revision and take it. Returns the shots whose revision could not
            carry the finish: the delivered version stands for them."""
            ns['wait']([x[0] for x in finish.values()])
            failed = []
            for sid, (task, spec, keep, rnd) in finish.items():
                r, f, e = res['revise'][sid], res['shots'][sid], rec['shots'][sid]
                source = Path(f['blend'])
                rep = ns['evidence'].admit(S / task, lambda out: ns['evidence'].finish(out, source, spec, RX, RY))
                if rep and ns.get('COMPOSE') and not ns['COMPOSE'].revision_finish(sid, task, f):
                    rep = None
                r['finish'] = dict(look=e['look'], task=task, ok=bool(rep))
                if not rep:
                    # a revision that cannot carry the finish of the delivered shot would stand out beside its neighbours
                    self.cand(r, keep)['result'] = 'passes the keep rule; not kept: the delivered finish (%s) could not be applied to it, see s/%s' % (e['look'], task)
                    r.update(state=DELIVERED, why='the delivered finish (%s) could not be applied to the revision: the delivered version stands' % e['look'],
                             version=e['version'], frames=int(e['frames']))
                    f.clear()
                    f.update(version=e['version'], adopted=True, revised=False, fixed=False, look=e.get('look'), look_spec=e.get('look_spec'),
                             timing=e.get('timing'), blend=base[sid]['blend'], dir=base[sid]['dir'], **({'protect': list(e['protect'])} if e.get('protect') else {}))
                    if (sid, rnd) in entries:
                        entries[(sid, rnd)].update(kept=None, why=self.cand(r, keep)['result'])
                    failed.append(sid)
                    continue
                out = S / task / 'work' / 'out'
                f.update(blend=str(out / source.name), look=e['look'], look_spec=e['look_spec'], finish_task=task, finish_proof=ns['proof_id'](out))
                tm = dict(f.get('timing') or {})         # the farm plans with the time of the frame as it now renders
                new = float(rep.get('mid_frame_s') or 0)
                if new > float(tm.get('est_frame_s') or 0):
                    tm.update(est_frame_s=new, before_finish=tm.get('est_frame_s'))
                    f['timing'] = tm
            finish.clear()
            return failed

        def following(sids):
            """The next round of these shots, for those whose note has a part left and that have a round to spend."""
            return [(sid, last[sid] + 1, notes[sid]['fallbacks'][last[sid] - 1]) for sid in sids
                    if last[sid] < limit and len(notes[sid]['fallbacks']) >= last[sid]]

        # The rounds. A shot without a kept revision whose note has a fallback part goes on at once, beside the finish of
        # what the other shots keep. Only when no shot goes on is that finish waited for; a revision that cannot carry it
        # is not kept either, and its shot may then go on too. With one round (the default) this is one pass, as it was.
        batch = [(sid, 1, notes[sid]) for sid in todo]
        while True:
            wave(batch)
            last.update({sid: rnd for sid, rnd, _n in batch})
            batch = following([sid for sid, _r, _n in batch if not res['shots'][sid].get('revised')])
            if not batch:
                batch = following(settle())
            if not batch:
                break
        for sid in notes:                            # the pictures of a before/after pair, and the record of each shot
            r, f = res['revise'][sid], res['shots'][sid]
            if any(s_ == sid and v.get('state') == 'on' for (s_, _n), v in ppl.items()):
                self.people_record(sid, r, f, ppl)
            if 'rounds' in r:                        # how far the fallback parts of the note were needed
                parts, tried = len(notes[sid]['fallbacks']), max(0, last.get(sid, 1) - 1)
                why = (None if tried == parts else 'the note asks for no session' if sid not in last
                       else 'a revision of round %d is kept' % last[sid] if f.get('revised') else '`revise_rounds` is %d' % limit)
                r['fallbacks'] = dict(parts=parts, tried=tried, **({'not_tried': why} if why else {}))
            check = lambda d: dict(mid=str(Path(d) / 'check' / 'mid_small.jpg'), strip=str(Path(d) / 'check' / 'strip.png'))
            r['pair'] = dict(before=check(base[sid]['dir']), **({'after': check(f['dir'])} if f.get('revised') else {}))
            asked = [x['frames'] for x in [notes[sid]] + list(notes[sid].get('fallbacks') or []) if x.get('frames')]
            if asked:                                # the note asked for another length: what was asked, what the shot has now and why
                was_n, now_n = int(rec['shots'][sid]['frames']), int(f.get('frames') or rec['shots'][sid]['frames'])
                r['length'] = dict(delivered=was_n, asked=asked[0] if len(asked) == 1 else asked, now=now_n)
                if now_n == was_n:
                    r['length']['why'] = 'no version of another length is kept: the delivered length stands'
            if f.get('revised'):
                ns['aside'](ns['daily'], '6-revise-' + sid, Path(f['dir']) / 'check')
            log('shot', sid, r['state'] + ':', r.get('why'), [(c['name'], c.get('result'), c.get('votes')) for c in r.get('candidates') or []])
            ns['farm_event']('revise', shot=sid, state=r['state'], version=f['version'], why=r.get('why'), candidates=len(r.get('candidates') or []),
                             votes={c['name']: c.get('votes') for c in r.get('candidates') or [] if c.get('votes')},
                             **({'rounds': last[sid]} if last.get(sid, 1) > 1 else {}))
        n = sum(1 for f in res['shots'].values() if f.get('revised'))
        log('%d of %d shots have a note; %d revised, %d kept as delivered' % (len(notes), len(shots), n, len(shots) - n))
        kept = [dict(s, frames=res['shots'][s['id']].get('frames') or s['frames']) for s in shots]
        ns['take'].finish_reels(kept, res, cfg, ns['code_task'], ns['wait'], ns['Refused'])
        res['sessions'] = recs
        return res

    def counts(self, seats, got):
        rows = [(got.get(x[0]), x[5]) for x in seats]
        return self.ns['count'](rows, 'asked'), self.ns['count'](rows, 'fits')

    def cand(self, r, name):
        return next(c for c in r['candidates'] if c['name'] == name)

    def why_not(self, r):
        rows = r.get('candidates') or []
        if not rows:
            return 'no revision was made'
        return 'no revision is kept: ' + '; '.join('%s %s' % (c['name'], c.get('result') or 'no result') for c in rows)

    def judge_note(self, note):
        """The note as the judges read it: every word its author got. What must not happen stands at the end of a note
        as often as at its beginning, and a judge who does not see it cannot hold a revision to it."""
        return ' '.join(note['text'].split())

    def with_guide(self, files):
        """The files of a revise session with the texts of this film (its guide, its beats) in the place of those the
        delivered set carries: the author reads the guide the lanes and the judges of the film read. The modules
        stay the delivered ones, which the set is built with. A scene of no film: the files as they are."""
        now = {rel: p for p, rel in self.ns['shared_files']() if Path(p).suffix == '.md'}
        return [(now.pop(rel, p), rel) for p, rel in files] + [(p, rel) for rel, p in now.items()]

    def kit_note(self, shot, note):
        """The kit note of the kinds the note's `risk` names, where the contract does not tag them itself ('' else)."""
        try:
            view = self.shot_view(shot, note)
            if view is shot:
                return ''
            more = dict(view, targets=[t for t in view['targets'] if t not in (shot.get('targets') or [])])
            import kits
            return kits.note('REVISE.md', self.ns['KITX'], dict(shots=[more]), dict(SID=shot['id']), self.cfg)
        except Exception:
            return ''

    def look_at(self, shots):
        """The close look that exists (pilots.close_look), at these locked versions: [(shot, lock folder)], one per
        shot. Advisory: it waits no longer than the pilot's own bound, and nothing that goes wrong in it stops a scene."""
        ns = self.ns
        if shots:
            ns['aside'](ns['pilots'].close_look, self.run, shots, ns['read_json'](Path(ns['HAND']) / 'regions.json') or [], self.cfg,
                        task=ns['code_task'], log=ns['log'])

    def close_levels(self, before, after):
        """What the close look found in a revision beside what it found in the delivered version: per element the
        level (none, advise, address), and `worse`, the elements every family rejects in the revision and did not
        in the delivered version. None when there was nothing to look at."""
        try:
            looks = self.ns['pilots'].load(self.run)['looks']
            tag = lambda e: Path(e['dir']).parents[1].name[5:]
            level = lambda e: {k: v.get('level') for k, v in ((looks.get(tag(e)) or {}).get('close') or {}).items()}
            was, now = level(before), level(after)
            if not now:
                return None
            return dict(delivered=was, revision=now, worse=sorted(k for k, v in now.items() if v == 'address' and was.get(k) != 'address'))
        except Exception as e:
            self.log('the close look at a revision could not be read:', repr(e)[:200])
            return None

    # ------------------------------------------------------------ the farm of a continued scene
    def farm_inputs(self, shots, fx):
        """{shot id: the digest the frames of its group carry}. The delivered frames of a shot that stands are
        vouched for by the adoption record; a revision is rechecked as an elected and fixed version is."""
        ns, rec = self.ns, self.record()
        S, RX, RY = Path(ns['S']), ns['RX'], ns['RY']
        hashes = {}
        for shot in shots:
            sid = shot['id']
            f, e = fx['shots'].get(sid) or {}, rec['shots'].get(sid)
            if not e or not f:
                raise self.refuse('shot %s is not in the adoption record or has no version' % sid)
            if not f.get('revised'):
                if f.get('version') != e['version']:
                    raise self.refuse('changed delivered version for ' + sid)
                hashes[sid] = e.get('blend_sha256')
                continue
            self._len.setdefault(f['version'], int(f.get('frames') or e['frames']))
            self._len.setdefault(self.base_name(sid), int(e['frames']))
            final = ns['locked'](f['version'], sid)
            if not final['valid'] or f.get('dir') != final['dir'] or final['proof'] != f.get('proof'):
                raise self.refuse('lost or changed lock of the revision of ' + sid)
            folder = adopt.modules(self.run, sid, rec)
            before = ns['locked'](self.base_name(sid), sid, source=folder) if folder is not None else dict(valid=False)
            if not before['valid'] or [x for x in ns['new_failures'](before['check'], final['check']) if x not in (f.get('freed') or [])]:
                raise self.refuse('changed revision evidence for ' + sid)
            source = Path(final['blend'])
            approved, report = source, final['check']
            if f.get('look'):
                d = S / str(f.get('finish_task'))
                spec = self.finish_spec(shot, f)
                report = ns['evidence'].admit(d, lambda out: ns['evidence'].finish(out, source, spec, RX, RY))
                approved = d / 'work/out' / source.name
                if report and f.get('finish_proof') != ns['proof_id'](approved.parent):
                    raise self.refuse('changed finish evidence for ' + sid)
            if not report or f.get('blend') != str(approved):
                raise self.refuse('unverified farm file for ' + sid)
            hashes[sid] = report['blend_sha256']
        return hashes

    def group(self, shot, f, sha):
        """The group of a shot whose delivered frames stand: every frame is there, nothing of it is in the queue."""
        e = self.record()['shots'][shot['id']]
        return dict(sid=shot['id'], blend=f.get('blend'), expect_s=0.0, frames=shot['frames'], length=shot['frames'], pick=None, version=f['version'],
                    sha256=sha, adopted=dict(frames_sha256=e['frames_sha256'], source=self.record()['from']))

    def handle(self, sid):
        return self.record()['shots'][sid].get('handle', 0)

    def check_plan(self, groups, fx):
        rec = self.record()
        for g in groups:
            f, e = fx['shots'][g['sid']], rec['shots'][g['sid']]
            want = None if f.get('revised') else dict(frames_sha256=e['frames_sha256'], source=rec['from'])
            if g.get('adopted') != want or (want and (g.get('pick') or g['frames'] != e['frames'] or g.get('handle', 0) != self.handle(g['sid']))):
                raise self.refuse('farm plan changed: shot %s' % g['sid'])

    def make_room(self, groups):
        """Before the farm of a continued scene opens. The delivered frames of every shot must be in the run: after
        a redo that moved the farm away they are copied again from the delivered scene. Then the delivered frames
        of the shots whose revision is rendered leave farm/out for farm/delivered, picture and receipt, so that the
        farm's own frames take their numbers. Nothing is deleted; done twice, the second time moves nothing."""
        ns = self.ns
        out, away = Path(ns['FARM']) / 'out', Path(ns['FARM']) / 'delivered'
        rec = self.record()
        have = set(os.listdir(out)) | (set(os.listdir(away)) if away.is_dir() else set())
        if any('%04d.json' % fid not in have for g in rec['shots'].values() for fid in adopt.frame_ids(g['gi'], g['frames'], g.get('handle', 0))):
            self.log('delivered frames are missing in the run (the farm was moved away): they are copied again')
            try:
                self._rec = adopt.seed(self.run, cfg=self.cfg, kit=ns['KITX'], log=lambda *a: ns['log'](*a))
            except adopt.Problem as e:
                raise self.refuse('the delivered frames cannot be copied again: %s' % e)
            self.apply_lengths(self._fx)             # the seed wrote the delivered contract and sound again
        moved = {}
        for gi, g in enumerate(groups):
            h = self.handle(g['sid'])
            if g.get('adopted'):
                if h != g.get('handle', 0):
                    raise self.refuse('the new lengths would take spare frames from ' + g['sid'])
                continue
            # Both ends leave with the body, even if the new version is shorter.
            for fid in adopt.frame_ids(gi, rec['shots'][g['sid']]['frames'], h):
                receipt = out / ('%04d.json' % fid)
                was = ns['read_json'](receipt, None) if receipt.exists() else None
                if not isinstance(was, dict) or not was.get('adopted_from'):
                    continue                         # no delivered frame under this number (moved before, or the farm's own)
                away.mkdir(exist_ok=True)
                if (out / ('%04d.png' % fid)).exists():
                    os.replace(out / ('%04d.png' % fid), away / ('%04d.png' % fid))
                os.replace(receipt, away / receipt.name)
                moved[g['sid']] = moved.get(g['sid'], 0) + 1
        if moved:
            self.log('delivered frames set aside in farm/delivered for the revisions that are rendered:', moved)
        return moved

    # ------------------------------------------------------------ the record
    def write_record(self, fx, plan=None):
        """RUN/revise.json, from the stage's result; after the farm also what was rendered and the pair of frames."""
        ns = self.ns
        try:
            rec = self.record()
            out = dict(source=rec['from'], at=round(time.time(), 1), stage='6-farm' if plan else '5-revise', shots={})
            groups = {g['sid']: (gi, g) for gi, g in enumerate((plan or {}).get('groups') or [])}
            farm = Path(ns['FARM'])
            for sid, r in (fx.get('revise') or {}).items():
                e = dict(r)
                if plan and sid in groups:
                    gi, g = groups[sid]
                    mid = (gi + 1) * 1000 + (1 + int(g.get('length') or g['frames'])) // 2
                    old = (gi + 1) * 1000 + (1 + int((rec['shots'].get(sid) or {}).get('frames') or g.get('length') or g['frames'])) // 2      # the middle of the delivered shot
                    e['rendered'] = 0 if g.get('adopted') else int(g['frames'])
                    if not g.get('adopted'):
                        e.setdefault('pair', {})['frames'] = dict(before=str(farm / 'delivered' / ('%04d.png' % old)), after=str(farm / 'out' / ('%04d.png' % mid)))
                    else:
                        e.setdefault('pair', {})['frames'] = dict(before=str(farm / 'out' / ('%04d.png' % mid)))
                out['shots'][sid] = e
            out['revised'] = sorted(sid for sid, e in out['shots'].items() if e.get('state') == REVISED)
            ns['write_json'](self.run / 'revise.json', out)
        except Exception as e:                      # a record is not worth a scene
            self.log('revise.json not written:', repr(e)[:300])
