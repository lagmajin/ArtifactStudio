#include <iae/Dag.hpp>
#include <cassert>
#include <cstdio>
#include <cstdlib>
using namespace iae::dag;
int main(int argc,char** argv){
    if(argc!=2) return 1;
    const int stage=std::atoi(argv[1]);
    if(stage<24 || stage>26) return 2;
    int d=stage==24?0:stage==25?4:32;
    Graph g;
    auto src=g.intern({Op::Source,0,0,0,1});
    auto bg=g.intern({Op::Source,0,0,0,2});
    auto branch=[&](Op op,int offset){
        Id blur=g.intern({Op::Mean5,src});
        return g.intern({op,g.intern({Op::TranslateX,blur,0,offset})});
    };
    Id a=branch(Op::Warm,-d),b=branch(Op::Cool,d);
    Id root=g.intern({Op::Over,a,g.intern({Op::Over,b,bg})});
    assert(root && g.size()==(d?9u:7u));
    Request left=resolve(g,g.get(a)->a),right=resolve(g,g.get(b)->a);
    assert(left.node==right.node && ((left==right)==(d==0)));
    auto f=meanPair(g,left,right);
    assert(f.packed && f.packed<=f.span && f.packed<=40);
    assert(!g.intern({Op::Over,root,64}));
    assert(!g.intern({Op::TranslateX,src,0,33}));
    assert(g.intern({Op::Over,b,a})!=g.intern({Op::Over,a,b}));
    assert(!meanPair(g,left,{g.intern({Op::Mean5,bg}),right.x}).packed);
    std::FILE* out=nullptr;
    if(fopen_s(&out,"Pair.hlsli","wb")) return 3;
    std::fprintf(out,"#define LEFT_X (%d)\n#define RIGHT_X %d\n#define SPAN %d\n"
        "#define PACKED %d\n#define SECOND %d\n#define SAME_POINT %d\n",
        left.x,right.x,f.span,f.packed,f.secondIndex,int(left==right));
    return std::fclose(out)!=0;
}
