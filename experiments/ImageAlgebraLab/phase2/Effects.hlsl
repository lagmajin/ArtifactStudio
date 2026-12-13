Texture2D<float4> Source : register(t0);
#ifdef __spirv__
[[vk::binding(3,0)]]
#endif
Texture2D<float4> Original : register(t1);
RWTexture2D<float4> Target : register(u0);
cbuffer Params : register(b0) {
    uint2 Size;
    float Amplitude;
    uint Frame;
};
#define THREADS [numthreads(8,8,1)]
#define ID uint3 id:SV_DispatchThreadID
#define GROUP ID, uint lane:SV_GroupIndex, uint3 group:SV_GroupID
int2 edge(int2 p) { return clamp(p, int2(0,0), int2(Size)-1); }
float4 fetch(int2 p) { return Source.Load(int3(edge(p),0)); }
float3 bright(float4 c) { return max(c.rgb-c.a,0.0); }
float4 finish(float4 c,float3 glow) {
    float3 z=max((c.rgb+0.75*glow)*float3(1.2,1.0,0.8),0.0);
    if(c.a<=0) return 0;
    return float4(c.a*(z/(c.a+z)),c.a);
}
static const float k[5]={0.0625,0.25,0.375,0.25,0.0625};
float3 stencil(int2 p,bool extract) {
    float3 z=0;
    [unroll] for(int y=0;y<5;y++)
        [unroll] for(int x=0;x<5;x++){
            float4 s=fetch(p+int2(x,y)-2);
            z+=(extract?bright(s):s.rgb)*(k[x]*k[y]);
        }
    return z;
}
THREADS void ExtractCS(ID) {
    if(all(id.xy<Size)) Target[id.xy]=float4(bright(fetch(id.xy)),0);
}
THREADS void ConvolveCS(ID) {
    if(all(id.xy<Size)) Target[id.xy]=float4(stencil(id.xy,false),0);
}
THREADS void FinishCS(ID) {
    if(all(id.xy<Size)) Target[id.xy]=finish(Original.Load(int3(id.xy,0)),fetch(id.xy).rgb);
}
THREADS void GlowInlineCS(ID) {
    if(all(id.xy<Size)) Target[id.xy]=finish(fetch(id.xy),stencil(id.xy,true));
}
groupshared float3 highlights[144];
groupshared float3 horizontal[96];
void glow(uint2 p,uint lane,uint2 origin,bool sep) {
    for(uint n=lane;n<144;n+=64)
        highlights[n]=bright(fetch(int2(origin)+int2(n%12,n/12)-2));
    GroupMemoryBarrierWithGroupSync();
    if(sep) {
        for(uint m=lane;m<96;m+=64) {
            float3 h=0;
            [unroll] for(uint i=0;i<5;i++) h+=highlights[m/8*12+m%8+i]*k[i];
            horizontal[m]=h;
        }
        GroupMemoryBarrierWithGroupSync();
    }
    if(any(p>=Size)) return;
    float3 z=0;
    [unroll] for(uint y=0;y<5;y++){
        if(sep) z+=horizontal[lane+8*y]*k[y];
        else {
            [unroll] for(uint x=0;x<5;x++)
                z+=highlights[(lane/8+y)*12+lane%8+x]*(k[x]*k[y]);
        }
    }
    Target[p]=finish(fetch(p),z);
}
THREADS void GlowTileCS(GROUP) { glow(id.xy,lane,group.xy*8,false); }
THREADS void GlowSepCS(GROUP) { glow(id.xy,lane,group.xy*8,true); }

float2 drift(int2 p) {
    return Amplitude*sin(float2(p.yx)*float2(.017,.011)+float(Frame)*.05);
}
float4 sampleAt(float2 pos) {
    float2 q=clamp(pos,0.0,float2(Size)-1);
    int2 b=int2(q);
    float2 t=frac(q);
    float4 a=lerp(fetch(b),fetch(b+int2(1,0)),t.x);
    float4 c=lerp(fetch(b+int2(0,1)),fetch(b+1),t.x);
    return lerp(a,c,t.y);
}
float4 advect(int2 p) {
    int2 r=edge(p);
    return sampleAt(float2(r)-drift(r));
}
THREADS void AdvectCS(ID) {
    if(all(id.xy<Size)) Target[id.xy]=advect(id.xy);
}
float4 direction(int2 p,int mode) {
    float4 s=0;
    [unroll] for(int i=-4;i<=4;i++){
        int2 r=edge(p+int2(i,0));
        if(mode==0) s+=fetch(r);
        else if(mode==1) s+=advect(r);
        else s+=sampleAt(float2(r)-drift(p));
    }
    return s/9.0;
}
THREADS void DirectionCS(ID) {
    if(all(id.xy<Size)) Target[id.xy]=direction(id.xy,0);
}
THREADS void FlowInlineCS(ID) {
    if(all(id.xy<Size)) Target[id.xy]=direction(id.xy,1);
}
THREADS void FrozenCS(ID) {
    if(all(id.xy<Size)) Target[id.xy]=direction(id.xy,2);
}
groupshared float4 advected[128];
THREADS void FlowTileCS(GROUP) {
    for(uint i=lane;i<128;i+=64)
        advected[i]=advect(int2(group.xy*8)+int2(i%16,i/16)-int2(4,0));
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    float4 s=0;
    [unroll] for(uint j=0;j<9;j++) s+=advected[lane/8*16+lane%8+j];
    Target[id.xy]=s/9.0;
}
