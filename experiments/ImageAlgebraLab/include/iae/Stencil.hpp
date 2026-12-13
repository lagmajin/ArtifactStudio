#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <numeric>

namespace iae::stencil {
// Cold compilation. Caller supplies bounded scratch and a binary output stream.
struct Ratio {
    int n=1,d=1;
    static constexpr int cap=1<<24;
    bool set(std::int64_t a,std::int64_t b){
        if(b<=0) return false;
        auto g=std::gcd(a,b);
        a/=g; b/=g;
        if(a < -cap || a>cap || b>cap) return false;
        n=int(a); d=int(b); return true;
    }
    bool operator==(const Ratio&) const = default;
};
enum class Op { Input, Box, Disk, Shift, Add, Scale };
struct Node {
    Op op;
    const Node* a=nullptr;
    const Node* b=nullptr;
    int radius=0;
    int dx[3]{};
    Ratio weight{};
};
struct Tap { int x,y; Ratio k; };
struct Scratch {
    Tap taps[3][4096];
    int count[3],visits;
    bool expand(const Node* p,int c,int x,int y,Ratio k,int depth){
        if(!p || depth>32 || ++visits>16384) return false;
        auto visit=[&](const Node* child,int i,int j){
            return expand(child,c,i,j,k,depth+1);
        };
        switch(p->op){
        case Op::Input:
            for(int j=0;j<count[c];++j){
                auto& t=taps[c][j];
                if(t.x==x && t.y==y)
                    return t.k.set(1LL*t.k.n*k.d+1LL*k.n*t.k.d,1LL*k.d*t.k.d);
            }
            if(count[c]>=4096) return false;
            taps[c][count[c]++]={x,y,k};
            return true;
        case Op::Shift:
            return p->dx[c]>=-16 && p->dx[c]<=16 && visit(p->a,x+p->dx[c],y);
        case Op::Add:
            return visit(p->a,x,y) && visit(p->b,x,y);
        case Op::Scale:
            return k.set(1LL*k.n*p->weight.n,1LL*k.d*p->weight.d) && visit(p->a,x,y);
        case Op::Box: case Op::Disk:{
            int r=p->radius;
            if(r<0 || r>8) return false;
            auto inside=[&](int i,int j){return p->op==Op::Box || i*i+j*j<=r*r;};
            int size=0;
            for(int j=-r;j<=r;j++) for(int i=-r;i<=r;i++) size+=inside(i,j);
            if(!k.set(k.n,1LL*k.d*size)) return false;
            for(int j=-r;j<=r;j++) for(int i=-r;i<=r;i++)
                if(inside(i,j) && !visit(p->a,x+i,y+j)) return false;
            return true;
        }}
        return false;
    }
};
inline bool emit(const Node& root,Scratch& s,std::FILE* out){
    if(!out) return false;
    int l=0,r=0,t=0,b=0;
    for(int c=0;c<3;c++){
        s.visits=s.count[c]=0;
        if(!s.expand(&root,c,0,0,{},0)) return false;
        for(int j=0;j<s.count[c];++j){
            auto a=s.taps[c][j];
            if(!a.k.n) continue;
            l=std::min(l,a.x); r=std::max(r,a.x);
            t=std::min(t,a.y); b=std::max(b,a.y);
        }
    }
    int w=16+r-l,h=16+b-t;
    if(w*h>2048) return false;
    std::fprintf(out,"groupshared float4 buf[%d];\n"
        "[numthreads(16,16,1)] void GeneratedCS(GR){\n"
        "    for(uint n=lane;n<%d;n+=256)\n"
        "        buf[n]=src(int2(g.xy*16)+int2(n%%%d,n/%d)+int2(%d,%d));\n"
        "    GroupMemoryBarrierWithGroupSync();\n"
        "    if(any(id.xy>=Size)) return;\n"
        "    uint b=lane/16*%d+lane%%16;\n"
        "    precise float3 z=0;\n",w*h,w*h,w,w,l,t,w);
    for(int c=0;c<3;c++){
        char ch="rgb"[c];
        int group=0;
        for(int j=0;j<s.count[c];j++){
            auto k=s.taps[c][j].k;
            if(!k.n) continue;
            std::fprintf(out,"    precise float s%c%d=0;\n",ch,group);
            for(int i=j;i<s.count[c];i++){
                auto& a=s.taps[c][i];
                if(a.k!=k) continue;
                std::fprintf(out,"    s%c%d+=buf[b+%d].%c;\n",ch,group,(a.y-t)*w+a.x-l,ch);
                a.k.n=0;
            }
            std::fprintf(out,"    z.%c+=s%c%d*(%d.0/%d.0);\n",ch,ch,group++,k.n,k.d);
        }
    }
    std::fprintf(out,"    Output[id.xy]=float4(z,buf[b+%d].a);\n}\n",-t*w-l);
    return !std::ferror(out);
}
} // namespace iae::stencil
