#include "Adaptive.hlsl"

float4 stableRead(int2 p,uint age) {
    int3 q=int3(coord(p,age),0);
    float4 c=Current.Load(q);
    [branch] if(any(abs(c.rgb)>2) || (c.a>0 && c.a<1) || !all(isfinite(c)))
        c=Input.Load(q);
    return float4(c.rgb*Gain,c.a);
}
[numthreads(8,8,1)] void StableCS(GR) {
    for(uint n=lane;n<144;n+=64){
        int2 r=int2(g.xy*8)+int2(n%12,n/12)-2;
        pixels[n]=mix3(stableRead(r,0),stableRead(r,1),stableRead(r,2));
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    precise float4 z=0;
    [unroll] for(uint y=0;y<5;y++)
        [unroll] for(uint x=0;x<5;x++)
            z+=pixels[(lane/8+y)*12+lane%8+x]*(K[x]*K[y]);
    Output[id.xy]=z;
}

void produce(uint2 p,uint2 group,uint lane,bool classify){
    if(classify && lane==0) flags=0;
    if(classify) GroupMemoryBarrierWithGroupSync();
    if(all(p<Size)){
        uint x=p.x,y=p.y,s=Padding.x;
        bool band=(s==1 || s==3)?x%128<8:s==2?x%16==0:s==4;
        float a=band?.713:1;
        precise float r=band && s!=3?63.73:float(x%97)/96-.25;
        precise float4 v=float4(r,float((x+y)%31)/30,x%113==y%113?.91:.18,1)*a;
        Save[p]=v;
        uint bits=(any(abs(v.rgb)>2)?1u:0u)|((v.a>0 && v.a<1)?2u:0u);
        if(classify && bits) InterlockedOr(flags,bits);
    }
    if(classify){
        GroupMemoryBarrierWithGroupSync();
        if(lane==0) Output[group]=float4(float(flags),0,0,0);
    }
}
[numthreads(8,8,1)] void BuildCS(GR){produce(id.xy,g.xy,lane,false);}
[numthreads(8,8,1)] void BothCS(GR){produce(id.xy,g.xy,lane,true);}
