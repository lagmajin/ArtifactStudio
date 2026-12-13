#include "../Planner.hpp"
#include <cstdio>
#include <cstring>
#include <initializer_list>

int main() {
    using namespace iae;
    for(unsigned batch=0;batch<8;batch++) {
        Edge options[4]{};
        char names[4][24]{};
        unsigned w=0,a=0;
        for(unsigned i=0;i<4;i++) {
            double cost;
            unsigned valid;
            if(scanf_s("%u %u %23s %lf %u",&w,&a,names[i],24u,&cost,&valid)!=5) return 1;
            const bool glow=names[i][0]=='g';
            unsigned shared=0;
            Kernel kernel=Kernel::Original;
            if(i==1) kernel=Kernel::Inline;
            if(i==2) { kernel=Kernel::Tile; shared=glow?1728:2048; }
            if(i==3) {
                if(glow) { kernel=Kernel::Separate; shared=2880; }
                else if(std::strcmp(names[i],"fWide")==0) { kernel=Kernel::Tile; shared=1280; }
                else { kernel=Kernel::Inline; valid=0; }
            }
            // Logical working set: 2 surfaces fused, 3 live for ref with reuse.
            const auto frame=16ull*w*(w*9/16);
            options[i]={0,glow?3u:2u,Quality::Exact,kernel,cost,frame*(i?2:3),valid==1,shared};
        }
        std::printf("%u %u %s",w,a,names[0]);
        for(unsigned limit:{0u,1280u,4096u}) {
            Plan plan;
            if(!partition(options[0].end,options,4,Quality::Exact,~0ull,plan,limit)) return 2;
            const auto id=plan.indices[0];
            if(!options[id].validated || options[id].sharedBytes>limit) return 3;
            std::printf(" %s",names[id]);
        }
        std::puts("");
    }
}
