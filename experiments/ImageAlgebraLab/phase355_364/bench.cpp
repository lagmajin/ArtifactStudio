#include "Adaptive.hpp"
#include "../phase295_304/Fixtures.hpp"
#include <omp.h>
using namespace iae355;
using namespace iae295;

void sizeTest(int w){
    int h=w*9/16;
    constexpr int workers=8;
    Scene s(w,h);
    paint(s,Gradient,362,4);
    auto map=std::make_shared<FrozenMap>(w,h,s.flow,workers);
    std::vector<Offset>{}.swap(s.flow);
    auto a=makeJob(s,s.a.data()),b=makeJob(s,s.b.data());
    a.flow=b.flow=nullptr;
    auto code="CMBWBGU";
    Delta rows(code,w,h,unlimited,workers);
    Adaptive adaptive(code,w,h,unlimited,workers,map);
    int revision=0;
    for(int kind:{0,1,2,3,4,5,6}){
        for(int f=kind==0?0:1;f<=24;++f){
            Notice edit{};edit.base=revision;edit.next=++revision;
            Edit base{};base.base=edit.base;base.next=edit.next;
            auto touch=[&](Rect r,bool clear=false){
                edit.source.push_back(r);
                base.source.push_back({r.t,r.b-1});
                for(int y=r.t;y<r.b;++y) for(int x=r.l;x<r.r;++x)
                    s.src[y*w+x]={{clear?0.f:float(1+revision%9),.25f,-.5f,.75f}};
            };
            int x=w/3+f,y=h/4+f;
            if(kind==0) touch({x,y,x+64,y+64});
            if(kind==1){
                auto pos=[&](int i){
                    int u=(i%2?3*w/4:w/8),v=(i%2?2*h/3:h/8);
                    return Rect{u,v,u+48,v+48};
                };
                touch(pos(f-1),true); touch(pos(f));
            }
            if(kind==2) touch({x,y,x+97,y+321});
            if(kind==3) touch({0,y,w,y+12});
            if(kind==4) touch({x,y,x+900,y+900});
            if(kind==5) touch({0,0,w,h});
            if(kind==6){
                for(int i=0;i<5;++i){
                    int u=w*(i+1)/7+f,v=h*(i+1)/7;
                    touch({u,v,u+12,v+12});
                }
            }
            Frame info;
            double ms[2]{};
            for(int i=0;i<2;++i){
                int k=(f+i)%2;
                auto start=Clock::now();
                if(k) info=adaptive.run(b,edit);
                else rows.run(a,base,map);
                ms[k]=millis(start);
            }
            s.verify();
            if(kind==5) require(!info.rectangles,"full edit");
            std::printf("%d,%d,%d,%.6f,%.6f,%zu,%zu,%zu,%zu,%zu\n",w,kind,f,ms[0],ms[1],
                info.rectangles,info.workPixels,info.writePixels,info.extraBytes,adaptive.retainedBytes());
            std::fflush(stdout);
        }
    }
}
int main(){
    omp_set_dynamic(0);
    std::puts("w,case,frame,rows,auto,rectangles,work,write,extra,retained");
    sizeTest(3840);
    sizeTest(7680);
}
