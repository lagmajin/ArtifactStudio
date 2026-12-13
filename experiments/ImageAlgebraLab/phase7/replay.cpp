#include "TilePlan.hpp"
#include <cstdio>
#include <cstring>
using namespace iae::adaptive;
int main(){
    for(unsigned batch=0;batch<10;batch++){
        unsigned scene,w,formula;
        if(scanf_s("%u%u%u",&scene,&w,&formula)!=3) return 1;
        Option rows[10]{};
        char labels[10][24]{};
        for(unsigned i=0;i<10;i++){
            unsigned storage,req,match;
            auto& c=rows[i].measured;
            auto& e=c.errors;
            if(scanf_s("%23s%u%u%u%lf%lf%lf%lf%lf%lf%lf",labels[i],24u,&storage,&req,&match,
                       &e.rgb,&e.alpha,&e.display,&e.dtRgb,&e.dtAlpha,&c.p95,&c.mean)!=11) return 2;
            c.storage=Storage(storage);
            rows[i].need=Requirement(req);
            e.identical=match!=0;
        }
        Key k{w,w*9/16,42,9,scene},old=k;
        old.sourceRevision--;
        Assets assets{k,&k,formula?&k:nullptr,&k,false};
        std::printf("%u %u %u",scene,w,formula);
        for(unsigned i=0;i<6;i++){
            auto a=assets;
            if(i==4) a.preserveAlpha=true;
            if(i==5) a.map=a.formula=a.half=nullptr;
            Tier tier=i==0?Tier::Exact:i==1?Tier::Reassociate:i==3?Tier::Preview:Tier::Detail;
            int id=pick(rows,10,k,a,tier,false);
            if(id<0 || rows[id].need==Requirement::Unsafe) return 3;
            if(i==0 && !rows[id].measured.errors.identical) return 4;
            std::printf(" %s",labels[id]);
        }
        std::puts("");
        // Artificially cheap stale metadata must be ineligible.
        for(auto& r:rows) if(r.need!=Requirement::Plain) r.measured.p95=.000001;
        assets.map=assets.formula=assets.half=&old;
        int chosen=pick(rows,10,k,assets,Tier::Preview,false);
        if(chosen<0 || rows[chosen].need!=Requirement::Plain) return 5;
        if(pick(rows,10,old,assets,Tier::Preview,false)!=-1) return 6;
        assets.half=&k;
        chosen=pick(rows,10,k,assets,Tier::Preview,false);
        if(chosen<0 || rows[chosen].need!=Requirement::Plain) return 7;
    }
}
