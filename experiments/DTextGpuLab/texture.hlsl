RWTexture2D<uint> target : register(u0);
struct Params { uint seed; };
#ifdef __spirv__
[[vk::push_constant]] ConstantBuffer<Params> args;
#else
ConstantBuffer<Params> args : register(b0);
#endif

[numthreads(8,8,1)]
void main(uint3 id:SV_DispatchThreadID) {
 uint w,h;
 target.GetDimensions(w,h);
 if(id.x>=w || id.y>=h)return;
 uint value=id.x+id.y*4096u+args.seed*16777216u;
#if INVERT
 value=~value;
#endif
 target[id.xy]=value;
}
