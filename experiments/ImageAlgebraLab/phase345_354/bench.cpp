#include "Patch.hpp"
#include "../phase295_304/Fixtures.hpp"
#include <omp.h>
using namespace iae345;
using namespace iae295;

void measure(int w,int h,int side,int count){
    const char* code="CMBWBGU";
    Scene s(w,h);
    paint(s,Stripes,353,4);
    auto a=makeJob(s,s.a.data()),b=makeJob(s,s.b.data());
    a.flow=b.flow=nullptr;
    auto map=std::make_shared<FrozenMap>(w,h,s.flow,8);
    Delta rows(code,w,h,unlimited,8);
    auto start=Clock::now();
    PatchStream patch(code,w,h,unlimited,8,map);
    double setup=millis(start);
    for(int f=0;f<=count;++f){
        int x=side==w?0:w/2-side/2+f;
        int y=side==w?0:h/2-side/2+f;
        Rect r{x,y,std::min(x+side,w),std::min(y+side,h)};
        for(int j=r.t;j<r.b;++j) for(int i=r.l;i<r.r;++i)
            s.src[j*w+i]={{float((f+1)%8),.125f,-.5f,.75f}};
        Edit edit{};edit.base=f;edit.next=f+1;
        edit.source.push_back({r.t,r.b-1});
        double times[2]{};
        PatchUpdate info;
        Update row;
        for(int j=0;j<2;++j){
            int mode=(j+f)%2;
            auto t=Clock::now();
            if(mode) info=patch.run(b,f,f+1,r,{},unlimited);
            else row=rows.run(a,edit,map);
            times[mode]=millis(t);
        }
        s.verify();
        if(f) require(info.local,"patch unexpectedly disabled");
        std::printf("%d,%d,%d,%.6f,%.6f,%.6f,%d,%zu,%zu\n",w,side,f,setup,times[0],times[1],
                    row.rendered,info.write.area(),info.work.area());
        std::fflush(stdout);
    }
}
int main(){
    omp_set_dynamic(0);
    std::puts("w,side,frame,setup,rows_ms,patch_ms,rows,write,work");
    for(int s:{1,16,64,128,256,512,1024,3840}) measure(3840,2160,s,24);
}
