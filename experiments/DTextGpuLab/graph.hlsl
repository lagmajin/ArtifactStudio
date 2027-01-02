#ifdef __spirv__
[[vk::binding(0,0)]]
#endif
cbuffer Transform : register(b0) { float4 mapping; };
#ifdef __spirv__
[[vk::binding(1,0)]]
#endif
Texture2D<float4> atlas[4] : register(t0);
#ifdef __spirv__
[[vk::binding(2,0)]]
#endif
SamplerState linearClamp : register(s0);
struct VertexOut {float4 pos:SV_Position;float2 uv:TEXCOORD0;nointerpolation uint slot:TEXCOORD1;};
VertexOut vsMain(float2 pos:ATTRIB0,float2 uv:ATTRIB1,uint instance:SV_InstanceID){
 VertexOut o;
 pos.x+=instance*200;
 o.pos=float4(pos*mapping.xy+mapping.zw,0,1);
 o.uv=uv;o.slot=instance&3;
 return o;
}
float4 psMain(VertexOut i):SV_Target{return atlas[NonUniformResourceIndex(i.slot)].Sample(linearClamp,i.uv);}
