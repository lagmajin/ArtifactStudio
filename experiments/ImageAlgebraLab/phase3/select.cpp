#include "../Planner.hpp"
#include <cstdio>

int main() {
    unsigned steps,valid[4];
    double p95[4];
    const char* labels[]={"reference","split","precise","tile"};
    for(int run=0;run<5;run++){
        if(scanf_s("%u",&steps)!=1) return 1;
        for(int i=0;i<4;i++)
            if(scanf_s("%lf %u",p95+i,valid+i)!=2) return 2;
        using namespace iae;
        constexpr auto frame=3840ull*2160*16;
        Edge options[]={
            {0,3,Quality::Exact,Kernel::Original,p95[0],3*frame,valid[0]!=0},
            {0,3,Quality::Exact,Kernel::Separate,p95[1],3*frame,valid[1]!=0},
            {0,3,Quality::Exact,Kernel::Inline,p95[2],2*frame,valid[2]!=0},
            {0,3,Quality::Exact,Kernel::Tile,p95[3],2*frame,valid[3]!=0,400}
        };
        Plan plan;
        std::printf("%u",steps);
        for(unsigned capacity=3;capacity>=2;--capacity){
            if(!partition(3,options,4,Quality::Exact,capacity*frame,plan,400)) return 3;
            std::printf(" %s",labels[plan.indices[0]]);
        }
        std::puts("");
    }
}
