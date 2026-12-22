"""Standalone driver for The Last Bowl. Host Python needs only its standard library."""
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
OUT = Path(os.environ.get('BOWL_OUT', ROOT / 'out')).resolve()
BL = os.environ.get('BLENDER', 'blender')
TOOLS = ROOT / 'tools'
EDIT = json.loads((REF / 'edit.json').read_text())
JOBS = json.loads((REF / 'sessions.json').read_text())
SHOTS = {(c['scene'], c['shot']): c['frames'] for c in EDIT}


def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(2**20), b''):
            h.update(block)
    return h.hexdigest()


def say(*args):
    print(*args, flush=True)


def check():
    sources = json.loads((REF / 'sources.json').read_text())
    for name, digest in sources.items():
        if sha(ROOT / name) != digest:
            raise ValueError('modified source: ' + name)
    expected = []
    for clip in EDIT:
        sc, sid = clip['scene'], clip['shot']
        if clip['start'] != len(expected) + 1:
            raise ValueError(f'discontinuous edit at {sc} {sid}')
        if json.loads((REF/sc/f'blend_{sid}.json').read_text())['scene']['frames'] != [1, clip['frames']]:
            raise ValueError(f'frame range mismatch for {sc} {sid}')
        expected.extend((sc, sid, f) for f in range(1, clip['frames']+1))
    actual = [(j['scene'], j['shot'], f) for j in JOBS for f in j['frames']]
    if len(expected) != 720 or sorted(actual) != expected:
        raise ValueError('render sessions do not cover the edit exactly once')
    for sc in ['lb_a', 'lb_b']:
        stats = json.loads((REF/sc/'frames.json').read_text())
        if {(sc, s['shot'], s['f']) for s in stats.values()} != {t for t in expected if t[0] == sc}:
            raise ValueError(f'incomplete brightness records for {sc}')
    say(f'{len(sources)} source and production files checked. {len(SHOTS)} shots, {len(JOBS)} render sessions, {len(expected)} frames.')


def blender(name, gpu, threads, script, args, *, blend=None, extra=None, allow_miss=False):
    log = OUT / 'log' / (name + '.log')
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [BL, '-b', '--factory-startup', '--disable-autoexec']
    if blend:
        cmd += [str(blend)]
    cmd += ['-t', str(threads), '--python-exit-code', '1', '-P', str(script), '--', *map(str, args)]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OPENBLAS_NUM_THREADS='1')
    if gpu is not None:
        env['CUDA_VISIBLE_DEVICES'] = gpu
    env['BOWL_SETUP_ONLY'] = '1' if script.name in ('build.py','lock.py') else '0'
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
    ready = d/'locked.json'
    ready.unlink(missing_ok=True)
    blender(f'build_{sc}_{sid}', gpu, 8, ROOT/'scenes'/sc/'build.py', ['--shot',sid,'--save'],
            extra={'BOWL_BUILD_DIR': str(d)})
    report = json.loads((d/'preview/build_report.json').read_text())
    regions = json.loads((ROOT/'scenes'/sc/'regions.json').read_text())
    bad = [p['id'] for p in report['packages'] if p.get('status') != 'loaded']
    bad += [k for k in ['base','finish','look','shot'] if not (report.get(k) or {}).get('ok')]
    if (report.get('saved') != blend.name or not blend.is_file() or bad
            or len(report['packages']) != len(regions) or report['shot']['frames'] != [1,SHOTS[sc,sid]]):
        raise RuntimeError(f'{sc} {sid} incomplete build {bad}, see {d}/preview/build_report.json')
    say(sc, sid, 'built', report['totals']['objects'], 'objects')


def lock(sc, sid, gpu):
    d, blend = build_paths(sc, sid)
    if not blend.is_file():
        raise FileNotFoundError(f'Build {sc} {sid} first')
    blender(f'lock_{sc}_{sid}', gpu, 8, TOOLS/'lock.py', [sc,sid], blend=blend)
    (d/'locked.json').write_text(json.dumps({'blend':sha(blend),'sources':input_hash(sc,sid)}))


