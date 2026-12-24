// The inherited 16x16 glow + unsharp kernel, with a 1D curves LUT lookup folded
// into its last step.
//
// phase401_404 LUT/Curves effect: phase397_400/FusedGrade.hlsl hue rotation is
// replaced by a 256-entry monotone curves table read with Texture2D.Load (no
// SamplerState). The file/dxil/macro names (FusedGrade.hlsl, graded.dxil,
// PairCS, GRADE) are kept so the phase187/397 probe.cpp/build.ps1/run.py harness
// runs; defining GRADE now applies the folded LUT lookup.
//
// The body is the inherited kernel (phase161_165/Cached.hlsl) unchanged apart
// from the final colour op. Applied to colour channels only; alpha is passed.
//
// Compile time options (same as phase187/397)
//   SKIP  omit the glow in tiles without a bright pixel (as the inherited kernel)
//   GRADE apply the folded curves LUT (phase401 reuses this macro name)
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
Texture2D<float4> Lut;
static const float W[9]={1,8,28,56,70,56,28,8,1};
groupshared float4 tile[1024];
groupshared float3 row[768];
#if SKIP
groupshared uint activeTile;
#endif
// Curves are an SDR 0..1 tone mapping: HDR (>1) and negative values clamp to the
// table ends. nearest entry with the same floor(x*255+0.5) rule as reference.py.
float3 applyCurves(float3 rgb){
    float3 u = saturate(rgb);
    int3 idx = clamp((int3)floor(u*255.0+0.5), int3(0,0,0), int3(255,255,255));
    float r = Lut.Load(int3(idx.r,0,0)).r;
    float g = Lut.Load(int3(idx.g,0,0)).g;
    float b = Lut.Load(int3(idx.b,0,0)).b;
    return float3(r,g,b);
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
    precise float3 cu=applyCurves(rgb);
    Output[id.xy]=float4(cu,c.a);
#else
    Output[id.xy]=float4(rgb,c.a);
#endif
}
