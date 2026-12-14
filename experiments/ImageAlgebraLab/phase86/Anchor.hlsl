#include "../phase85/Color.hlsl"

// Write to the cache UAV once. Rebind as t1 for reconstruction.
[numthreads(16,16,1)]
void AnchorCS(uint3 id:SV_DispatchThreadID) {
    if(all(id.xy<Size)) Output[id.xy]=direct(id.xy,0,0.625);
}
[numthreads(16,16,1)]
void RecolorCS(uint3 id:SV_DispatchThreadID) {
    uint2 p=id.xy;
    if(any(p>=Size)) return;
    if(AnimateAlpha) {
        Output[p]=direct(p,colorAt(Frame),opacity());
        return;
    }
    precise float4 v=Cache.Load(int3(p,0));
    v.rgb+=colorAt(Frame)*0.625*0.73*(float(coverage(p))/25);
    Output[p]=v;
}
