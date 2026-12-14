"""Generate paired shaders and a two-output variant of the phase93 probe."""
from pathlib import Path

base = Path(__file__).resolve().parent.parent / 'phase93_98'
def replace(old, new):
    global src
    if src.count(old) != 1:
        raise ValueError(old)
    src = src.replace(old, new)

src = (base/'Local.hlsl').read_text()
replace('RWTexture2D<float4> Output : register(u0);', '''RWTexture2D<float4> Output : register(u0);
RWTexture2D<float4> Other : register(u1);''')
tail = src.rindex('    Output[id.xy]=finish(s,id.xy);')
src = src[:tail] + '''#if MODE != 1
    precise float4 v=normRow(s);
#if EFFECT == 1
    Output[id.xy]=v;
#else
    Output[id.xy]=float4(v.xxx,1);
#endif
#endif
#if MODE != 0
    Other[id.xy]=finish(s,id.xy);
#endif
}
'''
Path('Pair.hlsl').write_text(src,newline='\n')

src = (base/'probe.cpp').read_text()
replace('effect<6','effect<3')
replace('std::malloc(bytes)', 'std::malloc(bytes*2)')
replace('BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;', 'BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS|BIND_RENDER_TARGET;')
replace('auto mid=texture("rows"),output=texture("result");','auto other=texture("other"),output=texture("result");')
replace('pipe[5]', 'pipe[4]')
replace('srb[5]', 'srb[4]')
src = src.replace('i<5;', 'i<4;')
replace('"DirectCS","RowCS","ColumnCS","TileCS","TileCS"', '"TileCS","TileCS","TileCS","TileCS"')
start = src.index('        if(i!=2 ||')
end = src.index('    Ptr<IQuery>', start)
src = src[:start]+'''        bind("Background",bg->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        if(i!=1)bind("Output",output->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
        if(i!=0)bind("Other",other->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
    }
'''+src[end:]
replace('x=i==4?32:16','x=i==3?32:16')
replace('if(i==2)dispatch(1);','if(i==1)dispatch(0);')
replace('ms[k]=draw(k+2);','ms[k]=draw(k+1);')
replace('for(int i : {0,2,3,4}){\n            draw(i);', '''for(int i : {1,2,3}){
            const float poison[4]={-100,-100,-100,-100};
            ctx->ClearRenderTarget(output->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET),poison,transition);
            ctx->ClearRenderTarget(other->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET),poison,transition);
            draw(i);
            for(int plane=0;plane<2;++plane){''')
replace('CopyTextureAttribs{output,', 'CopyTextureAttribs{plane?other:output,')
replace('pixels+4*w*y','pixels+size_t(plane)*w*h*4+4*w*y')
replace('if(!i){','if(i==1){')
replace('CHECK(std::isfinite(dst[k]));','CHECK(std::isfinite(dst[k]) && dst[k]!=-100);')
replace('std::printf("match %d %u\\n",i,w*h);','std::printf("match %d %d %u\\n",i,plane,w*h);\n            }')
Path('probe.cpp').write_text(src,newline='\n')
