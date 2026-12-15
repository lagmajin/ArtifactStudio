#include "Delta.hpp"
#include "../phase295_304/Fixtures.hpp"
using namespace iae335;
using namespace iae295;

void covers(){
    for(int h=1;h<=11;++h) for(int set=0;set<(1<<h);++set){
        Bits active(h);
        std::vector<int> points;
        for(int i=0;i<h;++i) if(set&(1<<i)){active[i]=1;points.push_back(i);}
        for(int n=1;n<=4;++n){
            int best=h+1;
            for(int cut=0;cut<(1<<std::max(0,int(points.size())-1));++cut){
                int start=0,used=0,peak=0;
                for(int i=0;i<int(points.size());++i){
                    if(i+1<int(points.size())&&!(cut&(1<<i))) continue;
                    ++used;
                    peak=std::max(peak,points[i]-points[start]+1);
                    start=i+1;
                }
                if(used<=n) best=std::min(best,peak);
            }
            auto parts=cover(active,n);
            require(int(parts.size())<=n,"too many bands");
            int got=0;
            for(auto p:parts) got=std::max(got,p.last-p.first+1);
            require(got==best,"minimax");
            for(int x:points)
                require(std::count_if(parts.begin(),parts.end(),[&](Span p){
                    return p.first<=x&&x<=p.last;
                })==1,"gap or duplicate");
        }
    }
}

int main(){
    covers();
    int frames=0;
    for(int h:{1,9,39,89,193}) for(int w:{3,37,81}){
        Scene s(w,h);
        for(std::string code:{"CM","MCWUBWG","CMBWBGU","BGUCM","WMWWM","MGBU","CWW","G"}){
            paint(s,Sparse,342,8);
            Delta delta(code,w,h,unlimited,4);
            auto job=makeJob(s,s.b.data());
            for(int t=0;t<32;++t){
                int y=(t*23)%h,x=(t*7)%w;
                Edit change{};change.base=t;change.next=t+1;
                switch(t%8){
                case 0:
                    s.src[y*w+x]={{5,-.25f,16,.5f}};
                    change.source.push_back({y,y});break;
                case 1:
                    s.mask[y*w+x]=1-s.mask[y*w+x];
                    change.mask.push_back({y,y});break;
                case 2:
                    s.flow[y*w+x]={-3.25f,float(h-1-2*y)};
                    change.flow.push_back({y,y});break;
                case 3:
                    job.grade.m[0][1]*=-1;
                    break;
                case 4:
                    for(int i=0;i<h;i+=5){
                        change.source.push_back({i,i});
                        s.src[i*w].c[0]+=1;
                    }
                    break;
                case 5:
                    if(t==5) delta.invalidate();
                    break;
                case 6:
                    change.base=t-1;
                    for(auto& p:s.src) p.c[0]+=.25f;
                    break;
                default: break;
                }
                auto ref=job;ref.dst=s.a.data();
                execute(code,w,h,ref,unlimited,false);
                auto result=delta.run(job,change);
                require(result.affected<=result.rendered && result.rendered<=h,"extent");
                if(t%8==6 || t==0 || t==5) require(result.reset,"lost history");
                if(t%8==7) require(!result.rendered,"no-op");
                s.verify();
                ++frames;
            }
        }
    }
    Scene s(91,87);
    auto j=makeJob(s,s.b.data());
    auto frozen=std::make_shared<FrozenMap>(s.w,s.h,s.flow);
    j.flow=nullptr;
    Delta d("CMBW",s.w,s.h,unlimited,4);
    s.run("CMBW",false);
    d.run(j,{0,1,{},{},{}},frozen);
    s.verify();
    s.src[0]={{17,1,1,1}};
    s.run("CMBW",false);
    d.run(j,{1,2,{{0,0}},{},{}},frozen);
    s.verify();
    try{d.run(j,{2,3,{{0,s.h}},{},{}},frozen);require(false,"bad span");}
    catch(const std::invalid_argument&){}
    require(d.run(j,{2,3,{},{},{}},frozen).reset,"error invalidation");
    s.verify();
    std::printf("16376 partitions, %d edited frames, snapshot and recovery passed\n",frames);
}
