// Phase365 stage 1: one partial sum per 16x16 tile of the aggregation area.
//
// The aggregation area is given by the constants as an origin and a size. Each
// group covers one tile of it. The partial sum is the premultiplied RGB of the
// opaque pixels (alpha > 0) and the number of opaque pixels.
// The count is kept in a separate 32 bit buffer: at 8K the opaque pixel count
// exceeds 2^24 and would not be representable exactly in float32.
cbuffer Constants {uint2 Size; uint2 AreaOrigin; uint2 AreaSize;};
Texture2D<float4> Source;
RWStructuredBuffer<float4> Partials;
RWStructuredBuffer<uint> Counts;
groupshared float3 rgbPartial[256];
groupshared uint opaquePartial[256];
[numthreads(16,16,1)]
void TileSum(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID){
    uint tilesX=(AreaSize.x+15)/16;
    int2 o=int2(AreaOrigin)+int2(gid.xy)*16;
    int2 areaEnd=int2(AreaOrigin)+int2(AreaSize);
    float3 s=0;
    uint n=0;
    if(o.x+(int)(lane%16)<areaEnd.x&&o.y+(int)(lane/16)<areaEnd.y){
        float4 c=Source.Load(int3(o+int2(int(lane%16),int(lane/16)),0));
        if(c.a>0){s=c.rgb;n=1u;}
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
        Partials[gid.y*tilesX+gid.x]=float4(rgbPartial[0],0.0);
        Counts[gid.y*tilesX+gid.x]=opaquePartial[0];
    }
}
