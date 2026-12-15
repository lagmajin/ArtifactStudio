#pragma once
#include "../phase275_284/Planner.hpp"
#include "Profile.hpp"

namespace iae295 {
using namespace iae275;
struct Choice {
    const char* name;
    Policy policy;
    double ms;
    size_t peak;
};
struct Choices {
    std::array<Choice,6> options{};
    int count=0;
    int selected=0;
    const Choice& winner() const {return options.at(selected);}
};

// Calibrated on sparse light. Use a caller's estimate of the fraction of
// active rows only when available for the actual BGU input, after any prefix.
inline double estimate(const Plan& plan,Policy p,double mp,double activity=.25){
    using namespace profile;
    double total=0;
    for(const auto& s:plan.steps){
        if(s=="CM") total+=(p.specializeCM?kspecial:kCM)(mp);
        else if(s=="MC") total+=kMC(mp);
        else if(s=="C") total+=kC(mp);
        else if(s=="M") total+=kM(mp);
        else if(s=="B") total+=kB(mp);
        else if(s=="G") total+=kG(mp);
        else if(s=="U") total+=kU(mp);
        else if(s=="W") total+=kW(mp);
        else if(s=="CMB") total+=kCMB(mp);
        else if(s=="CMBW") total+=kCMBW(mp);
        else if(s=="BGU"){
            double dark=(p.denseGlow?kdense0:kbgu0)(mp);
            double sparse=(p.denseGlow?kdense1:kbgu1)(mp);
            double dense=(p.denseGlow?kdense2:kbgu2)(mp);
            total+=activity<=.25 ? dark+(sparse-dark)*(4*activity)
                                  : sparse+(dense-sparse)*((activity-.25)/.75);
        }else total+=kCMCM(mp)*(s.size()/4.);
    }
    // Estimate one temporary allocation shared by all cuts. Use a nonnegative
    // residual because short sequences may run faster with hot caches.
    if(plan.steps.size()>1){
        double a=ksplitwarp(mp)-kCMB(mp)-kW(mp);
        double b=ksplitglow(mp)-kB(mp)-kG(mp)-kU(mp);
        total+=std::max(0.,(a+b)*.5);
    }
    return total;
}

// No reads of source, mask or flow. r must cover vertical displacement if W
// occurs. execute() checks actual displacement again, including stale hints.
inline Choices choose(std::string_view code,int w,int h,int r,size_t budget,double activity=.25){
    if(!(activity>=0 && activity<=1)) throw std::invalid_argument("row activity");
    auto base=compile(code,w,h,r,budget);
    auto has=[&](const char* key){
        return std::find(base.steps.begin(),base.steps.end(),key)!=base.steps.end();
    };
    Choices out;
    double mp=double(w)*h/1e6;
    auto add=[&](const char* name,Policy policy){
        try{
            Plan alternate;
            if(policy.splitGlow||policy.splitWarp) alternate=compile(code,w,h,r,budget,true,policy);
            const Plan& plan=alternate.steps.empty()?base:alternate;
            double t=estimate(plan,policy,mp,activity);
            int id=out.count++;
            out.options.at(id)={name,policy,t,plan.peak};
            if(t<out.winner().ms) out.selected=id;
        }catch(const std::length_error&){ /* alternative exceeds budget */ }
    };
    add("control",{});
    bool cm=has("CM");
    if(cm) add("cm",{true});
    if(has("BGU")){
        add("dense",{false,true});
        if(cm) add("cm+dense",{true,true});
        add("split-glow",{true,false,false,true});
    }
    if(has("CMBW")) add("split-warp",{cm,false,true});
    // Keep the prior policy on a near tie. Unlike online tuning this is a
    // deterministic arithmetic margin, not a confidence interval.
    if(out.winner().ms>=out.options[0].ms*.99) out.selected=0;
    return out;
}
inline Plan render(std::string_view code,int w,int h,const Job& job,size_t budget,
                   const Choice& selected){
    try{
        return execute(code,w,h,job,budget,true,selected.policy);
    }catch(const std::length_error&){
        if(!selected.policy.splitWarp && !selected.policy.splitGlow) throw;
        return execute(code,w,h,job,budget);
    }
}
}
