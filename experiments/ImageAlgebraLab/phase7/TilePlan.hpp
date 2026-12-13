#pragma once
#include "../phase6/Precision.hpp"

namespace iae::adaptive {
using namespace iae::relaxed;
struct Key {
    unsigned width,height,sourceRevision,maskRevision,profile;
    bool operator==(const Key&) const = default;
};
enum class Requirement { Plain, Map, Formula, Unsafe };
struct Option {
    Candidate measured;
    Requirement need;
};
struct Assets {
    Key source;
    const Key* map;
    const Key* formula;
    const Key* half;
    bool preserveAlpha;
};
inline int pick(const Option* rows,unsigned count,const Key& measured,
                Assets assets,Tier tier,bool mean) {
    if(!rows || count>10 || measured!=assets.source) return -1;
    const auto matches=[&](const Key* key){return key && *key==assets.source;};
    Candidate candidates[10]{};
    for(unsigned i=0;i<count;i++){
        const auto& row=rows[i];
        if(row.need==Requirement::Unsafe) continue;
        if(row.need==Requirement::Map && !matches(assets.map)) continue;
        if(row.need==Requirement::Formula && (!matches(assets.formula) ||
           (measured.profile!=1 && measured.profile!=2))) continue;
        if(assets.preserveAlpha && (row.measured.errors.alpha>1./1048576 ||
           row.measured.errors.dtAlpha>2./1048576)) continue;
        candidates[i]=row.measured;
    }
    return iae::relaxed::select(candidates,count,{tier,true,matches(assets.half),true,true,63.73,mean});
}
}
