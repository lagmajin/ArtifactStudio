"""Run in output/ImageAlgebraLab/phase59 after run.ps1 -Full."""
import hashlib,json,math,statistics
from pathlib import Path

assert __debug__
lab=Path(__file__).resolve().parent
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

files=[lab/n for n in ("probe.cpp","run.ps1","report.py","../phase58/Record.hlsl",
    "../phase30_33/Integrated.hlsl","../include/iae/diligent/Record.hpp")]
report=dict(date="2026-12-14",units="GPU ms [mean,median,p95]",sha={p.name:sha(p) for p in files+sorted(Path().glob("*.dxil"))})

def load(name,count):
    p=Path(name+".txt")
    report["sha"][p.name]=sha(p)
    lines=p.read_text().replace("\x1b[39m","").splitlines()
    assert not any("DILIGENT ENGINE: ERROR" in r.upper() for r in lines)
    gpu=next(r for r in lines if r.startswith("gpu "))
    report["device"]=gpu.rsplit(" ",2)[0]
    rows=[list(map(float,r.split()[1:])) for r in lines if r.startswith("frame ")]
    assert [r[0] for r in rows]==list(range(count))
    assert all(len(r)==5 and all(math.isfinite(v) and v>=0 for v in r) and
               bool(r[1])==(r[0]%5 in (2,4)) and (r[1] or not r[4]) for r in rows)
    return rows

def stats(v):
    return [round(x,6) for x in (statistics.mean(v),statistics.median(v),sorted(v)[math.ceil(.95*len(v))-1])]

for anim in (0,1):
    load(f"small-{anim}",60)
    for width in (3840,7680):
        load(f"check-{anim}-{width}",8)
        for run in (1,2):
            name=f"time-{anim}-{width}-{run}"
            rows=load(name,230)[30:]
            result={}
            for label,group in (("all",rows),("hit",[r for r in rows if not r[1]]),("miss",[r for r in rows if r[1]])):
                d=dict(n=len(group),normal=stats([r[2] for r in group]),predict=stats([r[3] for r in group]),
                       repair=stats([r[4] for r in group]),specTotal=stats([r[3]+r[4] for r in group]))
                d["modeledResidual"]={str(s):stats([max(0,r[3]-s)+r[4] for r in group]) for s in (0,.05,.25,1)}
                result[label]=d
            report[name]=result
            v=result["all"]
            print(name,v["normal"],v["specTotal"],[z[0] for z in v["modeledResidual"].values()],
                  "miss",result["miss"]["normal"][0],result["miss"]["specTotal"][0])
Path("report.json").write_text(json.dumps(report,indent=2)+"\n",newline="\n")
