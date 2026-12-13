from pathlib import Path
import json
import hashlib
from math import log10
import numpy as np
from functools import lru_cache


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


@lru_cache(maxsize=8)
def spatial(t,gain,warp,dynamic):
    y,x=np.indices((131,257))
    u=(x-3*t-5*warp*((y&8)!=0))%257
    v=(y-t)%131
    a=(v%5)/4
    rgb=np.stack([np.where(u==49,64.,-.25),(u+v)%2,4*(u==v)],axis=2)*a[...,None]*gain
    if dynamic:
        for i in range(32):
            rgb+=.02*a[...,None]*np.sin(rgb*2.5+.071*t+i*.25)
    z=np.concatenate([rgb,a[...,None]],axis=2)
    g=np.array([1,4,6,4,1])/16
    for axis in (0,1):
        z=sum(weight*np.roll(z,i-2,axis) for i,weight in enumerate(g))
    return z


def timing(p):
    result={}
    for line in p.read_text().splitlines()[1:]:
        mode,_,*values=line.split()
        t=np.array(values,dtype=float)
        assert len(t)==200 and np.isfinite(t).all() and (t>0).all()
        result[mode]=[round(float(v),6) for v in (np.median(t),np.sort(t)[189],t.mean(),t.max())]
    return dict(msMedianP95MeanMax=result,sha256=sha(p))


def check(path,w,tag):
    p=path/f"check-{w}.txt"
    modes={}
    errors=[]
    cpuPeak=0.
    deltaPeak=0.
    old=None
    hashes=[]
    for line in p.read_text().splitlines()[1:]:
        _,step,t,rev,cut,warp,hit,base,mode,match,rgb,alpha,rms,x,y=line.split()
        step,t,rev,cut,warp,hit,base,match=map(int,(step,t,rev,cut,warp,hit,base,match))
        rgb,alpha,rms=map(float,(rgb,alpha,rms))
        if mode=="reference" and w==257:
            file=path/f"ref-{step}.raw"
            hashes.append(sha(file))
            actual=np.fromfile(file,dtype="<f4").reshape(131,257,4)
            gain=1. if rev==1 else (float(np.float32(.73)) if tag=="joint" else .75)
            expected=sum(weight*spatial(max(t-i,cut),gain,warp,tag in ("dynamic","seed","compact"))
                         for i,weight in enumerate((.5,.25,.25)))
            residual=actual-expected
            cpuPeak=max(cpuPeak,float(np.abs(residual).max()))
            if old is not None and step<60:
                deltaPeak=max(deltaPeak,float(np.abs(residual-old).max()))
            old=residual
        if mode=="ring":
            assert hit==int(step in (list(range(1,60))+[61,64,66,67,69,71]) if w==257 else step in (1,2))
        r=modes.setdefault(mode,dict(count=0,matched=0,peakRGB=0.,peakAlpha=0.))
        r["count"]+=1
        r["matched"]+=match
        r["peakRGB"]=max(r["peakRGB"],rgb)
        r["peakAlpha"]=max(r["peakAlpha"],alpha)
        if not match:
            assert mode in ("stale","first") or (warp and mode in ("basis","basisCold","joint")),line
            errors.append(dict(mode=mode,index=step,t=t,revision=rev,cut=cut,warp=warp,rgb=rgb,
                               alpha=alpha,rmseRGB=rms,psnrRGB=20*log10(64/rms) if rms else "inf",
                               xy=[int(x),int(y)]))
    count=72 if w==257 else 5
    required={"reference","tile","ring"}
    if tag in ("base","joint"): required.update(("basis","basisCold"))
    required.update(("first","joint") if tag=="joint" else ("seed" if tag in ("seed","compact") else "ringCold",))
    if tag=="base": required.add("inline")
    assert all(modes[name]["count"]==count for name in required)
    out=dict(modes=modes,errors=errors,sha256=sha(p))
    if w==257:
        out.update(cpuMax=cpuPeak,cpuResidualDelta=deltaPeak,refHashes=hashes)
    return out


if __name__=="__main__":
    lab=Path(__file__).resolve().parent
    doc=dict(date="2026-12-13",device="RTX 4070 Ti",driver="32.0.16.1088",backend="Vulkan",
             warmup=30,repetitions=200,fixture="stress v1, source frame 17, periodic")
    paths=[lab/"Temporal.hlsl",lab/"Joint.hlsl",lab/"History.hpp",lab/"sequence.inc",
           lab/"descriptors.inc",lab.parent/"probe.cpp",Path("temporal.cpp"),Path("joint/joint.cpp"),
           Path("dynamic/dynamic.cpp"),Path("dynamic/dynamic.hlsl"),Path("seed/seed.cpp"),
           Path("seed/seed.hlsl"),Path("compact/compact.cpp"),Path("compact/compact.hlsl"),
           *sorted(Path(".").glob("**/*.spv"))]
    doc["hashes"]={p.name if p.is_absolute() else p.as_posix():sha(p) for p in paths}
    for tag in ("base","joint","dynamic","seed","compact"):
        folder=Path("." if tag=="base" else tag)
        doc[tag]={}
        for w in (257,3840,7680):
            row=check(folder,w,tag)
            if w!=257:
                row["timing"]=timing(folder/f"time-{w}.txt")
                print(tag,w,row["timing"]["msMedianP95MeanMax"])
            else:
                print(tag,w,row["cpuMax"],row["cpuResidualDelta"])
            doc[tag][w]=row
    assert doc["seed"][257]["refHashes"]==doc["dynamic"][257]["refHashes"]
    assert doc["compact"][257]["refHashes"]==doc["seed"][257]["refHashes"]
    for w in (257,3840,7680):
        mixed=Path("compact/mixed.txt" if w==257 else f"compact/mixed-{w}.txt")
        rows=[l.split() for l in mixed.read_text().splitlines()[1:]]
        samples=[r for r in rows if r[8]=="ring"]
        assert len(samples)==30 and all(int(r[6])==int(i%10!=0) and int(r[9])==1
                                        and int(r[2])==i+17*(i//10) for i,r in enumerate(samples))
        assert all(int(r[9])==1 for r in rows if r[8]!="stale")
        doc["compact"][w]["mixed"]=dict(samples=len(samples),matched=30,sha256=sha(mixed))
    for w in (3840,7680):
        lines=Path(f"compact/time-{w}.txt").read_text().splitlines()
        t=np.asarray(next(l for l in lines if l.startswith("ring ms")).split()[2:],float)
        doc["compact"][w]["missAndHitMedians"]=[float(np.median(t[::10])),float(np.median(t[np.arange(200)%10!=0]))]
    Path("results.json").write_text(json.dumps(doc,indent=2)+"\n",newline="\n")
