from pathlib import Path
s=(Path(__file__).resolve().parents[1]/"probe.cpp").read_text()
def splice(start,end,text):
    global s
    i=s.index(start)
    s=s[:i]+text+s[s.index(end,i):]

splice("p[3]=float(y%5)", "}", """unsigned q=x%128;
        p[3]=q<32?0.f:q<48?(q-32)/16.f:q<96?1.f:0.f;
        p[0]=(y%64<12)?.8f:.2f+.55f*float((x+2*y)%97)/96.f+.23f*float((x*13+y*29)%37)/36.f;
        p[1]=p[2]=0;
    """)
entries="Height Normal Light Shade Direct Tile Product Drop Skip".split()
modes="reference split direct tile product drop skip".split()
for tag,names in [("names",[n+"CS" for n in entries]),("modes",modes)]:
    key="const char* "+tag+"[]={"
    splice(key,"};",key+",".join('"'+n+'"' for n in names))
splice("case 0:","default:", """case 0: dispatch(0,0); sync(); dispatch(1,1); sync(); dispatch(2,2); break;
            case 1: dispatch(0,3); sync(); dispatch(3,2); break;
            """)
Path("sand.cpp").write_text(s,newline="\n")
Path("entries.txt").write_text("\n".join(n+"CS" for n in entries)+"\n",newline="\n")
