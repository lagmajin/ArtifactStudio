#include <iae/Visibility.hpp>
#include <cassert>
using namespace iae::dag;
int main(){
    Graph g;
    Id src=g.intern({Op::Source,0,0,0,1});
    Id cover=g.intern({Op::Source,0,0,0,2});
    auto branch=[&](Op op,int x,Id source){
        Id mean=g.intern({Op::Mean5,source});
        return g.intern({op,g.intern({Op::TranslateX,mean,0,x})});
    };
    Id a=branch(Op::Warm,-4,src),b=branch(Op::Cool,4,src);
    Id lower=g.intern({Op::Over,a,b});
    Id root=g.intern({Op::Over,cover,lower});
    Contract c{true,true,true,2,1};
    assert(!visibility(g,g.intern({Op::Over,lower,cover}),c).valid);
    assert(!visibility(g,root,{true,true,false,2,1}).valid);
    assert(!visibility(g,root,{true,false,true,2,1}).valid);
    assert(!visibility(g,root,{false,true,true,2,1}).valid);
    assert(!visibility(g,root,{true,true,true,1,2}).valid);
    Id other=branch(Op::Cool,4,cover);
    Id bad=g.intern({Op::Over,cover,g.intern({Op::Over,a,other})});
    assert(!visibility(g,bad,c).valid);
    std::FILE* f=nullptr;
    if(fopen_s(&f,"Guard.hlsli","wb")) return 1;
    bool ok=emitVisibility(f,g,root,c);
    return std::fclose(f)==0 && ok?0:2;
}
