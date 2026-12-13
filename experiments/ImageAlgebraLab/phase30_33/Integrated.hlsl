cbuffer Params : register(b0) {
    uint2 Size;
    uint Frame;
    uint Reset;
    float Gain;
    uint Stage;
    uint2 Pad;
    int4 Panel;
};
struct Offset { uint2 origin; };
#if defined(__spirv__) && !defined(IAE_OFFSET_BUFFER)
[[vk::push_constant]] ConstantBuffer<Offset> Area;
#else
ConstantBuffer<Offset> Area : register(b1);
#endif
Texture2D<float4> Background : register(t0);
Texture2D<float4> Current : register(t1);
Texture2D<float4> Previous : register(t2);
RWTexture2D<float4> Output : register(u0);

float4 composeAt(int2 p){
    precise float4 v=Background.Load(int3(p,0));
    if(all(p>=Panel.xy) && all(p<Panel.zw)){
        float s=float((p.x+p.y*3)%37)/36;
        float q=Stage==30 ? .375 : float(Frame%17)/16;
        v=float4(float3(.2+s,2*q,.75)*.625,.625)+.375*v;
    }
    if(Stage==32) v.rgb+=float(Frame%13)/64*v.a;
    return v;
}
[numthreads(16,16,1)] void ComposeCS(uint3 id:SV_DispatchThreadID){
    uint2 p=id.xy+16*Area.origin;
    if(all(p<Size)) Output[p]=composeAt(p);
}

groupshared float4 samples[400];

void shade(uint2 group,uint lane,bool fused){
    uint2 start=16*(group+Area.origin);
    for(uint i=lane;i<400;i+=256){
        int2 p=clamp(int2(start)+int2(i%20,i/20)-2,0,int2(Size)-1);
        samples[i]=fused?composeAt(p):Current.Load(int3(p,0));
    }
    GroupMemoryBarrierWithGroupSync();
    uint2 p=start+uint2(lane%16,lane/16);
    if(any(p>=Size)) return;
    precise float4 z=0;
    [unroll] for(uint y=0;y<5;y++)
        [unroll] for(uint x=0;x<5;x++)
            z+=samples[(lane/16+y)*20+lane%16+x];
    z/=25;
    Output[p]=float4(z.rgb*Gain,z.a);
}
[numthreads(16,16,1)] void ShadeCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex){
    shade(g.xy,lane,false);
}
[numthreads(16,16,1)] void FusedCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex){
    shade(g.xy,lane,true);
}
