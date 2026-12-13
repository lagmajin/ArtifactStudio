// Replay measured p95 values for the exact captured fixtures, not unseen inputs.
#include "Planner.hpp"
#include <cstdio>
#include <initializer_list>

int main() {
    using namespace iae;
    unsigned w, a;
    double direct, shared, ordered, larger, tile;
    int seen=0;
    while(scanf_s("%u %u %lf %lf %lf %lf %lf",&w,&a,&direct,&shared,&ordered,&larger,&tile)==7) {
        const auto bytes=16ull*w*(w*9/16);
        // Costs in microseconds. Peak counts logical live texture bytes only.
        const Edge edges[]={
            {0,2,Quality::Exact,Kernel::Original,direct,3*bytes,true},
            {0,2,Quality::Exact,Kernel::Shared,shared,3*bytes,true,5632},
            {0,2,Quality::Exact,Kernel::Ordered,ordered,2*bytes,true,8208},
            {0,2,Quality::Exact,Kernel::Ordered,larger,2*bytes,larger>0,12304},
            {0,2,Quality::Bounded,Kernel::Tile,tile,2*bytes,false,4112}
        };
        Plan plan;
        const char* names[]={"direct","shared","ordered256","ordered384","tile"};
        std::printf("%u %u",w,a);
        for(unsigned limit:{0u,8208u,12304u}) {
            if(!partition(2,edges,5,Quality::Exact,3*bytes,plan,limit) || plan.count!=1) return 2;
            std::printf(" %s",names[plan.indices[0]]);
        }
        if(partition(2,edges,5,Quality::Exact,bytes,plan,12304)) return 3;
        std::puts("");
        ++seen;
    }
    const Edge split[]={{0,2,Quality::Exact,Kernel::Ordered,7,32,true},
                        {0,1,Quality::Exact,Kernel::Original,2,48,true},
                        {1,2,Quality::Exact,Kernel::Original,3,48,true}};
    Plan p;
    if(!partition(2,split,3,Quality::Exact,48,p)||p.count!=2||p.cost!=5||
       p.indices[0]!=1||p.indices[1]!=2) return 4;
    if(!partition(2,split,3,Quality::Exact,32,p)||p.count!=1||p.cost!=7) return 5;
    return seen==6 ? 0 : 6;
}
