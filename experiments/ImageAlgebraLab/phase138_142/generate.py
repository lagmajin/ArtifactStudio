"""Adapt the two-output harness without changing the original measurements."""
from pathlib import Path
import runpy

runpy.run_path(str(Path(__file__).resolve().parents[1]/'phase135_137/generate.py'))
path = Path('probe.cpp')
src = path.read_text()
def replace(old,new):
    global src
    assert old in src, old
    src = src.replace(old,new)

replace(',low=texture("light")','')
replace(',low.RawPtr()','')
replace('i<6','i<4')
replace('if(i!=3 && i!=4) ','')
start = src.index('        if(i==3 || i==4)bind')
end = src.index('    }\n    Ptr<IQuery>',start)
src = src[:start]+"""        if(i!=1)bind("dst",output->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
        if(i!=0)bind("warm",warm->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
"""+src[end:]
replace('if(i==1){dispatch(2);dispatch(3);dispatch(4);}', 'if(i==1)dispatch(2);')
replace('if(i==2)dispatch(5);','if(i==2)dispatch(3);')
path.write_text(src,newline='\n')
