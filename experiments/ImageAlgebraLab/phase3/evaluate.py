from pathlib import Path
import numpy as np
import hashlib
import json


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def timing(p):
    stats={}
    for line in p.read_text().splitlines()[1:]:
        mode,_,*values=line.split()
        t=np.array(values[:values.index("median")],dtype=float)
        assert t.size==200 and np.all(np.isfinite(t)&(t>0))
        stats[mode]=[round(float(np.median(t)),6),float(np.sort(t)[189])]
    assert len(stats)==7
    return dict(sha256=sha(p),msMedianP95=stats)


def cpu(w,h,steps,mask):
    y,x=np.indices((h,w))
    v=np.where(y%64<12,.8,.2+.55*((x+2*y)%97)/96+.23*((x*13+y*29)%37)/36)
    for _ in range(steps):
        v=.65*v+.35*v*v
    z=np.pad(mask*v,1,mode="edge")
    dx=-4*(z[1:-1,2:]-z[1:-1,:-2])
    dy=-4*(z[2:,1:-1]-z[:-2,1:-1])
    light=.12+2.4*np.clip((-3*dx-2*dy+4)/np.sqrt(29*(dx*dx+dy*dy+1)),0,1)
    return np.stack((light,.71*light,.36*light,np.ones_like(light)),axis=2)*mask[None,:,None]


def run(w,h,steps):
    key=f"{w}x{h}_{steps}"
    q=np.arange(w)%128
    mask=np.clip((q-32)/16,0,1)*(q<96)
    pad=np.pad(mask,1,mode="edge")
    boundary=pad[:-2]!=pad[2:]
    stats=dict(maskEdgePixels=int(boundary.sum())*h)
    for name in ("reference","split","direct","tile","product","drop","skip","precise"):
        p=Path("precision" if name=="precise" else ".")/f"{key}_{'direct' if name=='precise' else name}.raw"
        assert p.stat().st_size==16*w*h
        digest=sha(p)
        data=np.memmap(p,dtype="<f4",mode="r",shape=(h,w,4))
        if name=="reference":
            ref=data
            assert all(np.isfinite(data[j:j+128]).all() and np.all(data[j:j+128,:,3]==mask)
                       for j in range(0,h,128))
            if w==257:
                stats["cpuMax"]=float(np.abs(cpu(w,h,steps,mask)-data).max())
        identical=name=="reference" or digest==stats["reference"]["sha256"]
        report=dict(sha256=digest,identical=identical)
        if not identical:
            peak=edge=inside=lum=0.
            changed=0
            for y in range(0,h,128):
                r=data[y:y+128]
                assert np.isfinite(r).all() and np.all(r[...,3]==mask)
                d=r[...,:3]-ref[y:y+128,:,:3]
                lum=max(lum,float(np.abs(d[...,0]*.2126+d[...,1]*.7152+d[...,2]*.0722).max()))
                e=np.abs(d).max(axis=2)
                peak=max(peak,float(e.max()))
                edge=max(edge,float(e[:,boundary].max()))
                inside=max(inside,float(e[:,~boundary].max()))
                changed+=int(np.count_nonzero(e))
            report.update(changedPixels=changed,maxRGB=peak,maxY=lum,edge=edge,interior=inside)
        stats[name]=report
    if w>257:
        stats.update(timing(Path(f"long-{w}-{steps}.txt")))
    print(key,stats.get("cpuMax"),{m:stats[m].get("maxRGB",0) for m in ("direct","tile","product","drop","precise")},flush=True)
    return stats


if __name__=="__main__":
    lab=Path(__file__).resolve().parent
    files=[lab/"Sand.hlsl",lab/"generate.py",Path("sand.cpp"),Path("precision/precise.hlsl"),
           *sorted(Path(".").glob("*.spv")),Path("precision/DirectCS.spv")]
    doc=dict(date="2026-12-13",gpu="RTX 4070 Ti",driver="32.0.16.1088",backend="Vulkan",
             hashes={str(p.relative_to(lab) if p.is_absolute() else p):sha(p) for p in files},
             runs={},extra={})
    for w,h in ((257,131),(3840,2160),(7680,4320)):
        for steps in (0,16):
            doc["runs"][f"{w}x{h}_{steps}"]=run(w,h,steps)
    for steps in (0,16,64):
        doc["extra"][steps]=timing(Path(f"precision/long-3840-{steps}.txt"))
    Path("results.json").write_text(json.dumps(doc,indent=2)+"\n",newline="\n")
