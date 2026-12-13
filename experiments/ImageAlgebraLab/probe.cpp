// Single-process offline Vulkan probe. Arguments: width height amplitude.
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <algorithm>
#include "Planner.hpp"

#define VK(call) do { VkResult r_=(call); if(r_!=VK_SUCCESS){ \
    std::fprintf(stderr,"VkResult %d line %d\n",int(r_),__LINE__); std::exit(2); } } while(0)
int main(int argc,char** argv) {
    if(argc!=4 && argc!=5) return 1;
    const bool timingOnly=argc==5;
    const unsigned warm=timingOnly?30:5, reps=timingOnly?200:20;
    const unsigned end=warm+reps;
    using U=uint32_t;
    U w=std::atoi(argv[1]), h=std::atoi(argv[2]);
    if(!w||!h||w>7680||h>4320) return 1;
    struct Params { U w,h; float a; U frame; } params{w,h,float(std::atof(argv[3])),17};
    if(!std::isfinite(params.a)||std::abs(params.a)>64) return 1;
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
    std::printf("%s %ux%u A=%g frame=%u period=%g ns\n",props.deviceName,w,h,params.a,params.frame,props.limits.timestampPeriod);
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
        p[3]=float(y%5)/4;
        p[0]=(x==32+params.frame?64.f:-.25f)*p[3];
        p[1]=float((x+y)%2)*p[3];
        p[2]=(x==y?4.f:0.f)*p[3];
    }
    VkImage img[4];
    VkImageView view[4];
    VkDeviceMemory storage[4];
    VkImageSubresourceRange range{VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
    for(U i=0;i<4;i++){
        VkImageCreateInfo ci{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
        ci.imageType=VK_IMAGE_TYPE_2D;
        ci.format=VK_FORMAT_R32G32B32A32_SFLOAT;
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
    VkDescriptorSetLayoutBinding bindings[3]{};
    VkDescriptorPoolSize sizes[3]{};
    VkDescriptorType types[]={VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER};
    for(U i=0;i<3;i++){
        bindings[i]={i,types[i],1,VK_SHADER_STAGE_COMPUTE_BIT,nullptr};
        sizes[i]={types[i],5};
    }
    VkDescriptorSetLayoutCreateInfo lc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
    lc.bindingCount=3;
    lc.pBindings=bindings;
    VkDescriptorSetLayout layout;
    VK(vkCreateDescriptorSetLayout(dev,&lc,nullptr,&layout));
    VkPipelineLayoutCreateInfo pc{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    pc.setLayoutCount=1;
    pc.pSetLayouts=&layout;
    VkPipelineLayout pl;
    VK(vkCreatePipelineLayout(dev,&pc,nullptr,&pl));
    VkDescriptorPoolCreateInfo poolInfo{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
    poolInfo.maxSets=5;
    poolInfo.poolSizeCount=3;
    poolInfo.pPoolSizes=sizes;
    VkDescriptorPool pool;
    VK(vkCreateDescriptorPool(dev,&poolInfo,nullptr,&pool));
    VkDescriptorSet sets[5];
    U src[]={0,1,2,0,0},dst[]={1,2,3,2,3};
    constexpr auto general=VK_IMAGE_LAYOUT_GENERAL;
    for(U i=0;i<5;i++){
        VkDescriptorSetAllocateInfo sa{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        sa.descriptorPool=pool;
        sa.descriptorSetCount=1;
        sa.pSetLayouts=&layout;
        VK(vkAllocateDescriptorSets(dev,&sa,sets+i));
        VkDescriptorImageInfo in{VK_NULL_HANDLE,view[src[i]],general},out{VK_NULL_HANDLE,view[dst[i]],general};
        VkDescriptorBufferInfo cb{buf,0,sizeof(params)};
        for(U j=0;j<3;j++){
            VkWriteDescriptorSet wr{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
            wr.dstSet=sets[i];
            wr.dstBinding=j;
            wr.descriptorCount=1;
            wr.descriptorType=types[j];
            wr.pImageInfo=j?&out:&in;
            wr.pBufferInfo=&cb;
            vkUpdateDescriptorSets(dev,1,&wr,0,nullptr);
        }
    }
    const char* names[]={"BlurCS","WarpCS","HorizontalCS","VerticalCS","InlineCS","FoldCS","TileCS","SharedBlurCS","OrderedCS"};
    VkPipeline pipe[9];
    for(U i=0;i<9;i++){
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
    const char* modes[]={"direct","separable","inline","fold","tile","shared","ordered"};
    auto dispatch=[&](U p,U set){
        vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipe[p]);
        vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,sets+set,0,nullptr);
        vkCmdDispatch(cmd,(w+7)/8,(h+7)/8,1);
    };
    double times[7][200]{};
    for(U step=0;step<end+!timingOnly;step++) for(U j=0;j<7;j++){
        U mode=(step+j)%7;
        begin();
        vkCmdResetQueryPool(cmd,qp,0,2);
        sync();
        vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,qp,0);
        switch(mode){
            case 0: case 5: dispatch(mode?7:0,3); sync(); dispatch(1,2); break;
            case 1: dispatch(2,0); sync(); dispatch(3,1); sync(); dispatch(1,2); break;
            default: dispatch(mode+2,4); break;
        }
        vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,qp,1);
        if(step==end){
            sync();
            vkCmdCopyImageToBuffer(cmd,img[3],general,buf,1,&region);
            VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
            mb.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
            mb.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
            vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&mb,0,nullptr,0,nullptr);
        }
        submit();
        uint64_t ts[2];
        VK(vkGetQueryPoolResults(dev,qp,0,2,sizeof(ts),ts,sizeof(uint64_t),VK_QUERY_RESULT_64_BIT|VK_QUERY_RESULT_WAIT_BIT));
        if(step>=warm && step<end) times[mode][step-warm]=double((ts[1]-ts[0])&(~uint64_t(0)>>(64-fam[family].timestampValidBits)))*props.limits.timestampPeriod/1e6;
        if(step==end){
            char path[128];
            std::snprintf(path,sizeof(path),"%ux%u_%g_%s.raw",w,h,params.a,modes[mode]);
            FILE* out=nullptr;
            fopen_s(&out,path,"wb");
            if(!out||std::fwrite(data,1,bytes,out)!=bytes||std::fclose(out)) return 5;
        }
    }
    for(U i=0;i<7;i++){
        auto t=times[i];
        std::printf("%s ms",modes[i]);
        for(U j=0;j<reps;j++) std::printf(" %.6f",t[j]);
        std::sort(t,t+reps);
        std::printf(" median %.6f range %.6f %.6f\n",(t[reps/2-1]+t[reps/2])/2,t[0],t[reps-1]);
    }
    vkDestroyQueryPool(dev,qp,nullptr);
    vkDestroyCommandPool(dev,cmdPool,nullptr);
    for(auto p:pipe) vkDestroyPipeline(dev,p,nullptr);
    vkDestroyDescriptorPool(dev,pool,nullptr);
    vkDestroyPipelineLayout(dev,pl,nullptr);
    vkDestroyDescriptorSetLayout(dev,layout,nullptr);
    for(U i=0;i<4;i++){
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
