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
entries="WarmCS CoolCS JoinCS RecomputeCS SharedCS ReuseCS2 DenseCS CompactCS BackgroundCS BuildCS".split()
s=s.replace("    configs[9]={","    configs[13]={4,5,6,7,8};\n    configs[9]={")
splice("const char* names[]=", "        char path[64]", "const char* names[]={"+
       ",".join('"'+n+'"' for n in entries)+"};\n    VkPipeline pipe[10];\n    for(U i=0;i<10;i++){\n")
splice("    begin(); sync(); convert(); submit();","    auto dispatch=",'''    const char* modes[]={"reference","recompute","material","dense","compact"};
''')
s=s.replace("p>=15?16:8","(p==6||p==7)?16:8")
splice("    begin(); sync(); dispatch(14,8);","    auto* reference=",'''    begin(); sync(); dispatch(9,8); sync(); dispatch(8,2); sync(); submit();
    double times[5][200]{};
''')
s=s.replace("j<10;j++","j<5;j++").replace("(step+j)%10","(step+j)%5")
s=s.replace("if(timingOnly) for(U i=0;i<10;i++)","if(timingOnly) for(U i=0;i<5;i++)")
assert f"VkPipeline pipe[{len(entries)}];\n    for(U i=0;i<{len(entries)};i++)" in s
splice("            switch(mode)","            vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM",'''            if(mode==0){
                dispatch(0,0); sync(); dispatch(1,1); sync(); dispatch(2,13);
            }else if(mode==2){
                dispatch(4,0); sync(); dispatch(5,13);
            }else dispatch(mode==1?3:mode+3,13);
''')
p.write_text(s,newline="\n")
Path("entries.txt").write_text("\n".join(entries)+"\n",newline="\n")
