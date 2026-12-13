#include <iae/StoragePlan.hpp>
#include <cstdio>
#include <initializer_list>

int main(){
    using namespace iae::storage;
    unsigned stage,w,count=0;
    while(scanf_s("%u%u",&stage,&w)==2){
        if(stage<27 || stage>29) return 1;
        Profile p{w,w*9/16,1,stage,1};
        Request q{{p,1,1},{0,0,0,0},UINT64_MAX,true};
        Measurement rows[5]{};
        for(unsigned i=0;i<5;i++){
            auto& r=rows[i];
            unsigned same;
            if(scanf_s("%lf%u",&r.readyP95,&same)!=2) return 2;
            r.profile=p; r.kernel=i; r.bitExact=same!=0;
        }
        constexpr unsigned shared[]={0,0,0,8960,8964};
        std::printf("%u %u",stage,w);
        for(unsigned limit:{32768u,8960u,0u}){
            for(unsigned i=0;i<5;i++)
                rows[i].validated=i!=2 && shared[i]<=limit;
            auto best=choose(q,rows,5);
            if(!best.row) return 3;
            std::printf(" %u",best.row->kernel);
        }
        std::puts("");
        ++count;
    }
    return count==6?0:4;
}
