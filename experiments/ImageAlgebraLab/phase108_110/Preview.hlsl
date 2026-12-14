#include "../phase99_104/Blur.hlsl"

[numthreads(16,16,1)]
void PreviewCS(uint3 id:SV_DispatchThreadID) {
    uint2 stepSize=uint2(SX,SY);
    uint2 origin=id.xy*stepSize;
    if(any(origin>=Size)) return;
    int2 p=min(origin+stepSize/2,Size-1),v=velocity(p);
    precise float4 s=0;
    [unroll] for(int j=0;j<TAPS;j++) {
        int i=((2*j+1)*17)/(2*TAPS);
        s+=readAt(p+shiftAt(v,i));
    }
    Output[id.xy]=s/TAPS;
}
