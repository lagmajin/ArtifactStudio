"""Run from this directory after phase188/build.ps1."""
import json
from pathlib import Path
import platform
import shutil
import sys
import tempfile
import time

import numpy as np
from PIL import Image
from reference import estimate, names, transform

here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'ColorGrade'))
from gamut import compile_case
from photo import base, display, frame, prepare, render, sha


def chart(w):
    h = w*9//16
    x = np.linspace(0,1,w,dtype='f')
    y = np.linspace(0,1,h,dtype='f')[:,None]
    z = np.empty((h,w,4),'f')
    z[...,0] = 5*x-.1
    z[...,1] = y
    z[...,2] = 2*(1-x)*y
    z[...,3] = np.clip(5*y-.25,0,1)
    z[::32,::2,:3] = 8
    z[...,:3] *= z[...,3:]
    return z


def audit(work,out,key,h,w,k,gain):
    a,b,d = [np.memmap(work/(n+'.bin'),mode='r',dtype='<f4',shape=(h,w,4))
             for n in ('A','alu_fused','alu_stage')]
    exact = np.array_equal(b.view('u4'),d.view('u4'))
    alpha = np.array_equal(a[...,3].view('u4'),b[...,3].view('u4'))
    errors = np.empty((h,w,3),'f')
    over = np.empty_like(errors,dtype=bool)
    hdr = np.empty((h,w),bool)
    for i in range(0,h,96):
        sl = slice(i,i+96)
        u = a[sl].astype(float)
        al = u[...,3:]
        rgb = np.divide(u[...,:3],al,out=np.zeros_like(u[...,:3]),where=al>0)
        ref = transform(rgb,k,gain)*al
        e = abs(b[sl,...,:3]-ref)
        if not np.isfinite(u).all() or not np.isfinite(e).all():
            raise ValueError(key)
        errors[sl] = e
        over[sl] = e>2e-5+3e-6*abs(ref)
        hdr[sl] = rgb.max(2)>1
    stats = {}
    for tag,mask in [('full',slice(None)),('partial',(a[...,3]>0)&(a[...,3]<1)),('hdr',hdr)]:
        vals = errors[mask]
        if vals.size:
            stats[tag] = dict(n=vals.size,mean=float(vals.mean(dtype=float)),maximum=float(vals.max()),
                              p95=float(np.percentile(vals,95)),over=int(over[mask].sum()))
    for label,img in [('base',a),(str(k),b)]:
        file = out/f'{label}-{key}.png'
        if file.exists():
            continue
        for crop in [False,True]:
            sample = img[h//2-72:h//2+72,w//2-72:w//2+72] if crop else img[::max(1,w//960),::max(1,w//960)]
            pic = np.hstack([display(sample,bg) for bg in (0,1)])
            Image.fromarray(pic).save(out/f'{label}-{key}{"-crop" if crop else ""}.png',compress_level=1)
    return dict(exact=exact,alpha=alpha,regions=stats,passed=exact and alpha and not over.any())


def main():
    out = Path(tempfile.mkdtemp(prefix='grade300-',dir=base.parent))
    print(out,flush=True)
    work = out/'work'
    work.mkdir()
    for file in [base/'probe.exe',*base.glob('*.dxil')]:
        shutil.copyfile(file,work/file.name)
    source = (here/'Grade300.hlsl').read_text()
    photos = prepare()
    manifest = dict(python=platform.python_version(),numpy=np.__version__,photos=[p[0] for p in photos],
                    hashes={f.name:sha(f.read_bytes()) for f in [*here.glob('*.py'),here/'Grade300.hlsl',work/'probe.exe']})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    with (out/'results.jsonl').open('w') as stream:
        for k,name in enumerate(names,261):
            cases = [(str(i),0) for i in range(4)]+[('0',3),('0',7)]
            if k%5==0:
                cases.extend([('3840',0),('7680',0)])
            last = None
            for p,t in cases:
                key = f'{p}-{t}'
                z = chart(int(p)) if len(p)>1 else frame(photos[int(p)][1],t)
                h,w = z.shape[:2]
                start = time.perf_counter()
                gain = estimate(z,k)
                cpu_ms = (time.perf_counter()-start)*1000
                z.tofile(work/'input.bin')
                del z
                macro = '#define AUTO float3('+','.join(map(str,gain.tolist()))+')\n'
                if macro!=last:
                    compile_case(work,k,macro+source)
                    last = macro
                info = render(work,w,h)
                rec = dict(k=k,name=name,key=key,gain=gain.tolist(),estimate_ms=cpu_ms,
                           shaders=[sha((work/f).read_bytes()) for f in ('alu.dxil','alugrade.dxil')],
                           **info,**audit(work,out,key,h,w,k,gain))
                stream.write(json.dumps(rec,allow_nan=False)+'\n')
                stream.flush()
                if not rec['passed']:
                    print('review',k,key,rec['regions'],flush=True)
            print('done',k,flush=True)


if __name__=='__main__':
    main()
