#include <iae/Schedule.hpp>
#include <cassert>
#include <initializer_list>
#include <cstdio>
using namespace iae;
int main(){
    using F=chain::Op;
    constexpr F graph[]={F::Bright,F::Box5,F::Tone,F::Box5,F::Tone};
    assert(!chain::describe(graph,5,16,3840,2160).passes);
    unsigned stage,w,n=0;
    while(scanf_s("%u%u",&stage,&w)==2){
        if(stage!=22 && stage!=23) return 1;
        const unsigned length=stage==22?3:5,count=1u<<(length-1);
        storage::Profile p{w,w*9/16,1,stage,1};
        storage::Request q{{p,1,1},{1./1024,0,1./255,.000103},UINT64_MAX,false};
        storage::Measurement rows[16]{};
        for(unsigned i=0;i<count;++i){
            auto& r=rows[i];
            unsigned exact;
            if(scanf_s("%lf%lf%lf%lf%lf%u",&r.readyP95,&r.peak.rgb,&r.peak.alpha,
                       &r.peak.display,&r.peak.temporal,&exact)!=6) return 2;
            r.profile=p; r.kernel=i; r.bitExact=exact!=0; r.validated=true;
        }
        std::printf("%u %u",stage,w);
        for(bool exact : {true,false}){
            q.exact=exact;
            for(unsigned scenario=0;scenario<5;scenario++){
                q.maxAuxBytes=scenario==1 || scenario==4?0:UINT64_MAX;
                unsigned shared=scenario==2?6400:scenario>=3?0:32768;
                auto best=chain::select(graph,length,q,rows,count,shared);
                std::printf(" %d",best?int(best->kernel):-1);
            }
        }
        std::puts("");
        ++n;
    }
    return n==4?0:3;
}
