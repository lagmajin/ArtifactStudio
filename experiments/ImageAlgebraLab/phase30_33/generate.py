from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase13/generate.py"))
p=Path("adaptive.cpp")
s=p.read_text()
s=s.replace("        p[3]=alpha;", """        p[3]=alpha;
        if(scene==5){
            p[0]=float(x)/(w-1); p[1]=float(y)/(h-1); p[2]=float(x+y)/(w+h-2);
        }
        if(scene==6){
            constexpr U seeds[]={1201,827133,435577};
            for(U j=0;j<3;j++){
                U z=x+y*w+seeds[j];
                z^=z>>16; z*=0x7feb352du; z^=z>>15; z*=0x846ca68bu; z^=z>>16;
                p[j]=float(z>>8)/16777216.f;
            }
        }""")
def splice(start,end,new):
    global s
    i=s.index(start)
    s=s[:i]+new+s[s.index(end,i):]
s='#include <iae/Damage.hpp>\n'+s
s=s.replace("if(argc!=4 && argc!=5)", "if(argc!=5 && argc!=6)").replace("timingOnly=argc==5","timingOnly=argc==6")
splice("    struct Params", "    VkDeviceSize bytes", """    U stage=std::atoi(argv[4]);
    if(stage<30 || stage>33) return 1;
    struct Params { U w,h,frame,reset; float gain; U stage,pad[2]; iae::damage::Rect panel; } params{w,h};
    static_assert(sizeof(Params)==48);
""")
splice("    VkFormatProperties f32","    VkImageSubresourceRange","""    VkImage img[10];
    VkImageView view[10];
    VkDeviceMemory storage[10];
""")
s=s.replace("i<9;i++","i<10;i++")
splice("        ci.format=","        ci.mipLevels","""        ci.format=VK_FORMAT_R32G32B32A32_SFLOAT;
        ci.extent={w,h,1};
""")
splice("    Images configs","    VkDescriptorSetLayoutBinding","""    Images configs[18]{};
    for(U parity=0;parity<2;parity++){
        configs[parity]={0,0,0,1+parity,7};
        for(U mode=0;mode<6;mode++)
            configs[2+6*parity+mode]={1+parity,2-parity,0,mode==5?8+parity:3+mode,0};
    }
""")
s=s.replace("    pc.setLayoutCount=1;", """    VkPushConstantRange push{VK_SHADER_STAGE_COMPUTE_BIT,0,8};
    pc.pushConstantRangeCount=1;
    pc.pPushConstantRanges=&push;
    pc.setLayoutCount=1;""")
splice("const char* names[]=", "        char path[64]", """const char* names[]={"ComposeCS","ShadeCS","DiffCS"};
    VkPipeline pipe[3];
    for(U i=0;i<3;i++){
""")
splice("    auto convert=", "            vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM",
       (lab/"loop.inl").read_text().rstrip()+"\n")
s=s.replace("if(!timingOnly){","if(!timingOnly && mode!=6){").replace("cmd,img[7],general,buf","cmd,img[target],general,buf")
s=s.replace("if(!mode) std::memcpy","if(mode==6) continue;\n                if(!mode) std::memcpy")
s=s.replace("        }\n    }\n    std::free(reference);","        }\n        old=now;\n    }\n    std::free(reference);")
s=s.replace("if(timingOnly) for(U i=0;i<10;i++)","if(timingOnly) for(U i=0;i<7;i++)")
assert "old=now;" in s and "i<7;i++){" in s and "img[target],general,buf" in s
s=s.replace("props.deviceName,w,h,params.frame,", "props.deviceName,w,h,unsigned(scene),")
p.write_text(s,newline="\n")
