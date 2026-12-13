#include <iae/StoragePlan.hpp>
#include <cstdio>
using namespace iae::storage;
int main(){
    unsigned scene,w;
    unsigned count=0;
    while(scanf_s("%u%u",&scene,&w)==2){
        Profile profile{w,w*9/16,1,14,scene+1};
        Request request{{profile,1,1},{1./1024,0,1./255,.000103},0,false};
        Measurement candidates[4]{};
        for(unsigned i=0;i<4;++i){
            auto& c=candidates[i];
            unsigned exact;
            if(scanf_s("%lf%lf%lf%lf%lf%u",&c.readyP95,&c.peak.rgb,&c.peak.alpha,
                       &c.peak.display,&c.peak.temporal,&exact)!=6) return 2;
            c.kernel=i;
            c.profile=profile;
            c.format=Format::Original;
            c.validated=true;
            c.bitExact=exact!=0;
        }
        auto relaxed=choose(request,candidates,4);
        request.exact=true;
        auto exact=choose(request,candidates,4);
        if(!exact.row || !relaxed.row) return 3;
        std::printf("%u %u %u %u\n",scene,w,exact.row->kernel,relaxed.row->kernel);
        ++count;
    }
    return count==6?0:4;
}
