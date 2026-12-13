#include <iae/CoveredDamage.hpp>
#include <cassert>
#include <cstdio>

using namespace iae::damage;
static unsigned seed=0x431245;
int sample(int n){
    seed=1664525u*seed+1013904223u;
    return int((seed>>8)%unsigned(n));
}
bool inside(Rect r,int x,int y){
    return r.x<=x && x<r.r && r.y<=y && y<r.b;
}
int main(){
    for(int i=0;i<20000;i++){
        int w=1+sample(97), h=1+sample(97), radius=sample(10);
        auto rect=[&](){
            int x=sample(w+32)-16,y=sample(h+32)-16;
            return Rect{x,y,x+sample(w+1),y+sample(h+1)};
        };
        State old{{w,h,1,1,1,1},7,rect(),true}, now=old;
        now.frame++;
        now.panel=rect();
        if(i%7==0) old.panel=now.panel={};
        int a=sample(w+32)-16,b=sample(w+32)-16;
        float alpha=i%4<2?1.f:.999f;
        Change change=i%2?Change::StaticInterior:Change::AnimatedInterior;
        Plan p;
        assert(buildWipe(old,now,change,radius,a,b,alpha,p));
        bool expected[7][7]{}, actual[7][7]{};
        for(int y=0;y<h;y++) for(int x=0;x<w;x++){
            bool before=inside(old.panel,x,y),after=inside(now.panel,x,y);
            bool lower=i%2?before!=after:before||after;
            if((x<a)==(x<b) && (!lower || (x<a && alpha==1.f))) continue;
            for(int v=std::max(0,y-radius)/16;v<=std::min(y+radius,h-1)/16;v++)
                for(int u=std::max(0,x-radius)/16;u<=std::min(x+radius,w-1)/16;u++)
                    expected[v][u]=true;
        }
        unsigned tiles=0;
        for(int j=0;j<p.count;j++){
            auto q=p.groups[j];
            assert(!q.empty() && q.x>=0 && q.y>=0 && q.r<=(w+15)/16 && q.b<=(h+15)/16);
            for(int y=q.y;y<q.b;y++) for(int x=q.x;x<q.r;x++){
                assert(!actual[y][x]);
                actual[y][x]=true;
                tiles++;
            }
        }
        assert(tiles==p.tiles);
        for(int y=0;y<7;y++) for(int x=0;x<7;x++) assert(expected[y][x]==actual[y][x]);
    }
    std::puts("passed 20000 wipe cases");
}
