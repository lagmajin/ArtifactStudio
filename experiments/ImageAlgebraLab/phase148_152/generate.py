from pathlib import Path
import runpy

here=Path(__file__).resolve().parent
runpy.run_path(str(here.parent/'phase138_142/generate.py'))
path=Path('probe.cpp')
s=path.read_text()
for old,new in [
    ('i<4','i<6'),('Uint32 x=16,y=16;', 'Uint32 x=(i==3 || i==4)?32:16,y=256/x;'),
    ('if(i==1)dispatch(2);','if(i>0)dispatch(i+1);'),('if(i==2)dispatch(3);',''),
    ('i<3;i++','i<5;i++'),('double ms[3]','double ms[5]'),('j<3;j++','j<5;j++'),
    ('repeat)%3','repeat)%5'),('%.9f\\n",repeat','%.9f %.9f %.9f\\n",repeat'),
    ('ms[2]);','ms[2],ms[3],ms[4]);')]:
    assert old in s,old
    s=s.replace(old,new)
path.write_text(s,newline='\n')
prefix=(here.parent/'phase138_142/Kernel.hlsl').read_text().split('[numthreads')[0]
Path('generated.hlsl').write_text(prefix+(here/'Cross.hlsl').read_text(),newline='\n')
