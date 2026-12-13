"""Offline policy inputs for measured series. Avoid mixing experiments."""
import json
from pathlib import Path
d=json.loads(Path("results.json").read_text())
for w in (3840,7680):
    for tag in ("joint","dynamic","seed","compact"):
        r=d[tag][str(w)]
        m=r["timing"]["msMedianP95MeanMax"]
        def pair(a,b):
            return (m[a][2],m[b][2],m[a][1],m[b][1],1)
        rows=[(0,0,0,0,0)]*5
        rows[0]=pair("tile","tile")
        if tag=="joint":
            rows[1]=pair("joint","joint")
            rows[2]=pair("basisCold","basis")
        elif tag=="compact":
            # Calibrated at 10% misses only. Use the whole observed distribution.
            rows[4]=pair("ring","ring")
        else:
            rows[3]=pair("ringCold" if tag=="dynamic" else "seed","ring")
        print(w,tag,*(v for row in rows for v in row))
