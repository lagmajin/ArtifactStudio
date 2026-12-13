#include "Producer.hlsl"
groupshared float4 panel[400];
groupshared float4 horizontal[320];

float4 fetchWide(int2 p,uint age,bool procedural){
    uint2 q=coord(p,age);
    if(!procedural) return sampleAt(p,age);
    uint x=q.x,y=q.y,s=Padding.x;
    bool band=(s==1 || s==3)?x%128<8:s==2?x%16==0:s==4;
    float a=band?.713:1;
    precise float r=band && s!=3?63.73:float(x%97)/96-.25;
    precise float4 v=float4(r,float((x+y)%31)/30,x%113==y%113?.91:.18,1)*a;
    return float4(v.rgb*Gain,v.a);
}
void wide(uint2 p,uint2 origin,uint i,bool procedural,bool sep){
    for(uint n=i;n<400;n+=256){
        int2 r=int2(origin)+int2(n%20,n/20)-2;
        panel[n]=mix3(fetchWide(r,0,procedural),fetchWide(r,1,procedural),fetchWide(r,2,procedural));
    }
    GroupMemoryBarrierWithGroupSync();
    if(sep){
        for(uint j=i;j<320;j+=256){
            uint k=j/16*20+j%16;
            horizontal[j]=(panel[k]+panel[k+4])*.0625+(panel[k+1]+panel[k+3])*.25+panel[k+2]*.375;
        }
        GroupMemoryBarrierWithGroupSync();
    }
    if(any(p>=Size)) return;
    if(sep){
        Output[p]=(horizontal[i]+horizontal[i+64])*.0625+
                  (horizontal[i+16]+horizontal[i+48])*.25+horizontal[i+32]*.375;
    }else{
        precise float4 z=0;
        [unroll] for(uint y=0;y<5;y++)
            [unroll] for(uint x=0;x<5;x++)
                z+=panel[(i/16+y)*20+i%16+x]*(K[x]*K[y]);
        Output[p]=z;
    }
}
#define WIDE(name,proc,sep) [numthreads(16,16,1)] void name(GR){wide(id.xy,g.xy*16,lane,proc,sep);}
WIDE(WideCS,false,false)
WIDE(SymCS,false,true)
WIDE(LazyCS,true,true)
WIDE(LazyFullCS,true,false)
