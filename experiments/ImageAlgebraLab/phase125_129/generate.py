"""Reuse the Lab timestamp harness. Fail if a splice boundary moves."""
from pathlib import Path

src = (Path(__file__).resolve().parents[1]/'phase93_98/probe.cpp').read_text()
def splice(start, end, replacement):
    global src
    i = src.index(start)
    src = src[:i] + replacement + src[src.index(end,i):]

splice('int effect=', 'Ptr<IRenderDevice>', '''Uint32 scale=std::atoi(argv[5]);
    CHECK((scale==50 || scale==90) && w%160==0 && h%120==0);
    Uint32 lw=w*scale/100,lh=h*scale/100;
    ''')
splice('auto bytes=', 'TextureData initial', '''auto bytes=size_t(lw)*lh*16;
    auto* pixels=static_cast<float*>(std::malloc(bytes));CHECK(pixels);
    FILE* input=nullptr;
    CHECK(!fopen_s(&input,"input.bin","rb"));
    CHECK(std::fread(pixels,1,bytes,input)==bytes);
    std::fclose(input);
    TextureSubResData sub{pixels,Uint64(lw)*16};
    ''')
src=src.replace('TextureData* src=nullptr','TextureData* src=nullptr,Uint32 tw=0,Uint32 th=0').replace(
    'd.Width=w;d.Height=h;', 'd.Width=tw?tw:w;d.Height=th?th:h;').replace(
    'BIND_UNORDERED_ACCESS;', 'BIND_UNORDERED_ACCESS|BIND_RENDER_TARGET;')
splice('auto bg=', 'Ptr<ITexture> stage', '''auto bg=texture("low",false,&initial,lw,lh);
    auto output=texture("result");
    TextureSubResData s{coef_scale,32},u{coef_usm,32};
    TextureData sd{&s,1},ud{&u,1};
    auto cs=texture("scale",false,&sd,2,64),cu=texture("usm",false,&ud,2,64);
    NISConfig cfg{};
    CHECK(NVScalerUpdateConfig(cfg,0.f,0,0,lw,lh,lw,lh,0,0,w,h,w,h));
    auto constants=buffer(sizeof(cfg));
    ctx->UpdateBuffer(constants,0,sizeof(cfg),&cfg,transition);
    SamplerDesc desc;
    desc.MinFilter=desc.MagFilter=desc.MipFilter=FILTER_TYPE_LINEAR;
    desc.AddressU=desc.AddressV=desc.AddressW=TEXTURE_ADDRESS_CLAMP;
    Ptr<ISampler> sampler;dev->CreateSampler(desc,&sampler);CHECK(sampler);
    ''')
splice('const char* entries', 'FILE* fp=', '''const char* entries[]={"main","main","main"};
    for(int i=0;i<3;i++){
        char name[64];std::snprintf(name,sizeof(name),"%d.dxil",i);
        ''')
src=src.replace('w,h,0,0','w,h,lw,lh').replace('i<5','i<3')
splice('bind("Params"', 'Ptr<IQuery>', '''bind("samplerLinearClamp",sampler);
        bind(i==2?"cb":"Params",i==2?constants:params);
        bind(i==2?"in_texture":"src",bg->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        bind(i==2?"out_texture":"dst",output->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
        if(i==2){
            bind("coef_scaler",cs->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
            bind("coef_usm",cu->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        }
    }
    ''')
src=src.replace('i==4?32:16,y=256/x','i==2?32:16,y=i==2?24:16').replace(
    'if(i==2)dispatch(1);','').replace('draw(k+2)','draw(k)').replace(
    'for(int i : {0,2,3,4}){','''for(int i=0;i<3;i++){
            float poison[]={-100,-100,-100,-100};
            ctx->ClearRenderTarget(output->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET),poison,transition);''')
splice('CHECK(map.pData);','ctx->Unmap', '''CHECK(map.pData);
            FILE* f=nullptr;
            const char* paths[]={"linear.bin","easu.bin","nis.bin"};
            CHECK(!fopen_s(&f,paths[i],"wb"));
            for(Uint32 y=0;y<h;y++){
                auto row=static_cast<const char*>(map.pData)+map.Stride*y;
                CHECK(std::fwrite(row,16,w,f)==w);
            }
            CHECK(!std::fclose(f));
            ''')
Path("probe.cpp").write_text('#include <cstdint>\n#include <algorithm>\n#include "NIS_Config.h"\n#include <Graphics/GraphicsEngine/interface/Sampler.h>\n'+src.replace('match %','saved %'),newline='\n')
