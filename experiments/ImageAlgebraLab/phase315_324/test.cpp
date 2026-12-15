#include "Bands.hpp"
#include "../phase295_304/Fixtures.hpp"
using namespace iae305;
using namespace iae295;

int main(){
    int n=0;
    for(int h:{1,5,16,31,65,131}) for(int w:{1,23,61}){
        Scene s(w,h);
        for(std::string code:{"CMBWBGU","CMBGU","MCWUBWG","WMW","W","CM","GUB","CWWBGMUW"}){
            for(int threads:{1,2,4,8}){
                paint(s,Material(threads%5),315,7);
                for(int k=0;k<threads;++k){
                    int i=(k*h/threads)*w+w/2;
                    s.src[i]={{12.f,-.5f,.1f,.25f}};
                    s.mask[i]=.5f;
                }
                for(int i=0;i<w*h;++i){
                    int y=i/w;
                    if(threads==2) s.flow[i].y=h-1-2*y;
                    if(threads==4) s.flow[i].y=(y%2?1:-1)*.375f;
                    if(threads==8) s.flow[i].y=i%113==0?float(h):float(-h);
                }
                s.run(code,false);
                auto job=makeJob(s,s.b.data());
                auto stat=renderBands(code,w,h,job,unlimited,threads);
                s.verify();
                auto fill=[&](){std::fill(s.b.begin(),s.b.end(),Pixel{{55,55,55,55}});};
                if(stat.pixelsBytes){
                    fill();
                    try{renderBands(code,w,h,job,stat.pixelsBytes-1,threads);require(false,"cap");}
                    catch(const std::length_error&){}
                    for(auto p:s.b) for(auto c:p.c) require(c==55,"modified before check");
                }
                fill();
                int first=h/3,last=std::min(h,first+3);
                BandAccess::render(code,w,h,job,stat.pixelsBytes,threads,first,last);
                for(int i=0;i<w*h;++i){
                    if(i/w>=first&&i/w<last)
                        require(!std::memcmp(&s.a[i],&s.b[i],sizeof(Pixel)),"partial");
                    else for(auto c:s.b[i].c) require(c==55,"outside request");
                }
                ++n;
            }
        }
    }
    std::printf("%d full and %d partial comparisons\n",n,n);
}
