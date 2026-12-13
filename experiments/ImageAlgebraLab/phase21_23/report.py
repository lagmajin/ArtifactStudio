from pathlib import Path
import hashlib,json,subprocess
lab=Path(__file__).resolve().parent
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
lines=[]
summary={}
expected={}
for stage in (21,22,23):
    root=Path(str(stage))
    d=json.loads((root/"results.json").read_text())
    assert len(d["small"])==7 and len(d["main"])==2 and d["stage"]==stage
    for n,h in d["hashes"].items():
        assert any(p.exists() and sha(p)==h for p in [root/n,lab/n,lab.parent/"include/iae"/n]),n
    d["cpu"]=json.loads((root/"oracle.json").read_text())
    assert len(d["cpu"])==7
    summary[stage]=d
    if stage!=21:
        plans=json.loads((root/"plans.json").read_text())
        d["plans"]=plans
        masks={sum(1<<(i-1) for i in points[1:-1]):name for name,points in plans.items()}
        assert set(masks)==set(range(4 if stage==22 else 16))
    for key,r in d["main"].items():
        scene,w=key.split("-")
        assert sha(root/scene/f"check-{w}.txt")==r["logSHA"]
        assert sha(root/scene/f"time-{w}.txt")==r["timingSHA"]
        assert all(v["eligible"] for v in r["check"].values())
        if stage==21: continue
        lines.append(f"{stage} {w}")
        options=[]
        for mask in range(len(masks)):
            name=masks[mask]
            cases=[s[name] for s in d["small"].values()]
            def peak(k):
                return max(q["peaks"][k] for q in cases)
            v=r["check"][name]
            t=r["msMedianP95MeanMax"][name][1]
            same=all(q["identical"] for q in cases) and v["identical"]
            assert same
            lines.append(" ".join(map(str,[t,max(peak("rgb"),v["rgb"]),max(peak("alpha"),v["alpha"]),
                          peak("display"),max(peak("seamMotion"),peak("temporalRGB")),int(same)])))
            cuts=plans[name]
            maxboxes=max(sum(a<=i<b for i in (1,3)) for a,b in zip(cuts,cuts[1:]))
            options.append((t,mask,maxboxes))
        limits=[(2,False),(2,True),(1,False),(0,False),(0,True)]
        expected[stage,int(w)]=[min(((t,m) for t,m,k in options if k<=cap and (not zero or m==0)),
                                  default=(0,-1))[1] for cap,zero in limits]*2
proc=subprocess.run([str(Path("select.exe").resolve())],input="\n".join(lines)+"\n",text=True,capture_output=True,check=True)
for line in proc.stdout.splitlines():
    stage,w,*values=map(int,line.split())
    assert expected.pop((stage,w))==values
    summary[stage].setdefault("selection",{})[w]=values
    print(line)
assert not expected
Path("report.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",newline="\n")
