#include <iae/Speculation.hpp>
#include <cassert>
#include <limits>
#include <cstdio>
int main(){
    iae::speculation::History h;
    for(int i=0;i<8;++i){
        assert(!h.allow(1,true,true,false));
        h.observe(true,1);
    }
    assert(h.allow(1,true,true,false));
    assert(h.recentHitStreak());
    h.observe(false,1);
    assert(!h.recentHitStreak());
    for(int i=0;i<3;++i) h.observe(true,1);
    assert(h.recentHitStreak());
    assert(!h.allow(.1,true,true,false));
    assert(!h.allow(1,false,true,false));
    assert(!h.allow(1,true,false,false));
    assert(!h.allow(1,true,true,true));
    assert(!h.allow(std::numeric_limits<double>::infinity(),true,true,false));
    for(int i=0;i<5;++i) h.observe(false,1);
    assert(!h.allow(10,true,true,false));
    for(int i=0;i<16;++i) h.observe(true,1);
    assert(h.allow(1,true,true,false));
    h.observe(true,std::numeric_limits<double>::quiet_NaN());
    assert(!h.allow(10,true,true,false));
    std::puts("speculation tests passed");
}
