"""Consolidate capacity sweep and display metrics. Run from output/ImageAlgebraLab."""
import hashlib
import json
from pathlib import Path
from report import measured


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


doc = json.loads(Path("measurements.json").read_text())
lab = Path(__file__).resolve().parent
doc["replayHashes"] = {p.name:digest(p) for p in (lab/"Planner.hpp",lab/"replay.cpp",lab/"detail.py",lab/"paired.ps1")}
for key, row in doc["results"].items():
    w,a = map(int,key.replace("x2160","").replace("x4320","").split("_"))
    row["tileVsDirectDisplay"] = json.loads(Path(key+"_detail.json").read_text())
    m = row["timeMsMedianP95Max"]
    stats = row["quality"]
    for mode in ("shared","ordered"):
        assert stats[mode]["sha256"]==stats["direct"]["sha256"]
    extra = 0
    if a in (8,64):
        paired = Path(f"paired-{w}-{a}.txt")
        row["paired"] = dict(timeMsMedianP95Max=measured(paired),rawTimingSHA256=digest(paired))
        for cap in (384,512):
            folder = Path(f"capacity{cap}")
            path = folder/f"long-{w}-{a}.txt"
            variant = dict(timeMsMedianP95Max=measured(path),rawTimingSHA256=digest(path),
                           shader=digest(folder/"OrderedCS.spv"),tileShader=digest(folder/"TileCS.spv"))
            if cap==384 and a==64:
                variant["hashes"]={mode:digest(folder/f"{key}_{mode}.raw") for mode in ("direct","ordered","tile")}
                for mode,val in variant["hashes"].items():
                    assert stats[mode]["sha256"]==val
                m = row["paired"]["timeMsMedianP95Max"]
                extra = m["wide384"][1]
            row[str(cap)] = variant
    print(w,a,*(round(1000*v,4) for v in (m["direct"][1],m["shared"][1],m["ordered"][1],extra,m["tile"][1])))
Path("summary.json").write_text(json.dumps(doc,indent=2)+"\n",newline="\n")
