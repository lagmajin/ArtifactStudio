#include "Joint.hlsl"
float4 readParts(int2 p,uint age,uint strategy) {
    int3 q=int3(coord(p,age),0);
    float4 c=Current.Load(q);
    if(strategy==0) c.a=Input.Load(q).a;
    else if(strategy==1) c.rgb=Input.Load(q).rgb;
    else {
        [branch] if(c.a<.25 || any(abs(c.rgb)>2) || !all(isfinite(c))) c=Input.Load(q);
    }
    return float4(c.rgb*Gain,c.a);
}
void parts(uint2 p,uint2 origin,uint lane,uint strategy) {
    for(uint n=lane;n<144;n+=64) {
        int2 r=int2(origin)+int2(n%12,n/12)-2;
        pixels[n]=mix3(readParts(r,0,strategy),readParts(r,1,strategy),readParts(r,2,strategy));
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(p>=Size)) return;
    float4 z=0;
    [unroll] for(uint y=0;y<5;y++)
        [unroll] for(uint x=0;x<5;x++)
            z+=pixels[(lane/8+y)*12+lane%8+x]*(K[x]*K[y]);
    Output[p]=z;
}
[numthreads(8,8,1)] void Color16CS(GR) { parts(id.xy,g.xy*8,lane,0); }
[numthreads(8,8,1)] void Alpha16CS(GR) { parts(id.xy,g.xy*8,lane,1); }
[numthreads(8,8,1)] void EdgeCS(GR) { parts(id.xy,g.xy*8,lane,2); }
