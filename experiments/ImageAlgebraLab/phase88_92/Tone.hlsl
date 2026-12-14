// Immutable input and panel, 0 <= Tick <= 1024. Anchor = 512.
cbuffer Params : register(b0) {
    uint2 Size;
    uint Tick;
    uint CacheValid;
    int4 Panel;
};
Texture2D<float4> Background : register(t0);
Texture2D<float4> Base : register(t1);
Texture2D<float4> First : register(t2);
Texture2D<float4> Second : register(t3);
RWTexture2D<float4> Output : register(u0);
RWTexture2D<float4> BaseOut : register(u1);
RWTexture2D<float4> FirstOut : register(u2);
RWTexture2D<float4> SecondOut : register(u3);

float4 sourceAt(int2 p) {
    p=clamp(p,0,int2(Size)-1);
    precise float4 v=Background.Load(int3(p,0));
    if(all(p>=Panel.xy) && all(p<Panel.zw))
        v=float4(0,10./16.,11./16.,1)*0.625+0.375*v;
    return float4(max(v.rgb,0),v.a);
}
float4 tone(float4 v) {
    precise float t=float(Tick)/1024;
    precise float3 y=v.rgb/(1+t*v.rgb);
    return float4(y,v.a);
}
float4 direct(int2 p) {
    precise float4 sum=0;
    [loop] for(int y=-2;y<=2;++y)
    [loop] for(int x=-2;x<=2;++x)
        sum+=tone(sourceAt(p+int2(x,y)));
    return sum/25;
}
[numthreads(8,8,1)]
void DirectCS(uint3 id:SV_DispatchThreadID) {
    if(all(id.xy<Size)) Output[id.xy]=direct(id.xy);
}

// Taylor coefficients, not raw derivatives. Solve denominator * y = numerator.
struct Jet { float3 c0,c1,c2; };
Jet divideLinear(float3 numerator,float3 d0,float3 d1) {
    Jet j;
    precise float3 a=numerator/d0;
    precise float3 b=(-d1*a)/d0;
    precise float3 c=(-d1*b)/d0;
    j.c0=a; j.c1=b; j.c2=c;
    return j;
}
struct Accum {
    float4 base;
    float3 first,second;
    float peak;
};
Accum coefficients(float4 v) {
    Jet j=divideLinear(v.rgb,1+0.5*v.rgb,v.rgb);
    Accum a;
    a.base=float4(j.c0,v.a);
    a.first=j.c1;
    a.second=j.c2;
    a.peak=max(v.r,max(v.g,v.b));
    return a;
}
void accumulate(inout Accum s,Accum a) {
    s.base+=a.base;
    s.first+=a.first;
    s.second+=a.second;
    s.peak=max(s.peak,a.peak);
}
void storeBasis(uint2 p,Accum s) {
    // 2 / R, where R bounds every x/(1+x/2) in this footprint.
    float scale=s.peak<=0.25 ? 8 : s.peak<=0.5 ? 4 : s.peak<=1 ? 2 : 1;
    BaseOut[p]=s.base/25;
    FirstOut[p]=float4(s.first/25,scale);
    SecondOut[p]=float4(s.second/25,0);
}
[numthreads(8,8,1)]
void BasisCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    Accum s=(Accum)0;
    [loop] for(int y=-2;y<=2;++y)
    [loop] for(int x=-2;x<=2;++x)
        accumulate(s,coefficients(sourceAt(int2(id.xy)+int2(x,y))));
    storeBasis(id.xy,s);
}

void evaluate(uint2 p,bool quadratic) {
    if(any(p>=Size)) return;
    int delta=int(Tick)-512;
    int distanceTicks=abs(delta);
    if(!CacheValid || distanceTicks>(quadratic ? 128 : 16)) {
        Output[p]=direct(p);
        return;
    }
    float4 slope=First.Load(int3(p,0));
    int scale=int(slope.a);
    if(distanceTicks>(quadratic ? 16 : 2)*scale) {
        Output[p]=direct(p);
        return;
    }
    float d=float(delta)/1024;
    precise float3 b=slope.rgb;
    [branch] if(distanceTicks>2*scale)
        b+=d*Second.Load(int3(p,0)).rgb;
    precise float4 v=Base.Load(int3(p,0));
    v.rgb+=d*b;
    Output[p]=v;
}
[numthreads(8,8,1)]
void LinearCS(uint3 id:SV_DispatchThreadID) { evaluate(id.xy,false); }
[numthreads(8,8,1)]
void AdaptiveCS(uint3 id:SV_DispatchThreadID) { evaluate(id.xy,true); }

// No lane exits before the barrier, including the final partial group.
groupshared float4 Tile[144];
groupshared Accum BasisTile[144];
float4 tileSource(uint2 g,uint i) {
    return sourceAt(int2(g*8)+int2(i%12,i/12)-2);
}
[numthreads(8,8,1)]
void TiledBasisCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID) {
    for(uint i=lane;i<144;i+=64)
        BasisTile[i]=coefficients(tileSource(g.xy,i));
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    Accum s=(Accum)0;
    [loop] for(uint y=0;y<5;++y)
    [loop] for(uint x=0;x<5;++x)
        accumulate(s,BasisTile[(lane/8+y)*12+lane%8+x]);
    storeBasis(id.xy,s);
}
[numthreads(8,8,1)]
void TiledDirectCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID) {
    for(uint i=lane;i<144;i+=64)
        Tile[i]=tone(tileSource(g.xy,i));
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    precise float4 sum=0;
    [loop] for(uint y=0;y<5;++y)
    [loop] for(uint x=0;x<5;++x)
        sum+=Tile[(lane/8+y)*12+lane%8+x];
    Output[id.xy]=sum/25;
}
