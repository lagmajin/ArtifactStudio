"""Reuse the Lab timestamp harness. Fail if a splice boundary moves."""
from pathlib import Path

src = (Path(__file__).resolve().parents[1]/'phase93_98/probe.cpp').read_text()
def splice(start, end, replacement):
    global src
    i = src.index(start)
    src = src[:i] + replacement + src[src.index(end,i):]

splice('int effect=', 'Ptr<IRenderDevice>', '''Uint32 taps=std::atoi(argv[5]);
    CHECK(taps==4 || taps==32);
    ''')
splice('auto bytes=', 'TextureData initial', '''auto bytes=size_t(w)*h*16;
    auto* pixels=static_cast<float*>(std::malloc(bytes));CHECK(pixels);
    FILE* input=nullptr;
    CHECK(!fopen_s(&input,"input.bin","rb"));
    CHECK(std::fread(pixels,1,bytes,input)==bytes);
    std::fclose(input);
    TextureSubResData sub{pixels,Uint64(w)*16};
    ''')
src=src.replace('BIND_UNORDERED_ACCESS;', 'BIND_UNORDERED_ACCESS|BIND_RENDER_TARGET;')
splice('auto bg=', 'Ptr<ITexture> stage', '''auto bg=texture("original",false,&initial);
    auto output=texture("result"),low=texture("light"),warm=texture("warm");
    SamplerDesc desc;
    desc.MinFilter=desc.MagFilter=desc.MipFilter=FILTER_TYPE_LINEAR;
    desc.AddressU=desc.AddressV=desc.AddressW=TEXTURE_ADDRESS_CLAMP;
    Ptr<ISampler> sampler;dev->CreateSampler(desc,&sampler);CHECK(sampler);
    ''')
splice('const char* entries', 'FILE* fp=', '''const char* entries[]={"main","main","main","main","main","main"};
    for(int i=0;i<6;i++){
        char name[64];std::snprintf(name,sizeof(name),"%u-%d.dxil",taps,i);
        ''')
src=src.replace('i<5','i<6')
splice('bind("Params"', 'Ptr<IQuery>', '''if(i!=3 && i!=4) bind("samplerLinearClamp",sampler);
        bind("Params",params);
        bind("src",bg->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        if(i==3 || i==4)bind("saved",low->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        if(i!=1 && i!=4)bind("dst",(i==2?low:output)->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
        if(i==1 || i==4 || i==5)bind("warm",warm->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
    }
    ''')
src=src.replace('x=i==4?32:16,y=256/x','x=16,y=16')
splice('if(i==2)dispatch(1);','ctx->EndQuery(queries[1])',"""if(i==0){dispatch(0);dispatch(1);}
        if(i==1){dispatch(2);dispatch(3);dispatch(4);}
        if(i==2)dispatch(5);
        """)
src=src.replace('draw(k+2)','draw(k)').replace(
    'for(int i : {0,2,3,4}){','''for(int i=0;i<3;i++){
            float poison[]={-100,-100,-100,-100};
            for(auto* surface : {output.RawPtr(),warm.RawPtr(),low.RawPtr()})
                ctx->ClearRenderTarget(surface->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET),poison,transition);''')
splice('ctx->CopyTexture(', 'ctx->WaitForIdle();',"""for(int j=0;j<2;j++){
            ctx->CopyTexture(CopyTextureAttribs{j?warm:output,transition,stage,transition});
            """)
splice('CHECK(map.pData);','ctx->Unmap', """CHECK(map.pData);
            FILE* f=nullptr;
            char path[32];std::snprintf(path,sizeof(path),"%d-%d.bin",i,j);
            CHECK(!fopen_s(&f,path,"wb"));
            for(Uint32 y=0;y<h;y++){
                auto row=static_cast<const char*>(map.pData)+map.Stride*y;
                CHECK(std::fwrite(row,16,w,f)==w);
            }
            CHECK(!std::fclose(f));
            """)
src=src.replace('std::printf("match', '} std::printf("match')
src=src.replace('pipe[5]','pipe[6]').replace('srb[5]','srb[6]')
Path("probe.cpp").write_text('#include <Graphics/GraphicsEngine/interface/Sampler.h>\n'+src.replace('match %','saved %'),newline='\n')
