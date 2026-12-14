// Use slot 3 in the existing comparison probe.
#define SharedCS OriginalSharedCS
#include "Blur.hlsl"
#undef SharedCS
[numthreads(16,16,1)]
void SharedCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    int2 p=id.xy,v=velocity(p);
    int2 last=shiftAt(v,0);
    float4 value=readAt(p+last);
    precise float4 s=0;
    s+=value;
    [unroll] for(int i=1;i<17;i++) {
        int2 q=shiftAt(v,i);
        [branch] if(any(q!=last)) value=readAt(p+q);
        s+=value;
        last=q;
    }
    Output[p]=s/17;
}
