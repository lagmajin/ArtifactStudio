"""Specialize the existing Diligent probe without changing the measured fixture."""
from pathlib import Path
import sys

lab = Path(__file__).resolve().parent
src = (lab.parent/'phase93_98/probe.cpp').read_text()
def patch(old,new):
    global src
    if src.count(old)!=1:
        raise ValueError(old)
    src=src.replace(old,new)

patch('effect<6','effect<3')
patch('BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS;', 'BIND_SHADER_RESOURCE|BIND_UNORDERED_ACCESS|BIND_RENDER_TARGET;')
patch('auto mid=texture("rows"),output=', 'auto output=')
patch('pipe[5]', 'pipe[9]')
patch('srb[5]', 'srb[9]')
src=src.replace('i<5;', 'i<9;')
patch('"DirectCS","RowCS","ColumnCS","TileCS","TileCS"',
      '"ExpandedCS","SharedCS","PairCS",'+','.join(['"PreviewCS"']*6))
a=src.index('        if(i!=2 ||')
b=src.index('    Ptr<IQuery>',a)
src=src[:a]+'''        bind("Background",bg->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        bind("Output",output->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
    }
'''+src[b:]
scales = ('1,1,1,2,1,2,3,4,8','1,1,1,1,2,2,3,4,8') if int(sys.argv[1]) else ('1,1,1,1,1,1,1,1,1',)*2
patch('    auto dispatch=', '    constexpr Uint32 sx[]={'+scales[0]+'},sy[]={'+scales[1]+'};\n    auto dispatch=')
patch('Uint32 x=i==4?32:16,y=256/x;', 'Uint32 x=16*sx[i],y=(i==2?32:16)*sy[i];')
patch('        if(i==2)dispatch(1);','')
src=src[:src.index('    if(!timing){')]+(lab/'quality.inc').read_text()
Path('probe.cpp').write_text('#include <algorithm>\n'+src,newline='\n')
