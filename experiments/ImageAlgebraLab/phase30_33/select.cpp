#include <iae/TemporalPlan.hpp>
#include <cstdio>
#include <cassert>
using namespace iae::damage;
int main() {
    Plan plan{};
    Profile cost{{10,9,1,2,3,4}};
    Access own{true,true,false,false};
    assert(selectPath(plan,100,own,cost)==Path::Partial);
    assert(selectPath(plan,100,{true,true,true,false},cost)==Path::Two);
    assert(selectPath(plan,100,{true,false,false,true},cost)==Path::Copy);
    assert(selectPath(plan,100,{false,true,true,true},cost)==Path::Whole);
    assert(selectPath(plan,100,own,{})==Path::Reference);
    plan.reset=true;
    assert(selectPath(plan,100,own,cost)==Path::Whole);
    unsigned total,reset;
    while (scanf_s("%u%u%u",&total,&plan.tiles,&reset)==3) {
        plan.reset=reset!=0;
        for (double& t:cost.p95) if (scanf_s("%lf",&t)!=1) return 2;
        std::printf("%d %d %d\n",coverage(plan,total),int(selectPath(plan,total,own,cost)),
            int(selectPath(plan,total,{true,false,false,true},cost)));
    }
    return 0;
}
