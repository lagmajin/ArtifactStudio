// Kernel.hlsl's source declarations and rays() are prepended at build time.
float3 light(int2 p){
    return rays(uint2(clamp(p,0,int2(sizeOut)-1)),float2(.37,.28));
}
#if PASS==2 || PASS==3
groupshared float3 tile[X*Y+2*X+2*Y];
#endif
[numthreads(X,Y,1)]
void main(uint3 id:SV_DispatchThreadID,uint3 t:SV_GroupThreadID){
    int2 p=id.xy;
    precise float3 C=light(p);
    float3 L,R,U,D;
#if PASS==2 || PASS==3
    uint a=t.x+X*t.y, b=X*Y, h=b+2*Y;
    tile[a]=C;
    if(t.x==0)tile[b+t.y]=light(p-int2(1,0));
    if(t.x==X-1)tile[b+Y+t.y]=light(p+int2(1,0));
    if(t.y==0)tile[h+t.x]=light(p-int2(0,1));
    if(t.y==Y-1)tile[h+X+t.x]=light(p+int2(0,1));
    GroupMemoryBarrierWithGroupSync();
    L=tile[t.x==0?b+t.y:a-1];
    R=tile[t.x==X-1?b+Y+t.y:a+1];
    U=tile[t.y==0?h+t.x:a-X];
    D=tile[t.y==Y-1?h+X+t.x:a+X];
#else
#if PASS==4
    uint lane=WaveGetLaneIndex();
    uint left=lane==0?0:lane-1, right=min(lane+1,WaveGetLaneCount()-1);
    int2 lp=WaveReadLaneAt(p,left),rp=WaveReadLaneAt(p,right);
    L=WaveReadLaneAt(C,left);
    R=WaveReadLaneAt(C,right);
    if(any(lp!=p-int2(1,0)))L=light(p-int2(1,0));
    if(any(rp!=p+int2(1,0)))R=light(p+int2(1,0));
#else
    L=light(p-int2(1,0));
    R=light(p+int2(1,0));
#endif
    U=light(p-int2(0,1));
    D=light(p+int2(0,1));
#endif
    if(any(id.xy>=sizeOut))return;
    float3 c=src[p].rgb;
#if PASS!=1
    precise float3 horizontal=c+(1-c)*((L+2*C+R)*.25);
    dst[p]=float4(horizontal,1);
#endif
#if PASS!=0
    precise float3 vertical=c+(1-c)*((U+2*C+D)*.25);
    warm[p]=float4(vertical,1);
#endif
}
