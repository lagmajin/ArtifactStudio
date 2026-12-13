#pragma once
#include "Dag.hpp"
#include "StoragePlan.hpp"

namespace iae::dag {
// Only recognize Over(Warm(shift(mean)),Over(Cool(shift(mean)),background)).
// The layer order is semantic and must not be commuted.
inline Footprint match(const Graph& g,Id root) noexcept {
    auto node=[&](Id id,Op op){
        const Node* n=g.get(id);
        return n && n->op==op?n:nullptr;
    };
    auto top=node(root,Op::Over);
    if(!top) return {};
    auto warm=node(top->a,Op::Warm),lower=node(top->b,Op::Over);
    if(!warm || !lower || !node(lower->b,Op::Source)) return {};
    auto cool=node(lower->a,Op::Cool);
    if(!cool) return {};
    auto left=resolve(g,warm->a),right=resolve(g,cool->a);
    auto mean=node(left.node,Op::Mean5);
    if(!mean || !node(mean->a,Op::Source)) return {};
    return meanPair(g,left,right);
}
enum class Strategy : unsigned { Separate, Recompute, Material, Dense, Compact };
inline storage::Selection select(const Graph& g,Id root,storage::Request q,
        const storage::Measurement* rows,unsigned count,unsigned sharedLimit) noexcept {
    storage::Selection best{};
    auto f=match(g,root);
    const auto& p=q.source.profile;
    // One periodic wrap in the shader must cover the halo of the final group.
    if(!rows || !f.packed || p.width<64 || p.height<32) return best;
    for(unsigned i=0;i<count;++i){
        auto& r=rows[i];
        if(r.format!=storage::Format::Original || r.kernel>4) continue;
        unsigned images=0,shared=0;
        switch(Strategy(r.kernel)){
        case Strategy::Separate: images=2; break;
        case Strategy::Material: images=1; break;
        case Strategy::Dense: shared=320*f.span; break;
        case Strategy::Compact: shared=320*f.packed; break;
        case Strategy::Recompute: break;
        }
        if(shared>sharedLimit || 16ull*p.width*p.height*images>q.maxAuxBytes) continue;
        auto choice=storage::choose(q,&r,1);
        if(choice.row && (!best.row || choice.p95<best.p95)) best=choice;
    }
    return best;
}
}
