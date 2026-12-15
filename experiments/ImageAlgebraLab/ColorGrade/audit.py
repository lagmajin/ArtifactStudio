"""Numerical comparison and plots of linear RGBA measurement buffers."""
import json
import sys
from pathlib import Path
import numpy as np
from extended import transform
from PIL import Image

weights = np.array([.2126,.7152,.0722])


def grade(rgb,a,k,strength=1.):
    if not k:
        return rgb
    v = np.divide(rgb,a,out=np.zeros_like(rgb),where=a>0)
    if k>=6:
        return (v+strength*(transform(v,k)-v))*a
    if k in (1,5):
        v = (v*2**strength-.18)*(1+.15*strength)+.18
    if k in (2,5):
        v += .4*strength*(v-(v@weights)[...,None])
    if k in (3,5):
        y = v@weights
        angle = np.pi*strength/6
        uv = (v[...,0]-y)+1j*(v[...,2]-y)
        uv *= np.exp(1j*angle)
        v[...,0],v[...,2] = y+uv.real,y+uv.imag
        v[...,1] = (y-.2126*v[...,0]-.0722*v[...,2])/.7152
    if k in (4,5):
        y = v@weights
        high = y>1
        v[high] *= (1+strength*((2-1/y[high])/y[high]-1))[:,None]
    return v*a


def patches():
    rgb = np.array([[0.,0,0],[.18]*3,[1.]*3,[8.]*3,*np.eye(3)])
    a = np.array([0.,1e-5,.5,1.])[:,None,None]
    src = rgb*a
    for k in range(30):
        if not np.allclose(grade(src,a,k,0),src,rtol=0,atol=1e-12):
            raise ValueError('neutral')
        if abs(grade(src,a,k,1e-7)-src).max()>1e-5:
            raise ValueError('continuity')
        if not np.allclose(grade(src,a,k),grade(src,a,k)[-1]*a,atol=1e-12,rtol=0):
            raise ValueError('alpha')


def plot(z):
    panels = []
    for bg in (0,1):
        color = np.maximum(0,z[...,:3]+bg*(1-z[...,3:]))
        panels.append(((color/(1+color))**(1/2.2)*255+.5).astype('u1'))
    return Image.fromarray(np.hstack(panels))


def audit(folder):
    info = json.loads((folder/'gpu.json').read_text())
    k = int(folder.name.split('-')[0])
    w,h = info['size']
    def plane(name):
        path = folder/(name+'.bin')
        if path.stat().st_size!=w*h*16:
            raise ValueError(path)
        return np.memmap(path,dtype='<f4',mode='r',shape=(h,w,4))
    base,fused,stage = map(plane,['A','alu_fused','alu_stage'])
    stats = {}
    diff = alpha = neutral = 0
    lum = change = violation = 0.
    for y in range(0,h,64):
        a,b,c = (z[y:y+64] for z in (base,fused,stage))
        if not all(np.isfinite(z).all() for z in (a,b,c)):
            raise ValueError(folder)
        diff += int((b.view('u4')!=c.view('u4')).sum())
        alpha += int((a[...,3].view('u4')!=b[...,3].view('u4')).sum())
        if k==0:
            neutral += int((a.view('u4')!=b.view('u4')).sum())
        rgb = a[...,:3].astype(float)
        ref = grade(rgb,a[...,3:].astype(float),k)
        if not np.isfinite(ref).all():
            raise ValueError('reference')
        out = b[...,:3]
        change = max(change,float(abs(out-rgb).max()))
        if k==22:
            violation = max(violation,float(np.ptp(out,axis=-1).max()))
        if k==28:
            violation = max(violation,float(-out.min()),float((out-a[...,3:]).max()))
        err = abs(out-ref)
        over = err>2e-5+3e-6*abs(ref)
        lum = max(lum,float(abs((out-rgb)@weights).max()))
        yy,xx = np.ogrid[y:y+len(a),:w]
        for name,mask in dict(full=slice(None),edge=(xx<4)|(xx>=w-4)|(yy<4)|(yy>=h-4),
                              negative=rgb.min(2)<0,hdr=rgb.max(2)>1,transparent=a[...,3]==0,
                              partial=(a[...,3]>0)&(a[...,3]<1)).items():
            s = stats.setdefault(name,dict(n=0,maximum=0.,squares=0.,over=0,low=None,high=None))
            d = err[mask]
            if d.size:
                pixels = out[mask]
                s['n'] += d.size
                s['maximum'] = max(s['maximum'],float(d.max()))
                s['squares'] += float((d*d).sum())
                s['over'] += int(over[mask].sum())
                s['low'] = float(pixels.min()) if s['low'] is None else min(s['low'],float(pixels.min()))
                s['high'] = float(pixels.max()) if s['high'] is None else max(s['high'],float(pixels.max()))
    for s in stats.values():
        total = s.pop('squares')
        s['rms'] = (total/s['n'])**.5 if s['n'] else None
    ok = not (diff or alpha or neutral or stats['full']['over']) and (k not in (2,3) or lum<=2e-5)
    ok = ok and violation<=2e-5 and (k==0 or change>0)
    report = dict(passed=ok,bit_diff=diff,alpha_diff=alpha,neutral_diff=neutral,
                  max_change=change,violation=violation,
                  max_luma_change=lum,regions=stats,speed_candidate=ok and min(info['rounds'])>0)
    (folder/'audit.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    plot(fused[:128,:256]).save(folder/'crop.png')
    plot(fused[::w//320,::w//320]).save(folder/'overview.png')
    print(folder.name,ok,stats['full'],diff,alpha,lum,info['rounds'],flush=True)
    return ok


if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    patches()
    run = Path(sys.argv[1])
    folders = sorted(p.parent for p in run.glob('*/gpu.json'))
    expected = ({f'{k}-3840' for k in range(6,30)} | {'15-7680','16-7680','28-7680'}
                if '--extended' in sys.argv else {f'{k}-3840' for k in range(6)} | {'5-7680'})
    if {f.name for f in folders} != expected:
        raise SystemExit('Incomplete measurements')
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(audit,folders))
    if not all(results):
        raise SystemExit('Failed numerical comparisons')
