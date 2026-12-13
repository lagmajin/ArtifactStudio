from pathlib import Path
import runpy,sys,json
lab=Path(__file__).resolve().parent
stage=int(Path.cwd().name)
assert stage in (18,19,20)
runpy.run_path(str(lab.parent/"phase15_17/generate.py"))
p=Path("adaptive.cpp")
s=p.read_text()
def splice(start,end,new):
    global s
    i=s.index(start)
    s=s[:i]+new+s[s.index(end,i):]

if stage==18:
    entries="HorizontalCS VerticalCS TileBoxCS SlideCS AxisXCS AxisYCS BuildCS".split()
    modes="reference tile slide axes"
    dims="p>=3 && p<=5"
    schedule="""if(mode==0){ dispatch(0,0); sync(); dispatch(1,3); }
            else if(mode==3){ dispatch(4,0); sync(); dispatch(5,3); }
            else dispatch(mode+1,4);"""
else:
    sys.path.insert(0,str(lab))
    from stencil import compile_expression
    code,stats=compile_expression(json.loads((lab/f"effect{stage}.json").read_text()))
    Path("Generated.hlsli").write_text(code,newline="\n")
    Path("ir.json").write_text(json.dumps(stats,indent=2)+"\n",newline="\n")
    entries="BranchCS FinishCS InlineFilterCS HandCS GeneratedCS BuildCS".split()
    modes="reference direct hand generated"
    dims="p==3||p==4"
    schedule="""if(mode==0){ dispatch(0,0); sync(); dispatch(1,3); }
            else dispatch(mode+1,4);"""
n=len(entries)
splice("const char* names[]=", "        char path[64]", "const char* names[]={"+
       ",".join('"'+name+'"' for name in entries)+f"}};\n    VkPipeline pipe[{n}];\n    for(U i=0;i<{n};i++){{\n")
splice("    const char* modes[]=", "    auto dispatch=", "    const char* modes[]={"+",".join('"'+name+'"' for name in modes.split())+"};\n")
s=s.replace("p==4||p==5",dims).replace("dispatch(6,8)",f"dispatch({n-1},8)")
splice("            if(mode==0)", "            vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM","            "+schedule+"\n")
p.write_text(s,newline="\n")
Path("entries.txt").write_text("\n".join(entries)+"\n",newline="\n")
