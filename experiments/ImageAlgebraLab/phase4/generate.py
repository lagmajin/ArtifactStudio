"""Specialize the offline Vulkan probe, keeping full-res readback comparisons in RAM."""
from pathlib import Path
src=(Path(__file__).resolve().parents[1]/"probe.cpp").read_text()
def splice(start,end,body):
    global src
    i=src.index(start)
    src=src[:i]+body+src[src.index(end,i):]

def change(a,b):
    global src
    assert src.count(a)==1,a
    src=src.replace(a,b)

change('#include "Planner.hpp"','#include <cstring>')
splice("p[3]=float(y%5)", "}", """p[3]=float(mask(x,y));
        p[0]=(x%32==23 || x%32==0)?64.f:-.25f;
        p[1]=float((x+y)%2);
        p[2]=x%17==y%17?4.f:0.f;
    """)
change("float* data=", """auto mask=[&](U x,U y)->float{
        switch(int(params.a)){
            case 0: return 0;
            case 1: return x%32<24;
            case 2: return (x%2==0 || y%2==0);
            case 3: return 1;
            case 4: return 1.f-1.f/128;
            default: return 1.f-1.f/65536;
        }
    };
    float* data=""")
kernels="Blur Over Inline Pixel Shared Cull Fixed Erase Bound".split()
modes="ref inline pixel shared cull fixed erase bound".split()
for label,items in [("names",[k+"CS" for k in kernels]),("modes",modes)]:
    key="const char* "+label+"[]={"
    splice(key,"};",key+",".join('"'+n+'"' for n in items))
for token in ("times[7]","j<7;j++","(step+j)%7","i<7;i++"):
    change(token,token.replace("7","8"))
splice("case 0: case 5:", "}", """case 0: dispatch(0,3); sync(); dispatch(1,2); break;
            default: dispatch(mode+1,4); break;
        """)
change("double times[8]", """float* ref=timingOnly?nullptr:static_cast<float*>(std::malloc(bytes));
    if(!timingOnly && !ref) return 7;
    double times[8]""")
change("U mode=(step+j)%8;","U mode=step==end?j:(step+j)%8;")
change("char path[128];",r"""if(mode==0) std::memcpy(ref,data,bytes);
            bool same=std::memcmp(ref,data,bytes)==0;
            double sum=0,peak=0,edgePeak=0,innerPeak=0;
            U changed=0,px=0,py=0;
            if(!same || mode==0) for(U y=0;y<h;y++) for(U x=0;x<w;x++){
                U base=4*(y*w+x);
                if(data[base+3]!=1.f) return 8;
                double e=0;
                for(U c=0;c<3;c++){
                    double d=double(data[base+c])-ref[base+c];
                    if(!std::isfinite(d)) return 9;
                    sum+=d*d;
                    e=std::max(e,std::abs(d));
                }
                if(e>0) {
                    ++changed;
                    bool edge=false;
                    for(int i=-2;i<=2;i++){
                        U xx=std::clamp(int(x)+i,0,int(w)-1);
                        U yy=std::clamp(int(y)+i,0,int(h)-1);
                        edge|=mask(xx,y)!=mask(x,y)||mask(x,yy)!=mask(x,y);
                    }
                    auto& m=edge?edgePeak:innerPeak;
                    m=std::max(m,e);
                }
                if(e>peak){peak=e;px=x;py=y;}
            }
            std::printf("diff %s %d %u %.12g %.12g %.12g %.12g %u %u\n",
                modes[mode],int(same),changed,peak,edgePeak,innerPeak,std::sqrt(sum/(3.*w*h)),px,py);
            if(w>257) continue;
            char path[128];""")
change("vkDestroyQueryPool(dev,qp,nullptr);","std::free(ref);\n    vkDestroyQueryPool(dev,qp,nullptr);")
Path("layers.cpp").write_text(src,newline="\n")
Path("entries.txt").write_text("\n".join(k+"CS" for k in kernels)+"\n",newline="\n")
