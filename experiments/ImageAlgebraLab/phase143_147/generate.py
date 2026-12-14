from pathlib import Path
import runpy

runpy.run_path(str(Path(__file__).resolve().parents[1]/'phase138_142/generate.py'))
path=Path('probe.cpp')
s=path.read_text()
for old,new in [
    ('if(i==2)dispatch(3);','if(i==2)dispatch(3);\n        if(i>=3)dispatch(i-3);'),
    ('double ms[3]','double ms[5]'),('j<3;j++','j<5;j++'),('repeat)%3','repeat)%5'),
    ('%.9f\\n",repeat','%.9f %.9f %.9f\\n",repeat'),('ms[2]);','ms[2],ms[3],ms[4]);')]:
    assert old in s,old
    s=s.replace(old,new)
path.write_text(s,newline='\n')
