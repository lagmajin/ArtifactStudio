#pragma once
#include <cmath>
#include <limits>

namespace iae::relaxed {
enum class Tier { Exact, Reassociate, Detail, Preview, Draft };
enum class Storage { Source, Ready16, Both, Convert };
struct Limits { double rgb,alpha,display; };
constexpr Limits limits[]={
    {0,0,0},{1./65536,1./1048576,1./4096},{1./1024,1./4096,1./255},
    {1./64,1./1024,2./255},{1./8,1./256,8./255}
};
struct Evidence {
    double rgb,alpha,display,dtRgb,dtAlpha;
    bool identical;
};
struct Candidate {
    Storage storage;
    Evidence errors;
    double p95,mean;
};
struct Request {
    Tier tier;
    bool sourceReady,halfReady,canConvert;
    bool sameProfile; // complete fixture, device, driver, shaders and graph key verified by caller
    double inputAbsPeak;
    bool favorMean=false;
};
inline bool fits(const Evidence& e, Tier tier) {
    if(unsigned(tier)>=5) return false;
    const auto b=limits[unsigned(tier)];
    return (tier!=Tier::Exact || e.identical) &&
        e.rgb>=0 && e.rgb<=b.rgb && e.alpha>=0 && e.alpha<=b.alpha &&
        e.display>=0 && e.display<=b.display &&
        e.dtRgb>=0 && e.dtRgb<=2*b.rgb && e.dtAlpha>=0 && e.dtAlpha<=2*b.alpha;
}
// Offline measured eligibility only. A new source needs new evidence.
inline int select(const Candidate* candidates,unsigned count,Request q) {
    if(!candidates || !q.sameProfile || !(q.inputAbsPeak>=0 && q.inputAbsPeak<=64)) return -1;
    int winner=-1;
    double cost=std::numeric_limits<double>::infinity();
    for(unsigned i=0;i<count;i++){
        const auto& c=candidates[i];
        double value=q.favorMean?c.mean:c.p95;
        if(!fits(c.errors,q.tier) || !(value>0 && value<cost)) continue;
        switch(c.storage) {
        case Storage::Source: if(!q.sourceReady) continue; break;
        case Storage::Ready16: if(!q.halfReady) continue; break;
        case Storage::Both: if(!q.sourceReady || !q.halfReady) continue; break;
        case Storage::Convert: if(!q.sourceReady || !q.canConvert) continue; break;
        default: continue;
        }
        cost=value;
        winner=int(i);
    }
    return winner;
}
}
