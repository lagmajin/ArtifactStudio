#pragma once
// 3D LUT sampling variants, mirroring phase365_374_fifth_stage_lut/FusedFifth.hlsl.
//
// The table layout is ((z*n+y)*n+x)*4, the same as the GPU probe. Coordinates
// are clamped to [0,1] like the HLSL saturate.
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace iae::lut {
constexpr int kSize=33;

struct V3 { float x,y,z; };

inline float clamp01(float v){return v<0.f?0.f:(v>1.f?1.f:v);}

inline V3 load(const float* t,int n,int x,int y,int z){
    const float* p=t+(size_t(z)*n+y)*size_t(n)*4+size_t(x)*4;
    return {p[0],p[1],p[2]};
}

inline V3 lerp3(V3 a,V3 b,float f){
    return {a.x+(b.x-a.x)*f,a.y+(b.y-a.y)*f,a.z+(b.z-a.z)*f};
}

// Manual trilinear: eight corner reads, fractional weights in fp32.
inline V3 trilinear(const float* t,int n,V3 c){
    float tx=clamp01(c.x)*float(n-1);
    float ty=clamp01(c.y)*float(n-1);
    float tz=clamp01(c.z)*float(n-1);
    int x0=int(std::floor(tx)),y0=int(std::floor(ty)),z0=int(std::floor(tz));
    int x1=x0+1<n?x0+1:n-1,y1=y0+1<n?y0+1:n-1,z1=z0+1<n?z0+1:n-1;
    float fx=tx-float(x0),fy=ty-float(y0),fz=tz-float(z0);
    V3 c00=lerp3(load(t,n,x0,y0,z0),load(t,n,x1,y0,z0),fx);
    V3 c10=lerp3(load(t,n,x0,y1,z0),load(t,n,x1,y1,z0),fx);
    V3 c01=lerp3(load(t,n,x0,y0,z1),load(t,n,x1,y0,z1),fx);
    V3 c11=lerp3(load(t,n,x0,y1,z1),load(t,n,x1,y1,z1),fx);
    return lerp3(lerp3(c00,c10,fy),lerp3(c01,c11,fy),fz);
}

// Tetrahedral: four corner reads chosen by the sorted fraction order.
inline V3 tetrahedral(const float* t,int n,V3 c){
    float tx=clamp01(c.x)*float(n-1);
    float ty=clamp01(c.y)*float(n-1);
    float tz=clamp01(c.z)*float(n-1);
    int x0=int(std::floor(tx)),y0=int(std::floor(ty)),z0=int(std::floor(tz));
    int x1=x0+1<n?x0+1:n-1,y1=y0+1<n?y0+1:n-1,z1=z0+1<n?z0+1:n-1;
    float fx=tx-float(x0),fy=ty-float(y0),fz=tz-float(z0);
    V3 c000=load(t,n,x0,y0,z0),c111=load(t,n,x1,y1,z1);
    float f1,f2,f3;
    int ax1,ay1,az1,ax2,ay2,az2;
    if(fx>=fy){
        if(fy>=fz){f1=fx;f2=fy;f3=fz;ax1=1;ay1=0;az1=0;ax2=1;ay2=1;az2=0;}
        else if(fx>=fz){f1=fx;f2=fz;f3=fy;ax1=1;ay1=0;az1=0;ax2=1;ay2=0;az2=1;}
        else{f1=fz;f2=fx;f3=fy;ax1=0;ay1=0;az1=1;ax2=1;ay2=0;az2=1;}
    }else{
        if(fx>=fz){f1=fy;f2=fx;f3=fz;ax1=0;ay1=1;az1=0;ax2=1;ay2=1;az2=0;}
        else if(fy>=fz){f1=fy;f2=fz;f3=fx;ax1=0;ay1=1;az1=0;ax2=0;ay2=1;az2=1;}
        else{f1=fz;f2=fy;f3=fx;ax1=0;ay1=0;az1=1;ax2=0;ay2=1;az2=1;}
    }
    V3 c1=load(t,n,std::min(x0+ax1,x1),std::min(y0+ay1,y1),std::min(z0+az1,z1));
    V3 c2=load(t,n,std::min(x0+ax2,x1),std::min(y0+ay2,y1),std::min(z0+az2,z1));
    V3 r{(1-f1)*c000.x,(1-f1)*c000.y,(1-f1)*c000.z};
    r.x+=(f1-f2)*c1.x;r.y+=(f1-f2)*c1.y;r.z+=(f1-f2)*c1.z;
    r.x+=(f2-f3)*c2.x;r.y+=(f2-f3)*c2.y;r.z+=(f2-f3)*c2.z;
    r.x+=f3*c111.x;r.y+=f3*c111.y;r.z+=f3*c111.z;
    return r;
}

// Trilinear with the fractional weights rounded to a fixed point grid, which
// models the limited subtexel precision of texture filtering hardware. The
// corner selection and the table reads are unchanged.
inline V3 trilinearFixedWeights(const float* t,int n,V3 c,int bits){
    float tx=clamp01(c.x)*float(n-1);
    float ty=clamp01(c.y)*float(n-1);
    float tz=clamp01(c.z)*float(n-1);
    int x0=int(std::floor(tx)),y0=int(std::floor(ty)),z0=int(std::floor(tz));
    int x1=x0+1<n?x0+1:n-1,y1=y0+1<n?y0+1:n-1,z1=z0+1<n?z0+1:n-1;
    float scale=float(1<<bits);
    float fx=std::round((tx-float(x0))*scale)/scale;
    float fy=std::round((ty-float(y0))*scale)/scale;
    float fz=std::round((tz-float(z0))*scale)/scale;
    V3 c00=lerp3(load(t,n,x0,y0,z0),load(t,n,x1,y0,z0),fx);
    V3 c10=lerp3(load(t,n,x0,y1,z0),load(t,n,x1,y1,z0),fx);
    V3 c01=lerp3(load(t,n,x0,y0,z1),load(t,n,x1,y0,z1),fx);
    V3 c11=lerp3(load(t,n,x0,y1,z1),load(t,n,x1,y1,z1),fx);
    return lerp3(lerp3(c00,c10,fy),lerp3(c01,c11,fy),fz);
}

// The continuous function the table samples: smooth per channel contrast,
// then a tint. Evaluated in double so it can serve as the ground truth.
inline void continuous(double r,double g,double b,double out[3]){
    auto s=[](double v){return v<0.5?2*v*v:1-2*(1-v)*(1-v);};
    double sr=s(r),sg=s(g),sb=s(b);
    out[0]=sr*0.90+sg*0.07+sb*0.03;
    out[1]=sr*0.04+sg*0.92+sb*0.02;
    out[2]=sr*0.02+sg*0.06+sb*0.88;
}

inline float quantize8(float v){return float(std::lround(double(v)*255.0))/255.f;}

} // namespace iae::lut
