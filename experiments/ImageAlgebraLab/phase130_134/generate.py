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
splice('auto bytes=', 'TextureData initial', '''auto bytes=size_t(w)*h*16;
    auto* pixels=static_cast<float*>(std::malloc(bytes));CHECK(pixels);
    FILE* input=nullptr;
    CHECK(!fopen_s(&input,"input.bin","rb"));
    CHECK(std::fread(pixels,1,bytes,input)==bytes);
    std::fclose(input);
    TextureSubResData sub{pixels,Uint64(w)*16};
    ''')
src=src.replace('TextureData* src=nullptr','TextureData* src=nullptr,Uint32 tw=0,Uint32 th=0').replace(
    'd.Width=w;d.Height=h;', 'd.Width=tw?tw:w;d.Height=th?th:h;').replace(
    'BIND_UNORDERED_ACCESS;', 'BIND_UNORDERED_ACCESS|BIND_RENDER_TARGET;')
splice('auto bg=', 'Ptr<ITexture> stage', '''auto bg=texture("original",false,&initial);
    auto output=texture("result"),low=texture("low",false,nullptr,lw,lh);
    SamplerDesc desc;
    desc.MinFilter=desc.MagFilter=desc.MipFilter=FILTER_TYPE_LINEAR;
    desc.AddressU=desc.AddressV=desc.AddressW=TEXTURE_ADDRESS_CLAMP;
    Ptr<ISampler> sampler;dev->CreateSampler(desc,&sampler);CHECK(sampler);
    ''')
splice('const char* entries', 'FILE* fp=', '''const char* entries[]={"main","main","main","main","main","main"};
    for(int i=0;i<6;i++){
        char name[64];std::snprintf(name,sizeof(name),"%d.dxil",i);
        ''')
src=src.replace('w,h,0,0','w,h,lw,lh').replace('i<5','i<6')
splice('bind("Params"', 'Ptr<IQuery>', '''bind("samplerLinearClamp",sampler);
        bind("Params",params);
        bind("src",(i<3?bg:low)->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        bind("dst",(i==1 || i==2?low:output)->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
        if(i>=4) bind("original",bg->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
    }
    ''')
splice('Uint32 x=i==4','ctx->SetPipelineState',"""bool smallPass=i==1 || i==2;
        Uint32 x=16,y=16,width=smallPass?lw:w,height=smallPass?lh:h;
        """)
src=src.replace('(w+x-1)/x,(h+y-1)/y','(width+x-1)/x,(height+y-1)/y')
splice('if(i==2)dispatch(1);','ctx->EndQuery(queries[1])',"""if(i==0)dispatch(0);
        else {
            dispatch(i==1?1:2);
            dispatch(i+2);
        }
        """)
src=src.replace('draw(k+2)','draw(k)').replace(
    'for(int i : {0,2,3,4}){','''for(int i=0;i<4;i++){
            float poison[]={-100,-100,-100,-100};
            ctx->ClearRenderTarget(output->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET),poison,transition);''')
splice('CHECK(map.pData);','ctx->Unmap', '''CHECK(map.pData);
            FILE* f=nullptr;
            const char* paths[]={"native.bin","color.bin","light.bin","linear.bin"};
            CHECK(!fopen_s(&f,paths[i],"wb"));
            for(Uint32 y=0;y<h;y++){
                auto row=static_cast<const char*>(map.pData)+map.Stride*y;
                CHECK(std::fwrite(row,16,w,f)==w);
            }
            CHECK(!std::fclose(f));
            ''')
src=src.replace('pipe[5]','pipe[6]').replace('srb[5]','srb[6]')
src=src.replace('ms[3]{}','ms[4]{}').replace('j<3','j<4').replace('repeat)%3','repeat)%4')
src=src.replace('%.9f\\n",repeat','%.9f %.9f\\n",repeat').replace('ms[2]);','ms[2],ms[3]);')
Path("probe.cpp").write_text('#include <Graphics/GraphicsEngine/interface/Sampler.h>\n'+src.replace('match %','saved %'),newline='\n')
