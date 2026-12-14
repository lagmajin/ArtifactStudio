"""Use slot 7 for a 16x16 cubic restore. All preceding passes stay identical."""
from pathlib import Path
import subprocess
import sys

lab=Path(__file__).resolve().parent
subprocess.run([sys.executable,'-B',str(lab.parent/'phase114_116/generate.py')],check=True)
p=Path('probe.cpp')
s=p.read_text()
for old,new in [
    ('10,10,10,9,8,7,6,5,5','10,10,10,9,9,8,8,5,5'),
    ('Uint32(i==8)','0u' if sys.argv[1:]==['1'] else 'Uint32(i>=7)'),
    ('pass.index=4*shape+kind;', 'pass.index=kind==3 && i%2==0 ? 7 : 4*shape+kind;')
]:
    if s.count(old)!=1:
        raise ValueError(old)
    s=s.replace(old,new)
p.write_text(s,newline='\n')
