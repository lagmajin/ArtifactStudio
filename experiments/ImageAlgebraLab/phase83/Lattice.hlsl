#include "../phase82/Periods.hlsl"

// One unit is 2^-23. Every integer in the proven range fits FP32 exactly.
int phaseUnits(uint t) {
    precise float term = Gain * 1.25 * (float(t%17) * 524288.0);
    return int(round(term));
}

[numthreads(16,16,1)]
void LatticeCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex) {
    int2 start=int2(16*(g.xy+Area.origin));
    int2 oldLo=int2(Pad);
    int2 oldHi=oldLo+Panel.zw-Panel.xy;
    bool inside=all(max(start-2,0)>=max(oldLo,Panel.xy)) &&
                all(min(start+18,int2(Size))<=min(oldHi,Panel.zw));
    if(!Reset && Frame!=0 && inside) {
        uint2 p=uint2(start)+uint2(lane%16,lane/16);
        if(all(p<Size)) {
            float4 v=Output[p];
            int prior=int(round(v.g*8388608.0));
            int step=phaseUnits(Frame)-phaseUnits(Frame-1);
            v.g=float(prior+step)*(1.0/8388608.0);
            Output[p]=v;
        }
        return;
    }
    shade(g.xy,lane,true);
}
