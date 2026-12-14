#include <gtest/gtest.h>

#include <cmath>
#include <cstddef>
#include <limits>

#include <QJsonObject>
#include <QString>
#include <QVariant>

import Artifact.Layers.Noise;
import Image.ImageF32x4_RGBA;
import ImageProcessing.ProceduralTexture;

namespace {

ArtifactCore::ProceduralTextureSettings baseSettings()
{
    ArtifactCore::ProceduralTextureSettings settings;
    settings.width = 16;
    settings.height = 16;
    settings.primary.kind = ArtifactCore::ProceduralTextureGeneratorKind::Perlin;
    settings.primary.seed = 42;
    settings.primary.scale = {4.0f, 4.0f};
    settings.primary.octaves = 3;
    settings.outputFormat = ArtifactCore::ProceduralTextureOutputFormat::Float32;
    return settings;
}

bool outputsDiffer(const ArtifactCore::ProceduralTextureSettings& a,
                   const ArtifactCore::ProceduralTextureSettings& b)
{
    ArtifactCore::ImageF32x4_RGBA imageA;
    ArtifactCore::ImageF32x4_RGBA imageB;
    if (!ArtifactCore::ProceduralTextureGenerator::generate(a, imageA) ||
        !ArtifactCore::ProceduralTextureGenerator::generate(b, imageB)) {
        return false;
    }
    if (imageA.width() != imageB.width() || imageA.height() != imageB.height()) {
        return true;
    }
    const float* pa = imageA.rgba32fData();
    const float* pb = imageB.rgba32fData();
    if (!pa || !pb) {
        return false;
    }
    const std::size_t count =
        static_cast<std::size_t>(imageA.width() * imageA.height() * 4);
    for (std::size_t i = 0; i < count; ++i) {
        if (std::abs(pa[i] - pb[i]) > 1e-6f) {
            return true;
        }
    }
    return false;
}

} // namespace

TEST(NoiseLayerContractTest, EvolutionChangesFieldAndIsDeterministic)
{
    auto zero = baseSettings();
    auto evolved = baseSettings();
    evolved.primary.evolution = 0.5f;

    EXPECT_TRUE(outputsDiffer(zero, evolved));

    ArtifactCore::ImageF32x4_RGBA first;
    ArtifactCore::ImageF32x4_RGBA second;
    ASSERT_TRUE(ArtifactCore::ProceduralTextureGenerator::generate(evolved, first));
    ASSERT_TRUE(ArtifactCore::ProceduralTextureGenerator::generate(evolved, second));
    const float* pf = first.rgba32fData();
    const float* ps = second.rgba32fData();
    ASSERT_NE(pf, nullptr);
    ASSERT_NE(ps, nullptr);
    const std::size_t count =
        static_cast<std::size_t>(first.width() * first.height() * 4);
    for (std::size_t i = 0; i < count; ++i) {
        EXPECT_FLOAT_EQ(pf[i], ps[i]);
    }
}

TEST(NoiseLayerContractTest, NonSeamlessChangesFieldAndKeepsOffsetContinuity)
{
    auto seamless = baseSettings();
    seamless.seamless = true;
    seamless.seamlessMode = ArtifactCore::ProceduralTextureSeamlessMode::Seamless;

    auto openDc = baseSettings();
    openDc.seamless = false;
    openDc.seamlessMode = ArtifactCore::ProceduralTextureSeamlessMode::NonSeamless;
    // DC level: the base field differs between modes.
    EXPECT_TRUE(outputsDiffer(seamless, openDc));

    // In seamless mode a whole-period offset is a no-op (lattice wraps).
    // In non-seamless mode the same offset still shifts the field, which
    // is the "open lattice" contract.
    auto openShifted = openDc;
    openShifted.primary.offset[0] += 4.0f;  // one period at scale 4
    EXPECT_TRUE(outputsDiffer(openDc, openShifted));
}

TEST(NoiseLayerContractTest, SecondaryAndWarpEvolutionAffectOutput)
{
    auto base = baseSettings();
    base.post.useSecondary = true;
    base.post.secondary.kind =
        ArtifactCore::ProceduralTextureGeneratorKind::Voronoi;
    base.post.secondary.scale = {6.0f, 6.0f};

    auto secondaryEvolved = base;
    secondaryEvolved.post.secondary.evolution = 0.75f;
    EXPECT_TRUE(outputsDiffer(base, secondaryEvolved));

    auto warped = baseSettings();
    warped.post.domainWarpEnabled = true;
    warped.post.warp.kind = ArtifactCore::ProceduralTextureGeneratorKind::Perlin;
    warped.post.warp.scale = {3.0f, 3.0f};
    warped.post.warpAmplitude = 0.5f;

    auto warpEvolved = warped;
    warpEvolved.post.warp.evolution = 0.25f;
    EXPECT_TRUE(outputsDiffer(warped, warpEvolved));
}

