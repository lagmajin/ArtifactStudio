// The inherited 16x16 glow + unsharp kernel, with a white-balance /
// colour-temperature channel gain folded into its last step.
//
// phase421_424 white-balance effect: this is the phase417_420/FusedGrade.hlsl
// vignette harness with the coordinate darkening replaced by fixed R/B gains
// (warm shift: R up, B down, G unchanged). This is a user colour adjustment in
// the phase187 grade/correctColor pipeline, NOT the phase301_305/365_396 AE
// metering modes (meter.cu/reduce.hlsl gain/clamp/304); no exposure statistic is
// recomputed. The file/dxil/macro names (FusedGrade.hlsl, graded.dxil, PairCS,
// GRADE) are kept so the phase187/397/405/417 probe.cpp/build.ps1/run.py
// harness runs unchanged; defining GRADE now applies the folded WB gain.
//
// The body is the inherited kernel (phase161_165/Cached.hlsl) unchanged apart
// from the final colour op. The effect is applied to colour channels only; the
// alpha channel is passed through. No texture lookup, coordinates, randomness
// or external resource is used.
//
// Compile time options (same as phase187/397/405/417)
//   SKIP  omit the glow in tiles without a bright pixel (as the inherited kernel)
//   GRADE apply the folded white balance (phase421 reuses this macro name)
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
#ifndef WB_AMOUNT
#define WB_AMOUNT 0.1
#endif
static const float W[9]={1,8,28,56,70,56,28,8,1};
groupshared float4 tile[1024];
groupshared float3 row[768];
#if SKIP
groupshared uint activeTile;
#endif
// Fixed warm white-balance gains. AMOUNT=0.1 gives R*1.1, G*1.0, B*0.9.
// Pure per-channel multiply; applied to HDR values as a multiply (no clamp),
// matching how hue/saturation/vignette were applied to the inherited HDR chart.
float3 applyWhiteBalance(float3 v){
    precise float r = v.r * (1.0 + (float)WB_AMOUNT);
    precise float b = v.b * (1.0 - (float)WB_AMOUNT);
    return float3(r, v.g, b);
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
    precise float3 wb=applyWhiteBalance(rgb);
    Output[id.xy]=float4(wb,c.a);
#else
    Output[id.xy]=float4(rgb,c.a);
#endif
}
