#pragma once
#include <algorithm>
#include <array>
#include <cstdint>

namespace tile_bands {
constexpr unsigned capacity = 64;
struct Box { unsigned left, top, right, bottom; }; // exclusive tile ends

// Input: up to 64 in-frame inclusive pixel rectangles, width/height <= 7680.
// A tile row's union changes only at a top or exclusive bottom.
template<class Emit>
unsigned visit(unsigned width, unsigned height, const std::uint32_t* xyxy,
               unsigned count, unsigned radius, Emit emit) {
    if (!count) return 0;
    std::array<Box, capacity> boxes;
    std::array<unsigned, 2*capacity> cuts;
    for (unsigned i=0; i<count; ++i) {
        const auto* p = xyxy + 4*i;
        auto begin = [radius](unsigned x) { return x > radius ? (x-radius)/16 : 0u; };
        auto end = [radius](unsigned x, unsigned limit) {
            return (std::min(x+radius, limit-1)/16)+1;
        };
        boxes[i] = {begin(p[0]), begin(p[1]), end(p[2],width), end(p[3],height)};
        cuts[2*i] = boxes[i].top;
        cuts[2*i+1] = boxes[i].bottom;
    }
    if (count == 1) {
        auto b = boxes[0];
        emit(b);
        return (b.right-b.left)*(b.bottom-b.top);
    }
    std::sort(boxes.begin(), boxes.begin()+count,
              [](Box a, Box b) { return a.left < b.left; });
    std::sort(cuts.begin(), cuts.begin()+2*count);
    auto last = std::unique(cuts.begin(), cuts.begin()+2*count);
    unsigned area = 0;
    for (auto it=cuts.begin(); it+1<last; ++it) {
        Box span{0,*it,0,it[1]};
        auto flush = [&] {
            if (span.right > span.left) {
                area += (span.right-span.left)*(span.bottom-span.top);
                emit(span);
            }
        };
        for (unsigned j=0; j<count; ++j) {
            const auto& b = boxes[j];
            if (b.top > *it || b.bottom <= *it) continue;
            if (b.left > span.right) {
                flush();
                span.left = b.left;
            }
            span.right = std::max(span.right,b.right);
        }
        flush();
    }
    return area;
}
}
