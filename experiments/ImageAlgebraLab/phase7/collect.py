from pathlib import Path
import json
import hashlib
import numpy as np
from math import log10

lab=Path(__file__).resolve().parent
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
    for k in ("convert","classify")+(("analytic",) if other else ()):
        assert scores["adaptive"]==scores[k]
    times={}
    for line in timing.read_text().splitlines()[1:]:
        name,_,*values=line.split()
        t=np.array(values,float)
        assert len(t)==200 and (t>0).all() and np.isfinite(t).all()
        times[name]=[round(float(v),6) for v in (np.median(t),np.sort(t)[189],np.mean(t),t.max())]
    assert scores.keys()==times.keys()
    # Same generator and integer mapping as the shader. Report fraction of
    # full-precision tiles in the timed sequence, not a hardware counter.
    ix=np.arange(0,w,8)
    t=np.arange(30,230)[:,None]
    left=(ix-3*t-7)%w
    rate=float(np.mean((left%128<8)|(left%128+22>=128))) if scene!=2 else 1.
    return dict(check=scores,msMedianP95MeanMax=times,fullFraction=rate,
                logSHA=digest(log),timingSHA=digest(timing))


doc=dict(date="2026-12-13",backend="Vulkan",gpu="RTX 4070 Ti",driver="32.0.16.1088",
         warmup=30,samples=200,small={},main={},analytic={},hashes={})
for scene in range(5):
    q=json.loads(Path(f"{scene}/quality.json").read_text())
    log=Path(f"analytic/check-257-{scene}.txt")
    lines=[s.split() for s in log.read_text().splitlines()[1:]]
    assert len(lines)==600
    assert [r[3:] for r in lines if r[2]=="analytic"]==[r[3:] for r in lines if r[2]=="adaptive"]
    doc["small"][scene]=q
    doc["hashes"][str(log)]=digest(log)
for tag in ("main","analytic"):
    for scene in ((1,2,3) if tag=="main" else (1,2)):
        for w in (3840,7680):
            r=measured(scene,w,tag=="analytic")
            if w==7680:
                p=Path(f"{scene}/repeat-7680.txt" if tag=="main" else f"analytic/repeat-7680-{scene}.txt")
                doc["hashes"][str(p)]=digest(p)
                repeat={}
                for line in p.read_text().splitlines()[1:]:
                    mode,_,*values=line.split()
                    t=np.array(values,float)
                    assert t.size==200 and (t>0).all() and np.isfinite(t).all()
                    repeat[mode]=[round(float(v),6) for v in (np.median(t),np.sort(t)[189],np.mean(t),t.max())]
                assert repeat.keys()==r["check"].keys()
                r["repeat"]=repeat
            doc[tag][f"{scene}-{w}"]=r
            print(tag,scene,w,r["fullFraction"],*(f"{k}={v[0]:.3f}/{v[1]:.3f}" for k,v in r["msMedianP95MeanMax"].items()))
for p in [lab/"Adaptive.hlsl",lab/"generate.py",lab/"evaluate.py",lab.parent/"phase6"/"Relax.hlsl",
          Path("adaptive.cpp"),Path("analytic/analytic.cpp"),Path("analytic/analytic.hlsl"),
          *sorted(Path(".").glob("*.spv")),Path("diag/flags.hlsl"),Path("diag/force.hlsl"),
          Path("analytic/CenterCS.spv")]:
    doc["hashes"][p.name if p.is_absolute() else p.as_posix()]=digest(p)
Path("results.json").write_text(json.dumps(doc,indent=2)+"\n",newline="\n")
