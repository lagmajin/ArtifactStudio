// Phase174: dirty-region update driven by an editor supplied rectangle list.
//
// Paths measured (same pipeline as phase169_173):
//   0 full    : recompute every tile
//   1 detect  : GPU compares the whole frame, then expands the changed tiles
//   2 flags   : the changed tile flags are already resident on the GPU
//   3 rect    : an editor supplied rectangle list is expanded to tiles on the GPU
#include <chrono>
#include <algorithm>
#include <vector>
#include <d3d12.h>
#include <Graphics/GraphicsEngineD3D12/interface/RenderDeviceD3D12.h>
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
static constexpr Uint32 kMaxRects=64;
static constexpr int kRadius=12;      // blur+glow+unsharp dependency radius in pixels
int main(int argc,char** argv){
    CHECK(argc>=5 && argc<=7);
    const bool raw=argc==7 && std::strcmp(argv[6],"photo")==0;
    const bool compact=argc==7 && !raw;
    CHECK(!compact || std::strcmp(argv[6],"compact")==0);
    CHECK(!raw || (std::strcmp(argv[4],"0")==0 && std::strcmp(argv[5],"0,8,9")==0));
    int fixture=std::atoi(argv[4]);CHECK(fixture>=0 && fixture<=14);
    // Optional mode list: "0,1,2,3,4,5". The indirect paths (modes 1 to 4) need the
    // tile count to fit into the 65535 group limit of a one dimensional indirect
    // dispatch, so 8K runs the full update and the predicate path only.
    bool modeOn[11]={true,true,true,true,true,true,false,false,false,false,false};
    int modeCount=11;
    if(argc>=6){
        modeCount=0;
        for(int k=0;k<11;k++)modeOn[k]=false;
        const char* p=argv[5];
        while(*p){
            int m=*p-'0';
            CHECK(m>=0&&m<11);
            modeOn[m]=true;modeCount++;
            if(*(p+1)==',')p+=2;else break;
        }
    }
    Uint32 w=std::atoi(argv[1]),h=std::atoi(argv[2]),frames=std::atoi(argv[3]);
    CHECK(w>=32 && w<=7680 && h>=32 && h<=4320 && frames<=1000);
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
    if(raw){
        FILE* input=nullptr;
        CHECK(!fopen_s(&input,"input.bin","rb") && input);
        CHECK(std::fread(pixels,1,bytes,input)==bytes);
        CHECK(std::fgetc(input)==EOF && !std::ferror(input));
        CHECK(!std::fclose(input));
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
    // The editor reports changed regions. A single filled rectangle is reported as one
    // rect, scattered edits are reported per 8x8 block of the frame.
    Uint32 rectData[kMaxRects*4+4]{};
    Uint32 rectCount=0;
    Uint32 changed=0;
    {
        int blockX[64],blockY[64],blockX1[64],blockY1[64];
        for(int i=0;i<64;i++){blockX[i]=blockY[i]=1<<30;blockX1[i]=blockY1[i]=-1;}
        int gx0=1<<30,gy0=1<<30,gx1=-1,gy1=-1;
        for(Uint32 y=0;y<h;y++)for(Uint32 x=0;x<w;x++){
            Uint32 pct=20+fixture*5;
            bool edit=fixture>=8 ? (x<w*pct/100 && y<h*pct/100) :
                fixture<=4 ? (x<w*fixture/4 && y<h*fixture/4) :
                fixture==5 ? (x%4==0 && y%4==0) :
                fixture==6 ? (x%16==0 && y%16==0) :
                ((x==w-1 && y==h-1)||(x==15&&y==16));
            if(!edit)continue;
            auto* p=pixels+4*(x+y*w);
            p[0]=p[0]>1?.125f:8.f;
            p[3]=1.f;
            changed++;
            if(int(x)<gx0)gx0=int(x);
            if(int(y)<gy0)gy0=int(y);
            if(int(x)>gx1)gx1=int(x);
            if(int(y)>gy1)gy1=int(y);
            int b=std::min(7,int(y*8/h))*8+std::min(7,int(x*8/w));
            if(int(x)<blockX[b])blockX[b]=int(x);
            if(int(y)<blockY[b])blockY[b]=int(y);
            if(int(x)>blockX1[b])blockX1[b]=int(x);
            if(int(y)>blockY1[b])blockY1[b]=int(y);
        }
        if(!changed)rectCount=0;
        else if(fixture<=4||fixture>=8){
            rectCount=1;
            rectData[4]=Uint32(gx0);rectData[5]=Uint32(gy0);
            rectData[6]=Uint32(gx1);rectData[7]=Uint32(gy1);
        }else{
            for(int b=0;b<64&&rectCount<kMaxRects;b++){
                if(blockX1[b]<0)continue;
                rectData[4+rectCount*4]=Uint32(blockX[b]);
                rectData[5+rectCount*4]=Uint32(blockY[b]);
                rectData[6+rectCount*4]=Uint32(blockX1[b]);
                rectData[7+rectCount*4]=Uint32(blockY1[b]);
                rectCount++;
            }
        }
    }
    rectData[0]=rectCount;
    std::printf("changed %u rects %u\n",changed,rectCount);
    auto next=texture("B",false,&initial);
    auto mid=texture("result"),output=texture("blur"),graded=texture("graded"),graded2=texture("graded2");
    auto stage=texture("readback",true);
    // The curve table: 256 or 512 wide, 3 tall, one row per colour channel. The value is
    // (i/(width-1))^gamma with a different gamma per channel, so the three channels
    // differ and the result cannot be reproduced by a single arithmetic scale.
    Ptr<ITexture> curve;
    {
        TextureDesc cd;
        cd.Name="curve";cd.Type=RESOURCE_DIM_TEX_2D;cd.Format=TEX_FORMAT_RGBA32_FLOAT;
        if(compact)cd.Format=TEX_FORMAT_R16_UNORM;
        cd.Width=compact?512:256;cd.Height=3;cd.MipLevels=1;
        cd.BindFlags=BIND_SHADER_RESOURCE;
        float table[256*3*4];
        Uint16 packed[512*3];
        const double gamma[3]={0.85,1.0,1.15};
        for(int ch=0;ch<3;ch++)for(int i=0;i<int(cd.Width);i++){
            double v=std::pow(double(i)/(cd.Width-1),gamma[ch]);
            if(compact){packed[ch*512+i]=Uint16(std::lround(v*65535.0));continue;}
            table[(ch*256+i)*4+0]=float(v);
            table[(ch*256+i)*4+1]=float(v);
            table[(ch*256+i)*4+2]=float(v);
            table[(ch*256+i)*4+3]=1.f;
        }
        TextureSubResData csub{compact?static_cast<void*>(packed):static_cast<void*>(table),compact?Uint64(1024):Uint64(4096)};
        TextureData cdata{&csub,1};
        dev->CreateTexture(cd,&cdata,&curve);CHECK(curve);
    }
    struct Pass {const char* entry;const char* file;ITexture* input;ITexture* result;};
    Pass passes[]={
        {"TileCS","full",bg,output},{"TileCS","full",next,output},
        {"PairCS","skip",output,mid},{"Detect","detect",next,nullptr},
        {"Expand","expand",nullptr,nullptr},{"TileCS","partial",bg,output},
        {"TileCS","partial",next,output},{"PairCS","lit",output,mid},
        {"RectExpand","rect",nullptr,nullptr},
        {"RectExpand","rectflag",nullptr,nullptr},
        {"TileCS","flagpartial",bg,output},{"TileCS","flagpartial",next,output},
        {"PairCS","flaglit",output,mid},
        {"PairCS","lut",output,mid},
        {"CurveCS","curve",mid,graded},
        {"PairCS","alu",output,mid},
        {"GradeCS","alugrade",mid,graded2}
    };
    constexpr int count=sizeof(passes)/sizeof(Pass);
    Uint32 tiles=((w+15)/16)*((h+15)/16);
    bool needsIndirect=false;
    for(int i=1;i<=3;i++)if(modeOn[i])needsIndirect=true;
    CHECK(!needsIndirect||tiles<=65535);
    Ptr<IBuffer> args,list,seed,flags,rects,tileFlags;
    BufferDesc d;
    d.Name="tile list";d.Size=4*tiles;d.Mode=BUFFER_MODE_STRUCTURED;d.ElementByteStride=4;
    d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;
    dev->CreateBuffer(d,nullptr,&list);CHECK(list);
    d.Name="flags";dev->CreateBuffer(d,nullptr,&flags);CHECK(flags);
    d.Name="tile flags";d.Size=4*tiles;d.Mode=BUFFER_MODE_STRUCTURED;d.ElementByteStride=4;
    d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;
    {
        BufferDesc fd=d;
        std::vector<Uint32> zeros(tiles,0);
        BufferData fdata{zeros.data(),zeros.size()*4};
        dev->CreateBuffer(fd,&fdata,&tileFlags);CHECK(tileFlags);
    }
    d.Name="rect list";d.Size=sizeof(rectData);d.Mode=BUFFER_MODE_STRUCTURED;d.ElementByteStride=16;
    d.BindFlags=BIND_SHADER_RESOURCE;
    dev->CreateBuffer(d,nullptr,&rects);CHECK(rects);
    d.Name="dispatch counts";d.Size=12;d.Mode=BUFFER_MODE_RAW;
    d.BindFlags=BIND_UNORDERED_ACCESS|BIND_INDIRECT_DRAW_ARGS;
    dev->CreateBuffer(d,nullptr,&args);CHECK(args);
    BufferDesc init;
    init.Name="constant reset";init.Size=12;
    Uint32 zero[]={0,1,1};
    BufferData data{zero,sizeof(zero)};
    dev->CreateBuffer(init,&data,&seed);CHECK(seed);
    Ptr<IPipelineState> pipe[count];
    Ptr<IShaderResourceBinding> srb[count];
    for(int i=0;i<count;i++){
        char name[64];
        std::snprintf(name,sizeof(name),"%s.dxil",passes[i].file);
        FILE* fp=nullptr;CHECK(!fopen_s(&fp,name,"rb") && fp);
        static unsigned char code[262144];
        auto n=std::fread(code,1,sizeof(code),fp);std::fclose(fp);CHECK(n && n<sizeof(code));
        ShaderCreateInfo info;
        info.Desc.Name=passes[i].entry;info.Desc.ShaderType=SHADER_TYPE_COMPUTE;
        info.ByteCode=code;info.ByteCodeSize=n;info.EntryPoint=passes[i].entry;
        Ptr<IShader> shader;dev->CreateShader(info,&shader);CHECK(shader);
        ComputePipelineStateCreateInfo ps;
        ps.PSODesc.Name=passes[i].entry;ps.pCS=shader;
        ps.PSODesc.ResourceLayout.DefaultVariableType=SHADER_RESOURCE_VARIABLE_TYPE_MUTABLE;
        dev->CreateComputePipelineState(ps,&pipe[i]);
        if(!pipe[i])std::printf("pipeline %d (%s) failed\n",i,passes[i].entry);
        CHECK(pipe[i]);
    }
    Uint32 cb[]={w,h,0,0};
    ctx->UpdateBuffer(params,0,sizeof(cb),cb,transition);
    ctx->UpdateBuffer(rects,0,sizeof(rectData),rectData,transition);
    for(int i=0;i<count;++i){
        pipe[i]->CreateShaderResourceBinding(&srb[i],true);CHECK(srb[i]);
        auto bind=[&](const char* name,IDeviceObject* obj){
            auto* v=srb[i]->GetVariableByName(SHADER_TYPE_COMPUTE,name);
            if(!v){std::fprintf(stderr,"pass %d (%s) has no variable %s\n",i,passes[i].file,name);std::exit(3);}
            v->Set(obj);
        };
        bind("Params",params);
        if(passes[i].input)bind("Background",passes[i].input->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        if(i==3){
            bind("Previous",bg->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
            bind("FlagsOut",flags->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
        }
        if(i==4){
            bind("Flags",flags->GetDefaultView(BUFFER_VIEW_SHADER_RESOURCE));
            bind("Args",args->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
        }
        if(i==8||i==9)bind("Rects",rects->GetDefaultView(BUFFER_VIEW_SHADER_RESOURCE));
        if(i==8)bind("Args",args->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
        if(i==9)bind("Flags",tileFlags->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
        if(i>=10&&i<=12)bind("Flags",tileFlags->GetDefaultView(BUFFER_VIEW_SHADER_RESOURCE));
        if(i==13||i==14)bind("Curve",curve->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        if(i>=4&&i<=8)bind("Indices",list->GetDefaultView((i==4||i==8)?BUFFER_VIEW_UNORDERED_ACCESS:BUFFER_VIEW_SHADER_RESOURCE));
        if(passes[i].result)bind("Output",passes[i].result->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
    }
    // Conservative coverage of the reported rectangles, computed on the CPU.
    Uint32 affected=0;
    {
        Uint32 gridX=(w+15)/16,gridY=(h+15)/16;
        for(Uint32 ty=0;ty<gridY;ty++)for(Uint32 tx=0;tx<gridX;tx++){
            int t0x=int(tx*16),t0y=int(ty*16);
            int t1x=int(std::min(w-1,tx*16+15)),t1y=int(std::min(h-1,ty*16+15));
            for(Uint32 r=0;r<rectCount;r++){
                int dx0=int(rectData[4+r*4])-kRadius,dy0=int(rectData[5+r*4])-kRadius;
                int dx1=int(rectData[6+r*4])+kRadius,dy1=int(rectData[7+r*4])+kRadius;
                if(t1x>=dx0&&t0x<=dx1&&t1y>=dy0&&t0y<=dy1){affected++;break;}
            }
        }
    }
    // Analytic coverage: per tile row, merge the dilated x intervals of the rects
    // that meet the row, then count the tiles those intervals touch.
    Uint32 analyticAffected=0;
    auto coverageByIntervals=[&](){
        Uint32 count=0;
        int lo[64],hi[64];
        for(Uint32 ty=0;ty<(h+15)/16;ty++){
            int y0=int(ty*16),y1=int(std::min(h-1,ty*16+15));
            int n=0;
            for(Uint32 r=0;r<rectCount;r++){
                int dy0=int(rectData[5+r*4])-kRadius,dy1=int(rectData[7+r*4])+kRadius;
                if(y1<dy0||y0>dy1)continue;
                int a=std::max(0,int(rectData[4+r*4])-kRadius);
                int b=std::min(int(w)-1,int(rectData[6+r*4])+kRadius);
                if(b<a)continue;
                lo[n]=a;hi[n]=b;n++;
            }
            for(int i=1;i<n;i++){
                int kl=lo[i],kh=hi[i],j=i-1;
                while(j>=0&&lo[j]>kl){lo[j+1]=lo[j];hi[j+1]=hi[j];j--;}
                lo[j+1]=kl;hi[j+1]=kh;
            }
            int curA=-1,curB=-1;
            for(int i=0;i<n;i++){
                if(curA<0){curA=lo[i];curB=hi[i];continue;}
                if(lo[i]<=curB+1){if(hi[i]>curB)curB=hi[i];}
                else{count+=Uint32(curB/16-curA/16+1);curA=lo[i];curB=hi[i];}
            }
            if(curA>=0)count+=Uint32(curB/16-curA/16+1);
        }
        return count;
    };
    auto t0=std::chrono::steady_clock::now();
    Uint32 analytic=coverageByIntervals();
    double analyticUs=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-t0).count();
    t0=std::chrono::steady_clock::now();
    {
        Uint32 again=0;
        for(Uint32 ty=0;ty<(h+15)/16;ty++)for(Uint32 tx=0;tx<(w+15)/16;tx++){
            int t0x=int(tx*16),t0y=int(ty*16);
            int t1x=int(std::min(w-1,tx*16+15)),t1y=int(std::min(h-1,ty*16+15));
            for(Uint32 r=0;r<rectCount;r++){
                int dx0=int(rectData[4+r*4])-kRadius,dy0=int(rectData[5+r*4])-kRadius;
                int dx1=int(rectData[6+r*4])+kRadius,dy1=int(rectData[7+r*4])+kRadius;
                if(t1x>=dx0&&t0x<=dx1&&t1y>=dy0&&t0y<=dy1){again++;break;}
            }
        }
        std::printf("coverage %.6f analytic %.6f enumer %.6f us %.2f %.2f\n",
            double(affected)/double(tiles),double(analytic)/double(tiles),
            double(again)/double(tiles),analyticUs,
            std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-t0).count());
        CHECK(analytic==again);
        CHECK(analytic==affected);
    }
    const double coverage=double(analytic)/double(tiles);
    // The threshold comes from the rule in RULE_SELECTION.md: the 4K measurement is 0.80.
    const double kThreshold=0.80;
    Ptr<IQuery> queries[2];
    for(auto& q:queries){
        QueryDesc desc;desc.Name="Local timestamp";desc.Type=QUERY_TYPE_TIMESTAMP;
        dev->CreateQuery(desc,&q);CHECK(q);
    }
    auto dispatch=[&](int i){
        Uint32 x=i==4?256:(i==8?64:16),y=x;
        ctx->SetPipelineState(pipe[i]);
        ctx->CommitShaderResources(srb[i],transition);
        if(i==5||i==6||i==7)ctx->DispatchComputeIndirect(DispatchComputeIndirectAttribs{args,transition,0});
        else if(i==8)ctx->DispatchCompute(DispatchComputeAttribs{(tiles+63)/64,1,1});
        else if(i==9)ctx->DispatchCompute(DispatchComputeAttribs{(tiles+63)/64,1,1});
        else if(i==10||i==11)ctx->DispatchCompute(DispatchComputeAttribs{(w+15)/16,(h+15)/16,1});
        else ctx->DispatchCompute(DispatchComputeAttribs{(w+x-1)/x,(h+y-1)/y,1});
    };
    double cpu[12]{};
    Uint32 frameCounter=0;
    int lastMode=-1;
    auto draw=[&](int i,int target){
        lastMode=i;
        ctx->EndQuery(queries[0]);
        auto start=std::chrono::steady_clock::now();
        if(i==4){
            // Choose between a full update and the rectangle driven partial update.
            Uint32 count=coverageByIntervals();
            if(double(count)/double(tiles)>=kThreshold){dispatch(target);dispatch(2);}
            else if(tiles<=65535){
                ctx->CopyBuffer(seed,0,transition,args,0,12,transition);
                dispatch(8);
                dispatch(5+target);
                dispatch(7);
            }
            else{
                Uint32 cb3[4]={w,h,0,0};
                cb3[2]=++frameCounter;
                ctx->UpdateBuffer(params,0,16,cb3,transition);
                dispatch(9);
                dispatch(10+target);
                dispatch(12);
            }
        }
        else if(i==5){
            // Predicate path: the whole tile grid is dispatched and each thread tests
            // the per tile flag. This lifts the 65535 group limit of the indirect path.
            Uint32 cb2[4]={w,h,0,0};
            cb2[2]=++frameCounter;
            ctx->UpdateBuffer(params,0,16,cb2,transition);
            dispatch(9);
            dispatch(10+target);
            dispatch(12);
        }
        else if(i==0){dispatch(target);dispatch(2);}
        else if(i==6){
            // The curve lookup is folded into the last stage: the same two dispatches
            // as the baseline, but the second one carries three texture lookups.
            dispatch(target);dispatch(13);
        }
        else if(i==7){
            // The curve lookup is an extra stage of its own.
            dispatch(target);dispatch(2);dispatch(14);
        }
        else if(i==8){
            // The control: the arithmetic grade folded into the last stage.
            dispatch(target);dispatch(15);
        }
        else if(i==9){
            // The control: the arithmetic grade as an extra stage of its own.
            dispatch(target);dispatch(2);dispatch(16);
        }
        else{
            if(i==1)dispatch(3);
            ctx->CopyBuffer(seed,0,transition,args,0,12,transition);
            if(i==3)dispatch(8);else dispatch(4);
            dispatch(5+target);
            dispatch(7);
        }
        cpu[i]=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-start).count();
        ctx->EndQuery(queries[1]);
        ctx->WaitForIdle();
        QueryDataTimestamp a,b;
        CHECK(queries[0]->GetData(&a,sizeof(a)) && queries[1]->GetData(&b,sizeof(b)));
        CHECK(a.Frequency && b.Frequency==a.Frequency && b.Counter>=a.Counter);
        return 1000.*double(b.Counter-a.Counter)/a.Frequency;
    };
    auto read=[&](ITexture* surface,const char* file,bool compare){
        ctx->CopyTexture(CopyTextureAttribs{surface,transition,stage,transition});
        ctx->WaitForIdle();
        MappedTextureSubresource map;
        ctx->MapTextureSubresource(stage,0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,map);
        CHECK(map.pData);
        FILE* f=nullptr;
        if(file)CHECK(!fopen_s(&f,file,"wb"));
        for(Uint32 y=0;y<h;y++){
            auto row=static_cast<const char*>(map.pData)+map.Stride*y;
            if(f)CHECK(std::fwrite(row,16,w,f)==w);
            if(compare){
                if(!std::memcmp(pixels+4*w*y,row,16*w))continue;
                Uint32 diff=0;int shown=0;
                for(Uint32 x=0;x<w;x++){
                    if(std::memcmp(pixels+4*(x+y*w),row+16*x,16)){
                        if(shown<20){
                            auto* a=pixels+4*(x+y*w);auto* b=reinterpret_cast<const float*>(row+16*x);
                            std::printf("diff %u %u got %g %g %g %g want %g %g %g %g\n",x,y,
                                b[0],b[1],b[2],b[3],a[0],a[1],a[2],a[3]);
                            shown++;
                        }
                        diff++;
                    }
                }
                if(diff)std::printf("mismatch mode %d count %u of %u\n",lastMode,diff,w*h);
                CHECK(!diff);
            }
            else std::memcpy(pixels+4*w*y,row,16*w);
        }
        if(f)CHECK(!std::fclose(f));
        ctx->UnmapTextureSubresource(stage,0,0);
    };
    // Compare both retained surfaces after each direction, starting from a full prior frame.
    for(int target : {1,0})for(int plane=0;plane<2;plane++){
        ITexture* surface=plane?mid.RawPtr():output.RawPtr();
        if(raw && (target || !plane))continue;
        draw(0,target);
        read(surface,plane?(target?"B.bin":"A.bin"):nullptr,false);
        for(int mode : {1,2,3,4,5}){
            if(!modeOn[mode])continue;
            draw(0,1-target);
            draw(mode,target);
            read(surface,nullptr,true);
        }
        // Compare only with A.bin, once per run, outside the timed loop.
        if(target != 0 || plane != 1)continue;
        if(!raw){
            draw(6,target);
            read(mid.RawPtr(),"curve_fused.bin",false);
            draw(0,target);
            draw(7,target);
            read(graded.RawPtr(),"curve_stage.bin",false);
        }
        draw(0,target);
        draw(8,target);
        read(mid.RawPtr(),"alu_fused.bin",false);
        draw(0,target);
        draw(9,target);
        read(graded2.RawPtr(),"alu_stage.bin",false);
    }
    int current=0;
    for(int repeat=0;repeat<2 && frames;repeat++){
        for(Uint32 t=0;t<frames+10;t++){
            double ms[11]{};
            int order[11];int n=0;
            for(int j=0;j<11;j++)if(modeOn[j])order[n++]=j;
            for(int j=0;j<n;j++){
                int k=order[(j+t+repeat)%n];
                current=1-current;
                ms[k]=draw(k,current);
            }
            if(t>=10)std::printf("frame %d %u %.9f %.9f %.9f %.9f %.9f %.9f %.9f %.9f %.9f %.9f %.9f %.3f %.3f %.3f %.3f %.3f %.3f %.3f %.3f %.3f %.3f %.3f\n",
                repeat,t-10,ms[0],ms[1],ms[2],ms[3],ms[4],ms[5],ms[6],ms[7],ms[8],ms[9],ms[10],cpu[0],cpu[1],cpu[2],cpu[3],cpu[4],cpu[5],cpu[6],cpu[7],cpu[8],cpu[9],cpu[10]);
            ctx->FinishFrame();
        }
    }
    std::free(pixels);
    return 0;
}
