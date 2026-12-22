"""Standalone driver for six short films. Host Python needs only its standard library."""
import argparse
import concurrent.futures as futures
import hashlib
import json
import os
from pathlib import Path
from queue import Queue, Empty
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / 'reference'
OUT = Path(os.environ.get('FILMS_OUT', ROOT / 'out')).resolve()
BL = os.environ.get('BLENDER', 'blender')
TOOLS = ROOT / 'tools'

SCENES = ('show_watchmaker','ctl_team','show_fishmarket','booth','bhole','elev_a','elev_b')
FILMS = (*SCENES, 'elev')
DETAILS = {sc:json.loads((REF/sc/'shots.json').read_text()) for sc in SCENES}
SHOTS = {(sc,sid):record['frames'] for sc in SCENES for sid,record in DETAILS[sc].items()}
JOBS = [dict(job,scene=sc) for sc in SCENES for job in json.loads((REF/sc/'sessions.json').read_text())]


def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(2**20), b''):
            h.update(block)
    return h.hexdigest()


def say(*args):
    print(*args, flush=True)


def blender(name, gpu, threads, script, args, *, blend=None, extra=None, allow_miss=False):
    log = OUT / 'log' / (name + '.log')
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [BL, '-b', '--factory-startup', '--disable-autoexec']
    if blend:
        cmd += [str(blend)]
    cmd += ['-t', str(threads), '--python-exit-code', '1', '-P', str(script), '--', *map(str, args)]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OPENBLAS_NUM_THREADS='1')
    env.pop('CAMVAR', None)
    if gpu is not None:
        env['CUDA_VISIBLE_DEVICES'] = gpu
    env['FILMS_SETUP_ONLY'] = '1' if script.name in ('build.py','lock.py') else '0'
    env.update(extra or {})
    say(name, 'GPU ' + gpu if gpu is not None else '', '→', log)
    with log.open('w') as fh:
        rc = subprocess.run(cmd, env=env, stdout=fh, stderr=subprocess.STDOUT, cwd=ROOT).returncode
    if rc and not (allow_miss and rc == 4):
        raise RuntimeError(f'{name} failed ({rc}), see {log}\n' + log.read_bytes()[-1600:].decode(errors='replace'))
    return rc


def build_paths(sc, sid):
    d = OUT/'build'/sc/sid
    return d, d/f'scene_{sid.lower()}.blend'


def generate(sc, sid, gpu):
    d, blend = build_paths(sc, sid)
    d.mkdir(exist_ok=True, parents=True)
    (d/'locked.json').unlink(missing_ok=True)
    blender(f'build_{sc}_{sid}', gpu, 8, TOOLS/'build.py', [sc,sid,d/'base.blend'])
    (d/'base.json').write_text(json.dumps({'sources':input_hash(sc,sid),'blend':sha(d/'base.blend')}))


def lock(sc, sid, gpu):
    d, blend = build_paths(sc, sid)
    if not (d/'base.blend').is_file() or not (d/'base.json').is_file():
        raise FileNotFoundError(f'Build {sc} {sid} first')
    (d/'locked.json').unlink(missing_ok=True)
    built = json.loads((d/'base.json').read_text())
    if built != {'sources':input_hash(sc,sid),'blend':sha(d/'base.blend')}:
        raise ValueError(f'Build changed. Rebuild {sc} {sid} before locking.')
    needs_look = DETAILS[sc][sid]['look']
    target = d/'before_look.blend' if needs_look else blend
    blender(f'lock_{sc}_{sid}', gpu, 8, TOOLS/'lock.py', [sc,sid,target], blend=d/'base.blend')
    if needs_look:
        blender(f'look_{sc}_{sid}', gpu, 8, TOOLS/'lookpass.py', [sc,sid,blend], blend=target)
    (d/'locked.json').write_text(json.dumps({'blend':sha(blend),'sources':input_hash(sc,sid)}))


def input_hash(sc, sid):
    h = hashlib.sha256()
    for p in sorted([*list((ROOT/'scenes'/sc).glob('*.py')), *list((ROOT/'scenes'/sc).glob('*.json')),
                     *list((ROOT/'kit').glob('*.py')), REF/sc/f'blend_{sid}.json', REF/sc/'shots.json', ROOT/'materials/index.json', TOOLS/'build.py', TOOLS/'lock.py', TOOLS/'lookpass.py', TOOLS/'render.py']):
        h.update(str(p.relative_to(ROOT)).encode() + b'\0')
        h.update(p.read_bytes())
    return h.hexdigest()


def locked(sc, sid):
    d, blend = build_paths(sc,sid)
    if not (d/'locked.json').is_file() or not blend.is_file():
        return False
    info = json.loads((d/'locked.json').read_text())
    return info['sources'] == input_hash(sc,sid) and info['blend'] == sha(blend)


