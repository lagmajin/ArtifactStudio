from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase13/generate.py"))
p=Path("adaptive.cpp")
s=p.read_text()
def splice(start,end,new):
    global s
    i=s.index(start)
    s=s[:i]+new+s[s.index(end,i):]
entries="SmoothCS GuideCS ResolveCS DirectCS OrderedCS FactorCS BuildCS".split()
splice("const char* names[]=", "        char path[64]", "const char* names[]={"+
       ",".join('"'+n+'"' for n in entries)+"};\n    VkPipeline pipe[7];\n    for(U i=0;i<7;i++){\n")
splice("    begin(); sync(); convert(); submit();","    auto dispatch=",'''    const char* modes[]={"reference","direct","ordered","factor"};
''')
s=s.replace("p>=15?16:8","(p==4||p==5)?16:8")
splice("    begin(); sync(); dispatch(14,8);","    auto* reference=",'''    begin(); sync(); dispatch(6,8); sync(); submit();
    double times[4][200]{};
''')
s=s.replace("j<10;j++","j<4;j++").replace("(step+j)%10","(step+j)%4").replace("i<10;i++","i<4;i++")
splice("            switch(mode)","            vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM",'''            if(mode==0){
                dispatch(0,0); sync(); dispatch(1,1); sync(); dispatch(2,3);
            }else dispatch(mode+2,4);
''')
p.write_text(s,newline="\n")
Path("entries.txt").write_text("\n".join(entries)+"\n",newline="\n")
