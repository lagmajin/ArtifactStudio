from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase49_51/generate.py"))
p=Path("adaptive.cpp")
s=p.read_text().replace('"whole","cached","rebuild","unculled","direct"','"small","cached","wave","unculled","batch"')
s=s.replace('"DirectCS"}','"SmallCS","WaveCS","BatchCS"}').replace("pipe[7]","pipe[9]")
s=s.replace("for(U i=0;i<7;i++){\n        char path","for(U i=0;i<9;i++){\n        char path")
s=s.replace("U offset[]={U(r.x),U(r.y)};", """U offset[]={U(r.x),U(r.y)};
        if(p==8){
            offset[0]|=U(r.r)<<16;
            r.r=r.x+(r.r-r.x+3)/4;
        }""")
s=s.replace("            }else if(mode==1){\n                dispatch(2,set,entire);","")
a=s.index("                if(mode==3){dispatch")
b=s.index("                for(int k=0;k<fine.count",a)
s=s[:a]+"""                constexpr U pipelines[]={0,6,5,7,2,8};
                U pipeline=pipelines[mode];
"""+s[b:]
assert "i<9;i++" in s and "offset[0]|=" in s and '"batch"' in s and "mode==1){" not in s
p.write_text(s,newline="\n")
p=Path("Cover.hlsl")
p.write_text(p.read_text()+(lab/"Compact.hlsli").read_text(),newline="\n")
