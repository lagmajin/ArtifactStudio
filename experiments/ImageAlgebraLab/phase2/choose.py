"""Emit measured, fixture-qualified options for the offline C++ partitioner."""
import json
from pathlib import Path

d = json.loads(Path("results.json").read_text())
for w in (3840,7680):
    for a in (8,64):
        r = d["runs"][f"{w}x{w*9//16}_{a}"]
        if a==64:
            r = r["paired"]
        for group in ("g","f"):
            names = [n for n in r["msMedianP95Max"] if n.startswith(group)]
            assert len(names)==4
            for n in names:
                eligible = all(case[n]["identical"] for case in
                               [r["output"],*d["ramp"].values(),
                                *(v["output"] for v in d["runs"].values())] if n in case)
                # The frozen approximation can never be promoted based on samples.
                eligible &= n!="fFrozen"
                p95 = r["msMedianP95Max"][n][1]*1000
                print(w,a,n,round(p95,4),int(eligible))
