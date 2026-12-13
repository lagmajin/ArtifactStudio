from pathlib import Path
import runpy

lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase5"/"generate.py"))
src=Path("temporal.cpp").read_text()
def replace(old,new):
    global src
    assert src.count(old)==1,old
    src=src.replace(old,new)

def splice(start,end,new):
    global src
    i=src.index(start)
    src=src[:i]+new+src[src.index(end,i):]


replace('#include "History.hpp"','')
splice("        p[3]=float(y%5)", "    }", """        const U q=(x+3*y)%128;
        p[3]=q==0?0.f:q==1?.00001f:q<40?float(q)/40.f:q<80?.713f:1.f;
        float r=x%127==49?63.73f:x%127==50?5.6f:(float(x%97)/96.f-.25f);
        p[0]=r*p[3];
        p[1]=float((x+y)%31)/30.f*p[3];
        p[2]=(x%113==y%113?3.91f:.18f)*p[3];
        if(y%128<12) { p[0]=.18f; p[1]=.42f; p[2]=.91f; p[3]=1.f; }
""")
replace("ci.format=VK_FORMAT_R32G32B32A32_SFLOAT;","ci.format=i==8?VK_FORMAT_R16G16B16A16_SFLOAT:VK_FORMAT_R32G32B32A32_SFLOAT;")
replace("VkImage img[9];","""VkFormatProperties f32{},f16{};
    vkGetPhysicalDeviceFormatProperties(gpu,VK_FORMAT_R32G32B32A32_SFLOAT,&f32);
    vkGetPhysicalDeviceFormatProperties(gpu,VK_FORMAT_R16G16B16A16_SFLOAT,&f16);
    if(!(f32.optimalTilingFeatures&VK_FORMAT_FEATURE_BLIT_SRC_BIT) ||
       !(f16.optimalTilingFeatures&VK_FORMAT_FEATURE_BLIT_DST_BIT)) return 19;
    VkImage img[9];""")
kernels="Now Prev Old Mix Tile First Separate Half HalfSep Guard Tent".split()
modes="reference tile first separate half halfSep guard tent convertSep".split()
splice("const char* names[]=", "        char path[64]", "const char* names[]={"+
       ",".join('"'+n+'CS"' for n in kernels)+"};\n    VkPipeline pipe[11];\n    for(U i=0;i<11;i++){\n")
splice("    // Shader indices:", "    auto dispatch=", """    auto convert=[&](){
        VkImageBlit blit{};
        blit.srcSubresource=blit.dstSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};
        blit.srcOffsets[1]=blit.dstOffsets[1]={int(w),int(h),1};
        vkCmdBlitImage(cmd,img[0],general,img[8],general,1,&blit,VK_FILTER_NEAREST);
        sync();
    };
    begin(); sync(); convert(); submit();
    const char* modes[]={"""+",".join('"'+n+'"' for n in modes)+"};\n")
splice("    using namespace iae::temporal;", "            begin();", """    double times[9][200]{};
    auto* reference=timingOnly?nullptr:static_cast<float*>(std::malloc(bytes));
    if(!timingOnly && !reference) return 7;
    U frames=timingOnly?230:(w==257?60:1);
    for(U step=0;step<frames;step++){
        params.frame=timingOnly?step:(w==257?step:17);
        params.start=0;
        params.gain=.73f;
        params.warp=1;
        *static_cast<Params*>(mapped)=params;
        for(U j=0;j<9;j++){
            U mode=timingOnly?(step+j)%9:j;
""")
splice("                case 1: dispatch", "            vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM", """                case 8: convert(); dispatch(8,7); break;
                default: dispatch(mode+3,7); break;
            }
""")
splice("            if(mode==6) history", "            if(timingOnly){","")
splice("                if(!mode){", "                const bool same", """                if(!mode) std::memcpy(reference,data,bytes);
                if(w==257) {
                    char path[80];
                    std::snprintf(path,sizeof(path),"%s-%u.raw",modes[mode],step);
                    FILE* f=nullptr;
                    if(fopen_s(&f,path,"wb") || !f || std::fwrite(data,1,bytes,f)!=bytes || std::fclose(f)) return 10;
                }
""")
splice('                std::printf("check', "            }\n        }\n    }\n    std::free", r"""                std::printf("check %u %s %d %.12g %.12g %.12g %u %u\n",
                    params.frame,modes[mode],int(same),peak,alpha,std::sqrt(sse/(3.*w*h)),index%w,index/w);
""")
replace("if(timingOnly) for(U i=0;i<7;i++)","if(timingOnly) for(U i=0;i<9;i++)")
Path("relax.cpp").write_text(src,newline="\n")
Path("entries.txt").write_text("\n".join(n+"CS" for n in kernels)+"\n",newline="\n")
