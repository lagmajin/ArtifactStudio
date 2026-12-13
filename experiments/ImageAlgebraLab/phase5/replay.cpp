#include "Schedule.hpp"
#include <cstdio>
#include <cstring>
#include <initializer_list>
using namespace iae::temporal;

int main(){
    const char* labels[]={"tile","joint","basis","ring3","ring2"};
    for(unsigned r=0;r<8;r++){
        unsigned w;
        char tag[24];
        if(scanf_s("%u %23s",&w,tag,24u)!=2) return 1;
        Cost c[5]{};
        for(auto& v:c){
            unsigned m;
            if(scanf_s("%lf%lf%lf%lf%u",&v.missMean,&v.hitMean,&v.missP95,&v.hitP95,&m)!=5) return 2;
            v.measured=m==1;
        }
        bool rigid=std::strcmp(tag,"joint")==0;
        bool compact=std::strcmp(tag,"compact")==0;
        const auto frame=16ull*w*(w*9/16);
        Problem p{{w,w*9/16,1,0,0},rigid,!rigid,true,true,true,3*frame,1,1,33.33};
        Choice best;
        for(unsigned n:{1u,2u,10u,60u}){
            if(compact && n!=10) continue;
            p.frames=n;
            std::printf("%u %s n=%u",w,tag,n);
            for(unsigned planes:{0u,1u,2u,3u}){
                p.spareBytes=planes*frame;
                if(!schedule(p,c,best)) return 3;
                std::printf(" %s",labels[unsigned(best.method)]);
            }
            std::puts("");
        }
        if(compact){
            p.pointHistory=false;
            if(!schedule(p,c,best)||best.method!=Method::Tile) return 4;
            p.pointHistory=true;
            p.exclusiveQueue=false;
            if(!schedule(p,c,best)||best.method!=Method::Tile) return 5;
            p.exclusiveQueue=true;
            p.typedReadWrite=false;
            if(!schedule(p,c,best)||best.method!=Method::Tile) return 6;
        }
        if(rigid){
            p.key.warp=1;
            if(!schedule(p,c,best)||best.method!=Method::Tile) return 7;
            p.key.warp=0;
            p.timeVaryingColor=true;
            if(!schedule(p,c,best)||best.method!=Method::Tile) return 8;
        }
        p.limitMs=.0001;
        if(schedule(p,c,best)) return 9;
    }
}
