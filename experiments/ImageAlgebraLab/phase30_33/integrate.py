"""Specialize the offline runner for end-to-end composition and filtering."""
from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab/"generate.py"))
p=Path("adaptive.cpp")
s=p.read_text().replace("DiffCS","FusedCS")
s=s.replace('"bounds","regions","diff","nohalo","copy","compose"',
            '"whole","two","partial","envelope","copy"')
s=s.replace("times[7]","times[6]").replace("if(timingOnly) for(U i=0;i<7;i++)","if(timingOnly) for(U i=0;i<6;i++)")
s=s[:s.index("        // Input composition")]+"""        for(U j=0;j<6;j++){
            U mode=timingOnly?(step+j)%6:j;
            U target=mode==5?8+parity:3+mode;
            U set=2+6*(mode==5?parity:unsigned(mode==2))+mode;
"""+s[s.index("            begin();",s.index("        // Input composition")):]
s=s[:s.index("            if(mode==6) dispatch")]+"""            if(mode==0){
                dispatch(0,0,entire); sync(); dispatch(1,set,entire);
            }else if(mode==1){
                dispatch(2,set,entire);
            }else if(mode==2){
                // No halo needed on the pointwise producer. The consumer needs radius 2.
                for(int k=0;k<bad.count;++k) dispatch(0,1,bad.groups[k]);
                if(bad.count) sync();
                for(int k=0;k<fine.count;++k) dispatch(1,set,fine.groups[k]);
            }else{
                const auto& plan=mode==4?coarse:fine;
"""+s[s.index("                if(mode==5 &&"):]
s=s.replace("dispatch(1,set,plan.groups[k]);","dispatch(2,set,plan.groups[k]);")
s=s.replace("&& mode!=6","").replace("                if(mode==6) continue;\n","")
s=s.replace("bad","producerPlan")
assert "mode==6" not in s and "times[6]" in s
p.write_text(s,newline="\n")
