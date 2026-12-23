// Phase385 stage 2a: the parallel reduction.
//
// The single group reduction of phase369 walks all the tile partial sums in one
// group, so its cost follows the tile count. Here the partial sums are split
// over 256 groups: each group walks a contiguous block of the buffer, one
// element per thread, and the group reduces its own threads in shared memory.
// A second pass adds the 256 sums.
//
cbuffer Constants {uint2 Size; uint2 AreaOrigin; uint2 AreaSize; uint Mode;};
StructuredBuffer<float4> Partials;
RWStructuredBuffer<float4> SliceSums;
groupshared float4 acc[256];
[numthreads(256,1,1)]
void ReduceSlice(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex){
    uint count=((AreaSize.x+15)/16)*((AreaSize.y+15)/16);
    // the group takes the block of 256 elements that starts at its index, and
    // walks it in steps of the whole grid, so the reads of a warp coalesce
    float4 s=0;
    for(uint i=gid.x*256u+lane;i<count;i+=256u*256u)s+=Partials[i];
    acc[lane]=s;
    GroupMemoryBarrierWithGroupSync();
    for(uint half=128u;half>0u;half>>=1u){
        if(lane<half)acc[lane]+=acc[lane+half];
        GroupMemoryBarrierWithGroupSync();
    }
    if(lane==0)SliceSums[gid.x]=acc[0];
}
