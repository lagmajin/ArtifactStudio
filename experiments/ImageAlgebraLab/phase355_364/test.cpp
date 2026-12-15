#include "Adaptive.hpp"
#include "../phase295_304/Fixtures.hpp"
using namespace iae355;
using namespace iae295;

int main(){
    std::mt19937 rng(360);
    int total=0,patches=0;
    for(std::string code:{"CMBWBGU","CM","WGWMW","MUBGC","BGUCM","WCMBW"}){
        for(int w:{33,217,513}){
            int h=169;
            Scene s(w,h);
            paint(s,Sparse,rng(),3);
            auto map=code.find('W')!=code.npos?std::make_shared<FrozenMap>(w,h,s.flow):nullptr;
            Adaptive engine(code,w,h,unlimited,2,map);
            auto j=makeJob(s,s.b.data());j.flow=nullptr;
            for(int f=0;f<48;++f){
                Notice edit{};edit.base=f;edit.next=f+1;
                int count=f%8==7?65:f%7+1;
                for(int i=0;i<count;++i){
                    int x=rng()%w,y=rng()%h;
                    Rect a{x,y,std::min(w,x+7),std::min(h,y+3)};
                    bool mask=i%3==1;
                    (mask?edit.mask:edit.source).push_back(a);
                    for(int v=y;v<a.b;++v) for(int u=x;u<a.r;++u){
                        if(mask) s.mask[v*w+u]=float(f%4)/4;
                        else s.src[v*w+u]={{float(f),.125f,0,.75f}};
                    }
                }
                if(f==10) engine.invalidate();
                if(f==20) edit.base=0;
                auto result=engine.run(j,edit);
                if(f==0||f==10||f==20) require(result.update.reset,"invalidated");
                if(count>64) require(!result.rectangles,"overflow");
                s.run(code,false);s.verify();
                ++total;
                if(result.rectangles) ++patches;
            }
        }
    }
    Scene s(320,91);
    Adaptive limited("CM",320,91,0,4);
    auto j=makeJob(s,s.b.data());j.flow=nullptr;
    limited.run(j,{0,1,{},{}});
    s.mask[1]=.5f;
    auto r=limited.run(j,{1,2,{},{{1,0,2,1}}});
    require(!r.rectangles&&r.update.rendered==1,"budget");
    s.run("CM",false); s.verify();
    std::printf("%d mixed edits, %d patch frames\n",total,patches);
}
