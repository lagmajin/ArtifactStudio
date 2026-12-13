"""Timing-only serial reuse probe. Run from the phase11 output directory."""
from pathlib import Path
import hashlib,json
import numpy as np
import sys

if "generate" in sys.argv:
    s=Path("adaptive.cpp").read_text()
    s=s[:s.index("    const char* modes[]")]+'''    const char* modes[]={"sym3","protect3","sym5","protect5"};
'''+s[s.index("    auto dispatch="):]
    s=s[:s.index("            switch(mode)")]+'''            if(mode&1) convert();
            for(U n=0;n<(mode<2?3u:5u);n++){
                if(n) sync();
                dispatch((mode&1)?20:16,7);
            }
'''+s[s.index("            vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM"):]
    s=s.replace("j<10;j++","j<4;j++").replace("(step+j)%10","(step+j)%4").replace("if(timingOnly) for(U i=0;i<10","if(timingOnly) for(U i=0;i<4")
    s=s.replace("const bool timingOnly=argc==5;","if(argc!=5) return 1; const bool timingOnly=true;")
    Path("reuse.cpp").write_text(s,newline="\n")
    sys.exit()

results={}
for scene in (1,2,3):
    p=Path(f"{scene}/reuse.txt")
    data={}
    for line in p.read_text().splitlines()[1:]:
        name,_,*values=line.split()
        t=np.array(values,float)
        assert t.size==200 and np.isfinite(t).all() and (t>0).all()
        data[name]=[round(float(v),6) for v in (np.median(t),np.sort(t)[189])]
    assert set(data)=={"sym3","protect3","sym5","protect5"}
    print(scene,data)
    results[scene]=dict(msMedianP95=data,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
Path("reuse.json").write_text(json.dumps(results,indent=2)+"\n",newline="\n")
