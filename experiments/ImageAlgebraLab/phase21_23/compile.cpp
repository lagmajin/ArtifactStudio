#include <iae/Stencil.hpp>
#include <iae/Chain.hpp>
#include <cassert>
using namespace iae::stencil;
static Scratch scratch;
bool writeKernel(const char* path,const Node& n){
    std::FILE* f=nullptr;
    if(fopen_s(&f,path,"wb")!=0) return false;
    bool ok=emit(n,scratch,f);
    return std::fclose(f)==0 && ok;
}
int main(){
    using F=iae::chain::Op;
    constexpr F graph[]={F::Bright,F::Box5,F::Tone,F::Box5,F::Tone};
    std::FILE* out=nullptr;
    if(fopen_s(&out,"Edges.hlsli","wb")!=0) return 3;
    for(unsigned a=0;a<5;a++)
        for(unsigned b=a+1;b<=5;b++)
            if(!iae::chain::emit(out,graph,5,a,b)) return 4;
    if(std::fclose(out)) return 5;
    Node src{Op::Input};
    Node disk{Op::Disk,&src,nullptr,4};
    Node shifted{Op::Shift,&disk,nullptr,0,{-2,0,2}};
    Node small{Op::Box,&src,nullptr,1},large{Op::Box,&src,nullptr,2};
    Node minus{Op::Scale,&small,nullptr,0,{},{-1,2}};
    Node plus{Op::Scale,&large,nullptr,0,{},{1,2}};
    Node sum{Op::Add,&src,&minus},root{Op::Add,&sum,&plus};
    Node cycle{Op::Add}; cycle.a=cycle.b=&cycle;
    assert(!emit(cycle,scratch,stdout));
    Node invalid{Op::Scale,&src,nullptr,0,{},{1,0}};
    assert(!emit(invalid,scratch,stdout));
    Node huge{Op::Box,&src,nullptr,9};
    assert(!emit(huge,scratch,stdout));
    return writeKernel("Disk.hlsli",shifted) && writeKernel("Generated.hlsli",root)?0:2;
}
