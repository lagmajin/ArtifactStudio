"""CPU image algebra, phases 229 through 260."""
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
                           minimum_filter as mn, map_coordinates,
                           sobel, correlate1d, laplace, median_filter, uniform_filter)
from PIL import Image

here = Path(__file__).resolve().parent
root = here.parents[2] / 'output/ImageAlgebraLab/cpu229_260'
root.mkdir(parents=True, exist_ok=True)

k = np.array([.25,.5,.25])
kernel = np.outer(k,k)


def blur(z):
    return convolve(z,kernel,mode='nearest')


def twice(z):
    return blur(blur(z))



def update(cache,src,boxes,radius=2):
    h,w = src.shape
    dst = cache.copy()
    for y,x,dy,dx in boxes:
        i,j = max(0,y-radius),max(0,x-radius)
        end,right = min(h,y+dy+radius),min(w,x+dx+radius)
        a,b = max(0,i-2),max(0,j-2)
        dst[i:end,j:right] = twice(src[a:end+2,b:right+2])[i-a:end-a,j-b:right-b]
    return dst


def bounds(boxes):
    i,j = min(b[0] for b in boxes),min(b[1] for b in boxes)
    return [(i,j,max(y+h for y,x,h,w in boxes)-i,max(x+w for y,x,h,w in boxes)-j)]


def measure(fn):
    start = time.perf_counter_ns()
    z = fn()
    return z,(time.perf_counter_ns()-start)/1e6


def benchmark(pair, first):
    stats = []
    times = [[] for _ in pair]
    for j in range(10):
        for idx in range(len(pair)):
            i = (idx+j)%len(pair)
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


