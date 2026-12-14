cbuffer Params {uint2 Size;};
Texture2D<float4> Background, Previous;
RWStructuredBuffer<uint> FlagsOut;
StructuredBuffer<uint> Flags;
RWByteAddressBuffer Args;
RWStructuredBuffer<uint> Indices;
groupshared uint modified;

[numthreads(16,16,1)]
void Detect(uint3 group:SV_GroupID,uint3 id:SV_DispatchThreadID,uint lane:SV_GroupIndex){
    if(!lane)modified=0;
    GroupMemoryBarrierWithGroupSync();
    if(all(id.xy<Size)){
        if(any(asuint(Background[id.xy])!=asuint(Previous[id.xy])))InterlockedOr(modified,1);
    }
    GroupMemoryBarrierWithGroupSync();
    if(!lane)FlagsOut[group.x+group.y*((Size.x+15)/16)]=modified;
}
[numthreads(16,16,1)]
void Expand(uint3 id:SV_DispatchThreadID){
    int2 grid=int2((Size+15)/16);
    if(any(id.xy>=uint2(grid)))return;
    uint changed=0;
    [unroll] for(int y=-1;y<=1;y++)
        [unroll] for(int x=-1;x<=1;x++){
            int2 q=clamp(int2(id.xy)+int2(x,y),0,grid-1);
            changed|=Flags[q.x+q.y*grid.x];
        }
    if(changed){
        uint slot;
        Args.InterlockedAdd(0,1,slot);
        Indices[slot]=id.x+id.y*grid.x;
    }
}
