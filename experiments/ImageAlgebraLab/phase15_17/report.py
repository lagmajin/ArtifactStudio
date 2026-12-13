"""Aggregate three stages; verify profiles against the C++ storage selector."""
from pathlib import Path
import json,hashlib,subprocess
lab=Path(__file__).resolve().parent
names=("reference","direct","ordered","factor")
lines=[]
summary={}
expected={}
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
for stage in (15,16,17):
    root=Path(str(stage))
    d=json.loads((root/"results.json").read_text())
    assert d["stage"]==stage and len(d["small"])==7 and len(d["main"])==2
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
        assert len(valid)==4 and "ordered" in exact
        expected[(stage,int(w))]=[min(exact,key=exact.get),min(valid,key=valid.get)]
    summary[stage]=d
proc=subprocess.run([str(Path("choose.exe").resolve())],input="\n".join(lines)+"\n",text=True,capture_output=True,check=True)
for line in proc.stdout.splitlines():
    stage,w,a,b=map(int,line.split())
    pair=[names[a],names[b]]
    assert expected.pop((stage,w))==pair
    summary[stage].setdefault("selection",{})[w]=dict(exact=pair[0],relaxed=pair[1])
    print(stage,w,pair)
assert not expected
Path("report.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",newline="\n")
