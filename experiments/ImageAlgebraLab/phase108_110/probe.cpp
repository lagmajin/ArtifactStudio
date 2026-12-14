#include <algorithm>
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
    int effect=std::atoi(argv[5]); CHECK(effect>=0 && effect<3);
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
        else d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS|BIND_RENDER_TARGET;
        Ptr<ITexture> t;dev->CreateTexture(d,src,&t);CHECK(t);return t;
    };
    auto bg=texture("background",false,&initial);
    auto output=texture("result");
    Ptr<ITexture> stage;
    if(!timing)stage=texture("readback",true);
    Ptr<IPipelineState> pipe[9];
    Ptr<IShaderResourceBinding> srb[9];
    const char* entries[]={"ExpandedCS","SharedCS","PairCS","PreviewCS","PreviewCS","PreviewCS","PreviewCS","PreviewCS","PreviewCS"};
    for(int i=0;i<9;i++){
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
    for(int i=0;i<9;++i){
        pipe[i]->CreateShaderResourceBinding(&srb[i],true);CHECK(srb[i]);
        auto bind=[&](const char* name,IDeviceObject* obj){
            auto* v=srb[i]->GetVariableByName(SHADER_TYPE_COMPUTE,name);
            CHECK(v);v->Set(obj);
        };
        bind("Params",params);
        bind("Background",bg->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        bind("Output",output->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
    }
    Ptr<IQuery> queries[2];
    for(auto& q:queries){
        QueryDesc desc;desc.Name="Local timestamp";desc.Type=QUERY_TYPE_TIMESTAMP;
        dev->CreateQuery(desc,&q);CHECK(q);
    }
    constexpr Uint32 sx[]={1,1,1,1,1,1,1,1,1},sy[]={1,1,1,1,1,1,1,1,1};
    auto dispatch=[&](int i){
        Uint32 x=16*sx[i],y=(i==2?32:16)*sy[i];
        ctx->SetPipelineState(pipe[i]);
        ctx->CommitShaderResources(srb[i],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{(w+x-1)/x,(h+y-1)/y,1});
    };
    auto draw=[&](int i){
        ctx->EndQuery(queries[0]);

        dispatch(i);
        ctx->EndQuery(queries[1]);
        ctx->WaitForIdle();
        QueryDataTimestamp a,b;
        CHECK(queries[0]->GetData(&a,sizeof(a)) && queries[1]->GetData(&b,sizeof(b)));
        CHECK(a.Frequency && b.Frequency==a.Frequency && b.Counter>=a.Counter);
        return 1000.*double(b.Counter-a.Counter)/a.Frequency;
    };
    if(!timing){
        auto* ref=static_cast<float*>(std::malloc(bytes));CHECK(ref);
        for(int i=0;i<9;++i){
            const float poison[4]={-100,-100,-100,-100};
            ctx->ClearRenderTarget(output->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET),poison,transition);
            draw(i);
            ctx->CopyTexture(CopyTextureAttribs{output,transition,stage,transition});
            ctx->WaitForIdle();
            MappedTextureSubresource map;
            ctx->MapTextureSubresource(stage,0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,map);
            CHECK(map.pData);
            double signal[4]{},error[4]{},peak[4]{},regionSum[4]{},regionMax[4]{};
            unsigned counts[4]{};
            for(Uint32 y=0;y<h;++y){
                auto row=reinterpret_cast<const float*>(static_cast<const char*>(map.pData)+map.Stride*(y/sy[i]));
                auto dst=ref+size_t(y)*w*4;
                if(i==0)std::memcpy(dst,row,16*w);
                if(i<3)CHECK(!std::memcmp(dst,row,16*w));
                for(Uint32 x=0;x<w;++x){
                    auto in=pixels+4*(x+y*w);
                    auto a=row+4*(x/sx[i]);
                    auto r=dst+4*x;
                    CHECK(a[3]>=0 && a[3]<=1);
                    double se=0,m=0;
                    for(int c=0;c<4;++c){
                        CHECK(std::isfinite(a[c]) && a[c]!=-100);
                        double d=double(a[c])-r[c],v=double(in[c])-r[c];
                        signal[c]+=v*v;error[c]+=d*d;
                        peak[c]=std::max(peak[c],std::abs(d));
                        se+=d*d;m=std::max(m,std::abs(d));
                    }
                    bool mask[]={x<8||y<8||x+8>=w||y+8>=h,in[0]>1,in[3]<1,x%113==y%113};
                    for(int k=0;k<4;++k)if(mask[k]){
                        ++counts[k];regionSum[k]+=se;regionMax[k]=std::max(regionMax[k],m);
                    }
                }
            }
            ctx->UnmapTextureSubresource(stage,0,0);
            for(int k=0;k<4;++k){
                std::printf("quality %d %d %.17g %.17g %.17g %u %.17g %.17g\n",
                    i,k,signal[k],error[k],peak[k],counts[k],regionSum[k],regionMax[k]);
            }
        }
        std::free(ref);
    }
    for(int repeat=0;repeat<2 && frames;repeat++){
        for(Uint32 t=0;t<frames+10;t++){
            double ms[9]{};
            for(int j=0;j<9;j++){
                int k=(j+t+repeat*4)%9;
                ms[k]=draw(k);
            }
            if(t>=10){
                std::printf("frame %d %u",repeat,t-10);
                for(double v:ms)std::printf(" %.9f",v);
                std::printf("\n");
            }
            ctx->FinishFrame();
        }
    }
    std::free(pixels);
    return 0;
}
