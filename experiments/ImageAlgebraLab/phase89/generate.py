from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase7/generate.py"))
p=Path("adaptive.cpp")
s=p.read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)

edit('{4,0,0,7,8}', '{4,0,0,1,0}')
edit('"ClassifyCS"}','"ClassifyCS","StableCS","BuildCS","BothCS"}')
edit('pipe[12]','pipe[15]')
edit('i<12;i++','i<15;i++')
edit('"color","center","classify","convert"', '"stable","direct","split","joint"')
edit('begin(); sync(); dispatch(11,6); sync(); submit();','''params.pad[0]=scene;
    *static_cast<Params*>(mapped)=params;
    begin(); sync(); dispatch(14,8); sync(); convert(); submit();''')
edit('case 8: dispatch(11,6); sync(); dispatch(8,7); break;', '''case 6: dispatch(12,7); break;
                case 7: dispatch(13,8); sync(); dispatch(5,7); break;
                case 8: dispatch(13,8); sync(); convert(); dispatch(11,6); sync(); dispatch(8,7); break;''')
edit('case 9: convert(); dispatch(11,6); sync(); dispatch(8,7); break;',
     'case 9: dispatch(14,8); sync(); convert(); dispatch(8,7); break;')
p.write_text(s,newline="\n")
with open("entries.txt","a",newline="\n") as f:
    f.write("StableCS\nBuildCS\nBothCS\n")
