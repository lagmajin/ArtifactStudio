"""Specialize the existing headless D3D12 probe without changing experiment 59."""
from pathlib import Path
lab=Path(__file__).resolve().parent
s=(lab.parent/"phase59/probe.cpp").read_text()
s='#include <iae/Speculation.hpp>\n'+s
s=s.replace('pred=texture("predicted");','pred=texture("predicted"),autoOut=texture("adaptive");')
s=s.replace("srb[4]","srb[5]").replace("pipe[i==3?2:i]","pipe[i>=3?2:i]")
s=s.replace("spec=bind(3,bg,pred);","spec=bind(3,bg,pred),adaptive=bind(4,bg,autoOut);")
s=s.replace("    int x=0;","    speculation::History history;\n    int x=0;")
s=s.replace("        bool miss=t && (t%5==2 || t%5==4);","""        unsigned slot=t%60;
        double slack=slot<20?.5:slot<40?0.:.25;
        bool allow=history.allow(slack,true,t>0,false);
        bool miss=slot==11 || (slot>=40 && slot%3!=0);""")
a=s.index("        double plain=")
b=s.index("        old=actual;",a)
s=s[:a]+"""        double plain=0,early=0,repair=0,pre=0,late=0;
        for(unsigned j=0;j<3;j++){
            switch((j+t)%3){
            case 0: plain=draw(old,actual,normal); break;
            case 1:
                early=draw(old,predicted,spec);
                if(miss)repair=draw(predicted,actual,spec);
                break;
            case 2:
                if(allow){
                    pre=draw(old,predicted,adaptive);
                    if(miss)late=draw(predicted,actual,adaptive);
                }else late=draw(old,actual,adaptive);
                break;
            }
        }
        if(!timing){
            draw({},actual,normal,true);
            read(ref,true);read(base,false);read(pred,false);read(autoOut,false);
        }
        history.observe(!miss,pre+late);
        std::printf("frame %u %d %.3f %d %.9f %.9f %.9f %.9f %.9f\\n",
            t,int(miss),slack,int(allow),plain,early,repair,pre,late);
"""+s[b:]
assert "history.allow" in s and "bind(4,bg,autoOut)" in s
if Path.cwd().name=="phase66":
    s=s.replace("bool allow=history.allow","bool allow=history.recentHitStreak() && history.allow")
Path("adaptive.cpp").write_text(s,newline="\n")
