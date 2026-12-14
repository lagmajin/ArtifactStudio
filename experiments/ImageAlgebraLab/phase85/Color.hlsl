cbuffer Params : register(b0) {
    uint2 Size;
    uint Frame;
    uint Reset;
    int4 Panel;
    uint AnimateAlpha;
};
Texture2D<float4> Background : register(t0);
Texture2D<float4> Cache : register(t1);
RWTexture2D<float4> Output : register(u0);

float3 colorAt(uint t) {
    uint phase=t%17;
    return float3(phase,(phase+5)%17,(phase+11)%17)*float3(1,2,1)/16;
}
float opacity() {
    return AnimateAlpha ? float(Frame%9)/8 : 0.625;
}
uint coverage(int2 p) {
    uint2 count=0;
    [unroll] for(int d=-2;d<=2;++d) {
        int2 q=clamp(p+d,0,int2(Size)-1);
        count+=uint2((q>=Panel.xy) & (q<Panel.zw));
    }
    return count.x*count.y;
}
float4 direct(int2 p,float3 color,float a) {
    precise float4 sum=0;
    [unroll] for(int y=-2;y<=2;++y)
    [unroll] for(int x=-2;x<=2;++x) {
        int2 q=clamp(p+int2(x,y),0,int2(Size)-1);
        precise float4 v=Background.Load(int3(q,0));
        if(all(q>=Panel.xy) && all(q<Panel.zw))
            v=float4(color,1)*a+(1-a)*v;
        sum+=v;
    }
    sum/=25;
    return float4(sum.rgb*0.73,sum.a);
}
[numthreads(16,16,1)]
void ReferenceCS(uint3 id:SV_DispatchThreadID) {
    if(all(id.xy<Size)) Output[id.xy]=direct(id.xy,colorAt(Frame),opacity());
}

// Red has HDR stripes. Green and blue remain below 2.
static const float3 Units=float3(262144,8388608,8388608);
int3 contribution(uint t,uint n) {
    precise float3 v=colorAt(t)*0.625*0.73*(float(n)/25)*Units;
    return int3(round(v));
}
[numthreads(16,16,1)]
void ColorDeltaCS(uint3 id:SV_DispatchThreadID) {
    uint2 p=id.xy;
    if(any(p>=Size)) return;
    if(Reset || Frame==0 || AnimateAlpha) {
        Output[p]=direct(p,colorAt(Frame),opacity());
        return;
    }
    uint n=coverage(p);
    if(n==0) return;
    float4 v=Output[p];
    int3 step=contribution(Frame,n)-contribution(Frame-1,n);
    v.rgb=float3(int3(round(v.rgb*Units))+step)/Units;
    Output[p]=v;
}
