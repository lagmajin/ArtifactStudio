#pragma once
#include "TileBands.hpp"

namespace stage_bands {
// Caller supplies the accumulated dependency radius in pixels, not tiles.
// Count first only when a full-frame bypass is enabled.
template<class Emit>
unsigned visit(unsigned w, unsigned h, const std::uint32_t* rects, unsigned count,
               unsigned radius, double threshold, Emit emit) {
    const unsigned nx=(w+15)/16, ny=(h+15)/16;
    auto full = [&] {
        emit(0u,0u,w,h);
        return nx*ny;
    };
    // Too many notifications must never silently drop changed pixels.
    if(count>tile_bands::capacity) return full();
    if(!count) return 0;
    if(threshold<1.0) {
        auto area=tile_bands::visit(w,h,rects,count,radius,[](tile_bands::Box){});
        if(area>=threshold*(nx*ny)) return full();
    }
    return tile_bands::visit(w,h,rects,count,radius,[&](tile_bands::Box b){
        emit(16*b.left,16*b.top,std::min(w,16*b.right),std::min(h,16*b.bottom));
    });
}
}
