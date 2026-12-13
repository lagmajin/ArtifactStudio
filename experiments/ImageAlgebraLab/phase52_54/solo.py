from pathlib import Path
import statistics as st
import hashlib,json,math
out={}
for stage in (52,54):
    for run in range(2):
        for i,n in enumerate("adaptive cached wave unculled batch".split(),1):
            p=Path(str(stage),f"solo-{run}-{i}.txt")
            values=[float(x) for row in p.read_text().splitlines() if row.startswith(n+" ms ") for x in row.split()[2:]]
            assert len(values)==200 and all(math.isfinite(v) and v>0 for v in values)
            result=dict(median=st.median(values),mean=st.mean(values),p95=sorted(values)[189])
            print(stage,run,n,*(round(v,5) for v in result.values()))
            out[str(p)]=dict(mode=n,ms=result,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
Path("solo.json").write_text(json.dumps(out,indent=2)+"\n",newline="\n")
