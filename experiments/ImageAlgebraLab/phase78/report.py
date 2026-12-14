from pathlib import Path
import statistics, math, json, hashlib, re

assert __debug__
lab=Path(__file__).resolve().parent
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

files=[lab/n for n in ("generate.py","Delta.hlsl","../phase75/generate.py","report.py","run.ps1","../phase59/probe.cpp",
    "../phase58/Record.hlsl","../phase30_33/Integrated.hlsl","../include/iae/diligent/Record.hpp")]
report=dict(date="2026-12-14",ms="mean, median, p95, max",compile=json.loads(Path("compile.json").read_text()),
            sha={p.name:sha(p) for p in files+sorted(Path().glob("*.dxil"))})
def load(name,count,w,h):
    p=Path(name+".txt")
    report["sha"][p.name]=sha(p)
    lines=re.sub(r"\x1b\[[0-9;]*m","",p.read_text()).splitlines()
    assert not any("DILIGENT ENGINE: ERROR" in r.upper() for r in lines)
    device,x,y=next(r for r in lines if r.startswith("gpu ")).rsplit(" ",2)
    assert report.setdefault("device",device)==device and (int(x),int(y))==(w,h)
    data=[list(map(float,r.split()[1:])) for r in lines if r.startswith("frame ")]
    assert [r[0] for r in data]==list(range(count))
    assert all(len(r)==4 and all(math.isfinite(v) and v>=0 for v in r) for r in data)
    if not name.startswith("time"):
        q=[list(map(float,r.split()[1:])) for r in lines if r.startswith("quality ")]
        assert [(r[0],r[1]) for r in q]==[(t,k) for t in range(count) for k in range(2)]
        assert all(len(r)==7 and all(math.isfinite(x) and x>=0 for x in r) for r in q)
        report[name]={}
        for k,label in enumerate(("delta","refresh")):
            v=q[k::2]
            z={n:max(r[i] for r in v) for i,n in enumerate(("green","seam","hdr","temporal","maxFrameRMSE"),2)}
            z["pass"]=z["green"]<=2**-12
            z["peaks"]={str(i):v[i][2] for i in (0,15,16,17,84,169,254,339) if i<count}
            if k: assert all(r[2]==0 for r in v[::16])
            report[name][label]=z
            print(name,label,z["green"],z["temporal"],z["pass"])
    return data

def stats(v):
    return [round(x,6) for x in (statistics.mean(v),statistics.median(v),sorted(v)[math.ceil(.95*len(v))-1],max(v))]

for anim in (0,1):
    load(f"small-{anim}",340,257,131)
    for w in (3840,7680):
        load(f"check-{anim}-{w}",18,w,w*9//16)
        for run in (1,2):
            key=f"time-{anim}-{w}-{run}"
            rows=load(key,230,w,w*9//16)[30:]
            d=report[key]={name:stats([r[i] for r in rows]) for i,name in enumerate(("normal","delta","refresh"),1)}
            print(key,*d.values())
Path("report.json").write_text(json.dumps(report,indent=2)+"\n",newline="\n")
