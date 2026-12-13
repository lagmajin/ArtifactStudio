from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase12/generate.py"))
body=Path("PackedBody.hlsli").read_text()
Path("LocalBody.hlsli").write_text(body.replace("packedFilter","localFilter").replace("unpackSource","readLocal"),newline="\n")
producer=(lab.parent/"phase89/Producer.hlsl").read_text()
assert producer.count("Save[p]=v;")==1
producer=producer.replace("Save[p]=v;", """if(s==5) v=float4(float(x)/(Size.x-1),float(y)/(Size.y-1),float(x+y)/(Size.x+Size.y-2),1);
        if(s==6){
            uint3 z=(x+y*Size.x)+uint3(1201,827133,435577);
            z^=z>>16; z*=0x7feb352du; z^=z>>15; z*=0x846ca68bu; z^=z>>16;
            v=float4(float3(z>>8)/16777216.0,1);
        }
        Save[p]=v;""")
Path("Producer.hlsl").write_text(producer,newline="\n")
p=Path("adaptive.cpp")
s=p.read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
edit("i==1?(w+7)/8:w,i==1?(h+7)/8:h","i==1?2*((w+15)/16):w,i==1?(h+15)/16:h")
edit("configs[10]={0,0,0,7,3}","configs[10]={0,0,0,1,3}")
edit("configs[12]={0,0,3,7,4}","configs[12]={0,1,3,7,4}")
edit('"DecodeCS"}','"DecodeCS","LocalCS","LocalReadCS"}')
edit("pipe[25]","pipe[27]")
edit("i<25;i++","i<27;i++")
assert s.count("dispatch(23,10)")==2 and s.count("dispatch(24,12)")==2
s=s.replace("dispatch(23,10)","dispatch(25,10)").replace("dispatch(24,12)","dispatch(26,12)")
edit('"strict"', '"local"')
edit('"strictNow"', '"localNow"')
p.write_text(s,newline="\n")
with open("entries.txt","a",newline="\n") as f:
    f.write("LocalCS\nLocalReadCS\n")
