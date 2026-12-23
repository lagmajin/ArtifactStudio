// Phase377 stage 1b: update the partial sums of the tiles a rectangle touches.
//
// The partial sums of the whole frame are kept in a persistent buffer. When a
// region changes, only the tiles that the region touches are recomputed and
// written back at their position in the whole frame grid. The statistics of
// the frame are therefore preserved exactly, unlike the rectangle only
// aggregation.
//
// The rectangle is given by its own constant buffer: RectOrigin is the tile
// aligned origin, RectSize its size in pixels. The tile index in the whole
// frame grid follows from the absolute pixel origin of the tile.
cbuffer Constants {uint2 Size; uint2 AreaOrigin; uint2 AreaSize; uint Mode;};
cbuffer Rect {uint2 RectOrigin; uint2 RectSize;};
Texture2D<float4> Source;
RWStructuredBuffer<float4> Partials;
groupshared float4 acc[256];
[numthreads(16,16,1)]
void TileSumArea(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID){
    uint gridX=(Size.x+15)/16;
    // the absolute pixel origin of the tile this group covers
    int2 o=int2(RectOrigin)+int2(gid.xy)*16;
    float4 s=0;
    if(all(int2(o.x+(int)(lane%16),o.y+(int)(lane/16))<int2(Size))){
        float4 p=Source.Load(int3(o+int2(int(lane%16),int(lane/16)),0));
        float luma=0.2126*p.x+0.7152*p.y+0.0722*p.z;
        if(Mode==304u){
            if(p.w>0){s=float4(luma,0,0,p.w);}
        }else if(p.w>0.99f){
            if(Mode==305u){
                s=float4(p.x/p.w,p.y/p.w,p.z/p.w,1);
            }else{
                float y=luma/p.w;
                float v=(Mode==302u)?log(max(0.001,y)):((Mode==303u)?y*y:y);
                s=float4(v,0,0,1);
            }
        }
    }
    acc[lane]=s;
    GroupMemoryBarrierWithGroupSync();
    for(uint half=128u;half>0u;half>>=1u){
        if(lane<half)acc[lane]+=acc[lane+half];
        GroupMemoryBarrierWithGroupSync();
    }
    if(lane==0)Partials[(uint)(o.y/16)*gridX+(uint)(o.x/16)]=acc[0];
}
