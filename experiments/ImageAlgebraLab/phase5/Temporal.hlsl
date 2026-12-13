Texture2D<float4> Input : register(t0);
RWTexture2D<float4> Output : register(u0);
cbuffer Params : register(b0) {
    uint2 Size;
    uint Frame;
    uint Start;
    float Gain;
    uint Warp;
    uint2 Padding;
};
Texture2D<float4> Current : register(t1);
Texture2D<float4> Previous : register(t2);
Texture2D<float4> Older : register(t3);
RWTexture2D<float4> Save : register(u1);
static const float K[5]={.0625,.25,.375,.25,.0625};
int2 wrap(int2 p) {
    int2 n=int2(Size);
    return int2(p.x<0?p.x+n.x:(p.x>=n.x?p.x-n.x:p.x),
                p.y<0?p.y+n.y:(p.y>=n.y?p.y-n.y:p.y));
}
uint timeAt(uint age) { return Frame-min(age,Frame-Start); }
int2 coord(int2 p,uint age) {
    if(age==3) return wrap(p);
    uint t=timeAt(age);
    int2 q=wrap(p);
    uint dx=3*t+((Warp!=0 && (q.y&8)!=0)?5:0);
    return wrap(q-int2(dx%Size.x,t%Size.y));
}
float4 sampleAt(int2 p,uint age) {
    float4 c=Input.Load(int3(coord(p,age),0));
    return float4(c.rgb*Gain,c.a);
}
float4 blur(int2 p,uint age) {
    precise float4 sum=0;
    [unroll] for(int j=0;j<5;j++)
        [unroll] for(int i=0;i<5;i++)
            sum+=sampleAt(p+int2(i,j)-2,age)*(K[i]*K[j]);
    return sum;
}
float4 mix3(float4 a,float4 b,float4 c) {
    precise float4 z=.5*a+.25*b+.25*c;
    return z;
}
#define POINT(name) [numthreads(8,8,1)] void name(uint3 id:SV_DispatchThreadID) { if(any(id.xy>=Size)) return; int2 p=int2(id.xy);
POINT(NowCS) Output[p]=blur(p,0); }
POINT(PrevCS) Output[p]=blur(p,1); }
POINT(OldCS) Output[p]=blur(p,2); }
POINT(MixCS) Output[p]=mix3(Current.Load(int3(p,0)),Previous.Load(int3(p,0)),Older.Load(int3(p,0))); }
POINT(InlineCS) Output[p]=mix3(blur(p,0),blur(p,1),blur(p,2)); }
POINT(ReuseCS)
    Output[p]=mix3(Current.Load(int3(coord(p,0),0)),Current.Load(int3(coord(p,1),0)),Current.Load(int3(coord(p,2),0)));
}
groupshared float4 pixels[144];
float4 spatial(uint2 origin,uint lane,uint age) {
    for(uint i=lane;i<144;i+=64)
        pixels[i]=sampleAt(int2(origin)+int2(i%12,i/12)-2,age);
    GroupMemoryBarrierWithGroupSync();
    precise float4 z=0;
    [unroll] for(uint j=0;j<5;j++)
        [unroll] for(uint k=0;k<5;k++)
            z+=pixels[(lane/8+j)*12+lane%8+k]*(K[k]*K[j]);
    return z;
}
#define GR uint3 id:SV_DispatchThreadID, uint3 g:SV_GroupID, uint lane:SV_GroupIndex
[numthreads(8,8,1)] void TileCS(GR) {
    float4 a=spatial(g.xy*8,lane,0);
    GroupMemoryBarrierWithGroupSync();
    float4 b=spatial(g.xy*8,lane,1);
    GroupMemoryBarrierWithGroupSync();
    float4 c=spatial(g.xy*8,lane,2);
    if(all(id.xy<Size)) Output[id.xy]=mix3(a,b,c);
}
[numthreads(8,8,1)] void RingCS(GR) {
    float4 a=spatial(g.xy*8,lane,0);
    if(any(id.xy>=Size)) return;
    Save[id.xy]=a;
    Output[id.xy]=mix3(a,Previous.Load(int3(id.xy,0)),Older.Load(int3(id.xy,0)));
}
[numthreads(8,8,1)] void BasisCS(GR) {
    float4 b=spatial(g.xy*8,lane,3);
    if(all(id.xy<Size)) Output[id.xy]=b;
}
