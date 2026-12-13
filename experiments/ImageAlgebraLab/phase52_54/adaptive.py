from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab/"generate.py"))
p=Path("adaptive.cpp")
s=p.read_text()
a=s.index("        for(U j=0;j<(timingOnly")
s=s[:a]+"""        auto route=choose(fine,(int(w)*3/4-131)/16,stage==30);
        std::printf("route %u %u\\n",step,route);
"""+s[a:]
s=s.replace("U pipeline=pipelines[mode];","U pipeline=mode==1?route:pipelines[mode];")
s=s.replace('"small","cached"','"adaptive","cached"')
p.write_text('#include "Route.hpp"\n'+s,newline="\n")
