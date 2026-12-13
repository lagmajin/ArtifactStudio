import json,subprocess
from pathlib import Path
d=json.loads(Path("results.json").read_text())
names=["reference","direct","ordered","factor"]
lines=[]
expected={}
for key,r in d["main"].items():
    scene,w=key.split("-")
    lines.append(f"{scene} {w}")
    valid={}
    same={}
    for name in names:
        q=d["small"][scene][name]
        p=q["peaks"]
        v=r["check"][name]
        t=r["msMedianP95MeanMax"][name][1]
        exact=q["identical"] and v["identical"]
        lines.append(" ".join(map(str,[t,max(p["rgb"],v["rgb"]),max(p["alpha"],v["alpha"]),
                      p["display"],max(p["temporalRGB"],p["seamMotion"]),int(exact)])))
        if v["eligible"]:
            valid[name]=t
            if exact:
                same[name]=t
    expected[key]=dict(exact=min(same,key=same.get),relaxed=min(valid,key=valid.get))
proc=subprocess.run([str(Path("choose.exe").resolve())],input="\n".join(lines)+"\n",text=True,capture_output=True,check=True)
observed={}
for line in proc.stdout.splitlines():
    scene,w,a,b=line.split()
    observed[f"{scene}-{w}"]=dict(exact=names[int(a)],relaxed=names[int(b)])
assert observed==expected
print(observed)
Path("choices.json").write_text(json.dumps(observed,indent=2)+"\n",newline="\n")
