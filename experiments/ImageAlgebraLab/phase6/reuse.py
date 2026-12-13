"""Paired timings. Each mode owns the conversion schedule for the same static source."""
from pathlib import Path
s=Path("relax.cpp").read_text()
a=s.index("    const char* modes[]")
b=s.index("    auto dispatch=",a)
s=s[:a]+'''    const char* modes[]={"tile","separate","half1","half2","half3","half4","guard1","guard3","guard4"};
'''+s[b:]
a=s.index("            switch(mode)")
b=s.index("            vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM",a)
s=s[:a]+"""            const U interval[]={0,0,1,2,3,4,1,3,4};
            if(interval[mode] && step%interval[mode]==0) convert();
            dispatch(mode==0?4:mode==1?6:mode<6?7:9,7);
"""+s[b:]
s=s.replace("if(argc!=3 && argc!=4)","if(argc!=4)")
Path("reuse.cpp").write_text(s,newline="\n")
