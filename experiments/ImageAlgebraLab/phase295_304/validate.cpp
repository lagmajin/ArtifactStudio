#include "Predict.hpp"
#include "Fixtures.hpp"
using namespace iae295;

void run(int w,int h,Material mat,const char* code,int r,int repeat){
    Scene s(w,h);
    paint(s,mat,977+w+int(mat),r);
    // No brightness scan. The reported choice is frozen before timing.
    auto options=choose(code,w,h,r,unlimited);
    double us=0;
    size_t checksum=0;
    for(int batch=0;batch<5;++batch){
        auto start=Clock::now();
        for(int j=0;j<200;++j){
            auto a=choose(code,w,h,r,unlimited-j);
            checksum+=a.winner().peak+a.count;
        }
        double t=millis(start)*5;
        if(!batch||t<us) us=t;
    }
    require(checksum!=0,"choice");
    s.run(code,false);
    for(int j=0;j<=repeat;++j) for(int i=0;i<options.count;++i){
        int index=(i+j)%options.count;
        auto& item=options.options[index];
        auto start=Clock::now();
        auto plan=render(code,w,h,makeJob(s,s.b.data()),unlimited,item);
        double ms=millis(start);
        s.verify();
        require(plan.peak==item.peak,"peak");
        if(j) std::printf("%d,%d,%d,%s,%d,%s,%d,%d,%.6f,%.6f,%.6f,%zu\n",
            w,h,int(mat),code,r,item.name,index==options.selected,j,ms,item.ms,us,item.peak);
        std::fflush(stdout);
    }
}
int main(){
    std::puts("w,h,material,code,r,policy,selected,round,ms,prediction,choice_us,peak");
    for(int w:{640,1280,2048,3840}){
        int h=w*9/16;
        run(w,h,Gradient,"CM",4,9);
        run(w,h,Dense,"CMBGU",4,10);
        run(w,h,Stripes,"CMBWBGU",8,8);
        run(w,h,Dark,"BGUCM",4,10);
        run(w,h,Sparse,"WCMBGU",17,10);
        run(w,h,Gradient,"CMBWCM",27,9);
        run(w,h,Dense,"BGU",4,9);
        run(w,h,Sparse,"CMBW",2,10);
    }
}
