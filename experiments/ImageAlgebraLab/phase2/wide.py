from pathlib import Path

s = Path("../effects.cpp").read_text()
s = s.replace('"FrozenCS"','"FlowWideCS"').replace('"fFrozen"','"fWide"')
old = "vkCmdDispatch(cmd,(w+7)/8,(h+7)/8,1);"
assert s.count(old)==1
s = s.replace(old,"if(p==10) vkCmdDispatch(cmd,(w+31)/32,(h+1)/2,1); else "+old)
Path("wide.cpp").write_text(s,newline="\n")
a = s.index("p[3]=float(y%5)/4;")
b = s.index("}",a)
s = s[:a]+"""p[3]=float((13*x+7*y)%101)/100.f;
        p[0]=(4.f*x/w)*p[3];
        p[1]=(1.f+(int(y%23)-11)/100.f)*p[3];
        p[2]=(6.f*y/h)*p[3];
    """+s[b:]
Path("ramp.cpp").write_text(s,newline="\n")
