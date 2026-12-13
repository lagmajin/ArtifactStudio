"""Offline CPU oracle and Vulkan conformance checks. Run in output/ImageAlgebraLab/phase46_48."""
from pathlib import Path
from statistics import median,mean
import hashlib,json,sys,math
import numpy as np
from scipy.ndimage import uniform_filter

lab=Path(__file__).resolve().parent
sys.path.insert(0,str(lab.parent/"phase30_33"))
from evaluate_frames import fixture,x,y,w,h

names="reference whole guard visible unculled copy".split()

def oracle(stage,step,rgb,a):
    slot=step%12
    t=[0,1,40,40,41,42,43,44,8,9,10,11][slot] if stage==47 else step
    left,top=11*t%(w-w//2+1),3*t%(h-h//2+1)
    mask=(x>=left)&(x<left+w//2)&(y>=top)&(y<top+h//2)
    if stage==47 and slot in (6,7):
        mask[:]=False
    v=np.concatenate((rgb,a),axis=2)
    q=.375 if stage==48 else (t%17)/16
    v[mask]=.375*v[mask]+.625*np.column_stack((
        .2+((x[mask]+3*y[mask])%37)/36,
        np.full(mask.sum(),2*q),np.full(mask.sum(),.75),np.ones(mask.sum())))
    opacity=.999 if stage==48 else 1.
    hidden=(x-w//2)**2+(y-h//3)**2<=(2*h//5)**2
    v[hidden]=(1-opacity)*v[hidden]+opacity*np.array([.08,.32,.7,1.])
    z=uniform_filter(v,size=(5,5,1),mode="nearest")
    z[...,:3]*=1.23 if stage==47 and slot>=5 else .73
    return z

def small(stage,scene):
    folder=Path(str(stage),str(scene))
    rgb,a=fixture(scene)
    peak=[0.,0.]
    digest=hashlib.sha256()
    for step in range(60):
        ref=(folder/f"reference-{step}.raw").read_bytes()
        digest.update(ref)
        image=np.frombuffer(ref,dtype="<f4").reshape(h,w,4)
        assert np.isfinite(image).all()
        for n in names[1:]:
            assert (folder/f"{n}-{step}.raw").read_bytes()==ref,(stage,scene,step,n)
        d=np.abs(image-oracle(stage,step,rgb,a))
        peak=[max(peak[0],float(d[...,:3].max())),max(peak[1],float(d[...,3].max()))]
    assert peak[0]<=2**-10 and peak[1]<=2**-20,peak
    return dict(cpuMax=peak,referenceSHA=digest.hexdigest())

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def large(stage,width):
    check=Path(str(stage),f"check-{width}.txt")
    timing=Path(str(stage),f"time-{width}.txt")
    data=check.read_text().splitlines()
    checks=[r.split() for r in data if r.startswith("check ")]
    assert [r[2] for r in checks]==names*12 and all(r[3]=="1" for r in checks)
    assert int(data[1].split()[10])==width//8-33
    rows=timing.read_text().splitlines()
    plans=[list(map(int,r.split()[1:])) for r in rows if r.startswith("plan ")]
    assert [p[0] for p in plans]==list(range(230))
    assert all(p[6]<=p[5] and (stage!=48 or p[5]==p[6]) for p in plans)
    plans=plans[30:]
    stats={}
    for row in rows:
        if " ms " not in row: continue
        values=list(map(float,row.split()[2:]))
        assert len(values)==200 and all(math.isfinite(t) and t>=0 for t in values)
        stats[row.split()[0]]=[round(f,6) for f in (median(values),sorted(values)[189],mean(values))]
    assert set(stats)==set(names)
    coverage=[round(mean(p[i] for p in plans)/(width//16*(width*9//256)),6) for i in (5,6)]
    dispatch=[mean(p[i] for p in plans) for i in (3,4)]
    print(stage,width,coverage,stats["whole"],stats["unculled"],stats["visible"],stats["guard"],dispatch,flush=True)
    return dict(device=rows[0],coverage=coverage,meanDispatch=dispatch,ms=stats,checkSHA=sha(check),timeSHA=sha(timing))

assert __debug__
report=dict(date="2026-12-13",ms="median, p95, mean",coverage="unculled, visible",
            modes=names,smallFrames=60,largeFrames=12)
for stage in range(46,49):
    quality=[small(stage,i) for i in range(7)]
    print(stage,np.max([r["cpuMax"] for r in quality],axis=0),flush=True)
    if "--small" not in sys.argv:
        report[stage]=dict(quality=quality,large={u:large(stage,u) for u in (3840,7680)})
if "--small" not in sys.argv:
    files=[lab/n for n in ("generate.py","Circle.hlsli","Circle.hpp","evaluate.py","run.ps1")]
    files.extend(lab.parent/"include/iae"/n for n in ("Damage.hpp","CoveredDamage.hpp"))
    files.extend(sorted(Path().glob("*.spv")))
    files.extend(sorted(Path().glob("*.dxil")))
    files.append(Path("Cover.hlsl"))
    report["sha256"]={f.name:sha(f) for f in files}
    Path("report.json").write_text(json.dumps(report,indent=2)+"\n",newline="\n")
