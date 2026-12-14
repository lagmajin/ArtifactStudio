cbuffer Params : register(b0) { uint2 Size; };
Texture2D<float4> Background : register(t0);
Texture2D<float4> Rows : register(t1);
RWTexture2D<float4> Output : register(u0);
float4 readAt(int2 p) {
    return Background.Load(int3(clamp(p,0,int2(Size)-1),0));
}
#if EFFECT < 5
// Endpoint in 1/256 pixel units. Nearest integer ties away from zero.
int2 velocity(int2 p) {
#if EFFECT == 0
    return int2(2048,0);
#elif EFFECT == 1
    return int2(2048,2048);
#elif EFFECT == 2
    return int2(-2048,1024);
#else
    int2 r=(p*2+1-int2(Size))*2048/int(max(Size.x,Size.y));
#if EFFECT == 3
    return r;
#else
    return int2(-r.y,r.x);
#endif
#endif
}
int2 shiftAt(int2 v,int i) {
#if EFFECT == 2
    int2 a=v*i;
#else
    int2 a=v*(i-8);
#endif
    return sign(a)*((abs(a)+1024)/2048);
}
[numthreads(16,16,1)]
void ReferenceCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    int2 p=id.xy,v=velocity(p);
    precise float4 s=0;
    [loop] for(int i=0;i<17;i++) s+=readAt(p+shiftAt(v,i));
    Output[p]=s/17;
}
float4 expanded(int2 p) {
    int2 v=velocity(p);
    precise float4 s=0;
    [unroll] for(int i=0;i<17;i++) s+=readAt(p+shiftAt(v,i));
    return s/17;
}
[numthreads(16,16,1)]
void ExpandedCS(uint3 id:SV_DispatchThreadID) {
    if(all(id.xy<Size)) Output[id.xy]=expanded(id.xy);
}
[numthreads(16,16,1)]
void PairCS(uint3 id:SV_DispatchThreadID) {
    int2 p=int2(id.x,id.y*2);
    if(any(p>=int2(Size))) return;
    int2 q=p+int2(0,1);
    int2 v=velocity(p),u=velocity(q);
    precise float4 a=0,b=0;
    [unroll] for(int i=0;i<17;i++) {
        a+=readAt(p+shiftAt(v,i));
        b+=readAt(q+shiftAt(u,i));
    }
    Output[p]=a/17;
    if(q.y<int(Size.y)) Output[q]=b/17;
}
#if EFFECT == 0
static const int2 Start=int2(-8,0);
#elif EFFECT == 2
static const int2 Start=int2(-16,0);
#else
static const int2 Start=int2(-8,-8);
#endif
static const int Height=EFFECT==0 ? 16 : EFFECT==2 ? 24 : 32;
groupshared float4 Tile[32*Height];
[numthreads(16,16,1)]
void SharedCS(uint3 id:SV_DispatchThreadID,uint3 g:SV_GroupID,uint lane:SV_GroupIndex) {
    int2 origin=int2(g.xy*16)+Start;
    for(uint k=lane;k<32*Height;k+=256)
        Tile[k]=readAt(origin+int2(k%32,k/32));
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    int2 p=id.xy,v=velocity(p);
    precise float4 s=0;
    [unroll] for(int i=0;i<17;i++) {
        int2 q=p-origin+shiftAt(v,i);
        s+=Tile[q.y*32+q.x];
    }
    Output[p]=s/17;
}
#else
// exp(-i*i/72), normalized on [-16,16].
static const float W[33]={0.001910607127,0.002938727353,0.004396260936,0.006396521918,0.009051917508,0.01245872348,0.01667795397,0.02171442127,0.02749729746,0.03386632165,0.04056787976,0.04726425929,0.05355742230,0.05902591676,0.06327061852,0.06596258753,0.06688512627,0.06596258753,0.06327061852,0.05902591676,0.05355742230,0.04726425929,0.04056787976,0.03386632165,0.02749729746,0.02171442127,0.01667795397,0.01245872348,0.009051917508,0.006396521918,0.004396260936,0.002938727353,0.001910607127};
float4 rowAt(int2 p) {
    precise float4 s=0;
    [unroll] for(int i=0;i<33;i++) s+=W[i]*readAt(p+int2(i-16,0));
    return s;
}
[numthreads(16,16,1)]
void RowCS(uint3 id:SV_DispatchThreadID) {
    if(all(id.xy<Size)) Output[id.xy]=rowAt(id.xy);
}
[numthreads(16,16,1)]
void ColumnCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    precise float4 s=0;
    [unroll] for(int i=0;i<33;i++) {
        int2 p=clamp(int2(id.xy)+int2(0,i-16),0,int2(Size)-1);
        s+=W[i]*Rows.Load(int3(p,0));
    }
    Output[id.xy]=s;
}
groupshared float4 Mid[48*16];
groupshared float4 Stripe[16*48];
void vertical(uint2 p,uint lane) {
    if(any(p>=Size)) return;
    precise float4 s=0;
    [unroll] for(int i=0;i<33;i++) s+=W[i]*Mid[lane+i*16];
    Output[p]=s;
}
[numthreads(16,16,1)]
void RowsOnlyCS(uint3 id:SV_DispatchThreadID,uint lane:SV_GroupIndex) {
    for(int j=0;j<3;j++)
        Mid[lane+j*256]=rowAt(int2(id.xy)+int2(0,16*j-16));
    GroupMemoryBarrierWithGroupSync();
    vertical(id.xy,lane);
}
[numthreads(16,16,1)]
void StripeCS(uint3 id:SV_DispatchThreadID,uint3 g:SV_GroupID,uint lane:SV_GroupIndex) {
    [unroll] for(int j=0;j<3;j++) {
        for(uint k=lane;k<768;k+=256)
            Stripe[k]=readAt(int2(g.xy*16)+int2(k%48,k/48)+int2(-16,j*16-16));
        GroupMemoryBarrierWithGroupSync();
        precise float4 s=0;
        [unroll] for(int i=0;i<33;i++) s+=W[i]*Stripe[lane/16*48+lane%16+i];
        Mid[lane+j*256]=s;
        GroupMemoryBarrierWithGroupSync();
    }
    vertical(id.xy,lane);
}
#endif
