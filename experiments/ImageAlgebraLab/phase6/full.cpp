#include <initializer_list>
// Single-process offline Vulkan probe. Arguments: width height amplitude.
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <algorithm>
#include <cstring>


#define VK(call) do { VkResult r_=(call); if(r_!=VK_SUCCESS){ \
    std::fprintf(stderr,"VkResult %d line %d\n",int(r_),__LINE__); std::exit(2); } } while(0)
int main(int argc,char** argv) {
    if(argc!=3 && argc!=4) return 1;
    const bool timingOnly=argc==4;
    using U=uint32_t;
    U w=std::atoi(argv[1]),h=std::atoi(argv[2]);
    if(w<16 || h<16 || w>7680 || h>4320) return 1;
    struct Params { U w,h,frame,start; float gain; U warp,pad[2]; } params{w,h,17,0,1,0,{}};
    static_assert(sizeof(Params)==32);
    VkDeviceSize bytes=VkDeviceSize(w)*h*16;
    VkInstanceCreateInfo ic{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    VkInstance inst;
    VK(vkCreateInstance(&ic,nullptr,&inst));
    U count=8;
    VkPhysicalDevice devices[8];
    VK(vkEnumeratePhysicalDevices(inst,&count,devices));
    if(!count) return 2;
    auto gpu=devices[0];
    VkPhysicalDeviceProperties props;
    vkGetPhysicalDeviceProperties(gpu,&props);
    std::printf("%s %ux%u fixture=%u period=%g ns\n",props.deviceName,w,h,params.frame,props.limits.timestampPeriod);
    VkQueueFamilyProperties fam[64];
    count=64;
    vkGetPhysicalDeviceQueueFamilyProperties(gpu,&count,fam);
    U family=0;
    while(family<count && (!(fam[family].queueFlags&VK_QUEUE_COMPUTE_BIT)||!fam[family].timestampValidBits)) ++family;
    if(family==count) return 2;
    float priority=1;
    VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
    qi.queueFamilyIndex=family;
    qi.queueCount=1;
    qi.pQueuePriorities=&priority;
    VkDeviceCreateInfo dc{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
    dc.queueCreateInfoCount=1;
    dc.pQueueCreateInfos=&qi;
    VkDevice dev;
    VK(vkCreateDevice(gpu,&dc,nullptr,&dev));
    VkQueue queue;
    vkGetDeviceQueue(dev,family,0,&queue);
    VkPhysicalDeviceMemoryProperties mem;
    vkGetPhysicalDeviceMemoryProperties(gpu,&mem);
    auto alloc=[&](VkMemoryRequirements req,U flags){
        U i=0;
        while(i<mem.memoryTypeCount && (!(req.memoryTypeBits&(1u<<i)) ||
            (mem.memoryTypes[i].propertyFlags&flags)!=flags)) ++i;
        if(i==mem.memoryTypeCount) std::exit(3);
        VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
        a.allocationSize=req.size;
        a.memoryTypeIndex=i;
        VkDeviceMemory m;
        VK(vkAllocateMemory(dev,&a,nullptr,&m));
        return m;
    };
    VkBufferCreateInfo bc{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    bc.size=bytes+256;
    bc.usage=VK_BUFFER_USAGE_TRANSFER_SRC_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT|VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT;
    VkBuffer buf;
    VK(vkCreateBuffer(dev,&bc,nullptr,&buf));
    VkMemoryRequirements req;
    vkGetBufferMemoryRequirements(dev,buf,&req);
    auto host=alloc(req,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT|VK_MEMORY_PROPERTY_HOST_CACHED_BIT);
    VK(vkBindBufferMemory(dev,buf,host,0));
    void* mapped;
    VK(vkMapMemory(dev,host,0,VK_WHOLE_SIZE,0,&mapped));
    *static_cast<Params*>(mapped)=params;
    float* data=static_cast<float*>(mapped)+64;
    for(U y=0;y<h;y++) for(U x=0;x<w;x++){
        float* p=data+4*(y*w+x);
        const U q=(x+3*y)%128;
        p[3]=q==0?0.f:q==1?.00001f:q<40?float(q)/40.f:q<80?.713f:1.f;
        float r=x%127==49?63.73f:x%127==50?5.6f:(float(x%97)/96.f-.25f);
        p[0]=r*p[3];
        p[1]=float((x+y)%31)/30.f*p[3];
        p[2]=(x%113==y%113?3.91f:.18f)*p[3];
        if(y%128<12) { p[0]=.18f; p[1]=.42f; p[2]=.91f; p[3]=1.f; }
    }
    VkFormatProperties f32{},f16{};
    vkGetPhysicalDeviceFormatProperties(gpu,VK_FORMAT_R32G32B32A32_SFLOAT,&f32);
    vkGetPhysicalDeviceFormatProperties(gpu,VK_FORMAT_R16G16B16A16_SFLOAT,&f16);
    if(!(f32.optimalTilingFeatures&VK_FORMAT_FEATURE_BLIT_SRC_BIT) ||
       !(f16.optimalTilingFeatures&VK_FORMAT_FEATURE_BLIT_DST_BIT)) return 19;
    VkImage img[9];
    VkImageView view[9];
    VkDeviceMemory storage[9];
    VkImageSubresourceRange range{VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
    for(U i=0;i<9;i++){
        VkImageCreateInfo ci{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
        ci.imageType=VK_IMAGE_TYPE_2D;
        ci.format=i==8?VK_FORMAT_R16G16B16A16_SFLOAT:VK_FORMAT_R32G32B32A32_SFLOAT;
        ci.extent={w,h,1};
        ci.mipLevels=ci.arrayLayers=1;
        ci.samples=VK_SAMPLE_COUNT_1_BIT;
        ci.usage=VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_STORAGE_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT;
        VK(vkCreateImage(dev,&ci,nullptr,img+i));
        vkGetImageMemoryRequirements(dev,img[i],&req);
        storage[i]=alloc(req,VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
        VK(vkBindImageMemory(dev,img[i],storage[i],0));
        VkImageViewCreateInfo vi{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
        vi.image=img[i];
        vi.viewType=VK_IMAGE_VIEW_TYPE_2D;
        vi.format=ci.format;
        vi.subresourceRange=range;
        VK(vkCreateImageView(dev,&vi,nullptr,view+i));
    }
    // bindings 0..3 sampled, 4..5 storage, 6 constants
    constexpr auto general=VK_IMAGE_LAYOUT_GENERAL;
    struct Images { U now,prev,old,out,save; };
    Images configs[18]={
        {0,0,0,4,7},{0,0,0,5,7},{0,0,0,6,7},{4,5,6,7,8},
        {0,0,0,7,8},{0,5,6,7,4},{0,0,0,8,7},{8,0,0,7,4},{4,0,0,7,8}
    };
    for(U i=0;i<3;i++){
        U a=i+1,b=(i+2)%3+1,c=(i+1)%3+1;
        configs[9+i*3]={0,0,0,b,7};
        configs[10+i*3]={0,0,0,c,7};
        configs[11+i*3]={0,b,c,7,a};
    }
    VkDescriptorSetLayoutBinding bindings[7]{};
    for(U i=0;i<7;i++) {
        auto type=i<4?VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE:i<6?VK_DESCRIPTOR_TYPE_STORAGE_IMAGE:VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER;
        bindings[i]={i,type,1,VK_SHADER_STAGE_COMPUTE_BIT,nullptr};
    }
    VkDescriptorSetLayoutCreateInfo lc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
    lc.bindingCount=7;
    lc.pBindings=bindings;
    VkDescriptorSetLayout layout;
    VK(vkCreateDescriptorSetLayout(dev,&lc,nullptr,&layout));
    VkPipelineLayoutCreateInfo pc{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    pc.setLayoutCount=1;
    pc.pSetLayouts=&layout;
    VkPipelineLayout pl;
    VK(vkCreatePipelineLayout(dev,&pc,nullptr,&pl));
    VkDescriptorPoolSize sizes[]={{VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,72},
        {VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,36},{VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER,18}};
    VkDescriptorPoolCreateInfo poolInfo{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
    poolInfo.maxSets=18;
    poolInfo.poolSizeCount=3;
    poolInfo.pPoolSizes=sizes;
    VkDescriptorPool pool;
    VK(vkCreateDescriptorPool(dev,&poolInfo,nullptr,&pool));
    VkDescriptorSet sets[18];
    for(U i=0;i<18;i++) {
        VkDescriptorSetAllocateInfo sa{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        sa.descriptorPool=pool;
        sa.descriptorSetCount=1;
        sa.pSetLayouts=&layout;
        VK(vkAllocateDescriptorSets(dev,&sa,sets+i));
        auto c=configs[i];
        U imageIndex[]={0,c.now,c.prev,c.old,c.out,c.save};
        VkDescriptorBufferInfo cb{buf,0,sizeof(params)};
        for(U j=0;j<7;j++){
            VkDescriptorImageInfo info{VK_NULL_HANDLE,view[j==6?0:imageIndex[j]],general};
            VkWriteDescriptorSet wr{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
            wr.dstSet=sets[i];
            wr.dstBinding=j;
            wr.descriptorCount=1;
            wr.descriptorType=bindings[j].descriptorType;
            wr.pImageInfo=&info;
            wr.pBufferInfo=&cb;
            vkUpdateDescriptorSets(dev,1,&wr,0,nullptr);
        }
    }
    const char* names[]={"NowCS","PrevCS","OldCS","MixCS","TileCS","FirstCS","SeparateCS","HalfCS","HalfSepCS","GuardCS","TentCS"};
    VkPipeline pipe[11];
    for(U i=0;i<11;i++){
        char path[64];
        std::snprintf(path,sizeof(path),"%s.spv",names[i]);
        FILE* f=nullptr;
        fopen_s(&f,path,"rb");
        if(!f) return 4;
        static U code[65536];
        size_t n=std::fread(code,1,sizeof(code),f);
        std::fclose(f);
        if(!n||n==sizeof(code)||n%4) return 4;
        VkShaderModuleCreateInfo sm{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
        sm.codeSize=n;
        sm.pCode=code;
        VkShaderModule shader;
        VK(vkCreateShaderModule(dev,&sm,nullptr,&shader));
        VkComputePipelineCreateInfo cp{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
        cp.layout=pl;
        cp.stage.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
        cp.stage.stage=VK_SHADER_STAGE_COMPUTE_BIT;
        cp.stage.module=shader;
        cp.stage.pName=names[i];
        VK(vkCreateComputePipelines(dev,VK_NULL_HANDLE,1,&cp,nullptr,pipe+i));
        vkDestroyShaderModule(dev,shader,nullptr);
    }
    VkCommandPoolCreateInfo cpi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
    cpi.queueFamilyIndex=family;
    cpi.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
    VkCommandPool cmdPool;
    VK(vkCreateCommandPool(dev,&cpi,nullptr,&cmdPool));
    VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
    ca.commandPool=cmdPool;
    ca.commandBufferCount=1;
    VkCommandBuffer cmd;
    VK(vkAllocateCommandBuffers(dev,&ca,&cmd));
    VkQueryPoolCreateInfo qc{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO};
    qc.queryType=VK_QUERY_TYPE_TIMESTAMP;
    qc.queryCount=2;
    VkQueryPool qp;
    VK(vkCreateQueryPool(dev,&qc,nullptr,&qp));
    auto begin=[&](){
        VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        VK(vkBeginCommandBuffer(cmd,&bi));
    };
    auto submit=[&](){
        VK(vkEndCommandBuffer(cmd));
        VkSubmitInfo sub{VK_STRUCTURE_TYPE_SUBMIT_INFO};
        sub.commandBufferCount=1;
        sub.pCommandBuffers=&cmd;
        VK(vkQueueSubmit(queue,1,&sub,VK_NULL_HANDLE));
        VK(vkQueueWaitIdle(queue));
    };
    auto sync=[&](){
        VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        mb.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT;
        mb.dstAccessMask=VK_ACCESS_MEMORY_WRITE_BIT|VK_ACCESS_MEMORY_READ_BIT;
        vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,1,&mb,0,nullptr,0,nullptr);
    };
    begin();
    for(auto image:img){
        VkImageMemoryBarrier b{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
        b.image=image;
        b.srcQueueFamilyIndex=b.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;
        b.newLayout=general;
        b.subresourceRange=range;
        b.dstAccessMask=VK_ACCESS_MEMORY_WRITE_BIT|VK_ACCESS_MEMORY_READ_BIT;
        vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,0,nullptr,0,nullptr,1,&b);
    }
    VkBufferImageCopy region{};
    region.bufferOffset=256;
    region.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};
    region.imageExtent={w,h,1};
    vkCmdCopyBufferToImage(cmd,buf,img[0],general,1,&region);
    sync();
    submit();
    auto convert=[&](){
        VkImageBlit blit{};
        blit.srcSubresource=blit.dstSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};
        blit.srcOffsets[1]=blit.dstOffsets[1]={int(w),int(h),1};
        vkCmdBlitImage(cmd,img[0],general,img[8],general,1,&blit,VK_FILTER_NEAREST);
        sync();
    };
    begin(); sync(); convert(); submit();
    const char* modes[]={"reference","tile","first","separate","half","halfSep","guard","tent","convertSep"};
    auto dispatch=[&](U p,U set){
        vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipe[p]);
        vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,sets+set,0,nullptr);
        vkCmdDispatch(cmd,(w+7)/8,(h+7)/8,1);
    };
    auto* reference=static_cast<float*>(std::malloc(bytes));
    auto* prev=static_cast<double*>(std::malloc(bytes*2));
    if(!reference || !prev) return 20;
    auto srgb=[](double v){
        v=std::clamp(v,0.,1.);
        return v<=.0031308 ? 12.92*v : 1.055*std::pow(v,1./2.4)-.055;
    };
    for(U variant=1;variant<9;variant++){
        double display[4]{},maxRgb=0,maxAlpha=0,dt=0,da=0;
        bool identical=true;
        for(U t=16;t<=17;t++) {
            params.frame=t;
            params.start=0;
            params.gain=.73f;
            params.warp=1;
            *static_cast<Params*>(mapped)=params;
            for(U mode:{0u,variant}){
                begin(); sync();
                if(!mode){
                    dispatch(0,0); sync(); dispatch(1,1); sync();
                    dispatch(2,2); sync(); dispatch(3,3);
                }else if(mode==8){
                    convert(); dispatch(8,7);
                }else dispatch(mode+3,7);
                sync();
                vkCmdCopyImageToBuffer(cmd,img[7],general,buf,1,&region);
                VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
                mb.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
                mb.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
                vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&mb,0,nullptr,0,nullptr);
                submit();
                if(!mode) std::memcpy(reference,data,bytes);
            }
            if(std::memcmp(reference,data,bytes)) identical=false;
            for(U i=0;i<w*h*4;i+=4){
                double a=reference[i+3],b=data[i+3];
                for(U j=0;j<4;j++){
                    double x=reference[i+j],y=data[i+j];
                    double e=y-x;
                    if(!std::isfinite(e)) return 21;
                    auto& peak=j==3?maxAlpha:maxRgb;
                    peak=std::max(peak,std::abs(e));
                    if(t==17) {
                        auto& motion=j==3?da:dt;
                        motion=std::max(motion,std::abs(e-prev[i+j]));
                    }
                    prev[i+j]=e;
                    if(j==3 || (e==0 && a==b)) continue;
                    for(U z=0;z<4;z++){
                        const double scale=z>=2?1./64:1.;
                        double r=(x+(z%2)*(1-a))*scale;
                        double s=(y+(z%2)*(1-b))*scale;
                        if(12.93*std::abs(r-s)+1e-7<=display[z]) continue;
                        display[z]=std::max(display[z],std::abs(srgb(r)-srgb(s)));
                    }
                }
            }
        }
        std::printf("%s %d %.12g %.12g %.12g %.12g %.12g %.12g %.12g %.12g\n",
            modes[variant],int(identical),maxRgb,maxAlpha,dt,da,display[0],display[1],display[2],display[3]);
        std::fflush(stdout);
    }
    std::free(reference);
    std::free(prev);
    vkDestroyQueryPool(dev,qp,nullptr);
    vkDestroyCommandPool(dev,cmdPool,nullptr);
    for(auto p:pipe) vkDestroyPipeline(dev,p,nullptr);
    vkDestroyDescriptorPool(dev,pool,nullptr);
    vkDestroyPipelineLayout(dev,pl,nullptr);
    vkDestroyDescriptorSetLayout(dev,layout,nullptr);
    for(U i=0;i<9;i++){
        vkDestroyImageView(dev,view[i],nullptr);
        vkDestroyImage(dev,img[i],nullptr);
        vkFreeMemory(dev,storage[i],nullptr);
    }
    vkUnmapMemory(dev,host);
    vkDestroyBuffer(dev,buf,nullptr);
    vkFreeMemory(dev,host,nullptr);
    vkDestroyDevice(dev,nullptr);
    vkDestroyInstance(inst,nullptr);
}
