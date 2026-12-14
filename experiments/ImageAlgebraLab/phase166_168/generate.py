from pathlib import Path
import runpy

lab=Path(__file__).resolve().parents[1]
runpy.run_path(str(lab/'phase161_165/generate.py'))
for name,source,entry,group,bright in [
    ('dark',lab/'phase93_98/Local.hlsl','TileCS','group',0),
    ('lit',lab/'phase161_165/Cached.hlsl','PairCS','gid',1)]:
    text=source.read_text()
    pos=text.index('{',text.index('void '+entry))+1
    prefix='StructuredBuffer<uint> Indices;\n'
    body=f'''
    uint2 grid=(Size+15)/16;
    uint tileId=Indices[{bright}*grid.x*grid.y+{group}.x];
    {group}.xy=uint2(tileId%grid.x,tileId/grid.x);
    id.xy={group}.xy*16+uint2(lane%16,lane/16);
'''
    Path(name+'.hlsl').write_text(prefix+text[:pos]+body+text[pos:],newline='\n')

path=Path('probe.cpp')
s='#include <chrono>\n'+path.read_text()
def splice(a,b,text):
    global s
    i=s.index(a)
    s=s[:i]+text+s[s.index(b,i):]

splice('        {"TileCS","0-3"', '    };','''        {"TileCS","0-3",bg,output,16},{"PairCS","cached",output,mid,16},
        {"PairCS","skip",output,mid,16},{"Classify","classify",output,nullptr,16},
        {"TileCS","dark",output,mid,16},{"PairCS","lit",output,mid,16}
''')
splice('    constexpr int count=', '    Ptr<IPipelineState>', '''    constexpr int count=sizeof(passes)/sizeof(Pass);
    Uint32 tiles=((w+15)/16)*((h+15)/16);
    CHECK(tiles<=65535);
    Ptr<IBuffer> args,list,seed;
    BufferDesc d;
    d.Name="tile list";d.Size=8*tiles;d.Mode=BUFFER_MODE_STRUCTURED;d.ElementByteStride=4;
    d.BindFlags=BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;
    dev->CreateBuffer(d,nullptr,&list);CHECK(list);
    d.Name="dispatch counts";d.Size=24;d.Mode=BUFFER_MODE_RAW;
    d.BindFlags=BIND_UNORDERED_ACCESS|BIND_INDIRECT_DRAW_ARGS;
    dev->CreateBuffer(d,nullptr,&args);CHECK(args);
    BufferDesc init;
    init.Name="constant reset";init.Size=24;
    Uint32 zero[]={0,1,1,0,1,1};
    BufferData data{zero,sizeof(zero)};
    dev->CreateBuffer(init,&data,&seed);CHECK(seed);
''')
s=s.replace('        bind("Output",','''        if(i==6)bind("Args",args->GetDefaultView(BUFFER_VIEW_UNORDERED_ACCESS));
        if(i>=6)bind("Indices",list->GetDefaultView(i==6?BUFFER_VIEW_UNORDERED_ACCESS:BUFFER_VIEW_SHADER_RESOURCE));
        if(i!=6)bind("Output",''')
s=s.replace('        ctx->DispatchCompute(DispatchComputeAttribs','''        if(i>=7)ctx->DispatchComputeIndirect(DispatchComputeIndirectAttribs{args,transition,Uint64(i-7)*12});
        else ctx->DispatchCompute(DispatchComputeAttribs''')
splice('    auto draw=', '        ctx->EndQuery(queries[1]);','''    double cpu[5]{};
    auto draw=[&](int i){
        ctx->EndQuery(queries[0]);
        auto start=std::chrono::steady_clock::now();
        if(i==0){dispatch(0);dispatch(1);dispatch(2);}
        else {
            dispatch(3);
            if(i<3)dispatch(3+i);
            else {
                if(i==3){
                    ctx->CopyBuffer(seed,0,transition,args,0,24,transition);
                    dispatch(6);
                }
                dispatch(7);dispatch(8);
            }
        }
        cpu[i]=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-start).count();
''')
s=s.replace('i<7;i++','i<5;i++')
splice('            double ms[7]', '            ctx->FinishFrame();',r'''            double ms[5]{};
            for(int j=0;j<4;j++){
                int k=1+(j+t+repeat)%4;
                ms[k]=draw(k);
            }
            if(t>=10)std::printf("frame %d %u %.9f %.9f %.9f %.9f %.3f %.3f %.3f %.3f\n",
                repeat,t-10,ms[1],ms[2],ms[3],ms[4],cpu[1],cpu[2],cpu[3],cpu[4]);
''')
path.write_text(s,newline='\n')
