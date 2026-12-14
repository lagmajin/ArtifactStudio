cbuffer Params : register(b0) {
    uint2 Size;
    uint2 Small;
    int2 Axis;
    uint Area;
    uint Code;
};
Texture2D<float4> Background : register(t0);
Texture2D<float4> Glow : register(t1);
RWTexture2D<float4> Output : register(u0);
float3 source(int2 p) {
    return Background.Load(int3(clamp(p,0,int2(Size)-1),0)).rgb;
}
float3 firstRow(int2 p) {
    precise float3 s=0;
    [unroll] for(int i=-8;i<=8;i++) s+=source(p+int2(i,0));
    return s/17;
}
float3 filtered(int2 p) {
    precise float3 s=0;
    [unroll] for(int i=-8;i<=8;i++) {
        int2 a=Axis*i;
        int2 q=clamp(p+sign(a)*((abs(a)+5)/10),0,int2(Small)-1);
        s+=Glow.Load(int3(q,0)).rgb;
    }
    return s/17;
}
float3 effect(float3 c,float3 b) {
    switch(Code/4) {
        case 0: return c+0.25*b;
        case 1: return c/(1+0.5*max(b,0));
        case 2: return c+0.75*(c-b);
        case 3: return c+0.5*(b-c);
        default: return b;
    }
}
int2 nearest(uint2 p) { return ((2*p+1)*Size)/(2*Small); }
#define H (256/X)
[numthreads(X,H,1)]
void FirstCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Small)) return;
    precise float3 v;
    [branch] if(Area) {
        int2 q=int2(id.xy*2), r=min(q+1,int2(Size)-1);
        v=(firstRow(q)+firstRow(int2(r.x,q.y))+firstRow(int2(q.x,r.y))+firstRow(r))*0.25;
    } else v=firstRow(nearest(id.xy));
    Output[id.xy]=float4(v,0);
}
[numthreads(X,H,1)]
void LineCS(uint3 id:SV_DispatchThreadID) {
    if(all(id.xy<Small)) Output[id.xy]=float4(filtered(id.xy),0);
}
[numthreads(X,H,1)]
void PackCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Small)) return;
    precise float3 b=filtered(id.xy);
    [branch] if(Code%4!=2) {
        int2 q=int2(id.xy*2);
        precise float3 c;
        [branch] if(Area)
            c=(source(q)+source(q+int2(1,0))+source(q+int2(0,1))+source(q+1))*0.25;
        else c=source(nearest(id.xy));
        precise float3 f=effect(c,b);
        b=Code%4==0 ? f : f-c;
    }
    Output[id.xy]=float4(b,0);
}
[numthreads(X,H,1)]
void FinishCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    float4 c=Background.Load(int3(id.xy,0));
    precise float3 v=effect(c.rgb,filtered(id.xy));
    Output[id.xy]=float4(v,c.a);
}
[numthreads(X,H,1)]
void RestoreCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    float2 pos=clamp((float2(id.xy)+0.5)*float2(Small)/float2(Size)-0.5,0,float2(Small-1));
    int2 a=int2(pos),b=min(a+1,int2(Small)-1);
    float2 t=frac(pos);
    precise float3 top=lerp(Glow.Load(int3(a,0)).rgb,Glow.Load(int3(b.x,a.y,0)).rgb,t.x);
    precise float3 bottom=lerp(Glow.Load(int3(a.x,b.y,0)).rgb,Glow.Load(int3(b,0)).rgb,t.x);
    precise float3 v=lerp(top,bottom,t.y);
    float4 c=Background.Load(int3(id.xy,0));
    if(Code%4==1) v+=c.rgb;
    if(Code%4==2) v=effect(c.rgb,v);
    Output[id.xy]=float4(v,c.a);
}
