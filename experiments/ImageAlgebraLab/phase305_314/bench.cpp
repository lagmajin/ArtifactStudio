#include "Rows.hpp"
#include "../phase295_304/Fixtures.hpp"
#include "../phase295_304/Predict.hpp"
using namespace iae305;
using namespace iae295;

void measure(int w,int h,const char* code,Material material,int r,int count){
    Scene s(w,h);
    paint(s,material,310,r);
    Rows plan(code,w,h,unlimited);
    auto option=choose(code,w,h,r,unlimited).winner();
    for(int frame=0;frame<=count;++frame){
        for(int y=0;y<h;++y){
            int i=y*w+(frame*13+y)%w;
            s.src[i]={{.1f,-.5f,4.f,.5f}};
            s.mask[i]=.75f;
        }
        s.run(code,false);
        for(int k=0;k<3;++k){
            int mode=(k+frame)%3;
            auto start=Clock::now();
            auto j=makeJob(s,s.b.data());
            size_t bytes=0;
            if(mode==0) bytes=render(code,w,h,j,unlimited,option).peak;
            if(mode==1) bytes=Rows(code,w,h,unlimited).run(j);
            if(mode==2) bytes=plan.run(j);
            double ms=millis(start);
            s.verify();
            std::printf("%d,%s,%d,%d,%d,%d,%.6f,%zu,%d\n",w,code,int(material),r,frame,mode,ms,bytes,plan.warpRows());
            std::fflush(stdout);
        }
    }
}

int main(){
    std::puts("width,code,material,radius,frame,mode,ms,bytes,warp_rows");
    for(int w:{1920,3840}){
        int h=w*9/16;
        measure(w,h,"CMBGU",Sparse,4,12);
        measure(w,h,"CMBWBGU",Dense,4,12);
        measure(w,h,"CMBWBGU",Dark,4,12);
        measure(w,h,"MCWUBWG",Stripes,19,12);
        measure(w,h,"BGUCM",Gradient,4,12);
        measure(w,h,"CMBW",Sparse,4,12);
    }
}
