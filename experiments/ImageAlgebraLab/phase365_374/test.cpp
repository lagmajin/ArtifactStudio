// phase365_374 CPU study: error of the 3D LUT sampling variants and formats.
//
// The GPU probe measures the time; this program measures what the variants can
// lose before any GPU is involved:
//   - interpolation: fp32 trilinear vs tetrahedral (both on the fp32 table)
//   - hardware-like weights: trilinear with 8-bit fixed point fractions
//   - table formats: RGBA8 and RGBA16F quantization against the fp32 table
// Ground truth is the continuous LUT function evaluated in double, so the error
// includes the 33x33x33 table discretization that every variant shares. The
// second error column isolates the interpolation by comparing against fp64
// trilinear of the same table.
#include "Lut.hpp"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <vector>
using namespace iae::lut;

struct Stats { double max=0, squares=0; long long n=0; };
static void add(Stats& s,double v){ if(v>s.max)s.max=v; s.squares+=v*v; s.n++; }
static double rms(const Stats& s){ return s.n?std::sqrt(s.squares/double(s.n)):0; }

// Round to the nearest representable half and back. Subnormals collapse to
// zero: the LUT values of this study are not that small.
static float quantizeHalf(float v){
    unsigned f;std::memcpy(&f,&v,4);
    unsigned sign=f&0x80000000u,exp=(f>>23)&0xffu,mant=f&0x7fffffu;
    if(exp==0xff)return v;
    int e=int(exp)-127;
    if(e>15)return sign?-65504.f:65504.f;
    if(e<-14)return sign?-0.f:0.f;
    unsigned h=sign|(unsigned(e+15)<<23)|(mant&~0x1fffu);
    unsigned rem=mant&0x1fffu;
    if(rem>0x1000||(rem==0x1000&&(h&0x2000)))h+=0x2000;
    std::memcpy(&f,&h,4);
    return v;
}

// fp64 trilinear on the double table, the interpolation reference.
static void trilinear64(const double* t,int n,double x,double y,double z,double out[3]){
    auto cl=[](double v){return v<0?0:(v>1?1:v);};
    double tx=cl(x)*(n-1),ty=cl(y)*(n-1),tz=cl(z)*(n-1);
    int x0=int(tx),y0=int(ty),z0=int(tz);
    int x1=x0+1<n?x0+1:n-1,y1=y0+1<n?y0+1:n-1,z1=z0+1<n?z0+1:n-1;
    double fx=tx-x0,fy=ty-y0,fz=tz-z0;
    auto at=[&](int a,int b,int c,int ch){return t[((size_t(c)*n+b)*n+a)*4+ch];};
    for(int ch=0;ch<3;ch++){
        double c00=at(x0,y0,z0,ch)+(at(x1,y0,z0,ch)-at(x0,y0,z0,ch))*fx;
        double c10=at(x0,y1,z0,ch)+(at(x1,y1,z0,ch)-at(x0,y1,z0,ch))*fx;
        double c01=at(x0,y0,z1,ch)+(at(x1,y0,z1,ch)-at(x0,y0,z1,ch))*fx;
        double c11=at(x0,y1,z1,ch)+(at(x1,y1,z1,ch)-at(x0,y1,z1,ch))*fx;
        double c0=c00+(c10-c00)*fy,c1=c01+(c11-c01)*fy;
        out[ch]=c0+(c1-c0)*fz;
    }
}

static double halton(int i,int base){
    double f=1,r=0;
    while(i){ f/=base; r+=f*(i%base); i/=base; }
    return r;
}

static int code8(V3 c){
    return int(std::lround(double(c.x)*255))<<16|
           int(std::lround(double(c.y)*255))<<8|
           int(std::lround(double(c.z)*255));
}

