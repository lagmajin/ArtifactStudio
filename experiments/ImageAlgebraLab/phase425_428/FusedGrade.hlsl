// The inherited 16x16 glow + unsharp kernel, with a fixed sepia / channel-mixer
// colour matrix folded into its last step.
//
// phase425_428 sepia effect: this is the phase421_424/FusedGrade.hlsl white
// balance harness with the R/B gains replaced by the standard 3x3 sepia matrix
// (per-channel multiply/add, no texture, randomness, coordinates or sqrt). This
// is a user colour adjustment in the phase187 grade/correctColor pipeline, NOT
// the phase301_305/365_396 AE metering modes (meter.cu/reduce.hlsl gain/clamp/304,
// Gray-world balance); no exposure statistic is recomputed. The file/dxil/macro
// names (FusedGrade.hlsl, graded.dxil, PairCS, GRADE) are kept so the
// phase187/397/405/417/421 probe.cpp/build.ps1/run.py harness runs unchanged;
// defining GRADE now applies the folded sepia matrix.
//
// The body is the inherited kernel (phase161_165/Cached.hlsl) unchanged apart
// from the final colour op. The effect is applied to colour channels only; the
// alpha channel is passed through. Applied to HDR values as a multiply/add (no
// clamp), matching hue/saturation/vignette/WB on the inherited HDR chart.
//
// Compile time options (same as phase187/397/405/417/421)
//   SKIP  omit the glow in tiles without a bright pixel (as the inherited kernel)
//   GRADE apply the folded sepia matrix (phase425 reuses this macro name)
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
static const float W[9]={1,8,28,56,70,56,28,8,1};
groupshared float4 tile[1024];
groupshared float3 row[768];
#if SKIP
groupshared uint activeTile;
#endif
// Standard sepia / channel-mixer matrix. Pure per-channel multiply+add; the
// coefficients are fixed constants (no AMOUNT macro, no external resource).
float3 applySepia(float3 v){
    precise float r = 0.393*v.r + 0.769*v.g + 0.189*v.b;
    precise float g = 0.349*v.r + 0.686*v.g + 0.168*v.b;
    precise float b = 0.272*v.r + 0.534*v.g + 0.131*v.b;
    return float3(r, g, b);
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
    precise float3 se=applySepia(rgb);
    Output[id.xy]=float4(se,c.a);
#else
    Output[id.xy]=float4(rgb,c.a);
#endif
}
