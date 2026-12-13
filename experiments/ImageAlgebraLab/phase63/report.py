from pathlib import Path
from statistics import mean,median
import hashlib,json,math,re

assert __debug__
lab=Path(__file__).resolve().parent
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
files=[lab/n for n in ("generate.py","report.py","run.ps1","test.cpp","test.ps1",
    "../include/iae/Speculation.hpp","../phase59/probe.cpp","../phase58/Record.hlsl",
    "../phase30_33/Integrated.hlsl","../include/iae/diligent/Record.hpp")]
out=dict(date="2026-12-14",ms="mean, median, p95",sha={p.name:sha(p) for p in files+sorted(Path().glob("*.dxil"))})

def read(name,n):
    p=Path(name+".txt")
    out["sha"][p.name]=sha(p)
    lines=re.sub(r"\x1b\[[0-9;]*m","",p.read_text()).splitlines()
    assert not any("DILIGENT ENGINE: ERROR" in r.upper() for r in lines)
    gpu=next(r for r in lines if r.startswith("gpu ")).rsplit(" ",2)[0]
    assert out.setdefault("device",gpu)==gpu
    rows=[list(map(float,r.split()[1:])) for r in lines if r.startswith("frame ")]
    assert [r[0] for r in rows]==list(range(n))
    hist=[]
    for t,miss,slack,enable,normal,early,repair,pre,late in rows:
        assert all(math.isfinite(v) and v>=0 for v in (normal,early,repair,pre,late))
        slot=t%60
        assert miss==(slot==11 or (slot>=40 and slot%3!=0))
        assert slack==(.5 if slot<20 else 0 if slot<40 else .25)
        errors=sum(v[0] for v in hist)
        expected=len(hist)>=8 and errors*4<=len(hist) and slack>mean(v[1] for v in hist)*((errors+1)/(len(hist)+1)+.10)
        if Path.cwd().name=="phase66":
            expected=expected and not any(v[0] for v in hist[-3:])
        assert enable==expected and (enable or not pre) and (miss or not repair)
        assert not(enable and not miss and late)
        hist=(hist+[(miss,pre+late)])[-16:] if pre+late>0 else []
    return rows

def stats(v):
    return [round(t,6) for t in (mean(v),median(v),sorted(v)[math.ceil(.95*len(v))-1])]

def summarize(rows):
    return dict(count=len(rows),miss=int(sum(r[1] for r in rows)),enabled=int(sum(r[3] for r in rows)),
        wasted=int(sum(r[3]*r[1] for r in rows)),normal=stats([r[4] for r in rows]),
        always=stats([r[5]+r[6] for r in rows]),adaptive=stats([r[7]+r[8] for r in rows]),
        modeledAlways=stats([max(0,r[5]-r[2])+r[6] for r in rows]),
        modeledAdaptive=stats([max(0,r[7]-r[2])+r[8] for r in rows]))

for anim in (0,1):
    read(f"small-{anim}",60)
    for w in (3840,7680):
        read(f"check-{anim}-{w}",12)
        for run in (1,2):
            name=f"time-{anim}-{w}-{run}"
            rows=read(name,230)[30:]
            result=out[name]={"all":summarize(rows)}
            for i,key in enumerate(("stable","busy","erratic")):
                result[key]=summarize([r for r in rows if int(r[0])%60//20==i])
            print(name,result["all"])
Path("report.json").write_text(json.dumps(out,indent=2)+"\n",newline="\n")
