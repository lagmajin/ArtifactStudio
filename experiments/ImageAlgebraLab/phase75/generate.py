"""Offline specialization of just the two validated graphs."""
from pathlib import Path
lab=Path(__file__).resolve().parent
h=(lab.parent/"phase30_33/Integrated.hlsl").read_text()
for animated in (0,1):
    q="float(Frame%17)/16" if animated else ".375"
    source=h.replace("Stage==30 ? .375 : float(Frame%17)/16",q)
    source=source.replace("    if(Stage==32) v.rgb+=float(Frame%13)/64*v.a;","")
    source=source.replace("z.rgb*Gain","z.rgb*.73").replace("void FusedCS","void FixedCS")
    assert "Stage==" not in source and "void FixedCS" in source
    Path(f"fixed{animated}.hlsl").write_text(source+(lab/"Planar.hlsli").read_text(),newline="\n")

s=(lab.parent/"phase59/probe.cpp").read_text()
s=s.replace('pred=texture("predicted")','pred=texture("fixed"),planes=texture("planar")')
s=s.replace("pipe[3]","pipe[5]").replace("srb[4]","srb[5]").replace("pipe[i==3?2:i]","pipe[i]")
s=s.replace('"FusedCS"}','"FusedCS","FixedCS","PlanarCS"}').replace("i<3;i++","i<5;i++")
s=s.replace('std::snprintf(name,sizeof(name),"%s.dxil",entries[i]);',
    'std::snprintf(name,sizeof(name),"%s%s.dxil",entries[i],i<3?"":animated?"1":"0");')
s=s.replace("spec=bind(3,bg,pred);","spec=bind(3,bg,pred),planar=bind(4,bg,planes);")
a=s.index("        auto predicted=actual;")
b=s.index("        old=actual;",a)
s=s[:a]+"""        double gpu[3]{};
        diligent::Pass passes[]={normal,spec,planar};
        for(int j=0;j<3;j++){
            unsigned i=(t+j)%3;
            gpu[i]=draw(old,actual,passes[i]);
        }
        if(!timing){
            draw({},actual,normal,true);
            read(ref,true);read(base,false);read(pred,false);read(planes,false);
        }
        std::printf("frame %u %.9f %.9f %.9f\\n",t,gpu[0],gpu[1],gpu[2]);
"""+s[b:]
assert "pipe[5]" in s and "planar=bind" in s
Path("special.cpp").write_text(s,newline="\n")
