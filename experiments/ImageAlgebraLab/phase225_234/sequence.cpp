#include "Pipeline.hpp"
#include <cstdio>
#include <cstring>
using namespace iae225;
int main(){
    constexpr int w=257,h=129;
    Buffer scene(w*h),ref(w*h),out(w*h);
    Reference base(w,h);
    Stream candidate(w,h);
    for(int frame=0;frame<96;++frame){
        const int x=(frame*19)%w,y=(frame*7)%h;
        std::fill(scene.begin(),scene.end(),Pixel{{.125f,-.125f,.25f,.5f}});
        if(frame%8==0) std::fill(scene.begin(),scene.end(),Pixel{{8,4,2,1}});
        else if(frame%8!=1)
            for(int j=y;j<std::min(y+7,h);++j)
                for(int i=x;i<std::min(x+5,w);++i)
                    scene[j*w+i]={{24,2,5,.5f}};
        base.run(scene.data(),ref.data());
        candidate.run<true>(scene.data(),out.data());
        if(std::memcmp(ref.data(),out.data(),w*h*sizeof(Pixel))){
            std::fprintf(stderr,"frame %d mismatch\n",frame);
            return 1;
        }
    }
    std::puts("96 consecutive skip frames exact");
}
