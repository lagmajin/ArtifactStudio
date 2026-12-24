// The inherited 16x16 glow + unsharp kernel, with a luma-preserving saturation
// adjustment folded into its last step.
//
// phase405_408 saturation effect: this is the phase397_400/FusedGrade.hlsl hue
// harness with the Rodrigues hue rotation replaced by the standard Rec.709
// luma-preserving saturation y + SAT*(v-y). The file/dxil/macro names
// (FusedGrade.hlsl, graded.dxil, PairCS, GRADE) are kept so the
// phase187/397 probe.cpp/build.ps1/run.py harness runs unchanged; defining
// GRADE now applies the folded saturation instead of hue/gain-lift.
//
// The body is the inherited kernel (phase161_165/Cached.hlsl) unchanged apart
// from the final colour op. The effect is applied to colour channels only; the
// alpha channel is passed through.
//
// Compile time options (same as phase187/397)
//   SKIP  omit the glow in tiles without a bright pixel (as the inherited kernel)
//   GRADE apply the folded saturation (phase405 reuses this macro name)
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
static const float3 LUMA3 = float3(0.2126,0.7152,0.0722);
#ifndef SATURATION
#define SATURATION 1.3
#endif
static const float W[9]={1,8,28,56,70,56,28,8,1};
groupshared float4 tile[1024];
groupshared float3 row[768];
#if SKIP
groupshared uint activeTile;
#endif
// Rec.709 luma-preserving saturation. With y=dot(v,LUMA3) and y_vec=(y,y,y),
// LUMA . (y_vec + SAT*(v-y_vec)) = y + SAT*(Y - y); since y=Y, luma Y is
// unchanged for every SAT.
float3 applySaturation(float3 v){
    precise float y = dot(v, LUMA3);
    precise float3 yv = float3(y,y,y);
    precise float3 r = yv + (float)SATURATION*(v - yv);
    return r;
}
[numthreads(16,16,1)]
void PairCS(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID){
    int2 o=int2(gid.xy)*16;
    int2 last=int2(Size)-1;
#if SKIP
    if(lane==0)activeTile=0;
    bool bright=false;
#endif
    for(int k=lane;k<1024;k+=256){
        int2 p=clamp(o+int2(k%32-8,k/32-8),0,last);
        float4 c=Background.Load(int3(p,0));
        tile[k]=c;
#if SKIP
        bright=bright||any(c.rgb>1);
#endif
    }
    GroupMemoryBarrierWithGroupSync();
#if SKIP
    if(bright)InterlockedOr(activeTile,1);
    GroupMemoryBarrierWithGroupSync();
    [branch] if(activeTile!=0){
#endif
        for(int k=lane;k<768;k+=256){
            int x=clamp(o.x+k%24-4,0,last.x)-o.x+4;
            precise float3 s=0;
            [unroll] for(int i=0;i<9;i++)s+=W[i]*max(tile[(k/24)*32+x+i].rgb-1,0);
            row[k]=s/256;
        }
        GroupMemoryBarrierWithGroupSync();
        for(int k=lane;k<576;k+=256){
            int y=clamp(o.y+k/24-4,0,last.y)-o.y+4;
            precise float3 s=0;
            [unroll] for(int i=0;i<9;i++)s+=W[i]*row[(y+i)*24+k%24];
            int center=(k/24+4)*32+k%24+4;
            float4 c=tile[center];
            precise float3 glow=c.rgb+.5*(s/256);
            tile[center]=float4(glow,c.a);
        }
        GroupMemoryBarrierWithGroupSync();
#if SKIP
    }
#endif
    for(int k=lane;k<384;k+=256){
        precise float3 s=0;
        [unroll] for(int i=0;i<9;i++)s+=W[i]*tile[(k/16+4)*32+k%16+4+i].rgb;
        row[k]=s/256;
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size))return;
    precise float3 s=0;
    [unroll] for(int i=0;i<9;i++)s+=W[i]*row[lane+16*i];
    float4 c=tile[(lane/16+8)*32+lane%16+8];
    precise float3 rgb=c.rgb+.75*(c.rgb-s/256);
#if GRADE
    precise float3 sa=applySaturation(rgb);
    Output[id.xy]=float4(sa,c.a);
#else
    Output[id.xy]=float4(rgb,c.a);
#endif
}
