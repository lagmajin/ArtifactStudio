#pragma once
#include "History.hpp"
#include <cmath>
#include <limits>

namespace iae::temporal {
enum class Method { Tile, Joint, Basis, Ring3, Ring2 };
struct Cost {
    double missMean,hitMean,missP95,hitP95;
    bool measured;
};
struct Problem {
    Key key;
    bool periodicIntegerShift; // exactly the fixture trajectory (3,1)
    bool timeVaryingColor;
    bool pointHistory; // only same-pixel reads from old surface
    bool typedReadWrite;
    bool exclusiveQueue; // completed prior writes and no concurrent consumer
    std::uint64_t spareBytes; // beyond source and output
    unsigned frames,misses; // method-specific scenarios supply one common forecast
    double limitMs;
};
struct Choice {
    Method method{};
    double totalMs=std::numeric_limits<double>::infinity();
};
// Compare only costs from a common profile. Require each used state's p95
// within budget. This guard does not predict a percentile of the mixture.
inline bool schedule(const Problem& p,const Cost (&profile)[5],Choice& best) {
    best={};
    const auto k=p.key;
    if(!k.width || !k.height || k.width>7680 || k.height>4320 ||
       !p.frames || p.misses>p.frames || !(p.limitMs>0)) return false;
    const auto frame=16ull*k.width*k.height;
    constexpr unsigned planes[]={0,0,1,3,2};
    for(unsigned i=0;i<5;i++) {
        auto method=static_cast<Method>(i);
        const auto& c=profile[i];
        if(!c.measured || planes[i]*frame>p.spareBytes) continue;
        if((method==Method::Joint || method==Method::Basis) &&
           (!p.periodicIntegerShift || k.warp || p.timeVaryingColor)) continue;
        if(method==Method::Ring2 && (!p.pointHistory || !p.typedReadWrite || !p.exclusiveQueue)) continue;
        if(!(c.missMean>0 && c.hitMean>0 && c.hitP95>0 && c.missP95>0)) continue;
        unsigned misses=planes[i]?p.misses:0;
        if((misses && c.missP95>p.limitMs) ||
           (p.frames>misses && c.hitP95>p.limitMs)) continue;
        double cost=misses*c.missMean+(p.frames-misses)*c.hitMean;
        if(cost<best.totalMs) best={method,cost};
    }
    return std::isfinite(best.totalMs);
}
}
