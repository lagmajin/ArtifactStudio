from pathlib import Path
import runpy

base=Path(__file__).resolve().parents[1]/'phase156_160'
runpy.run_path(str(base/'generate.py'))
path=Path('probe.cpp')
s=path.read_text()
def splice(a,b,body):
    global s
    i=s.index(a)
    s=s[:i]+body+s[s.index(b,i):]

s=s.replace('CHECK(argc==4);','CHECK(argc==5);\n    int fixture=std::atoi(argv[4]);CHECK(fixture>=0 && fixture<=3);')
splice('    }\n    TextureSubResData','    TextureSubResData','''        if(fixture==1)p[0]=.75f*p[3];
        if(fixture==2){p[0]=4;p[3]=1;}
        if(fixture==3){
            p[0]=1;p[3]=1;
            if((x%256==16 && y%256==16)||(x==w-1 && y==h-1))p[0]=1.25f;
        }
    }
''')
splice('    auto compact=', '    auto stage=', '')
s=s.replace(',bool half=false','').replace('half?TEX_FORMAT_RGBA16_FLOAT:','')
splice('        {"PairCS","front24"', '    };','''        {"PairCS","guard",bg,output,16},{"PairCS","cached",output,mid,16},
        {"PairCS","skip",output,mid,16}
''')
s=s.replace('{7,10,-1},{3,11,12}','{7,10,-1},{7,11,-1}').replace(',compact.RawPtr()','')
splice('        if(w==257', '        ctx->CopyTexture(CopyTextureAttribs{mid', '''        if(i==3){
            ctx->CopyTexture(CopyTextureAttribs{output,transition,stage,transition});
            ctx->WaitForIdle();
            MappedTextureSubresource m;
            ctx->MapTextureSubresource(stage,0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,m);
            CHECK(m.pData);
            FILE* f=nullptr;CHECK(!fopen_s(&f,"blur.bin","wb"));
            for(Uint32 y=0;y<h;y++){
                auto row=static_cast<const char*>(m.pData)+m.Stride*y;
                CHECK(std::fwrite(row,16,w,f)==w);
            }
            CHECK(!std::fclose(f));
            ctx->UnmapTextureSubresource(stage,0,0);
        }
''')
splice('        FILE* halfFile=', '        for(Uint32 y=0;y<h;y++){','')
s='\n'.join(line for line in s.splitlines() if 'halfFile' not in line)+'\n'
path.write_text(s,newline='\n')

s=(base/'Pair.hlsl').read_text()
s=s.replace('[numthreads','groupshared uint activeTile;\n[numthreads')
s=s.replace('    int2 last=', '    if(lane==0)activeTile=0;\n    bool bright=false;\n    int2 last=')
s=s.replace('plane[k]=s/256;', 'plane[k]=s/256;\n        bright=bright||any(s.rgb/256>1);')
s=s.replace('    for(int k=lane;k<X*24;', '''    if(bright)InterlockedOr(activeTile,1);
    GroupMemoryBarrierWithGroupSync();
    [branch] if(activeTile==0){
        if(all(id.xy<Size)){
            float4 c=plane[(lane/X+4)*P+lane%X+4];
            Output[id.xy]=float4(c.rgb+float3(0,0,0),c.a);
        }
        return;
    }
    for(int k=lane;k<X*24;''')
Path('guard.hlsl').write_text(s,newline='\n')
