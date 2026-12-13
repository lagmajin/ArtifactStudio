#pragma once
#include "Dag.hpp"
#include <cstdio>

namespace iae::dag {
// Guard a top-level Over only when all uses of the skipped result are local
// to this output. The host provides the color contract and source bindings.
struct Contract {
    bool finitePremultiplied, pure, singleOutput;
    std::uint64_t coverKey, imageKey;
};
struct Guard {
    int left,right;
    bool valid;
};
inline Guard visibility(const Graph& g,Id root,Contract c) noexcept {
    if(!c.finitePremultiplied || !c.pure || !c.singleOutput ||
       !c.coverKey || !c.imageKey || c.coverKey==c.imageKey) return {};
    auto find=[&](Id id,Op op){
        auto p=g.get(id);
        return p && p->op==op?p:nullptr;
    };
    auto top=find(root,Op::Over);
    if(!top) return {};
    auto cover=find(top->a,Op::Source),under=find(top->b,Op::Over);
    if(!cover || cover->source!=c.coverKey || !under) return {};
    auto warm=find(under->a,Op::Warm),cool=find(under->b,Op::Cool);
    if(!warm || !cool) return {};
    auto a=resolve(g,warm->a),b=resolve(g,cool->a);
    if(!meanPair(g,a,b).packed) return {};
    auto image=find(g.get(a.node)->a,Op::Source);
    if(!image || image->source!=c.imageKey) return {};
    return {a.x,b.x,true};
}
inline bool emitVisibility(std::FILE* out,const Graph& g,Id root,Contract c){
    auto rule=visibility(g,root,c);
    if(!out || !rule.valid) return false;
    return std::fprintf(out,
        "#define LEFT_X (%d)\n#define RIGHT_X (%d)\n"
        "bool needsLower(float4 v){return v.a!=1.0;}\n"
        "float4 evaluateVisible(int2 p,float4 v){\n"
        "    [branch] if(!needsLower(v)) return v;\n"
        "    float4 a=warm(blurAt(p+int2(LEFT_X,0)));\n"
        "    float4 b=cool(blurAt(p+int2(RIGHT_X,0)));\n"
        "    return over(v,over(a,b));\n}\n",rule.left,rule.right)>0;
}
}
