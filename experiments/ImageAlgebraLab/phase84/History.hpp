#pragma once
#include <iae/Damage.hpp>

namespace history84 {
using iae::damage::State;
enum class Route { Reject, Full, Reuse };
struct Conditions {
    bool writableExclusive;
    bool typedLoad;
    bool boundedGreen;
    bool sameKernelAndGain;
    bool historyComplete;
};
constexpr bool inBounds(const State& s) {
    const auto p=s.panel;
    return p.x>=0 && p.y>=0 && p.r<=s.key.width && p.b<=s.key.height && !p.empty();
}
inline Route choose(const State& old,const State& now,Conditions c) noexcept {
    if(!c.writableExclusive || !now.valid || !inBounds(now) ||
       now.key.width>65536 || now.key.height>65536 || now.frame>UINT32_MAX)
        return Route::Reject;
    if(!c.typedLoad || !c.boundedGreen || !c.sameKernelAndGain || !c.historyComplete ||
       !iae::damage::available(old,now) || !inBounds(old) || old.frame==now.frame)
        return Route::Full;
    const auto a=old.panel,b=now.panel;
    return a.r-a.x==b.r-b.x && a.b-a.y==b.b-b.y ? Route::Reuse : Route::Full;
}
}
