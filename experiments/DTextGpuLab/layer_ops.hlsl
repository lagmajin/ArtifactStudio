#ifdef __spirv__
#define BIND(n) [[vk::binding(n,0)]]
#if HALF
[[vk::image_format("rgba16f")]]
#else
[[vk::image_format("rgba32f")]]
#endif
#else
#define BIND(n)
#endif
BIND(0) RWTexture2D<float4> target:register(u0);
BIND(1) cbuffer Controls:register(b0){float4 gain;float4 tone;};
BIND(2) Texture2D<float4> tex0:register(t0);
BIND(3) Texture2D<float4> tex1:register(t1);
BIND(4) Texture2D<float4> tex2:register(t2);
BIND(5) Texture2D<float4> tex3:register(t3);
BIND(6) Texture2D<float4> tex4:register(t4);
BIND(7) Texture2D<float4> tex5:register(t5);
#ifdef __spirv__
[[vk::image_format("rgba32f")]]
#endif
BIND(8) RWTexture2D<float4> scratch:register(u1);
groupshared float4 tile[100];

float4 storeColor(float4 x){
#if HALF
 // Round finite in-range magnitudes to binary16, ties to even.
 uint4 bits=asuint(abs(x));
 uint4 rounded=(bits+4095u+((bits>>13)&1u))&0xffffe000u;
 float4 tiny=round(abs(x)*16777216.0)/16777216.0;
 uint4 mag=select(bits<0x38800000u,asuint(tiny),rounded);
 return asfloat(mag|(asuint(x)&0x80000000u));
#else
 return x;
#endif
}
float4 loadZero(Texture2D<float4> src,int2 p){
 if(any(p<0)||any(p>=1024))return 0;
 return src.Load(int3(p,0));
}
// Inverse affine coordinates, in sixteenths of a source pixel.
float4 sampleAt(Texture2D<float4> src,int2 q){
 int2 p=q>>4;
 float2 f=float2(q&15)/16.0;
 precise float4 a=loadZero(src,p)*(1-f.x)+loadZero(src,p+int2(1,0))*f.x;
 precise float4 b=loadZero(src,p+int2(0,1))*(1-f.x)+loadZero(src,p+1)*f.x;
 precise float4 value=a*(1-f.y)+b*f.y;
 return value;
}
float4 over(float4 b,float4 s){
 precise float4 v=s+(1-s.a)*b;
 return storeColor(v);
}
