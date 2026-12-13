#include <iae/diligent/Record.hpp>
#include <cassert>
#include <cstdio>
using namespace Diligent;
using namespace iae;
using damage::Path;
struct Trace {
    unsigned step{},copies{},calls{};
    diligent::Offset offset{};
    IPipelineState* pipeline{};
    void CopyTexture(const CopyTextureAttribs&){
        assert(!step && !calls && !copies); ++copies;
    }
    void SetPipelineState(IPipelineState* p){
        assert(!step); step=1; pipeline=p;
    }
    void UpdateBuffer(IBuffer*,Uint64 pos,Uint64 size,const void* data,RESOURCE_STATE_TRANSITION_MODE mode){
        assert(step==1 && !pos && size==16 && mode==RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        offset=*static_cast<const diligent::Offset*>(data); step=2;
    }
    void CommitShaderResources(IShaderResourceBinding*,RESOURCE_STATE_TRANSITION_MODE){
        assert(step==2);step=3;
    }
    DispatchComputeAttribs last{};
    void DispatchCompute(const DispatchComputeAttribs& a){
        assert(step==3 && a.ThreadGroupCountZ==1); last=a; ++calls; step=0;
    }
};
int main(){
    // Opaque identities for the recorder. The trace never dereferences these.
    alignas(16) char storage[128]{};
    auto pass=[&](int n){
        return diligent::Pass{reinterpret_cast<IPipelineState*>(storage+n),
            reinterpret_cast<IShaderResourceBinding*>(storage+64)};
    };
    diligent::Resources res{pass(0),pass(16),pass(32),reinterpret_cast<IBuffer*>(storage+48),
        reinterpret_cast<ITexture*>(storage+80),reinterpret_cast<ITexture*>(storage+96)};
    FrameRequest r;
    r.current={{257,131,1,1,1,1},1,{16,16,48,48},true};
    r.change=damage::Change::AnimatedInterior;
    FramePlan p;
    Profiles costs;
    Trace trace;
    auto send=[&]{
        trace={};
        return diligent::detail::record(trace,p,257,131,res);
    };
    assert(planFrame(r,costs,p) && send() && trace.calls==2 && trace.pipeline==res.shade.pipeline);
    assert(trace.last.ThreadGroupCountX==17 && trace.last.ThreadGroupCountY==9);
    for(auto& c:costs.byCoverage)c={{10,5,0,1,2,3}};
    assert(planFrame(r,costs,p) && send() && trace.calls==1 && trace.pipeline==res.fused.pipeline);
    r.previous=r.current;
    r.access={true,false,false,true};
    assert(planFrame(r,costs,p) && send() && trace.copies==1 && !trace.calls);
    r.current.frame++;
    r.current.panel={160,64,192,96};
    assert(planFrame(r,costs,p) && send() && trace.copies==1 && trace.calls==2);
    assert(trace.offset.x==10 && trace.offset.y==4 && trace.last.ThreadGroupCountX==2);
    res.output=res.previous;
    assert(!send() && !trace.copies);
    r.access.writableInPlace=true;
    assert(planFrame(r,costs,p) && send() && !trace.copies && trace.calls==2);
    for(auto& c:costs.byCoverage)c.p95[4]=.5;
    assert(planFrame(r,costs,p) && p.path==Path::Envelope && send() && trace.calls==1);
    assert(trace.offset.x==1 && trace.offset.y==1 && trace.last.ThreadGroupCountX==11);
    for(auto& c:costs.byCoverage)c.p95[4]=2;
    assert(planFrame(r,costs,p));
    p.work.groups[1]=p.work.groups[0];
    assert(!send() && !trace.calls);
    p.work.groups[1].r=18;
    assert(!send() && !trace.calls);
    assert(planFrame(r,costs,p));
    res.offset=nullptr;
    assert(!send() && !trace.calls);
    std::puts("Diligent recorder trace passed");
}
