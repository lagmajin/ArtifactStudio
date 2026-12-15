#include "StageBands.hpp"
#include <cstdio>
#include <cstdlib>
#include <vector>

using U=std::uint32_t;
using Total=unsigned long long;
void check(bool ok){ if(!ok) std::abort(); }

Total work(U w,U h,const U* rects,U count,U radius){
    Total pixels=0;
    const U nx=(w+15)/16,ny=(h+15)/16;
    std::vector<bool> seen(nx*ny);
    U tiles=stage_bands::visit(w,h,rects,count,radius,.9,[&](U x,U y,U ex,U ey){
        check(x<ex && y<ey && ex<=w && ey<=h);
        pixels+=Total(ex-x)*(ey-y);
        for(U j=y;j<ey;j+=16) for(U i=x;i<ex;i+=16){
            U k=j/16*nx+i/16;
            check(!seen[k]);
            seen[k]=true;
        }
    });
    check(tiles==U(std::count(seen.begin(),seen.end(),true)));
    return pixels;
}

int main(){
    check(work(113,67,nullptr,65,4)==113*67);
    check(work(113,67,nullptr,0,4)==0);
    for(U w:{1920u,3840u,7680u}){
        U h=w*9/16;
        U full[]={0,0,w-1,h-1};
        for(U r:{4u,8u,12u}) check(work(w,h,full,1,r)==w*h);
        for(U size:{1u,64u,512u}){
            Total old=0,now=0;
            for(U t=0;t<256;++t){
                U x=w/4+t%16,y=h/4+t/16;
                U pair[]={x,y,x+size-1,y+size-1,x+7,y+5,x+size+6,y+size+4};
                auto a=work(w,h,pair,2,4),b=work(w,h,pair,2,8),c=work(w,h,pair,2,12);
                check(a<=b && b<=c);
                old+=3*c;
                now+=a+b+c;
            }
            check(now<old);
            std::printf("%u %u %llu %llu %.3f%%\n",w,size,old,now,100.*(old-now)/old);
        }
    }
}
