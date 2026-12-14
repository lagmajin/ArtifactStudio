#include "../phase86/Anchor.hlsl"

[numthreads(16,16,1)]
void BackgroundCS(uint3 id:SV_DispatchThreadID) {
    if(all(id.xy<Size)) Output[id.xy]=direct(id.xy,0,0);
}
[numthreads(16,16,1)]
void MovingCS(uint3 id:SV_DispatchThreadID) {
    uint2 p=id.xy;
    if(any(p>=Size)) return;
    uint n=coverage(p);
    float a=opacity();
    if(n!=0 && n!=25) {
        Output[p]=direct(p,colorAt(Frame),a);
        return;
    }
    precise float4 v=Cache.Load(int3(p,0));
    if(n==25) v=(1-a)*v+a*float4(0.73*colorAt(Frame),1);
    Output[p]=v;
}
