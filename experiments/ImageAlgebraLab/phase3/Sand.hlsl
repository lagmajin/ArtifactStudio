Texture2D<float4> Source : register(t0);
RWTexture2D<float4> Target : register(u0);
cbuffer Params : register(b0) {
    uint2 Size;
    float Steps;
    uint Frame;
};
#define ENTRY(name) [numthreads(8,8,1)] void name(uint3 id:SV_DispatchThreadID) { if(any(id.xy>=Size)) return; int2 p=int2(id.xy);
float4 getAt(int2 p) { return Source.Load(int3(clamp(p,int2(0,0),int2(Size)-1),0)); }
float2 field(int2 p) {
    float2 z=getAt(p).ra;
    [loop] for(uint i=0;i<uint(Steps);++i)
        z.x=0.65*z.x+0.35*z.x*z.x;
    return z;
}
float height(float2 v) { return v.x*v.y; }
float4 normalAt(float dx,float dy,float m) {
    return float4(normalize(float3(-4*dx,-4*dy,1)),m);
}
float4 lightAt(float4 n) {
    float l=.12+2.4*saturate(dot(n.xyz,normalize(float3(-3,-2,4))));
    return float4(float3(1,.71,.36)*l*n.a,n.a);
}
float4 fromHeight(int2 p) {
    return normalAt(getAt(p+int2(1,0)).x-getAt(p-int2(1,0)).x,
                    getAt(p+int2(0,1)).x-getAt(p-int2(0,1)).x,getAt(p).a);
}
ENTRY(HeightCS)
    float2 f=field(p);
    Target[p]=float4(height(f),0,0,f.y);
}
ENTRY(NormalCS)
    Target[p]=fromHeight(p);
}
ENTRY(LightCS)
    Target[p]=lightAt(getAt(p));
}
ENTRY(ShadeCS)
    Target[p]=lightAt(fromHeight(p));
}
float delta(float2 a,float2 b,uint mode) {
    if(mode==0) return height(a)-height(b);
    float d=.5*(a.y+b.y)*(a.x-b.x);
    if(mode==1) d+=.5*(a.x+b.x)*(a.y-b.y);
    return d;
}
float4 directAt(int2 p,uint mode) {
    float dx=delta(field(p+int2(1,0)),field(p-int2(1,0)),mode);
    float dy=delta(field(p+int2(0,1)),field(p-int2(0,1)),mode);
    return lightAt(normalAt(dx,dy,getAt(p).a));
}
ENTRY(DirectCS)
    Target[p]=directAt(p,0);
}
ENTRY(ProductCS)
    Target[p]=directAt(p,1);
}
ENTRY(DropCS)
    Target[p]=directAt(p,2);
}
ENTRY(SkipCS)
    if(getAt(p).a==0){ Target[p]=0; return; }
    Target[p]=directAt(p,0);
}
groupshared float halo[100];
[numthreads(8,8,1)]
void TileCS(uint3 id:SV_DispatchThreadID,uint lane:SV_GroupIndex,uint3 group:SV_GroupID) {
    for(uint n=lane;n<100;n+=64)
        halo[n]=height(field(int2(group.xy*8)+int2(n%10,n/10)-1));
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    uint c=(lane/8+1)*10+lane%8+1;
    Target[id.xy]=lightAt(normalAt(halo[c+1]-halo[c-1],halo[c+10]-halo[c-10],getAt(id.xy).a));
}
