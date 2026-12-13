"""Reuse the phase 7 metrics with the new dispatch names."""
from pathlib import Path
from math import log10
import json, hashlib, sys, os
import numpy as np
lab=Path(__file__).resolve().parent
base=lab.parent/"phase7"
sys.path.insert(0,str(lab.parent/"phase6"))
from evaluate import read,display,valid_ssim

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

# Keep the same display transform, masks, SSIM and temporal error reduction.
s=(base/"evaluate.py").read_text()
s=s[s.index("def sequence"):s.index('if __name__')]
s=s[:s.index("            # Independent oracle")]+s[s.index("            err=out-ref"):]
s=s.replace("color center classify convert","stable direct split joint")
s=s.replace('("classify","convert")','("split","joint")')
exec(s,dict(globals(),sha=digest),scope:={})
sequence=scope["sequence"]

if "small" in sys.argv:
    for scene in range(5):
        os.chdir(str(scene))
        try:
            stats=sequence(scene)
            for t in range(60):
                assert digest(Path(f"direct-{t}.raw"))==digest(Path(f"first-{t}.raw"))
            Path("quality.json").write_text(json.dumps(stats,indent=2)+"\n",newline="\n")
        finally:
            os.chdir("..")
    sys.exit()

s=(base/"collect.py").read_text()
s=s[s.index("def measured"):s.index("doc=dict")].replace('("convert","classify")','("joint","split")')
exec(s)
doc=dict(date="2026-12-13",backend="Vulkan",gpu="RTX 4070 Ti",warmup=30,samples=200,
         small={},main={},hashes={})
for scene in range(5):
    stats=json.loads(Path(f"{scene}/quality.json").read_text())
    for name,r in stats.items():
        p=r["peaks"]
        r["videoPass"]=p["rgb"]<=2**-10 and p["alpha"]<=2**-20 and p["display"]<=1/255 and max(p["temporalRGB"],p["seamMotion"])<=1.03e-4
    doc["small"][scene]=stats
    print(scene,[(n,round(r["peaks"]["temporalRGB"]*1e6,2),r["videoPass"]) for n,r in stats.items() if n in ("first","adaptive","guard","stable")])
    if scene in (0,4): continue
    for w in (3840,7680):
        r=measured(scene,w,False)
        assert r["check"]["first"]==r["check"]["direct"]
        times=r["msMedianP95MeanMax"]
        for n,v in r["check"].items():
            v["eligible"]=stats[n]["videoPass"] and v["rgb"]<=2**-10 and v["alpha"]<=2**-20
        doc["main"][f"{scene}-{w}"]=r
        print(scene,w,*[n+"=%.3f/%.3f"%tuple(times[n][:2]) for n in ("first","guard","adaptive","stable","direct","split","joint")])
for p in [lab/"Producer.hlsl",lab/"generate.py",lab/"measure.py",lab/"run.ps1",base/"evaluate.py",base/"collect.py",Path("adaptive.cpp"),*sorted(Path(".").glob("*.spv"))]:
    doc["hashes"][p.name]=digest(p)
Path("results.json").write_text(json.dumps(doc,indent=2,allow_nan=False)+"\n",newline="\n")
