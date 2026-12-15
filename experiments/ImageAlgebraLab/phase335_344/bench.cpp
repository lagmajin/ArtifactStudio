#include "Delta.hpp"
#include "../phase295_304/Fixtures.hpp"
#include <omp.h>
using namespace iae335;
using namespace iae295;

void measure(int w,int h,const std::string& code,int kind,bool fixed){
    Scene s(w,h);
    paint(s,Stripes,343,4);
    auto a=makeJob(s,s.a.data()),b=makeJob(s,s.b.data());
    constexpr int workers=8;
    ReusableAccess full(code,w,h,unlimited,workers);
    Delta delta(code,w,h,unlimited,workers);
    std::shared_ptr<const FrozenMap> map;
    if(fixed){
        map=std::make_shared<FrozenMap>(w,h,s.flow,workers);
        a.flow=b.flow=nullptr;
    }
    for(int f=0;f<=24;++f){
        Edit edit{};edit.base=f;edit.next=f+1;
        auto rect=[&](int x,int y,int side){
            int last=std::min(h,y+side);
            for(int j=y;j<last;++j)
                for(int i=x;i<std::min(w,x+side);++i)
                    s.src[j*w+i]={{float((f+1)%8),.25f,-.1f,.5f}};
            edit.source.push_back({y,last-1});
        };
        int x=w/3+f*5,y=h/3+f*2;
        if(kind==1) rect(x,y,1);
        if(kind==2) rect(x,y,64);
        if(kind==3) for(int i=0;i<4;++i) rect(x+20*i,h/9+i*h/4+f,8);
        if(kind==4) rect(0,0,w);
        if(kind==5){
            s.flow[y*w+x]={.75f,-16.f};
            edit.flow.push_back({y,y});
        }
        if(kind==6){
            s.mask[y*w+x]=.125f;
            edit.mask.push_back({y,y});
        }
        double times[2]{};
        Update info;
        for(int k=0;k<2;++k){
            int mode=(f+k)%2;
            auto start=Clock::now();
            if(mode) info=delta.run(b,edit,map);
            else if(map) full.run(a,*map);
            else full.run(a);
            times[mode]=millis(start);
        }
        s.verify();
        std::printf("%d,%s,%d,%d,%d,%.8f,%.8f,%d,%d,%d,%zu,%zu\n",w,code.c_str(),kind,int(fixed),f,
                    times[0],times[1],info.affected,info.rendered,info.bands.workers,
                    info.bands.stageRows,delta.retainedBytes());
        std::fflush(stdout);
    }
}
int main(){
    omp_set_dynamic(0);
    std::puts("w,code,kind,fixed,frame,full,delta,affected,rendered,workers,rows,retained");
    for(int w:{1920,3840}){
        int h=w*9/16;
        for(int k:{0,1,2,3,4,6}) measure(w,h,"CMBWBGU",k,true);
        for(int k:{2,5}) measure(w,h,"CMBWBGU",k,false);
        measure(w,h,"CMBGU",2,false);
    }
}
