#pragma once
#include <algorithm>
#include <cstdint>

namespace iae::damage {
// Half-open pixel bounds. This planner supports a clamp-border stencil only.
struct Rect {
    int x,y,r,b;
    constexpr bool operator==(const Rect&) const = default;
    constexpr bool empty() const {return r<=x || b<=y;}
};
struct Key {
    int width,height;
    std::uint64_t source, backgroundRevision, effectRevision, targetEpoch;
    bool operator==(const Key&) const = default;
};
struct State {
    Key key;
    std::uint64_t frame;
    Rect panel;
    bool valid;
};
enum class Change { StaticInterior, AnimatedInterior, Global };
struct Plan {
    // Non-overlapping tile rectangles; adjacent equal spans are coalesced vertically.
    Rect groups[128];
    int count;
    unsigned tiles;
    bool reset;
};
inline bool available(const State& old,const State& now) noexcept {
    auto k=now.key;
    return old.valid && now.valid && old.key==k && k.source && k.backgroundRevision &&
           k.effectRevision && k.targetEpoch && now.frame>=old.frame && now.frame-old.frame<=1;
}
inline Rect intersect(Rect a,Rect b) noexcept {
    return {std::max(a.x,b.x),std::max(a.y,b.y),std::min(a.r,b.r),std::min(a.b,b.b)};
}
// No history mutation. Commit now only after successful rendering and synchronization.
// Elastic fallbacks always cover the entire surface. Invalid dimensions return false.
[[nodiscard]] inline bool build(const State& old,const State& now,Change change,
                                int radius,bool bounding,Plan& out,Rect extra={}) noexcept {
    out.count=0; out.tiles=0; out.reset=false;
    int w=now.key.width,h=now.key.height;
    if(w<=0 || h<=0 || w>65536 || h>65536 || radius<0 || radius>65536) return false;
    auto full=[&]{
        out.groups[0]={0,0,(w+15)/16,(h+15)/16};
        out.count=1;
        out.tiles=unsigned(out.groups[0].r*out.groups[0].b);
        out.reset=true;
        return true;
    };
    if(!available(old,now) || change==Change::Global) return full();
    if(change!=Change::StaticInterior && change!=Change::AnimatedInterior) return full();
    Rect bounds{0,0,w,h};
    Rect a=intersect(old.panel,bounds),b=intersect(now.panel,bounds);
    extra=intersect(extra,bounds);
    bool unchanged=a==b && (change==Change::StaticInterior || old.frame==now.frame);
    if(unchanged && extra.empty()) return true;
    Rect dirty[9]{};
    int n=0;
    auto add=[&](Rect p){
        if(p.empty()) return;
        dirty[n++]={std::max(0,p.x-radius)/16,std::max(0,p.y-radius)/16,
                    (std::min(w,p.r+radius)+15)/16,(std::min(h,p.b+radius)+15)/16};
    };
    auto difference=[&](Rect x,Rect y){
        Rect c=intersect(x,y);
        if(c.empty()){add(x);return;}
        add({x.x,x.y,x.r,c.y}); add({x.x,c.b,x.r,x.b});
        add({x.x,c.y,c.x,c.b}); add({c.r,c.y,x.r,c.b});
    };
    add(extra);
    if(!unchanged){
        if(bounding || change==Change::AnimatedInterior){add(a); add(b);}
        else {difference(a,b); difference(b,a);}
    }
    if(!n) return true;
    if(bounding){
        auto u=dirty[0];
        for(int i=1;i<n;++i){
            auto v=dirty[i];
            u={std::min(u.x,v.x),std::min(u.y,v.y),std::max(u.r,v.r),std::max(u.b,v.b)};
        }
        out.groups[0]=u; out.count=1; out.tiles=unsigned((u.r-u.x)*(u.b-u.y));
        return true;
    }
    int ys[18]{};
    for(int i=0;i<n;i++){ys[2*i]=dirty[i].y;ys[2*i+1]=dirty[i].b;}
    std::sort(ys,ys+2*n);
    std::sort(dirty,dirty+n,[](Rect u,Rect v){return u.x<v.x;});
    for(int k=1;k<2*n;++k){
        int y=ys[k-1],end=ys[k];
        if(y==end) continue;
        int i=0;
        while(i<n){
            Rect span=dirty[i++];
            if(span.y>y || span.b<=y) continue;
            span.y=y; span.b=end;
            while(i<n && dirty[i].x<=span.r){
                Rect next=dirty[i++];
                if(next.y<=y && next.b>y) span.r=std::max(span.r,next.r);
            }
            out.tiles+=unsigned((span.r-span.x)*(end-y));
            bool merged=false;
            for(int j=0;j<out.count;++j){
                auto& prior=out.groups[j];
                if(prior.x==span.x && prior.r==span.r && prior.b==y){
                    prior.b=end; merged=true; break;
                }
            }
            if(!merged){
                if(out.count==128) return full();
                out.groups[out.count++]=span;
            }
        }
    }
    return true;
}
}
