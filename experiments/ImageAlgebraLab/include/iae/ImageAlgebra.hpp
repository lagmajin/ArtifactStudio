#pragma once
#include "CoveredDamage.hpp"
#include "TemporalPlan.hpp"
#include "MaskReuse.hpp"

namespace iae {
// The caller owns both the history and the output storage. This function
// neither commits history nor touches device resources.
struct FrameRequest {
    damage::State previous{}, current{};
    damage::Change change{damage::Change::Global};
    int radius{};
    damage::Access access{};
    damage::LeftCover fixedCover{};
};
struct FramePlan {
    damage::Plan work{};
    damage::Path path{damage::Path::Reference};
};
struct Profiles {
    damage::Profile byCoverage[4]{};
};

[[nodiscard]] inline bool planFrame(const FrameRequest& request, const Profiles& costs,
                                    FramePlan& result) noexcept {
    using namespace damage;
    result.path=Path::Reference;
    auto previous=request.previous;
    if(!request.access.previousOutput) previous.valid=false;
    if(!buildVisible(previous,request.current,request.change,request.radius,
                     request.fixedCover,result.work)) return false;
    auto key=request.current.key;
    const int w=(key.width+15)/16,h=(key.height+15)/16;
    const unsigned total=unsigned(w*h);
    const auto& profile=costs.byCoverage[coverage(result.work,total)];
    // A two-pass partial update also needs a separate producer-region plan.
    // Leave that path to callers of the low-level API.
    auto access=request.access;
    access.compositeValid=false;
    result.path=selectPath(result.work,total,access,profile);
    auto& p=result.work;
    if(result.path==Path::Reference || result.path==Path::Whole){
        p.groups[0]={0,0,w,h};
        p.count=1;
        p.tiles=total;
        p.reset=true;
    }else if(result.path==Path::Envelope && p.count>1){
        auto& q=p.groups[0];
        for(int i=1;i<p.count;++i){
            auto r=p.groups[i];
            q={std::min(q.x,r.x),std::min(q.y,r.y),std::max(q.r,r.r),std::max(q.b,r.b)};
        }
        p.count=1;
        p.tiles=unsigned((q.r-q.x)*(q.b-q.y));
    }
    return true;
}
}
