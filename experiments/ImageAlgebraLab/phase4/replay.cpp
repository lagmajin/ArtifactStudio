#include "CoveragePlan.hpp"
#include <cstdio>
using namespace iae::coverage;

int main(){
    const char* labels[]={"ref","inline","pixel","shared","cull","known"};
    for(unsigned row=0;row<4;row++) {
        Profile p{};
        unsigned w,a;
        if(scanf_s("%u %u",&w,&a)!=2) return 1;
        p.key={7,42,w,w*9/16,a,17};
        for(unsigned i=0;i<Count;i++) {
            unsigned valid;
            if(scanf_s("%lf %u",&p.p95[i],&valid)!=2) return 2;
            p.byteMatch[i]=valid==1;
        }
        Proof current{p.key,true},old=current;
        --old.key.revision;
        Variant yes,no,limited;
        if(!choose(p.key,&current,p,~0ull,4096,yes) ||
           !choose(p.key,&old,p,~0ull,4096,no) ||
           !choose(p.key,&current,p,~0ull,0,limited)) return 3;
        if(no==Known || (a!=1 && yes==Known) || limited>=Shared) return 4;
        std::printf("%u %u %s %s %s\n",w,a,labels[yes],labels[no],labels[limited]);
        // Force the illegal option to look fastest. Eligibility must dominate cost.
        p.p95[Known]=.001;
        if(!choose(p.key,&old,p,~0ull,4096,no)||no==Known) return 5;
        if(!choose(p.key,nullptr,p,~0ull,4096,no)||no==Known) return 6;
        current.key.width--;
        if(usable(p.key,&current)) return 7;
        current={p.key,false};
        if(usable(p.key,&current)) return 8;
        if(choose(p.key,&current,p,1,4096,no)) return 9;
        auto next=p.key;
        ++next.frame;
        if(choose(next,&current,p,~0ull,4096,no)) return 10;
    }
}
