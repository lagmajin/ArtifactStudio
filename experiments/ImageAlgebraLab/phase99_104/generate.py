"""Keep the fixture, binding and timestamp protocol of experiments 93-98."""
from pathlib import Path

lab = Path(__file__).resolve().parent
src = (lab.parent/'phase93_98/probe.cpp').read_text()
def patch(old,new):
    global src
    if src.count(old)!=1:
        raise ValueError(old)
    src=src.replace(old,new)

patch('const char* entries[]={"DirectCS","RowCS","ColumnCS","TileCS","TileCS"};', '''const char* motion[]={"ReferenceCS",nullptr,"ExpandedCS","SharedCS","PairCS"};
    const char* gaussian[]={"ColumnCS","RowCS","ColumnCS","RowsOnlyCS","StripeCS"};
    auto entries=effect==5?gaussian:motion;''')
patch('char name[64];','if(!entries[i])continue;\n        char name[64];')
patch('pipe[i]->CreateShaderResourceBinding','if(!entries[i])continue;\n        pipe[i]->CreateShaderResourceBinding')
patch('if(i!=2 || effect==1 || effect==2)','const bool column=effect==5 && (i==0 || i==2);\n        if(!column)')
patch('if(i==2)bind("Rows"', 'if(column)bind("Rows"')
patch('Uint32 x=i==4?32:16,y=256/x;', 'Uint32 x=16,y=(effect!=5 && i==4)?32:16;')
patch('if(i==2)dispatch(1);', 'if(effect==5 && (i==0 || i==2))dispatch(1);')
patch('auto mid=texture("rows"),output=texture("result");',
      'Ptr<ITexture> mid; if(effect==5)mid=texture("rows");\n    auto output=texture("result");')
patch('for(int i : {0,2,3,4}){', '''for(int i : {0,2,3,4}){
            // Poison the output before each check so missing writes are visible.
            const float poison[4]={-100,-100,-100,-100};
            ctx->ClearRenderTarget(output->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET),poison,transition);''')
patch('BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;', 'BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS|BIND_RENDER_TARGET;')
patch('CHECK(std::isfinite(dst[k]));','CHECK(std::isfinite(dst[k]) && dst[k]!=-100);')
Path('probe.cpp').write_text(src,newline='\n')
