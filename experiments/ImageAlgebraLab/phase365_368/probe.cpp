// Phase365: auto exposure on D3D12 (Diligent), the backend the product uses.
//
// Stage 1 tiles the frame and writes one partial sum per tile.
// Stage 2 reduces the partial sums in a single group and writes the mean.
// Stage 3 applies the gain to every pixel.
//
// The input is a linear premultiplied RGBA32F surface. The mean is taken over
// the opaque pixels (alpha > 0) of the premultiplied RGB. The gain is
// clamp(key / mean, 0.25, 4.0) with key = 0.18, applied to RGB only.
//
// With a rectangle given, the aggregation runs over that rectangle only (the
// partial sums of the tiles inside it) and the resulting mean drives the gain
// for the whole frame. That is the "rectangle notification" path of phase174:
// the cost of the aggregation then follows the changed area, not the frame.
//
// usage: probe <w> <h> [frames] [--scale S] [--rect x0 y0 x1 y1]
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
static constexpr float kKey=0.18f;
static constexpr float kMinGain=0.25f;
static constexpr float kMaxGain=4.0f;

int main(int argc,char** argv){
    CHECK(argc>=3);
    Uint32 w=std::atoi(argv[1]),h=std::atoi(argv[2]);
    Uint32 frames=20;
    double scale=1.0;
    bool rectMode=false;
    Uint32 rx0=0,ry0=0,rx1=0,ry1=0;
    for(int i=3;i<argc;i++){
        if(!std::strcmp(argv[i],"--scale")&&i+1<argc){scale=std::atof(argv[++i]);continue;}
        if(!std::strcmp(argv[i],"--rect")&&i+4<argc){
            rx0=std::atoi(argv[i+1]);ry0=std::atoi(argv[i+2]);
            rx1=std::atoi(argv[i+3]);ry1=std::atoi(argv[i+4]);
            rectMode=true;i+=4;continue;
        }
        frames=std::atoi(argv[i]);
    }
    CHECK(scale>0.0&&scale<1000.0);
    if(rectMode)CHECK(rx1>rx0&&ry1>ry0&&rx1<=w&&ry1<=h);
    CHECK(w>=32&&w<=7680&&h>=32&&h<=4320&&frames<=1000);
    Ptr<IRenderDevice> dev;
    Ptr<IDeviceContext> ctx;
    EngineD3D12CreateInfo ci;
    ci.EnableValidation=false;
    ci.Features.TimestampQueries=DEVICE_FEATURE_STATE_ENABLED;
    auto* factory=GetEngineFactoryD3D12();
    CHECK(factory);
    factory->CreateDeviceAndContextsD3D12(ci,&dev,&ctx);
    CHECK(dev&&ctx);
    std::printf("gpu %s %u %u %s\n",dev->GetAdapterInfo().Description,w,h,rectMode?"rect":"full");
    std::printf("mode scale %.6f rect %u %u %u %u\n",scale,rx0,ry0,rx1,ry1);
    std::fflush(stdout);
    constexpr auto transition=RESOURCE_STATE_TRANSITION_MODE_TRANSITION;

    // the chart: the same synthetic image the phase187/188 harnesses used
    Uint32 bytes=size_t(w)*h*16;
    auto* pixels=static_cast<float*>(std::malloc(bytes));CHECK(pixels);
    for(Uint32 y=0;y<h;y++)for(Uint32 x=0;x<w;x++){
        auto* p=pixels+4*(x+y*w);
        p[3]=(x+y)%79<5?0.f:((x/9+y/11)%7==0?.5f:(x%128<8?.713f:1.f));
        p[0]=(x%128<8?63.73f:float(x%97)/96-.25f)*p[3];
        p[1]=float((x+y)%31)/30*p[3];p[2]=(x%113==y%113?.91f:.18f)*p[3];
        p[0]*=float(scale);p[1]*=float(scale);p[2]*=float(scale);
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

    // the aggregation area: the whole frame, or the notified rectangle
    Uint32 ax0=rectMode?rx0:0,ay0=rectMode?ry0:0,ax1=rectMode?rx1:w,ay1=rectMode?ry1:h;
    Uint32 tilesX=(ax1-ax0+15)/16,tilesY=(ay1-ay0+15)/16;
    Uint32 tiles=tilesX*tilesY;
    BufferDesc d;
    d.Name="partials";d.Size=Uint64(tiles)*16;d.Mode=BUFFER_MODE_STRUCTURED;d.ElementByteStride=16;
    d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;
    Ptr<IBuffer> partials;
    dev->CreateBuffer(d,nullptr,&partials);CHECK(partials);
    d.Name="counts";d.Size=Uint64(tiles)*4;d.Mode=BUFFER_MODE_STRUCTURED;d.ElementByteStride=4;
    d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;
    Ptr<IBuffer> counts;
    dev->CreateBuffer(d,nullptr,&counts);CHECK(counts);
    d.Name="mean";d.Size=16;d.Mode=BUFFER_MODE_STRUCTURED;d.ElementByteStride=16;
    d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;
    Ptr<IBuffer> mean;
    dev->CreateBuffer(d,nullptr,&mean);CHECK(mean);
    d.Name="mean count";d.Size=4;d.Mode=BUFFER_MODE_STRUCTURED;d.ElementByteStride=4;
    d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;
    Ptr<IBuffer> meanCount;
    dev->CreateBuffer(d,nullptr,&meanCount);CHECK(meanCount);
    BufferDesc ud;
    ud.Name="constants";ud.Size=32;ud.BindFlags=BIND_UNIFORM_BUFFER;
    Ptr<IBuffer> constants;
    dev->CreateBuffer(ud,nullptr,&constants);CHECK(constants);

    struct Item{const char* entry;const char* file;};
    Item items[]={{"TileSum","tilesum"},{"Reduce","reduce"},{"Apply","apply"}};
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
    bind(0,"Counts",counts->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
    bind(1,"Partials",partials->GetDefaultView(BUFFER_VIEW_SHADER_RESOURCE));
    bind(1,"Counts",counts->GetDefaultView(BUFFER_VIEW_SHADER_RESOURCE));
    bind(1,"Mean",mean->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
    bind(1,"MeanCount",meanCount->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
    bind(2,"Source",src->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
    bind(2,"Mean",mean->GetDefaultView(BUFFER_VIEW_SHADER_RESOURCE));
    bind(2,"Destination",dst->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));

    // Size, aggregation origin, aggregation size
    Uint32 cb[8]={w,h,ax0,ay0,ax1-ax0,ay1-ay0,0,0};
    ctx->UpdateBuffer(constants,0,sizeof(cb),cb,transition);

    Ptr<IQuery> queries[6];
    for(auto& q:queries){
        QueryDesc desc;desc.Name="timestamp";desc.Type=QUERY_TYPE_TIMESTAMP;
        dev->CreateQuery(desc,&q);CHECK(q);
    }
    auto dispatch=[&](int i,Uint32 gx,Uint32 gy){
        ctx->SetPipelineState(pipe[i]);
        ctx->CommitShaderResources(srb[i],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{gx,gy,1});
    };
    auto aggregate=[&]{
        dispatch(0,tilesX,tilesY);
        dispatch(1,1,1);
    };
    auto apply=[&]{dispatch(2,(w+15)/16,(h+15)/16);};

    // the coefficients, read back through staging buffers
    float coeff[4]={0,0,0,0};
    Uint32 gpuCount=0;
    {
        BufferDesc sd;
        sd.Name="mean readback";sd.Size=16;sd.Usage=USAGE_STAGING;sd.CPUAccessFlags=CPU_ACCESS_READ;
        Ptr<IBuffer> readback;
        dev->CreateBuffer(sd,nullptr,&readback);CHECK(readback);
        BufferDesc sd2;
        sd2.Name="count readback";sd2.Size=4;sd2.Usage=USAGE_STAGING;sd2.CPUAccessFlags=CPU_ACCESS_READ;
        Ptr<IBuffer> countReadback;
        dev->CreateBuffer(sd2,nullptr,&countReadback);CHECK(countReadback);
        aggregate();
        ctx->CopyBuffer(mean,0,transition,readback,0,16,transition);
        ctx->CopyBuffer(meanCount,0,transition,countReadback,0,4,transition);
        ctx->WaitForIdle();
        void* mapped=nullptr;
        ctx->MapBuffer(readback,MAP_READ,MAP_FLAG_DO_NOT_WAIT,mapped);
        CHECK(mapped);
        std::memcpy(coeff,mapped,16);
        ctx->UnmapBuffer(readback,MAP_READ);
        void* mappedCount=nullptr;
        ctx->MapBuffer(countReadback,MAP_READ,MAP_FLAG_DO_NOT_WAIT,mappedCount);
        CHECK(mappedCount);
        std::memcpy(&gpuCount,mappedCount,4);
        ctx->UnmapBuffer(countReadback,MAP_READ);
    }
    // the CPU reference of the same definition, over the same area
    double sumR=0,sumG=0,sumB=0;Uint64 opaque=0;
    for(Uint32 y=ay0;y<ay1;y++)for(Uint32 x=ax0;x<ax1;x++){
        auto* p=pixels+4*(x+y*w);
        if(p[3]>0.f){sumR+=p[0];sumG+=p[1];sumB+=p[2];opaque++;}
    }
    double meanR=sumR/double(opaque),meanG=sumG/double(opaque),meanB=sumB/double(opaque);
    double lum=(0.2126*meanR+0.7152*meanG+0.0722*meanB);
    double gain=std::min(std::max(double(kKey)/lum,double(kMinGain)),double(kMaxGain));
    std::printf("coeff gpu %.9f %.9f %.9f %u\n",coeff[0],coeff[1],coeff[2],gpuCount);
    std::printf("coeff cpu %.9f %.9f %.9f %llu\n",meanR,meanG,meanB,(unsigned long long)opaque);
    std::printf("gain cpu %.9f\n",gain);

    // dump the graded surface for the offline numerical check
    {
        apply();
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
    // the timing loop: the aggregation and the application are measured apart,
    // and the wall clock covers the whole frame including the sync
    double sumAgg=0,sumApply=0,sumWall=0;
    for(Uint32 t=0;t<frames;t++){
        auto t0=std::chrono::steady_clock::now();
        ctx->EndQuery(queries[0]);
        aggregate();
        ctx->EndQuery(queries[1]);
        apply();
        ctx->EndQuery(queries[2]);
        ctx->WaitForIdle();
        QueryDataTimestamp a,b,c;
        CHECK(queries[0]->GetData(&a,sizeof(a))&&queries[1]->GetData(&b,sizeof(b))&&queries[2]->GetData(&c,sizeof(c)));
        sumAgg+=1000.*double(b.Counter-a.Counter)/a.Frequency;
        sumApply+=1000.*double(c.Counter-b.Counter)/b.Frequency;
        sumWall+=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t0).count();
        ctx->FinishFrame();
    }
    std::printf("frames %u aggregate %.6f apply %.6f wall %.6f\n",frames,
        sumAgg/double(frames),sumApply/double(frames),sumWall/double(frames));
    std::free(pixels);
    return 0;
}