def sweep():
    h,w = 1080,1920
    y,x = np.ogrid[:h,:w]
    src = np.sin(x*.11+y*.13)+4*(x%29==0)
    cache = twice(src)
    cases = {}
    for p in (2,10,25,50,70,85,95,100):
        dy,dx = h*p//100,w*p//100
        cases[f'center{p}'] = [((h-dy)//2,(w-dx)//2,dy,dx)]
    cases['horizontal'] = [(500,0,9,w)]
    cases['vertical'] = [(0,900,h,16)]
    for n in (1,4,16,32,64):
        cases[f'strokes{n}'] = [((k*257)%(h-13),(k*421)%(w-17),13,17) for k in range(n)]
    results = {}
    for name,boxes in cases.items():
        edited = src.copy()
        for i,j,dy,dx in boxes:
            edited[i:i+dy,j:j+dx] += .75
        paths = (lambda:twice(edited),lambda:update(cache,edited,boxes),
                 lambda:update(cache,edited,bounds(boxes)))
        ref,rt = measure(paths[0])
        first = [rt]
        errors = []
        for fn in paths[1:]:
            z,ms = measure(fn)
            errors.append(float(np.max(abs(z-ref))))
            first.append(ms)
        if not max(errors)<=1e-10:
            raise ValueError((name,errors))
        stats = benchmark(paths,first)
        results[name] = dict(boxes=boxes,errors=errors,timing=stats)
        print(name,*(f"{v['median_ms']:.3f}/{v['p95_ms']:.3f}" for v in stats),flush=True)
    (out/'sweep.json').write_text(json.dumps(results,allow_nan=False,indent=2),encoding='utf-8')


def scene(w,h,t):
    y,x = np.indices((h,w))
    def frame(j):
        return x/w+y/h-.35+4*((x+2*j)%29==0)+2*((y+j)%31==0)+.4*np.sin((x+y+j)*.37)
    r,s,u = [frame(j) for j in (t,t-1,t-2)]
    a = ((x+y)%43)/42
    b = 1-a
    clip = lambda v: np.clip(v,0,1)
    c,d,e = clip(r),clip(s),clip(u)
    rgb = np.stack([c,d,e],axis=2)
    bg = np.stack([e,c,d],axis=2)
    alpha = a[...,None]
    weights = np.array([.2126,.7152,.0722])
    p = a*c
    def key(v):
        return v*v*(3-2*v)
    v = (d-.2)/.6
    dist = c*c+(d-1)**2+e*e
    safe = np.where(b==0,1,b)
    i,j = [(0,0),(h//2,w//2),(h-20,w-25)][t]
    rect = (i,j,13,17)
    single = [rect]
    line = [(0,j,h,3)]
    many = [rect,(h//4,w//4,13,17)]
    overlap = [rect,(i+4,j+5,13,17)]
    def paint(boxes,add=True):
        z = r.copy()
        for row,col,dy,dx in boxes:
            loc = np.s_[row:row+dy,col:col+dx]
            z[loc] = (z[loc] if add else r[loc])+.75
        return z
    z,bar,marks,both = map(paint,[single,line,many,overlap])
    wrong = paint(overlap,False)
    old = twice(r)
    loc = np.s_[i:i+13,j:j+17]
    mask = np.ones_like(a)
    mask[loc] = .25
    prev = a*r+b*s
    def erase(restore):
        out = prev.copy()
        out[loc] *= .25
        if restore:
            out[loc] += .75*s[loc]
        return out
    def shift(v):
        return np.roll(v,3,axis=1)
    moved = [(i,j+3,13,17)]
    shadow = twice(shift(r))
    shifted = shift(z)
    def gain(v):
        return v/(2+v.mean(axis=1,keepdims=True))
    norm = gain(r)
    def rows(full):
        out = norm.copy()
        region = np.s_[i:i+13,:] if full else loc
        out[region] = gain(z[region])
        return out
    def parameter():
        out = old.copy()
        out[loc] *= 2
        return out
    def unpremul():
        return np.divide(p,a,out=np.zeros_like(p),where=a>0)
    def grad(axis):
        smooth = correlate1d(r,[1,2,1],axis=1-axis,mode='nearest')
        return correlate1d(smooth,[-1,0,1],axis=axis,mode='nearest')
    def second(axis):
        return correlate1d(r,[1,-2,1],axis=axis,mode='nearest')
    def box(mode):
        tmp = np.pad(r,2,mode=mode)
        for axis in (1,0):
            prefix = np.pad(tmp.cumsum(axis),((0,0),(1,0)) if axis else ((1,0),(0,0)))
            tmp = prefix[:,5:]-prefix[:,:-5] if axis else prefix[5:]-prefix[:-5]
        return tmp/25
    avg = lambda z: uniform_filter(z,3,mode='nearest')
    def cov():
        ar,as_ = avg(r),avg(s)
        rr,ss = np.pad(r,1,mode='edge'),np.pad(s,1,mode='edge')
        return sum((rr[k:k+h,l:l+w]-ar)*(ss[k:k+h,l:l+w]-as_)
                   for k in range(3) for l in range(3))/9
    binary = (r>.7).astype(float)
    votes = lambda: convolve(binary,np.ones((3,3)),mode='nearest')
    def up(z):
        return z.repeat(2,0).repeat(2,1)[:h,:w]
    padded = np.pad(r,((0,h%2),(0,w%2)),mode='edge')
    low = r[::2,::2]
    fy,fx = y/2,x/2
    def interpolate():
        a0 = low[:,x[0]//2]
        a1 = low[:,np.minimum(x[0]//2+1,low.shape[1]-1)]
        mid = a0+(a1-a0)*(fx[0]%1)
        lo = mid[y[:,0]//2]
        hi = mid[np.minimum(y[:,0]//2+1,len(mid)-1)]
        return lo+(hi-lo)*(fy%1)
    def pan(v):
        tmp = shift(v)
        tmp[:,:3] = v[:,:1]
        return tmp
    derivative = lambda z: correlate1d(z,[-1,0,1],axis=1,mode='nearest')
    previous = s-u
    lower,upper = np.minimum(s,u),np.maximum(s,u)
    def hold():
        q = s
        for _ in range(3):
            q = .3*r+.7*q
        return q
    def med(r,s,u):
        return np.maximum(np.minimum(r,s),np.minimum(np.maximum(r,s),u))
    tasks = [
        (lambda:twice(z),lambda:update(old,z,single),lambda:update(old,z,single,0)),
        (lambda:twice(bar),lambda:update(old,bar,line),lambda:update(old,bar,[(0,j,h//2,3)])),
        (lambda:twice(marks),lambda:update(old,marks,bounds(many)),lambda:update(old,marks,many[-1:])),
        (lambda:twice(both),lambda:update(old,both,overlap),lambda:update(old,wrong,overlap)),
        (lambda:mask*a*r+(1-mask*a)*s,lambda:erase(True),lambda:erase(False)),
        (lambda:twice(shift(z)),lambda:update(shadow,shifted,moved),lambda:update(shadow,shifted,single)),
        (lambda:twice(2*r),lambda:2*old,parameter),
        (lambda:gain(z),lambda:rows(True),lambda:rows(False)),
        (lambda:np.where(a>0,c,0),unpremul,lambda:p/(a+.001)),
        (lambda:(alpha*rgb+(1-alpha)*bg)[...,::-1],
         lambda:alpha*rgb[...,::-1]+(1-alpha)*bg[...,::-1],lambda:alpha*rgb[...,::-1]+(1-alpha)*bg),
        (lambda:a*(rgb@weights),lambda:(alpha*rgb)@weights,lambda:a*((alpha*rgb)@weights)),
        (lambda:np.minimum(d,np.maximum(c,e)),lambda:d-np.maximum(d-np.maximum(c,e),0),lambda:np.maximum(c,e)),
        (lambda:key(clip(v)),lambda:3*clip(v)**2-2*clip(v)**3,lambda:key(v)),
        (lambda:(np.sqrt(dist)<.45)*1.,lambda:(dist<.45**2)*1.,lambda:(dist<.45)*1.),
        (lambda:np.where(b==0,1,clip(c/safe)),lambda:np.where(b<=c,1,c/safe),lambda:clip(c/np.maximum(b,.1))),
        (lambda:np.where(d<.5,2*c*d,1-2*(1-c)*(1-d)),
         lambda:np.where(d<.5,2*c*d,2*(c+d-c*d)-1),lambda:np.where(c<.5,2*c*d,1-2*(1-c)*(1-d))),
        (lambda:sobel(r,axis=1,mode='nearest'),lambda:grad(1),lambda:grad(0)),
        (lambda:laplace(r,mode='nearest'),lambda:second(0)+second(1),
         lambda:convolve(r,np.ones((3,3)),mode='nearest')-9*r),
        (lambda:uniform_filter(r,5,mode='nearest'),lambda:box('edge'),lambda:box('constant')),
        (cov,lambda:avg(r*s)-avg(r)*avg(s),lambda:avg((r-avg(r))*(s-avg(s)))),
        (lambda:median_filter(binary,3,mode='nearest'),lambda:(votes()>=5)*1.,lambda:(votes()>=4)*1.),
        (lambda:binary-mn(binary,3),lambda:binary+mx(1-binary,3)-1,lambda:mx(binary,3)-binary),
        (lambda:up(padded.reshape((h+1)//2,2,(w+1)//2,2).mean((1,3))),
         lambda:up(uniform_filter(padded,2,mode='nearest')[1::2,1::2]),lambda:up(low)),
        (lambda:map_coordinates(low,(fy,fx),order=1,mode='nearest'),interpolate,lambda:up(low)),
        (lambda:r[:,np.maximum(x[0]-3,0)],lambda:pan(r),lambda:shift(r)),
        (lambda:derivative(r[:,::-1]),lambda:-derivative(r)[:,::-1],lambda:derivative(r)[:,::-1]),
        (lambda:r-s,lambda:previous+(r-2*s+u),lambda:r-u),
        (lambda:np.stack([r,s,u]).var(0),lambda:((r-s)**2+(s-u)**2+(r-u)**2)/9,
         lambda:((r-s)**2+(s-u)**2+(r-u)**2)/6),
        (lambda:np.clip(r,lower,upper),lambda:np.minimum(np.maximum(r,lower),upper),lambda:np.minimum(r,upper)),
        (lambda:.5*(r+map_coordinates(s,(y,x-3),order=0,mode='nearest')),lambda:.5*(r+pan(s)),lambda:.5*(r+s)),
        (hold,lambda:(1-.7**3)*r+.7**3*s,lambda:.3*r+.7*s),
        (lambda:med(c**.85,d**.85,e**.85),lambda:med(c,d,e)**.85,lambda:((c+d+e)/3)**.85)]
    masks = dict(edge=(x<2)|(y<2)|(x>=w-2)|(y>=h-2),partial=(a>0)&(a<1),hdr=r>1,edit=mask<1)
    return tasks,masks,hashlib.sha256(np.stack([r,s,u,a,z]).tobytes()).hexdigest()


def metrics(d):
    return dict(n=d.size,maximum=float(d.max()),rms=float(np.mean(d*d)**.5),
                p99=float(np.percentile(d,99)),over=int((d>1e-10).sum()))


def summary(img):
    return [float(img.min()),float(img.mean()),float(img.max())]


def preview(z):
    if z.ndim==2:
        z = np.repeat(z[...,None],3,axis=-1)
    return np.uint8(np.clip(z,0,1)*255+.5)


if __name__ == '__main__':
    out = Path(tempfile.mkdtemp(dir=root))
    print(out,flush=True)
    records = {p:[] for p in range(229,261)}
    timing = {}
    for w,h in [(193,129),(384,216)]:
        previous = {}
        for t in range(3):
            tasks,masks,digest = scene(w,h,t)
            for p,paths in enumerate(tasks,229):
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


    sweep()
