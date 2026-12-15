#include "Fixtures.hpp"
using namespace iae295;
struct Sample {
    const char* code;
    Policy policy;
    const char* key;
};
int main(){
    std::puts("width,height,material,kernel,round,ms");
    for(int w:{320,960,1920,2560}){
        int h=w*9/16;
        Scene s(w,h);
        for(auto mat:{Dark,Sparse,Dense}){
            paint(s,mat,295);
            std::vector<Sample> rows={{"BGU",{},"bgu"},{"BGU",{false,true},"dense"}};
            if(mat==Sparse){
                for(const char* code:{"C","M","CM","MC","CMCM","B","G","U","W","CMB","CMBW"})
                    rows.push_back({code,{},code});
                rows.push_back({"CM",{true},"special"});
                rows.push_back({"CMBW",{false,false,true},"splitwarp"});
                rows.push_back({"BGU",{false,false,false,true},"splitglow"});
            }
            // Verify each kernel, outside timed regions.
            for(const auto& item:rows){
                s.run(item.code,false);
                execute(item.code,w,h,makeJob(s,s.b.data()),unlimited,true,item.policy);
                s.verify();
            }
            for(int cycle=0;cycle<7;++cycle){
                for(size_t k=0;k<rows.size();++k){
                    auto item=rows[(k+cycle)%rows.size()];
                    auto start=Clock::now();
                    execute(item.code,w,h,makeJob(s,s.b.data()),unlimited,true,item.policy);
                    double ms=millis(start);
                    std::printf("%d,%d,%d,%s,%d,%.8f\n",w,h,int(mat),item.key,cycle,ms);
                    // Identical input: compare each timed result with sequential evaluation.
                    s.run(item.code,false);
                    s.verify();
                }
                std::fflush(stdout);
            }
        }
    }
}
