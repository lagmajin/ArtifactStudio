from evaluate import Path, json, sha, run, timing
lab = Path(__file__).resolve().parent
doc = json.loads(Path("phase2.json").read_text())
wide = Path("wide")
doc["hashes"].update({p.name:sha(p) for p in (lab/"Wide.hlsl",lab/"wide.py",wide/"FlowWideCS.spv",
                       wide/"wide.cpp",wide/"ramp.cpp",lab/"evaluate.py")})
doc["ramp"] = {}
for key in ("257x131_64","3840x2160_64"):
    doc["ramp"][key]=run(key,wide/"ramp",False,"fWide")
for w in (3840,7680):
    key = f"{w}x{w*9//16}_64"
    p = wide/f"long-{w}-64.txt"
    out = run(key,wide,True,"fWide")
    r = doc["runs"][key]
    for name in ("gRef","fRef"):
        assert out[name]["sha256"]==r["output"][name]["sha256"]
    r["paired"]=dict(output=out,msMedianP95Max=timing(p),timingSHA256=sha(p))
    print(key,r["paired"]["msMedianP95Max"])
Path("results.json").write_text(json.dumps(doc,indent=2)+"\n",newline="\n")
