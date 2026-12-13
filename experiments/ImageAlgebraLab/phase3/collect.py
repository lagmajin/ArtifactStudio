from evaluate import json,sha,timing,Path

doc=json.loads(Path("results.json").read_text())
folder=Path("crossover")
doc["sine"]={}
doc["sineHashes"]={p.name:sha(p) for p in [folder/"sine.hlsl",folder/"heavy.cpp",*sorted(folder.glob("*.spv"))]}
for n in (8,32,64,256,512):
    row=timing(folder/f"long-{n}.txt")
    row["hashes"]={}
    values=[n]
    for mode in ("reference","split","direct","tile"):
        file=folder/f"3840x2160_{n}_{mode}.raw"
        assert file.stat().st_size==3840*2160*16
        digest=sha(file)
        row["hashes"][mode]=digest
        values.extend((round(1000*row["msMedianP95"][mode][1],3),int(digest==row["hashes"]["reference"])))
    print(*values)
    doc["sine"][n]=row
Path("summary.json").write_text(json.dumps(doc,indent=2)+"\n",newline="\n")
