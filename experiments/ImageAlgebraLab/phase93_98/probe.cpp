#include <iae/diligent/Record.hpp>
#include <Graphics/GraphicsEngineD3D12/interface/EngineFactoryD3D12.h>
#include <Graphics/GraphicsEngine/interface/RenderDevice.h>
#include <Common/interface/RefCntAutoPtr.hpp>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
using namespace Diligent;
using namespace iae;
template<class T> using Ptr=RefCntAutoPtr<T>;
static void require(bool ok,int line){
    if(!ok){std::fprintf(stderr,"failure at %d\n",line);std::exit(3);}
}
#define CHECK(x) require(bool(x),__LINE__)
int main(int argc,char** argv){
    CHECK(argc==6);
    Uint32 w=std::atoi(argv[1]),h=std::atoi(argv[2]),frames=std::atoi(argv[3]);
    CHECK(w>=32 && w<=7680 && h>=32 && h<=4320 && frames<=1000);
    bool timing=std::atoi(argv[4])!=0;
    int effect=std::atoi(argv[5]); CHECK(effect>=0 && effect<6);
    Ptr<IRenderDevice> dev;
    Ptr<IDeviceContext> ctx;
    EngineD3D12CreateInfo ci;
    ci.EnableValidation=false;
    ci.Features.TimestampQueries=DEVICE_FEATURE_STATE_ENABLED;
    auto* factory=GetEngineFactoryD3D12();
    CHECK(factory);
    factory->CreateDeviceAndContextsD3D12(ci,&dev,&ctx);
    CHECK(dev && ctx);
    std::printf("gpu %s %u %u\n",dev->GetAdapterInfo().Description,w,h);
    std::fflush(stdout);
    constexpr auto transition=RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
    auto buffer=[&](Uint32 bytes){
        BufferDesc desc;
        desc.Name="IAE constants";desc.Size=bytes;desc.BindFlags=BIND_UNIFORM_BUFFER;
        Ptr<IBuffer> b;
        dev->CreateBuffer(desc,nullptr,&b);CHECK(b);return b;
    };
    auto params=buffer(16);
    auto bytes=size_t(w)*h*16;
    auto* pixels=static_cast<float*>(std::malloc(bytes));CHECK(pixels);
    for(Uint32 y=0;y<h;y++)for(Uint32 x=0;x<w;x++){
        auto* p=pixels+4*(x+y*w);
        p[3]=(x+y)%79<5?0.f:((x/9+y/11)%7==0?.5f:(x%128<8?.713f:1.f));
        p[0]=(x%128<8?63.73f:float(x%97)/96-.25f)*p[3];
        p[1]=float((x+y)%31)/30*p[3];p[2]=(x%113==y%113?.91f:.18f)*p[3];
    }
    TextureSubResData sub{pixels,Uint64(w)*16};
    TextureData initial{&sub,1};
    auto texture=[&](const char* name,bool staging=false,TextureData* src=nullptr){
        TextureDesc d;
        d.Name=name;d.Type=RESOURCE_DIM_TEX_2D;d.Format=TEX_FORMAT_RGBA32_FLOAT;
        d.Width=w;d.Height=h;d.MipLevels=1;
        if(staging){d.Usage=USAGE_STAGING;d.CPUAccessFlags=CPU_ACCESS_READ;}
        else d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;
        Ptr<ITexture> t;dev->CreateTexture(d,src,&t);CHECK(t);return t;
    };
    auto bg=texture("background",false,&initial);
    auto mid=texture("rows"),output=texture("result");
    Ptr<ITexture> stage;
    if(!timing)stage=texture("readback",true);
    Ptr<IPipelineState> pipe[5];
    Ptr<IShaderResourceBinding> srb[5];
    const char* entries[]={"DirectCS","RowCS","ColumnCS","TileCS","TileCS"};
    for(int i=0;i<5;i++){
        char name[64];std::snprintf(name,sizeof(name),"%d-%d.dxil",effect,i);
        FILE* fp=nullptr;CHECK(!fopen_s(&fp,name,"rb") && fp);
        static unsigned char code[262144];
        auto n=std::fread(code,1,sizeof(code),fp);std::fclose(fp);CHECK(n && n<sizeof(code));
        ShaderCreateInfo info;
        info.Desc.Name=entries[i];info.Desc.ShaderType=SHADER_TYPE_COMPUTE;
        info.ByteCode=code;info.ByteCodeSize=n;info.EntryPoint=entries[i];
        Ptr<IShader> shader;dev->CreateShader(info,&shader);CHECK(shader);
        ComputePipelineStateCreateInfo ps;
        ps.PSODesc.Name=entries[i];ps.pCS=shader;
        ps.PSODesc.ResourceLayout.DefaultVariableType=SHADER_RESOURCE_VARIABLE_TYPE_MUTABLE;
        dev->CreateComputePipelineState(ps,&pipe[i]);CHECK(pipe[i]);
    }
    Uint32 cb[]={w,h,0,0};
    ctx->UpdateBuffer(params,0,sizeof(cb),cb,transition);
    for(int i=0;i<5;++i){
        pipe[i]->CreateShaderResourceBinding(&srb[i],true);CHECK(srb[i]);
        auto bind=[&](const char* name,IDeviceObject* obj){
            auto* v=srb[i]->GetVariableByName(SHADER_TYPE_COMPUTE,name);
            CHECK(v);v->Set(obj);
        };
        bind("Params",params);
        if(i!=2 || effect==1 || effect==2)
            bind("Background",bg->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        if(i==2)bind("Rows",mid->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        bind("Output",(i==1?mid:output)->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
    }
    Ptr<IQuery> queries[2];
    for(auto& q:queries){
        QueryDesc desc;desc.Name="Local timestamp";desc.Type=QUERY_TYPE_TIMESTAMP;
        dev->CreateQuery(desc,&q);CHECK(q);
    }
    auto dispatch=[&](int i){
        Uint32 x=i==4?32:16,y=256/x;
        ctx->SetPipelineState(pipe[i]);
        ctx->CommitShaderResources(srb[i],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{(w+x-1)/x,(h+y-1)/y,1});
    };
    auto draw=[&](int i){
        ctx->EndQuery(queries[0]);
        if(i==2)dispatch(1);
        dispatch(i);
        ctx->EndQuery(queries[1]);
        ctx->WaitForIdle();
        QueryDataTimestamp a,b;
        CHECK(queries[0]->GetData(&a,sizeof(a)) && queries[1]->GetData(&b,sizeof(b)));
        CHECK(a.Frequency && b.Frequency==a.Frequency && b.Counter>=a.Counter);
        return 1000.*double(b.Counter-a.Counter)/a.Frequency;
    };
    if(!timing){
        for(int i : {0,2,3,4}){
            draw(i);
            ctx->CopyTexture(CopyTextureAttribs{output,transition,stage,transition});
            ctx->WaitForIdle();
            MappedTextureSubresource map;
            ctx->MapTextureSubresource(stage,0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,map);
            CHECK(map.pData);
            for(Uint32 y=0;y<h;++y){
                auto row=static_cast<const char*>(map.pData)+map.Stride*y;
                auto* dst=pixels+4*w*y;
                if(!i){
                    std::memcpy(dst,row,16*w);
                    for(Uint32 k=0;k<4*w;k++) CHECK(std::isfinite(dst[k]));
                }else if(std::memcmp(dst,row,16*w)){
                    std::fprintf(stderr,"mismatch effect=%d variant=%d row=%u\n",effect,i,y);
                    return 4;
                }
            }
            ctx->UnmapTextureSubresource(stage,0,0);
            std::printf("match %d %u\n",i,w*h);
        }
    }
    for(int repeat=0;repeat<2 && frames;repeat++){
        for(Uint32 t=0;t<frames+10;t++){
            double ms[3]{};
            for(int j=0;j<3;j++){
                int k=(j+t+repeat)%3;
                ms[k]=draw(k+2);
            }
            if(t>=10)std::printf("frame %d %u %.9f %.9f %.9f\n",repeat,t-10,ms[0],ms[1],ms[2]);
            ctx->FinishFrame();
        }
    }
    std::free(pixels);
    return 0;
}
