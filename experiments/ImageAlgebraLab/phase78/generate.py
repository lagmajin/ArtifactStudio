from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase75/generate.py"))
p=Path("special.cpp")
s=p.read_text()
def patch(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
patch("bool animated=std::atoi(argv[5])!=0;","bool moving=std::atoi(argv[5])!=0; constexpr bool animated=true;")
patch('"FixedCS","PlanarCS"','"DeltaCS","RefreshCS"')
patch('i<3?"":animated?"1":"0"','""')
patch("30u,{},now.panel","30u,{Uint32(old.panel.x),Uint32(old.panel.y)},now.panel")
patch("        damage::State actual", """        if(!moving){x=0;y=0;}
        damage::State actual""")
patch("    auto read=[&](ITexture* t,bool save){","""    auto* errors=timing?nullptr:static_cast<float*>(std::calloc(size_t(w)*h*2,sizeof(float)));
    CHECK(timing || errors);
    auto read=[&](ITexture* t,bool save,int variant=-1,Uint32 frame=0){
        double peak=0,seam=0,temporal=0,sse=0,hdr=0;""")
a=s.index("            }else if(std::memcmp")
b=s.index("        ctx->UnmapTextureSubresource",a)
s=s[:a]+"""            }else if(variant<0){
                CHECK(!std::memcmp(dst,row,16*w));
            }else{
                const float* src=reinterpret_cast<const float*>(row);
                for(Uint32 x=0;x<w;x++){
                    auto k=x*4;
                    CHECK(!std::memcmp(src+k,dst+k,4) && !std::memcmp(src+k+2,dst+k+2,8));
                    float e=src[k+1]-dst[k+1];
                    CHECK(std::isfinite(e));
                    double d=std::abs(double(e));
                    auto& prior=errors[(variant*h+y)*w+x];
                    temporal=std::max(temporal,std::abs(double(e)-prior));
                    prior=e;
                    peak=std::max(peak,d);sse+=double(e)*e;
                    if(dst[k]>1) hdr=std::max(hdr,d);
                    if(x%16==0 || x%16==15 || y%16==0 || y%16==15) seam=std::max(seam,d);
                }
                if(!frame || (variant==1 && frame%16==0)) CHECK(!std::memcmp(dst,row,16*w));
            }
        }
        if(variant>=0) std::printf("quality %u %d %.10g %.10g %.10g %.10g %.10g\\n",
            frame,variant,peak,seam,hdr,temporal,std::sqrt(sse/(w*h)));
"""+s[b:]
patch("read(pred,false);read(planes,false);","read(pred,false,0,t);read(planes,false,1,t);")
patch("std::free(pixels);","std::free(errors);std::free(pixels);")
p.write_text(s,newline="\n")
