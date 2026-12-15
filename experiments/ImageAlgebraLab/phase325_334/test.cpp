#include "Prepared.hpp"
#include "../phase295_304/Fixtures.hpp"
#include <limits>
using namespace iae305;
using namespace iae295;

int main(){
    int frames=0;
    for(int w:{1,9,44}) for(int h:{1,2,19,80}){
        for(std::string code:{"W","CMBW","MCWUBWG","WMCW","CMBWBGU","BGU"}){
            Scene s(w,h);
            ReusableAccess team(code,w,h,unlimited,4);
            auto job=makeJob(s,s.b.data());
            for(int f=0;f<14;++f){
                paint(s,Material(f%5),332+f,f);
                if(f%4==0) for(int y=0;y<h;++y) for(int x=0;x<w;++x)
                    s.flow[y*w+x].y=h-1-2*y;
                s.run(code,false);
                auto info=team.run(job);
                require(info.pixelsBytes<=team.retainedBytes(),"capacity");
                s.verify();
                if(code.find('W')!=code.npos){
                    FrozenMap snapshot(w,h,s.flow,2);
                    for(auto& d:s.flow) d={-1.e10f,-1.e10f};
                    auto j=job;j.flow=nullptr;
                    std::fill(s.b.begin(),s.b.end(),Pixel{});
                    team.run(j,snapshot);
                    s.verify();
                    try{team.run(job,snapshot);require(false,"ambiguous");}
                    catch(const std::invalid_argument&){}
                    s.run(code,false);
                    team.run(job);
                    s.verify();
                }
                ++frames;
            }
        }
    }
    Scene s(64,128);
    const size_t row=64*sizeof(Pixel);
    ReusableAccess constrained("CMBW",64,128,row*160,8);
    for(int radius:{1,63,2,40,0,5,30,3}){
        for(int i=0;i<64*128;++i) s.flow[i]={0.f,i%2?float(radius):float(-radius)};
        auto stat=constrained.run(makeJob(s,s.b.data()));
        require(stat.workers==std::min(8,160/(10+std::min(128,2*radius+2))),"worker count");
        require(constrained.retainedBytes()<=row*160,"retained budget");
        s.run("CMBW",false);
        s.verify();
    }
    ReusableAccess tiny("CMBW",64,128,row*11,4);
    auto before=s.b;
    try{tiny.run(makeJob(s,s.b.data()));require(false,"no capacity");}
    catch(const std::length_error&){}
    s.flow.back().y=std::numeric_limits<float>::infinity();
    try{constrained.run(makeJob(s,s.b.data()));require(false,"invalid flow");}
    catch(const std::invalid_argument&){}
    require(!std::memcmp(before.data(),s.b.data(),before.size()*sizeof(Pixel)),"write on failure");
    std::printf("%d frame groups and budget transitions passed\n",frames);
}
