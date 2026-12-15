#pragma once
#include "../phase355_364/Adaptive.hpp"
#include <optional>

namespace iae355 {
enum class Input { Source, Mask };
struct Miss {
    Input input;
    int x,y;
};

// Debug only. Compare against the input of the last successful render.
// Unchanged rows cost one memcmp. Changed rows use one byte per column
// to cover overlapping notices, including rectangles touching image edges.
template<class T>
std::optional<Miss> auditPlane(Input plane,int w,int h,
        const std::vector<T>& before,const std::vector<T>& after,
        const std::vector<Rect>& notices){
    if(w<=0 || h<=0 || size_t(w)*h!=before.size() || before.size()!=after.size())
        throw std::invalid_argument("audit plane size");
    for(auto r:notices)
        if(r.l<0 || r.t<0 || r.r<r.l || r.b<r.t || r.r>w || r.b>h)
            throw std::invalid_argument("audit rectangle");
    std::vector<unsigned char> covered(w);
    for(int y=0;y<h;++y){
        auto a=before.data()+size_t(y)*w;
        auto b=after.data()+size_t(y)*w;
        if(!std::memcmp(a,b,sizeof(T)*w)) continue;
        std::fill(covered.begin(),covered.end(),0);
        for(auto r:notices)
            if(r.t<=y && y<r.b)
                std::fill(covered.begin()+r.l,covered.begin()+r.r,1);
        for(int x=0;x<w;++x)
            if(!covered[x] && std::memcmp(a+x,b+x,sizeof(T)))
                return Miss{plane,x,y};
    }
    return {};
}

inline std::optional<Miss> audit(int w,int h,const Buffer& oldSource,const Buffer& source,
        const std::vector<float>& oldMask,const std::vector<float>& mask,const Notice& edit){
    auto miss=auditPlane(Input::Source,w,h,oldSource,source,edit.source);
    if(miss) return miss;
    return auditPlane(Input::Mask,w,h,oldMask,mask,edit.mask);
}
}
