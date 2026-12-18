// phase365_374: the fifth stage of the fused tail.
//
// The baseline pipeline is the existing two dispatch chain:
//   blur (16x16 tile) -> fused glow + unsharp (+ grade + optional fifth stage)
//
// Modes (all tails read the blur result and write the same surface):
//   0 base    inherited fused tail (no grade)
//   1 grade   fourth stage: per channel affine grade
//   2 hue     grade + hue rotation (arithmetic fifth stage)
//   3 sat     grade + saturation (arithmetic fifth stage)
//   4 lut16   grade + 3D LUT, hardware trilinear, RGBA16F table
//   5 lut8    grade + 3D LUT, hardware trilinear, RGBA8 table
//   6 lutm    grade + 3D LUT, manual trilinear (8 loads), RGBA32F table
//   7 lutt    grade + 3D LUT, tetrahedral (4 loads), RGBA32F table
//   8 lutrev  LUT (hardware) then grade: the order swapped
//   9 accum   grade + hue + LUT (hardware): three extra pointwise stages
#include <chrono>
#include <vector>
#include <d3d12.h>
#include <Graphics/GraphicsEngineD3D12/interface/RenderDeviceD3D12.h>
#include <Graphics/GraphicsEngineD3D12/interface/EngineFactoryD3D12.h>
#include <Graphics/GraphicsEngine/interface/RenderDevice.h>
#include <Common/interface/RefCntAutoPtr.hpp>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
using namespace Diligent;
template<class T> using Ptr=RefCntAutoPtr<T>;
static void require(bool ok,int line){
    if(!ok){std::fprintf(stderr,"failure at %d\n",line);std::exit(3);}
}
#define CHECK(x) require(bool(x),__LINE__)
static constexpr int kLutSize=33;
static constexpr int kModes=10;
// lut: 0 none, 1 RGBA16F, 2 RGBA8, 3 RGBA32F
struct Tail {const char* entry;const char* file;int lut;bool sampler;const char* dump;};
static const Tail kTails[kModes]={
    {"PairCS","skip",0,false,"base"},
    {"PairCS","grade",0,false,"grade"},
    {"PairCS","hue",0,false,"hue"},
    {"PairCS","sat",0,false,"sat"},
    {"PairCS","lut",1,true,"lut16"},
    {"PairCS","lut",2,true,"lut8"},
    {"PairCS","lutm",3,false,"lutm"},
    {"PairCS","lutt",3,false,"lutt"},
    {"PairCS","lutrev",1,true,"lutrev"},
    {"PairCS","accum",1,true,"accum"},
};
// Deterministic film style table: per channel smooth contrast, then a tint.
static double lutValue(int r,int g,int b,int ch){
    double x=double(r)/(kLutSize-1),y=double(g)/(kLutSize-1),z=double(b)/(kLutSize-1);
    auto s=[](double v){return v<0.5?2*v*v:1-2*(1-v)*(1-v);};
    double sr=s(x),sg=s(y),sb=s(z);
    double v=ch==0?sr*0.90+sg*0.07+sb*0.03:
            ch==1?sr*0.04+sg*0.92+sb*0.02:
                   sr*0.02+sg*0.06+sb*0.88;
    return v<0?0:(v>1?1:v);
}
static Uint16 toHalf(float v){
    Uint32 f;std::memcpy(&f,&v,4);
    Uint32 sign=(f>>16)&0x8000,u=(f>>23)&0xff,m=f&0x7fffff;
    if(u==0xff)return Uint16(sign|0x7c00|(m?0x200:0));
    int e=int(u)-127+15;
    if(e>=31)return Uint16(sign|0x7c00);
    if(e<=0){
        if(e<-10)return Uint16(sign);
        m|=0x800000;
        int shift=14-e;
        Uint32 h=m>>shift;
        if((m>>(shift-1))&1)h++;
        return Uint16(sign|h);
    }
    Uint32 h=sign|(Uint32(e)<<10)|(m>>13);
    if(m&0x1000)h++;
    return Uint16(h);
}
int main(int argc,char** argv){
    CHECK(argc>=4 && argc<=7);
    Uint32 w=std::atoi(argv[1]),h=std::atoi(argv[2]),frames=std::atoi(argv[3]);
    CHECK(w>=32 && w<=7680 && h>=32 && h<=4320 && frames<=1000);
    bool modeOn[kModes];
    for(int k=0;k<kModes;k++)modeOn[k]=true;
    if(argc>=5){
        for(int k=0;k<kModes;k++)modeOn[k]=false;
        const char* p=argv[4];
        while(*p){
            int m=*p-'0';
            CHECK(m>=0 && m<=9);
            modeOn[m]=true;
            if(*(p+1)==',')p+=2;else break;
        }
    }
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
    // Input fixture: the phase188 fixture 0 (fixed transparency, negative and
    // high values, thin lines; no randomness).
    auto* pixels=static_cast<float*>(std::malloc(size_t(w)*h*16));CHECK(pixels);
    for(Uint32 y=0;y<h;y++)for(Uint32 x=0;x<w;x++){
        auto* p=pixels+4*(x+y*w);
        p[3]=(x+y)%79<5?0.f:((x/9+y/11)%7==0?.5f:(x%128<8?.713f:1.f));
        p[0]=(x%128<8?63.73f:float(x%97)/96-.25f)*p[3];
        p[1]=float((x+y)%31)/30*p[3];p[2]=(x%113==y%113?.91f:.18f)*p[3];
    }
    TextureSubResData sub{pixels,Uint64(w)*16};
    TextureData initial{&sub,1};
    auto texture=[&](const char* name,bool staging=false){
        TextureDesc d;
        d.Name=name;d.Type=RESOURCE_DIM_TEX_2D;d.Format=TEX_FORMAT_RGBA32_FLOAT;
        d.Width=w;d.Height=h;d.MipLevels=1;
        if(staging){d.Usage=USAGE_STAGING;d.CPUAccessFlags=CPU_ACCESS_READ;}
        else d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS|BIND_RENDER_TARGET;
        Ptr<ITexture> t;dev->CreateTexture(d,staging?nullptr:&initial,&t);CHECK(t);return t;
    };
    auto bg=texture("background");
    auto output=texture("blur"),mid=texture("tail");
    auto stage=texture("readback",true);
    // 3D LUT tables. The exact stored values are written out for the CPU audit.
    const int cells=kLutSize*kLutSize*kLutSize;
    std::vector<float> table32(cells*4);
    std::vector<Uint16> table16(cells*4);
    std::vector<Uint8> table8(cells*4);
    for(int b=0;b<kLutSize;b++)for(int g=0;g<kLutSize;g++)for(int r=0;r<kLutSize;r++){
        int i=((b*kLutSize+g)*kLutSize+r)*4;
        for(int ch=0;ch<3;ch++){
            float v=float(lutValue(r,g,b,ch));
            table32[i+ch]=v;
            table16[i+ch]=toHalf(v);
            table8[i+ch]=Uint8(std::lround(double(v)*255.0));
        }
        table32[i+3]=table16[i+3]=1.f;
        table8[i+3]=255;
    }
    auto texture3D=[&](const char* name,TEXTURE_FORMAT format,const void* data,Uint32 perPixel){
        TextureDesc d;
        d.Name=name;d.Type=RESOURCE_DIM_TEX_3D;d.Format=format;
        d.Width=kLutSize;d.Height=kLutSize;d.Depth=kLutSize;d.MipLevels=1;
        d.BindFlags=BIND_SHADER_RESOURCE;
        TextureSubResData s{data,Uint64(kLutSize)*perPixel,Uint64(kLutSize)*kLutSize*perPixel};
        TextureData init3{&s,1};
        Ptr<ITexture> t;dev->CreateTexture(d,&init3,&t);CHECK(t);return t;
    };
    // Controlled tables for the P5b design: the same lut shader with a table
    // whose exact answer is known. The kind is argv[6] so no mode is added;
    // dumps carry the table name.
    //   par0..par7  parity impulse: 1 on texels whose (x mod 2, y mod 2, z mod 2)
    //               matches the corner index (x + 2y + 4z). Every sample then
    //               outputs the weight of the corner of its own cell that has
    //               that parity, so all 8 weights are exercised densely.
    //   linear      T(x,y,z) = (x,y,z) (exact trilinear is the clipped input)
    //   constant    T = 0.25
    //   axisx/y/z   T = h(u) with u along one axis and h = smoothstep
    const char* tableName="film";
    int tableKind=-1;
    if(argc>=7){
        const char* q=argv[6];
        tableName=q;
        if(std::strcmp(q,"linear")==0)tableKind=8;
        else if(std::strcmp(q,"constant")==0)tableKind=9;
        else if(std::strcmp(q,"axisx")==0)tableKind=10;
        else if(std::strcmp(q,"axisy")==0)tableKind=11;
        else if(std::strcmp(q,"axisz")==0)tableKind=12;
        else{
            CHECK(std::strncmp(q,"par",3)==0 && q[3]>='0' && q[3]<='7' && q[4]=='\0');
            tableKind=q[3]-'0';
        }
    }
    Ptr<ITexture> lut[4];
    lut[1]=texture3D("lut16",TEX_FORMAT_RGBA16_FLOAT,table16.data(),8);
    lut[2]=texture3D("lut8",TEX_FORMAT_RGBA8_UNORM,table8.data(),4);
    lut[3]=texture3D("lut32",TEX_FORMAT_RGBA32_FLOAT,table32.data(),16);
    std::vector<Uint16> controlled;
    if(tableKind>=0){
        controlled.resize(cells*4);
        for(int b=0;b<kLutSize;b++)for(int g=0;g<kLutSize;g++)for(int r=0;r<kLutSize;r++){
            int i=((b*kLutSize+g)*kLutSize+r)*4;
            double v[3];
            if(tableKind<8){
                int ci=tableKind&1,cj=(tableKind>>1)&1,ck=(tableKind>>2)&1;
                double on=((r&1)==ci && (g&1)==cj && (b&1)==ck)?1.0:0.0;
                v[0]=v[1]=v[2]=on;
            }
            else if(tableKind==8){
                v[0]=double(r)/double(kLutSize-1);
                v[1]=double(g)/double(kLutSize-1);
                v[2]=double(b)/double(kLutSize-1);
            }
            else if(tableKind==9){v[0]=v[1]=v[2]=0.25;}
            else{
                int axis=tableKind-10;
                double u=(axis==0?double(r):axis==1?double(g):double(b))/double(kLutSize-1);
                v[0]=v[1]=v[2]=u*u*(3-2*u);
            }
            for(int ch=0;ch<3;ch++)controlled[i+ch]=toHalf(float(v[ch]));
            controlled[i+3]=toHalf(1.f);
        }
        lut[1]=texture3D(tableName,TEX_FORMAT_RGBA16_FLOAT,controlled.data(),8);
    }
    Ptr<ISampler> lutSampler;
    dev->CreateSampler(SamplerDesc{FILTER_TYPE_LINEAR,FILTER_TYPE_LINEAR,FILTER_TYPE_LINEAR},
                       &lutSampler);
    CHECK(lutSampler);
    BufferDesc pd;
    pd.Name="IAE constants";pd.Size=16;pd.BindFlags=BIND_UNIFORM_BUFFER;
    Ptr<IBuffer> params;
    dev->CreateBuffer(pd,nullptr,&params);CHECK(params);
    Uint32 cb[4]={w,h,0,0};
    ctx->UpdateBuffer(params,0,sizeof(cb),cb,transition);
    // Passes: 0 is the blur, 1..kModes are the tails.
    struct Pass {const char* entry;const char* file;};
    Pass passes[1+kModes];
    passes[0]={"TileCS","full"};
    for(int m=0;m<kModes;m++)passes[1+m]={kTails[m].entry,kTails[m].file};
    constexpr int count=1+kModes;
    Ptr<IPipelineState> pipe[count];
    Ptr<IShaderResourceBinding> srb[count];
    for(int i=0;i<count;i++){
        char name[64];
        std::snprintf(name,sizeof(name),"%s.dxil",passes[i].file);
        FILE* fp=nullptr;CHECK(!fopen_s(&fp,name,"rb") && fp);
        std::fseek(fp,0,SEEK_END);
        long n=std::ftell(fp);
        std::fseek(fp,0,SEEK_SET);
        CHECK(n>0);
        std::vector<unsigned char> code(size_t(n),0);
        CHECK(std::fread(code.data(),1,code.size(),fp)==code.size());
        std::fclose(fp);
        ShaderCreateInfo info;
        info.Desc.Name=passes[i].entry;info.Desc.ShaderType=SHADER_TYPE_COMPUTE;
        info.ByteCode=code.data();info.ByteCodeSize=code.size();info.EntryPoint=passes[i].entry;
        Ptr<IShader> shader;dev->CreateShader(info,&shader);CHECK(shader);
        ComputePipelineStateCreateInfo ps;
        ps.PSODesc.Name=passes[i].entry;ps.pCS=shader;
        ps.PSODesc.ResourceLayout.DefaultVariableType=SHADER_RESOURCE_VARIABLE_TYPE_MUTABLE;
        dev->CreateComputePipelineState(ps,&pipe[i]);
        if(!pipe[i])std::printf("pipeline %d (%s) failed\n",i,passes[i].entry);
        CHECK(pipe[i]);
    }
    for(int i=0;i<count;++i){
        pipe[i]->CreateShaderResourceBinding(&srb[i],true);CHECK(srb[i]);
        auto bind=[&](const char* name,IDeviceObject* obj){
            auto* v=srb[i]->GetVariableByName(SHADER_TYPE_COMPUTE,name);
            if(!v){std::fprintf(stderr,"pass %d (%s) has no variable %s\n",i,passes[i].file,name);std::exit(3);}
            v->Set(obj);
        };
        bind("Params",params);
        bind("Background",(i==0?bg:output)->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        bind("Output",(i==0?output:mid)->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
        if(i>0){
            const Tail& t=kTails[i-1];
            if(t.lut)bind("Lut",lut[t.lut]->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
            if(t.sampler)bind("LutSampler",lutSampler);
        }
    }
    Ptr<IQuery> queries[2];
    for(auto& q:queries){
        QueryDesc desc;desc.Name="Local timestamp";desc.Type=QUERY_TYPE_TIMESTAMP;
        dev->CreateQuery(desc,&q);CHECK(q);
    }
    auto dispatch=[&](int i){
        ctx->SetPipelineState(pipe[i]);
        ctx->CommitShaderResources(srb[i],transition);
        ctx->DispatchCompute(DispatchComputeAttribs{(w+15)/16,(h+15)/16,1});
    };
    double cpu[kModes]{};
    auto draw=[&](int mode){
        ctx->EndQuery(queries[0]);
        auto start=std::chrono::steady_clock::now();
        dispatch(0);
        dispatch(1+mode);
        cpu[mode]=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-start).count();
        ctx->EndQuery(queries[1]);
        ctx->WaitForIdle();
        QueryDataTimestamp a,b;
        CHECK(queries[0]->GetData(&a,sizeof(a)) && queries[1]->GetData(&b,sizeof(b)));
        CHECK(a.Frequency && b.Frequency==a.Frequency && b.Counter>=a.Counter);
        return 1000.*double(b.Counter-a.Counter)/a.Frequency;
    };
    auto read=[&](ITexture* surface,const char* file){
        ctx->CopyTexture(CopyTextureAttribs{surface,transition,stage,transition});
        ctx->WaitForIdle();
        MappedTextureSubresource map;
        ctx->MapTextureSubresource(stage,0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,map);
        CHECK(map.pData);
        FILE* f=nullptr;CHECK(!fopen_s(&f,file,"wb"));
        for(Uint32 y=0;y<h;y++){
            auto row=static_cast<const char*>(map.pData)+map.Stride*y;
            CHECK(std::fwrite(row,16,w,f)==w);
        }
        CHECK(!std::fclose(f));
        ctx->UnmapTextureSubresource(stage,0,0);
    };
    // Dump the tables exactly as the GPU sees them (half as raw bits).
    {
        auto dump=[&](const char* name,const void* data,size_t bytes){
            FILE* f=nullptr;CHECK(!fopen_s(&f,name,"wb"));
            CHECK(std::fwrite(data,1,bytes,f)==bytes);
            CHECK(!std::fclose(f));
        };
        dump("table32.bin",table32.data(),table32.size()*4);
        dump("table16.bin",table16.data(),table16.size()*2);
        dump("table8.bin",table8.data(),table8.size());
        if(tableKind>=0){
            char name[64];
            std::snprintf(name,sizeof(name),"ctl_%s_table16.bin",tableName);
            dump(name,controlled.data(),controlled.size()*2);
        }
    }
    // One dump per tail mode. The audit needs the grade output as its input.
    // Dumps dominate the disk footprint, so the caller can turn them off (8K).
    const bool dump=argc<6 || std::strcmp(argv[5],"dump")==0;
    if(dump){
        // A controlled table only needs the hardware LUT mode (4) and the grade
        // value that feeds it (mode 1). The grade output is always written so a
        // run with modes "4" still gives grade.bin as the LUT input.
        int modes[kModes];int n=0;
        for(int m=0;m<kModes;m++)
            if(tableKind>=0 ? (m==1 || (m==4 && modeOn[4])) : modeOn[m])modes[n++]=m;
        for(int mi=0;mi<n;mi++){
            int m=modes[mi];
            dispatch(0);
            dispatch(1+m);
            ctx->WaitForIdle();
            char name[64];
            if(tableKind>=0 && m==4)
                std::snprintf(name,sizeof(name),"ctl_%s.bin",tableName);
            else
                std::snprintf(name,sizeof(name),"%s.bin",kTails[m].dump);
            read(mid,name);
            std::printf("dumped %s\n",name);
            std::fflush(stdout);
        }
    }
    for(int repeat=0;repeat<2 && frames;repeat++){
        for(Uint32 t=0;t<frames+10;t++){
            double ms[kModes]{};
            int order[kModes];int n=0;
            for(int j=0;j<kModes;j++)if(modeOn[j])order[n++]=j;
            for(int j=0;j<n;j++){
                int k=order[(j+t+repeat)%n];
                ms[k]=draw(k);
            }
            if(t>=10){
                std::printf("frame %d %u",repeat,t-10);
                for(int j=0;j<kModes;j++)std::printf(" %.9f",ms[j]);
                for(int j=0;j<kModes;j++)std::printf(" %.3f",cpu[j]);
                std::printf("\n");
            }
            ctx->FinishFrame();
        }
    }
    std::free(pixels);
    return 0;
}
