#include <iae/Damage.hpp>
#include <cassert>
#include <cstdio>
#include <chrono>

using namespace iae::damage;
static unsigned seed=0x33445566;
int nextInt(int n){
    seed=seed*1664525u+1013904223u;
    return int((seed>>8)%unsigned(n));
}
bool contains(Rect p,int x,int y){return x>=p.x && x<p.r && y>=p.y && y<p.b;}
int main(){
    Plan plan;
    State old{{95,97,1,1,1,1},10,{0,0,66,75},true},now=old;
    for(unsigned i=0;i<9;i++){
        auto altered=now;
        switch(i){
        case 0: altered.valid=false;break;
        case 1: altered.frame+=2;break;
        case 2: --altered.frame;break;
        case 3: ++altered.key.effectRevision;break;
        case 4: ++altered.key.targetEpoch;break;
        case 5: ++altered.key.source;break;
        case 6: ++altered.key.backgroundRevision;break;
        case 7: ++altered.key.width;break;
        case 8: ++altered.key.height;break;
        }
        assert(build(old,altered,Change::StaticInterior,2,false,plan) && plan.reset);
    }
    assert(build(old,now,Change::AnimatedInterior,2,false,plan) && !plan.count);
    assert(!build(old,now,Change::AnimatedInterior,-1,false,plan));
    now.frame++;
    constexpr int cases=20000;
    for(int i=0;i<cases;i++){
        int w=1+nextInt(97),h=1+nextInt(97),radius=nextInt(10);
        old.key.width=now.key.width=w; old.key.height=now.key.height=h;
        auto rect=[&]{
            int x=nextInt(w+32)-16,y=nextInt(h+32)-16;
            return Rect{x,y,x+nextInt(w+5),y+nextInt(h+5)};
        };
        old.panel=rect(); now.panel=rect();
        auto change=i%2?Change::StaticInterior:Change::AnimatedInterior;
        bool expected[7][7]{};
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            bool a=contains(old.panel,x,y),b=contains(now.panel,x,y);
            if(change==Change::StaticInterior?a!=b:a||b){
                for(int v=std::max(0,y-radius)/16;v<=std::min(h-1,y+radius)/16;v++)
                    for(int u=std::max(0,x-radius)/16;u<=std::min(w-1,x+radius)/16;u++)
                        expected[v][u]=true;
            }
        }
        for(int bounding=0;bounding<=1;bounding++){
            assert(build(old,now,change,radius,bounding!=0,plan));
            bool actual[7][7]{};
            unsigned tiles=0;
            for(int j=0;j<plan.count;j++){
                auto q=plan.groups[j];
                assert(q.x>=0 && q.y>=0 && q.r<=(w+15)/16 && q.b<=(h+15)/16 && !q.empty());
                for(int v=q.y;v<q.b;v++) for(int u=q.x;u<q.r;u++){
                    assert(!actual[v][u]);actual[v][u]=true;tiles++;
                }
            }
            assert(plan.tiles==tiles);
            for(int y=0;y<7;y++) for(int x=0;x<7;x++){
                assert(!expected[y][x] || actual[y][x]);
                if(!bounding) assert(expected[y][x]==actual[y][x]);
            }
        }
    }
    std::printf("passed %d cases x 2 plans and invalidation checks\n",cases);
    old.key=now.key={7680,4320,1,1,1,1};
    unsigned long long sum=0;
    constexpr int iterations=500000;
    auto begin=std::chrono::steady_clock::now();
    for(int i=0;i<iterations;i++){
        int x=i%3800,y=i%2100;
        old.panel={x,y,x+3840,y+2160};
        now.panel={x+11,y+3,x+3851,y+2163};
        if(!build(old,now,Change::StaticInterior,2,false,plan)) return 2;
        sum+=plan.tiles+plan.count;
    }
    auto ns=std::chrono::duration<double,std::nano>(std::chrono::steady_clock::now()-begin).count();
    std::printf("build static 8K %.2f ns/plan checksum %llu\n",ns/iterations,sum);
}
