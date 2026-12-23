// Phase365 stage 2: reduce the tile partial sums into the mean.
//
// A single group of 256 threads walks the partial sums in a grid stride loop
// and reduces them in shared memory. The result is the mean RGB of the opaque
// pixels of the aggregation area and the opaque pixel count.
cbuffer Constants {uint2 Size; uint2 AreaOrigin; uint2 AreaSize;};
StructuredBuffer<float4> Partials;
StructuredBuffer<uint> Counts;
RWStructuredBuffer<float4> Mean;
RWStructuredBuffer<uint> MeanCount;
groupshared float3 rgbPartial[256];
groupshared uint opaquePartial[256];
[numthreads(256,1,1)]
void Reduce(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex){
    uint count=((AreaSize.x+15)/16)*((AreaSize.y+15)/16);
    float3 s=0;
    uint n=0;
    for(uint i=lane;i<count;i+=256){
        s+=Partials[i].rgb;
        n+=Counts[i];
    }
    rgbPartial[lane]=s;
    opaquePartial[lane]=n;
    GroupMemoryBarrierWithGroupSync();
    for(uint half=128u;half>0u;half>>=1u){
        if(lane<half){
            rgbPartial[lane]+=rgbPartial[lane+half];
            opaquePartial[lane]+=opaquePartial[lane+half];
        }
        GroupMemoryBarrierWithGroupSync();
    }
    if(lane==0){
        float3 mean=opaquePartial[0]>0?rgbPartial[0]/float(opaquePartial[0]):float3(0,0,0);
        Mean[0]=float4(mean,0.0);
        // the count is kept as an integer: at 8K it exceeds 2^24
        MeanCount[0]=opaquePartial[0];
    }
}
