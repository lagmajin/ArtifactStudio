#include "Audit.hpp"
#include "../phase295_304/Fixtures.hpp"

int main(){
    using namespace iae355;
    using namespace iae295;
    constexpr int w=169,h=73;
    Buffer src(w*h);
    src[0]={{1,1,1,1}};
    auto previous=src;
    std::vector<float> mask(w*h,0.f);
    auto oldMask=mask;
    Notice n{1,2,{},{}};
    auto check=[&]{return audit(w,h,previous,src,oldMask,mask,n);};
    require(!check(),"unchanged");
    src.back()=src.front();
    src.front()={};
    mask[w]=-0.f;
    Rect origin{0,0,1,1},target{w-1,h-1,w,h};
    n.source={target};
    auto miss=check();
    require(miss && miss->input==Input::Source && !miss->x && !miss->y,"old location");
    n.source={origin};
    miss=check();
    require(miss && miss->x==w-1 && miss->y==h-1,"new location");
    n.source={origin,target,target,{0,1,w,2}};
    miss=check();
    require(miss && miss->input==Input::Mask && !miss->x && miss->y==1,"signed zero");
    n.mask={{0,1,0,2}};
    require(check().has_value(),"empty mask notice");
    n.mask={{0,1,1,2}};
    require(!check(),"complete");
    n.mask.push_back({0,0,w+1,h});
    bool rejected=false;
    try {check();} catch(const std::invalid_argument&){rejected=true;}
    require(rejected,"bad mask rectangle");
    std::puts("Missing source, target and mask edits detected");
}
