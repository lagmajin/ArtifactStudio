"""Keep the 114 fixture, timestamps, buffers and readback checks."""
from pathlib import Path
import subprocess
import sys

lab=Path(__file__).resolve().parent
subprocess.run([sys.executable,'-B',str(lab.parent/'phase114_116/generate.py')],check=True)
p=Path('probe.cpp')
s=p.read_text()
for old,new in [
    ('effect<3','effect<5'),
    ('pipe[12]', 'pipe[13]'),
    ('i<12;i++','i<13;i++'),
    ('"RestoreCS"}','"RestoreCS","PackCS"}'),
    ('10,10,10,9,8,7,6,5,5','10,10,10,8,8,8,5,5,5'),
    ('depth=2*(effect+1)','depth=4'),
    ('pass.index=4*shape+kind;', 'pass.index=(i>=3 && j==depth-1)?12:4*shape+kind;'),
    ('Uint32(i==8),0','Uint32(scale==5),Uint32(effect*4+i%3)'),
    ('if(kind!=1)bind','if(kind!=1 || pass.index==12)bind')
]:
    if s.count(old)!=1:
        raise ValueError(old)
    s=s.replace(old,new)
s=s.replace('entries[i%4]','entries[i==12?4:i%4]')
p.write_text(s,newline='\n')
