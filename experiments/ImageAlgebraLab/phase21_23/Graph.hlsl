#include "Producer.hlsl"
float4 readAt(int2 p,bool initial){
    if(initial) return Input.Load(int3(coord(p,0),0));
    return Current.Load(int3(wrap(p),0));
}
float4 bright(float4 c){
    precise float m=max(c.r,max(c.g,c.b));
    return float4(c.rgb*saturate((m-.65)/max(m,1e-6)),c.a);
}
float4 tone(float4 c){
    precise float3 z=max(0,c.rgb*float3(1.08,1,.93));
    return float4(z*c.a/max(z+c.a,1e-6),c.a);
}
#include "Edges.hlsli"
