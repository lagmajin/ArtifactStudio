#include "Precision.hpp"
#include <cstdio>
#include <initializer_list>
using namespace iae::relaxed;
int main() {
    for(unsigned batch=0;batch<2;batch++){
        unsigned w;
        if(scanf_s("%u",&w)!=1) return 1;
        Candidate p[9]{};
        char names[9][24]{};
        for(unsigned i=0;i<9;i++){
            auto& e=p[i].errors;
            unsigned storage,match;
            if(scanf_s("%23s %u %u %lf %lf %lf %lf %lf %lf %lf",names[i],24u,&storage,
                       &match,&e.rgb,&e.alpha,&e.display,&e.dtRgb,&e.dtAlpha,&p[i].p95,&p[i].mean)!=10) return 2;
            e.identical=match==1;
            p[i].storage=Storage(storage);
        }
        for(unsigned tier=0;tier<5;tier++){
            std::printf("%u %u",w,tier);
            for(unsigned mask:{1u,3u,2u}){
                Request q{Tier(tier),bool(mask&1),bool(mask&2),true,true,63.73};
                int id=iae::relaxed::select(p,9,q);
                std::printf(" %s",id<0?"none":names[id]);
                if(mask!=2 && id<0) return 3;
                if(tier==0 && mask==2 && id>=0) return 4;
                q.sameProfile=false;
                if(iae::relaxed::select(p,9,q)>=0) return 5;
                q.sameProfile=true;
                q.inputAbsPeak=4097;
                if(iae::relaxed::select(p,9,q)>=0) return 6;
            }
            std::puts("");
        }
        Candidate reuse[9]{};
        unsigned intervals[9]{};
        char labels[9][24]{};
        for(unsigned i=0;i<9;i++){
            unsigned source;
            double p95,mean;
            if(scanf_s("%23s %u %u %lf %lf",labels[i],24u,&source,&intervals[i],&p95,&mean)!=5 || source>=9) return 10;
            reuse[i]=p[source];
            reuse[i].p95=p95;
            reuse[i].mean=mean;
            if(intervals[i]) reuse[i].storage=Storage::Convert;
        }
        for(unsigned period=1;period<=4;period++) {
            Candidate choices[9]{};
            for(unsigned i=0;i<9;i++) if(!intervals[i] || intervals[i]==period) choices[i]=reuse[i];
            Request q{Tier::Preview,true,false,true,true,63.73};
            int tail=iae::relaxed::select(choices,9,q);
            q.favorMean=true;
            int avg=iae::relaxed::select(choices,9,q);
            if(tail<0 || avg<0) return 11;
            std::printf("reuse %u %u mean=%s p95=%s\n",w,period,labels[avg],labels[tail]);
        }
    }
    Evidence bad{0,0,0,0,0,true};
    bad.dtRgb=.5;
    if(fits(bad,Tier::Draft)) return 7;
    bad.dtRgb=0;
    bad.alpha=.01;
    if(fits(bad,Tier::Draft)) return 8;
    bad.alpha=0;
    bad.display=std::numeric_limits<double>::quiet_NaN();
    if(fits(bad,Tier::Draft)) return 9;
}
