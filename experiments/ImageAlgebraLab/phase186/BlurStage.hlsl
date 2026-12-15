cbuffer Params : register(b0) { uint2 Size; };
#define NT (X*H)
Texture2D<float4> Background : register(t0);
Texture2D<float4> Rows : register(t1);
RWTexture2D<float4> Output : register(u0);
static const float W[9]={1,8,28,56,70,56,28,8,1};

float4 sampleAt(int2 p) {
    precise float4 v=Background.Load(int3(clamp(p,0,int2(Size)-1),0));
#if EFFECT == 2
    return float4(max(v.rgb-1,0),0);
#elif EFFECT == 3 || EFFECT == 4
    return float4(v.a,-v.a,0,0);
#elif EFFECT == 5
    precise float y=dot(v.rgb,float3(.25,.5,.25));
    return float4(y,y*y,0,0);
#else
    return v;
#endif
}
float4 reduceTap(float4 s,float4 v,int k) {
#if EFFECT == 3 || EFFECT == 4
    return k==0 ? v : max(s,v);
#else
    precise float4 r=s+W[k]*v;
    return r;
#endif
}
float4 normRow(float4 s) {
#if EFFECT == 3 || EFFECT == 4
    return s;
#else
    return s/256;
#endif
}
float4 finish(float4 s,uint2 p) {
    precise float4 v=normRow(s);
#if EFFECT == 1 || EFFECT == 2
    precise float4 c=Background.Load(int3(p,0));
#if EFFECT == 1
    return float4(c.rgb+0.75*(c.rgb-v.rgb),c.a);
#else
    return float4(c.rgb+0.5*v.rgb,c.a);
#endif
#elif EFFECT == 3
    return float4(v.xxx,1);
#elif EFFECT == 4
    return float4((v.x+v.y).xxx,1);
#elif EFFECT == 5
    precise float sigma=sqrt(max(0,v.y-v.x*v.x));
    return float4(sigma.xxx,1);
#else
    return v;
#endif
}
float4 horizontal(int2 p) {
    precise float4 s=0;
    [unroll] for(int i=0;i<9;i++) s=reduceTap(s,sampleAt(p+int2(i-4,0)),i);
    return normRow(s);
}
[numthreads(16,16,1)]
void DirectCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    precise float4 s=0;
    [loop] for(int i=0;i<9;i++)
        s=reduceTap(s,horizontal(int2(id.xy)+int2(0,i-4)),i);
    Output[id.xy]=finish(s,id.xy);
}
[numthreads(16,16,1)]
void RowCS(uint3 id:SV_DispatchThreadID) {
    if(all(id.xy<Size)) Output[id.xy]=horizontal(id.xy);
}
[numthreads(16,16,1)]
void ColumnCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    precise float4 s=0;
    [unroll] for(int i=0;i<9;i++) {
        int2 p=clamp(int2(id.xy)+int2(0,i-4),0,int2(Size)-1);
        s=reduceTap(s,Rows.Load(int3(p,0)),i);
    }
    Output[id.xy]=finish(s,id.xy);
}

// Compact intermediate data for scalar and paired reductions.
#if EFFECT == 3 || EFFECT == 4 || EFFECT == 5
#define PACK float2
#define PACKED(v) (v).xy
#define UNPACK(v) float4(v,0,0)
#else
#define PACK float4
#define PACKED(v) (v)
#define UNPACK(v) (v)
#endif
#ifndef H
#ifndef H
#define H (256/X)
#endif
#endif
#if DIRECTTAP
// The input region is not kept in shared memory; the horizontal taps are read
// from the texture instead.
groupshared PACK tmp[X*(H+8)];
#else
groupshared PACK src[(X+8)*(H+8)];
groupshared PACK tmp[X*(H+8)];
#endif
[numthreads(X,H,1)]
void TileCS(uint3 group:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID) {
    int2 origin=int2(group.xy*uint2(X,H))-4;
#if !DIRECTTAP
    for(uint k=lane;k<(X+8)*(H+8);k+=NT) {
        int2 p=origin+int2(k%(X+8),k/(X+8));
        src[k]=PACKED(sampleAt(p));
    }
    GroupMemoryBarrierWithGroupSync();
#endif
    for(uint j=lane;j<X*(H+8);j+=NT) {
        precise float4 s=0;
#if DIRECTTAP
        [unroll] for(int i=0;i<9;i++)
            s=reduceTap(s,PACKED(sampleAt(origin+int2(j%X+i,j/X))),i);
#else
        [unroll] for(int i=0;i<9;i++)
            s=reduceTap(s,UNPACK(src[j/X*(X+8)+j%X+i]),i);
#endif
        tmp[j]=PACKED(normRow(s));
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    precise float4 s=0;
    [unroll] for(int i=0;i<9;i++) s=reduceTap(s,UNPACK(tmp[lane+i*X]),i);
    Output[id.xy]=finish(s,id.xy);
}
