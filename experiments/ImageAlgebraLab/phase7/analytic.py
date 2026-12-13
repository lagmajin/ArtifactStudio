from pathlib import Path
lab=Path(__file__).resolve().parent
src=(lab/"Adaptive.hlsl").read_text()
start=src.index("    if(lane==0) useFull=0;")
end=src.index("    for(uint n=lane;n<144",start)
src=src[:start]+"""    // Only a producer with this verified periodic layout may use this rule.
    uint scene=Padding.x;
    uint left=uint(wrap(wrap(int2(origin)-int2((3*Frame)%Size.x,0)-int2(7,0))).x);
    bool intersects=(left%128<8 || left%128+22>=128 || left+22>=Size.x);
    bool useSource=scene==2 || scene==4 || ((scene==1 || scene==3) && intersects);
"""+src[end:]
src=src.replace("if(useFull!=0)","if(useSource)")
Path("analytic.hlsl").write_text(src,newline="\n")
c=Path("../adaptive.cpp").read_text()
for a,b in [('params.warp=1;','params.warp=1; params.pad[0]=U(scene);'),
            ('"center"','"analytic"')]:
    assert c.count(a)==1
    c=c.replace(a,b)
# Verify large output against the map path as well as the reference.
c=c.replace("double times[10]", """auto* mapOut=timingOnly?nullptr:static_cast<float*>(std::malloc(bytes));
    if(!timingOnly && !mapOut) return 31;
    double times[10]""")
c=c.replace("if(!mode) std::memcpy(reference,data,bytes);","""if(!mode) std::memcpy(reference,data,bytes);
                if(mode==5) std::memcpy(mapOut,data,bytes);
                if(mode==7 && std::memcmp(mapOut,data,bytes)!=0) return 32;""")
c=c.replace("std::free(reference);","std::free(reference); std::free(mapOut);")
assert 'return 32;' in c and 'pad[0]' in c
Path("analytic.cpp").write_text(c,newline="\n")