def input_hash(sc, sid):
    h = hashlib.sha256()
    for p in sorted([*list((ROOT/'scenes'/sc).glob('*.py')), *list((ROOT/'scenes'/sc).glob('*.json')),
                     *list((ROOT/'kit').glob('*.py')), REF/sc/f'blend_{sid}.json', TOOLS/'lock.py', TOOLS/'render.py']):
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
    blender(f'inspect_{sc}_{sid}', None, 4, TOOLS/'inspect_blend.py', [target], blend=blend)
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
            render(sc,sid,[60],gpu,OUT/'preview'/sc,f'preview_{sc}_{sid}')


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


def sound():
    # The official Linux Blender archive ships Python and NumPy together.
    exe = shutil.which(BL)
    py = os.environ.get('BOWL_PYTHON')
    if not py and exe:
        candidates=sorted(Path(exe).resolve().parent.glob('4.5/python/bin/python3*'))
        py=next((str(p) for p in candidates if p.is_file() and os.access(p,os.X_OK)),None)
    subprocess.run([py or sys.executable,'-B',TOOLS/'sound.py',OUT],check=True,
                   env=dict(os.environ, OPENBLAS_NUM_THREADS='1'))


def film(frames=None):
    subprocess.run([sys.executable,'-B',TOOLS/'film.py','--frames',frames or OUT/'frames','--out',OUT/'film'],check=True)


def recut(original):
    """Use the original PNGs when available, without sending anything to Blender."""
    src = original.resolve()
    say('Checking the 720 original frames against reference/frames.sha256')
    records = (REF / 'frames.sha256').read_text().splitlines()
    if len(records) != 720:
        raise ValueError('incomplete frame manifest')
    for row in records:
        digest, name = row.split()
        if sha(src / name) != digest:
            raise ValueError('original frame checksum mismatch: ' + name)
    say('All original frames matched.')
    sound()
    film(src)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('step',nargs='?',default='all',choices=['check','build','lock','preview','verify','render','sound','film','recut','all'])
    p.add_argument('--original', type=Path, help='recut only: parent of lb_a/ and lb_b/ containing original PNGs')
    p.add_argument('--scene',choices=['lb_a','lb_b'])
    p.add_argument('--shot',choices=['S1','S2','S3'])
    args=p.parse_args()
    step=args.step
    if step == 'recut' and not args.original:
        p.error('recut requires --original DIR with lb_a/ and lb_b/ containing original PNGs')
    if args.original and step!='recut':
        p.error('--original applies only to recut')
    if (args.scene or args.shot) and step not in ('build','lock','preview','render','verify'):
        p.error('--scene and --shot apply to build, lock, preview, render or verify')
    selected=[(a,b) for a,b in SHOTS if (not args.scene or a==args.scene) and (not args.shot or b==args.shot)]
    if step=='check':
        check()
        return
    if step=='recut':
        recut(args.original)
        return
    part=os.environ.get('PART','1/1')
    if step=='all' and part!='1/1':
        p.error('Use PART only with render. Build and lock once first, then run sound and film after all parts finish.')
    if step in ('build','lock','preview','verify','all'):
        apply_parallel(selected,lambda pair,gpu: prepare(pair,gpu,step))
    if step in ('render','all'):
        for sc,sid in selected:
            if not locked(sc,sid):
                raise ValueError(f'{sc} {sid} needs build and lock. Run ./run_all.sh preview or ./run_all.sh first.')
        at,n=map(int,part.split('/'))
        if not 1<=at<=n:
            p.error('PART must be k/n with 1 <= k <= n')
        jobs=[(i,j) for i,j in enumerate(JOBS,1) if (i-1)%n==at-1 and (j['scene'],j['shot']) in selected]
        apply_parallel(jobs,render_session)
        say('Completed',len(jobs),'render sessions for part',part)
    if step in ('sound','all'):
        sound()
    if step in ('film','all'):
        film()


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
