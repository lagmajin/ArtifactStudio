from pathlib import Path
lab=Path(__file__).resolve().parent
shader=(lab/"Temporal.hlsl").read_text()
old="return float4(c.rgb*Gain,c.a);"
assert old in shader
shader=shader.replace(old,"""precise float3 z=c.rgb*Gain;
    float phase=.071*float(timeAt(min(age,2u)));
    [loop] for(uint k=0;k<32;k++)
        z+=.02*c.a*sin(z*2.5+phase+float(k)*.25);
    return float4(z,c.a);""")
Path("dynamic.hlsl").write_text(shader,newline="\n")
src=Path("../temporal.cpp").read_text()
def change(old,new):
    global src
    assert src.count(old)==1
    src=src.replace(old,new)

change("const U passes=(!timingOnly && step && !hit)?8:7;",
       "const U passes=timingOnly?3u:((step && !hit)?8u:7u);")
change("U mode=timingOnly?(step+j)%7:", """constexpr U candidates[]={2,3,6};
            U mode=timingOnly?candidates[(step+j)%3]:""")
change("            begin();","""            if(mode==1||mode==4||mode==5) continue;
            begin();""")
change('std::printf("%s ms",modes[i]);','if(i!=2 && i!=3 && i!=6) continue; std::printf("%s ms",modes[i]);')
Path("dynamic.cpp").write_text(src,newline="\n")
