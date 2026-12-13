"""Run from output/ImageAlgebraLab/phase30_33 after both readback evaluations."""
from pathlib import Path
from hashlib import sha256
from statistics import median, mean
from collections import Counter
import json, subprocess, math

lab=Path(__file__).resolve().parent
def digest(p):
    return sha256(p.read_bytes()).hexdigest()

def stats(v):
    return [round(t,6) for t in (median(v),sorted(v)[math.ceil(.95*len(v))-1],mean(v))]

def replay(times,plans,total):
    names="reference whole two partial envelope copy".split()
    bins=[0 if p[2] or p[6]>=total else 1 if p[6]*16<=total else 2 if p[6]*3<=total else 3 for p in plans]
    records=[]
    expected=[]
    for i in range(100,200):
        train=[j for j in range(100) if bins[j]==bins[i]]
        costs=[stats([times[n][j] for j in train])[1] if len(train)>=8 else 0 for n in names]
        records.append(" ".join(map(str,[total,plans[i][6],plans[i][2],*costs])))
        base=min(range(2),key=costs.__getitem__)
        row=[bins[i]]
        for pool in ([3,4],[5]):
            candidates=[k for k in pool if bins[i] and 0<costs[k]<.95*costs[base]]
            row.append(min(candidates,key=costs.__getitem__,default=base))
        expected.append(row)
    result=subprocess.check_output([str(Path("select.exe").resolve())],text=True,input="\n".join(records)+"\n")
    choices=[list(map(int,r.split())) for r in result.splitlines()]
    assert choices==expected
    out={"whole":stats(times["whole"][100:])}
    for k,label in enumerate(["persistent","fresh"],1):
        paths=[names[row[k]] for row in choices]
        out[label]=dict(paths=Counter(paths),ms=stats([times[n][i+100] for i,n in enumerate(paths)]))
    return out

def inspect(folder,width,integrated,mixed=False):
    names=("reference whole two partial envelope copy" if integrated else
           "reference bounds regions diff nohalo copy").split()
    check=folder/f"check-{width}.txt"
    timing=folder/f"time-{width}.txt"
    checks=[r.split() for r in check.read_text().splitlines() if r.startswith("check ")]
    assert [r[2] for r in checks]==names*(16 if mixed else 8)
    assert all(int(r[3])==1 or r[2]=="nohalo" for r in checks)
    rows=timing.read_text().splitlines()
    plans=[list(map(int,r.split()[1:])) for r in rows if r.startswith("plan ")]
    assert [p[0] for p in plans]==list(range(230))
    plans=plans[30:]
    times={r.split()[0]:list(map(float,r.split()[2:])) for r in rows if " ms " in r}
    assert set(times)==set(names+([] if integrated else ["compose"]))
    assert all(len(v)==200 and all(math.isfinite(t) and t>=0 for t in v) for v in times.values())
    total=width//16*width*9//16//16
    out=dict(device=rows[0],checkSHA=digest(check),timeSHA=digest(timing),
        negativeFailures=sum(int(r[3])==0 for r in checks),resets=sum(p[2] for p in plans),
        covered=round(mean(p[6] for p in plans)/total,6),ms={n:stats(v) for n,v in times.items()})
    if mixed:
        paths=[names[int(r.split()[2])] for r in rows if r.startswith("choice ")]
        assert len(paths)==230 and all(path in names[:2] for path,p in zip(paths[30:],plans) if p[2])
        assert len(set(paths))>=2
        out["routes"]=Counter(paths[30:])
        out["ms"]["dynamic"]=out["ms"].pop("partial")
        print(out["routes"])
    elif integrated:
        out["replay"]=replay(times,plans,total)
    print(folder.name,width,out["covered"]," ".join(f"{k}={v[0]:.3f}/{v[1]:.3f}" for k,v in out["ms"].items()))
    if integrated and not mixed: print(out["replay"])
    return out

assert __debug__
report=dict(date="2026-12-13",units="GPU ms [median,p95,mean], replay estimated",
    cpu=Path("checks.txt").read_text().splitlines())
assert report["cpu"][0].startswith("passed 20000")
sources=[p for p in lab.iterdir() if p.suffix in (".cpp",".py",".hlsl",".inl",".ps1")]
sources.extend(lab.parent/"include/iae"/n for n in ("Damage.hpp","TemporalPlan.hpp"))
report["sourceSHA"]={p.name:digest(p) for p in sorted(sources)}
for stage in range(30,38):
    integrated=stage>=34
    root=Path("../phase34_37") if integrated else Path(".")
    folder=root/str(stage)
    if stage in (30,34):
        report[f"binarySHA{stage}"]={p.name:digest(p) for p in sorted(root.iterdir()) if p.suffix in (".dxil",".spv")}
    q=json.loads((folder/"quality.json").read_text())
    assert len(q)==7
    maxima=[max(v["cpuMax"][i] for v in q.values()) for i in range(2)]
    assert maxima[0]<=2**-10 and maxima[1]<=2**-20
    if integrated:
        assert all(v["referenceSHA"]==report[stage-4]["quality"][n]["referenceSHA"] for n,v in q.items())
    report[stage]=dict(quality=q,cpuMax=maxima,large={w:inspect(folder,w,integrated) for w in (3840,7680)})
folder=Path("../phase39/37")
assert json.loads((folder/"quality.json").read_text())==report[37]["quality"]
report[39]=dict(smallMatches37=True,profiles=json.loads((folder.parent/"profiles.json").read_text()),
    large={w:inspect(folder,w,True,True) for w in (3840,7680)})
Path("report.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",newline="\n")
