"""Windows: run phase184/build.ps1 first. No overwrites of the old probe."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import tempfile

lab = Path(__file__).resolve().parent
root = lab.parents[2]
old = root / 'output/ImageAlgebraLab/phase184'
out = root / 'output/ImageAlgebraLab/phase235_244'
variants = ['baseline', 'split', 'compact', 'split_all', 'compact_all']


def digest(path, expected):
    if path.stat().st_size != expected:
        raise ValueError(f'wrong size: {path}')
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def parse(text, frames):
    rows = [s.split() for s in text.splitlines() if s.startswith('frame ')]
    if [(int(r[1]),int(r[2])) for r in rows] != [(i,j) for i in range(2) for j in range(frames)]:
        raise ValueError('missing probe frames')
    values = [float(r[3]) for r in rows]
    if not all(math.isfinite(v) and v>0 for v in values):
        raise ValueError('bad GPU timestamp')
    return values


def stats(ms):
    return dict(mean=statistics.mean(ms), p50=statistics.median(ms),
                p95=sorted(ms)[math.ceil(len(ms)*.95)-1])


def gate(records, control="baseline", candidates=None):
    if len(records)!=6:
        raise ValueError('need all six resolution/fixture combinations')
    return {v: all(t[v]['p50']<t[control]['p50'] and
                   t[v]['p95']<=1.1*t[control]['p95'] for t in records)
            for v in (candidates or variants[1:])}


def layout(name):
    return {'border':1, 'panel':2}.get(name.split('_')[0],0)


def support(name):
    return {'row':1,'xy':2}.get(name.split('_')[-1],0)


def support_gate(records):
    return {v:gate(records,v.split('_')[0],[v])[v]
            for prefix in ('border','panel') for v in (prefix+'_row',prefix+'_xy')}


def main():
    parser = argparse.ArgumentParser()
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--layouts',action='store_true')
    options.add_argument('--support',action='store_true')
    args = parser.parse_args()
    extended = args.layouts
    added = ['border','panel','border_all','panel_all']
    names = variants + added if extended else variants
    destination = out.with_name('phase245_254') if extended else out
    if args.support:
        names = ['baseline','border','panel','border_row','border_xy','panel_row','panel_xy']
        destination = out.with_name('phase255_264')
    sdk = Path(os.environ['VULKAN_SDK']) / 'Bin'
    pix = root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64'
    env = dict(os.environ, PATH=os.pathsep.join([str(pix),str(sdk),os.environ['PATH']]))
    destination.mkdir(parents=True,exist_ok=True)
    records = []
    summary = destination/'gate.json'
    summary.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(dir=destination) as work:
        d = Path(work)
        for path in old.glob('*.dxil'):
            shutil.copy2(path,d/path.name)
        shutil.copy2(old/'probe.exe',d/'probe.exe')
        for name in names:
            src = lab/'Compact.hlsl' if name!='baseline' else lab.parent/'phase161_165/Cached.hlsl'
            subprocess.run([str(sdk/'dxc.exe'),'-E','PairCS','-T','cs_6_0','-O3','-Gis',
                            '-DSKIP='+str(int(not name.endswith('_all'))),
                            '-DSUPPORT='+str(support(name)),
                            '-DLAYOUT='+str(layout(name)),
                            '-DSPLIT='+str(int(name.startswith('split'))),
                            '-Fo',str(d/(name+'.dxil')),str(src)],check=True)
        frames = 12
        for w,h in [(1920,1080),(3840,2160)]:
            for case in (0,2,4):
                samples = {v:[] for v in names}
                hashes = None
                adapter = None
                for cycle in range(len(names)):
                    for name in names[cycle:]+names[:cycle]:
                        shutil.copyfile(d/(name+'.dxil'),d/'skip.dxil')
                        outputs = [d/'A.bin',d/'B.bin']
                        for p in outputs:
                            p.unlink(missing_ok=True)
                        run = subprocess.run([str(d/'probe.exe'),str(w),str(h),str(frames),
                                              str(case),'0'],cwd=d,env=env,check=True,
                                             stdout=subprocess.PIPE)
                        text = run.stdout.decode(errors='replace')
                        (destination/f'{w}-{case}-{cycle}-{name}.log').write_bytes(run.stdout)
                        device = next(line for line in text.splitlines() if line.startswith('gpu '))
                        if adapter is None:
                            adapter = device
                        if device!=adapter:
                            raise ValueError('adapter changed')
                        pair = [digest(p,16*w*h) for p in outputs]
                        if hashes is None:
                            hashes = pair
                        if pair!=hashes:
                            raise ValueError(f'RGBA mismatch {w} {case} {name}')
                        samples[name].extend(parse(text,frames))
                times = {k:stats(v) for k,v in samples.items()}
                result = dict(device=adapter,sha256=hashes,ms=times,frames=len(samples['baseline']))
                (destination/f'{w}-{case}.json').write_text(json.dumps(result,indent=2),encoding='utf8')
                records.append(times)
                print(w,case,times,flush=True)
    result = support_gate(records) if args.support else gate(records)
    if extended:
        result = {control:gate(records,control,added) for control in ('baseline','compact')}
    summary.write_text(json.dumps(result,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
