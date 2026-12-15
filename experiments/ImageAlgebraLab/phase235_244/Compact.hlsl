// PairCS consumes the already blurred image. Compile with -Gis.
// SPLIT=1 retains a second scratch array to trade space for fewer barriers.
#ifndef SPLIT
#define SPLIT 0
#endif
#ifndef SKIP
#define SKIP 1
#endif
cbuffer Params { uint2 Size; };
Texture2D<float4> Background;
RWTexture2D<float4> Output;
static const float W[9]={1,8,28,56,70,56,28,8,1};
groupshared float3 tile[1024];
#if SPLIT
groupshared float3 rows[768];
#else
#define rows tile
#endif
#if SKIP
groupshared uint activeTile;
#endif

[numthreads(16,16,1)]
void PairCS(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID){
    int ox=int(gid.x)*16, oy=int(gid.y)*16;
    int xmax=int(Size.x)-1, ymax=int(Size.y)-1;
    int lx=int(lane)%16, ly=int(lane)/16;
    int mid=(ly+8)*32+lx+8;
    float alpha=0;
#if SKIP
    if(lane==0) activeTile=0;
    bool bright=false;
#endif
    // Center, opposite x, opposite y, opposite corner. No extra alpha load.
    [unroll] for(int q=0;q<4;++q){
        int x=(lx+8+16*(q%2))%32, y=(ly+8+16*(q/2))%32;
        int px=clamp(ox+x-8,0,xmax), py=clamp(oy+y-8,0,ymax);
        float4 v=Background.Load(int3(px,py,0));
        tile[y*32+x]=v.rgb;
        if(q==0) alpha=v.a;
#if SKIP
        bright=bright||any(v.rgb>1);
#endif
    }
    GroupMemoryBarrierWithGroupSync();
#if SKIP
    if(bright) InterlockedOr(activeTile,1);
    GroupMemoryBarrierWithGroupSync();
    [branch] if(activeTile!=0){
#endif
        float3 h[3], center[3], glow[3];
        [unroll] for(int j=0;j<3;++j){
            int k=int(lane)+256*j;
            int x=clamp(ox+k%24-4,0,xmax)-ox+4;
            precise float3 s=0;
            [unroll] for(int i=0;i<9;++i)
                s+=W[i]*max(tile[(k/24)*32+x+i]-1,0);
            h[j]=s/256;
            if(k<576) center[j]=tile[(k/24+4)*32+k%24+4];
        }
#if !SPLIT
        GroupMemoryBarrierWithGroupSync();
#endif
        [unroll] for(int j=0;j<3;++j) rows[int(lane)+256*j]=h[j];
        GroupMemoryBarrierWithGroupSync();
        [unroll] for(int j=0;j<3;++j){
            int k=int(lane)+256*j;
            if(k<576){
                int y=clamp(oy+k/24-4,0,ymax)-oy+4;
                precise float3 s=0;
                [unroll] for(int i=0;i<9;++i) s+=W[i]*rows[(y+i)*24+k%24];
                precise float3 g=center[j]+0.5f*(s/256);
                glow[j]=g;
            }
        }
#if !SPLIT
        GroupMemoryBarrierWithGroupSync();
#endif
        [unroll] for(int j=0;j<3;++j){
            int k=int(lane)+256*j;
            if(k<576) tile[(k/24+4)*32+k%24+4]=glow[j];
        }
        GroupMemoryBarrierWithGroupSync();
#if SKIP
    }
#endif
    float3 base=tile[mid];
    float3 u[2];
    [unroll] for(int j=0;j<2;++j){
        int k=int(lane)+256*j;
        if(k<384){
            precise float3 s=0;
            [unroll] for(int i=0;i<9;++i)
                s+=W[i]*tile[(k/16+4)*32+k%16+4+i];
            u[j]=s/256;
        }
    }
#if !SPLIT
    GroupMemoryBarrierWithGroupSync();
#endif
    [unroll] for(int j=0;j<2;++j){
        int k=int(lane)+256*j;
        if(k<384) rows[k]=u[j];
    }
    GroupMemoryBarrierWithGroupSync();
    if(id.x>=Size.x || id.y>=Size.y) return;
    precise float3 s=0;
    [unroll] for(int i=0;i<9;++i) s+=W[i]*rows[int(lane)+16*i];
    precise float3 rgb=base+0.75f*(base-s/256);
    Output[id.xy]=float4(rgb,alpha);
}
