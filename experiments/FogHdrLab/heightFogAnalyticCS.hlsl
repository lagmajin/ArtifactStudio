#include "../../ArtifactCore/include/Graphics/Shader/HLSL/Fog/HeightFogMath.hlsli"

Texture2D<float4> colorTexture : register(t0);
Texture2D<float> depthTexture : register(t1);
RWTexture2D<float4> outputTexture : register(u0);

cbuffer FogFixtureConstants : register(b0)
{
    uint2 imageSize;
    float rayLimit;
    float tanHalfVerticalFov;
    float cameraHeight;
    float groundHeight;
    float heightFalloff;
    float extinctionAtGround; // densityAtGround * absorption
    float3 fogColor;
    uint premultiplied;
};

[numthreads(8, 8, 1)]
void main(uint3 id : SV_DispatchThreadID)
{
    if (any(id.xy >= imageSize))
        return;

    float4 source = colorTexture.Load(int3(id.xy, 0));
    float distance = saturate(depthTexture.Load(int3(id.xy, 0))) * rayLimit;
    if (extinctionAtGround == 0.0 || distance == 0.0)
    {
        outputTexture[id.xy] = source;
        return;
    }

    float2 uv = (float2(id.xy) + 0.5) / float2(imageSize);
    float2 screen = float2(2.0 * uv.x - 1.0, 1.0 - 2.0 * uv.y);
    float aspect = float(imageSize.x) / float(imageSize.y);
    float3 ray = normalize(float3(screen * float2(aspect, 1.0) * tanHalfVerticalFov, 1.0));
    float h0 = cameraHeight - groundHeight;
    float integral = IntegratedDensity(h0, h0 + ray.y * distance, distance, heightFalloff);
    outputTexture[id.xy] = ApplyHeightFog(source, fogColor, extinctionAtGround * integral,
                                         premultiplied != 0);
}
