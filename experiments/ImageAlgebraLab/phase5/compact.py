from pathlib import Path
src=Path("../seed/seed.cpp").read_text()
shader=Path("../seed/seed.hlsl").read_text()
a=shader.index("    Save[id.xy]=a;")
b=shader.index("}",a)
shader=shader[:a]+"""    // Read before write, no cross-pixel use of the old surface.
    float4 oldValue=Save[id.xy];
    Output[id.xy]=mix3(a,Previous.Load(int3(id.xy,0)),oldValue);
    Save[id.xy]=a;
"""+shader[b:]
Path("compact.hlsl").write_text(shader,newline="\n")


def edit(a,b):
    global src
    assert src.count(a)==1,a
    src=src.replace(a,b)


edit("U a=i+1,b=(i+2)%3+1,c=(i+1)%3+1;","U a=i%2+1,b=2-i%2,c=3;")
edit("slot=9+3*(t%3)","slot=9+3*(t%2)")
edit("U t=step,rev=1,cut=0,warp=0;","U t=timingOnly?step+17*(step/10):step,rev=1,cut=0,warp=0;")
edit('U passes=timingOnly?3u','U passes=timingOnly?2u')
edit('candidates[]={2,3,6}','candidates[]={2,6}')
edit('candidates[(step+j)%3]','candidates[(step+j)%2]')
edit("if(i!=2 && i!=3 && i!=6)","if(i!=2 && i!=6)")
# Readback comparisons use the original sequence and a second mixed playback sample.
edit('if(argc!=3 && argc!=4) return 1;', 'if(argc<3 || argc>5) return 1;\n    const bool mixed=argc==5;')
edit('timingOnly?230:(w==257?72:5)','timingOnly?230:(mixed?30:(w==257?72:5))')
edit('if(!timingOnly && w==257 && step>=60){','if(mixed) t=step+17*(step/10);\n        else if(!timingOnly && w==257 && step>=60){')
edit('if(w==257) {','if(w==257 && !mixed) {')
Path("compact.cpp").write_text(src,newline="\n")
