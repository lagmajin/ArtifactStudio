// Fused glow + unsharp with a parameterised output tile.
//
// The output tile is X pixels wide and H pixels tall. The index convention and the
// accumulation order follow the inherited 16x16 kernel (phase161_165/Cached.hlsl), so
// the result is bit identical to it in the interior of the frame.
//
// Compile time options
//   SKIP       omit the glow in tiles without a bright pixel (as the inherited kernel)
//   DIRECTGLOW keep only the glow region in shared memory and read the horizontal
//              glow taps from the texture (smaller shared memory, larger tiles)
//   NOGLOW     skip the glow, keep the unsharp (cost decomposition)
//   NOUNSHARP  compute the glow, skip the unsharp (cost decomposition)
//   LOADONLY   load the region and write it back, no glow and no unsharp
#ifndef X
#define X 16
#endif
#ifndef H
#define H 16
#endif
#define TX (X+16)
#define TY (H+16)
#define GX (X+8)
#define GY (H+8)
#define NT (X*H)
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
static const float W[9]={1,8,28,56,70,56,28,8,1};
#if DIRECTGLOW
// Only the glow region is kept in shared memory. The horizontal glow sums are read
// from the texture, so the colour region no longer has to be resident.
groupshared float4 tile[GX*GY];
#else
groupshared float4 tile[TX*TY];
#endif
groupshared float3 row[TY*GX];
#if SKIP
groupshared uint activeTile;
#endif

[numthreads(X,H,1)]
void PairCS(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID){
    int2 o=int2(gid.xy)*int2(X,H);
    int2 last=int2(Size)-1;
#if SKIP
    if(lane==0)activeTile=0;
    bool bright=false;
#endif
#if DIRECTGLOW
    // only the glow region is loaded
    for(int k=lane;k<GX*GY;k+=NT){
        int2 p=clamp(o+int2(k%GX-4,k/GY-4),0,last);
        float4 c=Background.Load(int3(p,0));
        tile[k]=c;
#if SKIP
        bright=bright||any(c.rgb>1);
#endif
    }
#else
    // the blurred surface with a halo of 8
    for(int k=lane;k<TX*TY;k+=NT){
        int2 p=clamp(o+int2(k%TX-8,k/TX-8),0,last);
        float4 c=Background.Load(int3(p,0));
        tile[k]=c;
#if SKIP
        bright=bright||any(c.rgb>1);
#endif
    }
#endif
    GroupMemoryBarrierWithGroupSync();
#if LOADONLY
    if(any(id.xy>=Size))return;
#if DIRECTGLOW
    Output[id.xy]=tile[(lane/X+4)*GX+(lane%X)+4];
#else
    Output[id.xy]=tile[(lane/X+8)*TX+lane%X+8];
#endif
    return;
#endif
#if SKIP
    if(bright)InterlockedOr(activeTile,1);
    GroupMemoryBarrierWithGroupSync();
    [branch] if(activeTile!=0){
#endif
#if !NOGLOW
        // horizontal glow sums for every row of the region and for the columns 4..X+11
        for(int k=lane;k<TY*GX;k+=NT){
            int r=k/GX;
            precise float3 s=0;
#if DIRECTGLOW
            [unroll] for(int i=0;i<9;i++){
                int2 q=clamp(int2(o.x+k%GX-8+i,o.y+r-8),0,last);
                s+=W[i]*max(Background.Load(int3(q,0)).rgb-1,0);
            }
#else
            [unroll] for(int i=0;i<9;i++)s+=W[i]*max(tile[r*TX+(k%GX)+i].rgb-1,0);
#endif
            row[k]=s/256;
        }
        GroupMemoryBarrierWithGroupSync();
        // vertical glow sum and the glow value at the centre, written back into the region
        for(int k=lane;k<GX*GY;k+=NT){
            int r=k/GX;
            precise float3 s=0;
            [unroll] for(int i=0;i<9;i++)s+=W[i]*row[(r+i)*GX+(k%GX)];
#if DIRECTGLOW
            int center=k;
#else
            int center=(r+4)*TX+(k%GX)+4;
#endif
            float4 v=tile[center];
            precise float3 glow=v.rgb+.5*(s/256);
            tile[center]=float4(glow,v.a);
        }
        GroupMemoryBarrierWithGroupSync();
#endif
#if SKIP
    }
#endif
#if !NOUNSHARP
    // vertical unsharp rows
    for(int k=lane;k<X*GY;k+=NT){
        precise float3 s=0;
#if DIRECTGLOW
        [unroll] for(int i=0;i<9;i++)s+=W[i]*tile[(k/X)*GX+(k%X)+i].rgb;
#else
        [unroll] for(int i=0;i<9;i++)s+=W[i]*tile[(k/X+4)*TX+(k%X)+4+i].rgb;
#endif
        row[k]=s/256;
    }
    GroupMemoryBarrierWithGroupSync();
#endif
    if(any(id.xy>=Size))return;
#if NOUNSHARP
#if DIRECTGLOW
    float4 c0=tile[(lane/X+4)*GX+(lane%X)+4];
#else
    float4 c0=tile[(lane/X+8)*TX+lane%X+8];
#endif
    Output[id.xy]=c0;
#else
    precise float3 s=0;
    [unroll] for(int i=0;i<9;i++)s+=W[i]*row[lane+X*i];
#if DIRECTGLOW
    float4 c0=tile[(lane/X+4)*GX+(lane%X)+4];
#else
    float4 c0=tile[(lane/X+8)*TX+lane%X+8];
#endif
    precise float3 rgb=c0.rgb+.75*(c0.rgb-s/256);
    Output[id.xy]=float4(rgb,c0.a);
#endif
}
