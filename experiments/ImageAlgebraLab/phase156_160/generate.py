from pathlib import Path

src=(Path(__file__).resolve().parents[1]/'phase153_155/probe.cpp').read_text()
def splice(start,end,text):
    global src
    i=src.index(start)
    src=src[:i]+text+src[src.index(end,i):]

src=src.replace('TextureData* src=nullptr','TextureData* src=nullptr,bool half=false').replace(
    'd.Format=TEX_FORMAT_RGBA32_FLOAT','d.Format=half?TEX_FORMAT_RGBA16_FLOAT:TEX_FORMAT_RGBA32_FLOAT')
splice('auto rows=', '        FILE* fp=', '''auto mid=texture("result"),output=texture("intermediate");
    auto compact=texture("half",false,nullptr,true);
    auto stage=texture("readback",true);
    struct Pass {const char* entry;const char* file;ITexture* input;ITexture* result;Uint32 x;};
    Pass passes[]={
        {"DirectCS","0-0",bg,mid,16},{"DirectCS","2-0",mid,output,16},{"DirectCS","1-0",output,mid,16},
        {"TileCS","0-3",bg,mid,16},{"TileCS","2-3",mid,output,16},{"TileCS","1-3",output,mid,16},
        {"PairCS","front16",bg,output,16},{"TileCS","0-3",bg,output,16},{"PairCS","back16",output,mid,16},
        {"PairCS","front24",bg,output,24},{"PairCS","back24",output,mid,24},
        {"TileCS","2-3",mid,compact,16},{"TileCS","1-3",compact,mid,16}
    };
    constexpr int count=sizeof(passes)/sizeof(Pass);
    Ptr<IPipelineState> pipe[count];
    Ptr<IShaderResourceBinding> srb[count];
    for(int i=0;i<count;i++){
        char name[64];
        std::snprintf(name,sizeof(name),"%s.dxil",passes[i].file);
''')
src=src.replace('(i==15?"FusedCS":entries[i%5])','passes[i].entry').replace('i<16;++i','i<count;++i')
splice('        int e=i==15','    Ptr<IQuery>', '''        bind("Background",passes[i].input->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        bind("Output",passes[i].result->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
    }
''')
splice('Uint32 x=i%5','ctx->SetPipelineState','Uint32 x=passes[i].x,y=16;\n        ')
splice('        if(i==4)dispatch','        ctx->EndQuery(queries[1])','''        constexpr int plan[][3]={{0,1,2},{3,4,5},{6,5,-1},{7,8,-1},{9,5,-1},{7,10,-1},{3,11,12}};
        for(int j:plan[i])if(j>=0)dispatch(j);
''')
src=src.replace('rows.RawPtr()','compact.RawPtr()').replace('i<5;i++','i<7;i++')
src=src.replace('        for(Uint32 y=0;y<h;y++){','''        FILE* halfFile=nullptr;
        if(i==6)CHECK(!fopen_s(&halfFile,"half.bin","wb"));
        for(Uint32 y=0;y<h;y++){''')
src=src.replace('else if(std::memcmp','else if(halfFile)CHECK(std::fwrite(row,16,w,halfFile)==w);\n            else if(std::memcmp')
src=src.replace('        ctx->Unmap','        if(halfFile)CHECK(!std::fclose(halfFile));\n        ctx->Unmap')
src=src.replace('ms[5]{}','ms[7]{}').replace('j<5;j++','j<7;j++').replace('repeat)%5','repeat)%7')
src=src.replace('%.9f\\n",repeat','%.9f %.9f %.9f\\n",repeat').replace('ms[4]);','ms[4],ms[5],ms[6]);')
src=src.replace('        draw(i);', '''        draw(i);
        if(w==257 && h==131 && (i==1 || i==6)){
            auto check=texture("diagnostic",true,nullptr,i==6);
            ctx->CopyTexture(CopyTextureAttribs{i==6?compact:output,transition,check,transition});
            ctx->WaitForIdle();
            MappedTextureSubresource m;
            ctx->MapTextureSubresource(check,0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,m);
            CHECK(m.pData);
            FILE* f=nullptr;
            CHECK(!fopen_s(&f,i==6?"g16.bin":"g32.bin","wb"));
            for(Uint32 y=0;y<h;y++){
                auto row=static_cast<const char*>(m.pData)+m.Stride*y;
                CHECK(std::fwrite(row,i==6?8:16,w,f)==w);
            }
            CHECK(!std::fclose(f));
            ctx->UnmapTextureSubresource(check,0,0);
        }''')
Path('probe.cpp').write_text(src,newline='\n')
