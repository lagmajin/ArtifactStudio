"""CPU image algebra, phases 209 through 228."""
import hashlib
import json
import platform
import tempfile
import time
import tracemalloc
from pathlib import Path

import numpy as np
import scipy
from scipy.ndimage import (convolve, convolve1d, maximum_filter as mx,
                           minimum_filter as mn, maximum_filter1d as mx1,
                           minimum_filter1d as mn1, map_coordinates)
from PIL import Image

here = Path(__file__).resolve().parent
root = here.parents[2] / 'output/ImageAlgebraLab/cpu209_228'
root.mkdir(parents=True, exist_ok=True)
out = Path(tempfile.mkdtemp(dir=root))
print(out,flush=True)
k = np.array([.25,.5,.25])
kernel = np.outer(k,k)


def blur(z):
    return convolve(z,kernel,mode='nearest')


def twice(z):
    return blur(blur(z))


def motion(z):
    return convolve1d(z,np.ones(9)/9,axis=1,mode='nearest')


def bright(z):
    return np.maximum(z-1,0)


def scene(w,h,t):
    y,x = np.indices((h,w))
    def frame(j):
        return (x/w+y/h-.35+4*((x+2*j)%29==0)+2*((y+j)%31==0)
                +.4*np.sin((x+y+j)*.37))
    r,s,u = [frame(j) for j in (t,t-1,t-2)]
    a = .05+.95*((x+y)%43)/42
    b = 1-a
    i,j = [(0,0),(h//2,w//2),(h-13,w-17)][t]
    boxes = [(i,j),(h//4,w//4)]
    one = np.s_[i:i+13,j:j+17]
    other = np.s_[h//4:h//4+13,w//4:w//4+17]
    z = r.copy()
    z[one] += 1.6
    two = z.copy()
    two[other] -= .75
    start = r.copy()
    start[other] += 1.6
    alpha = a.copy()
    alpha[one] = .8
    old2,oldx,old,prior = twice(r),motion(r),blur(r),blur(start)
    prev = a*r+b*s
    glow = blur(bright(r))
    sharp = 2*r-old
    weight = blur(a)
    avg = r.mean()
    exposed = r/avg

    def patch(cache,src,fn,ry,rx,hy,hx,count=1):
        dst = cache.copy()
        for top,left in boxes[:count]:
            y0,y1 = max(0,top-ry),min(h,top+13+ry)
            x0,x1 = max(0,left-rx),min(w,left+17+rx)
            yy,xx = max(0,y0-hy),max(0,x0-hx)
            tile = fn(src[yy:y1+hy,xx:x1+hx])
            dst[y0:y1,x0:x1] = tile[y0-yy:y1-yy,x0-xx:x1-xx]
        return dst

    def edit(cache,change):
        dst = cache.copy()
        dst[one] += change
        return dst

    def exposure(local):
        scale = avg+(z[one]-r[one]).sum()/r.size
        if not local:
            return z/scale
        dst = exposed.copy()
        dst[one] = z[one]/scale
        return dst

    def tile(fn,hy,hx,width):
        dst = np.empty_like(r)
        for row in range(0,h,31):
            for col in range(0,w,width):
                yy,xx = max(0,row-hy),max(0,col-hx)
                end,right = min(h,row+31),min(w,col+width)
                piece = fn(r[yy:end+hy,xx:right+hx])
                dst[row:end,col:right] = piece[row-yy:end-yy,col-xx:right-xx]
        return dst

    def wrapped():
        dst = np.empty_like(r)
        for row in range(0,h,31):
            strip = r[np.arange(row-1,min(row+31,h)+1)%h]
            dst[row:row+31] = convolve(strip,kernel,mode='wrap')[1:-1]
        return dst

    def reflect(v):
        return convolve(v,kernel,mode='reflect')

    def anisotropic(v):
        return convolve1d(motion(v),k,axis=0,mode='nearest')

    def opening(v):
        return mx(mn(v,5),5)

    def dilation():
        return mx1(mx1(r,5,axis=1),5,axis=0)

    def erosion():
        return mn1(mn1(r,5,axis=1),5,axis=0)

    sx = np.clip(x-.375,0,w-1)
    sy = np.clip(y+6.75*np.sin(x*.13+t),0,h-1)
    def warp(bounded):
        dst = np.empty_like(r)
        for row in range(0,h,31):
            end = min(row+31,h)
            coords = sy[row:end]
            lo,hi = (int(coords.min()),int(np.ceil(coords.max()))+1) if bounded else (row,end)
            dst[row:end] = map_coordinates(r[lo:hi],(coords-lo,x[row:end]),order=1,mode='nearest')
        return dst

    tasks = [
        (lambda:twice(z),lambda:patch(old2,z,twice,2,2,2,2),lambda:patch(old2,z,twice,1,1,2,2)),
        (lambda:motion(z),lambda:patch(oldx,z,motion,0,4,0,4),lambda:patch(oldx,z,motion,4,0,0,4)),
        (lambda:blur(two),lambda:patch(old,two,blur,1,1,1,1,2),lambda:patch(old,two,blur,1,1,1,1)),
        (lambda:blur(z),lambda:patch(prior,z,blur,1,1,1,1,2),lambda:patch(prior,z,blur,1,1,1,1)),
        (lambda:alpha*r+(1-alpha)*s,lambda:edit(prev,(alpha[one]-a[one])*(r[one]-s[one])),
         lambda:edit(prev,(alpha[one]-a[one])*r[one])),
        (lambda:blur(bright(z)),lambda:glow+blur(bright(z)-bright(r)),lambda:glow+blur(bright(z-r))),
        (lambda:2*z-blur(z),lambda:sharp+2*(z-r)-blur(z-r),lambda:sharp-blur(z-r)),
        (lambda:blur(alpha*r)/blur(alpha),lambda:blur(alpha*r)/(weight+blur(alpha-a)),lambda:blur(alpha*r)/weight),
        (lambda:z/z.mean(),lambda:exposure(False),lambda:exposure(True)),
        (lambda:convolve(r,kernel,mode='wrap'),wrapped,lambda:tile(blur,0,0,w)),
        (lambda:reflect(r),lambda:tile(reflect,1,1,47),lambda:tile(reflect,0,0,47)),
        (lambda:anisotropic(r),lambda:tile(anisotropic,1,4,47),lambda:tile(anisotropic,4,1,47)),
        (lambda:mx(r,5),dilation,lambda:np.maximum(mx1(r,5,axis=0),mx1(r,5,axis=1))),
        (lambda:mn(r,5),lambda:-mx(-r,5),lambda:mx(-r,5)),
        (lambda:opening(r),lambda:tile(opening,4,0,w),lambda:tile(opening,2,0,w)),
        (lambda:mx(r,5)-mn(r,5),lambda:dilation()-erosion(),
         lambda:mx1(mx1(r,5)-mn1(r,5),5,axis=0)-mn1(mx1(r,5)-mn1(r,5),5,axis=0)),
        (lambda:map_coordinates(r,(y,sx),order=1,mode='nearest'),
         lambda:.375*r[:,np.maximum(np.arange(w)-1,0)]+.625*r,lambda:r),
        (lambda:map_coordinates(r,(sy,x),order=1,mode='nearest'),lambda:warp(True),lambda:warp(False)),
        (lambda:a*r+b*(a*s+b*u),lambda:a*r+b*a*s+b*b*u,lambda:a*r+b*a*s),
        (lambda:np.median(np.stack([r,s,u]),axis=0),
         lambda:np.maximum(np.minimum(r,s),np.minimum(np.maximum(r,s),u)),lambda:(r+s+u)/3)]
    editmask = np.zeros_like(r,dtype=bool)
    editmask[one] = editmask[other] = True
    masks = dict(edge=(x<2)|(y<2)|(x>=w-2)|(y>=h-2),partial=(a>0)&(a<1),hdr=r>1,
                 edits=editmask,seams=(y%31<2)|(y%31>=29))
    return tasks,masks,hashlib.sha256(np.stack([r,s,u,a,z,alpha,sy]).tobytes()).hexdigest()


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


records = {p:[] for p in range(209,229)}
timing = {}
for w,h in [(193,129),(384,216)]:
    previous = {}
    for t in range(3):
        tasks,masks,digest = scene(w,h,t)
        for p,paths in enumerate(tasks,209):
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