TEST(NoiseLayerContractTest, NormalizeSpansFullRange)
{
    auto settings = baseSettings();
    settings.post.normalize = true;
    settings.post.clampEnabled = false;

    ArtifactCore::ImageF32x4_RGBA image;
    ASSERT_TRUE(ArtifactCore::ProceduralTextureGenerator::generate(settings, image));
    const float* pixels = image.rgba32fData();
    ASSERT_NE(pixels, nullptr);
    float lo = std::numeric_limits<float>::max();
    float hi = std::numeric_limits<float>::lowest();
    const std::size_t count =
        static_cast<std::size_t>(image.width() * image.height());
    for (std::size_t i = 0; i < count; ++i) {
        lo = std::min(lo, pixels[i * 4]);
        hi = std::max(hi, pixels[i * 4]);
    }
    EXPECT_NEAR(lo, 0.0f, 1e-5f);
    EXPECT_NEAR(hi, 1.0f, 1e-5f);
}

TEST(NoiseLayerContractTest, JsonRoundTripPreservesEvolutionAndSeamlessMode)
{
    Artifact::ArtifactNoiseLayer layer;
    layer.setSize(16, 16);

    auto settings = baseSettings();
    settings.primary.evolution = 0.375f;
    settings.seamless = false;
    settings.seamlessMode =
        ArtifactCore::ProceduralTextureSeamlessMode::NonSeamless;
    settings.post.useSecondary = true;
    settings.post.secondary.evolution = 0.625f;
    settings.post.domainWarpEnabled = true;
    settings.post.warp.evolution = 0.125f;
    settings.parallel = true;
    settings.outputFormat = ArtifactCore::ProceduralTextureOutputFormat::Float32;
    layer.setSettings(settings);

    const QJsonObject json = layer.toJson();
    const QJsonObject noise = json.value(QStringLiteral("noise")).toObject();
    ASSERT_FALSE(noise.isEmpty());
    EXPECT_DOUBLE_EQ(noise.value(QStringLiteral("evolution")).toDouble(), 0.375);
    EXPECT_EQ(noise.value(QStringLiteral("seamlessMode")).toInt(), 1);
    EXPECT_FALSE(noise.value(QStringLiteral("seamless")).toBool());

    Artifact::ArtifactNoiseLayer restored;
    restored.fromJsonProperties(json);
    const auto& roundTripped = restored.settings();
    EXPECT_FLOAT_EQ(roundTripped.primary.evolution, 0.375f);
    EXPECT_EQ(static_cast<int>(roundTripped.seamlessMode), 1);
    EXPECT_FALSE(roundTripped.seamless);
    EXPECT_FLOAT_EQ(roundTripped.post.secondary.evolution, 0.625f);
    EXPECT_FLOAT_EQ(roundTripped.post.warp.evolution, 0.125f);
    EXPECT_TRUE(roundTripped.parallel);
    EXPECT_EQ(static_cast<int>(roundTripped.outputFormat), 2);
}

TEST(NoiseLayerContractTest, SecondaryWarpPropertyRowsExistAndRoute)
{
    Artifact::ArtifactNoiseLayer layer;
    layer.setSize(16, 16);

    const auto groups = layer.getLayerPropertyGroups();
    bool foundSecondaryEvolution = false;
    bool foundWarpKind = false;
    for (const auto& group : groups) {
        for (const auto& property : group.allProperties()) {
            if (property->getName() == QStringLiteral("noise.secondary.evolution")) {
                foundSecondaryEvolution = true;
            }
            if (property->getName() == QStringLiteral("noise.warp.kind")) {
                foundWarpKind = true;
            }
        }
    }
    EXPECT_TRUE(foundSecondaryEvolution);
    EXPECT_TRUE(foundWarpKind);

    EXPECT_TRUE(layer.setLayerPropertyValue(
        QStringLiteral("noise.evolution"), QVariant(0.5)));
    EXPECT_FLOAT_EQ(layer.settings().primary.evolution, 0.5f);

    EXPECT_TRUE(layer.setLayerPropertyValue(
        QStringLiteral("noise.secondary.evolution"), QVariant(0.25)));
    EXPECT_FLOAT_EQ(layer.settings().post.secondary.evolution, 0.25f);

    EXPECT_TRUE(layer.setLayerPropertyValue(
        QStringLiteral("noise.seamlessMode"), QVariant(1)));
    EXPECT_EQ(static_cast<int>(layer.settings().seamlessMode), 1);
    EXPECT_FALSE(layer.settings().seamless);

    EXPECT_TRUE(layer.setLayerPropertyValue(
        QStringLiteral("noise.parallel"), QVariant(true)));
    EXPECT_TRUE(layer.settings().parallel);
}

