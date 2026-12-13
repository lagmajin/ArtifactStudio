"""Compare C++ choices with independent filtered p95 minima."""
import json,subprocess
from pathlib import Path
d=json.loads(Path("results.json").read_text())
names=["tile","first","sym","protect","packed","local"]
lines=[]
expected=[]
for key,r in d["main"].items():
    scene,w=key.split("-")
    lines.append(f"{scene} {w}")
    times=r["msMedianP95MeanMax"]
    options=[]
    for i,(name,build,fmt) in enumerate(zip(names,["tile","first","sym","convertProtect","packNow","localNow"],[0,0,0,1,2,3],strict=True)):
        p=d["small"][scene][name]["peaks"]
        v=r["check"][name]
        lines.append(" ".join(map(str,[fmt,times[name][1],times[build][1],max(p["rgb"],v["rgb"]),
                         max(p["alpha"],v["alpha"]),p["display"],max(p["temporalRGB"],p["seamMotion"])])))
        if v["eligible"]:
            options.append((i,times[build][1],times[name][1]))
    limited=min((x for x in options if names[x[0]]!="protect"),key=lambda x:x[2])[0]
    expected.append((scene,w,*[min(options,key=lambda x:x[j])[0] for j in (1,2)],limited))
proc=subprocess.run([str(Path("select.exe").resolve())],input="\n".join(lines)+"\n",text=True,capture_output=True,check=True)
out={}
for line,check in zip(proc.stdout.splitlines(),expected,strict=True):
    scene,w,cold,warm,limited=line.split()
    assert (scene,w,int(cold),int(warm),int(limited))==check
    out[f"{scene}-{w}"]=dict(cold=names[int(cold)],warm=names[int(warm)],limited=names[int(limited)])
print(out)
Path("selection.json").write_text(json.dumps(out,indent=2)+"\n",newline="\n")
