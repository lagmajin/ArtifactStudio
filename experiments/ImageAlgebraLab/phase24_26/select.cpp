#include <iae/PairPlan.hpp>
#include <cassert>
#include <cstdio>
#include <initializer_list>
using namespace iae::dag;
int main(){
    unsigned stage,w,count=0;
    while(scanf_s("%u%u",&stage,&w)==2){
        if(stage<24 || stage>26) return 1;
        Graph g;
        int d=stage==24?0:stage==25?4:32;
        Id src=g.intern({Op::Source,0,0,0,1}),bg=g.intern({Op::Source,0,0,0,2});
        auto layer=[&](Op op,int x){
            Id mean=g.intern({Op::Mean5,src});
            return g.intern({op,g.intern({Op::TranslateX,mean,0,x})});
        };
        auto a=layer(Op::Warm,-d),b=layer(Op::Cool,d);
        auto root=g.intern({Op::Over,a,g.intern({Op::Over,b,bg})});
        assert(match(g,root).packed);
        assert(!match(g,g.intern({Op::Over,b,g.intern({Op::Over,a,bg})})).packed);
        iae::storage::Profile p{w,w*9/16,1,stage,1};
        iae::storage::Request q{{p,1,1},{0,0,0,0},UINT64_MAX,true};
        iae::storage::Measurement rows[5]{};
        for(unsigned i=0;i<5;i++){
            auto& r=rows[i];
            unsigned same;
            if(scanf_s("%lf%u",&r.readyP95,&same)!=2) return 2;
            r.profile=p; r.kernel=i; r.bitExact=same!=0; r.validated=true;
        }
        std::printf("%u %u",stage,w);
        for(unsigned limit:{32768u,12800u,0u}){
            auto chosen=iae::dag::select(g,root,q,rows,5,limit);
            if(!chosen.row) return 3;
            std::printf(" %u",chosen.row->kernel);
        }
        q.maxAuxBytes=0;
        rows[1].validated=false;
        assert(!iae::dag::select(g,root,q,rows,5,0).row);
        std::puts("");
        ++count;
    }
    return count==6?0:4;
}
