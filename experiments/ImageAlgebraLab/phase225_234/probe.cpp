#include "Pipeline.hpp"
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <numeric>
#include <random>
using namespace iae225;
using Clock=std::chrono::steady_clock;
void check(bool ok){if(!ok) std::abort();}
void fill(Buffer& a,int w,int h,int mode,unsigned seed){
    std::mt19937 gen(seed);
    for(int y=0;y<h;++y) for(int x=0;x<w;++x){
        float alpha=float(gen()%257)/256;
        float v=mode==0?.75f:8.f;
        if(mode==1 && (x<w/3 || x>=2*w/3 || y<h/3 || y>=2*h/3)) v=.5f;
        Pixel p{};
        for(int c=0;c<3;++c) p.c[c]=v*alpha*(float(gen()%4096)/4096);
        p.c[3]=alpha;
        if(mode==3) p={{x==0 && y==h-1?128.f:0.f,-.25f,-0.f,0.f}};
        if(mode==4) p={{std::nextafter(1.f,2.f),1.f,std::nextafter(1.f,0.f),1.f}};
        if(mode==5) p={{0,0,0,0}};
        if(mode==6) p={{2.f,float((y+seed)%19==0)*128.f,0,1}};
        if(mode==7) p={{float((y+seed)%23==0)*256.f,-2.f,0,.5f}};
        a[y*w+x]=p;
    }
}
void compare(const Buffer& a,const Buffer& b,int w,int mode){
    if(!std::memcmp(a.data(),b.data(),a.size()*sizeof(Pixel))) return;
    for(size_t i=0;i<a.size();++i) if(std::memcmp(&a[i],&b[i],sizeof(Pixel))){
        std::fprintf(stderr,"mismatch w=%d mode=%d x=%zu y=%zu\n",w,mode,i%w,i/w);
        std::abort();
    }
}
void tests(){
    int frames=0;
    for(int w:{1,2,4,8,9,16,31,129}) for(int h:{1,2,3,4,5,8,9,10,12,13,19,41,67}){
        Buffer a(w*h),out(w*h),ref(w*h);
        Stream ring(w,h);
        Reference base(w,h);
        for(int j=0;j<16;++j){
            int mode=(j*5+2)%8;
            fill(a,w,h,mode,j);
            base.run(a.data(),ref.data());
            ring.run<true>(a.data(),out.data());
            compare(out,ref,w,mode);
            std::fill(out.begin(),out.end(),Pixel{{99,99,99,99}});
            ring.run<false>(a.data(),out.data());
            compare(out,ref,w,mode);
            ++frames;
        }
    }
    std::printf("verified %d frames, two candidates\n",frames);
}
void benchmark(int w,int h){
    Buffer a(size_t(w)*h),out(a.size()),ref(a.size());
    Stream ring(w,h);
    Reference base(w,h);
    for(int mode=0;mode<3;++mode){
        fill(a,w,h,mode,225);
        auto run=[&](int i){
            if(i==0) base.run(a.data(),ref.data());
            if(i==1) ring.run<false>(a.data(),out.data());
            if(i==2) ring.run<true>(a.data(),out.data());
        };
        run(0);
        for(int i:{1,2}) {run(i);compare(out,ref,w,mode);}
        for(int j=0;j<12;++j) for(int k=0;k<3;++k){
            int i=(j+k)%3;
            auto t=Clock::now();
            run(i);
            double ms=std::chrono::duration<double,std::milli>(Clock::now()-t).count();
            compare(out,ref,w,mode);
            std::printf("%d,%d,%d,%d,%.6f\n",w,mode,j,i,ms);
            std::fflush(stdout);
        }
    }
}
int main(int argc,char** argv){
    if(argc==1){tests();return 0;}
    if(!std::strcmp(argv[1],"bench")){benchmark(1920,1080);benchmark(3840,2160);return 0;}
    check(argc==5 && !std::strcmp(argv[1],"oracle"));
    int w=std::atoi(argv[2]),h=std::atoi(argv[3]);
    check(w>0 && h>0 && w<=7680 && h<=4320);
    Buffer a(size_t(w)*h),out(a.size());
    auto* f=std::fopen(argv[4],"rb");check(f);
    check(std::fread(a.data(),sizeof(Pixel),a.size(),f)==a.size());
    std::fclose(f);
    Stream ring(w,h);
    for(int i=0;i<2;++i){
        if(i) ring.run<true>(a.data(),out.data());
        else ring.run<false>(a.data(),out.data());
        auto* file=std::fopen(i?"skip.bin":"ring.bin","wb");check(file);
        check(std::fwrite(out.data(),sizeof(Pixel),out.size(),file)==out.size());
        check(!std::fclose(file));
    }
}
