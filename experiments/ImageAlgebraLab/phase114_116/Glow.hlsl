cbuffer Params : register(b0) {
    uint2 Size;
    uint2 Small;
    int2 Axis;
    uint Area;
    uint Pad;
};
Texture2D<float4> Background : register(t0);
Texture2D<float4> Glow : register(t1);
RWTexture2D<float4> Output : register(u0);

float3 bright(int2 p) {
    float3 c=Background.Load(int3(clamp(p,0,int2(Size)-1),0)).rgb;
    precise float peak=max(c.r,max(c.g,c.b));
    return c*(1-1/max(peak,1.0));
}
float3 firstRow(int2 p) {
    precise float3 s=0;
    [unroll] for(int i=-8;i<=8;i++) s+=bright(p+int2(i,0));
    return s/17;
}
float3 filterLine(int2 p) {
    precise float3 s=0;
    [unroll] for(int i=-8;i<=8;i++) {
        int2 offset=Axis*i;
        int2 q=clamp(p+sign(offset)*((abs(offset)+5)/10),0,int2(Small)-1);
        s+=Glow.Load(int3(q,0)).rgb;
    }
    return s/17;
}
float4 combine(uint2 p,float3 value) {
    precise float4 bg=Background.Load(int3(p,0));
    return float4(bg.rgb+0.5*value,bg.a);
}
#define H (256/X)
[numthreads(X,H,1)]
void FirstCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Small)) return;
    int2 p=((2*id.xy+1)*Size)/(2*Small);
    precise float3 v;
    [branch] if(Area) {
        int2 q=int2(id.xy*2);
        int2 r=min(q+1,int2(Size)-1);
        v=(firstRow(q)+firstRow(int2(r.x,q.y))+firstRow(int2(q.x,r.y))+firstRow(r))*0.25;
    } else v=firstRow(p);
    Output[id.xy]=float4(v,0);
}
[numthreads(X,H,1)]
void LineCS(uint3 id:SV_DispatchThreadID) {
    if(all(id.xy<Small)) Output[id.xy]=float4(filterLine(id.xy),0);
}
[numthreads(X,H,1)]
void FinishCS(uint3 id:SV_DispatchThreadID) {
    if(all(id.xy<Size)) Output[id.xy]=combine(id.xy,filterLine(id.xy));
}
[numthreads(X,H,1)]
void RestoreCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    float2 pos=clamp((float2(id.xy)+0.5)*float2(Small)/float2(Size)-0.5,0,float2(Small-1));
    int2 a=int2(pos),b=min(a+1,int2(Small)-1);
    float2 t=frac(pos);
    precise float3 top=lerp(Glow.Load(int3(a,0)).rgb,Glow.Load(int3(b.x,a.y,0)).rgb,t.x);
    precise float3 bottom=lerp(Glow.Load(int3(a.x,b.y,0)).rgb,Glow.Load(int3(b,0)).rgb,t.x);
    Output[id.xy]=combine(id.xy,lerp(top,bottom,t.y));
}
