// The inherited 16x16 glow + unsharp kernel, with a coordinate-based vignette
// folded into its last step.
//
// phase417_420 vignette effect: this is the phase405_408/FusedGrade.hlsl
// saturation harness with the luma-preserving colour op replaced by a
// deterministic radial darkening factor computed from the dispatch
// coordinates and the render size. Unlike hue/saturation this op is NOT
// luma-preserving: it multiplies rgb by a centre-1, edge-decaying scalar.
// The file/dxil/macro names (FusedGrade.hlsl, graded.dxil, PairCS, GRADE) are
// kept so the phase187/397/405 probe.cpp/build.ps1/run.py harness runs
// unchanged; defining GRADE now applies the folded vignette.
//
// The body is the inherited kernel (phase161_165/Cached.hlsl) unchanged apart
// from the final colour op. The effect is applied to colour channels only; the
// alpha channel is passed through. No texture lookup, randomness or external
// resource is used.
//
// Compile time options (same as phase187/397/405)
//   SKIP  omit the glow in tiles without a bright pixel (as the inherited kernel)
//   GRADE apply the folded vignette (phase417 reuses this macro name)
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
#ifndef VIGNETTE_AMOUNT
#define VIGNETTE_AMOUNT 0.25
#endif
static const float W[9]={1,8,28,56,70,56,28,8,1};
groupshared float4 tile[1024];
groupshared float3 row[768];
#if SKIP
groupshared uint activeTile;
#endif
// Coordinate vignette. With ndc = (pixel/Size - 0.5)*2 the centre is 0 and a
// corner has d2 = dot(ndc,ndc) ~= 2, so factor = 1 - AMOUNT*d2 is 1 at the
// centre and ~0.5 at the corners for AMOUNT=0.25. The factor is a pure ALU
// function of id/Size; it is applied to HDR values as a multiply (no clamp),
// matching how hue/saturation were applied to the inherited HDR chart.
float3 applyVignette(float3 v, uint3 pid, uint2 sz){
    float2 ndc = (float2(pid.xy)/float2(sz) - 0.5)*2.0;
    precise float d2 = dot(ndc, ndc);
    precise float f = 1.0 - (float)VIGNETTE_AMOUNT*d2;
    return v*f;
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
    precise float3 sa=applyVignette(rgb, id, Size);
    Output[id.xy]=float4(sa,c.a);
#else
    Output[id.xy]=float4(rgb,c.a);
#endif
}
