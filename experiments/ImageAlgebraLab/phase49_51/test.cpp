#include <iae/MaskReuse.hpp>
#include <cassert>
#include <cstdio>
using namespace iae::mask;
int main(){
    Key k{1,3840,2160,2,16};
    Costs c{4,3,1,6};
    assert(select(k,{},c,3,true)==Route::Direct);
    assert(select(k,{},c,4,true)==Route::Build);
    assert(select(k,k,c,1,true)==Route::Cached);
    assert(select(k,k,c,4,false)==Route::Direct);
    assert(select(k,k,{1,2,3,4},4,true)==Route::Plain);
    for(int i=0;i<5;++i){
        Key changed=k;
        if(!i) changed.revision++;
        if(i==1) changed.width++;
        if(i==2) changed.height++;
        if(i==3) changed.tile++;
        if(i==4) changed.radius++;
        assert(select(k,changed,c,1,true)==Route::Direct);
    }
    assert(select({}, {},c,8,true)==Route::Plain);
    assert(select(k,{},c,0,true)==Route::Direct);
    std::puts("mask policy passed");
}
