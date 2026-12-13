#pragma once
#include <cmath>
#include <cstdint>

namespace iae::mask {
// Revision includes texture identity, alpha interpretation and border mode.
struct Key {
    std::uint64_t revision;
    unsigned width,height,radius,tile;
    constexpr bool operator==(const Key&) const = default;
};
struct Costs { double plain,direct,cached,build; };
enum class Route { Plain, Direct, Cached, Build };
inline Route select(Key current,Key ready,Costs ms,unsigned frames,bool storage) noexcept {
    auto valid=[](double v){return std::isfinite(v) && v>0;};
    if(!current.revision || !current.width || !current.height ||
       current.radius!=2 || current.tile!=16 || !valid(ms.plain)) return Route::Plain;
    Route best=Route::Plain;
    double cost=ms.plain;
    if(valid(ms.direct) && ms.direct<cost){
        best=Route::Direct;
        cost=ms.direct;
    }
    if(!storage || !valid(ms.cached) || ms.cached>=cost) return best;
    if(current==ready) return Route::Cached;
    if(frames && valid(ms.build) && ms.build<(cost-ms.cached)*frames) return Route::Build;
    return best;
}
}