TEST(NoiseLayerContractTest, RidgedAndBillowDifferFromFbmAndAreDeterministic)
{
    auto fbm = baseSettings();
    fbm.primary.kind = ArtifactCore::ProceduralTextureGeneratorKind::FBM;

    auto ridged = fbm;
    ridged.primary.kind = ArtifactCore::ProceduralTextureGeneratorKind::Ridged;
    EXPECT_TRUE(outputsDiffer(fbm, ridged));

    auto billow = fbm;
    billow.primary.kind = ArtifactCore::ProceduralTextureGeneratorKind::Billow;
    EXPECT_TRUE(outputsDiffer(fbm, billow));
    EXPECT_TRUE(outputsDiffer(ridged, billow));

    // Ridged peaks reach the top of the range (1 - |2v-1| = 1 at v=0.5).
    ArtifactCore::ImageF32x4_RGBA image;
    ASSERT_TRUE(ArtifactCore::ProceduralTextureGenerator::generate(ridged, image));
    const float* pixels = image.rgba32fData();
    ASSERT_NE(pixels, nullptr);
    float hi = 0.0f;
    const std::size_t count =
        static_cast<std::size_t>(image.width() * image.height());
    for (std::size_t i = 0; i < count; ++i) {
        hi = std::max(hi, pixels[i * 4]);
    }
    EXPECT_GT(hi, 0.8f);
}

TEST(NoiseLayerContractTest, ColorRampMapsScalarToStopsAndRoundTrips)
{
    auto settings = baseSettings();
    settings.colorRampEnabled = true;
    settings.colorRamp = {
        {0.0f, {0.0f, 0.0f, 0.0f, 1.0f}},
        {0.5f, {1.0f, 0.0f, 0.0f, 1.0f}},
        {1.0f, {1.0f, 1.0f, 1.0f, 1.0f}},
    };

    ArtifactCore::ImageF32x4_RGBA ramped;
    ASSERT_TRUE(ArtifactCore::ProceduralTextureGenerator::generate(settings, ramped));
    const float* pixels = ramped.rgba32fData();
    ASSERT_NE(pixels, nullptr);
    bool sawRed = false;
    bool sawWhite = false;
    const std::size_t count =
        static_cast<std::size_t>(ramped.width() * ramped.height());
    for (std::size_t i = 0; i < count; ++i) {
        const float r = pixels[i * 4];
        const float g = pixels[i * 4 + 1];
        const float b = pixels[i * 4 + 2];
        // Ramp channels must stay within the convex hull of the stops:
        // red is always >= green/blue, and no channel exceeds 1.
        EXPECT_GE(r, g - 1e-6f);
        EXPECT_GE(r, b - 1e-6f);
        EXPECT_LE(r, 1.0f + 1e-6f);
        if (r > 0.9f && g < 0.2f) sawRed = true;
        if (r > 0.9f && g > 0.9f && b > 0.9f) sawWhite = true;
    }
    EXPECT_TRUE(sawRed);
    EXPECT_TRUE(sawWhite);

    // Disabled ramp keeps the scalar field (grayscale).
    auto plain = baseSettings();
    plain.colorRampEnabled = false;
    plain.colorRamp = settings.colorRamp;
    ArtifactCore::ImageF32x4_RGBA grayscale;
    ASSERT_TRUE(ArtifactCore::ProceduralTextureGenerator::generate(plain, grayscale));
    const float* gp = grayscale.rgba32fData();
    ASSERT_NE(gp, nullptr);
    for (std::size_t i = 0; i < count; ++i) {
        EXPECT_FLOAT_EQ(gp[i * 4], gp[i * 4 + 1]);
        EXPECT_FLOAT_EQ(gp[i * 4], gp[i * 4 + 2]);
    }

    // JSON round-trip through the layer preserves the ramp.
    Artifact::ArtifactNoiseLayer layer;
    layer.setSize(16, 16);
    layer.setSettings(settings);
    const QJsonObject json = layer.toJson();
    const QJsonObject noise = json.value(QStringLiteral("noise")).toObject();
    EXPECT_TRUE(noise.value(QStringLiteral("colorRampEnabled")).toBool());
    EXPECT_EQ(noise.value(QStringLiteral("colorRamp")).toArray().size(), 3);

    Artifact::ArtifactNoiseLayer restored;
    restored.fromJsonProperties(json);
    const auto& roundTripped = restored.settings();
    EXPECT_TRUE(roundTripped.colorRampEnabled);
    ASSERT_EQ(roundTripped.colorRamp.size(), 3u);
    EXPECT_FLOAT_EQ(roundTripped.colorRamp[1].position, 0.5f);
    EXPECT_FLOAT_EQ(roundTripped.colorRamp[1].color[0], 1.0f);
}
