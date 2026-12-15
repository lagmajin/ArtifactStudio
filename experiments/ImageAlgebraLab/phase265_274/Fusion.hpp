#pragma once
#include "../phase225_234/Pipeline.hpp"
#include <cmath>
#include <stdexcept>

namespace iae265 {
using namespace iae225;
struct Offset {float x,y;};
struct Grade {
    float m[3][4];
    Pixel operator()(Pixel p) const {
        Pixel q=p;
        for(int i=0;i<3;++i)
            q.c[i]=((m[i][0]*p.c[0]+m[i][1]*p.c[1])+m[i][2]*p.c[2])+m[i][3]*p.c[3];
        return q;
    }
};
inline Pixel mix(Pixel a,Pixel b,float t){
    for(int i=0;i<4;++i) a.c[i]=a.c[i]+t*(b.c[i]-a.c[i]);
    return a;
}
inline int dimension(int n){
    if(n<1 || n>16384) throw std::invalid_argument("dimension");
    return n;
}

// All images are contiguous and disjoint. Flow is an inverse map in pixels.
// Each path includes the same preflight for finite coordinates and bound checks.
struct Job {
    const Pixel* src;
    const float* mask;
    const Offset* flow;
    Pixel* dst;
    Grade grade;
    bool check(int w,int h,int radius) const {
        bool bounded=true;
        for(int i=0;i<w*h;++i){
            auto d=flow[i];
            if(!std::isfinite(d.x)||!std::isfinite(d.y)) throw std::invalid_argument("flow");
            if(std::abs(d.y)>radius) bounded=false;
        }
        return bounded;
    }
    void prepare(int y,int w,Pixel* out) const {
        for(int x=0;x<w;++x){
            int i=y*w+x;
            Pixel p=grade(src[i]);
            for(float& c:p.c) c*=mask[i];
            out[x]=p;
        }
    }
    void warp(int y,int w,int h,const Pixel* image,int lines) const {
        for(int x=0;x<w;++x){
            auto d=flow[y*w+x];
            float u=std::clamp(x+d.x,0.f,float(w-1));
            float v=std::clamp(y+d.y,0.f,float(h-1));
            int a=int(u),b=std::min(a+1,w-1),r=int(v);
            const Pixel* s=image+(r%lines)*w;
            const Pixel* t=image+(std::min(r+1,h-1)%lines)*w;
            dst[y*w+x]=mix(mix(s[a],s[b],u-a),mix(t[a],t[b],u-a),v-r);
        }
    }
};

struct Full {
    int w,h;
    Buffer a,b;
    Full(int x,int y):w(dimension(x)),h(dimension(y)),a(size_t(w)*h),b(a.size()){}
    void run(const Job& j,bool checked=false){
        if(!checked) j.check(w,h,h);
        for(int y=0;y<h;++y) j.prepare(y,w,a.data()+y*w);
        for(int y=0;y<h;++y) horizontal<0>(a.data()+y*w,b.data()+y*w,w);
        for(int y=0;y<h;++y){
            const Pixel* rows[9];
            for(int k=0;k<9;++k) rows[k]=b.data()+edge(y+k-4,h)*w;
            vertical<0>(rows,nullptr,a.data()+y*w,w);
        }
        for(int y=0;y<h;++y) j.warp(y,w,h,a.data(),h);
    }
};

struct Streamed {
    int w,h,r,lines;
    Buffer mem;
    Streamed(int x,int y,int radius):w(dimension(x)),h(dimension(y)),
        r(std::clamp(radius,0,h)),lines(std::min(h,2*r+2)),mem(size_t(w)*(10+lines)){}
    // Return false if the displacement requires full-frame storage.
    bool run(const Job& j){
        if(!j.check(w,h,r)){
            Full(w,h).run(j,true);
            return false;
        }
        Pixel* blurred=mem.data()+10*w;
        auto row=[&](int i){return mem.data()+(1+i%9)*w;};
        int next=0;
        for(int t=0;t<h+4;++t){
            if(t<h){
                j.prepare(t,w,mem.data());
                horizontal<0>(mem.data(),row(t),w);
            }
            if(t<4) continue;
            int y=t-4;
            const Pixel* rows[9];
            for(int k=0;k<9;++k) rows[k]=row(edge(y+k-4,h));
            vertical<0>(rows,nullptr,blurred+(y%lines)*w,w);
            while(next<h && std::min(next+r+1,h-1)<=y){
                j.warp(next,w,h,blurred,lines);
                ++next;
            }
        }
        return true;
    }
};
}
