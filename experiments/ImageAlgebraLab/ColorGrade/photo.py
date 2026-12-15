"""One-hour D3D12 photographic sequence. Run after phase188/build.ps1."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime,timezone

import numpy as np
from PIL import Image
from audit import grade

here = Path(__file__).resolve().parent
root = here.parents[2]
base = root/'output/ImageAlgebraLab/phase188'
sdk = Path(os.environ['VULKAN_SDK'])/'Bin'
os.environ['PATH'] = os.pathsep.join([str(sdk),str(root/'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64'),os.environ['PATH']])
sources = ['CinematicLooksLab/assets/portrait-2024-1536.jpg','CinematicLooksLab/assets/forest-wild-1536.jpg',
           'GlowLab/assets/cc0-neon-streets-1536.jpg','GlowLab/assets/cc0-street-light-night.jpg']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def prepare():
    photos = []
    for name in sources:
        path = root/'experiments'/name
        digest = sha(path.read_bytes())
        if digest not in (path.parent/'SOURCES.md').read_text(encoding='utf8'):
            raise ValueError(path)
        img = Image.open(path).convert('RGB')
        img.thumbnail((768,768),Image.Resampling.LANCZOS)
        rgb = np.asarray(img,dtype=float)/255
        photos.append((digest,np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)))
    return photos


def compile_looks(work):
    for f in base.glob('*.dxil'):
        if f.name not in ('alu.dxil','alugrade.dxil'):
            shutil.copyfile(f,work/f.name)
    shutil.copyfile(base/'probe.exe',work/'probe.exe')
    for k in range(30):
        src = (here/('Color.hlsl' if k<6 else 'Extended.hlsl')).read_text()
        for file,entry,stem,expr in [('FusedGrade','PairCS','alu','rgb'),('Grade','GradeCS','alugrade','c.rgb')]:
            text = (here.parent/'phase188'/(file+'.hlsl')).read_text()
            token = expr+'*GRADE_GAIN+GRADE_LIFT'
            if text.count(token)!=1:
                raise ValueError(file)
            shader = work/(stem+'.hlsl')
            shader.write_text(src+'\n'+text.replace(token,'correctColor('+expr+',c.a)'),encoding='utf8')
            subprocess.run([sdk/'dxc.exe','-E',entry,'-T','cs_6_0','-O3','-Gis','-DSKIP=1',
                            '-DGRADE=1',f'-DLOOK={k}','-Fo',work/f'{k}-{stem}.dxil',shader],check=True)


def frame(rgb,t):
    h,w = rgb.shape[:2]
    z = np.ones((h,w,4),dtype='<f4')
    if t:
        shift = np.sin((t-1)*np.pi/4)
        offset = 12+int(round(12*shift))
        rgb = np.pad(rgb,((0,0),(24,0),(0,0)),mode='reflect')[:,24-offset:24-offset+w]*2**shift
        z[...,3] = np.clip((np.arange(w)-32)/64,0,1)
    z[...,:3] = rgb*z[...,3:]
    return z


def render(work,w,h):
    log = subprocess.run([work/'probe.exe',str(w),str(h),'10','0','0,8,9','photo'],cwd=work,
                         stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
    (work/'gpu.log').write_bytes(log.stdout)
    log.check_returncode()
    lines = re.sub(r'\x1b\[[0-9;]*m','',log.stdout.decode(errors='replace')).splitlines()
    rows = [line.split()[1:] for line in lines if line.startswith('frame ')]
    if [(int(r[0]),int(r[1])) for r in rows]!=[(j,i) for j in range(2) for i in range(10)]:
        raise ValueError('frame log')
    ms = np.array([r[2:13] for r in rows],float)[:,[0,8,9]]
    if not np.isfinite(ms).all() or ms.min()<=0:
        raise ValueError(ms)
    delta = ms[:,2]-ms[:,1]
    return dict(gpu=next(l for l in lines if l.startswith('gpu ')),median=np.median(ms,0).tolist(),
                p95=np.percentile(ms,95,axis=0).tolist(),saved=float(np.median(delta)),
                rounds=np.median(delta.reshape(2,10),axis=1).tolist(),samples=ms.tolist())


def display(z,bg):
    c = np.clip(z[...,:3]+bg*(1-z[...,3:]),0,1)
    return np.uint8(255*np.where(c<=.0031308,12.92*c,1.055*c**(1/2.4)-.055)+.5)


def audit(work,folder,key,t,k,h,w):
    def load(name):
        return np.fromfile(work/(name+'.bin'),dtype='<f4').reshape(h,w,4)
    a,b,c = map(load,['A','alu_fused','alu_stage'])
    for z in (a,b,c):
        if not np.isfinite(z).all():
            raise ValueError('nonfinite')
    ref = grade(a[...,:3].astype(float),a[...,3:].astype(float),k)
    if not np.isfinite(ref).all():
        raise ValueError('reference')
    err = b[...,:3]-ref
    tol = 2e-5+3e-6*abs(ref)
    over = abs(err)>tol
    history = work/(key+'.npy')
    temporal = None
    if t>1:
        prev,limit = np.load(history)
        diff = abs(err-prev)
        temporal = [float(diff.max()),int((diff>tol+limit).sum())]
    if t:
        np.save(history,np.stack((err,tol)))
    yy,xx = np.ogrid[:h,:w]
    stats = {}
    for region,mask in dict(full=slice(None),transparent=a[...,3]==0,
                            partial=(a[...,3]>0)&(a[...,3]<1),hdr=a[...,:3].max(2)>1,
                            edge=(xx<4)|(yy<4)|(xx>=w-4)|(yy>=h-4),
                            center=np.s_[h//2-64:h//2+64,w//2-64:w//2+64]).items():
        d = abs(err[mask])
        if not d.size:
            continue
        rgb = b[...,:3][mask]
        stats[region] = dict(n=d.size,mae=float(d.mean()),maximum=float(d.max()),rms=float(np.mean(d*d)**.5),
                             over=int(over[mask].sum()),negative=int((rgb<0).sum()),high=int((rgb>1).sum()),
                             delta_y=float(np.mean(abs((rgb-a[...,:3][mask])@np.array([.2126,.7152,.0722])))))
    exact = b.tobytes()==c.tobytes()
    alpha = a[...,3].tobytes()==b[...,3].tobytes()
    neutral = k!=0 or a.tobytes()==b.tobytes()
    if t in (0,3,7):
        pic = Image.fromarray(display(b,0) if not t else np.hstack([display(b,0),display(b,1)]))
        pic.save(folder/f'{key}-{t}.png',compress_level=1)
        pic.crop((w//2-64,h//2-64,w//2+64,h//2+64)).save(folder/f'{key}-{t}-crop.png')
    return dict(regions=stats,exact=exact,alpha=alpha,neutral=neutral,temporal=temporal,
                passed=exact and alpha and neutral and not over.any() and (temporal is None or not temporal[1]),
                digest=sha(b.tobytes()),base_digest=sha(a.tobytes()))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seconds',type=int,default=3600)
    args = parser.parse_args()
    folder = Path(tempfile.mkdtemp(prefix='photos-',dir=base.parent))
    print(folder,flush=True)
    photos = prepare()
    work = folder/'work'
    work.mkdir()
    compile_looks(work)
    hashes = {p.name:sha(p.read_bytes()) for p in [*work.glob('*.dxil'),work/'probe.exe',here/'photo.py',here/'audit.py',here/'extended.py']}
    (folder/'manifest.json').write_text(json.dumps(dict(hashes=hashes,inputs=dict(zip(sources,[p[0] for p in photos])),
                                           start=datetime.now(timezone.utc).isoformat()),indent=2))
    start = time.monotonic()
    previous = {}
    with (folder/'records.jsonl').open('w') as log:
        cycle = 0
        while cycle==0 or time.monotonic()-start<args.seconds:
            t = (cycle-1)%8+1 if cycle else 0
            for photo,(_,rgb) in enumerate(photos):
                z = frame(rgb,t)
                z.tofile(work/'input.bin')
                h,w = z.shape[:2]
                for k in range(30):
                    key = f'{photo}-{k}'
                    for stem in ('alu','alugrade'):
                        shutil.copyfile(work/f'{k}-{stem}.dxil',work/f'{stem}.dxil')
                    timing = render(work,w,h)
                    result = audit(work,folder,key,t,k,h,w)
                    signature = (key,t)
                    result['repeat'] = previous.setdefault(signature,result['digest'])==result['digest']
                    record = dict(cycle=cycle,t=t,photo=photo,k=k,size=[w,h],elapsed=time.monotonic()-start,
                                  input_hash=sha(z.tobytes()),**timing,**result)
                    log.write(json.dumps(record,allow_nan=False)+'\n')
                    log.flush()
                    if not result['passed'] or not result['repeat']:
                        print('review',cycle,key,flush=True)
                print('cycle',cycle,'photo',photo,'elapsed',round(time.monotonic()-start),flush=True)
            cycle += 1


if __name__=='__main__':
    main()
