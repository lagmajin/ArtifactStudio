#include "Producer.hlsl"
static const float S[7]={0,0,.25,.5,.25,0,0};
static const float L[7]={1./64,6./64,15./64,20./64,15./64,6./64,1./64};
float4 original(int2 p){return Input.Load(int3(coord(p,0),0));}
#if STAGE==16
#define V float
V prep(float4 c){return saturate(c.g);}
V reduceA(V a,V v,float w){return max(a,v);}
V reduceB(V b,V v,float w){return min(b,v);}
#define START_B 1
#else
#define V float3
V prep(float4 c){
#if STAGE==17
    precise float y=max(c.r,max(c.g,c.b));
    return c.rgb*saturate((y-.65)/max(y,1e-6));
#else
    return c.rgb;
#endif
}
V reduceA(V a,V v,float w){precise V z=a+v*w;return z;}
V reduceB(V b,V v,float w){precise V z=b+v*w;return z;}
#define START_B 0
#endif
float4 finish(float4 c,V a,V b){
#if STAGE==16
    float m=prep(c);
    return float4(a-m,m-b,b,a);
#elif STAGE==17
    precise float3 z=max(0,(c.rgb+c.a*(.35*a+.18*b))*float3(1.08,1,.93));
    return float4(z*c.a/max(c.a+z,1e-6),c.a);
#else
    return float4(lerp(c.rgb,.375*a+.625*b,c.a),c.a);
#endif
}
struct Pair {V a,b;};
Pair simple(int2 p){
    Pair f;
    f.a=0; f.b=START_B;
    [unroll] for(uint y=0;y<7;y++)
    [unroll] for(uint x=0;x<7;x++){
        V v=prep(original(p+int2(x,y)-3));
        f.a=reduceA(f.a,v,S[x]*S[y]);
        f.b=reduceB(f.b,v,L[x]*L[y]);
    }
    return f;
}
POINT(A_CS)
#if STAGE==16
    Output[p]=float4(simple(p).a.xxx,1);
#else
    Output[p]=float4(simple(p).a,1);
#endif
}
POINT(B_CS)
#if STAGE==16
    Output[p]=float4(simple(p).b.xxx,1);
#else
    Output[p]=float4(simple(p).b,1);
#endif
}
POINT(JoinCS)
#if STAGE==16
    Output[p]=finish(original(p),Current.Load(int3(p,0)).x,Previous.Load(int3(p,0)).x);
#else
    Output[p]=finish(original(p),Current.Load(int3(p,0)).rgb,Previous.Load(int3(p,0)).rgb);
#endif
}
POINT(SimpleCS) Pair f=simple(p); Output[p]=finish(original(p),f.a,f.b); }
groupshared V plane[484],rowA[352],rowB[352];
void bands(uint2 p,uint2 origin,uint i,bool split){
    for(uint n=i;n<484;n+=256)
        plane[n]=prep(original(int2(origin)+int2(n%22,n/22)-3));
    GroupMemoryBarrierWithGroupSync();
    if(split){
        for(uint j=i;j<352;j+=256){
            V a=0,b=START_B;
            [unroll] for(uint x=0;x<7;x++){
                V v=plane[j/16*22+j%16+x];
                a=reduceA(a,v,S[x]);
                b=reduceB(b,v,L[x]);
            }
            rowA[j]=a;rowB[j]=b;
        }
        GroupMemoryBarrierWithGroupSync();
    }
    if(any(p>=Size)) return;
    V a=0,b=START_B;
    [unroll] for(uint y=0;y<7;y++){
        if(split){
            a=reduceA(a,rowA[i+y*16],S[y]);
            b=reduceB(b,rowB[i+y*16],L[y]);
        }else{
            [unroll] for(uint x=0;x<7;x++){
                V v=plane[(i/16+y)*22+i%16+x];
                a=reduceA(a,v,S[x]*S[y]);
                b=reduceB(b,v,L[x]*L[y]);
            }
        }
    }
    Output[p]=finish(original(p),a,b);
}
[numthreads(16,16,1)] void SharedCS(GR){bands(id.xy,g.xy*16,lane,false);}
[numthreads(16,16,1)] void SeparableCS(GR){bands(id.xy,g.xy*16,lane,true);}
