#pragma once
#include <iae/Damage.hpp>
namespace iae::damage {
// Fixed disk, radius-2 stencil. Inputs bounded by the 7680x4320 lab runner.
inline void carve(const Plan& src,int w,int h,bool opaque,Plan& dst){
    if(src.reset || !opaque){dst=src;return;}
    dst={};
    auto far=[](int n){return std::max(2-n,n+17);};
    int r=h*2/5;
    for(int i=0;i<src.count;i++){
        Rect q=src.groups[i];
        for(int y=q.y;y<q.b;y++){
            int dy=far(16*y-h/3);
            int start=q.x;
            for(int x=q.x;x<=q.r;x++){
                int dx=far(16*x-w/2);
                if(x<q.r && dx*dx+dy*dy>r*r) continue;
                if(start<x){
                    dst.tiles+=unsigned(x-start);
                    int j=dst.count-1;
                    for(;j>=0;--j){
                        auto& a=dst.groups[j];
                        if(a.b==y && a.x==start && a.r==x){a.b++;break;}
                    }
                    if(j<0){
                        if(dst.count==128){dst=src;return;}
                        dst.groups[dst.count++]={start,y,x,y+1};
                    }
                }
                start=x+1;
            }
        }
    }
}
}
