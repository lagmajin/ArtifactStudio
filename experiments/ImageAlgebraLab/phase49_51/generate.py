from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase40_42/generate.py"))
p=Path("adaptive.cpp")
s=p.read_text().replace('"two","visible","unculled","copy"','"cached","rebuild","unculled","direct","reduce"')
s=s.replace('"FusedCS"}','"FusedCS","MaskCS","ReduceCS","CachedCS","DirectCS"}').replace("pipe[3]","pipe[7]").replace("i<3;i++","i<7;i++")
s=s.replace("configs[parity]={0,0,0,1+parity,7};","configs[parity]={0,2,9,1+parity,7};")
s=s.replace("{1+parity,2-parity,0,mode==5?8+parity:3+mode,0}","{1,2,9,3+mode,0}")
s=s.replace("    VkDescriptorSetLayoutBinding","    configs[14]={0,0,0,2,7}; configs[15]={0,2,0,9,7};\n    VkDescriptorSetLayoutBinding",1)
s=s[:s.index("        const LeftCover")]+"""        visible=fine;
"""+s[s.index("        params.frame=frame;"):]
s=s.replace("times[6]","times[7]").replace("if(timingOnly) for(U i=0;i<6;i++)","if(timingOnly) for(U i=0;i<7;i++)")
s=s[:s.index("        for(U j=0;j<6;j++){")]+"""        if(!step){
            begin(); sync(); dispatch(3,14,entire); sync(); dispatch(4,15,entire); sync(); submit();
        }
        for(U j=0;j<(timingOnly?7u:6u);j++){
            U mode=timingOnly?(step+j)%7:j;
            U target=3+mode;
            U set=2+mode;
"""+s[s.index("            begin();",s.index("        for(U j=0;j<6;j++){")):]
s=s[:s.index("            }else if(mode==2){")]+"""            }else if(mode==6){
                dispatch(4,15,entire);
            }else{
                if(mode==3){dispatch(4,15,entire); sync();}
                U pipeline=mode==4?2:mode==5?6:5;
                for(int k=0;k<fine.count;++k) dispatch(pipeline,set,fine.groups[k]);
            }
"""+s[s.index("            vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM"):]
assert '"reduce"' in s and "configs[15]" in s and "pipe[7]" in s
p.write_text(s,newline="\n")
p=Path("Cover.hlsl")
h=(lab.parent/"phase30_33/Integrated.hlsl").read_text()
h=h.replace("    return v;", """    float a=Previous.Load(int3(p,0)).x;
    return float4(float3(.08,.32,.7)*a,a)+(1.-a)*v;""")
h+=(lab/"Mask.hlsli").read_text()+"""
[numthreads(16,16,1)] void CachedCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex){
    if(!Reset && Summary.Load(int3(g.xy+Area.origin,0)).x==1.) return;
    shade(g.xy,lane,true);
}
[numthreads(16,16,1)] void DirectCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex){
    if(!Reset && opaque(16*(g.xy+Area.origin),lane)) return;
    shade(g.xy,lane,true);
}
"""
p.write_text(h,newline="\n")
