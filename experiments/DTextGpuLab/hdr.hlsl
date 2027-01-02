#ifdef __spirv__
#if HALF_STORAGE
[[vk::image_format("rgba16f")]]
#else
[[vk::image_format("rgba32f")]]
#endif
#endif
RWTexture2D<float4> target : register(u0);
#ifndef SPECIAL_PASS
struct Params { uint value; };
#ifdef __spirv__
[[vk::push_constant]] ConstantBuffer<Params> args;
#else
ConstantBuffer<Params> args : register(b0);
#endif
#endif
[numthreads(8,8,1)]
void main(uint3 id : SV_DispatchThreadID) {
 uint w,h;
 target.GetDimensions(w,h);
 if(id.x>=w||id.y>=h)return;
#ifdef SPECIAL_PASS
 uint passId=SPECIAL_PASS&3, frame=SPECIAL_PASS>>2;
#else
 uint passId=args.value&3, frame=args.value>>2;
#endif
#ifdef FUSE
 float4 acc=0;
 [unroll] for(uint layer=0;layer<4;layer++){
 passId=layer;
#endif
 uint k=id.x+17*id.y+frame*29+passId*11;
 float a=float(k%5)*0.25;
 float4 front=float4(float(k%4096)/1024.0, float(int(k%257)-128)/256.0,
                     float(k%31)/8.0,1.0)*a;
 float4 result=front;
#ifdef FUSE
 result+=(1.0-a)*acc;
#if HALF_STORAGE
 // Finite normal or zero in this fixture. Emulate truncating intermediate stores.
 result=asfloat(asuint(result)&0xffffe000u);
#endif
 acc=result;
 }
 target[id.xy]=acc;
#else
 if(passId!=0)result+=(1.0-a)*target[id.xy];
#if ROUND_EVEN
 // Finite, in-range test data. Half has 10 fraction bits and min normal 2^-14.
 uint4 exponent=max((asuint(abs(result))>>23)&255u,113u);
 float4 stepSize=asfloat((exponent-10u)<<23);
 result=round(result/stepSize)*stepSize;
#endif
 target[id.xy]=result;
#endif
}
