"""CPU image algebra, phases 189 through 208."""
import hashlib
import json
import platform
import tempfile
import time
import tracemalloc
from pathlib import Path

import numpy as np
import scipy
from scipy.ndimage import convolve, convolve1d
from PIL import Image

here = Path(__file__).resolve().parent
root = here.parents[2] / 'output/ImageAlgebraLab/phase189_208'
root.mkdir(parents=True, exist_ok=True)
out = Path(tempfile.mkdtemp(dir=root))
print(out, flush=True)
k = np.array([.25,.5,.25])
kernel = np.outer(k,k)
identity = np.zeros((3,3))
identity[1,1] = 1
combined = np.convolve(k,k)


def blur(x, weights=kernel):
    return convolve(x, weights, mode='nearest')


def axis(x, i, weights=k):
    return convolve1d(x, weights, axis=i, mode='nearest')


def sep(x):
    return axis(axis(x,1),0)


def divide(x,a):
    return np.divide(x,a,out=np.zeros_like(x),where=a>0)


def scene(w,h,t):
    y,x = np.indices((h,w))
    u = x/(w-1)
    v = y/(h-1)
    a = np.clip((u-.1)*1.4,0,1)
    b = np.clip(v*1.5,0,1)
    mask = ((x+3*t)%37)/36
    rgb = np.stack([u-.2+2*((y+2*t)%31==0)+5*((x+2*t)%29==0)+.6*(x>w//2+t),
                    v, .3+.6*((x+y)%7==0)],axis=2)
    r = rgb[...,0]
    s = .2+v
    p,q = a*r,b*s
    bg = .1+.7*mask
    m = np.array([[1,.3,0],[0,.9,.1],[.1,0,.8]])
    n = np.diag([1.3,.75,.9])
    nm = m@n
    def sat(z):
        return .4*z+.6*(z@np.array([.2126,.7152,.0722]))[...,None]
    def over(c,alpha,d):
        return c+(1-alpha)*d
    def clamp(z):
        return np.clip(z,0,1)
    def group():
        return over(p,a,q)
    def trans():
        return (1-a)*(1-b)
    def blend(f):
        return (1-b)*p+(1-a)*q+a*b*f(divide(p,a),divide(q,b))
    def merged():
        z = axis(axis(r,1,combined),0,combined)
        for rows in [slice(0,3),slice(-3,None)]:
            j = 0 if rows.start==0 else -1
            z[j,:] = sep(sep(r[rows,:]))[j,:]
        for cols in [slice(0,3),slice(-3,None)]:
            j = 0 if cols.start==0 else -1
            z[:,j] = sep(sep(r[:,cols]))[:,j]
        return z
    def variance():
        pad = np.pad(r,1,mode='edge')
        avg = blur(r)
        return sum(kernel[j,i]*(pad[j:j+h,i:i+w]-avg)**2
                   for j in range(3) for i in range(3))
    old = sep(r)
    edited = r.copy()
    top,left = [(0,0),(h//2,w//2),(h-13,w-17)][t]
    edited[top:top+13,left:left+17] += 2
    def patch(rad):
        z = old.copy()
        y0,x0 = max(0,top-rad),max(0,left-rad)
        y1,x1 = min(h,top+13+rad),min(w,left+17+rad)
        yy,xx = max(0,y0-1),max(0,x0-1)
        tile = sep(edited[yy:y1+1,xx:x1+1])
        z[y0:y1,x0:x1] = tile[y0-yy:y1-yy,x0-xx:x1-xx]
        return z
    def bands(rad):
        z = np.empty_like(r)
        for j in range(0,h,31):
            start = max(0,j-rad)
            end = min(j+31,h)
            tile = sep(sep(r[start:end+rad]))
            z[j:end] = tile[j-start:end-start]
        return z
    tasks = [
        (lambda:(divide(p,a)*1.2+.1)*a,lambda:p*1.2+.1*a,lambda:p*1.2+.1),
        (lambda:sat(rgb*2)@n,lambda:(sat(rgb)*2)@n,lambda:sat((rgb@n)*2)),
        (lambda:(rgb@m)@n,lambda:rgb@nm,lambda:rgb@(n@m)),
        (lambda:1-over(p,a,bg),lambda:over(a-p,a,1-bg),lambda:over(a-p,a,bg)),
        (lambda:np.maximum(r,0)**.85*a,lambda:np.maximum(p,0)**.85*a**.15,lambda:np.maximum(p,0)**.85),
        (lambda:clamp(clamp(r*2)*.4),lambda:.4*clamp(r*2),lambda:clamp(.8*r)),
        (lambda:(1-mask)*r+mask*s,lambda:r+mask*(s-r),lambda:r+mask**2*(s-r)),
        (lambda:over(p,a,over(q,b,bg)),lambda:group()+trans()*bg,lambda:group()+(1-a-b)*bg),
        (lambda:mask*over(p,a,over(q,b,bg))+(1-mask)*bg,
         lambda:mask*group()+(1-mask*(1-trans()))*bg,
         lambda:over(mask*p,mask*a,over(mask*q,mask*b,bg))),
        (lambda:blend(lambda c,d:c+d-c*d),lambda:p+q-p*q,lambda:p+q-a*b*p*q),
        (lambda:blend(lambda c,d:c*d),lambda:p*q+(1-a)*q+(1-b)*p,lambda:p*q),
        (lambda:blur(r),lambda:sep(r),lambda:axis(axis(r,1),1)),
        (lambda:sep(sep(r)),merged,lambda:axis(axis(r,1,combined),0,combined)),
        (lambda:r+.75*(r-blur(r)),lambda:blur(r,1.75*identity-.75*kernel),lambda:blur(r,identity-.75*kernel)),
        (lambda:r+blur(np.maximum(r-1,0)),lambda:r+sep(np.maximum(r-1,0)),lambda:r+np.maximum(sep(r)-1,0)),
        (lambda:blur(mask*r),lambda:sep(mask*r),lambda:mask*sep(r)),
        (lambda:divide(blur(p),blur(a)),lambda:divide(sep(p),sep(a)),lambda:sep(divide(p,a))),
        (variance,lambda:sep(r*r)-sep(r)**2,lambda:sep((r-sep(r))**2)),
        (lambda:sep(edited),lambda:patch(1),lambda:patch(0)),
        (lambda:sep(sep(r)),lambda:bands(2),lambda:bands(1))]
    masks = dict(edge=(x<2)|(y<2)|(x>=w-2)|(y>=h-2),partial=(a>0)&(a<1),hdr=r>1)
    return tasks,masks,hashlib.sha256(rgb.tobytes()+mask.tobytes()+a.tobytes()+b.tobytes()).hexdigest()


def measure(fn):
    start = time.perf_counter_ns()
    z = fn()
    return z,(time.perf_counter_ns()-start)/1e6


def benchmark(pair, first):
    stats = []
    times = [[],[]]
    for j in range(10):
        for i in [j%2,1-j%2]:
            _,ms = measure(pair[i])
            if j:
                times[i].append(ms)
    for i,series in enumerate(times):
        tracemalloc.start()
        pair[i]()
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        stats.append(dict(first_ms=first[i],mean_ms=float(np.mean(series)),
                          median_ms=float(np.median(series)),p95_ms=float(np.percentile(series,95)),
                          peak_bytes=peak,samples_ms=series))
    return stats


def metrics(d):
    return dict(n=d.size,maximum=float(d.max()),rms=float(np.mean(d*d)**.5),
                p99=float(np.percentile(d,99)),over=int((d>1e-10).sum()))


def summary(img):
    return [float(img.min()),float(img.mean()),float(img.max())]


def preview(z):
    if z.ndim==2:
        z = np.repeat(z[...,None],3,axis=-1)
    return np.uint8(np.clip(z,0,1)*255+.5)


records = {p:[] for p in range(189,209)}
timing = {}
for w,h in [(193,129),(384,216)]:
    previous = {}
    for t in range(3):
        tasks,masks,digest = scene(w,h,t)
        for p,paths in enumerate(tasks,189):
            ref,rt = measure(paths[0])
            opt,ot = measure(paths[1])
            bad = paths[2]()
            if not all(np.isfinite(z).all() for z in (ref,opt,bad)):
                raise ValueError((p,w,t))
            if w==384 and t==0:
                timing[p] = benchmark(paths[:2], [rt,ot])
            d = abs(ref-opt)
            counter = abs(ref-bad)
            temporal = 0.
            if t:
                a,b = previous[p]
                temporal = float(abs((opt-b)-(ref-a)).max())
            previous[p] = ref,opt
            worst = np.unravel_index(counter.argmax(),counter.shape)
            records[p].append(dict(size=[w,h],frame=t,hash=digest,ref=summary(ref),opt=summary(opt),
                                  full=metrics(d),regions={k:metrics(d[m]) for k,m in masks.items()},
                                  temporal=temporal,counter=metrics(counter),index=list(map(int,worst))))
            if w==193 and t==1:
                strip = np.concatenate([preview(z) for z in (ref,opt,d*1e10,counter*8)],axis=1)
                Image.fromarray(strip).save(out/f'{p}.png')
                yy,xx = worst[:2]
                crop = strip[max(0,yy-12):yy+13]
                Image.fromarray(np.concatenate([crop[:,i*w+max(0,xx-12):i*w+min(w,xx+13)]
                                                for i in range(4)],axis=1)).save(out/f'{p}-crop.png')

report = dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
              cpu=platform.processor(),script=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              records=records,timing=timing)
(out/'metrics.json').write_text(json.dumps(report,allow_nan=False,indent=2),encoding='utf-8')
for p,rows in records.items():
    err = max(v['full']['maximum'] for v in rows)
    delta = max(v['temporal'] for v in rows)
    fail = max(v['counter']['maximum'] for v in rows)
    a,b = timing[p]
    print(p,'%.3g %.3g %.3g %.4f %.4f %.2f' % (err,delta,fail,a['median_ms'],b['median_ms'],
                                                a['median_ms']/b['median_ms']),
          max(err,delta)<=1e-10 and fail>1e-6)
