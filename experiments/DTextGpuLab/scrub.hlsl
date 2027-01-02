#ifdef __spirv__
#define B(n) [[vk::binding(n,0)]]
[[vk::image_format("rgba16f")]]
#else
#define B(n)
#endif
B(0) RWTexture2D<float4> target:register(u0);
B(1) cbuffer Controls:register(b0){uint4 params;uint4 slots[125];};
B(2) Texture2DArray<float4> coarse:register(t0);
B(3) Texture2DArray<float4> firstBank:register(t1);
#ifndef REFERENCE
B(4) Texture2DArray<float4> secondBank:register(t2);
B(5) RWByteAddressBuffer feedback:register(u1);
#endif
B(6) SamplerState linearMip:register(s0);
uint key(uint n){return n*4+((params.x/(5+n%17)+n)%4);}
uint priority(uint n){return 1+((n*7+params.x/16)%5);}
[numthreads(8,8,1)]
void main(uint3 id:SV_DispatchThreadID){
#ifndef REFERENCE
 if(id.y==0&&id.x<500)
  feedback.Store(4*id.x,key(id.x)|(priority(id.x)<<16));
#endif
 // 20 columns, 25 rows. Heights alternate between 172 and 173.
 uint2 cell=id.xy*uint2(20,25)/uint2(7680,4320);
 uint n=cell.x+20*cell.y;
 int2 p=int2(id.xy)-int2(cell.x*384+192,(cell.y*4320+2160)/25);
 int side=100+int(priority(n))*12;
 p.x-=int((params.x+n*5)%97)-48;
 float4 c=float4(-0.03125,0.03125,0.0625,1);
 if(all(abs(p)<side/2)){
  float2 uv=(float2(p)+0.5)/float(side)+0.5;
  uint k=key(n),slot=slots[n/4][n%4];
  float lod=log2(256.0/side);
  float4 v;
  if(slot==0)v=coarse.SampleLevel(linearMip,float3(uv,k),max(0.0,lod-1));
#ifdef REFERENCE
  else v=firstBank.SampleLevel(linearMip,float3(uv,k),lod);
#else
  else if(slot<=128)v=firstBank.SampleLevel(linearMip,float3(uv,slot-1),lod);
  else v=secondBank.SampleLevel(linearMip,float3(uv,slot-129),lod);
#endif
  c=v+c*(1-v.a);
 }
 target[id.xy]=c;
}
