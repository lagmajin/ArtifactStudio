from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase10/generate.py"))
p=Path("adaptive.cpp")
s=p.read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)

edit('"LazyFullCS"}','"LazyFullCS","CacheCS","ProtectCS","LowCS"}')
edit('pipe[19]','pipe[22]')
edit('i<19;i++','i<22;i++')
edit('if(w<16 || h<16','if(w<32 || h<32')
edit('"wide","sym","lazyFull","stable","direct","buildSym","lazy"',
     '"cache","sym","protect","stable","low","convertProtect","convertLow"')
edit('case 3: dispatch(15,7);','case 3: dispatch(19,7);')
edit('case 5: dispatch(18,7);','case 5: dispatch(20,7);')
edit('case 7: dispatch(13,8); sync(); dispatch(5,7);','case 7: dispatch(21,7);')
edit('case 8: dispatch(13,8); sync(); dispatch(16,7);','case 8: convert(); dispatch(20,7);')
edit('case 9: dispatch(17,7);','case 9: convert(); dispatch(21,7);')
p.write_text(s,newline="\n")
with open("entries.txt","a",newline="\n") as f:
    f.write("CacheCS\nProtectCS\nLowCS\n")
