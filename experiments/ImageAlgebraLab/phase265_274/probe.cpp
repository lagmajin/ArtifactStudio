#include "Fusion.hpp"
#include <chrono>
#include <cstdio>
#include <cstring>
#include <limits>
#include <random>
using namespace iae265;
#define REQUIRE(x) do {if(!(x)) throw std::runtime_error("failed: " #x);}while(false)
constexpr Grade grade{{{1.25f,-.125f,0,.25f},{.25f,.75f,0,-.125f},{0,.5f,.625f,.0625f}}};
struct Scene {
    int w,h;
    Buffer src,a,b;
    std::vector<float> mask;
    std::vector<Offset> d;
    Scene(int x,int y):w(x),h(y),src(w*h),a(src.size()),b(src.size()),mask(src.size()),d(src.size()){}
    void fill(int frame,int r){
        std::mt19937 gen(265+frame);
        for(int i=0;i<w*h;++i){
            int x=i%w,y=i/w;
            float alpha=float(gen()%257)/256;
            src[i]={{float(gen()%8192)/1024*alpha,-.25f*alpha,float(x==w/2)*alpha,alpha}};
            mask[i]=frame%3==0 ? float((x+y)%2) : frame%3==1 ? float(gen()%1025)/1024 : 1.f;
            d[i]={float((x+frame)%37-18)*.375f,float((y+frame+x)%17-8)*r/8.f};
        }
    }
    Job job(Buffer& out){return {src.data(),mask.data(),d.data(),out.data(),grade};}
    void verify(){ REQUIRE(std::memcmp(a.data(),b.data(),a.size()*sizeof(Pixel))==0); }
};
void test(){
    int n=0;
    for(int w:{1,7,16,33,127}) for(int h:{1,2,8,9,16,31,67}) for(int r:{0,1,4,12}){
        Scene s(w,h);
        Full full(w,h);
        Streamed stream(w,h,r);
        for(int f=0;f<12;++f){
            s.fill(f,stream.r);
            if(f==0) for(auto& d:s.d) d={0,0};
            if(f==1) for(auto& d:s.d) d={-1e20f,float(-stream.r)};
            full.run(s.job(s.a));
            REQUIRE(stream.run(s.job(s.b)));
            s.verify(); ++n;
        }
        s.d.back().y=stream.r+.25f;
        full.run(s.job(s.a));
        REQUIRE(!stream.run(s.job(s.b)));
        s.verify();
        s.d.back().x=std::numeric_limits<float>::quiet_NaN();
        bool caught=false;
        try {stream.run(s.job(s.b));} catch(const std::invalid_argument&){caught=true;}
        REQUIRE(caught);
        s.verify();
    }
    std::printf("%d bounded, 140 fallback, 140 invalid\n",n);
}
void bench(int w,int h){
    Scene s(w,h);
    s.fill(1,4);
    Full full(w,h);
    Streamed stream(w,h,4);
    for(int j=0;j<=12;++j){
        for(int k=0;k<2;++k){
            int mode=(j+k)%2;
            auto start=std::chrono::steady_clock::now();
            if(mode) REQUIRE(stream.run(s.job(s.b)));
            else full.run(s.job(s.a));
            double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
            if(j) std::printf("%d,%d,%d,%.6f\n",w,j,mode,ms);
        }
        s.verify();
        std::fflush(stdout);
    }
}
int main(int argc,char** argv){
    if(argc==1) test();
    else if(!std::strcmp(argv[1],"bench")){bench(1920,1080);bench(3840,2160);}
    else if(!std::strcmp(argv[1],"oracle")){
        Scene s(51,39);
        Streamed stream(s.w,s.h,4);
        FILE* f=std::fopen("vectors.bin","wb"); REQUIRE(f);
        for(int t=0;t<12;++t){
            s.fill(t,4);
            REQUIRE(stream.run(s.job(s.b)));
            auto save=[&](auto& v){REQUIRE(std::fwrite(v.data(),sizeof(v[0]),v.size(),f)==v.size());};
            save(s.src); save(s.mask); save(s.d); save(s.b);
        }
        REQUIRE(!std::fclose(f));
    } else return 1;
}
