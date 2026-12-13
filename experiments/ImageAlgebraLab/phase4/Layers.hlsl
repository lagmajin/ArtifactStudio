Texture2D<float4> Source : register(t0);
RWTexture2D<float4> Target : register(u0);
cbuffer Params : register(b0) { uint2 Size; float Pattern; uint Frame; };
static const float K[5]={.0625,.25,.375,.25,.0625};
float4 fetch(int2 p) {
    return Source.Load(int3(clamp(p,int2(0,0),int2(Size)-1),0));
}
float3 foreground(float a) {
    return a*float3(.25,.5,.125)+(1-a)*float3(.375,.125,.25);
}
float transmission(float a) { return (1-a)*.5; }
float4 composite(float a,float3 b) {
    return float4(foreground(a)+transmission(a)*b,1);
}
float3 lower(int2 p,bool erase) {
    precise float3 z=0;
    [unroll] for(int y=0;y<5;y++)
        [unroll] for(int x=0;x<5;x++) {
            float4 v=fetch(p+int2(x,y)-2);
            z+=(erase && v.a==1 ? 0 : v.rgb)*(K[x]*K[y]);
        }
    return z;
}
#define ENTRY(name) [numthreads(8,8,1)] void name(uint3 id:SV_DispatchThreadID) { if(any(id.xy>=Size)) return; int2 p=int2(id.xy); float a=fetch(p).a;
ENTRY(BlurCS)
    Target[p]=float4(lower(p,false),a);
}
ENTRY(OverCS)
    Target[p]=composite(a,fetch(p).rgb);
}
ENTRY(InlineCS)
    Target[p]=composite(a,lower(p,false));
}
ENTRY(PixelCS)
    [branch] if(a==1) Target[p]=float4(foreground(a),1);
    else Target[p]=composite(a,lower(p,false));
}
ENTRY(FixedCS)
    [branch] if(transmission(a)<.005) Target[p]=float4(foreground(a),1);
    else Target[p]=composite(a,lower(p,false));
}
ENTRY(BoundCS)
    // Convex kernel, absolute input bound 64. Reserve half the budget for FP.
    [branch] if(transmission(a)*64<=1.0/2048) Target[p]=float4(foreground(a),1);
    else Target[p]=composite(a,lower(p,false));
}
ENTRY(EraseCS)
    Target[p]=composite(a,lower(p,true));
}
groupshared uint needed;
groupshared float3 samples[144];
void tile(uint2 p,uint2 origin,uint lane,bool cull) {
    bool valid=all(p<Size);
    float a=valid ? fetch(p).a : 1;
    if(cull) {
        if(lane==0) needed=0;
        GroupMemoryBarrierWithGroupSync();
        if(a!=1) InterlockedOr(needed,1);
        GroupMemoryBarrierWithGroupSync();
        if(needed==0) {
            if(valid) Target[p]=float4(foreground(a),1);
            return;
        }
    }
    for(uint n=lane;n<144;n+=64)
        samples[n]=fetch(int2(origin)+int2(n%12,n/12)-2).rgb;
    GroupMemoryBarrierWithGroupSync();
    if(!valid) return;
    precise float3 z=0;
    [unroll] for(uint y=0;y<5;y++)
        [unroll] for(uint x=0;x<5;x++)
            z+=samples[(lane/8+y)*12+lane%8+x]*(K[x]*K[y]);
    Target[p]=composite(a,z);
}
#define GROUP uint3 id:SV_DispatchThreadID,uint3 g:SV_GroupID,uint lane:SV_GroupIndex
[numthreads(8,8,1)] void SharedCS(GROUP) { tile(id.xy,g.xy*8,lane,false); }
[numthreads(8,8,1)] void CullCS(GROUP) { tile(id.xy,g.xy*8,lane,true); }
