"""Display-only alternatives. Run after the long photo campaign to avoid GPU contention."""
from datetime import datetime,timezone
import json
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from photo import base, here, prepare, frame, render, display, sha, sdk, subprocess, shutil
from audit import grade, weights


def reference(a,k):
    alpha = a[...,3:].astype(float)
    rgb = a[...,:3].astype(float)
    v = np.divide(rgb,alpha,out=np.zeros_like(rgb),where=alpha>0)
    if k in (0,5,16,28):
        return grade(rgb,alpha,k)
    if k in (30,31,35):
        v = grade(v,np.ones_like(alpha),16 if k==35 else 5)
        if k==30:
            return np.clip(v,0,1)*alpha
    else:
        v *= 2**.3
        y = (v@weights)[...,None]
        x = np.maximum(0,y-.75)
        v *= (.75+x/(1+4*x))/np.maximum(y,.75)
        adjust = .12
        if k==33:
            adjust *= 1-np.clip(3*(v[...,0:1]-v[...,1:].max(-1,keepdims=True)),0,1)
        v += adjust*(v-(v@weights)[...,None])
        if k==34:
            return np.maximum(v,0)*alpha/np.maximum(1,v.max(-1,keepdims=True))
    y = (v@weights)[...,None]
    d = v-y
    l = y.clip(0,1)
    top = np.maximum(1e-15,1-l)
    bottom = np.maximum(1e-15,l)
    usage = np.maximum(d.max(-1,keepdims=True)/top,-d.min(-1,keepdims=True)/bottom)
    scale = 1/np.maximum(1,usage)
    if k==33:
        m = usage>.8
        excess = usage[m]-.8
        scale[m] = (.8+excess/(1+5*excess))/usage[m]
    result = l+d*scale
    return np.where((l==0)|(l==1),l,result).clip(0,1)*alpha


def metrics(a,b,p):
    alpha = a[...,3]
    valid = alpha>=.001
    inp,out = [im[...,:3].astype(float)/np.maximum(.001,alpha[...,None]) for im in (a,b)]
    y0,y = inp@weights,out@weights
    s,t = [v[...,[0,2]]-l[...,None] for v,l in [(inp,y0),(out,y)]]
    usable = (np.linalg.norm(s,axis=2)>.02)&(np.linalg.norm(t,axis=2)>.02)
    angle = np.degrees(np.arctan2(abs(s[...,0]*t[...,1]-s[...,1]*t[...,0]),(s*t).sum(2)))
    image = display(np.dstack((out,np.ones_like(y))),0)
    grad = np.hypot(*np.gradient(y))
    masks = dict(full=valid,partial=valid&(alpha<1),hdr=valid&(inp.max(2)>1))
    if p==0:
        rect = np.zeros_like(valid)
        rect[147:208,345:408] = True
        masks['face'] = rect&valid
    regions = {}
    for label,m in masks.items():
        if not m.any():
            continue
        delta = angle[m&usable]
        codes = image[m]
        data = out[m]
        regions[label] = dict(count=int(m.sum()),out_of_range=float(((data<0)|(data>1)).mean()),
                              black=float((codes==0).all(1).mean()),white=float((codes==255).all(1).mean()),
                              median_y=float(np.median(y[m])),gradient=float(np.mean(grad[m])),
                              angle_count=len(delta),angle=np.percentile(delta,[50,95]).tolist() if len(delta) else None)
    return regions


def compile_case(work,k,code=None):
    source = 'Gamut.hlsl' if k>=30 else ('Color.hlsl' if k<6 else 'Extended.hlsl')
    if code is None:
        code = (here/source).read_text()
    for file,entry,stem,expr in [('FusedGrade','PairCS','alu','rgb'),('Grade','GradeCS','alugrade','c.rgb')]:
        text = (here.parent/'phase188'/(file+'.hlsl')).read_text()
        token = expr+'*GRADE_GAIN+GRADE_LIFT'
        if text.count(token)!=1:
            raise ValueError(file)
        shader = work/(stem+'.hlsl')
        shader.write_text(code+'\n'+text.replace(token,'correctColor('+expr+',c.a)'),encoding='utf8')
        subprocess.run([sdk/'dxc.exe','-E',entry,'-T','cs_6_0','-O3','-Gis','-DSKIP=1',
                        '-DGRADE=1',f'-DLOOK={k}','-Fo',work/f'{stem}.dxil',shader],check=True)


def main():
    folder = Path(tempfile.mkdtemp(prefix='gamut-',dir=base.parent))
    print(folder,flush=True)
    photos = prepare()
    work = folder/'work'
    work.mkdir()
    for f in base.glob('*.dxil'):
        shutil.copyfile(f,work/f.name)
    shutil.copyfile(base/'probe.exe',work/'probe.exe')
    baselines = {}
    with (folder/'summary.jsonl').open('w') as stream:
        for k in [0,5,16,28,30,31,32,33,34,35]:
            compile_case(work,k)
            hashes = {f.name:sha(f.read_bytes()) for f in [work/'probe.exe',*work.glob('*.dxil'),here/'gamut.py',here/'Gamut.hlsl']}
            for p,(digest,rgb) in enumerate(photos):
                for t in (0,3,7):
                    z = frame(rgb,t)
                    h,w = z.shape[:2]
                    z.tofile(work/'input.bin')
                    info = render(work,w,h)
                    a,b,c = [np.fromfile(work/(name+'.bin'),dtype='<f4').reshape(h,w,4)
                             for name in ('A','alu_fused','alu_stage')]
                    if baselines.setdefault((p,t),sha(a.tobytes()))!=sha(a.tobytes()):
                        raise ValueError('unmatched input')
                    ref = reference(a,k)
                    err = abs(b[...,:3]-ref)
                    if not np.isfinite(err).all():
                        raise ValueError('nonfinite')
                    over = int((err>2e-5+3e-6*abs(ref)).sum())
                    violation = max(0.,float(-b[...,:3].min()),float((b[...,:3]-b[...,3:]).max()))
                    exact = b.tobytes()==c.tobytes()
                    alpha = a[...,3].tobytes()==b[...,3].tobytes()
                    passed = exact and alpha and not over and (k<30 or violation<=2e-5)
                    rec = dict(k=k,p=p,t=t,source=digest,hashes=hashes,utc=datetime.now(timezone.utc).isoformat(),
                               passed=passed,over=over,maximum=float(err.max()),rms=float(np.mean(err**2)**.5),
                               exact=exact,alpha=alpha,violation=violation,metrics=metrics(a,b,p),**info)
                    stream.write(json.dumps(rec,allow_nan=False)+'\n')
                    stream.flush()
                    if not passed:
                        print('review',k,p,t,over,exact,alpha,violation,flush=True)
                    pic = Image.fromarray(display(b,0) if not t else np.hstack([display(b,0),display(b,1)]))
                    pic.save(folder/f'{p}-{k}-{t}.png',compress_level=1)
                    if p==0:
                        pic.crop((310,95,457,252)).save(folder/f'face-{k}-{t}.png')
            print('completed',k,flush=True)


if __name__=='__main__':
    main()
