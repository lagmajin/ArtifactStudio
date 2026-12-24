// The inherited 16x16 glow + unsharp kernel, with a luma-preserving hue
// rotation folded into its last step.
//
// phase397_400 hue effect: this is the phase187/FusedGrade.hlsl harness with the
// per-channel affine grade replaced by a Rec.709 luma-axis hue rotation. The
// file/dxil/macro names (FusedGrade.hlsl, graded.dxil, PairCS, GRADE) are kept so
// the phase187 probe.cpp/build.ps1/run.py harness runs unchanged; defining GRADE
// now applies the folded hue rotation instead of gain/lift.
//
// The body is the inherited kernel (phase161_165/Cached.hlsl) unchanged apart
// from the final colour op. The effect is applied to colour channels only; the
// alpha channel is passed through.
//
// Compile time options (same as phase187)
//   SKIP  omit the glow in tiles without a bright pixel (as the inherited kernel)
//   GRADE apply the folded hue rotation (phase397 reuses this macro name)
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
static const float3 LUMA3 = float3(0.2126,0.7152,0.0722);
#ifndef HUE_ANGLE
#define HUE_ANGLE 0.5235987756
#endif
static const float W[9]={1,8,28,56,70,56,28,8,1};
groupshared float4 tile[1024];
groupshared float3 row[768];
#if SKIP
groupshared uint activeTile;
#endif
// Rotate v around the Rec.709 luma (white-black) axis by HUE_ANGLE. Rodrigues
// preserves the component along the axis, and Y = dot(LUMA3,v) = |LUMA3|*(k.v),
// so luma is unchanged.
float3 hueRotate(float3 v){
    float3 k = normalize(LUMA3);
    precise float c = cos((float)HUE_ANGLE);
    precise float s = sin((float)HUE_ANGLE);
    precise float3 vc = v*c;
    precise float3 kv = cross(k,v);
    precise float3 ks = kv*s;
    precise float3 kd = k*dot(k,v)*(1.0-c);
    precise float3 r = vc+ks+kd;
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
    precise float3 hu=hueRotate(rgb);
    Output[id.xy]=float4(hu,c.a);
#else
    Output[id.xy]=float4(rgb,c.a);
#endif
}
