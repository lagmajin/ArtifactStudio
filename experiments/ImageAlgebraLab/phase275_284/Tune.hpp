#pragma once
#include "Planner.hpp"
#include <chrono>
#include <cstring>

namespace iae275 {
using Clock=std::chrono::steady_clock;
inline double elapsed(Clock::time_point start){
    return std::chrono::duration<double,std::milli>(Clock::now()-start).count();
}
struct Trial {
    Policy policy;
    const char* name;
    std::array<double,5> times{};
    double median() const {
        auto t=times;
        std::sort(t.begin(),t.end());
        return t[2];
    }
};
inline size_t select(const std::vector<Trial>& trials){
    if(trials.empty()) throw std::invalid_argument("missing control");
    size_t best=0;
    for(size_t i=0;i<trials.size();++i){
        for(double t:trials[i].times)
            if(!std::isfinite(t)||t<=0) throw std::invalid_argument("timer");
        if(trials[i].median()<trials[best].median()) best=i;
    }
    return trials[best].median()<.95*trials[0].median()?best:0;
}
struct Tuning {
    std::string code;
    int w,h;
    size_t budget;
    std::vector<Trial> trials;
    size_t winner=0;
    double calibrationMs=0;
    // Job data may change. Replan against the current frame before any writes.
    Plan render(const Job& job) const {
        try{
            return execute(code,w,h,job,budget,true,trials.at(winner).policy);
        }catch(const std::length_error&){
            if(!winner) throw;
            return execute(code,w,h,job,budget);
        }
    }
};
// The caller supplies two distinct destinations for direct bitwise verification.
// The same per-execution temporary image cap is enforced during calibration.
inline Tuning tune(std::string_view code,int w,int h,size_t budget,Job j,Pixel* reference){
    auto start=Clock::now();
    if(!reference || reference==j.src || reference==j.dst) throw std::invalid_argument("control");
    Tuning t{std::string(code),w,h,budget,{{{},"control"}}};
    Job control=j;
    control.dst=reference;
    auto plan=execute(code,w,h,control,budget);
    auto has=[&](std::string_view s){
        return std::find(plan.steps.begin(),plan.steps.end(),s)!=plan.steps.end();
    };
    bool cm=has("CM"),bgu=has("BGU");
    auto add=[&](Policy policy,const char* name){
        try{
            execute(code,w,h,j,budget,true,policy);
        }catch(const std::length_error&){return;}
        if(std::memcmp(j.dst,reference,size_t(w)*h*sizeof(Pixel))) throw std::runtime_error("candidate mismatch");
        t.trials.push_back({policy,name});
    };
    if(cm) add({true},"cm");
    if(bgu){
        add({false,true},"dense");
        if(cm) add({true,true},"cm+dense");
        add({true,false,false,true},"split-glow");
    }
    if(has("CMBW")) add({cm,false,true},"split-warp");
    if(t.trials.size()>1){
        for(size_t round=0;round<5;++round){
            for(size_t k=0;k<t.trials.size();++k){
                auto& trial=t.trials[(round+k)%t.trials.size()];
                auto begin=Clock::now();
                execute(code,w,h,j,budget,true,trial.policy);
                trial.times[round]=elapsed(begin);
                if(std::memcmp(j.dst,reference,size_t(w)*h*sizeof(Pixel)))
                    throw std::runtime_error("calibration mismatch");
            }
        }
        t.winner=select(t.trials);
    }
    t.calibrationMs=elapsed(start);
    return t;
}
}
