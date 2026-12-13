from pathlib import Path
import hashlib
import json
from math import log10
import sys
import numpy as np
import scipy

lab=Path(__file__).resolve().parent
sys.path.insert(0,str(lab.parent))
from detail import valid_ssim

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(name,t):
    return np.fromfile(f"{name}-{t}.raw","<f4").reshape(131,257,4).astype(np.float64)

def display(c,bg,scale):
    x=np.clip((c[...,:3]+bg*(1-c[...,3:]))*scale,0.,1.)
    return np.where(x<=.0031308,12.92*x,1.055*x**(1/2.4)-.055)

def quality(name):
    peaks=dict(rgb=0.,alpha=0.,temporalRGB=0.,temporalAlpha=0.,hdr=0.,lowAlpha=0.,
               fine=0.,ramp=0.,display=0.,ssimLoss=0.,windowLoss=0.)
    sums=0.
    count=0
    roiCounts={k:0 for k in ("hdr","lowAlpha","fine","ramp")}
    history=None
    identical=True
    worst={}
    for t in range(60):
        ref=read("reference",t)
        v=read(name,t)
        assert np.isfinite(v).all()
        identical &= ref.tobytes()==v.tobytes()
        residual=v-ref
        e=np.abs(residual)
        rgb=e[...,:3].max(axis=2)
        sums+=np.square(e[...,:3]).sum()
        count+=rgb.size*3
        peaks["rgb"]=max(peaks["rgb"],float(rgb.max()))
        peaks["alpha"]=max(peaks["alpha"],float(e[...,3].max()))
        y,x=np.indices(rgb.shape)
        sx=(x-3*t-5*((y&8)!=0))%257
        sy=(y-t)%131
        masks=dict(hdr=ref[...,:3].max(axis=2)>1,lowAlpha=(ref[...,3]>0)&(ref[...,3]<.15),
                   fine=(sx%113==sy%113)&(sy%128>=12),ramp=(ref[...,3]>=.15)&(ref[...,3]<.70))
        for k,mask in masks.items():
            roiCounts[k]+=int(mask.sum())
            peaks[k]=max(peaks[k],float(rgb[mask].max(initial=0)))
        if history is not None:
            delta=np.abs(residual-history)
            peaks["temporalRGB"]=max(peaks["temporalRGB"],float(delta[...,:3].max()))
            peaks["temporalAlpha"]=max(peaks["temporalAlpha"],float(delta[...,3].max()))
        history=residual
        if not e.any(): continue
        for bg in (0,1):
            for scale in (1.,1/64):
                a=display(ref,bg,scale)
                b=display(v,bg,scale)
                diff=np.abs(a-b)
                high=float(diff.max())
                if high>peaks["display"]:
                    peaks["display"]=high
                    y,x,ch=map(int,np.unravel_index(diff.argmax(),diff.shape))
                    worst=dict(t=t,x=x,y=y,channel=ch,background=bg,scale=scale)
                if not bg and scale==1:
                    luma=np.array([.2126,.7152,.0722])
                    loss=valid_ssim(a@luma,b@luma)
                    peaks["ssimLoss"]=max(peaks["ssimLoss"],float(loss.mean()))
                    peaks["windowLoss"]=max(peaks["windowLoss"],float(loss.max()))
    assert min(roiCounts.values())>0
    rms=float((sums/count)**.5)
    return dict(peaks=peaks,identical=identical,displayWorst=worst,roiCounts=roiCounts,
                rms=rms,psnr=20*log10(64/rms) if rms else "inf")


def checks(w):
    p=Path(f"check-{w}.txt")
    modes={}
    for line in p.read_text().splitlines()[1:]:
        _,t,name,same,rgb,alpha,rms,x,y=line.split()
        rms=float(rms)
        modes.setdefault(name,[]).append(dict(t=int(t),identical=bool(int(same)),rgb=float(rgb),
            alpha=float(alpha),rms=rms,psnr=20*log10(64/rms) if rms else "inf",xy=[int(x),int(y)]))
    assert len(modes)==9
    assert all(len(rows)==(60 if w==257 else 1) for rows in modes.values())
    assert all(r["identical"] for r in modes["tile"])
    if "halfSep" in modes:
        assert modes["halfSep"]==modes["convertSep"]
    else:
        assert modes["half"]==modes["convertHalf"]
    return modes


def timing(w):
    p=Path(f"time-{w}.txt")
    metrics={}
    for line in p.read_text().splitlines()[1:]:
        name,_,*vals=line.split()
        t=np.array(vals,float)
        assert t.size==200 and np.isfinite(t).all() and (t>0).all()
        metrics[name]=[round(float(v),6) for v in (np.median(t),np.sort(t)[189],t.mean(),t.max())]
    assert len(metrics)==9
    return metrics


if __name__=="__main__":
    small=checks(257)
    doc=dict(date="2026-12-13",gpu="RTX 4070 Ti",backend="Vulkan",driver="32.0.16.1088",
             warmup=30,repetitions=200,numpy=np.__version__,scipy=scipy.__version__,
             small={},large={},hashes={})
    for name,rows in small.items():
        stats=quality(name)
        assert stats["identical"]==all(r["identical"] for r in rows)
        assert abs(stats["peaks"]["rgb"]-max(r["rgb"] for r in rows))<1e-9
        doc["small"][name]=stats
        print(name,stats["peaks"],flush=True)
    for w in (3840,7680):
        doc["large"][w]=dict(check={k:v[0] for k,v in checks(w).items()},msMedianP95MeanMax=timing(w))
    extra=[lab/"Controls.hlsl",lab/"controls.py",Path("controls.cpp"),*Path(".").glob("hdr-*.txt")] if "edge" in small else [Path("relax.cpp")]
    for p in [lab/"Relax.hlsl",lab/"generate.py",lab/"evaluate.py",lab.parent/"phase5"/"Temporal.hlsl",
              lab.parent/"phase5"/"Joint.hlsl",*extra,*Path(".").glob("*.spv"),
              *Path(".").glob("check-*.txt"),*Path(".").glob("time-*.txt")]:
        doc["hashes"][p.name]=digest(p)
    Path("metrics.json").write_text(json.dumps(doc,indent=2)+"\n",newline="\n")
