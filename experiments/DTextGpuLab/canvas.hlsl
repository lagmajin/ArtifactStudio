#ifdef __spirv__
[[vk::binding(1,0)]]
#endif
Texture2D<float4> packed : register(t0);
float4 vsMain(float2 pos:ATTRIB0,float2 uv:ATTRIB1):SV_Position {
    return float4(pos,0,1);
}
float4 psMain(float4 pos:SV_Position):SV_Target {
    uint w,h;
    packed.GetDimensions(w,h);
    int3 at=int3(pos.xy,0);
    uint4 back=uint4(round(packed.Load(at)*255));
    uint4 front=uint4(round(packed.Load(at+int3(0,h/2,0))*255));
    uint4 v=back*(255-front.a);
    return float4(front+((v+(v>>8)+128)>>8))/255.0;
}
