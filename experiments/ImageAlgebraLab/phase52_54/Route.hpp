#pragma once
#include <iae/Damage.hpp>
namespace iae::damage {
// Tile counts are hints for scheduling only. Exact visibility remains in HLSL.
inline unsigned choose(const Plan& plan, int denseColumns, bool noOpaque) noexcept {
    if(plan.reset || noOpaque) return 2; // unculled
    if(!plan.tiles || denseColumns<=0) return 5; // cached 256
    unsigned likely=0;
    for(int i=0;i<plan.count;++i){
        auto q=plan.groups[i];
        int width=std::max(0,std::min(denseColumns,q.r)-q.x);
        likely+=unsigned(width*(q.b-q.y));
    }
    return 100ull*likely>=95ull*plan.tiles?7:5;
}
}
