"""Reuse the stage 40 harness with a moving screen-space wipe."""
from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase40_42/generate.py"))
p=Path("adaptive.cpp")
s=p.read_text()
start=s.index("        Plan coarse,fine,producerPlan;")
end=s.index("        params.frame=frame;",start)
s=s[:start]+"""        Plan fine,producerPlan,visible;
        auto edge=[&](unsigned t){
            return int(w*5/8+3)+7*(std::abs(int(t%32)-16)-8);
        };
        int a=edge(unsigned(old.frame)), b=edge(frame);
        Rect band{std::min(a,b),0,std::max(a,b),int(h)};
        if(!build(old,now,change,2,false,fine,band) ||
           !build(old,now,change,0,false,producerPlan,band) ||
           !buildWipe(old,now,change,2,a,b,stage==30?.999f:1.f,visible)) return 13;
        if(stage==30 && visible.tiles!=fine.tiles) return 14;
"""+s[end:]
p.write_text(s,newline="\n")
p=Path("Cover.hlsl")
s=p.read_text()
assert "int(Size.x*5/8+3)" in s
p.write_text(s.replace("int(Size.x*5/8+3)","int(Size.x*5/8+3)+7*(abs(int(Frame%32)-16)-8)"),newline="\n")
