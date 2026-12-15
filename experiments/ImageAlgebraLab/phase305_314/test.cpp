#include "Rows.hpp"
#include "../phase295_304/Fixtures.hpp"

using namespace iae305;
using namespace iae295;
void historyTests(){
    // Try every row count. The least valid size must equal the formula.
    std::mt19937 rng(306);
    for(int i=0;i<1500;++i){
        int w=1+rng()%19,h=1+rng()%43;
        std::vector<Offset> flow(w*h);
        for(auto& p:flow) p={0,float(int(rng()%(6*h))-3*h)/2};
        History history;
        history.scan(flow.data(),w,h);
        for(int slots=1;slots<=h;++slots){
            std::vector<int> ring(slots,-1);
            bool ok=true;
            int next=0;
            for(int y=0;y<h&&ok;++y){
                int high=0;
                auto at=[&](int x){return edge(int(std::floor(y+flow[y*w+x].y)),h);};
                for(int x=0;x<w;++x) high=std::max(high,edge(at(x)+1,h));
                while(next<=high){ring[next%slots]=next;++next;}
                for(int x=0;x<w;++x){
                    int a=at(x),b=edge(a+1,h);
                    if(ring[a%slots]!=a || ring[b%slots]!=b){ok=false;break;}
                }
            }
            require(ok==(slots>=history.retain),"not minimal");
        }
    }
}
void sequence(){
    std::mt19937 rng(312);
    int n=0;
    for(int w:{1,8,19,37,79}) for(int h:{1,2,8,9,16,65}){
        Scene s(w,h);
        for(int j=0;j<24;++j){
            std::string code=std::array<std::string,8>{"CMBWBGU","CMBGU","WW","MCWUBWG","BGUGUB","MCMCCM","CBGUMW","WBGUCMW"}[j%8];
            if(j>=8) for(int k=0;k<j%9;++k) code+="BMGUCW"[rng()%6];
            Rows plan(code,w,h,unlimited);
            for(int frame=0;frame<7;++frame){
                paint(s,Material((frame+j)%5),rng(),3);
                for(int y=0;y<h;++y) for(int x=0;x<w;++x){
                    auto& d=s.flow[y*w+x];
                    if(frame==1) d.y=0;
                    if(frame==2) d.y=h-1-2*y;
                    if(frame==3) d.y=19.75f;
                    if(frame==4) d.y=x%2==0?1e20f:-1e20f;
                    if(frame==5) d.y=x==0&&y==0?h:0;
                    if(frame==6) d.y=-.25f;
                }
                s.run(code,false);
                auto job=makeJob(s,s.b.data());
                size_t bytes=plan.run(job);
                s.verify();
                if(frame==0 && bytes){
                    Rows tight(code,w,h,bytes);
                    require(tight.run(job)==bytes,"exact budget");
                    s.verify();
                    std::fill(s.b.begin(),s.b.end(),Pixel{{2,2,2,2}});
                    try{Rows(code,w,h,bytes-1).run(job);require(false,"budget");}
                    catch(const std::length_error&){}
                    for(auto p:s.b) for(float v:p.c) require(v==2,"budget wrote");
                }
                ++n;
            }
        }
    }
    Scene s(3,7);
    for(char op:std::string("CWBGUM")){
        std::string code(256,op);
        paint(s,Dark,18);
        std::fill(s.src.begin(),s.src.end(),Pixel{});
        s.run(code,false);
        Rows(code,3,7,unlimited).run(makeJob(s,s.b.data()));
        s.verify();
    }
    s.flow.back().y=std::numeric_limits<float>::infinity();
    try{Rows("CW",3,7,unlimited).run(makeJob(s,s.b.data()));require(false,"flow");}
    catch(const std::invalid_argument&){}
    std::printf("1500 minimum history checks, %d images, six depth-256 cases\n",n);
}
int main(){historyTests();sequence();}
