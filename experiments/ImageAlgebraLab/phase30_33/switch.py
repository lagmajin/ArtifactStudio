"""Generate the stage 39 mixed path from the same runner and stage 37 training data."""
from pathlib import Path
from statistics import median
import runpy,json
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab/"integrate.py"))
names="reference whole two partial envelope copy".split()
def train(stage,width):
    rows=Path("../phase34_37",str(stage),f"time-{width}.txt").read_text().splitlines()
    plans=[list(map(int,r.split()[1:])) for r in rows if r.startswith("plan ")][30:130]
    samples={r.split()[0]:list(map(float,r.split()[2:102])) for r in rows if " ms " in r}
    total=width//16*width*9//256
    bins=[0 if p[2] or p[6]>=total else 1 if p[6]*16<=total else 2 if p[6]*3<=total else 3 for p in plans]
    table=[]
    for b in range(4):
        values=[[v for v,k in zip(samples[n],bins) if k==b] for n in names]
        if len(values[0])<8:
            table.append([0]*6)
            continue
        table.append([sorted(v)[(len(v)*95+99)//100-1] if i<2 or median(v)<.95*median(values[1]) else 0
                      for i,v in enumerate(values)])
    return table

profiles={w:train(37,w) for w in (3840,7680)}
Path("profiles.json").write_text(json.dumps(dict(stress=profiles,animated8k=train(35,7680)),indent=2)+"\n",newline="\n")
code=""
for w,table in profiles.items():
    code+=f"constexpr Profile table{w}[]={{"+",".join("{{"+",".join(map(str,row))+"}}" for row in table)+"};\n"
p=Path("adaptive.cpp")
s=p.read_text().replace("iae/Damage.hpp","iae/TemporalPlan.hpp").replace("257?60:8","257?60:16")
start=s.index("            if(mode==0){")
end=s.index("                if(mode==5 &&",start)
block=s[start:end].replace("mode==","route==")
s=s[:start]+"""            U route=mode==3?chosen:mode;
"""+block+s[end:]
marker="        for(U j=0;j<6;j++){"
assert s.count(marker)==1
s=s.replace(marker,code+"""        const unsigned total=entire.r*entire.b;
        const auto& profile=(w==7680?table7680:table3840)[coverage(fine,total)];
        U chosen=unsigned(selectPath(fine,total,{!params.reset,true,false,false},profile));
        std::printf("choice %u %u\\n",step,chosen);
"""+marker)
p.write_text(s,newline="\n")
