from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase40_42/generate.py"))
p=Path("adaptive.cpp")
s=p.read_text().replace("iae/CoveredDamage.hpp","Circle.hpp")
s=s.replace('"two","visible"','"guard","visible"')
s=s.replace('"FusedCS"}','"FusedCS","GuardCS"}').replace('pipe[3]','pipe[4]').replace("i<3;i++","i<4;i++")
start=s.index("        const LeftCover")
end=s.index("        params.frame=frame;",start)
s=s[:start]+"""        carve(fine,int(w),int(h),stage!=30,visible);
"""+s[end:]
start=s.index("                // No halo needed")
end=s.index("            }else{",start)
s=s[:start]+"""                for(int k=0;k<fine.count;++k) dispatch(3,set,fine.groups[k]);
"""+s[end:]
assert "GuardCS" in s and "pipe[4]" in s
p.write_text(s,newline="\n")
p=Path("Cover.hlsl")
s=p.read_text().replace("float4 composeAt",(lab/"Circle.hlsli").read_text()+"\nfloat4 composeAt")
s=s.replace("p.x<int(Size.x*5/8+3)","disk(p-center())")
s+="""
[numthreads(16,16,1)] void GuardCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex){
    if(hiddenTile(g.xy)) return;
    shade(g.xy,lane,true);
}
"""
assert "disk(p-center())" in s
p.write_text(s,newline="\n")