def inspect(sc, sid):
    d, blend = build_paths(sc,sid)
    target = d/'rebuilt.json'
    blender(f'inspect_{sc}_{sid}', None, 6, TOOLS/'inspect_blend.py', [target], blend=blend)
    subprocess.run([sys.executable, TOOLS/'compare_blend.py', REF/sc/f'blend_{sid}.json', target], check=True)


def render(sc, sid, frames, gpu, dest, tag, *, match=False, threads=12):
    args = ['--scene',sc,'--shot',sid,'--blend',build_paths(sc,sid)[1],
            '--frames',','.join(map(str,frames)),'--out',dest,'--force']
    if match:
        args += ['--match', REF/sc]
    return blender(tag, gpu, threads, TOOLS/'render.py', args, allow_miss=match)


def prepare(pair, gpu, step):
    sc,sid = pair
    if step == 'build':
        generate(sc,sid,gpu)
    elif step == 'lock':
        lock(sc,sid,gpu)
    elif step == 'verify':
        inspect(sc,sid)
    else:
        if not locked(sc,sid):
            generate(sc,sid,gpu)
            lock(sc,sid,gpu)
        if step == 'preview':
            render(sc,sid,[(1+SHOTS[sc,sid])//2],gpu,OUT/'preview'/sc,f'preview_{sc}_{sid}')


def apply_parallel(items, fn):
    # Queue within this process. PART assigns disjoint sessions across machines.
    gpus = (os.environ.get('GPUS') or os.environ.get('CUDA_VISIBLE_DEVICES') or '0').replace(',', ' ').split()
    if not gpus or len(set(gpus))!=len(gpus):
        raise ValueError('GPUS must name distinct devices')
    q = Queue()
    for item in items:
        q.put(item)
    def worker(gpu):
        while True:
            try:
                item=q.get_nowait()
            except Empty:
                return
            fn(item,gpu)
    with futures.ThreadPoolExecutor(max_workers=len(gpus)) as ex:
        for future in [ex.submit(worker,g) for g in gpus]:
            future.result()


def render_session(item,gpu):
    idx,job = item
    sc,sid,frames = job['scene'],job['shot'],job['frames']
    folder = OUT/'frames'/sc
    done = OUT/'sessions'/f'{idx:03d}.json'
    done.parent.mkdir(exist_ok=True, parents=True)
    token = sha(build_paths(sc,sid)[0]/'locked.json')
    rule = os.environ.get('MATCH','0')
    if rule not in ('0','1'):
        raise ValueError('MATCH is 0 (ordinary replay) or 1 (retry with the brightness check)')
    def have():
        return all((folder/f'{1000*int(sid[1:])+f}{ext}').is_file() for f in frames for ext in ('.png','.json'))
    if done.exists() and have():
        previous=json.loads(done.read_text())
        if (previous.get('job')==job and previous.get('build')==token
                and (rule=='0' or previous.get('matches') is True)):
            say('Reusing session',idx,sc,sid)
            return
    done.unlink(missing_ok=True)
    # Always restart at the first frame of an incomplete session to restore Cycles history.
    matched = None
    attempts = (12,1,12) if rule=='1' else ()
    tag = f'session_{idx:03d}_{sc}_{sid}'
    for i,threads in enumerate(attempts,1):
        rc=render(sc,sid,frames,gpu,folder,f'{tag}_try{i}',match=True,threads=threads)
        matched=(rc==0)
        if matched:
            break
    if not matched:
        if matched is False:
            say('Brightness check did not pass for session',idx,'keeping one complete ordinary render.')
        render(sc,sid,frames,gpu,folder,tag)
    if not have():
        raise RuntimeError('Incomplete render session '+str(idx))
    temp=done.with_suffix('.tmp')
    temp.write_text(json.dumps(dict(job=job,build=token,matches=matched)))
    temp.replace(done)


def sound(name):
    # The official Linux Blender archive ships Python and NumPy together.
    exe = shutil.which(BL)
    py = os.environ.get('FILMS_PYTHON')
    if not py and exe:
        candidates=sorted(Path(exe).resolve().parent.glob('4.5/python/bin/python3*'))
        py=next((str(p) for p in candidates if p.is_file() and os.access(p,os.X_OK)),None)
    subprocess.run([py or sys.executable,'-B',ROOT/'sound/synthesize.py',name,OUT/'film'/name],check=True,
                   env=dict(os.environ, OPENBLAS_NUM_THREADS='1'))


def frames_for(scene):
    for sid, shot in DETAILS[scene].items():
        for f in range(1, shot['frames'] + 1):
            yield sid, f, int(sid[1:]) * 1000 + f


def check():
    from film import sequence
    files = (ROOT/'SHA256SUMS').read_text().splitlines()
    for line in files:
        digest, name = line.split('  ', 1)
        if sha(ROOT/name) != digest:
            raise ValueError('Modified file: ' + name)
    offsets = {}
    total = 0
    for sc in SCENES:
        contracts = json.loads((ROOT/'scenes'/sc/'contracts.json').read_text())
        shots = {s['id']:s['frames'] for s in contracts['shots']}
        if shots != {sid:rec['frames'] for sid,rec in DETAILS[sc].items()}:
            raise ValueError(f'Incorrect shot lengths for {sc}')
        count = 0
        for sid,n in shots.items():
            desc = json.loads((REF/sc/f'blend_{sid}.json').read_text())
            if desc['scene']['frames'] != [1,n]:
                raise ValueError(f'Incorrect scene bounds for {sc}/{sid}')
            offsets[sc,sid] = count
            count += n
        expected = list(frames_for(sc))
        actual = sorted((j['shot'],f) for j in JOBS if j['scene']==sc for f in j['frames'])
        if actual != [(sid,f) for sid,f,_ in expected]:
            raise ValueError(f'Incomplete or repeated frames for {sc}')
        stats = json.loads((REF/sc/'frames.json').read_text())
        names = [line.split()[1] for line in (REF/sc/'frames.sha256').read_text().splitlines()]
        if sorted(names) != sorted(f'{sc}/{fid}.png' for _,_,fid in expected):
            raise ValueError(f'Invalid frame manifest for {sc}')
        if len(stats)!=count or any((stats[str(i)]['shot'],stats[str(i)]['f'])!=(sid,f) for sid,f,i in expected):
            raise ValueError(f'Invalid brightness records for {sc}')
        total += count
    final = 0
    for name in FILMS:
        edit = json.loads((REF/name/'edit.json').read_text())
        n = len(list(sequence(edit)))
        for clip in edit['clips']:
            pair = clip['scene'],clip['shot']
            if pair[0] not in scenes_for(name) or clip['to']>SHOTS[pair] or offsets[pair]!=clip['offset']:
                raise ValueError(f'Invalid cut in {name} at {clip["start"]}')
        if name not in ('elev_a','elev_b'):
            final += n
    if (len(SHOTS),total,final)!=(27,3240,3196):
        raise ValueError('Incomplete collection')
    say(f'{len(files)} files checked. {len(SHOTS)} shots, {len(JOBS)} render sessions, {total} source frames, {final} frames in the six cuts.')


def scenes_for(name):
    return ('elev_a','elev_b') if name=='elev' else (name,)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['check','fetch','build','lock','verify','preview','render','sound','film','recut','all'])
    parser.add_argument('film',nargs='?',choices=FILMS)
    parser.add_argument('--scene',choices=SCENES,help='Restrict a shot operation to one scene')
    parser.add_argument('--shot',choices=sorted({sid for _,sid in SHOTS}))
    parser.add_argument('--original',type=Path,help='For recut, the parent of the scene directories of original PNGs')
    args = parser.parse_args()
    name, step = args.film, args.step
    if bool(args.original) != (step=='recut'):
        parser.error('Use --original DIR with recut only. It is required for that step.')
    if (args.shot or args.scene) and step not in ('build','lock','preview','render','verify'):
        parser.error('--scene and --shot apply to build, lock, verify, preview or render')
    if step=='check':
        if name:
            parser.error('check takes no film argument and verifies the complete collection')
        check()
        return
    if not name and step!='fetch':
        parser.error('Select a film. For example: ./run_all.sh preview show_watchmaker')
    if step=='fetch':
        subprocess.run([sys.executable, '-B', TOOLS/'materials.py',name or 'all','--fetch'], check=True)
        return
    scenes = scenes_for(name)
    selected = [(sc,sid) for sc,sid in SHOTS if sc in scenes and (not args.scene or sc==args.scene)
                and (not args.shot or sid==args.shot)]
    if not selected:
        parser.error('No shots match this selection')
    part = os.environ.get('PART','1/1')
    if step=='all' and part!='1/1':
        parser.error('Use PART with render. Build and lock before distributing the render.')
    if step in ('build','preview','all'):
        for sc in dict.fromkeys(sc for sc,_ in selected):
            subprocess.run([sys.executable, '-B', TOOLS/'materials.py',sc], check=True)
    if step in ('build','lock','verify','preview','all'):
        apply_parallel(selected, lambda pair,gpu: prepare(pair,gpu,step))
    if step in ('render','all'):
        for sc,sid in selected:
            if not locked(sc,sid):
                raise ValueError(f'{sc} {sid} needs build and lock first.')
        at,n = map(int,part.split('/'))
        if not 1<=at<=n:
            parser.error('PART must be k/n with 1 <= k <= n')
        jobs = [(i,j) for i,j in enumerate(JOBS,1) if (j['scene'],j['shot']) in selected]
        apply_parallel(jobs[at-1::n],render_session)
        say('Completed',len(jobs[at-1::n]),'render sessions for part',part)
    if step=='recut':
        for sc in scenes:
            for line in (REF/sc/'frames.sha256').read_text().splitlines():
                digest, file = line.split()
                if sha(args.original/file)!=digest:
                    raise ValueError('Original PNG checksum mismatch: ' + file)
    if step in ('sound','recut','all'):
        sound(name)
    if step in ('film','recut','all'):
        from film import encode
        encode(name,args.original or OUT/'frames',OUT/'film'/name)


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
