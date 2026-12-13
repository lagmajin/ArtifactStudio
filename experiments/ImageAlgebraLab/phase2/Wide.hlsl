#include "Effects.hlsl"
groupshared float4 wide[80];
[numthreads(32,2,1)]
void FlowWideCS(GROUP) {
    for(uint i=lane;i<80;i+=64)
        wide[i]=advect(int2(group.xy*uint2(32,2))+int2(i%40,i/40)-int2(4,0));
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    float4 s=0;
    [unroll] for(uint j=0;j<9;j++) s+=wide[lane/32*40+lane%32+j];
    Target[id.xy]=s/9.0;
}
