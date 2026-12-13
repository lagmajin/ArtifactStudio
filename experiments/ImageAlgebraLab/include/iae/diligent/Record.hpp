#pragma once
#include "../ImageAlgebra.hpp"
#include <Graphics/GraphicsEngine/interface/DeviceContext.h>

namespace iae::diligent {
// Borrowed, pre-created resources. SRBs bind the same offset buffer.
// The application owns resource compatibility, lifetime and synchronization.
struct Pass {
    Diligent::IPipelineState* pipeline{};
    Diligent::IShaderResourceBinding* bindings{};
    explicit operator bool() const noexcept { return pipeline && bindings; }
};
struct Resources {
    Pass compose{}, shade{}, fused{};
    Diligent::IBuffer* offset{};
    Diligent::ITexture* previous{};
    Diligent::ITexture* output{};
};
struct alignas(16) Offset {
    Diligent::Uint32 x,y,pad[2];
};
static_assert(sizeof(Offset)==16);

inline bool valid(const FramePlan& frame,int width,int height,const Resources& r) noexcept {
    using damage::Path;
    if(width<=0 || height<=0 || width>65536 || height>65536) return false;
    const auto& p=frame.work;
    if(p.count<0 || p.count>128) return false;
    const int w=(width+15)/16,h=(height+15)/16;
    unsigned tiles=0;
    for(int i=0;i<p.count;++i){
        auto q=p.groups[i];
        if(q.empty() || q.x<0 || q.y<0 || q.r>w || q.b>h) return false;
        for(int j=0;j<i;++j)
            if(!damage::intersect(q,p.groups[j]).empty()) return false;
        tiles+=unsigned((q.r-q.x)*(q.b-q.y));
    }
    if(tiles!=p.tiles || (p.count && !r.offset)) return false;
    if(frame.path==Path::Reference || frame.path==Path::Whole){
        if(p.count!=1 || tiles!=unsigned(w*h)) return false;
        return frame.path==Path::Whole ? bool(r.fused) : r.compose && r.shade;
    }
    if(p.reset || (p.count && !r.fused)) return false;
    switch(frame.path){
        case Path::Copy: return r.previous && r.output && r.previous!=r.output;
        case Path::Envelope: return p.count<=1;
        case Path::Partial: return true;
        default: return false;
    }
}

namespace detail {
template<class Context>
[[nodiscard]] bool record(Context& ctx,const FramePlan& frame,int width,int height,const Resources& r){
    using namespace Diligent;
    if(!valid(frame,width,height,r)) return false;
    constexpr auto transition=RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
    if(frame.path==damage::Path::Copy)
        ctx.CopyTexture(CopyTextureAttribs{r.previous,transition,r.output,transition});
    auto issue=[&](Pass pass,damage::Rect q){
        Offset offset{Uint32(q.x),Uint32(q.y),{}};
        ctx.SetPipelineState(pass.pipeline);
        ctx.UpdateBuffer(r.offset,0,sizeof(offset),&offset,transition);
        ctx.CommitShaderResources(pass.bindings,transition);
        ctx.DispatchCompute(DispatchComputeAttribs{Uint32(q.r-q.x),Uint32(q.b-q.y),1});
    };
    if(frame.path==damage::Path::Reference){
        issue(r.compose,frame.work.groups[0]);
        issue(r.shade,frame.work.groups[0]);
    }else{
        for(int i=0;i<frame.work.count;++i) issue(r.fused,frame.work.groups[i]);
    }
    return true;
}
}
[[nodiscard]] inline bool record(Diligent::IDeviceContext& ctx,const FramePlan& frame,
                                 int width,int height,const Resources& r){
    return detail::record(ctx,frame,width,height,r);
}
}
