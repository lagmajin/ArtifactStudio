// One group owns one stream. Its first 49152 bytes hold the camera
// and up to 509 particles. Append draw arguments and visible indices.
RWByteAddressBuffer streamData : register(u0);
groupshared uint prefix[128];

float4 transformRows(uint start, float4 value) {
    return float4(dot(value, asfloat(streamData.Load4(start))),
                  dot(value, asfloat(streamData.Load4(start + 16))),
                  dot(value, asfloat(streamData.Load4(start + 32))),
                  dot(value, asfloat(streamData.Load4(start + 48))));
}

bool visible(uint index) {
    uint offset = 288 + index * 96;
    float4 shape = asfloat(streamData.Load4(offset + 48));
    float lifetime = asfloat(streamData.Load(offset + 64));
    float alpha = asfloat(streamData.Load(offset + 44));
    if (shape.w >= lifetime || alpha <= 0 || shape.x <= 0) return false;
    float4 local = float4(asfloat(streamData.Load3(offset)), 1);
    float4 clip = transformRows(128, transformRows(64, transformRows(0, local)));
    float margin = max(2.0, shape.x * max(1.0, shape.y) * 10.0);
    return clip.w > 0.00001 && all(abs(clip.xy) <= clip.w + margin)
        && clip.z >= -margin && clip.z <= clip.w + margin;
}

[numthreads(128, 1, 1)]
void main(uint lane : SV_GroupIndex) {
    uint count = min(streamData.Load(216), 509u);
    uint bits = 0;
    [unroll] for (uint i = 0; i < 4; ++i) {
        uint index = 4 * lane + i;
        if (index < count) {
            if (visible(index)) bits |= 1u << i;
        }
    }
    // Keep input order for overlapping particles with depth writes.
    uint n = countbits(bits);
    prefix[lane] = n;
    GroupMemoryBarrierWithGroupSync();
    [unroll] for (uint step = 1; step < 128; step <<= 1) {
        uint addend = 0;
        if (lane >= step) addend = prefix[lane - step];
        GroupMemoryBarrierWithGroupSync();
        prefix[lane] += addend;
        GroupMemoryBarrierWithGroupSync();
    }
    if (lane == 127) streamData.Store4(49152, uint4(4, prefix[lane], 0, 0));
    uint dst = prefix[lane] - n;
    [unroll] for (uint i = 0; i < 4; ++i) {
        if (bits & (1u << i)) {
            streamData.Store(49168 + 4 * dst, 4 * lane + i);
            ++dst;
        }
    }
}