int main(){
    const int n=kSize,cells=n*n*n;
    std::vector<float> t32(size_t(cells)*4);
    std::vector<float> t8(size_t(cells)*4),t16(size_t(cells)*4);
    std::vector<double> t64(size_t(cells)*4);
    for(int b=0;b<n;b++)for(int g=0;g<n;g++)for(int r=0;r<n;r++){
        double v[3];continuous(double(r)/(n-1),double(g)/(n-1),double(b)/(n-1),v);
        size_t i=(size_t(b)*n+g)*n+r;
        for(int ch=0;ch<3;ch++){
            t64[i*4+ch]=v[ch];
            t32[i*4+ch]=float(v[ch]);
            t8[i*4+ch]=quantize8(float(v[ch]));
            t16[i*4+ch]=quantizeHalf(float(v[ch]));
        }
        t64[i*4+3]=1;t32[i*4+3]=t8[i*4+3]=t16[i*4+3]=1;
    }
    // Sample points: a Halton set plus every texel centre.
    std::vector<V3> samples;
    for(int s=0;s<100000;s++)
        samples.push_back({float(halton(s+1,2)),float(halton(s+1,3)),float(halton(s+1,5))});
    for(int b=0;b<n;b++)for(int g=0;g<n;g++)for(int r=0;r<n;r++)
        samples.push_back({float(r)/(n-1),float(g)/(n-1),float(b)/(n-1)});

    struct Variant { const char* name; V3 (*fn)(const float*,int,V3); const float* table; };
    Variant variants[]={
        {"fp32 trilinear",trilinear,t32.data()},
        {"tetrahedral",tetrahedral,t32.data()},
        {"fixed8 weights",[](const float* t,int m,V3 c){return trilinearFixedWeights(t,m,c,8);},t32.data()},
        {"RGBA8 table",trilinear,t8.data()},
        {"RGBA16F table",trilinear,t16.data()},
    };
    bool ok=true;
    std::printf("%-16s %10s %10s %14s %14s\n","variant","max","rms","max vs fp64","rms vs fp64");
    for(const Variant& v:variants){
        Stats truth,interp;
        for(const V3& c:samples){
            double ref[3],refInterp[3];
            continuous(c.x,c.y,c.z,ref);
            trilinear64(t64.data(),n,c.x,c.y,c.z,refInterp);
            V3 got=v.fn(v.table,n,c);
            float g[3]={got.x,got.y,got.z};
            for(int ch=0;ch<3;ch++){
                add(truth,std::abs(double(g[ch])-ref[ch]));
                add(interp,std::abs(double(g[ch])-refInterp[ch]));
            }
        }
        std::printf("%-16s %10.3e %10.3e %14.3e %14.3e\n",v.name,truth.max,rms(truth),
                    interp.max,rms(interp));
        ok=ok&&truth.n>0&&std::isfinite(truth.max);
    }
    // Texel centres must reproduce the table exactly: the interpolation is
    // exact on its own lattice.
    double corner=0;
    for(int b=0;b<n;b++)for(int g=0;g<n;g++)for(int r=0;r<n;r++){
        V3 c={float(r)/(n-1),float(g)/(n-1),float(b)/(n-1)};
        V3 a=trilinear(t32.data(),n,c),d=tetrahedral(t32.data(),n,c);
        size_t i=(size_t(b)*n+g)*n+r;
        corner=std::max({corner,double(std::abs(a.x-t32[i*4])),double(std::abs(a.y-t32[i*4+1])),
                         double(std::abs(a.z-t32[i*4+2])),double(std::abs(d.x-t32[i*4])),
                         double(std::abs(d.y-t32[i*4+1])),double(std::abs(d.z-t32[i*4+2]))});
    }
    std::printf("texel centre max error %.3e\n",corner);
    ok=ok&&corner<1e-6;
    // Banding: count distinct 8-bit output codes along two ramps.
    for(bool grey: {true,false}){
        const char* names[3]={"trilinear","tetrahedral","RGBA8 table"};
        std::vector<int> codes[3];
        for(int s=0;s<4096;s++){
            float t=float(s)/4095;
            V3 c=grey?V3{t,t,t}:V3{t,std::sqrt(t),t*t};
            V3 out[3]={trilinear(t32.data(),n,c),tetrahedral(t32.data(),n,c),
                       trilinear(t8.data(),n,c)};
            for(int k=0;k<3;k++)codes[k].push_back(code8(out[k]));
        }
        std::printf("banding %-4s ramp: ",grey?"grey":"warm");
        for(int k=0;k<3;k++){
            std::sort(codes[k].begin(),codes[k].end());
            codes[k].erase(std::unique(codes[k].begin(),codes[k].end()),codes[k].end());
            std::printf("%s %zu%s",names[k],codes[k].size(),k<2?" / ":"\n");
        }
    }
    // Order: the LUT before the grade vs after it. The two orders differ by
    // design; this records by how much so the GPU order experiment can be read.
    {
        auto gradeF=[](V3 c){return V3{c.x*1.02f+0.01f,c.y-0.005f,c.z*0.98f+0.02f};};
        Stats order;
        for(const V3& c:samples){
            V3 a=gradeF(trilinear(t32.data(),n,c));
            V3 b=trilinear(t32.data(),n,gradeF(c));
            add(order,std::abs(double(a.x)-b.x));
            add(order,std::abs(double(a.y)-b.y));
            add(order,std::abs(double(a.z)-b.z));
        }
        std::printf("order grade(LUT) vs LUT(grade): max %.3e rms %.3e\n",order.max,rms(order));
    }
    // Monotonicity along each axis: a negative step means the LUT folds an axis.
    {
        double worst=1e9;
        for(int b=0;b<n;b++)for(int g=0;g<n;g++)for(int r=0;r<n;r++){
            size_t i=(size_t(b)*n+g)*n+r;
            if(r+1<n)worst=std::min(worst,double(t32[i*4+4]-t32[i*4]));
            if(g+1<n)worst=std::min(worst,double(t32[i*4+1+size_t(n)*4]-t32[i*4+1]));
            if(b+1<n)worst=std::min(worst,double(t32[i*4+2+size_t(n)*n*4]-t32[i*4+2]));
        }
        std::printf("monotone min step %.3e\n",worst);
        ok=ok&&worst>=-1e-7;
    }
    // CPU cost indicator only: this does not predict the GPU cost.
    const int reps=2000000;
    for(const Variant& v:variants){
        auto start=std::chrono::steady_clock::now();
        V3 acc{};
        for(int i=0;i<reps;i++){
            V3 c=samples[size_t(i)%samples.size()];
            V3 o=v.fn(v.table,n,c);
            acc.x+=o.x;acc.y+=o.y;acc.z+=o.z;
        }
        double ns=std::chrono::duration<double,std::nano>(std::chrono::steady_clock::now()-start).count()/reps;
        std::printf("cpu %-16s %7.2f ns/sample (%.3f)\n",v.name,ns,double(acc.x));
    }
    std::printf("%s\n",ok?"PASS":"FAIL");
    return ok?0:1;
}
