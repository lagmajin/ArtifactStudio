#include "Scene.hpp"
#include "Tune.hpp"
#include <cstdio>
using namespace iae275;
#define CHECK(x) do{if(!(x)) throw std::runtime_error(#x);}while(false)
Job job(Scene& s){
    return {s.src.data(),s.mask.data(),s.flow.data(),s.b.data(),grade};
}
void moveScene(Scene& s,int frame){
    for(int y=0;y<s.h;++y){
        int i=y*s.w+(frame*7+y)%s.w;
        s.src[i]={{4,-.125f,.125f,.5f}};
        s.mask[i]=float(frame%5)*.25f;
        s.flow[i]={.5f,float(frame%9-4)};
    }
}
void tests(){
    std::vector<Trial> v{{{},"base",{10,10,10,10,10}},{{true},"new",{1,9.5,9.5,9.5,20}}};
    CHECK(select(v)==0);
    v[1].times[2]=8; CHECK(select(v)==0);
    v[1].times[3]=8; CHECK(select(v)==1);
    v[1].times[1]=0;
    try{select(v);CHECK(false);}catch(const std::invalid_argument&){}
    int frames=0;
    for(int w:{1,9,37,128}) for(int h:{1,19,65}){
        Scene s(w,h);
        for(std::string code:{"CM","CMBW","CMBGU","CMBWBGU","MM","BGU","WCM","CMBGUCM"}){
            auto t=tune(code,w,h,unlimited,job(s),s.a.data());
            for(int f=1;f<=12;++f){
                moveScene(s,f);
                s.run(code,false);
                t.render(job(s));
                s.verify();
                ++frames;
            }
        }
    }
    Scene s(64,128);
    size_t cap=64*16*38;
    auto t=tune("BGU",64,128,cap,job(s),s.a.data());
    CHECK(t.trials.size()==2);
    t.trials.push_back({{false,false,false,true},"forced-split"});
    t.winner=2;
    CHECK(t.render(job(s)).peak==cap);
    s.verify();
    auto bounded=tune("CMBW",64,128,cap,job(s),s.a.data());
    s.flow.back().y=85;
    auto before=s.b;
    try{bounded.render(job(s));CHECK(false);}catch(const std::length_error&){}
    CHECK(!std::memcmp(before.data(),s.b.data(),before.size()*sizeof(Pixel)));
    std::printf("%d validation frames passed\n",frames);
}
void bench(int w,int h){
    for(std::string code:{"CM","CMBGU","CMBWBGU"}){
        Scene s(w,h);
        auto t=tune(code,w,h,unlimited,job(s),s.a.data());
        for(auto& trial:t.trials) std::fprintf(stderr,"%d %s %s %.4f\n",w,code.c_str(),trial.name,trial.median());
        for(int f=1;f<=12;++f){
            moveScene(s,f);
            for(int k=0;k<2;++k){
                int mode=(f+k)%2;
                auto start=Clock::now();
                if(mode) t.render(job(s));
                else{
                    auto j=job(s); j.dst=s.a.data();
                    execute(code,w,h,j,unlimited);
                }
                double ms=elapsed(start);
                std::printf("%d,%s,%s,%.4f,%d,%d,%.6f\n",w,code.c_str(),t.trials[t.winner].name,t.calibrationMs,f,mode,ms);
            }
            s.verify();
            std::fflush(stdout);
        }
    }
}
int main(int argc,char** argv){
    if(argc==1) tests();
    else if(!std::strcmp(argv[1],"bench")){bench(1920,1080);bench(3840,2160);}
    else return 1;
}
