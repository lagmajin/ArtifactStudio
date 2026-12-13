from pathlib import Path
lab=Path(__file__).resolve().parent
src=(lab.parent/"probe.cpp").read_text()
def splice(start,end,body):
    global src
    i=src.index(start)
    src=src[:i]+body+src[src.index(end,i):]


src=src.replace('#include "Planner.hpp"','#include <cstring>\n#include "History.hpp"')
splice('    if(argc','    VkDeviceSize bytes=', '''    if(argc!=3 && argc!=4) return 1;
    const bool timingOnly=argc==4;
    using U=uint32_t;
    U w=std::atoi(argv[1]),h=std::atoi(argv[2]);
    if(w<16 || h<16 || w>7680 || h>4320) return 1;
    struct Params { U w,h,frame,start; float gain; U warp,pad[2]; } params{w,h,17,0,1,0,{}};
    static_assert(sizeof(Params)==32);
''')
src=src.replace("A=%g frame=%u","fixture=%u").replace("params.a,params.frame","params.frame")
for s in ("img[4]","view[4]","storage[4]","i<4;i++"):
    assert s in src
    src=src.replace(s,s.replace("4","9"))
entries="Now Prev Old Mix Inline Tile Ring Basis Reuse".split()
splice("    VkDescriptorSetLayoutBinding","    VkPipeline pipe",
       (lab/"descriptors.inc").read_text()+'    const char* names[]={'+
       ','.join('"'+name+'CS"' for name in entries)+'};\n')
splice('    const char* modes[]','    vkDestroyQueryPool', (lab/"sequence.inc").read_text())
assert "img[9]" in src and "storage[9]" in src
Path("temporal.cpp").write_text(src,newline="\n")
Path("entries.txt").write_text("\n".join(n+"CS" for n in entries)+"\n",newline="\n")
