// The inherited 16x16 glow + unsharp kernel, with a per channel curve lookup
// folded into its last step.
//
// The body is the inherited kernel (phase161_165/Cached.hlsl) unchanged, so the
// result without the curve is bit identical to it. The curve is a variable width
// table per channel, sampled with a linear interpolation, so the applied value
// differs from a plain per pixel arithmetic.
//
// Compile time options
//   SKIP  omit the glow in tiles without a bright pixel (as the inherited kernel)
//   CURVE apply the curve lookup
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
Texture2D<float4> Curve;
RWTexture2D<float4> Output;
static const float W[9]={1,8,28,56,70,56,28,8,1};
groupshared float4 tile[1024];
groupshared float3 row[768];
#if SKIP
groupshared uint activeTile;
#endif

// one channel of the curve, linear interpolation over the table entries
// the table is variable width and 3 tall, one row per colour channel
float curve1(float v,int ch){
    uint width,height;
    Curve.GetDimensions(width,height);
    precise float t=saturate(v)*float(width-1);
    precise float i0=floor(t);
    precise float f=t-i0;
    precise int x0=int(i0);
    precise int x1=min(x0+1,int(width)-1);
    precise float a=Curve.Load(int3(x0,ch,0)).r;
    precise float b=Curve.Load(int3(x1,ch,0)).r;
    return lerp(a,b,f);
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
#if CURVE
    // three curve lookups, one per channel
    precise float3 curved=float3(curve1(rgb.r,0),curve1(rgb.g,1),curve1(rgb.b,2));
    Output[id.xy]=float4(curved,c.a);
#else
    Output[id.xy]=float4(rgb,c.a);
#endif
}
