#pragma once
#include "../phase275_284/Scene.hpp"
#include "../phase275_284/Tune.hpp"
#include <cstdio>
namespace iae295 {
using namespace iae275;
inline void require(bool ok,const char* what){
    if(!ok) throw std::runtime_error(what);
}
enum Material { Dark, Sparse, Dense, Stripes, Gradient };
inline void paint(Scene& scene, Material mat, unsigned seed, int radius=4){
    std::mt19937 rng(seed);
    for(int y=0;y<scene.h;++y) for(int x=0;x<scene.w;++x){
        int i=y*scene.w+x;
        float a=(rng()%257)/256.f;
        float v=(rng()%1024)/1024.f;
        float p=.25f*v;
        switch(mat){
        case Dark: break;
        case Sparse:
            if(x>scene.w/3 && x<scene.w/2 && y>scene.h/4 && y<scene.h/2) p=24*v;
            break;
        case Dense: p=32*v;break;
        case Stripes: if((x+5*y+seed)%67<3) p=36*v; break;
        case Gradient: p=(x+1)*6.f/scene.w; break;
        }
        scene.src[i]={{p*a,-.15f*v*a,.25f*a,a}};
        scene.mask[i]=(x%53==0)?0.f:.5f+.5f*v;
        scene.flow[i]={float(x%17-8)*.25f,float((x+y)%33-16)*radius/16.f};
    }
}
inline Job makeJob(Scene& s,Pixel* dst){
    return {s.src.data(),s.mask.data(),s.flow.data(),dst,grade};
}
inline double millis(Clock::time_point start){
    double t=elapsed(start);
    require(std::isfinite(t)&&t>0,"clock");
    return t;
}
}
