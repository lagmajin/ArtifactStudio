from pathlib import Path
import json

d=json.loads(Path("results.json").read_text())
for family in ("main","analytic"):
    for key,row in d[family].items():
        scene,w=key.split("-")
        print(scene,w,int(family=="analytic"))
        for name,cost in row["msMedianP95MeanMax"].items():
            score=d["small"][scene]["adaptive" if name=="analytic" else name]
            numeric=row["check"][name]
            storage={"half":1,"guard":2,"adaptive":2,"color":2,"analytic":2,
                     "center":2,"classify":2,"convert":3}.get(name,0)
            requirement={"adaptive":1,"color":1,"analytic":2,"center":3}.get(name,0)
            e=score["peaks"]
            print(name,storage,requirement,int(score["identical"] and numeric["identical"]),
                  max(e["rgb"],numeric["rgb"]),max(e["alpha"],numeric["alpha"]),e["display"],
                  e["temporalRGB"],e["temporalAlpha"],cost[1],cost[2])
