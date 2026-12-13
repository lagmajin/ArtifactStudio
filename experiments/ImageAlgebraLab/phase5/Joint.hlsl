#include "Temporal.hlsl"

// Compute the temporal sum at each spatial input point, then apply G once.
[numthreads(8,8,1)] void FirstCS(GR) {
    for(uint n=lane;n<144;n+=64) {
        int2 p=int2(g.xy*8)+int2(n%12,n/12)-2;
        pixels[n]=mix3(sampleAt(p,0),sampleAt(p,1),sampleAt(p,2));
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    precise float4 z=0;
    [unroll] for(uint y=0;y<5;y++)
        [unroll] for(uint x=0;x<5;x++)
            z+=pixels[(lane/8+y)*12+lane%8+x]*(K[x]*K[y]);
    Output[id.xy]=z;
}

// Only valid for rigid translation by (3,1) pixels/frame on a periodic domain.
groupshared float4 patchData[252];
float4 atAge(uint lane,uint age) {
    uint d=Frame-timeAt(age);
    uint base=(lane/8+d)*18+lane%8+3*d;
    precise float4 z=0;
    [unroll] for(uint y=0;y<5;y++)
        [unroll] for(uint x=0;x<5;x++)
            z+=patchData[base+y*18+x]*(K[x]*K[y]);
    return z;
}
[numthreads(8,8,1)] void JointCS(GR) {
    for(uint n=lane;n<252;n+=64) {
        int2 p=int2(g.xy*8)+int2(n%18,n/18)-2;
        patchData[n]=sampleAt(p,0);
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    Output[id.xy]=mix3(atAge(lane,0),atAge(lane,1),atAge(lane,2));
}
