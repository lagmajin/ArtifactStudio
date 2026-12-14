"""Reuse the 108-110 fixture, timestamps and full-size comparison."""
from pathlib import Path
import subprocess
import sys

lab=Path(__file__).resolve().parent
subprocess.run([sys.executable,'-B',str(lab.parent/'phase108_110/generate.py'),'0'],check=True)
p=Path('probe.cpp')
src=p.read_text()
def patch(old,new):
    global src
    if src.count(old)!=1:
        raise ValueError(old)
    src=src.replace(old,new)

patch('TextureData* src=nullptr){','TextureData* src=nullptr,bool reduced=false){')
patch('d.Width=w;d.Height=h;', 'd.Width=reduced?(9*w+9)/10:w;d.Height=reduced?(9*h+9)/10:h;')
patch('auto output=texture("result");','auto output=texture("result"),low=texture("low",false,nullptr,true);')
patch('pipe[9]', 'pipe[11]')
patch('srb[9]', 'srb[11]')
src=src.replace('i<9;', 'i<11;',2)
patch(','.join(['"PreviewCS"']*6),
      '"LinearCS","LinearCS","ReconstructCS","ReconstructCS","ReconstructCS","ReconstructCS","LowCS","LowCS"')
patch('bind("Background",bg->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));',
      '''if(i==3 || i==4)bind("Rows",low->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
        else bind("Background",bg->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));''')
patch('bind("Output",output->','bind("Output",(i>=9?low:output)->')
patch('Uint32 x=16*sx[i],y=(i==2?32:16)*sy[i];',
      '''Uint32 x=(i>=5 && i<=8)?10:16,y=i==2?32:x;
        Uint32 side=i==9?9:i==10?8:10;
        Uint32 width=(w*side+9)/10,height=(h*side+9)/10;''')
patch('(w+x-1)/x,(h+y-1)/y','(width+x-1)/x,(height+y-1)/y')
patch('        dispatch(i);','        if(i==3 || i==4)dispatch(i+6);\n        dispatch(i);')
patch('            draw(i);','''            if(i==3 || i==4)
                ctx->ClearRenderTarget(low->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET),poison,transition);
            draw(i);''')
p.write_text(src,newline='\n')
