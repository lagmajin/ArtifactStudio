"""Reuse the phase 7 metrics with the new dispatch names."""
from pathlib import Path
from math import log10
import json, hashlib, sys, os
import numpy as np
lab=Path(__file__).resolve().parent
base=lab.parent/"phase7"
sys.path.insert(0,str(lab.parent/"phase6"))
from evaluate import read,display,valid_ssim

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def sequence(scene):
    names="reference tile first wide sym lazyFull stable direct buildSym lazy".split()
    stats={}
    x=np.arange(257)[None,:]
    y=np.arange(131)[:,None]
    seams=(x%8==0)|(x%8==7)|(y%8==0)|(y%8==7)
    for name in names:
        same_as={"wide":"first","direct":"first","lazyFull":"first","buildSym":"sym","lazy":"sym"}
        if name in same_as:
            target=same_as[name]
            assert all(digest(Path(f"{name}-{t}.raw"))==digest(Path(f"{target}-{t}.raw")) for t in range(60)),name
            stats[name]=stats[target]
            continue
        peaks=dict(rgb=0.,alpha=0.,display=0.,temporalRGB=0.,temporalAlpha=0.,seamRGB=0.,
                   seamMotion=0.,hdr=0.,translucent=0.,ssimLoss=0.,windowLoss=0.)
        counts=dict(hdr=0,translucent=0)
        history=None
        same=True
        total=0.
        for t in range(60):
            ref=read("reference",t)
            out=read(name,t)
            assert np.isfinite(out).all()
            same &= out.tobytes()==ref.tobytes()
            err=out-ref
            d=np.abs(err)
            rgb=d[...,:3].max(axis=2)
            peaks["rgb"]=max(peaks["rgb"],float(rgb.max()))
            peaks["alpha"]=max(peaks["alpha"],float(d[...,3].max()))
            peaks["seamRGB"]=max(peaks["seamRGB"],float(rgb[seams].max()))
            for key,roi in (("hdr",ref[...,:3].max(axis=2)>1),("translucent",ref[...,3]<.999)):
                counts[key]+=int(roi.sum())
                peaks[key]=max(peaks[key],float(rgb[roi].max(initial=0)))
            total+=np.square(err[...,:3]).sum()
            if history is not None:
                delta=np.abs(err-history)
                peaks["temporalRGB"]=max(peaks["temporalRGB"],float(delta[...,:3].max()))
                peaks["temporalAlpha"]=max(peaks["temporalAlpha"],float(delta[...,3].max()))
                peaks["seamMotion"]=max(peaks["seamMotion"],float(delta[...,:3][seams].max()))
            history=err
            if not rgb.any() and not d[...,3].any(): continue
            for bg in (0,1):
                for scale in (1.,1/64):
                    a,b=display(ref,bg,scale),display(out,bg,scale)
                    peaks["display"]=max(peaks["display"],float(np.abs(a-b).max()))
                    if bg==0 and scale==1:
                        weights=np.array([.2126,.7152,.0722])
                        loss=valid_ssim(a@weights,b@weights)
                        peaks["ssimLoss"]=max(peaks["ssimLoss"],float(loss.mean()))
                        peaks["windowLoss"]=max(peaks["windowLoss"],float(loss.max()))
        rmse=float(np.sqrt(total/(257*131*60*3)))
        stats[name]=dict(identical=same,peaks=peaks,roiCounts=counts,rmse=rmse,
                         psnr=float(20*np.log10(64/rmse)) if rmse else "inf")
        print(scene,name,peaks["rgb"],peaks["temporalRGB"],flush=True)
    assert stats["tile"]["identical"]
    return stats


if "small" in sys.argv:
    for scene in range(5):
        os.chdir(str(scene))
        try:
            stats=sequence(scene)
            for t in range(60):
                assert digest(Path(f"direct-{t}.raw"))==digest(Path(f"first-{t}.raw"))
            Path("quality.json").write_text(json.dumps(stats,indent=2)+"\n",newline="\n")
        finally:
            os.chdir("..")
    sys.exit()

def measured(scene,w,other):
    folder=Path("analytic" if other else str(scene))
    suffix=f"{w}-{scene}" if other else str(w)
    log=folder/f"check-{suffix}.txt"
    timing=folder/f"time-{suffix}.txt"
    scores={}
    for line in log.read_text().splitlines()[1:]:
        _,t,n,m,rgb,a,rms,x,y=line.split()
        assert int(t)==17
        rms=float(rms)
        scores[n]=dict(rgb=float(rgb),alpha=float(a),identical=bool(int(m)),rms=rms,
                       peak=[int(x),int(y)],psnr=20*log10(64/rms) if rms else "inf")
    assert len(scores)==10 and scores["tile"]["identical"]
    assert scores["wide"]==scores["first"]==scores["lazyFull"]
    assert scores["sym"]==scores["buildSym"]==scores["lazy"]
    times={}
    for line in timing.read_text().splitlines()[1:]:
        name,_,*values=line.split()
        t=np.array(values,float)
        assert len(t)==200 and (t>0).all() and np.isfinite(t).all()
        times[name]=[round(float(v),6) for v in (np.median(t),np.sort(t)[189],np.mean(t),t.max())]
    assert scores.keys()==times.keys()
    return dict(check=scores,msMedianP95MeanMax=times,logSHA=digest(log),timingSHA=digest(timing))

doc=dict(date="2026-12-13",backend="Vulkan",gpu="RTX 4070 Ti",warmup=30,samples=200,
         small={},main={},hashes={})
for scene in range(5):
    stats=json.loads(Path(f"{scene}/quality.json").read_text())
    for name,r in stats.items():
        p=r["peaks"]
        r["videoPass"]=p["rgb"]<=2**-10 and p["alpha"]<=2**-20 and p["display"]<=1/255 and max(p["temporalRGB"],p["seamMotion"])<=1.03e-4
    doc["small"][scene]=stats
    print(scene,[(n,round(r["peaks"]["temporalRGB"]*1e6,2),r["videoPass"]) for n,r in stats.items() if n in ("first","sym","lazy","stable")])
    if scene in (0,4): continue
    for w in (3840,7680):
        r=measured(scene,w,False)
        assert r["check"]["first"]==r["check"]["direct"]
        times=r["msMedianP95MeanMax"]
        for n,v in r["check"].items():
            v["eligible"]=stats[n]["videoPass"] and v["rgb"]<=2**-10 and v["alpha"]<=2**-20
        doc["main"][f"{scene}-{w}"]=r
        print(scene,w,*[n+"=%.3f/%.3f"%tuple(times[n][:2]) for n in ("first","wide","sym","stable","direct","buildSym","lazyFull","lazy")])
for p in [lab/"Wide.hlsl",lab/"generate.py",lab/"measure.py",lab/"run.ps1",base/"evaluate.py",base/"collect.py",Path("adaptive.cpp"),*sorted(Path(".").glob("*.spv"))]:
    doc["hashes"][p.name]=digest(p)
Path("results.json").write_text(json.dumps(doc,indent=2,allow_nan=False)+"\n",newline="\n")
