"""Run from output/ImageAlgebraLab/phase2 after measure.ps1."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def compare(ref, candidate):
    sse = 0.
    peaks = np.zeros(4)
    changed = 0
    seam = edge = hdr = 0.
    h,w = ref.shape[:2]
    x = np.arange(w)[None,:]
    for start in range(0,h,128):
        r = ref[start:start+128]
        y = np.arange(start,start+len(r))[:,None]
        diff = np.abs(np.subtract(r,candidate[start:start+128],dtype=np.float64))
        assert np.isfinite(diff).all()
        peaks = np.maximum(peaks,diff.max(axis=(0,1)))
        sse += np.square(diff[...,:3]).sum()
        changed += np.count_nonzero(diff)
        peak = diff.max(axis=2)
        seam = max(seam,peak[(y%8<=1)|(y%8==7)|(x%8<=1)|(x%8==7)].max(initial=0))
        edge = max(edge,peak[(y<4)|(y>=h-4)|(x<4)|(x>=w-4)].max(initial=0))
        hdr = max(hdr,peak[r[...,:3].max(axis=2)>1].max(initial=0))
    rmse = (sse/(w*h*3))**.5
    return dict(maxRGBA=peaks.tolist(),changed=int(changed),rmseRGB=rmse,
                psnrRGB=20*np.log10(64/rmse) if rmse else 'inf',
                seamMax=seam,edgeMax=edge,outputOverOneMax=hdr)


def reference(w,h,a):
    y,x = np.indices((h,w))
    alpha = (y%5)/4
    src = np.stack((np.where(x==49,64.,-.25),(x+y)%2,4*(x==y),np.ones_like(x)),axis=2)*alpha[...,None]
    b = np.pad(np.maximum(src[...,:3]-src[...,3:],0),((2,2),(2,2),(0,0)),mode="edge")
    g = np.array([1,4,6,4,1])/16
    z = sum(g[i]*g[j]*b[j:j+h,i:i+w] for i in range(5) for j in range(5))
    z = np.maximum((src[...,:3]+.75*z)*[1.2,1.,.8],0)
    out = src.copy()
    np.divide(z*alpha[...,None],z+alpha[...,None],out=out[...,:3],where=alpha[...,None]>0)
    qx = (x-a*np.sin(.017*y+.85)).clip(0,w-1)
    qy = (y-a*np.sin(.011*x+.85)).clip(0,h-1)
    ix,iy = qx.astype(int),qy.astype(int)
    fx,fy = (qx-ix)[...,None],(qy-iy)[...,None]
    s = sum(u*v*src[np.minimum(h-1,iy+j),np.minimum(w-1,ix+i)]
            for i,u in enumerate((1-fx,fx)) for j,v in enumerate((1-fy,fy)))
    return out,sum(s[:,(np.arange(w)+i).clip(0,w-1)] for i in range(-4,5))/9


def run(key,folder=Path("."),cpu=True,last="fFrozen"):
    size,a = key.split("_")
    w,h = map(int,size.split("x"))
    stats = {}
    refs = reference(w,h,int(a)) if cpu and w==257 else None
    for i,group in enumerate((("gRef","gInline","gTile","gSep"),("fRef","fInline","fTile",last))):
        for name in group:
            path = folder/f"{key}_{name}.raw"
            assert path.stat().st_size==w*h*16
            arr = np.memmap(path,"<f4","r",shape=(h,w,4))
            digest = sha(path)
            if name==group[0]:
                base = arr
                assert all(np.isfinite(arr[j:j+128]).all() for j in range(0,h,128))
                if i==0 and cpu:
                    assert all(np.all(arr[j,:,3]==(j%5)/4) for j in range(h))
                if refs is not None:
                    stats[name+"VsCPU"] = compare(refs[i],base)
            identical = name==group[0] or digest==stats[group[0]]["sha256"]
            stats[name]=dict(sha256=digest,identical=identical)
            if not identical:
                stats[name].update(compare(base,arr))
        print(key,group[0],[(n,v["maxRGBA"]) for n,v in stats.items()
                          if n in group and not v["identical"]],flush=True)
    return stats


def timing(path):
    m = {}
    for line in path.read_text().splitlines()[1:]:
        name,_,*data = line.split()
        t = np.asarray(data[:data.index("median")],float)
        assert len(t)==200 and np.isfinite(t).all() and (t>0).all()
        m[name]=[round(float(v),6) for v in (np.median(t),np.sort(t)[189],t.max())]
    assert len(m)==8
    return m


if __name__=="__main__":
    lab = Path(__file__).resolve().parent
    manifest = dict(date="2026-12-13",device="RTX 4070 Ti",driver="32.0.16.1088",
                    backend="Vulkan",fixture="stress v1",frame=17,repetitions=200,warmup=30,
                    compile=list(csv.DictReader(Path("compile.csv").read_text().splitlines())),
                    hashes={p.name:sha(p) for p in [lab/"Effects.hlsl",lab/"generate.py",lab.parent/"probe.cpp",
                            Path("effects.cpp"),*sorted(Path(".").glob("*.spv"))]},runs={})
    for w,h in ((257,131),(3840,2160),(7680,4320)):
        for a in ((0,8,64) if w==257 else (8,64)):
            key = f"{w}x{h}_{a}"
            r = dict(output=run(key))
            if w!=257:
                p = Path(f"long-{w}-{a}.txt")
                r.update(msMedianP95Max=timing(p),timingSHA256=sha(p))
            manifest["runs"][key] = r
    Path("phase2.json").write_text(json.dumps(manifest,indent=2)+"\n",newline="\n")
