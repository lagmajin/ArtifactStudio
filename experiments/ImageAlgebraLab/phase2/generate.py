"""Specialize the existing offline probe without modifying phase 1."""
from pathlib import Path

base = Path(__file__).resolve().parents[1]
src = (base/"probe.cpp").read_text()


def replace(old,new):
    global src
    assert src.count(old)==1,old
    src=src.replace(old,new)


replace("bindings[3]","bindings[4]")
replace("lc.bindingCount=3;", """bindings[3]={3,VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,1,VK_SHADER_STAGE_COMPUTE_BIT,nullptr};
    sizes[0].descriptorCount=10;
    lc.bindingCount=4;""")
replace("for(U j=0;j<3;j++){", """VkDescriptorImageInfo original{VK_NULL_HANDLE,view[0],general};
        for(U j=0;j<4;j++){""")
replace("wr.descriptorType=types[j];","wr.descriptorType=types[j==3?0:j];")
replace("wr.pImageInfo=j?&out:&in;", "wr.pImageInfo=j==3?&original:(j?&out:&in);")
kernels="Extract Convolve Finish GlowInline GlowTile GlowSep Advect Direction FlowInline FlowTile Frozen".split()
modes="gRef gInline gTile gSep fRef fInline fTile fFrozen".split()
for name,items in [("names",[k+"CS" for k in kernels]),("modes",modes)]:
    start=src.index("const char* "+name+"[]={")+len("const char* "+name+"[]={")
    src=src[:start]+",".join('"'+i+'"' for i in items)+src[src.index("};",start):]
replace("pipe[9]",f"pipe[{len(kernels)}]")
replace("i<9;i++",f"i<{len(kernels)};i++")
for s in ("times[7]","j<7;j++","(step+j)%7","i<7;i++"):
    replace(s,s.replace("7",str(len(modes))))
start=src.index("case 0:")
src=src[:start]+"""case 0: dispatch(0,0); sync(); dispatch(1,1); sync(); dispatch(2,2); break;
            case 4: dispatch(6,3); sync(); dispatch(7,2); break;
            default: dispatch(mode<4?mode+2:mode+3,4); break;
        """+src[src.index("}",start):]
Path("effects.cpp").write_text(src,newline="\n")
Path("entries.txt").write_text("\n".join(k+"CS" for k in kernels)+"\n",newline="\n")
