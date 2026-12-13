"""Derive the same Vulkan probe, retaining a separate unculled fused path."""
from pathlib import Path
import runpy

lab=Path(__file__).resolve().parent
base=lab.parent/"phase30_33"
runpy.run_path(str(base/"integrate.py"))
p=Path("adaptive.cpp")
s=p.read_text().replace("iae/Damage.hpp","iae/CoveredDamage.hpp")
s=s.replace("257?60:8","257?60:12")
s=s.replace("(frame*11)%","(frame*11+(w==257?0:w/8-33))%")
s=s.replace('"partial","envelope"','"visible","unculled"')
s=s.replace("        params.frame=frame;", """        Plan visible;
        const LeftCover cover{int(w*5/8+3),stage==30?.999f:1.f,true};
        if(!buildVisible(old,now,change,2,cover,visible)) return 13;
        if(stage==30 && visible.tiles!=fine.tiles) return 14;
        params.frame=frame;""")
s=s.replace("coarse.count,fine.count,coarse.tiles,fine.tiles","fine.count,visible.count,fine.tiles,visible.tiles")
s=s.replace("mode==4?coarse:fine","mode==4?fine:visible")
assert "mode==4?fine:visible" in s and "visible.tiles" in s
p.write_text(s,newline="\n")
h=(base/"Integrated.hlsl").read_text()
assert h.count("    return v;")==1
h=h.replace("    return v;",(lab/"Cover.hlsli").read_text().rstrip())
Path("Cover.hlsl").write_text(h,newline="\n")
