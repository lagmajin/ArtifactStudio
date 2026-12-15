#include "../phase355_364/Adaptive.hpp"
#include "../phase295_304/Fixtures.hpp"

int main(){
    using namespace iae355;
    using namespace iae295;
    constexpr int w=1024,h=512;
    const std::string code="CMBWBGU";
    Scene s(w,h);
    auto map=std::make_shared<FrozenMap>(w,h,s.flow);
    Adaptive compositor(code,w,h,32u*1024*1024,2,map);
    Job job=makeJob(s,s.b.data());
    job.flow=nullptr; // W reads the snapshot. The reference uses s.flow.
    std::uint64_t revision=0;
    auto render=[&](std::vector<Rect> source={},std::vector<Rect> mask={}){
        auto f=compositor.run(job,{revision,revision+1,source,mask});
        ++revision;
        s.run(code,false);
        s.verify();
        return f;
    };
    auto fill=[&](Rect a,Pixel p){
        for(int y=a.t;y<a.b;++y)
            std::fill(s.src.begin()+y*w+a.l,s.src.begin()+y*w+a.r,p);
    };
    Rect old{0,0,24,24},next{w-24,h-24,w,h};
    Pixel ink{{4.f,.25f,.5f,1.f}};
    fill(old,ink);
    require(render().update.reset,"initial frame");
    fill(old,Pixel{});
    fill(next,ink);
    require(render({old,next}).rectangles==2,"two distant edits");
    s.mask.back()=1.f;
    require(render({},{{w-1,h-1,w,h}}).rectangles==1,"edge mask");
    require(!render().writePixels,"idle");
    bool rejected=false;
    try {render({{-1,0,5,1}});}
    catch(const std::invalid_argument&){rejected=true;}
    require(rejected,"invalid rectangle");
    require(!render().writePixels,"retry unchanged");

    // If a destination is reused by another effect, discard its history.
    std::fill(s.b.begin(),s.b.end(),Pixel{});
    compositor.invalidate();
    require(render().update.reset,"restore lost destination");
    std::puts("Move, mask, idle, invalid notice and recovery verified");
}
