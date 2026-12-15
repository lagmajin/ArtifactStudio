#include "Patch.hpp"
#include "../phase295_304/Fixtures.hpp"
using namespace iae345;
using namespace iae295;

int main(){
    std::mt19937 random(352);
    int total=0,patched=0;
    for(int w:{1,13,64,129}) for(int h:{1,9,51,113}){
        Scene s(w,h);
        for(std::string code:{"CM","CMBWBGU","GMWM","MWUWWG","W","MCBGMU","BGUC","WCW"}){
            for(int field=0;field<3;++field){
                paint(s,Material(random()%5),random(),3);
                if(field) for(int i=0;i<w*h;++i){
                    s.flow[i]=field==1?Offset{-7.25f,12.3f}:Offset{float(w-1-2*(i%w)),float(h-1-2*(i/w))};
                }
                auto map=code.find('W')!=code.npos?std::make_shared<FrozenMap>(w,h,s.flow):nullptr;
                PatchStream prog(code,w,h,unlimited,2,map);
                auto job=makeJob(s,s.b.data());job.flow=nullptr;
                for(int t=0;t<16;++t){
                    int x=t<4?(t%2?w-1:0):random()%w;
                    int y=t<4?(t/2?h-1:0):random()%h;
                    Rect r{x,y,std::min(w,x+1+t%4),std::min(h,y+1+t%3)};
                    Rect m{w-1-x,h-1-y,w-x,h-y};
                    if(t%3==1) m={};
                    if(t%3==2) r={};
                    if(t==11) prog.invalidate();
                    for(int yy=r.t;yy<r.b;++yy) for(int xx=r.l;xx<r.r;++xx)
                        s.src[yy*w+xx]={{float(t*3),-.25f,.125f,.75f}};
                    if(!m.empty()) s.mask[m.t*w+m.l]=float(t)/16;
                    auto before=s.b;
                    auto info=prog.run(job,t,t+1,r,m,t==7?0:unlimited);
                    s.run(code,false);
                    s.verify();
                    if(info.local){
                        ++patched;
                        for(int yy=0;yy<h;++yy) for(int xx=0;xx<w;++xx)
                            if(yy<info.write.t||yy>=info.write.b||xx<info.write.l||xx>=info.write.r)
                                require(!std::memcmp(&s.b[yy*w+xx],&before[yy*w+xx],sizeof(Pixel)),"outside");
                    }
                    ++total;
                }
            }
        }
    }
    Scene s(64,128);
    auto job=makeJob(s,s.b.data());job.flow=nullptr;
    PatchStream limited("CM",64,128,0,2);
    limited.run(job,0,1,{},{},unlimited);
    s.src[0]={{2,3,4,1}};
    auto status=limited.run(job,1,2,{0,0,1,1},{},unlimited);
    require(!status.local && status.result.rendered==1,"budget fallback");
    s.run("CM",false);s.verify();
    try{limited.run(job,2,3,{-1,0,0,0},{},unlimited);require(false,"rectangle");}
    catch(const std::invalid_argument&){}
    std::printf("checked %d frames, %d patch operations\n",total,patched);
}
