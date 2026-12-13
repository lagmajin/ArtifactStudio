from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase6"/"generate.py"))
s=Path("relax.cpp").read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)


def splice(start,end,body):
    global s
    i=s.index(start)
    s=s[:i]+body+s[s.index(end,i):]


edit("if(argc!=3 && argc!=4)", "if(argc!=4 && argc!=5)")
edit("const bool timingOnly=argc==4;","const bool timingOnly=argc==5;\n    const int scene=std::atoi(argv[3]);")
splice("        const U q=", "    }", """        bool band=scene==1?x%128<8:scene==2?x%16==0:scene==3?x%128<8:scene==4;
        float alpha=band?.713f:1.f;
        float r=band && scene!=3?63.73f:float(x%97)/96.f-.25f;
        p[0]=r*alpha;
        p[1]=float((x+y)%31)/30.f*alpha;
        p[2]=(x%113==y%113?.91f:.18f)*alpha;
        p[3]=alpha;
""")
edit("ci.extent={w,h,1};","ci.extent={i==1?(w+7)/8:w,i==1?(h+7)/8:h,1};")
edit("{0,0,0,8,7},{8,0,0,7,4}","{0,0,0,1,7},{8,1,0,7,4}")
kernels="Now Prev Old Mix Tile First Half Guard Adaptive Color Center Classify".split()
names="reference tile first half guard adaptive color center classify convert".split()
splice("const char* names[]=", "        char path[64]", "const char* names[]={"+
       ",".join('"'+n+'CS"' for n in kernels)+"};\n    VkPipeline pipe[12];\n    for(U i=0;i<12;i++){\n")
splice("    const char* modes[]=", "    auto dispatch=", "    const char* modes[]={"+
       ",".join('"'+n+'"' for n in names)+"};\n")
edit("double times[9][200]{};","begin(); sync(); dispatch(11,6); sync(); submit();\n    double times[10][200]{};")
edit("j<9;j++","j<10;j++")
edit("(step+j)%9","(step+j)%10")
edit("case 8: convert(); dispatch(8,7); break;", """case 8: dispatch(11,6); sync(); dispatch(8,7); break;
                case 9: convert(); dispatch(11,6); sync(); dispatch(8,7); break;""")
edit("if(timingOnly) for(U i=0;i<9;i++)","if(timingOnly) for(U i=0;i<10;i++)")
Path("adaptive.cpp").write_text(s,newline="\n")
Path("entries.txt").write_text("\n".join(k+"CS" for k in kernels)+"\n",newline="\n")
