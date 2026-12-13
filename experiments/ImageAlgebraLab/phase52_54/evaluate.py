"""Offline CPU oracle and Vulkan conformance checks. Run in output/ImageAlgebraLab/phase52_54."""
from pathlib import Path
from statistics import median,mean
import hashlib,json,sys,math
import numpy as np
from scipy.ndimage import uniform_filter

lab=Path(__file__).resolve().parent
sys.path.insert(0,str(lab.parent/"phase30_33"))
from evaluate_frames import fixture,x,y,w,h

names="reference small cached wave unculled batch".split()
adaptive=Path.cwd().name=="phase55"
if adaptive:
    names[1]="adaptive"

def oracle(stage,step,rgb,a):
    slot=step%12
    t=[0,1,40,40,41,42,43,44,8,9,10,11][slot] if stage==53 else step
    left,top=11*t%(w-w//2+1),3*t%(h-h//2+1)
    mask=(x>=left)&(x<left+w//2)&(y>=top)&(y<top+h//2)
    if stage==53 and slot in (6,7):
        mask[:]=False
    v=np.concatenate((rgb,a),axis=2)
    q=.375 if stage==54 else (t%17)/16
    v[mask]=.375*v[mask]+.625*np.column_stack((
        .2+((x[mask]+3*y[mask])%37)/36,
        np.full(mask.sum(),2*q),np.full(mask.sum(),.75),np.ones(mask.sum())))
    edge=w*3//4-np.abs(y%256-128)
    opacity=np.where(x<edge,1.,0.)
    opacity[(x==edge-1)|((stage==54)&(x<edge))]=.999
    opacity[(x%257==79)&(y%131==53)]=0.
    opacity=opacity[...,None]
    v=(1-opacity)*v+opacity*np.array([.08,.32,.7,1.])
    z=uniform_filter(v,size=(5,5,1),mode="nearest")
    z[...,:3]*=1.23 if stage==53 and slot>=5 else .73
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

def large(stage,width,run="time"):
    check=Path(str(stage),f"check-{width}.txt")
    timing=Path(str(stage),f"{run}-{width}.txt")
    data=check.read_text().splitlines()
    checks=[r.split() for r in data if r.startswith("check ")]
    assert [r[2] for r in checks]==names*12 and all(r[3]=="1" for r in checks)
    assert int(data[1].split()[10])==width//8-33
    rows=timing.read_text().splitlines()
    plans=[list(map(int,r.split()[1:])) for r in rows if r.startswith("plan ")]
    assert [p[0] for p in plans]==list(range(230))
    assert all(p[6]<=p[5] and (stage!=54 or p[5]==p[6]) for p in plans)
    plans=plans[30:]
    stats={}
    for row in rows:
        if " ms " not in row: continue
        values=list(map(float,row.split()[2:]))
        assert len(values)==200 and all(math.isfinite(t) and t>=0 for t in values)
        stats[row.split()[0]]=[round(f,6) for f in (median(values),sorted(values)[189],mean(values),max(values))]
    assert set(stats)==set(names+["reduce"])
    print(stage,width,run,*(stats[n][0] for n in names[1:]),flush=True)
    routes=[int(r.split()[2]) for r in rows if r.startswith("route ")][30:]
    if adaptive:
        assert len(routes)==200 and set(routes)<={2,5,7}
        assert all(route==2 for route,p in zip(routes,plans) if p[2] or stage==54)
    return dict(device=rows[0],ms=stats,checkSHA=sha(check),timeSHA=sha(timing),
                routes={k:routes.count(k) for k in sorted(set(routes))})

assert __debug__
report=dict(date="2026-12-13",ms="median, p95, mean, max",
            modes=names,smallFrames=60,largeFrames=12)
for stage in range(52,55):
    quality=[small(stage,i) for i in range(7)]
    print(stage,np.max([r["cpuMax"] for r in quality],axis=0),flush=True)
    if "--small" not in sys.argv:
        report[stage]=dict(quality=quality,large={u:large(stage,u) for u in (3840,7680)})
if "--small" not in sys.argv:
    report["repeat"]={s:{w0:large(s,w0,"repeat") for w0 in (3840,7680)} for s in range(52,55)}
    files=[lab/n for n in ("generate.py","../phase49_51/Mask.hlsli","Compact.hlsli","evaluate.py","run.ps1","repeat.ps1")]
    if adaptive:
        report["order"]={s:{u:large(s,u,"order") for u in (3840,7680)} for s in (52,54)}
        files.extend(lab/n for n in ("Route.hpp","adaptive.py","adaptive.ps1","test.cpp","test.ps1","order.ps1"))
    files.extend(lab.parent/"include/iae"/n for n in ("Damage.hpp","CoveredDamage.hpp","MaskReuse.hpp"))
    files.extend(sorted(Path().glob("*.spv")))
    files.extend(sorted(Path().glob("*.dxil")))
    files.append(Path("Cover.hlsl"))
    report["sha256"]={f.name:sha(f) for f in files}
    Path("report.json").write_text(json.dumps(report,indent=2)+"\n",newline="\n")
