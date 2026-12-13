#include "Circle.hpp"
#include <cassert>
#include <chrono>
#include <cstdio>
using namespace iae::damage;
int main(){
    for(int h=32;h<400;h++){
        int w=2*h+1;
        Plan src{},dst{};
        src.groups[0]={0,0,(w+15)/16,(h+15)/16};
        src.count=1;
        src.tiles=src.groups[0].r*src.groups[0].b;
        carve(src,w,h,true,dst);
        unsigned count=0;
        for(int y=0;y<h;y+=16) for(int x=0;x<w;x+=16){
            bool needed=false;
            for(int j=-2;j<=17;j++) for(int i=-2;i<=17;i++){
                int u=x+i-w/2,v=y+j-h/3,r=h*2/5;
                if(u*u+v*v>r*r) needed=true;
            }
            int hits=0;
            for(int i=0;i<dst.count;i++){
                auto q=dst.groups[i];
                hits+=q.x<=x/16 && x/16<q.r && q.y<=y/16 && y/16<q.b;
            }
            assert(hits==int(needed));
            count+=hits;
        }
        assert(count==dst.tiles);
    }
    std::puts("368 dimensions passed");
    for(int w=3840;w<=7680;w*=2){
        int h=w*9/16;
        State old{{w,h,1,1,1,1},0,{},true};
        Plan plans[200]{};
        for(int t=0;t<230;t++){
            int x=(t*11+w/8-33)%(w-w/2+1),y=t*3%(h-h/2+1);
            State now{old.key,unsigned(t),{x,y,x+w/2,y+h/2},true};
            if(t>=30 && !build(old,now,Change::AnimatedInterior,2,false,plans[t-30])) return 1;
            old=now;
        }
        auto start=std::chrono::steady_clock::now();
        unsigned long long sum=0;
        for(int i=0;i<10000;i++){
            Plan dst{};
            carve(plans[i%200],w,h,true,dst);
            sum+=dst.count+dst.tiles;
        }
        double us=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-start).count();
        std::printf("%d carve %.3f us checksum %llu\n",w,us/10000,sum);
    }
}
