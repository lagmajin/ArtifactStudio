#include "Predict.hpp"
#include "Fixtures.hpp"
using namespace iae295;

int main(){
    size_t trials=0;
    std::mt19937 gen(304);
    for(int w:{1,19,63}) for(int h:{2,16,55,77}){
        Scene s(w,h);
        for(int i=0;i<50;++i){
            int r=std::min(i%14,h);
            paint(s,Material(i%5),1000+i,r);
            std::string code=std::array<const char*,5>{"CM","BGU","CMBW","CMBGU","CMCMBWBGUCM"}[i%5];
            for(int j=0;j<i%7;++j) code+="BCMUWG"[gen()%6];
            s.run(code,false);
            auto a=choose(code,w,h,r,unlimited,(i%13)/12.);
            require(a.count>=1&&a.count<=6,"option count");
            for(int k=0;k<a.count;++k){
                auto& c=a.options[k];
                require(std::isfinite(c.ms)&&c.ms>0,"cost");
                auto plan=render(code,w,h,makeJob(s,s.b.data()),c.peak,c);
                require(plan.peak<=c.peak,"memory");
                s.verify();
                ++trials;
            }
            auto tight=choose(code,w,h,r,a.winner().peak);
            require(tight.winner().peak<=a.winner().peak,"cap");
        }
    }
    for(double activity:{-1.,1.01,std::numeric_limits<double>::quiet_NaN()}){
        try{choose("CM",32,32,0,0,activity);require(false,"bad activity");}
        catch(const std::invalid_argument&){}
    }
    try{choose("BGU",64,128,0,38*64*16-1);require(false,"tiny budget");}
    catch(const std::length_error&){}
    auto a=choose("CMBW",64,128,2,16*64*16);
    require(a.count==1,"split should exceed budget");
    Scene s(64,128);
    auto before=s.b;
    s.flow.front().y=64;
    try{render("CMBW",64,128,makeJob(s,s.b.data()),16*64*16,a.winner());require(false,"stale hint");}
    catch(const std::length_error&){}
    require(!std::memcmp(before.data(),s.b.data(),before.size()*sizeof(Pixel)),"partial write");
    std::printf("verified %zu candidate executions\n",trials);
}
