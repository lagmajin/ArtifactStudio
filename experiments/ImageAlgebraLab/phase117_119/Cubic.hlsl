#define RestoreCS BilinearCS
#include "../phase114_116/Glow.hlsl"
#undef RestoreCS

float3 cubic(float3 a,float3 b,float3 c,float3 d,float t) {
    precise float3 slope=c-a;
    precise float3 bend=2*a-5*b+4*c-d;
    precise float3 curve=3*(b-c)+d-a;
    return b+(0.5*t)*(slope+t*(bend+t*curve));
}

// A 16-wide output covers at most 16 source centers for scales <= 1.
// Allow one tap to the left and two to the right, plus one spare.
groupshared float3 Samples[20*20];
[numthreads(16,16,1)]
void RestoreCS(uint3 g:SV_GroupID,uint3 id:SV_DispatchThreadID,uint lane:SV_GroupIndex) {
    int2 origin=int2(floor((float2(g.xy*16)+0.5)*float2(Small)/float2(Size)-0.5))-1;
    for(uint k=lane;k<400;k+=256) {
        int2 q=clamp(origin+int2(k%20,k/20),0,int2(Small)-1);
        Samples[k]=Glow.Load(int3(q,0)).rgb;
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    float2 pos=clamp((float2(id.xy)+0.5)*float2(Small)/float2(Size)-0.5,0,float2(Small-1));
    int2 p=int2(pos)-origin;
    int center=p.y*20+p.x;
    float2 t=frac(pos);
    float3 row[4];
    [unroll] for(int j=0;j<4;j++) {
        int i=center+(j-1)*20;
        row[j]=cubic(Samples[i-1],Samples[i],Samples[i+1],Samples[i+2],t.x);
    }
    float3 a=Samples[center],b=Samples[center+1],c=Samples[center+20],d=Samples[center+21];
    float3 lo=min(min(a,b),min(c,d)),hi=max(max(a,b),max(c,d));
    precise float3 v=clamp(cubic(row[0],row[1],row[2],row[3],t.y),lo,hi);
    Output[id.xy]=combine(id.xy,v);
}
