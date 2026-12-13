from pathlib import Path
import runpy,sys,json
lab=Path(__file__).resolve().parent
stage=int(Path.cwd().name)
assert stage in (21,22,23)
runpy.run_path(str(lab.parent/"phase15_17/generate.py"))
p=Path("adaptive.cpp")
s=p.read_text()
def splice(start,end,new):
    global s
    i=s.index(start)
    s=s[:i]+new+s[s.index(end,i):]

sys.path.insert(0,str(lab.parent/"phase18_20"))
from stencil import compile_expression
for number,name in [(19,"Disk.hlsli"),(20,"Generated.hlsli")]:
    expr=json.loads((lab.parent/f"phase18_20/effect{number}.json").read_text())
    assert Path(name).read_bytes()==compile_expression(expr)[0].encode()
if stage==21:
    entries="BranchCS FinishCS InlineFilterCS HandCS GeneratedCS BuildCS".split()
    modes="reference direct hand generated"
    dims="p==3||p==4"
    schedule="""if(mode==0){ dispatch(0,0); sync(); dispatch(1,3); }
            else dispatch(mode+1,4);"""
else:
    length=3 if stage==22 else 5
    edges=[(a,b) for a in range(length) for b in range(a+1,length+1)]
    entries=[f"Edge{10*a+b}CS" for a,b in edges]+["BuildCS"]
    dims=f"p<{len(edges)}"
    splice("    configs[9]=", "    VkDescriptorSetLayoutBinding", """    configs[9]={4,0,0,5,7};
    configs[10]={5,0,0,4,7};
    configs[11]={4,0,0,7,6};
    configs[12]={5,0,0,7,6};
""")
    count=1<<(length-1)
    plans={}
    schedule="switch(mode){\n"
    for index,mask in enumerate(reversed(range(count))):
        points=[0]+[i for i in range(1,length) if mask & (1<<(i-1))]+[length]
        name="reference" if not index else "full" if not mask else f"cut{mask}"
        plans[name]=points
        calls=[]
        for j,(a,b) in enumerate(zip(points,points[1:])):
            if j==0:
                binding=4 if b==length else 0
            else:
                binding=(11 if b==length else 9)+(j-1)%2
            calls.append(f"dispatch({edges.index((a,b))},{binding});")
        schedule+=f"case {index}: "+" sync(); ".join(calls)+" break;\n"
    schedule+="}"
    modes=" ".join(plans)
    Path("plans.json").write_text(json.dumps(plans,indent=2)+"\n",newline="\n")
    for token in ("times[4]","j<4;j++","(step+j)%4","i<4;i++"):
        assert s.count(token)==1
        s=s.replace(token,token.replace("4",str(count)))
n=len(entries)
splice("const char* names[]=", "        char path[64]", "const char* names[]={"+
       ",".join('"'+name+'"' for name in entries)+f"}};\n    VkPipeline pipe[{n}];\n    for(U i=0;i<{n};i++){{\n")
splice("    const char* modes[]=", "    auto dispatch=", "    const char* modes[]={"+",".join('"'+name+'"' for name in modes.split())+"};\n")
s=s.replace("p==4||p==5",dims).replace("dispatch(6,8)",f"dispatch({n-1},8)")
splice("            if(mode==0)", "            vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM","            "+schedule+"\n")
p.write_text(s,newline="\n")
Path("entries.txt").write_text("\n".join(entries)+"\n",newline="\n")
