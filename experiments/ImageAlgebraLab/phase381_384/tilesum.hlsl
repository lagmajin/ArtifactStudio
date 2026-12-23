// Phase369 stage 1: per tile partial sums for the five exposure modes.
//
// The definitions follow the CUDA reference (phase301_305/meter.cu) exactly:
//   301 mean          y = luma(p)/p.w over the pixels with p.w > 0.99
//   302 log mean      the same, but log(max(0.001, y))
//   303 rms           the same, but y*y
//   304 alpha weighted luma(p) weighted by p.w over the pixels with p.w > 0
//   305 gray world    p.rgb/p.w over the pixels with p.w > 0.99
//
// The partial sums are kept in four components: the three colour channels and
// a count (or the alpha sum for mode 304).
cbuffer Constants {uint2 Size; uint2 AreaOrigin; uint2 AreaSize; uint Mode;};
Texture2D<float4> Source;
RWStructuredBuffer<float4> Partials;
groupshared float4 acc[256];
[numthreads(16,16,1)]
void TileSum(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID){
    uint tilesX=(AreaSize.x+15)/16;
    int2 o=int2(AreaOrigin)+int2(gid.xy)*16;
    int2 areaEnd=int2(AreaOrigin)+int2(AreaSize);
    float4 s=0;
    if(o.x+(int)(lane%16)<areaEnd.x&&o.y+(int)(lane/16)<areaEnd.y){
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
    if(lane==0)Partials[gid.y*tilesX+gid.x]=acc[0];
}
