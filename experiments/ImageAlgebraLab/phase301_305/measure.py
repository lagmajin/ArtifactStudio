import ctypes as ct
import json
from pathlib import Path
import sys
import tempfile
import time

import numpy as np
from PIL import Image

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent/'phase261_300'),str(here.parent/'ColorGrade')]
from run import chart
from reference import estimate, weights
from photo import base, display, frame, prepare, sha


def cpu(z,k):
    if not (z[...,3]>.99).any() and k!=304:
        return np.ones(3)
    if k in (301,305):
        return estimate(z,291 if k==301 else 294)
    if k==304:
        mass = z[...,3].sum(dtype=float)
        if not mass:
            return np.ones(3)
        level = z[...,:3].sum((0,1),dtype=float)@weights/mass
    else:
        pixels = z[z[...,3]>.99].astype(float)
        y = (pixels[:,:3]@weights)/pixels[:,3]
        level = np.exp(np.log(y.clip(.001)).mean()) if k==302 else np.sqrt(np.mean(y*y))
    return np.full(3,np.clip(.18/max(level,.001),.25,4))


def check(z,b,g):
    err = np.empty(z.shape[:2],'f')
    exceeds = np.empty_like(err,dtype=bool)
    for i in range(0,len(z),128):
        sl = slice(i,i+128)
        ref = z[sl,:,:3]*g
        delta = abs(b[sl,:,:3]-ref)
        err[sl] = delta.max(-1)
        exceeds[sl] = (delta>2e-5+3e-6*abs(ref)).any(-1)
    if not np.isfinite(err).all():
        raise ValueError('Nonfinite')
    alpha = z[...,3]
    stats = {}
    for name,mask in [('full',slice(None)),('partial',(alpha>0)&(alpha<1)),('hdr',z[...,:3].max(2)>alpha)]:
        a = err[mask]
        if a.size:
            stats[name] = dict(n=a.size,maximum=float(a.max()),mean=float(a.mean(dtype=float)),
                               p95=float(np.percentile(a,95)),over=int(exceeds[mask].sum()))
    return stats


def main():
    out = Path(tempfile.mkdtemp(prefix='meter-',dir=base.parent))
    print(out,flush=True)
    dll = base.parent/'meter/meter.dll'
    run = ct.CDLL(str(dll)).run
    ptr = np.ctypeslib.ndpointer(dtype=np.float32,flags='C_CONTIGUOUS')
    run.argtypes = [ptr,ptr,ct.c_int,ct.c_int,ptr,ptr]
    run.restype = None
    photos = prepare()
    manifest = dict(photos=[p[0] for p in photos],numpy=np.__version__,
                    hashes={f.name:sha(f.read_bytes()) for f in (dll,here/'meter.cu',here/'measure.py')})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    with (out/'results.jsonl').open('w') as stream:
        for key in ['0','1','2','3','plus','minus','empty','3840','7680']:
            if key in ('3840','7680'):
                z = chart(int(key))
            elif key=='empty':
                z = np.zeros((37,53,4),'f')
            elif key in ('plus','minus'):
                z = frame(photos[0][1],3 if key=='plus' else 7)
            else:
                z = frame(photos[int(key)][1],0)
            b = np.empty_like(z)
            for k in range(301,306):
                gain = np.empty(4,'f')
                times = np.empty((20,2),'f')
                run(z,b,z.size//4,k,gain,times)
                start = time.perf_counter()
                ref = cpu(z,k)
                cpu_ms = (time.perf_counter()-start)*1000
                regions = check(z,b,ref)
                alpha = np.array_equal(b[...,3].view('u4'),z[...,3].view('u4'))
                passed = alpha and not regions['full']['over'] and np.allclose(gain[:3],ref,atol=2e-5,rtol=3e-6)
                rec = dict(key=key,k=k,passed=bool(passed),alpha=alpha,regions=regions,gain=gain[:3].tolist(),
                           reference=ref.tolist(),cpu_ms=cpu_ms,times=times.tolist(),
                           median=np.median(times,0).tolist(),p95=np.percentile(times,95,axis=0).tolist())
                stream.write(json.dumps(rec,allow_nan=False)+'\n')
                stream.flush()
                if not passed:
                    print('review',key,k,regions,flush=True)
                for label,img in [('input',z),(k,b)]:
                    if label=='input' and k>301:
                        continue
                    h,w = img.shape[:2]
                    step = max(1,w//960)
                    crop = img[max(0,h//2-64):h//2+64,max(0,w//2-64):w//2+64]
                    for suffix,part in [('',img[::step,::step]),('-crop',crop)]:
                        pic = np.hstack([display(part,bg) for bg in (0,1)])
                        Image.fromarray(pic).save(out/f'{key}-{label}{suffix}.png',compress_level=1)
            print('done',key,flush=True)


if __name__=='__main__':
    main()
