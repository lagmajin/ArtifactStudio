from pathlib import Path
s=Path("../relax.cpp").read_text()
def change(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)


change('"SeparateCS","HalfCS","HalfSepCS","GuardCS","TentCS"',
       '"Color16CS","HalfCS","Alpha16CS","GuardCS","EdgeCS"')
change('"separate","half","halfSep","guard","tent","convertSep"',
       '"color16","half","alpha16","guard","edge","convertHalf"')
change("convert(); dispatch(8,7);","convert(); dispatch(7,7);")
change("if(argc!=3 && argc!=4)","if(argc<3 || argc>5)")
change("63.73f","(argc==5?float(std::atof(argv[4])):63.73f)")
change("if(w==257) {","if(w==257 && argc!=5) {")
change("w==257?60:1","w==257 && argc!=5?60:1")
change("timingOnly?step:(w==257?step:17)","timingOnly?step:(w==257 && argc!=5?step:17)")
change("if(!std::isfinite(d)) return 11;", "if(!std::isfinite(d)){++bad;continue;}")
change("U index=0;","U index=0,bad=0;")
change('std::printf("check %u', 'if(bad) std::printf("nonfinite %s %u\\n",modes[mode],bad);\n                std::printf("check %u')
Path("controls.cpp").write_text(s,newline="\n")
