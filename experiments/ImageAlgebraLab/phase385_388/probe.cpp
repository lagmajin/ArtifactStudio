// Phase385: the reduction of the exposure statistics, single group and parallel.
//
// The two reductions are measured apart: the single group one walks all the
// tile partial sums in one group, the parallel one splits them over 256 groups
// and adds the 256 sums in a second pass.
//
// usage: probe <w> <h> <mode 301..305> <input.bin>
#include <chrono>
#include <algorithm>
#include <vector>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <d3d12.h>
#include <iae/diligent/Record.hpp>
#include <Graphics/GraphicsEngineD3D12/interface/EngineFactoryD3D12.h>
#include <Graphics/GraphicsEngine/interface/RenderDevice.h>
#include <Common/interface/RefCntAutoPtr.hpp>
using namespace Diligent;
using namespace iae;
template<class T> using Ptr=RefCntAutoPtr<T>;
static void require(bool ok,int line){
    if(!ok){std::fprintf(stderr,"failure at %d\n",line);std::exit(3);}
}
#define CHECK(x) require(bool(x),__LINE__)

int main(int argc,char** argv){
    CHECK(argc>=5);
    Uint32 w=std::atoi(argv[1]),h=std::atoi(argv[2]);
    Uint32 mode=std::atoi(argv[3]);
    CHECK(mode>=301&&mode<=305);
    const char* input=argv[4];
    Ptr<IRenderDevice> dev;
    Ptr<IDeviceContext> ctx;
    EngineD3D12CreateInfo ci;
    ci.EnableValidation=false;
    ci.Features.TimestampQueries=DEVICE_FEATURE_STATE_ENABLED;
    auto* factory=GetEngineFactoryD3D12();
    CHECK(factory);
    factory->CreateDeviceAndContextsD3D12(ci,&dev,&ctx);
    CHECK(dev&&ctx);
    std::printf("gpu %s %u %u mode %u\n",dev->GetAdapterInfo().Description,w,h,mode);
    std::fflush(stdout);
    constexpr auto transition=RESOURCE_STATE_TRANSITION_MODE_TRANSITION;

    Uint32 bytes=size_t(w)*h*16;
    auto* pixels=static_cast<float*>(std::malloc(bytes));CHECK(pixels);
    {
        FILE* f=nullptr;CHECK(!fopen_s(&f,input,"rb")&&f);
        CHECK(std::fread(pixels,1,bytes,f)==bytes);
        std::fclose(f);
    }
    auto texture=[&](const char* name,bool staging,TextureData* src){
        TextureDesc d;
        d.Name=name;d.Type=RESOURCE_DIM_TEX_2D;d.Format=TEX_FORMAT_RGBA32_FLOAT;
        d.Width=w;d.Height=h;d.MipLevels=1;
        if(staging){d.Usage=USAGE_STAGING;d.CPUAccessFlags=CPU_ACCESS_READ;}
        else d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;
        Ptr<ITexture> t;dev->CreateTexture(d,src,&t);CHECK(t);return t;
    };
    TextureSubResData sub{pixels,Uint64(w)*16};
    TextureData initial{&sub,1};
    auto src=texture("source",false,&initial);

    Uint32 tilesX=(w+15)/16,tilesY=(h+15)/16;
    Uint32 tiles=tilesX*tilesY;
    BufferDesc d;
    d.Name="partials";d.Size=Uint64(tiles)*16;d.Mode=BUFFER_MODE_STRUCTURED;d.ElementByteStride=16;
    d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;
    Ptr<IBuffer> partials;
    dev->CreateBuffer(d,nullptr,&partials);CHECK(partials);
    d.Name="gain";d.Size=16;d.Mode=BUFFER_MODE_STRUCTURED;d.ElementByteStride=16;
    d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;
    Ptr<IBuffer> gain;
    dev->CreateBuffer(d,nullptr,&gain);CHECK(gain);
    d.Name="slice sums";d.Size=256*16;d.Mode=BUFFER_MODE_STRUCTURED;d.ElementByteStride=16;
    d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;
    Ptr<IBuffer> slices;
    dev->CreateBuffer(d,nullptr,&slices);CHECK(slices);
    BufferDesc ud;
    ud.Name="constants";ud.Size=32;ud.BindFlags=BIND_UNIFORM_BUFFER;
    Ptr<IBuffer> constants;
    dev->CreateBuffer(ud,nullptr,&constants);CHECK(constants);

    struct Item{const char* entry;const char* file;};
    Item items[]={{"TileSum","tilesum"},{"Reduce","reduce"},{"ReduceSlice","reduceslice"},
                  {"ReduceFinal","reducefinal"}};
    constexpr int count=sizeof(items)/sizeof(Item);
    Ptr<IPipelineState> pipe[count];
    Ptr<IShaderResourceBinding> srb[count];
    for(int i=0;i<count;i++){
        char name[64];
        std::snprintf(name,sizeof(name),"%s.dxil",items[i].file);
        FILE* fp=nullptr;CHECK(!fopen_s(&fp,name,"rb")&&fp);
        static unsigned char code[262144];
        auto n=std::fread(code,1,sizeof(code),fp);std::fclose(fp);CHECK(n&&n<sizeof(code));
        ShaderCreateInfo info;
        info.Desc.Name=items[i].entry;info.Desc.ShaderType=SHADER_TYPE_COMPUTE;
        info.ByteCode=code;info.ByteCodeSize=n;info.EntryPoint=items[i].entry;
        Ptr<IShader> shader;dev->CreateShader(info,&shader);CHECK(shader);
        ComputePipelineStateCreateInfo ps;
        ps.PSODesc.Name=items[i].entry;ps.pCS=shader;
        ps.PSODesc.ResourceLayout.DefaultVariableType=SHADER_RESOURCE_VARIABLE_TYPE_MUTABLE;
        dev->CreateComputePipelineState(ps,&pipe[i]);
        if(!pipe[i])std::printf("pipeline %d (%s) failed\n",i,items[i].file);
        CHECK(pipe[i]);
        pipe[i]->CreateShaderResourceBinding(&srb[i],true);CHECK(srb[i]);
    }
    auto bind=[&](int i,const char* name,IDeviceObject* obj){
        auto* v=srb[i]->GetVariableByName(SHADER_TYPE_COMPUTE,name);
        if(!v){std::fprintf(stderr,"pass %d has no variable %s\n",i,name);std::exit(3);}
        v->Set(obj);
    };
    for(int i=0;i<count;i++)bind(i,"Constants",constants);
    bind(0,"Source",src->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
    bind(0,"Partials",partials->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
    bind(1,"Partials",partials->GetDefaultView(BUFFER_VIEW_SHADER_RESOURCE));
    bind(1,"Gain",gain->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
    bind(2,"Partials",partials->GetDefaultView(BUFFER_VIEW_SHADER_RESOURCE));
    bind(2,"SliceSums",slices->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
    bind(3,"SliceSums",slices->GetDefaultView(BUFFER_VIEW_SHADER_RESOURCE));
    bind(3,"Gain",gain->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));

    Uint32 cb[8]={w,h,0,0,w,h,mode,0};
    ctx->UpdateBuffer(constants,0,sizeof(cb),cb,transition);

    // the partial sums of the whole frame
    {
        ctx->SetPipelineState(pipe[0]);
        ctx->CommitShaderResources(srb[0],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{tilesX,tilesY,1});
        ctx->WaitForIdle();
    }
    // the gain of each reduction, read back through a staging buffer
    auto readGain=[&](float* g){
        BufferDesc sd;
        sd.Name="gain readback";sd.Size=16;sd.Usage=USAGE_STAGING;sd.CPUAccessFlags=CPU_ACCESS_READ;
        Ptr<IBuffer> readback;
        dev->CreateBuffer(sd,nullptr,&readback);CHECK(readback);
        ctx->CopyBuffer(gain,0,transition,readback,0,16,transition);
        ctx->WaitForIdle();
        void* mapped=nullptr;
        ctx->MapBuffer(readback,MAP_READ,MAP_FLAG_DO_NOT_WAIT,mapped);
        CHECK(mapped);
        std::memcpy(g,mapped,16);
        ctx->UnmapBuffer(readback,MAP_READ);
    };
    ctx->SetPipelineState(pipe[1]);
    ctx->CommitShaderResources(srb[1],transition);
    ctx->DispatchCompute(DispatchComputeAttribs{1,1,1});
    float single[4],parallel[4];
    readGain(single);
    std::printf("gain single %.9f %.9f %.9f %.9f\n",single[0],single[1],single[2],single[3]);
    ctx->SetPipelineState(pipe[2]);
    ctx->CommitShaderResources(srb[2],transition);
    ctx->DispatchCompute(DispatchComputeAttribs{256,1,1});
    ctx->SetPipelineState(pipe[3]);
    ctx->CommitShaderResources(srb[3],transition);
    ctx->DispatchCompute(DispatchComputeAttribs{1,1,1});
    readGain(parallel);
    std::printf("gain parallel %.9f %.9f %.9f %.9f\n",parallel[0],parallel[1],parallel[2],parallel[3]);

    // the timing loop: both reductions are measured apart
    Ptr<IQuery> queries[4];
    for(auto& q:queries){
        QueryDesc desc;desc.Name="timestamp";desc.Type=QUERY_TYPE_TIMESTAMP;
        dev->CreateQuery(desc,&q);CHECK(q);
    }
    double sumSingle=0,sumSlice=0,sumFinal=0;
    const Uint32 frames=30;
    for(Uint32 t=0;t<frames;t++){
        ctx->EndQuery(queries[0]);
        ctx->SetPipelineState(pipe[1]);
        ctx->CommitShaderResources(srb[1],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{1,1,1});
        ctx->EndQuery(queries[1]);
        ctx->SetPipelineState(pipe[2]);
        ctx->CommitShaderResources(srb[2],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{256,1,1});
        ctx->EndQuery(queries[2]);
        ctx->SetPipelineState(pipe[3]);
        ctx->CommitShaderResources(srb[3],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{1,1,1});
        ctx->EndQuery(queries[3]);
        ctx->WaitForIdle();
        QueryDataTimestamp a,b,c,d;
        CHECK(queries[0]->GetData(&a,sizeof(a))&&queries[1]->GetData(&b,sizeof(b))&&
              queries[2]->GetData(&c,sizeof(c))&&queries[3]->GetData(&d,sizeof(d)));
        sumSingle+=1000.*double(b.Counter-a.Counter)/a.Frequency;
        sumSlice+=1000.*double(c.Counter-b.Counter)/b.Frequency;
        sumFinal+=1000.*double(d.Counter-c.Counter)/c.Frequency;
        ctx->FinishFrame();
    }
    std::printf("frames %u single %.6f slice %.6f final %.6f\n",frames,
        sumSingle/double(frames),sumSlice/double(frames),sumFinal/double(frames));
    std::free(pixels);
    return 0;
}
