// PairCS consumes the already blurred image. Compile with -Gis.
// SPLIT=1 retains a second scratch array to trade space for fewer barriers.
#ifndef SPLIT
#define SPLIT 0
#endif
#ifndef SKIP
#define SKIP 1
#endif
// LAYOUT 0: original; 1: unsharp rows in border; 2: disjoint glow panel.
#ifndef LAYOUT
#define LAYOUT 0
#endif
#if LAYOUT && SPLIT
#error LAYOUT requires SPLIT=0
#endif
// 1: row support, 2: conservative Cartesian product of row and column support.
#ifndef SUPPORT
#define SUPPORT 0
#endif
#if SUPPORT && !SKIP
#error SUPPORT requires SKIP
#endif
cbuffer Params { uint2 Size; };
Texture2D<float4> Background;
RWTexture2D<float4> Output;
static const float W[9]={1,8,28,56,70,56,28,8,1};
#if LAYOUT == 2
groupshared float3 tile[1344];
#else
groupshared float3 tile[1024];
#endif

// Outside the live 24x24 center: four top rows, four bottom rows,
// then 16 pairs of left/right four-pixel margins.
int borderIndex(int k){
    if(k<128) return k;
    if(k<256) return k+768;
    int t=k-256;
    return (4+t/8)*32+t%8+(t%8>=4 ? 24 : 0);
}
#if SPLIT
groupshared float3 rows[768];
#else
#define rows tile
#endif
#if SKIP
groupshared uint activeTile;
#if SUPPORT == 2
groupshared uint activeCols;
#endif
#endif

[numthreads(16,16,1)]
void PairCS(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID){
    int ox=int(gid.x)*16, oy=int(gid.y)*16;
    int xmax=int(Size.x)-1, ymax=int(Size.y)-1;
    int lx=int(lane)%16, ly=int(lane)/16;

    float alpha=0;
#if SKIP
    if(lane==0) activeTile=0;
#if SUPPORT
    uint rowBits=0u;
#if SUPPORT == 2
    if(lane==0) activeCols=0u;
    uint colBits=0u;
#endif
#else
    bool bright=false;
#endif
#endif
    // Center, opposite x, opposite y, opposite corner. No extra alpha load.
    [unroll] for(int q=0;q<4;++q){
        int x=(lx+8+16*(q%2))%32, y=(ly+8+16*(q/2))%32;
        int px=clamp(ox+x-8,0,xmax), py=clamp(oy+y-8,0,ymax);
        float4 v=Background.Load(int3(px,py,0));
        tile[y*32+x]=v.rgb;
        if(q==0) alpha=v.a;
#if SKIP
#if SUPPORT
        if(any(v.rgb>1)){
            rowBits|=1u<<y;
#if SUPPORT == 2
            colBits|=1u<<x;
#endif
        }
#else
        bright=bright||any(v.rgb>1);
#endif
#endif
    }
    GroupMemoryBarrierWithGroupSync();
    int start=132, pitch=32;
#if LAYOUT
    bool packed=false;
#endif
#if SKIP
#if SUPPORT
    if(rowBits!=0u) InterlockedOr(activeTile,rowBits);
#if SUPPORT == 2
    if(colBits!=0u) InterlockedOr(activeCols,colBits);
#endif
#else
    if(bright) InterlockedOr(activeTile,1);
#endif
    GroupMemoryBarrierWithGroupSync();
    [branch] if(activeTile!=0){
#endif
#if LAYOUT == 2
        start=768;
        pitch=24;
        packed=true;
#endif
        float3 h[3], center[3], glow[3];
        [unroll] for(int j=0;j<3;++j){
            int k=int(lane)+256*j;
            int x=clamp(ox+k%24-4,0,xmax)-ox+4;
            precise float3 s=0;
#if SUPPORT
            bool useH=(activeTile & (1u<<(k/24)))!=0u;
#if SUPPORT == 2
            useH=useH && (activeCols & (511u<<x))!=0u;
#endif
            [branch] if(useH)
#endif
            {
                [unroll] for(int i=0;i<9;++i)
                    s+=W[i]*max(tile[(k/24)*32+x+i]-1,0);
            }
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
#if SUPPORT
                bool useV=(activeTile & (511u<<y))!=0u;
#if SUPPORT == 2
                int x0=clamp(ox+k%24-4,0,xmax)-ox+4;
                useV=useV && (activeCols & (511u<<x0))!=0u;
#endif
                [branch] if(useV)
#endif
                {
                    [unroll] for(int i=0;i<9;++i) s+=W[i]*rows[(y+i)*24+k%24];
                }
                precise float3 g=center[j]+0.5f*(s/256);
                glow[j]=g;
            }
        }
#if !SPLIT && LAYOUT != 2
        GroupMemoryBarrierWithGroupSync();
#endif
        [unroll] for(int j=0;j<3;++j){
            int k=int(lane)+256*j;
            if(k<576) tile[start+(k/24)*pitch+k%24]=glow[j];
        }
        GroupMemoryBarrierWithGroupSync();
#if SKIP
    }
#endif
    float3 base=tile[start+(ly+4)*pitch+lx+4];
    float3 u[2];
    [unroll] for(int j=0;j<2;++j){
        int k=int(lane)+256*j;
        if(k<384){
            precise float3 s=0;
            [unroll] for(int i=0;i<9;++i)
                s+=W[i]*tile[start+(k/16)*pitch+k%16+i];
            u[j]=s/256;
        }
    }
#if !SPLIT && LAYOUT == 0
    GroupMemoryBarrierWithGroupSync();
#endif
    [unroll] for(int j=0;j<2;++j){
        int k=int(lane)+256*j;
        if(k<384){
#if LAYOUT
            rows[packed ? k : borderIndex(k)]=u[j];
#else
            rows[k]=u[j];
#endif
        }
    }
    GroupMemoryBarrierWithGroupSync();
    if(id.x>=Size.x || id.y>=Size.y) return;
    precise float3 s=0;
    [unroll] for(int i=0;i<9;++i){
        int k=int(lane)+16*i;
#if LAYOUT
        s+=W[i]*rows[packed ? k : borderIndex(k)];
#else
        s+=W[i]*rows[k];
#endif
    }
    precise float3 rgb=base+0.75f*(base-s/256);
    Output[id.xy]=float4(rgb,alpha);
}
