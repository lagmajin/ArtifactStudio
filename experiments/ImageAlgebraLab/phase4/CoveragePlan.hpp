#pragma once
#include "../Planner.hpp"

namespace iae::coverage {
// Only the two generated certificates used by the fixture are supported.
// Production callers would need independently verified effect and mask metadata.
struct MaskKey {
    std::uint64_t source, revision;
    unsigned width,height,pattern,frame;
    bool operator==(const MaskKey&) const = default;
};
struct Proof {
    MaskKey key;
    bool postEffectsOpaque;
};
inline bool usable(const MaskKey& key,const Proof* proof) noexcept {
    return proof && proof->postEffectsOpaque && key==proof->key &&
        key.width>0 && key.height>0 && (key.pattern==1 || key.pattern==3);
}
enum Variant : unsigned { Reference, Inline, Pixel, Shared, Cull, Known, Count };
struct Profile {
    MaskKey key;
    double p95[Count]; // microseconds, same device and timing batch
    bool byteMatch[Count];
};
inline bool choose(const MaskKey& key,const Proof* proof,const Profile& profile,
                   std::uint64_t bytes,unsigned sharedLimit,Variant& result) noexcept {
    if(!(profile.key==key) || !key.width || !key.height ||
       key.width>7680 || key.height>4320) return false;
    const auto frame=16ull*key.width*key.height;
    constexpr Kernel kernels[]={Kernel::Original,Kernel::Inline,Kernel::Inline,
                                Kernel::Tile,Kernel::Tile,Kernel::Tile};
    constexpr unsigned shared[]={0,0,0,1728,1732,1728};
    Edge edges[Count]{};
    for(unsigned i=0;i<Count;i++){
        edges[i]={0,2,Quality::Exact,kernels[i],profile.p95[i],frame*(i==Reference?3:2),
                  profile.byteMatch[i] && (i!=Known || usable(key,proof)),shared[i]};
    }
    Plan plan;
    if(!partition(2,edges,Count,Quality::Exact,bytes,plan,sharedLimit)) return false;
    result=static_cast<Variant>(plan.indices[0]);
    return true;
}
}
