from pathlib import Path
import statistics,math,re,json,hashlib
assert __debug__
lab=Path(__file__).resolve().parent

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

files=[lab/s for s in ("generate.py","queue.inl","report.py","run.ps1","../phase59/probe.cpp",
    "../include/iae/Speculation.hpp","../include/iae/diligent/Record.hpp",
    "../phase58/Record.hlsl","../phase30_33/Integrated.hlsl")]
report=dict(date="2026-12-14",ms="mean,median,p95,max",modes=["off","always","gate"],
    sha={p.name:digest(p) for p in files+sorted(Path().glob("*.dxil"))})

def load(name,count,mode):
    p=Path(name+".txt")
    report["sha"][p.name]=digest(p)
    lines=re.sub(r"\x1b\[[0-9;]*m","",p.read_text()).splitlines()
    assert not any("DILIGENT ENGINE: ERROR" in r.upper() for r in lines)
    gpu=next(r for r in lines if r.startswith("gpu ")).rsplit(" ",2)[0]
    assert report.setdefault("device",gpu)==gpu
    rows=[list(map(float,r.split()[1:])) for r in lines if r.startswith("sample ")]
    assert [v[0] for v in rows]==list(range(count))
    hist=[]
    for t,busy,free,early,ready,miss,prior,pre,late,wait,over in rows:
        assert all(math.isfinite(x) and x>=0 for x in (prior,pre,late,wait,over))
        wrong=(t%40>=20 and t%5!=0) if Path.cwd().name=="phase70" else (t%20 in (9,18))
        assert busy==(t%2==0) and miss==wrong
        assert not ready or early
        assert not pre or early
        assert not (early and not miss and late)
        assert not prior or busy
        n=len(hist)
        errors=sum(h[0] for h in hist)
        allow=n>=8 and not any(h[0] for h in hist[-3:]) and 4*errors<=n and statistics.mean(h[1] for h in hist)*((errors+1)/(n+1)+.10)<1
        assert early==(t>0 and (mode==1 or (mode==2 and bool(free) and allow)))
        hist=(hist+[(miss,pre+late)])[-16:] if pre+late>0 else []
    return rows

def stats(v):
    return [round(x,6) for x in (statistics.mean(v),statistics.median(v),sorted(v)[math.ceil(.95*len(v))-1],max(v))]

def summary(rows):
    return dict(n=len(rows),free=int(sum(r[2] for r in rows)),early=int(sum(r[3] for r in rows)),
        readyHit=int(sum(r[4]*(1-r[5]) for r in rows)),wrong=int(sum(r[3]*r[5] for r in rows)),
        prior=stats([r[6] for r in rows]),gpu=stats([r[7]+r[8] for r in rows]),
        afterRequest=stats([r[9] for r in rows]),overrun=stats([r[10] for r in rows]),
        fromDue=stats([r[9]+r[10] for r in rows]))

for mode in range(3):
    load(f"small-{mode}",60,mode)
    for w in (3840,7680):
        load(f"check-{mode}-{w}",24 if Path.cwd().name=="phase70" else 12,mode)
        for run in (1,2):
            key=f"time-{mode}-{w}-{run}"
            rows=load(key,230,mode)[30:]
            d=report[key]=dict(all=summary(rows),busy=summary(rows[::2]),idle=summary(rows[1::2]))
            a=d["all"]
            print(key,a["early"],a["readyHit"],a["wrong"],a["fromDue"][:3],a["gpu"][0],d["busy"]["prior"][0],d["idle"]["fromDue"][0],a["overrun"][0])
Path("report.json").write_text(json.dumps(report,indent=2)+"\n",newline="\n")
