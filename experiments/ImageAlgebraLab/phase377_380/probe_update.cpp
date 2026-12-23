// Phase377: the cost of maintaining the exposure statistics incrementally.
//
// The rectangle path changes the gain because the statistics are taken over
// the changed region only. The alternative is to keep the statistics of the
// whole frame and update them when a region changes: the partial sums of the
// tiles that the region touches are subtracted and the new ones are added.
//
// This probe measures that update on the GPU: it recomputes the partial sums
// of the tiles inside a rectangle and writes them into the persistent partial
// sum buffer, then reduces the whole buffer to the gain.
//
// usage: probe <w> <h> <mode 301..305> <input.bin> <rx0> <ry0> <rx1> <ry1>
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
    CHECK(argc>=9);
    Uint32 w=std::atoi(argv[1]),h=std::atoi(argv[2]);
    Uint32 mode=std::atoi(argv[3]);
    CHECK(mode>=301&&mode<=305);
    const char* input=argv[4];
    Uint32 rx0=std::atoi(argv[5]),ry0=std::atoi(argv[6]);
    Uint32 rx1=std::atoi(argv[7]),ry1=std::atoi(argv[8]);
    CHECK(rx1>rx0&&ry1>ry0&&rx1<=w&&ry1<=h);
    Ptr<IRenderDevice> dev;
    Ptr<IDeviceContext> ctx;
    EngineD3D12CreateInfo ci;
    ci.EnableValidation=false;
    ci.Features.TimestampQueries=DEVICE_FEATURE_STATE_ENABLED;
    auto* factory=GetEngineFactoryD3D12();
    CHECK(factory);
    factory->CreateDeviceAndContextsD3D12(ci,&dev,&ctx);
    CHECK(dev&&ctx);
    std::printf("gpu %s %u %u mode %u rect %u %u %u %u\n",
        dev->GetAdapterInfo().Description,w,h,mode,rx0,ry0,rx1,ry1);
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
    auto dst=texture("graded",false,nullptr);
    auto stage=texture("readback",true,nullptr);

    // the persistent partial sums of the whole frame, one entry per tile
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
    BufferDesc ud;
    ud.Name="constants";ud.Size=32;ud.BindFlags=BIND_UNIFORM_BUFFER;
    Ptr<IBuffer> constants;
    dev->CreateBuffer(ud,nullptr,&constants);CHECK(constants);
    // the rectangle of the update has its own constant buffer, so that the
    // constants of the reduction keep describing the whole frame
    ud.Name="rect";ud.Size=16;
    Ptr<IBuffer> rectConstants;
    dev->CreateBuffer(ud,nullptr,&rectConstants);CHECK(rectConstants);

    struct Item{const char* entry;const char* file;};
    Item items[]={{"TileSum","tilesum"},{"TileSumArea","tilearea"},{"Reduce","reduce"},{"Apply","apply"}};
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
    bind(1,"Rect",rectConstants);
    bind(0,"Source",src->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
    bind(0,"Partials",partials->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
    bind(1,"Source",src->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
    bind(1,"Partials",partials->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
    bind(2,"Partials",partials->GetDefaultView(BUFFER_VIEW_SHADER_RESOURCE));
    bind(2,"Gain",gain->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
    bind(3,"Source",src->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
    bind(3,"Gain",gain->GetDefaultView(BUFFER_VIEW_SHADER_RESOURCE));
    bind(3,"Destination",dst->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));

    // the first pass fills the partial sums of the whole frame, the second one
    // updates only the tiles of the changed rectangle. The rectangle is snapped
    // to the tile grid, so the updated tiles are exactly the ones that overlap.
    // The constants of the reduction always describe the whole frame.
    Uint32 cbAll[8]={w,h,0,0,w,h,mode,0};
    ctx->UpdateBuffer(constants,0,sizeof(cbAll),cbAll,transition);
    {
        ctx->SetPipelineState(pipe[0]);
        ctx->CommitShaderResources(srb[0],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{tilesX,tilesY,1});
    }
    Uint32 tx0=(rx0/16)*16,ty0=(ry0/16)*16;
    Uint32 tx1=((rx1+15)/16)*16,ty1=((ry1+15)/16)*16;
    if(tx1>w)tx1=w;
    if(ty1>h)ty1=h;
    Uint32 cbRect[4]={tx0,ty0,tx1-tx0,ty1-ty0};
    ctx->UpdateBuffer(rectConstants,0,sizeof(cbRect),cbRect,transition);
    Uint32 rectTilesX=(tx1-tx0+15)/16,rectTilesY=(ty1-ty0+15)/16;

    float g[4]={0,0,0,0};
    {
        BufferDesc sd;
        sd.Name="gain readback";sd.Size=16;sd.Usage=USAGE_STAGING;sd.CPUAccessFlags=CPU_ACCESS_READ;
        Ptr<IBuffer> readback;
        dev->CreateBuffer(sd,nullptr,&readback);CHECK(readback);
        ctx->SetPipelineState(pipe[1]);
        ctx->CommitShaderResources(srb[1],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{rectTilesX,rectTilesY,1});
        ctx->SetPipelineState(pipe[2]);
        ctx->CommitShaderResources(srb[2],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{1,1,1});
        ctx->CopyBuffer(gain,0,transition,readback,0,16,transition);
        ctx->WaitForIdle();
        void* mapped=nullptr;
        ctx->MapBuffer(readback,MAP_READ,MAP_FLAG_DO_NOT_WAIT,mapped);
        CHECK(mapped);
        std::memcpy(g,mapped,16);
        ctx->UnmapBuffer(readback,MAP_READ);
    }
    std::printf("gain gpu %.9f %.9f %.9f %.9f\n",g[0],g[1],g[2],g[3]);

    {
        ctx->SetPipelineState(pipe[3]);
        ctx->CommitShaderResources(srb[3],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{(w+15)/16,(h+15)/16,1});
        ctx->CopyTexture(CopyTextureAttribs{dst,transition,stage,transition});
        ctx->WaitForIdle();
        MappedTextureSubresource map;
        ctx->MapTextureSubresource(stage,0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,map);
        CHECK(map.pData);
        FILE* f=nullptr;CHECK(!fopen_s(&f,"graded.bin","wb"));
        for(Uint32 y=0;y<h;y++){
            auto row=static_cast<const char*>(map.pData)+map.Stride*y;
            CHECK(std::fwrite(row,16,w,f)==w);
        }
        CHECK(!std::fclose(f));
        ctx->UnmapTextureSubresource(stage,0,0);
    }
    // the timing loop: the incremental update and the reduction are measured apart
    Ptr<IQuery> queries[3];
    for(auto& q:queries){
        QueryDesc desc;desc.Name="timestamp";desc.Type=QUERY_TYPE_TIMESTAMP;
        dev->CreateQuery(desc,&q);CHECK(q);
    }
    double sumUpdate=0,sumReduce=0;
    const Uint32 frames=20;
    for(Uint32 t=0;t<frames;t++){
        ctx->EndQuery(queries[0]);
        ctx->SetPipelineState(pipe[1]);
        ctx->CommitShaderResources(srb[1],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{rectTilesX,rectTilesY,1});
        ctx->EndQuery(queries[1]);
        ctx->SetPipelineState(pipe[2]);
        ctx->CommitShaderResources(srb[2],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{1,1,1});
        ctx->EndQuery(queries[2]);
        ctx->WaitForIdle();
        QueryDataTimestamp a,b,c;
        CHECK(queries[0]->GetData(&a,sizeof(a))&&queries[1]->GetData(&b,sizeof(b))&&queries[2]->GetData(&c,sizeof(c)));
        sumUpdate+=1000.*double(b.Counter-a.Counter)/a.Frequency;
        sumReduce+=1000.*double(c.Counter-b.Counter)/b.Frequency;
        ctx->FinishFrame();
    }
    std::printf("frames %u update %.6f reduce %.6f\n",frames,sumUpdate/double(frames),sumReduce/double(frames));
    std::free(pixels);
    return 0;
}
