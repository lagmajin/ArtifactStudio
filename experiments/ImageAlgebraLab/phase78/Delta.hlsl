#include "../phase58/Record.hlsl"

// Valid only for Stage 31, consecutive frames, fixed gain, same panel size
// and an exclusively owned, initialized RGBA32F UAV.
void delta(uint2 group,uint lane,bool refresh){
    int2 start=int2(16*(group+Area.origin));
    int2 lo=max(start-2,0);
    int2 hi=min(start+18,int2(Size));
    int2 oldLo=int2(Pad);
    int2 oldHi=oldLo+Panel.zw-Panel.xy;
    bool interior=all(lo>=max(oldLo,Panel.xy)) && all(hi<=min(oldHi,Panel.zw));
    if(!Reset && !refresh && interior){
        uint2 p=uint2(start)+uint2(lane%16,lane/16);
        if(all(p<Size)){
            float4 v=Output[p];
            precise float dq=(float(Frame%17)-float((Frame-1)%17))*(1./16.);
            v.g+=Gain*1.25*dq;
            Output[p]=v;
        }
        return;
    }
    shade(group,lane,true);
}
[numthreads(16,16,1)] void DeltaCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex){
    delta(g.xy,lane,false);
}
[numthreads(16,16,1)] void RefreshCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex){
    delta(g.xy,lane,Frame%16==0);
}
