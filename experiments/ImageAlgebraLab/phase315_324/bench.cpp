#include "Bands.hpp"
#include "../phase295_304/Fixtures.hpp"
#ifdef _OPENMP
#include <omp.h>
#endif
using namespace iae305;
using namespace iae295;

void measure(int w,int h,const char* code,Material material,int radius){
    Scene s(w,h);
    paint(s,material,323,radius);
    auto job=makeJob(s,s.b.data());
    int counts[]={1,2,4,8};
    for(int f=0;f<=12;++f){
        for(int y=0;y<h;++y){
            int p=y*w+(y+13*f)%w;
            s.src[p]={{.25f,.125f,-.25f,.5f}};
            s.mask[p]=.875f;
        }
        s.run(code,false);
        for(int j=0;j<4;++j){
            int bands=counts[(j+f)%4];
            auto start=Clock::now();
            auto r=renderBands(code,w,h,job,unlimited,bands);
            double ms=millis(start);
            s.verify();
            std::printf("%d,%s,%d,%d,%d,%d,%zu,%zu,%.6f\n",w,code,int(material),radius,f,
                        bands,r.pixelsBytes,r.stageRows,ms);
            std::fflush(stdout);
        }
    }
}
int main(){
#ifdef _OPENMP
    omp_set_dynamic(0);
    for(int i:{1,2,4,8}){
        int n=0;
#pragma omp parallel num_threads(i)
        {
#pragma omp single
            n=omp_get_num_threads();
        }
        require(n==i,"insufficient OpenMP workers");
    }
#else
    throw std::runtime_error("requires OpenMP");
#endif
    std::puts("w,code,material,radius,frame,bands,bytes,rows,ms");
    for(int w:{1920,3840}){
        int h=w*9/16;
        measure(w,h,"CMBGU",Sparse,4);
        measure(w,h,"CMBWBGU",Dense,4);
        measure(w,h,"CMBWBGU",Dark,4);
        measure(w,h,"MCWUBWG",Stripes,19);
        measure(w,h,"BGUCM",Gradient,4);
        measure(w,h,"CMBW",Sparse,4);
    }
}
