from pathlib import Path
import json,hashlib,subprocess
lab=Path(__file__).resolve().parent
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
names=["reference","pixel","unsafe","dense","skip"]
summary={}
lines=[]
expected={}
for stage in (27,28,29):
    root=Path(str(stage))
    d=json.loads((root/"results.json").read_text())
    assert d["stage"]==stage and len(d["small"])==7 and len(d["main"])==2
    for n,h in d["hashes"].items():
        assert any(p.is_file() and sha(p)==h for p in [root/n,lab/n,lab.parent/"include/iae"/n]),n
    d["cpu"]=json.loads((root/"oracle.json").read_text())
    assert len(d["cpu"])==7
    shared=[0,0,0,8960,8964]
    d["sharedBytes"]=dict(zip(names,shared))
    for key,r in d["main"].items():
        scene,w=key.split("-")
        assert sha(root/scene/f"check-{w}.txt")==r["logSHA"]
        assert sha(root/scene/f"time-{w}.txt")==r["timingSHA"]
        width=int(w)
        closed=0
        if stage==27:
            for t in range(30,230):
                closed+=sum((x-t)%128<=80 for x in range(0,width,16))
        r["fullyOpaqueTileFraction"]=closed/(200*(width//16))
        lines.append(f"{stage} {w}")
        times=[]
        for name in names:
            same=all(s[name]["identical"] for s in d["small"].values()) and r["check"][name]["identical"]
            assert same==(stage!=29 or name!="unsafe")
            t=r["msMedianP95MeanMax"][name][1]
            times.append(t)
            lines.append(f"{t} {int(same)}")
        expected[stage,int(w)]=[min((i for i in range(5) if i!=2 and shared[i]<=cap),key=times.__getitem__)
                                  for cap in (32768,8960,0)]
    summary[stage]=d
proc=subprocess.run([str(Path("select.exe").resolve())],input="\n".join(lines)+"\n",text=True,capture_output=True,check=True)
for line in proc.stdout.splitlines():
    stage,w,*values=map(int,line.split())
    assert expected.pop((stage,w))==values
    choices=[names[i] for i in values]
    summary[stage].setdefault("selection",{})[w]=choices
    print(stage,w,choices)
assert not expected
Path("report.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",newline="\n")
