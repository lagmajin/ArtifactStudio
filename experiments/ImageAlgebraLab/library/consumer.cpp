#include <iae/ImageAlgebra.hpp>
#include <cassert>
#include <cstdio>

bool other(const iae::FrameRequest&, const iae::Profiles&, iae::FramePlan&);
int main(){
    using namespace iae;
    using namespace iae::damage;
    FramePlan out;
    FrameRequest r;
    Profiles costs;
    assert(!planFrame(r,costs,out));
    r.previous={{3840,2160,1,1,1,1},1,{0,0,32,32},true};
    r.current={r.previous.key,2,{128,0,160,32},true};
    r.radius=2;
    r.change=Change::AnimatedInterior;
    r.access={true,true,true,false};
    assert(other(r,costs,out) && out.path==Path::Reference && out.work.tiles==32400);
    for(auto& p:costs.byCoverage) p={{10,5,.01,1,2,3}};
    assert(planFrame(r,costs,out) && out.path==Path::Partial && out.work.count==2);
    costs.byCoverage[1].p95[4]=.1;
    assert(other(r,costs,out) && out.path==Path::Envelope && out.work.count==1);
    assert((out.work.groups[0]==Rect{0,0,11,3}) && out.work.tiles==33);
    r.access.writableInPlace=false;
    assert(planFrame(r,costs,out) && out.path==Path::Whole && out.work.reset);
    r.access.canCopy=true;
    assert(planFrame(r,costs,out) && out.path==Path::Copy && out.work.count==2);
    r.fixedCover={200,1.f,true};
    assert(planFrame(r,costs,out) && out.path==Path::Copy && !out.work.count);
    r.fixedCover.alpha=.999f;
    assert(planFrame(r,costs,out) && out.work.count==2);
    r.current.key.targetEpoch++;
    assert(planFrame(r,costs,out) && out.path==Path::Whole && out.work.tiles==32400);
    r.current.key=r.previous.key;
    r.access.previousOutput=false;
    assert(planFrame(r,costs,out) && out.path==Path::Whole);
    std::puts("consumer passed");
}
