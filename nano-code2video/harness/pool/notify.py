#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Notes to the owner about a pool, posted with the owner's own notes tool (site file: `tools.notes`; a program that takes
the text as its one argument and prints `ok`. Without one, nothing is posted).

    python3 pool/notify.py POOL [--every 60] [--quiet 600] [--skip REGEX] [--state FILE] [--dry]

`supply.py POOL auto` runs the same notifier inside its own process (one process fewer on the login node), so this
program is only needed for a pool whose supply is not running. Two notifiers never post twice: the one that holds
POOL/notify.lock posts, the other stays silent and takes over when the first is gone; both keep one state file.

It reads small files only. Posted at once:
  - a hold on a kind of session opened or lifted (hold.py): which account, why, how it was found, what happens now;
  - a run that stopped to wait for a person (RUN/blocked.json: stage or state, reason, at or since, resume: one
    way or a list of ways), and its going on;
  - every new line of POOL/alarm.log (lines that say the same thing from many nodes are one line with a count);
  - a failed run, a finished film.
Posted together, at most one note every --quiet seconds: finished stages, a farm past half of its frames.
The first start posts one line with the state as it is and is silent about the past.
State: POOL/notify_state.json. Stop it with POOL/notify.stop. POOL/notify_names.json (optional): {"run": "name to show"}.
--dry prints the notes instead of posting them."""
import fcntl
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import hold  # noqa: E402
import idle  # noqa: E402
import siteconf  # noqa: E402

SAY = siteconf.site().notes       # '' when this site has no notes tool
STAGES = {'0-ref': '资料调研', '0-music': '配乐节拍', '1-lead': '立项与分镜', '1-solo': '单人制作', '1-show': '总导演分场',
          '2-build': '搭景', '2-scenes': '各场制作', '3-look': '灯光与摄影', '3-edit': '剪辑', '3-cut': '成片合成',
          '4-shots': '镜头候选与评选', '5-fix': '修片', '5b-look': '成片观感', '0-adopt': '接续已交付场景', '5-revise': '按意见修改', '6-farm': '农场渲染', '6b-qc': '画面质检', '7-film': '成片编码',
          '1-render': '对照渲染', '2-vote': '盲评', '1-blends': '变体文件', '2-farm': '变体渲染', '3-arms': '整理'}
URGENT = ('3-cut', '7-film')
KIND = {'codex': 'Codex', 'claude': 'Fable（Claude）'}
AT_ONCE = ('failed', 'alarm', 'hold', 'blocked')


from fileio import read_json_io as read


def alarm_groups(text, followed=()):
    """New lines of the alarm log -> [(line without date and node, count)], in order of first appearance. Lines that
    differ only in their numbers and their node are one group. Left out, because they are told from their own files
    with more to say: the lines of a hold, and the line of a run that stopped to wait (RUN BLOCKED ...) when the
    run is one of `followed`."""
    groups, order = {}, []
    for line in text.split('\n'):
        line = ' '.join(line.split())
        if not line or ' HOLD ' in line:
            continue
        m = re.match(r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d (\S+) (.*)$', line)
        if m and m.group(2).startswith('BLOCKED ') and m.group(1) in followed:
            continue
        body = m.group(2) if m else line
        key = re.sub(r'\d+', '#', body)
        if key not in groups:
            groups[key] = [body, 0]
            order.append(key)
        groups[key][1] += 1
    return [tuple(groups[k]) for k in order]


class Notifier:
    def __init__(self, pool, quiet=600, skip='', state=None, dry=False, out=None, say=None):
        self.pool = Path(pool).resolve()
        self.quiet, self.dry, self.out = quiet, dry, out or (lambda *a: print(*a, flush=True))
        self.skip = re.compile(skip) if skip else None
        self.file = Path(state) if state else self.pool / 'notify_state.json'
        self.post = say                              # a stand-in for tests: say(text) -> True when posted
        self.lock = None
        self.first = None

    # ---- one poster at a time
    def owner(self):
        if self.lock is not None:
            return True
        try:
            f = open(self.pool / 'notify.lock', 'a')
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.lock = f
            return True
        except OSError:
            return False

    def close(self):
        if self.lock is not None:
            try:
                self.lock.close()
            except OSError:
                pass
            self.lock = None

    def say(self, text):
        if self.post is not None:
            return bool(self.post(text))
        if self.dry:
            self.out('--- note\n' + text)
            return True
        if not SAY:
            return False
        try:
            p = subprocess.run([sys.executable, str(SAY), text], capture_output=True, text=True, timeout=40)
            return p.returncode == 0 and p.stdout.strip() == 'ok'
        except Exception:
            return False

    # ---- what can be seen
    def runs(self):
        try:
            return [Path(x) for x in dict.fromkeys((self.pool / 'runs.txt').read_text().split()) if x]
        except OSError:
            return []

    def look(self, run):
        """What can be seen of one run without opening anything large."""
        st = {}
        try:
            for e in os.scandir(run / 'stage'):
                if e.name.endswith('.json') and not e.name.startswith('.'):
                    st[e.name[:-5]] = round(e.stat().st_mtime)
        except OSError:
            pass
        out = dict(stages=st, failed=(run / 'failed.flag').exists(), done=(run / 'stop.flag').exists(), farm=None, blocked=None)
        if not out['failed'] and not out['done']:
            b = read(run / 'blocked.json')
            if isinstance(b, dict):
                out['blocked'] = b
        if '6-farm' not in st and ('5-fix' in st or '5-revise' in st) and not out['done']:
            plan = read(run / 'farm' / 'plan.json')
            if isinstance(plan, dict) and plan.get('groups'):
                try:
                    n = sum(1 for e in os.scandir(run / 'farm' / 'out') if e.name.endswith('.png') and not e.name.startswith('.'))
                    out['farm'] = [n, sum(int(g.get('frames') or 0) for g in plan['groups'])]
                except OSError:
                    pass
        return out

    def minutes(self, run, stage):
        x = read(run / 'stage' / (stage + '.json'), {})
        try:
            return round((float(x['_end']) - float(x['_start'])) / 60)
        except (KeyError, TypeError, ValueError):
            return None

    def total_minutes(self, run):
        try:
            return round(((run / 'stop.flag').stat().st_mtime - float(read(run / 'T0'))) / 60)
        except (OSError, TypeError, ValueError):
            return None

    def compose(self, events, names):
        """events: [(kind, run name, text, minutes)] -> one note. Runs with the same event share a line."""
        groups, order = {}, []
        for kind, run, text, mins in events:
            if kind in AT_ONCE:                              # its own line, the run first
                text = '%s %s' % (names.get(run, run), ' '.join(str(text).split()))
                if text not in groups:
                    groups[text] = None
                    order.append(text)
                continue
            if text not in groups:
                groups[text] = []
                order.append(text)
            groups[text].append('%s%s' % (names.get(run, run), '（%d 分）' % mins if mins is not None else ''))
        lines = [t if groups[t] is None else '%s：%s' % (t, '、'.join(groups[t])) for t in order]
        if len(lines) > 14:
            lines = lines[:13] + ['……另有 %d 条' % (len(lines) - 13)]
        return '镜头群 %s %s\n' % (self.pool.name, time.strftime('%H:%M')) + '\n'.join('• ' + x for x in lines)

    def hold_text(self, kind, h):
        why = ' '.join(str(h.get('why') or '?').split())[:220]
        if hold.by_hand(h):
            return ('暂停（手动）：%s 会话已被人工暂停。原因：%s。该类会话全部等待、计时停表、不记失败；没活干的 GPU 节点会自行归还；'
                    '不会自动恢复（探测与登录续期都不会解除），需要手动解除：python3 node/hold.py %s close %s' % (KIND.get(kind, kind), why, self.pool, kind))
        if h.get('auto') == 'login':
            return ('暂停（自动）：%s 登录即将到期。%s。登录还够用的短会话照常进行，其余会话等待、计时停表；登录续期后自动恢复，不需要操作。'
                    % (KIND.get(kind, kind), why))
        how = '连续多个会话一步没做就结束，已立即探测账号' if h.get('auto') == 'streak' else '账号明确拒绝工作'
        return ('暂停（自动）：%s 账号不工作（%s）。原因：%s。该类会话全部等待、计时停表、不记失败；没活干的 GPU 节点会自行归还；'
                '每隔几分钟探测一次，账号恢复后自动继续。手动解除：python3 node/hold.py %s close %s' % (KIND.get(kind, kind), how, why, self.pool, kind))

    # ---- one round
    def tick(self, now=None):
        """Look once and post what is due. False when there is nothing left to follow (every run has ended)."""
        now = now or time.time()
        if not self.owner():
            return True                                  # another notifier posts for this pool
        pool = self.pool
        names = read(pool / 'notify_names.json', {}) or {}
        state = read(self.file)
        first = not isinstance(state, dict)
        if first:
            state = dict(runs={}, alarm=0, last=0.0, pending=[])
        state.setdefault('holds', {})
        pend = state['pending']
        urgent, alive = bool(state.get('urgent')), 0     # (a note that had to go at once and could not be posted is tried again at once)
        for run in self.runs():
            cur, old = self.look(run), state['runs'].get(run.name)
            if not (cur['done'] or cur['failed']):
                alive += 1
            if old is None:
                old = dict(stages=[], failed=False, done=False, half=False, blocked=None)
                if first:                                   # the past is not reported
                    old = dict(stages=sorted(cur['stages']), failed=cur['failed'], done=cur['done'],
                               half=bool(cur['farm'] and cur['farm'][0] * 2 >= cur['farm'][1]), blocked=None)
                else:
                    pend.append(['new', run.name, '新任务开始', None])
            for s in sorted(set(cur['stages']) - set(old['stages']), key=lambda s: cur['stages'][s]):
                pend.append(['stage', run.name, STAGES.get(s, s) + '完成', self.minutes(run, s)])
                urgent = urgent or s in URGENT
            if cur['farm'] and not old['half'] and cur['farm'][0] * 2 >= cur['farm'][1]:
                pend.append(['farm', run.name, '农场渲染过半', None])
                old['half'] = True
            b, was = cur['blocked'], old.get('blocked')
            mark = None
            if b is not None:
                mark = str(b.get('at') or b.get('since') or b.get('stage') or b.get('state') or 'blocked')
                if mark != was:                             # it stopped to wait for a person
                    how = b.get('resume') or '处理原因后移走该 run 的 blocked.json（长片驱动加 --resume）'
                    if isinstance(how, (list, tuple)):      # several ways, the likeliest first
                        how = '；或者 '.join(str(x) for x in how[:2])
                    pend.append(['blocked', run.name, '停下等人：阶段 %s；原因：%s；恢复办法：%s。在处理之前不再为它申请节点。' % (
                        STAGES.get(b.get('stage'), b.get('stage') or b.get('state') or '?'), ' '.join(str(b.get('reason') or '?').split())[:240],
                        ' '.join(str(how).split())[:400]), None])
                    urgent = True
            elif was and not cur['failed'] and not cur['done']:
                pend.append(['blocked', run.name, '已恢复，继续制作', None])
                urgent = True
            if cur['failed'] and not old['failed']:
                why = ''
                try:
                    why = (run / 'failed.flag').read_text()[:160]
                except OSError:
                    pass
                pend.append(['failed', run.name, '失败：' + why, None])
                urgent = True
            elif cur['done'] and not old['done'] and not cur['failed']:
                held = ''
                try:                                   # a run stopped by hand says so in its flag: that is not a finished film
                    held = (run / 'stop.flag').read_text()[:200]
                except OSError:
                    pass
                if held.startswith('held'):
                    pend.append(['failed', run.name, '已暂停（可恢复）：' + ' '.join(held.split())[:120], None])
                    urgent = True
                else:
                    pend.append(['done', run.name, '全部完成', self.total_minutes(run)])
                    urgent = urgent or '_' not in run.name
            state['runs'][run.name] = dict(stages=sorted(cur['stages']), failed=cur['failed'], done=cur['done'], half=old['half'], blocked=mark)
        # ---- holds: from the hold files, not from the alarm lines
        open_now = {}
        for k in hold.KINDS:
            h = hold.active(pool, k, fresh=True)
            if h:
                open_now[k] = h
        for k, h in open_now.items():
            if str(h.get('start')) != str(state['holds'].get(k)):
                if not first:
                    pend.append(['hold', pool.name, self.hold_text(k, h), None])
                    urgent = True
                state['holds'][k] = h.get('start')
        for k in [k for k in state['holds'] if k not in open_now]:
            mins = (now - float(state['holds'].pop(k) or now)) / 60
            pend.append(['hold', pool.name, '暂停结束：%s 会话恢复（持续约 %.0f 分钟），等待的任务按剩余时间继续。' % (KIND.get(k, k), mins), None])
            urgent = True
        # ---- alarms: every new line
        try:
            size = (pool / 'alarm.log').stat().st_size
        except OSError:
            size = 0
        if size < state['alarm']:
            state['alarm'] = 0                              # the file was replaced
        if size > state['alarm']:
            if not first:
                try:
                    with open(pool / 'alarm.log', 'rb') as f:
                        f.seek(max(state['alarm'], size - 60000))
                        text = f.read(size - max(state['alarm'], size - 60000)).decode('utf-8', 'replace')
                except OSError:
                    text = ''
                groups = alarm_groups(text, {r.name for r in self.runs()})
                for body, n in groups[:6]:
                    pend.append(['alarm', pool.name, '告警：%s%s' % (body[:260], '（共 %d 条同类）' % n if n > 1 else ''), None])
                if len(groups) > 6:
                    pend.append(['alarm', pool.name, '告警：另有 %d 类，见 %s' % (len(groups) - 6, pool / 'alarm.log'), None])
                urgent = urgent or bool(groups)
            state['alarm'] = size
        if first:
            going = ['%s（已完成%s）' % (names.get(r.name, r.name), STAGES.get(sorted(self.look(r)['stages'])[-1], '?'))
                     for r in self.runs() if not idle.ended(r, blocked=False) and self.look(r)['stages']]
            text = '镜头群 %s 自动播报已开启：每个阶段结束发一行，最多每 %d 分钟一条；账号暂停、停下等人、失败、告警和成片立即发。\n进行中：%s' % (
                pool.name, self.quiet // 60, '；'.join(going) or '无')
            if open_now:
                text += '\n当前暂停：' + '；'.join('%s（%s）' % (KIND.get(k, k), ' '.join(str(h.get('why')).split())[:100]) for k, h in open_now.items())
            if self.say(text):
                state['last'] = now
        if self.skip:
            state['pending'] = pend = [e for e in pend if e[0] in AT_ONCE or not self.skip.search(e[1])]
            urgent = urgent and bool(pend)
        if pend and (urgent or now - state['last'] >= self.quiet):
            if self.say(self.compose(pend, names)):
                state['pending'], state['last'], urgent = [], now, False
        state['urgent'] = bool(urgent and state['pending'])
        tmp = self.file.with_suffix('.tmp')
        tmp.write_text(json.dumps(state))
        os.replace(tmp, self.file)
        return not (alive == 0 and not state['pending'] and state['runs'])


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)

    def arg(name, default):
        return type(default)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default
    pool = Path(sys.argv[1]).resolve()
    n = Notifier(pool, quiet=arg('--quiet', 600), skip=arg('--skip', ''), state=arg('--state', '') or None, dry='--dry' in sys.argv)
    every = arg('--every', 60)
    while not (pool / 'notify.stop').exists():
        if not n.tick():
            if n.lock is not None:
                n.say('镜头群 %s：所有任务都已结束，自动播报停止。' % pool.name)
            break
        if '--once' in sys.argv:
            break
        time.sleep(every)
    n.close()


if __name__ == '__main__':
    main()
