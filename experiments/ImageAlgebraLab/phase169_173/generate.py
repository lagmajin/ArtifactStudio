from pathlib import Path
import runpy

lab=Path(__file__).resolve().parents[1]
runpy.run_path(str(lab/'phase166_168/generate.py'))
lit=Path('lit.hlsl')
lit.write_text(lit.read_text().replace('1*grid.x*grid.y+gid.x','gid.x'),newline='\n')
path=Path('probe.cpp')
s=path.read_text()
def splice(a,b,body):
    global s
    i=s.index(a)
    s=s[:i]+body+s[s.index(b,i):]
s=s.replace('fixture<=3','fixture<=10')
splice('        if(fixture==1','    TextureSubResData','    }\n')
splice('    auto mid=', '    constexpr int count=', '''    Uint32 changed=0;
    for(Uint32 y=0;y<h;y++)for(Uint32 x=0;x<w;x++){
        Uint32 pct=20+fixture*5;
        bool edit=fixture>=8 ? (x<w*pct/100 && y<h*pct/100) :
            fixture<=4 ? (x<w*fixture/4 && y<h*fixture/4) :
            fixture==5 ? (x%4==0 && y%4==0) :
            fixture==6 ? (x%16==0 && y%16==0) :
            ((x==w-1 && y==h-1)||(x==15 && y==16));
        if(edit){
            auto* p=pixels+4*(x+y*w);
            p[0]=p[0]>1?.125f:8.f;
            p[3]=1.f;
            changed++;
        }
    }
    std::printf("changed %u\\n",changed);
    auto next=texture("B",false,&initial);
    auto mid=texture("result"),output=texture("blur");
    auto stage=texture("readback",true);
    struct Pass {const char* entry;const char* file;ITexture* input;ITexture* result;};
    Pass passes[]={
        {"TileCS","full",bg,output},{"TileCS","full",next,output},
        {"PairCS","skip",output,mid},{"Detect","detect",next,nullptr},
        {"Expand","expand",nullptr,nullptr},{"TileCS","partial",bg,output},
        {"TileCS","partial",next,output},{"PairCS","lit",output,mid}
    };
''')
s=s.replace('args,list,seed','args,list,seed,flags').replace('8*tiles','4*tiles')
s=s.replace('    d.Name="dispatch counts";','    d.Name="flags";dev->CreateBuffer(d,nullptr,&flags);CHECK(flags);\n    d.Name="dispatch counts";')
s=s.replace('d.Size=24','d.Size=12').replace('init.Size=24','init.Size=12').replace('0,1,1,0,1,1','0,1,1')
splice('        bind("Background"', '    Ptr<IQuery>', '''        if(passes[i].input)bind("Background",passes[i].input->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        if(i==3){
            bind("Previous",bg->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
            bind("FlagsOut",flags->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
        }
        if(i==4){
            bind("Flags",flags->GetDefaultView(BUFFER_VIEW_SHADER_RESOURCE));
            bind("Args",args->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
        }
        if(i>=4)bind("Indices",list->GetDefaultView(i==4?BUFFER_VIEW_UNORDERED_ACCESS:BUFFER_VIEW_SHADER_RESOURCE));
        if(passes[i].result)bind("Output",passes[i].result->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
    }
''')
s=s.replace('Uint32 x=passes[i].x,y=16;', 'Uint32 x=i==4?256:16,y=x;').replace('if(i>=7)ctx','if(i>=5)ctx').replace('Uint64(i-7)*12','0')
s=s.replace('auto draw=[&](int i)', 'auto draw=[&](int i,int target)')
splice('        if(i==0){dispatch','        cpu[i]', '''        if(i==0){dispatch(target);dispatch(2);}
        else{
            if(i==1)dispatch(3);
            ctx->CopyBuffer(seed,0,transition,args,0,12,transition);
            dispatch(4);
            dispatch(5+target);
            dispatch(7);
        }
''')
splice('    for(int i=0;i<5;i++){','    for(int repeat=',r'''    auto read=[&](ITexture* surface,const char* file,bool compare){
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
            if(compare)CHECK(!std::memcmp(pixels+4*w*y,row,16*w));
            else std::memcpy(pixels+4*w*y,row,16*w);
        }
        if(f)CHECK(!std::fclose(f));
        ctx->UnmapTextureSubresource(stage,0,0);
    };
    // Compare both retained surfaces after each direction, starting from a full prior frame.
    for(int target : {1,0})for(int plane=0;plane<2;plane++){
        ITexture* surface=plane?mid.RawPtr():output.RawPtr();
        draw(0,target);
        read(surface,plane?(target?"B.bin":"A.bin"):nullptr,false);
        for(int mode : {1,2}){
            draw(0,1-target);
            draw(mode,target);
            read(surface,nullptr,true);
        }
    }
    int current=0;
''')
splice('            double ms[5]', '            ctx->FinishFrame();',r'''            double ms[3]{};
            for(int j=0;j<3;j++){
                int k=(j+t+repeat)%3;
                current=1-current;
                ms[k]=draw(k,current);
            }
            if(t>=10)std::printf("frame %d %u %.9f %.9f %.9f %.3f %.3f %.3f\n",
                repeat,t-10,ms[0],ms[1],ms[2],cpu[0],cpu[1],cpu[2]);
''')
path.write_text(s,newline='\n')
