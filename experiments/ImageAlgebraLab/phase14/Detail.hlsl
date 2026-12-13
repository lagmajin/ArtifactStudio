#include "Producer.hlsl"

static const float D[5]={-.125,-.25,0,.25,.125};
float4 fetch(int2 p){return Input.Load(int3(coord(p,0),0));}
float luma(float3 c){
    precise float y=dot(c,float3(.2126,.7152,.0722));
    return y/(1+abs(y));
}
struct Features {float4 smooth; float3 guide;};
void accumulate(inout Features f,float4 c,uint x,uint y){
    precise float v=luma(c.rgb);
    f.smooth+=float4(c.rgb,v*v)*(K[x]*K[y]);
    f.guide+=v*float3(K[x]*K[y],D[x]*K[y],K[x]*D[y]);
}
float4 resolveDetail(float4 c,Features f){
    precise float variance=max(0,f.smooth.a-f.guide.x*f.guide.x);
    precise float edge=saturate(length(f.guide.yz)*3);
    precise float amount=variance/(variance+.0025);
    precise float3 detail=c.rgb-f.smooth.rgb;
    precise float3 filtered=c.rgb+detail*((1.35*amount-.75)*c.a);
    precise float relief=dot(f.guide.yz,float2(.6,-.8));
    precise float3 rgb=filtered*(1-.22*edge)+c.a*(.18*relief+edge*float3(.01,.025,.04));
    return float4(rgb,c.a);
}
Features direct(int2 p){
    precise Features f=(Features)0;
    [unroll] for(uint y=0;y<5;y++)
        [unroll] for(uint x=0;x<5;x++)
            accumulate(f,fetch(p+int2(x,y)-2),x,y);
    return f;
}
POINT(SmoothCS) Output[p]=direct(p).smooth; }
POINT(GuideCS) Output[p]=float4(direct(p).guide,0); }
POINT(ResolveCS)
    Features f;
    f.smooth=Current.Load(int3(p,0));
    f.guide=Previous.Load(int3(p,0)).xyz;
    Output[p]=resolveDetail(fetch(p),f);
}
POINT(DirectCS) Output[p]=resolveDetail(fetch(p),direct(p)); }

groupshared float4 patchRGB[400];
groupshared float guideY[400];
groupshared float4 rowRGB[320];
groupshared float2 rowY[320];
void detailTile(uint2 p,uint2 origin,uint i,bool split){
    for(uint n=i;n<400;n+=256){
        float4 c=fetch(int2(origin)+int2(n%20,n/20)-2);
        patchRGB[n]=c;
        guideY[n]=luma(c.rgb);
    }
    GroupMemoryBarrierWithGroupSync();
    if(split){
        for(uint j=i;j<320;j+=256){
            float4 a=0;
            float2 b=0;
            [unroll] for(uint x=0;x<5;x++){
                uint k=j/16*20+j%16+x;
                float v=guideY[k];
                a+=float4(patchRGB[k].rgb,v*v)*K[x];
                b+=v*float2(K[x],D[x]);
            }
            rowRGB[j]=a;
            rowY[j]=b;
        }
        GroupMemoryBarrierWithGroupSync();
    }
    if(any(p>=Size)) return;
    uint base=i/16*20+i%16;
    precise Features f=(Features)0;
    [unroll] for(uint y=0;y<5;y++){
        if(split){
            uint j=i+16*y;
            f.smooth+=rowRGB[j]*K[y];
            f.guide+=rowY[j].xyx*float3(K[y],K[y],D[y]);
        }else{
            [unroll] for(uint x=0;x<5;x++){
                uint k=base+20*y+x;
                float v=guideY[k];
                f.smooth+=float4(patchRGB[k].rgb,v*v)*(K[x]*K[y]);
                f.guide+=v*float3(K[x]*K[y],D[x]*K[y],K[x]*D[y]);
            }
        }
    }
    Output[p]=resolveDetail(patchRGB[base+42],f);
}
[numthreads(16,16,1)] void OrderedCS(GR){detailTile(id.xy,g.xy*16,lane,false);}
[numthreads(16,16,1)] void FactorCS(GR){detailTile(id.xy,g.xy*16,lane,true);}
