#include <optional>
#include "Prepared.hpp"
#include "../phase295_304/Fixtures.hpp"
#include <omp.h>
using namespace iae305;
using namespace iae295;

void run(int w,int h,const char* code,Material mat,int r){
    Scene s(w,h);
    paint(s,mat,333,r);
    constexpr int threads=8;
    const bool mapped=std::string_view(code).find('W')!=std::string_view::npos;
    const int n=mapped?3:2;
    auto t=Clock::now();
    ReusableAccess dynamic(code,w,h,unlimited,threads);
    double setupDyn=millis(t);
    t=Clock::now();
    ReusableAccess fixed(code,w,h,unlimited,threads);
    std::optional<FrozenMap> map;
    if(mapped) map.emplace(w,h,s.flow,threads);
    double setupFix=millis(t);
    for(int f=0;f<=24;++f){
        for(int y=0;y<h;++y){
            int p=y*w+(f*17+y*19)%w;
            s.src[p]={{1.5f,.25f,-.0625f,.5f}};
            s.mask[p]=.75f;
        }
        // Independent full-frame reference on first and last input, plus the
        // original row implementation on all intermediate inputs.
        if(f==0||f==24) s.run(code,false);
        else renderBands(code,w,h,makeJob(s,s.a.data()),unlimited,threads);
        for(int k=0;k<n;++k){
            int mode=(f+k)%n;
            auto job=makeJob(s,s.b.data());
            BandResults result;
            auto start=Clock::now();
            if(mode==0) result=renderBands(code,w,h,job,unlimited,threads);
            if(mode==1) result=dynamic.run(job);
            if(mode==2){job.flow=nullptr;result=fixed.run(job,*map);}
            double ms=millis(start);
            s.verify();
            std::printf("%d,%s,%d,%d,%d,%d,%.6f,%.6f,%zu,%zu\n",w,code,int(mat),r,f,mode,
                mode==0?0:mode==1?setupDyn:setupFix,ms,result.pixelsBytes,
                mode==2?map->dataBytes():size_t(0));
            std::fflush(stdout);
        }
    }
}
int main(){
    omp_set_dynamic(0);
    int count=0;
#pragma omp parallel num_threads(8)
    {
#pragma omp single
        count=omp_get_num_threads();
    }
    require(count==8,"need 8 threads");
    std::puts("w,code,mat,r,frame,mode,setup,ms,bytes,snapshot");
    for(int w:{1920,3840}){
        int h=w*9/16;
        run(w,h,"CMBW",Sparse,4);
        run(w,h,"CMBWBGU",Dense,4);
        run(w,h,"CMBWBGU",Dark,4);
        run(w,h,"MCWUBWG",Stripes,19);
        run(w,h,"CMBGU",Sparse,4);
    }
}
