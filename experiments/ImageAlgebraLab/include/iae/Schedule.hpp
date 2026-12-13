#pragma once
#include "Chain.hpp"
#include "StoragePlan.hpp"

namespace iae::chain {
// Bit i ends a pass after node i. The final node always ends the last pass.
// Intermediates ping-pong in two full-resolution RGBA32F images maximum.
struct Schedule {
    unsigned cuts, passes, sharedBytes;
    std::uint64_t scratchBytes;
};
inline Schedule describe(const Op* ops,unsigned n,unsigned cuts,unsigned w,unsigned h) noexcept {
    if(!ops || !n || n>8 || cuts>=(1u<<(n-1)) || !w || !h || w>65536 || h>65536) return {};
    Schedule result{cuts,0,0,0};
    unsigned boxes=0;
    for(unsigned i=0;i<n;i++){
        if(ops[i]==Op::Box5) ++boxes;
        else if(ops[i]!=Op::Tone && ops[i]!=Op::Bright) return {};
        if(boxes>2) return {};
        if(i+1==n || (cuts & (1u<<i))){
            unsigned bytes=boxes==2?16*(24*24+20*20):boxes==1?16*20*20:0;
            if(bytes>result.sharedBytes) result.sharedBytes=bytes;
            ++result.passes;
            boxes=0;
        }
    }
    result.scratchBytes=16ull*w*h*(result.passes>=3?2:result.passes-1);
    return result;
}
// Timings cover the whole chain, including barriers. No additivity assumption.
inline const storage::Measurement* select(const Op* ops,unsigned n,storage::Request q,
        const storage::Measurement* rows,unsigned count,unsigned sharedLimit) noexcept {
    if(!rows) return nullptr;
    const auto& p=q.source.profile;
    const storage::Measurement* best=nullptr;
    for(unsigned i=0;i<count;++i){
        const auto& row=rows[i];
        if(row.format!=storage::Format::Original) continue;
        auto plan=describe(ops,n,row.kernel,p.width,p.height);
        if(!plan.passes || plan.sharedBytes>sharedLimit || plan.scratchBytes>q.maxAuxBytes) continue;
        if(storage::choose(q,&row,1).row && (!best || row.readyP95<best->readyP95)) best=&row;
    }
    return best;
}
}
