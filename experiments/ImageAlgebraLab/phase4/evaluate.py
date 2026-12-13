"""Read Vulkan probe output from output/ImageAlgebraLab/phase4."""
from pathlib import Path
import hashlib
import json
import numpy as np
from math import log10

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def cpu(a):
    y,x=np.indices((131,257))
    b=np.stack([np.where((x%32==23)|(x%32==0),64.,-.25),(x+y)%2,4*(x%17==y%17)],axis=2)
    k=np.array([1,4,6,4,1])/16
    b=np.pad(b,((2,2),(2,2),(0,0)),mode="edge")
    z=sum(k[i]*k[j]*b[j:j+131,i:i+257] for i in range(5) for j in range(5))
    m=np.array([np.zeros_like(x),x%32<24,(x%2==0)|(y%2==0),np.ones_like(x),
                np.full(x.shape,1-2**-7),np.full(x.shape,1-2**-16)])[a,...,None]
    rgb=m*[.25,.5,.125]+(1-m)*[.375,.125,.25]+(1-m)*.5*z
    return np.concatenate((rgb,np.ones_like(m)),axis=2)


def check(folder,w,a):
    diff=folder/f"diff-{w}-{a}.txt"
    stats={}
    for line in diff.read_text().splitlines():
        if not line.startswith("diff "): continue
        _,name,same,changed,peak,edge,inner,rms,x,y=line.split()
        rms=float(rms)
        stats[name]=dict(identical=bool(int(same)),changedPixels=int(changed),
                         maxRGB=float(peak),boundaryMax=float(edge),insideMax=float(inner),
                         rmseRGB=rms,psnrRGB=20*log10(64/rms) if rms else "inf",
                         peakXY=[int(x),int(y)])
    assert len(stats)==8
    for name in ("ref","inline","pixel","shared","cull","known"):
        if name in stats: assert stats[name]["identical"],(w,a,name)
    assert stats["bound"]["maxRGB"]<=1/1024
    row=dict(metrics=stats,logSHA256=sha(diff))
    if w==257:
        root=folder/f"257x131_{a}_ref.raw"
        ref=np.fromfile(root,"<f4").reshape(131,257,4)
        row["cpuMax"]=float(np.abs(cpu(a)-ref).max())
        row["rawHashes"]={}
        for name,data in stats.items():
            p=folder/f"257x131_{a}_{name}.raw"
            row["rawHashes"][name]=sha(p)
            assert (sha(p)==sha(root))==data["identical"]
            out=np.fromfile(p,"<f4").reshape(ref.shape)
            assert np.all(out[...,3]==1)
            assert abs(np.abs(out.astype(float)-ref).max()-data["maxRGB"])<1e-9
    else:
        time=folder/f"time-{w}-{a}.txt"
        if a in (1,2):
            timings={}
            for line in time.read_text().splitlines()[1:]:
                name,_,*values=line.split()
                t=np.array(values[:values.index("median")],dtype=float)
                assert t.size==200 and np.isfinite(t).all() and (t>0).all()
                timings[name]=[round(float(np.median(t)),6),float(np.sort(t)[189]),float(t.max())]
            assert timings.keys()==stats.keys()
            row.update(msMedianP95Max=timings,timeSHA256=sha(time))
            print(folder,w,a,{n:v[:2] for n,v in timings.items()})
    return row


lab=Path(__file__).resolve().parent
files=[lab/"Layers.hlsl",lab/"Coverage.hlsl",lab/"generate.py",lab.parent/"probe.cpp",
       Path("layers.cpp"),Path("coverage/coverage.cpp"),*sorted(Path(".").glob("*.spv")),
       Path("coverage/KnownCS.spv"),Path("coverage/StaleCS.spv")]
doc=dict(date="2026-12-13",device="RTX 4070 Ti",driver="32.0.16.1088",backend="Vulkan",
         warmup=30,repetitions=200,fixture="packed v1",
         hashes={str(p if not p.is_absolute() else p.name):sha(p) for p in files})
for tag,folder in (("base",Path(".")),("coverage",Path("coverage"))):
    doc[tag]={}
    for w in (257,3840,7680):
        patterns=range(6) if w==257 else ((1,2,4,5) if tag=="base" else (1,2))
        for a in patterns:
            doc[tag][f"{w}-{a}"]=check(folder,w,a)
Path("results.json").write_text(json.dumps(doc,indent=2)+"\n",newline="\n")
