#include "../phase78/Delta.hlsl"

[numthreads(16,16,1)]
void LongCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex) {
    delta(g.xy,lane,Frame%256==0);
}

[numthreads(16,16,1)]
void StressCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex) {
    delta(g.xy,lane,Frame%512==0);
}
