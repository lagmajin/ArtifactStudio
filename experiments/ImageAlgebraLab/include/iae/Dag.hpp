#pragma once
#include <cstdint>

namespace iae::dag {
// Intern pure nodes inside a single immutable input/format/edge-policy context.
// Node 0 is invalid. Source keys must include source identity and revision.
enum class Op { Source, Mean5, TranslateX, Warm, Cool, Over };
using Id=unsigned;
struct Node {
    Op op;
    Id a=0,b=0;
    int offset=0;
    std::uint64_t source=0;
    bool operator==(const Node&) const = default;
};
class Graph {
    Node nodes[65]{};
    unsigned count=0;
public:
    Id intern(Node n) noexcept {
        if(n.a>count || n.b>count) return 0;
        switch(n.op){
        case Op::Source:
            if(!n.source || n.a || n.b || n.offset) return 0;
            break;
        case Op::Over:
            if(!n.a || !n.b || n.source || n.offset) return 0;
            break;
        case Op::TranslateX:
            if(!n.a || n.b || n.source || n.offset < -32 || n.offset>32) return 0;
            if(!n.offset) return n.a;
            break;
        case Op::Mean5: case Op::Warm: case Op::Cool:
            if(!n.a || n.b || n.source || n.offset) return 0;
            break;
        default: return 0;
        }
        for(Id i=1;i<=count;++i) if(nodes[i]==n) return i;
        if(count==64) return 0;
        nodes[++count]=n;
        return count;
    }
    const Node* get(Id id) const noexcept {return id && id<=count ? nodes+id : nullptr;}
    unsigned size() const noexcept {return count;}
};
struct Request {Id node; int x; bool operator==(const Request&) const=default;};
inline Request resolve(const Graph& g,Id id) noexcept {
    int x=0;
    while(auto n=g.get(id)){
        if(n->op!=Op::TranslateX) return {id,x};
        x+=n->offset;
        id=n->a;
    }
    return {};
}
// Two requests on the same horizontal line. Width includes both halos.
struct Footprint {int origin,second,span,packed,secondIndex;};
inline Footprint meanPair(const Graph& g,Request left,Request right) noexcept {
    auto n=g.get(left.node);
    if(!n || n->op!=Op::Mean5 || left.node!=right.node || left.x>right.x ||
       left.x < -32 || right.x>32) return {};
    int gap=right.x-left.x;
    int delta=gap<20?gap:20;
    return {left.x-2,right.x-2,20+gap,20+delta,delta};
}
}
