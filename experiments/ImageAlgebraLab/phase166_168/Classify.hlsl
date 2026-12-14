cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWByteAddressBuffer Args;
RWStructuredBuffer<uint> Indices;
groupshared uint bright;
[numthreads(16,16,1)]
void Classify(uint3 group:SV_GroupID,uint lane:SV_GroupIndex){
    if(!lane)bright=0;
    GroupMemoryBarrierWithGroupSync();
    bool hit=false;
    for(int k=lane;k<1024;k+=256){
        int2 p=clamp(int2(group.xy)*16+int2(k%32-8,k/32-8),0,int2(Size)-1);
        hit=hit||any(Background.Load(int3(p,0)).rgb>1);
    }
    if(hit)InterlockedOr(bright,1);
    GroupMemoryBarrierWithGroupSync();
    if(!lane){
        uint index;
        Args.InterlockedAdd(12*bright,1,index);
        uint2 grid=(Size+15)/16;
        Indices[bright*grid.x*grid.y+index]=group.x+group.y*grid.x;
    }
}
