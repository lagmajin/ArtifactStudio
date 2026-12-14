// LightTransport2DLab — Radiance Interval コンピュートシェーダ骨格
//
// 状態: 骨格 (skeleton)。未コンパイル・未検証 (DXC/DX12/Vulkan 実機検証は Phase 4)。
// 本ファイルは Artifact 本体に組み込まない。Lab 内の移植設計の置き場。
//
// 設計方針:
// - 区間 (L, T) を分離保持し、Beer-Lambert 厳密区間を既定とする。
// - 短区間トレースをカスケード横断で再利用する (HRC の核)。
// - 中間テクスチャ生成・CPU リードバック・不要なリソース遷移を最小化する前提で
//   カスケードマージは同パス内の反復結合として書ける形に留める。
//   階層マージ vs prefix scan の優劣は Phase 4 実測で確定する (THEORY.md §3.2)。

#pragma once

struct RadianceInterval
{
    float3 L; // 区間内放射積分 (HDR, linear)
    float3 T; // 透過率 (チャンネル別, [0,1])
};

struct IntervalParams
{
    float  stepLength;      // 区間のレイ行進ステップ長 (pixel 単位)
    uint   stepCount;       // 区間内のステップ数
    float  maxRadianceBound; // Error-Bounded 切断用の S_max 上限
    float  absEpsilon;      // 切断閾値 (HDR絶対誤差)
    uint   directionCount;  // 角度サンプル数 (カスケード依存)
    uint   cascadeIndex;    // 対象カスケード
    uint2  textureSize;     // 対象テクスチャ寸法
};

// 結合: A は手前、B は奥。非可換・結合法則あり (THEORY.md §3.2)。
RadianceInterval CombineInterval(RadianceInterval a, RadianceInterval b)
{
    RadianceInterval r;
    r.L = a.L + a.T * b.L;
    r.T = a.T * b.T;
    return r;
}

// Beer-Lambert 区間の厳密解: T = exp(-sigma*d), L = S*(1-T)。
RadianceInterval BeerSegmentInterval(float3 sourceRadiance, float3 sigma, float ds)
{
    RadianceInterval r;
    r.T = exp(-sigma * ds);
    r.L = sourceRadiance * (1.0 - r.T);
    return r;
}

// 恒等元 (透明・無放射)。
RadianceInterval IdentityInterval()
{
    RadianceInterval r;
    r.L = float3(0.0, 0.0, 0.0);
    r.T = float3(1.0, 1.0, 1.0);
    return r;
}

// Error-Bounded 切断判定: 残り寄与の上限 max(T*S_max) < eps なら以降を捨てる。
// 誤差保証は THEORY.md §3.4。
bool ShouldTruncate(RadianceInterval accumulated, float sourceMaxBound, float absEpsilon)
{
    float3 bound = accumulated.T * sourceMaxBound;
    return max(max(bound.x, bound.y), bound.z) < absEpsilon;
}

// ---- リソース (バインディング名は Phase 4 で Diligent 側の規約に合わせる) ----
Texture2D<float4>    g_sourceTex;   // 発光場 (RGB=HDR放射, A=未使用)
Texture2D<float4>    g_sigmaTex;    // 消衰場 (RGB=sigma_t)
RWTexture2D<float4>  g_intervalL;   // 出力: 区間放射 L
RWTexture2D<float4>  g_intervalT;   // 出力: 区間透過率 T
SamplerState         g_linearSampler;

cbuffer IntervalCB : register(b0)
{
    IntervalParams g_params;
};

// 短区間トレースの雛形: origin から dir 方向へ stepCount ステップ行進し、
// Beer 区間を逐次結合する。Phase 4 で以下を追加する:
//  - カスケード方向列の生成と次カスケードプローブへの Ray Extension
//  - 隣接結合の木リダクション / prefix scan 版との A/B
//  - Sparse 枝刈り (タイル最大値ピラミッド参照) と Temporal 再利用判定
RadianceInterval TraceShortSegment(float2 originPx, float2 dir)
{
    RadianceInterval acc = IdentityInterval();
    uint2 dim;
    g_sourceTex.GetDimensions(dim.x, dim.y);
    float2 texel = 1.0f / float2(dim);

    for (uint i = 0; i < g_params.stepCount; ++i)
    {
        float d = (float(i) + 0.5) * g_params.stepLength;
        float2 uv = (originPx + dir * d + 0.5) * texel;
        float3 source = g_sourceTex.SampleLevel(g_linearSampler, uv, 0.0).rgb;
        float3 sigma  = g_sigmaTex.SampleLevel(g_linearSampler, uv, 0.0).rgb;
        acc = CombineInterval(acc, BeerSegmentInterval(source, sigma, g_params.stepLength));

        if (ShouldTruncate(acc, g_params.maxRadianceBound, g_params.absEpsilon))
            break;
    }
    return acc;
}

[numthreads(8, 8, 1)]
void CSMain_RadianceInterval(uint3 tid : SV_DispatchThreadID)
{
    if (tid.x >= g_params.textureSize.x || tid.y >= g_params.textureSize.y)
        return;

    // TODO(Phase 3/4): directionCount 本の方向について TraceShortSegment を回し、
    // 次カスケードの区間と階層マージする。本骨格では +X 方向のみを記録する。
    RadianceInterval iv = TraceShortSegment(float2(tid.xy), float2(1.0, 0.0));
    g_intervalL[tid.xy] = float4(iv.L, 1.0);
    g_intervalT[tid.xy] = float4(iv.T, 1.0);
}
