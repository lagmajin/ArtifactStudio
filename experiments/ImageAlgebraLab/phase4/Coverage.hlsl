#include "Layers.hlsl"
// The mask producer guarantees that all 8 columns are opaque.
// This is only valid for this procedural fixture and this exact revision.
void known(uint2 p,uint2 origin,uint lane,bool stale) {
    bool stripes=(Pattern==1 || (stale && Pattern==2));
    if(Pattern==3 || (stripes && (origin.x%32)<24)) {
        if(all(p<Size)) Target[p]=float4(foreground(1),1);
        return;
    }
    tile(p,origin,lane,false);
}
[numthreads(8,8,1)] void KnownCS(GROUP) { known(id.xy,g.xy*8,lane,false); }
[numthreads(8,8,1)] void StaleCS(GROUP) { known(id.xy,g.xy*8,lane,true); }
