#include "Route.hpp"
#include <cassert>
#include <chrono>
#include <cstdio>
using namespace iae::damage;
int main(){
    Plan p{};
    p.groups[0]={0,0,100,1};
    p.count=1;p.tiles=100;
    assert(choose(p,95,false)==7 && choose(p,94,false)==5);
    assert(choose(p,100,true)==2);
    p.reset=true;
    assert(choose(p,100,false)==2);
    static Plan plans[200]{};
    State old{{7680,4320,1,1,1,1},0,{},true};
    for(int t=0;t<230;t++){
        int x=(11*t+927)%3841,y=3*t%2161;
        State now{old.key,unsigned(t),{x,y,x+3840,y+2160},true};
        if(t>=30 && !build(old,now,Change::AnimatedInterior,2,false,plans[t-30])) return 1;
        old=now;
    }
    unsigned sum=0;
    auto start=std::chrono::steady_clock::now();
    for(int i=0;i<1000000;i++) sum+=choose(plans[i%200],351,false);
    auto dt=std::chrono::duration<double,std::nano>(std::chrono::steady_clock::now()-start);
    std::printf("choose %.3f ns checksum %u\n",dt.count()/1000000,sum);
}
