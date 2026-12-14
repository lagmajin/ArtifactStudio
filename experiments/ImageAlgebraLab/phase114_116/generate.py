"""Reuse the full-resolution fixture and measurement protocol from 108."""
from pathlib import Path
import subprocess
import sys

lab=Path(__file__).resolve().parent
subprocess.run([sys.executable,'-B',str(lab.parent/'phase108_110/generate.py'),'0'],check=True)
p=Path('probe.cpp')
src=p.read_text()
def replace_span(start,end,replacement):
    global src
    a=src.index(start)
    b=src.index(end,a)
    src=src[:a]+replacement+src[b:]

replace_span('    auto params=buffer','    auto bytes=', '')
replace_span('    Ptr<IPipelineState>', '        FILE* fp=', '''    auto ping=texture("ping"),pong=texture("pong");
    Ptr<IPipelineState> pipe[12];
    const char* entries[]={"FirstCS","LineCS","FinishCS","RestoreCS"};
    for(int i=0;i<12;i++){
        char name[64];std::snprintf(name,sizeof(name),"%d.dxil",i);
''')
src=src.replace('entries[i]','entries[i%4]')
replace_span('    Uint32 cb[]=', '    Ptr<IQuery>', '''    constexpr Uint32 widths[]={16,32,8};
    constexpr Uint32 scales[]={10,10,10,9,8,7,6,5,5};
    struct Pass {
        Ptr<IBuffer> params;
        Ptr<IShaderResourceBinding> srb;
        int index;
        Uint32 gx,gy;
    };
    Pass passes[9][7];
    const int depth=2*(effect+1);
    for(int i=0;i<9;i++){
        const Uint32 scale=scales[i],sw=(w*scale+9)/10,sh=(h*scale+9)/10;
        const int shape=i<3?i:0;
        const Uint32 x=widths[shape],y=256/x;
        for(int j=0;j<depth+(i>=3);j++){
            auto& pass=passes[i][j];
            int kind=j==0?0:j==depth?3:(i<3 && j==depth-1)?2:1;
            pass.index=4*shape+kind;
            pass.gx=((kind==3?w:sw)+x-1)/x;
            pass.gy=((kind==3?h:sh)+y-1)/y;
            auto& pipeline=pipe[pass.index];
            pipeline->CreateShaderResourceBinding(&pass.srb,true);CHECK(pass.srb);
            auto bind=[&](const char* name,IDeviceObject* obj){
                auto* v=pass.srb->GetVariableByName(SHADER_TYPE_COMPUTE,name);
                CHECK(v);v->Set(obj);
            };
            Uint32 dist=scale<<(j/2);
            Uint32 cb[]={w,h,sw,sh,j%2?0u:dist,j%2?dist:0u,Uint32(i==8),0};
            pass.params=buffer(sizeof(cb));
            ctx->UpdateBuffer(pass.params,0,sizeof(cb),cb,transition);
            bind("Params",pass.params);
            if(kind!=1)bind("Background",bg->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
            if(kind!=0)bind("Glow",(j%2?ping:pong)->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
            auto& dest=kind>=2?output:(j%2?pong:ping);
            bind("Output",dest->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
        }
    }
''')
replace_span('    auto dispatch=', '    auto draw=', '''    auto dispatch=[&](int i){
        for(int j=0;j<depth+(i>=3);j++){
            auto& pass=passes[i][j];
            ctx->SetPipelineState(pipe[pass.index]);
            ctx->CommitShaderResources(pass.srb,transition);
            ctx->DispatchCompute(DispatchComputeAttribs{pass.gx,pass.gy,1});
        }
    };
''')
src=src.replace('            draw(i);','''            ctx->ClearRenderTarget(ping->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET),poison,transition);
            ctx->ClearRenderTarget(pong->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET),poison,transition);
            draw(i);''')
src=src.replace('CHECK(a[3]>=0 && a[3]<=1);','CHECK(!std::memcmp(a+3,in+3,sizeof(float)));')
if sys.argv[1:]==['1']:
    src=src.replace('Pass passes[9][7]', 'Pass passes[9][11]').replace('depth=2*(effect+1)', 'depth=10')
p.write_text(src,newline='\n')
