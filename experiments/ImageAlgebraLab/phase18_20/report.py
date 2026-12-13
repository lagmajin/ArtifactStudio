"""Aggregate three stages; verify profiles against the C++ storage selector."""
from pathlib import Path
import json,hashlib,subprocess
lab=Path(__file__).resolve().parent
from stencil import compile_expression
def variants(stage):
    return ("reference tile slide axes" if stage==18 else "reference direct hand generated").split()
boundary=["shift",[-16,0,16],["box",8,"input"]]
assert compile_expression(boundary)[1]["sharedBytes"]==32768
for bad in (["tone","input"],["disk",-1,"input"],["shift",[0,1.5,2],"input"],
            ["shift",[-1,0,1],boundary]):
    try:
        compile_expression(bad)
    except ValueError:
        continue
    raise AssertionError(bad)
lines=[]
summary={}
expected={}
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
for stage in (18,19,20):
    root=Path(str(stage))
    d=json.loads((root/"results.json").read_text())
    assert d["stage"]==stage and len(d["small"])==7 and len(d["main"])==2
    names=variants(stage)
    if stage!=18:
        expr=json.loads((lab/f"effect{stage}.json").read_text())
        code,stats=compile_expression(expr)
        assert stats["dc"]==["1"]*3
        assert code==(root/"Generated.hlsli").read_text()
        assert stats==json.loads((root/"ir.json").read_text())
        d["compiler"]=stats
        d["generatedSHA"]=sha(root/"Generated.hlsli")
        d["compilerSHA"]=sha(lab/"stencil.py")
    for n,h in d["hashes"].items():
        assert any(f.is_file() and sha(f)==h for f in (root/n,lab/n)),n
    d["cpu"]=json.loads((root/"oracle.json").read_text())
    assert len(d["cpu"])==7
    for key,r in d["main"].items():
        scene,w=key.split("-")
        assert r["logSHA"]==sha(root/scene/f"check-{w}.txt")
        assert r["timingSHA"]==sha(root/scene/f"time-{w}.txt")
        lines.append(f"{stage} {w}")
        valid={}
        exact={}
        for name in names:
            seq=[case[name] for case in d["small"].values()]
            v=r["check"][name]
            t=r["msMedianP95MeanMax"][name][1]
            same=all(q["identical"] for q in seq) and v["identical"]
            def peak(k):
                return max(q["peaks"][k] for q in seq)
            lines.append(" ".join(map(str,[t,max(peak("rgb"),v["rgb"]),max(peak("alpha"),v["alpha"]),
                       peak("display"),max(peak("temporalRGB"),peak("seamMotion")),int(same)])))
            if all(q["videoPass"] for q in seq) and v["eligible"]:
                valid[name]=t
                if same:
                    exact[name]=t
        assert len(valid)==4 and ("axes" if stage==18 else "hand") in exact
        expected[(stage,int(w))]=[min(exact,key=exact.get),min(valid,key=valid.get)]
    summary[stage]=d
proc=subprocess.run([str(Path("choose.exe").resolve())],input="\n".join(lines)+"\n",text=True,capture_output=True,check=True)
for line in proc.stdout.splitlines():
    stage,w,a,b=map(int,line.split())
    pair=[variants(stage)[a],variants(stage)[b]]
    assert expected.pop((stage,w))==pair
    summary[stage].setdefault("selection",{})[w]=dict(exact=pair[0],relaxed=pair[1])
    print(stage,w,pair)
assert not expected
Path("report.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",newline="\n")
