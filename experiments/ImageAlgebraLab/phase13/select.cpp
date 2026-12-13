#include <iae/StoragePlan.hpp>
#include <cassert>
#include <cstdio>
#include <limits>
using namespace iae::storage;
static_assert(bytes(Format::LocalRGB,257,131)==4*257*131+32*17*9);
static_assert(bytes(Format::LocalRGB,7680,4320)==136857600);

int main(){
    Profile p{3840,2160,1,1,1};
    Request q{{p,1,1},{1./1024,1./1048576,1./255,.000103},UINT64_MAX,false};
    Measurement row{p,Format::LocalRGB,1,1,2,{},true,false};
    Prepared cache{q.source,row.format};
    auto test=[&]{return choose(q,&row,1,&cache,1);};
    assert(test().p95==1);
    cache.source.identity++;
    assert(test().build);
    cache.source=q.source;
    cache.source.revision++;
    assert(test().build && test().p95==2);
    row.buildAndRunP95=0;
    assert(!test().row);
    cache.source=q.source;
    row.peak.rgb=std::numeric_limits<double>::quiet_NaN();
    assert(!test().row);
    row.peak={};
    q.maxAuxBytes=0;
    assert(!test().row);
    q.maxAuxBytes=UINT64_MAX;
    q.exact=true;
    assert(!test().row);
    q.exact=false;
    row.profile.graph++;
    assert(!test().row);
    unsigned scene,w;
    unsigned cases=0;
    while(scanf_s("%u%u",&scene,&w)==2){
        p={w,w*9/16,1,1,scene+1};
        q.source={p,1,1};
        Measurement table[6]{};
        Prepared all[6]{};
        for(unsigned i=0;i<6;++i){
            auto& r=table[i];
            unsigned format;
            if(scanf_s("%u%lf%lf%lf%lf%lf%lf",&format,&r.readyP95,&r.buildAndRunP95,
                &r.peak.rgb,&r.peak.alpha,&r.peak.display,&r.peak.temporal)!=7) return 2;
            r.profile=p;
            r.format=Format(format);
            r.kernel=i;
            r.validated=true;
            r.bitExact=i==0;
            all[i]={q.source,r.format};
        }
        auto cold=choose(q,table,6);
        auto warm=choose(q,table,6,all,6);
        q.maxAuxBytes=bytes(Format::LocalRGB,w,p.height);
        auto limited=choose(q,table,6,all,6);
        q.maxAuxBytes=UINT64_MAX;
        q.exact=true;
        auto exact=choose(q,table,6,all,6);
        q.exact=false;
        assert(cold.row && warm.row && limited.row && exact.row==table);
        std::printf("%u %u %u %u %u\n",scene,w,cold.row->kernel,warm.row->kernel,limited.row->kernel);
        ++cases;
    }
    return cases==6?0:3;
}
