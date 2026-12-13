"""Reuse the checked D3D12 initialization, bindings, readback and planner."""
from pathlib import Path
lab=Path(__file__).resolve().parent
s=(lab.parent/"phase59/probe.cpp").read_text()
s='#include <chrono>\n#include <iae/Speculation.hpp>\n'+s
s=s.replace("bool animated=std::atoi(argv[5])!=0;", """constexpr bool animated=true;
    int mode=std::atoi(argv[5]);CHECK(mode>=0 && mode<=2);""")
s=s.replace("Ptr<IQuery> queries[2]","Ptr<IQuery> queries[6]")
s=s.replace("diligent::Pass pass,bool full=false","diligent::Pass pass,int slot,bool full=false")
s=s.replace("if(!plan.work.count)return 0.;","CHECK(plan.work.count);")
s=s.replace("ctx->EndQuery(queries[0]);","ctx->EndQuery(queries[2*slot]);")
s=s[:s.index("        ctx->EndQuery(queries[1]);")]+(lab/"queue.inl").read_text()
assert "queries[2*slot]" in s and "int mode=" in s
if Path.cwd().name=="phase70":
    s=s.replace("t%20==9 || t%20==18","t%40>=20 && t%5!=0")
Path("adaptive.cpp").write_text(s,newline="\n")
