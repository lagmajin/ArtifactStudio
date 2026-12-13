from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase89/generate.py"))
p=Path("adaptive.cpp")
s=p.read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)

entries="WideCS SymCS LazyCS LazyFullCS".split()
edit('"BothCS"}','"BothCS",'+','.join('"'+n+'"' for n in entries)+'}')
edit('pipe[15]','pipe[19]')
edit('i<15;i++','i<19;i++')
edit('"half","guard","adaptive"','"wide","sym","lazyFull"')
edit('"split","joint"','"buildSym","lazy"')
edit('vkCmdDispatch(cmd,(w+7)/8,(h+7)/8,1);','U d=p>=15?16:8; vkCmdDispatch(cmd,(w+d-1)/d,(h+d-1)/d,1);')
edit('case 6: dispatch(12,7);','''case 3: dispatch(15,7); break;
                case 4: dispatch(16,7); break;
                case 5: dispatch(18,7); break;
                case 6: dispatch(12,7);''')
edit('case 8: dispatch(13,8); sync(); convert(); dispatch(11,6); sync(); dispatch(8,7); break;',
     'case 8: dispatch(13,8); sync(); dispatch(16,7); break;')
edit('case 9: dispatch(14,8); sync(); convert(); dispatch(8,7); break;',
     'case 9: dispatch(17,7); break;')
p.write_text(s,newline="\n")
with open("entries.txt","a",newline="\n") as f:
    f.write("\n".join(entries)+"\n")
