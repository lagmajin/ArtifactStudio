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
    bool animated=std::atoi(argv[5])!=0;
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
    struct Params { Uint32 w,h,frame,reset;float gain;Uint32 stage,pad[2];damage::Rect panel; };
    static_assert(sizeof(Params)==48);
    auto buffer=[&](Uint32 bytes){
        BufferDesc desc;
        desc.Name="IAE constants";desc.Size=bytes;desc.BindFlags=BIND_UNIFORM_BUFFER;
        Ptr<IBuffer> b;
        dev->CreateBuffer(desc,nullptr,&b);CHECK(b);return b;
    };
    auto params=buffer(48),offset=buffer(16);
    auto bytes=size_t(w)*h*16;
    auto* pixels=static_cast<float*>(std::malloc(bytes));CHECK(pixels);
    for(Uint32 y=0;y<h;y++)for(Uint32 x=0;x<w;x++){
        auto* p=pixels+4*(x+y*w);
        p[3]=x%128<8?.713f:1.f;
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
    auto mid=texture("composite"),ref=texture("reference"),base=texture("normal"),pred=texture("predicted");
    Ptr<ITexture> stage;
    if(!timing)stage=texture("readback",true);
    Ptr<IPipelineState> pipe[3];
    Ptr<IShaderResourceBinding> srb[4];
    const char* entries[]={"ComposeCS","ShadeCS","FusedCS"};
    for(int i=0;i<3;i++){
        char name[64];std::snprintf(name,sizeof(name),"%s.dxil",entries[i]);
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
    auto bind=[&](int i,ITexture* input,ITexture* output){
        auto& p=pipe[i==3?2:i];
        p->CreateShaderResourceBinding(&srb[i],true);CHECK(srb[i]);
        auto set=[&](const char* name,IDeviceObject* obj){
            auto* v=srb[i]->GetVariableByName(SHADER_TYPE_COMPUTE,name);
            if(!v)std::fprintf(stderr,"missing %s on %d\n",name,i);
            CHECK(v);v->Set(obj);
        };
        set("Params",params);set("Area",offset);
        set(i==1?"Current":"Background",input->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        set("Output",output->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
        return diligent::Pass{p,srb[i]};
    };
    diligent::Resources resources{bind(0,bg,mid),bind(1,mid,ref),{},offset};
    auto normal=bind(2,bg,base),spec=bind(3,bg,pred);
    Ptr<IQuery> queries[2];
    for(auto& q:queries){
        QueryDesc desc;desc.Name="IAE stamp";desc.Type=QUERY_TYPE_TIMESTAMP;
        dev->CreateQuery(desc,&q);CHECK(q);
    }
    auto read=[&](ITexture* t,bool save){
        ctx->CopyTexture(CopyTextureAttribs{t,transition,stage,transition});
        ctx->WaitForIdle();
        MappedTextureSubresource map;
        ctx->MapTextureSubresource(stage,0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,map);
        CHECK(map.pData);
        for(Uint32 y=0;y<h;y++){
            auto row=static_cast<const char*>(map.pData)+map.Stride*y;
            auto* dst=pixels+4*w*y;
            if(save){
                std::memcpy(dst,row,16*w);
                for(Uint32 k=0;k<4*w;k++) CHECK(std::isfinite(dst[k]));
            }else if(std::memcmp(dst,row,16*w)){
                for(Uint32 k=0;k<4*w;k++){
                    float v=reinterpret_cast<const float*>(row)[k];
                    if(std::memcmp(&v,dst+k,4)){
                        std::fprintf(stderr,"mismatch %s %u %u %u %.10g %.10g\n",t->GetDesc().Name,k/4,y,k%4,dst[k],v);
                        CHECK(false);
                    }
                }
            }
        }
        ctx->UnmapTextureSubresource(stage,0,0);
    };
    Profiles costs;
    for(auto& c:costs.byCoverage)c={{10,5,0,1,0,0}};
    FrameRequest r;
    r.radius=2;r.change=damage::Change::StaticInterior;r.access={true,true,false,false};
    auto draw=[&](damage::State old,damage::State now,diligent::Pass pass,bool full=false){
        r.previous=old;r.current=now;
        r.change=animated && old.frame!=now.frame ? damage::Change::AnimatedInterior : damage::Change::StaticInterior;
        FramePlan plan;
        CHECK(planFrame(r,costs,plan));
        if(full){CHECK(plan.work.reset);plan.path=damage::Path::Reference;}
        if(!plan.work.count)return 0.;
        Params cb{w,h,Uint32(now.frame),Uint32(plan.work.reset),.73f,animated?31u:30u,{},now.panel};
        resources.fused=pass;
        ctx->EndQuery(queries[0]);
        ctx->UpdateBuffer(params,0,sizeof(cb),&cb,transition);
        CHECK(diligent::record(*ctx,plan,w,h,resources));
        ctx->EndQuery(queries[1]);
        ctx->WaitForIdle();
        QueryDataTimestamp a,b;
        CHECK(queries[0]->GetData(&a,sizeof(a)) && queries[1]->GetData(&b,sizeof(b)));
        CHECK(a.Frequency && a.Frequency==b.Frequency && b.Counter>=a.Counter);
        return 1000.*double(b.Counter-a.Counter)/a.Frequency;
    };
    damage::State old{};
    int x=0;
    for(Uint32 t=0;t<frames;t++){
        int guess=t?(x+11)%(int(w)/2+1):0;
        bool miss=t && (t%5==2 || t%5==4);
        x=miss?(guess+int(w)/5)%(int(w)/2+1):guess;
        int y=t*3%(h/2+1);
        damage::State actual{{int(w),int(h),1,1,1,1},t,{x,y,x+int(w/2),y+int(h/2)},true};
        auto predicted=actual;predicted.panel.x=guess;predicted.panel.r=guess+int(w/2);
        double plain=0,early=0,repair=0;
        if(t%2==0)plain=draw(old,actual,normal);
        early=draw(old,predicted,spec);
        if(miss)repair=draw(predicted,actual,spec);
        if(t%2)plain=draw(old,actual,normal);
        if(!timing){
            draw({},actual,normal,true);
            read(ref,true);read(base,false);read(pred,false);
        }
        std::printf("frame %u %d %.9f %.9f %.9f\n",t,int(miss),plain,early,repair);
        old=actual;
        ctx->FinishFrame();
    }
    ctx->WaitForIdle();
    std::free(pixels);
    return 0;
}
