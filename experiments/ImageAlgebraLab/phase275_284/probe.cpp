#include "Planner.hpp"
#include <chrono>
#include <cstdio>
#include <cstring>
#include <random>
using namespace iae275;
#define CHECK(x) do{ if(!(x)) throw std::runtime_error(#x); }while(false)
constexpr size_t unlimited=std::numeric_limits<size_t>::max();
constexpr Grade grade{{{1.25f,-.125f,0,.25f},{.25f,.75f,0,-.125f},{0,.5f,.625f,.0625f}}};

struct Scene {
    int w,h;
    Buffer src,a,b;
    std::vector<float> mask;
    std::vector<Offset> flow;
    Scene(int x,int y):w(x),h(y),src(w*h),a(w*h),b(w*h),mask(w*h),flow(w*h){
        std::mt19937 gen(275);
        for(int i=0;i<w*h;++i){
            float alpha=float(gen()%17)/16;
            src[i]={{(i%41==0?16.f:.25f)*alpha,-.125f*alpha,float(gen()%16)/16*alpha,alpha}};
            mask[i]=i%3?float(gen()%17)/16:float(i%2);
            flow[i]={float(i%7)-3.25f,float(i%17-8)/2};
        }
    }
    Plan run(const std::string& code,bool fuse,size_t budget=unlimited){
        Job j{src.data(),mask.data(),flow.data(),fuse?b.data():a.data(),grade};
        return execute(code,w,h,j,budget,fuse);
    }
    void verify(){CHECK(!std::memcmp(a.data(),b.data(),a.size()*sizeof(Pixel)));}
};

// Independent enumeration of every cut pattern for short chains.
void oracle(const std::string& s,int w,int h,int r,size_t cap){
    std::pair<int,size_t> best{999,unlimited};
    for(unsigned bits=0;bits<(1u<<(s.size()-1));++bits){
        int total=0,begin=0,rows=0;
        bool valid=true;
        for(int i=0;i<int(s.size());++i){
            if(i+1<int(s.size()) && !(bits&(1u<<i))) continue;
            auto part=s.substr(begin,i+1-begin);
            begin=i+1;
            int need=0;
            if(part=="CMBW") need=10+std::min(h,2*r+2);
            else if(part=="CMB") need=10;
            else if(part=="BGU") need=38;
            else if(part=="B"||part=="G"||part=="U"){need=h;++total;}
            else if(part!="W" && part.find_first_not_of("CM")!=part.npos){valid=false;break;}
            rows=std::max(rows,need);
            ++total;
        }
        size_t bytes=size_t(rows+(bits?h:0))*w*16;
        if(valid && bytes<=cap) best=std::min(best,std::make_pair(total,bytes));
    }
    try{
        auto plan=compile(s,w,h,r,cap);
        CHECK(std::make_pair(plan.passes,plan.peak)==best);
    }catch(const std::length_error&){CHECK(best.first==999);}
}
void tests(){
    std::mt19937 gen(284);
    int count=0;
    for(int i=0;i<1000;++i){
        std::string s;
        int n=1+gen()%10;
        while(n--) s+="CMBGUW"[gen()%6];
        if(i%3==0) s="CMBGU"+s.substr(0,5);
        if(i%3==1) s="CMBW"+s.substr(0,6);
        int h=1+gen()%96;
        for(size_t cap:{size_t(0),size_t(h*31*16),size_t(gen()%200)*31*16,unlimited}){
            oracle(s,31,h,gen()%(h+1),cap);
            ++count;
        }
    }
    int frames=0;
    for(int w:{1,17,64,113}) for(int h:{1,7,19,67}){
        Scene scene(w,h);
        for(int t=0;t<48;++t){
            std::string s=std::array<std::string,8>{"CMBW","BGU","CMBGU","CMBWBGU","MCCMM","CMB","WCM","CMBWCMBW"}[t%8];
            if(t>=24) s+="CMWBGU"[gen()%6];
            scene.flow.back().y=float(t%11)-5.25f;
            scene.run(s,false);
            auto p=scene.run(s,true);
            scene.verify();
            scene.run(s,true,p.peak);
            scene.verify();
            ++frames;
        }
    }
    // Small images can make the monolithic ring more expensive than a split.
    CHECK(compile("CMBGU",32,64,0,unlimited).steps.front()=="CM");
    CHECK(compile("CMBW",16,2,1,4*16*16).passes==4);
    Scene s(64,64);
    auto before=s.b;
    try{s.run("BGU",true,38*64*16-1);CHECK(false);}catch(const std::length_error&){}
    s.flow.back().x=std::numeric_limits<float>::infinity();
    for(auto code:{"", "CZ", "CMBW"}){
        try{s.run(code,true);CHECK(false);}catch(const std::invalid_argument&){}
    }
    CHECK(!std::memcmp(before.data(),s.b.data(),before.size()*sizeof(Pixel)));
    std::printf("oracle=%d frames=%d\n",count,frames);
}
void bench(int w,int h){
    Scene scene(w,h);
    for(std::string code:{"CMBGU","CMBWBGU","CMBW"}){
        for(int j=0;j<=12;++j){
            for(int k=0;k<2;++k){
                bool fused=(k+j)%2;
                auto start=std::chrono::steady_clock::now();
                auto p=scene.run(code,fused);
                double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
                std::string steps;
                for(auto& step:p.steps) steps+=step+" ";
                if(j) std::printf("%d,%s,%d,%d,%s,%zu,%.6f\n",w,code.c_str(),j,int(fused),steps.c_str(),p.peak,ms);
            }
            scene.verify();
            std::fflush(stdout);
        }
    }
}
int main(int argc,char** argv){
    if(argc==1) tests();
    else if(!std::strcmp(argv[1],"bench")){bench(1920,1080);bench(3840,2160);}
    else return 1;
}
