"""Generate in the build output directory. Keep phase78 sources intact."""
from pathlib import Path
import runpy

lab = Path(__file__).resolve().parent
runpy.run_path(str(lab.parent / "phase78/generate.py"))
path = Path("special.cpp")
source = path.read_text()

def replace(old, new):
    global source
    if source.count(old) != 1:
        raise ValueError(old)
    source = source.replace(old, new)

replace("CHECK(argc==6);", """CHECK(argc==7);
    const int mode=std::atoi(argv[6]);
    CHECK(mode>=0 && mode<=2);
    const unsigned periods[]={512,16,0};
    const char* comparisons[]={"StressCS","RefreshCS","LatticeCS"};""")
replace("frames<=1000", "frames>0 && frames<=1054")
replace('"DeltaCS","RefreshCS"', '"LongCS",comparisons[mode]')
replace("if(!frame || (variant==1 && frame%16==0))",
        """const unsigned period=variant==0?256:periods[mode];
                if(!frame || (period && frame%period==0))""")
replace("r.previous=old;r.current=now;", """// Fixed fixture, immutable background, synchronous draws and private UAVs.
        const auto route=history84::choose(old,now,{true,true,true,true,true});
        CHECK(route!=history84::Route::Reject);
        if(route==history84::Route::Full) old={};
        r.previous=old;r.current=now;""")
replace("if(full){CHECK(plan.work.reset);",
        """if(route==history84::Route::Full) CHECK(plan.work.reset);
        if(full){CHECK(plan.work.reset);""")
path.write_text('#include "History.hpp"\n'+source, newline="\n")
