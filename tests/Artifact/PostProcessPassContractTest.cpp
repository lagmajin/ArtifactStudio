#include <utility>
#include <variant>
#include <gtest/gtest.h>

#include <DeviceContext.h>
#include <Fence.h>
#include <Texture.h>
#include <TextureView.h>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QString>

#include <algorithm>
#include <array>
#include <cmath>
#include <chrono>
#include <thread>
#include <cstddef>
#include <cstring>
#include <cstdlib>
#include <filesystem>
#include <limits>
#include <fstream>

#include "DiligentVulkanTestDevice.hpp"

import Artifact.Render.DepthOfFieldPass;
import Artifact.Render.DiligentImmediateSubmitter;
import Artifact.Render.FinalPostProcess;
import Artifact.Render.MotionBlurPass;
import Artifact.Render.RenderCommandBuffer;
import Artifact.Render.ShaderManager;
import Render.Shader.ThickLine;
import Core.Composition.FinalEffect;
import Graphics.Compute;
import Graphics.GPUcomputeContext;
import Graphics.LayerBlendPipeline;
import Graphics.Shader.Compute.HLSL.Blend;
import Graphics.Shader.Compute.HLSL.LUT3D;
import Graphics.Shader.HLSL.Basics.Pixel;
import Graphics.Shader.Set;
import Layer.Blend;
import Memory.SharedPtr;

namespace {

using namespace Diligent;
using ArtifactTest::VulkanGpuDevice;

constexpr unsigned kWidth = 9;
constexpr unsigned kHeight = 9;
constexpr std::size_t kPixelCount = kWidth * kHeight;
// Red varies fastest. Each voxel stores (1-r, 1-g, 1-b).
constexpr std::array<float, 24> invertRgbLut{
    1,1,1,  0,1,1,  1,0,1,  0,0,1,
    1,1,0,  0,1,0,  1,0,0,  0,0,0};

constexpr unsigned kDofCaptureWidth = 160;
constexpr unsigned kDofCaptureHeight = 96;
constexpr std::size_t kDofCapturePixelCount =
    static_cast<std::size_t>(kDofCaptureWidth) * kDofCaptureHeight;

float encodeVelocityPixels(float pixelsPerFrame, unsigned extent)
{
    return 0.5f + 0.5f * pixelsPerFrame / static_cast<float>(extent);
}

void initializeStaticVelocity(std::array<float, kPixelCount * 2>& velocity)
{
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        velocity[pixel * 2] = 0.5f;
        velocity[pixel * 2 + 1] = 0.5f;
    }
}

void setVelocityPixels(std::array<float, kPixelCount * 2>& velocity,
                       std::size_t pixel, float xPixelsPerFrame,
                       float yPixelsPerFrame)
{
    velocity[pixel * 2] = encodeVelocityPixels(xPixelsPerFrame, kWidth);
    velocity[pixel * 2 + 1] = encodeVelocityPixels(yPixelsPerFrame, kHeight);
}

class PostProcessPassGpuContractTest : public testing::Test {
protected:
    void SetUp() override
    {
        if (!gpu_.initialize()) {
            GTEST_SKIP() << "Diligent Vulkan headless device is unavailable on this host";
        }
    }

    void TearDown() override
    {
        // Even tests that reject a dispatch can record initialization work.
        if (auto* context = gpu_.context()) context->Flush();
    }

    VulkanGpuDevice gpu_;
};

RefCntAutoPtr<ITexture> createTexture(
    IRenderDevice* device,
    const char* name,
    TEXTURE_FORMAT format,
    BIND_FLAGS bindFlags,
    const float* data,
    Uint64 stride);

RefCntAutoPtr<ITexture> createTextureWithSize(
    IRenderDevice* device,
    const char* name,
    TEXTURE_FORMAT format,
    BIND_FLAGS bindFlags,
    unsigned width,
    unsigned height,
    const float* data,
    Uint64 stride);

RefCntAutoPtr<ITexture> createDepthTexture(
    VulkanGpuDevice& gpu,
    float clearDepth);

bool readbackRgba32f(
    VulkanGpuDevice& gpu,
    ITexture* source,
    std::array<float, kPixelCount * 4>& pixels);

bool readbackRgba32f(
    VulkanGpuDevice& gpu,
    ITexture* source,
    std::array<float, kDofCapturePixelCount * 4>& pixels,
    unsigned width,
    unsigned height);

std::size_t pixelOffset(unsigned x, unsigned y);

bool writeMotionBlurPpm(const std::filesystem::path& path,
                        const std::array<float, kPixelCount * 4>& pixels)
{
    std::ofstream image(path, std::ios::binary);
    if (!image) return false;
    image << "P6\n" << kWidth << ' ' << kHeight << "\n255\n";
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        for (std::size_t channel = 0; channel < 3; ++channel) {
            const auto value = static_cast<unsigned char>(std::clamp(
                pixels[pixel * 4 + channel], 0.0f, 1.0f) * 255.0f + 0.5f);
            image.put(static_cast<char>(value));
        }
    }
    return image.good();
}

bool writeDofCapturePpm(const std::filesystem::path& path,
                        const std::array<float, kDofCapturePixelCount * 4>& pixels)
{
    std::ofstream image(path, std::ios::binary);
    if (!image) return false;
    image << "P6\n" << kDofCaptureWidth << ' ' << kDofCaptureHeight << "\n255\n";
    for (std::size_t pixel = 0; pixel < kDofCapturePixelCount; ++pixel) {
        for (std::size_t channel = 0; channel < 3; ++channel) {
            const auto value = static_cast<unsigned char>(std::clamp(
                pixels[pixel * 4 + channel], 0.0f, 1.0f) * 255.0f + 0.5f);
            image.put(static_cast<char>(value));
        }
    }
    return image.good();
}

TEST(RenderCommandBufferContractTest, GridPrepassFollowsPacketOwnership)
{
    Artifact::RenderCommandBuffer worker, merged, recording;
    worker.reserve(1);
    merged.reserve(1);
    EXPECT_FALSE(worker.hasGridDispatch());
    ASSERT_TRUE(worker.tryAppend(Artifact::ClonerGridDispatchPkt{}));
    EXPECT_TRUE(worker.hasGridDispatch());
    ASSERT_TRUE(merged.tryAppendBuffer(worker));
    EXPECT_FALSE(worker.hasGridDispatch());
    EXPECT_TRUE(merged.hasGridDispatch());
    merged.swapContents(recording);
    EXPECT_FALSE(merged.hasGridDispatch());
    EXPECT_TRUE(recording.hasGridDispatch());
    recording.reset();
    EXPECT_FALSE(recording.hasGridDispatch());
}

TEST(RenderCommandBufferContractTest, GridDispatchLookupSurvivesMergeAndRejectsForeignRanges)
{
    Artifact::RenderCommandBuffer worker, merged;
    worker.reserve(2);
    merged.reserve(3);
    Artifact::ClonerGridDispatchPkt grid;
    grid.dispatchId = 17;
    grid.params.outputOffset = 4;
    grid.params.outputCapacity = 32;
    grid.params.candidateCount = 3;
    EXPECT_TRUE(grid.contains(4, 4));
    EXPECT_TRUE(grid.contains(7, 1));
    EXPECT_FALSE(grid.contains(3, 1));
    EXPECT_FALSE(grid.contains(7, 2));
    EXPECT_FALSE(grid.contains(4, 0));
    EXPECT_FALSE(grid.contains(4, 0xffffffffu));
    ASSERT_TRUE(worker.tryAppend(std::move(grid)));
    Artifact::ClonerSpriteXformPkt sprite;
    sprite.dispatchId = 17;
    sprite.placementDispatchPacketIndex = 0;
    ASSERT_TRUE(worker.tryAppend(std::move(sprite)));
    Artifact::ClonerGridDispatchPkt other;
    other.dispatchId = 18;
    ASSERT_TRUE(merged.tryAppend(std::move(other)));
    ASSERT_TRUE(merged.tryAppendBuffer(worker));
    const auto& moved = std::get<Artifact::ClonerSpriteXformPkt>(merged.packets()[2]);
    EXPECT_EQ(moved.placementDispatchPacketIndex, 1u);
    EXPECT_NE(merged.gridDispatch(moved.placementDispatchPacketIndex, moved.dispatchId), nullptr);
    EXPECT_EQ(merged.gridDispatch(0, moved.dispatchId), nullptr);
    EXPECT_EQ(merged.gridDispatch(1, 0), nullptr);
    EXPECT_EQ(merged.gridDispatch(2, 17), nullptr);
    merged.reset();
    EXPECT_EQ(merged.gridDispatch(1, 17), nullptr);
}

TEST(RenderCommandBufferContractTest, ResourceCopyMoveAndReplacementBalanceReferences)
{
    struct Resource {
        int references = 0;
        void AddRef() { ++references; }
        void Release() { --references; }
    } first, second;
    using Lease = Artifact::CommandResource<Resource>;
    static_assert(sizeof(Lease) == sizeof(Resource*));
    {
        Lease a(&first);
        Lease b = a;
        EXPECT_EQ(first.references, 2);
        Lease c = std::move(b);
        EXPECT_FALSE(b);
        EXPECT_EQ(first.references, 2);
        c = c.get();
        EXPECT_EQ(first.references, 2);
        a = &second;
        EXPECT_EQ(first.references, 1);
        EXPECT_EQ(second.references, 1);
        a = std::move(c);
        EXPECT_FALSE(c);
        EXPECT_EQ(second.references, 0);
        EXPECT_EQ(a.get(), &first);
    }
    EXPECT_EQ(first.references, 0);
}

TEST(FinalPostProcessContractTest, StackRequiresAnEnabledLutAndClearResetsIt)
{
    ArtifactCore::GpuContext context;
    Artifact::ArtifactFinalPostProcess postProcess(context);
    ArtifactCore::CompositionFinalEffectStack stack;

    auto unrelatedEffect = std::make_unique<ArtifactCore::CompositionFinalEffect>(
        ArtifactCore::FinalEffectType::Exposure);
    stack.addEffect(std::move(unrelatedEffect));
    auto disabledLut = std::make_unique<ArtifactCore::CompositionFinalEffect>(
        ArtifactCore::FinalEffectType::LUT);
    disabledLut->setEnabled(false);
    stack.addEffect(std::move(disabledLut));
    postProcess.updateFromEffectStack(stack);
    EXPECT_FALSE(postProcess.hasActiveLUT());

    auto enabledLut = std::make_unique<ArtifactCore::CompositionFinalEffect>(
        ArtifactCore::FinalEffectType::LUT);
    enabledLut->setParameter(QStringLiteral("size"), 16.0f);
    stack.addEffect(std::move(enabledLut));
    postProcess.updateFromEffectStack(stack);
    EXPECT_FALSE(postProcess.hasActiveLUT())
        << "Stack selection validates configuration; LUT pixels are uploaded separately";

    stack.clear();
    postProcess.updateFromEffectStack(stack);
    EXPECT_FALSE(postProcess.hasActiveLUT());
}

TEST(FinalPostProcessContractTest,
     UploadWithoutDeviceDoesNotReportAnActiveLut)
{
    ArtifactCore::GpuContext context;
    Artifact::ArtifactFinalPostProcess postProcess(context);
    constexpr std::array<float, 24> lut{
        0.0f, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f,
        0.0f, 1.0f, 0.0f, 1.0f, 0.0f, 1.0f,
        0.0f, 0.0f, 1.0f, 1.0f, 1.0f, 0.0f,
        0.0f, 1.0f, 1.0f, 1.0f, 0.0f, 0.0f};

    postProcess.updateFromColorLUT(lut.data(), 2);

    EXPECT_FALSE(postProcess.hasActiveLUT());
}

TEST_F(PostProcessPassGpuContractTest, ResidentBlendChainPreservesPixelsOutsideRegion)
{
    auto context = std::make_shared<ArtifactCore::GpuContext>(gpu_.device(), gpu_.context());
    ArtifactCore::LayerBlendPipeline pipeline{ArtifactCore::SharedPtr<ArtifactCore::GpuContext>(context)};
    ASSERT_TRUE(pipeline.initialize());
    std::array<float, kPixelCount * 4> pixels{};
    constexpr auto stride = kWidth * 4 * sizeof(float);
    auto base = createTexture(gpu_.device(), "Transparent", TEX_FORMAT_RGBA32_FLOAT,
                              BIND_SHADER_RESOURCE, pixels.data(), stride);
    for (unsigned i = 0; i < kPixelCount; ++i) {
        pixels[4*i] = 2.f;
        pixels[4*i+1] = -.5f;
        pixels[4*i+2] = .25f;
        pixels[4*i+3] = .5f;
    }
    auto src = createTexture(gpu_.device(), "HDR", TEX_FORMAT_RGBA32_FLOAT,
                             BIND_SHADER_RESOURCE, pixels.data(), stride);
    auto a = createTexture(gpu_.device(), "A", TEX_FORMAT_RGBA32_FLOAT,
                           BIND_SHADER_RESOURCE | BIND_UNORDERED_ACCESS, nullptr, 0);
    auto b = createTexture(gpu_.device(), "B", TEX_FORMAT_RGBA32_FLOAT,
                           BIND_SHADER_RESOURCE | BIND_UNORDERED_ACCESS, nullptr, 0);
    ASSERT_TRUE(base && src && a && b);
    auto srv = [](ITexture* t) { return t->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE); };
    auto uav = [](ITexture* t) { return t->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS); };
    constexpr auto normal = ArtifactCore::BlendMode::Normal;
    ASSERT_TRUE(pipeline.blend(gpu_.context(), srv(src), srv(base), uav(a), normal, .5f));
    ASSERT_TRUE(pipeline.blend(gpu_.context(), srv(src), srv(a), uav(b), normal, .5f));
    ASSERT_TRUE(pipeline.blend(gpu_.context(), srv(src), srv(b), uav(a), normal, .5f, {1,2,7,5}));
    EXPECT_FALSE(pipeline.blend(gpu_.context(), srv(src), srv(a), uav(a), normal, 1.f));
    // Reuse B only after its final read has been recorded on this queue.
    ASSERT_TRUE(pipeline.crossfade(gpu_.context(), srv(src), srv(base), uav(b),
                                   .5f, {0,0,kWidth,kHeight}, .5f, 1.f));
    RefCntAutoPtr<IFence> completion;
    FenceDesc desc;
    desc.Name = "Resident blend completion";
    gpu_.device()->CreateFence(desc, &completion);
    ASSERT_NE(completion, nullptr);
    gpu_.context()->EnqueueSignal(completion, 1);
    gpu_.context()->Flush();
    // Only the test polls for completion, once for the entire chain.
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(10);
    while (completion->GetCompletedValue() < 1) {
        ASSERT_TRUE(std::chrono::steady_clock::now() < deadline);
        std::this_thread::yield();
    }
    ASSERT_TRUE(readbackRgba32f(gpu_, a, pixels));
    for (unsigned y = 0; y < kHeight; ++y) {
        for (unsigned x = 0; x < kWidth; ++x) {
            const float alpha = x >= 1 && x < 8 && y >= 2 && y < 7 ? .578125f : .25f;
            const auto i = 4 * (y * kWidth + x);
            EXPECT_EQ(pixels[i], 2 * alpha);
            EXPECT_EQ(pixels[i+1], -.5f * alpha);
            EXPECT_EQ(pixels[i+2], .25f * alpha);
            EXPECT_EQ(pixels[i+3], alpha);
        }
    }
    ASSERT_TRUE(readbackRgba32f(gpu_, b, pixels));
    for (unsigned i = 0; i < kPixelCount; ++i) {
        EXPECT_EQ(pixels[4*i], 2.f);
        EXPECT_EQ(pixels[4*i+1], -.5f);
        EXPECT_EQ(pixels[4*i+2], .25f);
        EXPECT_EQ(pixels[4*i+3], .125f);
    }
}

TEST_F(PostProcessPassGpuContractTest, UploadedLutTransformsPixelsAndRejectsMissingTransform)
{
    ArtifactCore::GpuContext context(gpu_.device(), gpu_.context());
    Artifact::ArtifactFinalPostProcess postProcess(context);

    std::array<float, kPixelCount * 4> input{};
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        input[pixel * 4 + 0] = 1.0f;
        input[pixel * 4 + 1] = 0.0f;
        input[pixel * 4 + 2] = 0.0f;
        input[pixel * 4 + 3] = 1.0f;
    }
    auto inputTexture = createTexture(
        gpu_.device(), "Final post-process LUT input", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, input.data(), kWidth * 4 * sizeof(float));
    auto outputTexture = createTexture(
        gpu_.device(), "Final post-process LUT output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(inputTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);
    auto* inputSrv = inputTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(inputSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    postProcess.setViewTransformEnabled(true);
    EXPECT_FALSE(postProcess.apply(
        gpu_.context(), inputSrv, outputUav, kWidth, kHeight));

    postProcess.updateFromColorLUT(invertRgbLut.data(), 2);
    ASSERT_TRUE(postProcess.hasActiveLUT());
    ASSERT_TRUE(postProcess.apply(
        gpu_.context(), inputSrv, outputUav, kWidth, kHeight));

    std::array<float, kPixelCount * 4> output{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, output));
    EXPECT_NEAR(output[0], 0.0f, 1.0e-4f);
    EXPECT_NEAR(output[1], 1.0f, 1.0e-4f);
    EXPECT_NEAR(output[2], 1.0f, 1.0e-4f);
    EXPECT_NEAR(output[3], 1.0f, 1.0e-4f);

    postProcess.setLUTInputDomain(0.0f, 2.0f);
    ASSERT_TRUE(postProcess.apply(
        gpu_.context(), inputSrv, outputUav, kWidth, kHeight));
    std::array<float, kPixelCount * 4> remappedDomainOutput{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, remappedDomainOutput));
    EXPECT_NEAR(remappedDomainOutput[0], 0.5f, 1.0e-4f);
    EXPECT_NEAR(remappedDomainOutput[1], 1.0f, 1.0e-4f);
    EXPECT_NEAR(remappedDomainOutput[2], 1.0f, 1.0e-4f);
    EXPECT_NEAR(remappedDomainOutput[3], 1.0f, 1.0e-4f);

    postProcess.setLUTInputDomain(2.0f, 2.0f);
    ASSERT_TRUE(postProcess.apply(
        gpu_.context(), inputSrv, outputUav, kWidth, kHeight));
    std::array<float, kPixelCount * 4> invalidDomainOutput{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, invalidDomainOutput));
    EXPECT_NEAR(invalidDomainOutput[0], 0.5f, 1.0e-4f)
        << "an invalid domain must leave the previous valid domain intact";

    postProcess.updateFromColorLUT(nullptr, 2);
    EXPECT_FALSE(postProcess.hasActiveLUT())
        << "a missing LUT payload must invalidate the previously uploaded LUT";
    postProcess.updateFromColorLUT(invertRgbLut.data(), 1);
    EXPECT_FALSE(postProcess.hasActiveLUT())
        << "LUT dimensions below the supported minimum must be rejected";
    postProcess.updateFromColorLUT(invertRgbLut.data(), 257);
    EXPECT_FALSE(postProcess.hasActiveLUT())
        << "LUT dimensions above the supported limit must be rejected";
    EXPECT_FALSE(postProcess.apply(
        gpu_.context(), inputSrv, outputUav, kWidth, kHeight));

    ArtifactCore::CompositionFinalEffectStack selectedStack;
    auto selectedLut = std::make_unique<ArtifactCore::CompositionFinalEffect>(
        ArtifactCore::FinalEffectType::LUT);
    selectedStack.addEffect(std::move(selectedLut));
    postProcess.updateFromColorLUT(invertRgbLut.data(), 2);
    ASSERT_TRUE(postProcess.hasActiveLUT())
        << "the configured LUT pixels must be uploaded before selecting the stack effect";
    postProcess.updateFromEffectStack(selectedStack);
    EXPECT_TRUE(postProcess.hasActiveLUT())
        << "Selecting the configured LUT must preserve its separately uploaded pixels";
    ASSERT_TRUE(postProcess.apply(
        gpu_.context(), inputSrv, outputUav, kWidth, kHeight));
    std::array<float, kPixelCount * 4> selectedStackOutput{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, selectedStackOutput));
    EXPECT_NEAR(selectedStackOutput[0], 0.5f, 1.0e-4f);
    EXPECT_NEAR(selectedStackOutput[1], 1.0f, 1.0e-4f);
    EXPECT_NEAR(selectedStackOutput[2], 1.0f, 1.0e-4f);
    EXPECT_NEAR(selectedStackOutput[3], 1.0f, 1.0e-4f);

    ASSERT_NE(selectedStack.getEffect(0), nullptr);
    selectedStack.getEffect(0)->setEnabled(false);
    postProcess.updateFromEffectStack(selectedStack);
    EXPECT_FALSE(postProcess.hasActiveLUT())
        << "Disabling the only LUT effect must clear stale uploaded LUT state";
    EXPECT_FALSE(postProcess.apply(
        gpu_.context(), inputSrv, outputUav, kWidth, kHeight));

    postProcess.clearLUT();
    EXPECT_FALSE(postProcess.hasActiveLUT());
    EXPECT_FALSE(postProcess.apply(
        gpu_.context(), inputSrv, outputUav, kWidth, kHeight));
}

TEST_F(PostProcessPassGpuContractTest, LutRejectsMismatchedOutputDimensionsWithoutWriting)
{
    ArtifactCore::GpuContext context(gpu_.device(), gpu_.context());
    Artifact::ArtifactFinalPostProcess postProcess(context);
    std::array<float, kPixelCount * 4> input{};
    std::array<float, kPixelCount * 4> initialOutput{};
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        input[pixel * 4 + 0] = 1.0f;
        input[pixel * 4 + 3] = 1.0f;
        initialOutput[pixel * 4 + 0] = 0.125f;
        initialOutput[pixel * 4 + 1] = 0.25f;
        initialOutput[pixel * 4 + 2] = 0.5f;
        initialOutput[pixel * 4 + 3] = 0.75f;
    }
    auto inputTexture = createTexture(
        gpu_.device(), "Mismatched LUT input", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, input.data(), kWidth * 4 * sizeof(float));
    auto outputTexture = createTextureWithSize(
        gpu_.device(), "Mismatched LUT output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, kWidth - 1, kHeight,
        initialOutput.data(), (kWidth - 1) * 4 * sizeof(float));
    ASSERT_NE(inputTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);

    auto* inputSrv = inputTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(inputSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);
    postProcess.updateFromColorLUT(invertRgbLut.data(), 2);
    ASSERT_TRUE(postProcess.hasActiveLUT());

    EXPECT_FALSE(postProcess.apply(
        gpu_.context(), inputSrv, outputUav, kWidth, kHeight));

    std::array<float, kPixelCount * 4> output{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, output));
    for (unsigned y = 0; y < kHeight; ++y) {
        for (unsigned x = 0; x < kWidth - 1; ++x) {
            const auto offset = pixelOffset(x, y);
            EXPECT_FLOAT_EQ(output[offset + 0], 0.125f);
            EXPECT_FLOAT_EQ(output[offset + 1], 0.25f);
            EXPECT_FLOAT_EQ(output[offset + 2], 0.5f);
            EXPECT_FLOAT_EQ(output[offset + 3], 0.75f);
        }
    }
}

RefCntAutoPtr<ITexture> createTexture(
    IRenderDevice* device,
    const char* name,
    TEXTURE_FORMAT format,
    BIND_FLAGS bindFlags,
    const float* data,
    Uint64 stride)
{
    return createTextureWithSize(
        device, name, format, bindFlags, kWidth, kHeight, data, stride);
}

RefCntAutoPtr<ITexture> createTextureWithSize(
    IRenderDevice* device,
    const char* name,
    TEXTURE_FORMAT format,
    BIND_FLAGS bindFlags,
    unsigned width,
    unsigned height,
    const float* data,
    Uint64 stride)
{
    TextureDesc desc;
    desc.Name = name;
    desc.Type = RESOURCE_DIM_TEX_2D;
    desc.Width = width;
    desc.Height = height;
    desc.Format = format;
    desc.MipLevels = 1;
    desc.Usage = USAGE_DEFAULT;
    desc.BindFlags = bindFlags;

    TextureSubResData subresource;
    subresource.pData = data;
    subresource.Stride = stride;
    TextureData initialData;
    initialData.pSubResources = &subresource;
    initialData.NumSubresources = 1;

    RefCntAutoPtr<ITexture> texture;
    device->CreateTexture(desc, data ? &initialData : nullptr, &texture);
    return texture;
}

RefCntAutoPtr<ITexture> createDepthTexture(
    VulkanGpuDevice& gpu,
    float clearDepth)
{
    auto texture = createTexture(
        gpu.device(), "Post process contract depth",
        TEX_FORMAT_D32_FLOAT,
        BIND_DEPTH_STENCIL | BIND_SHADER_RESOURCE,
        nullptr, 0);
    if (!texture) {
        return {};
    }

    auto* dsv = texture->GetDefaultView(TEXTURE_VIEW_DEPTH_STENCIL);
    if (!dsv) {
        return {};
    }
    gpu.context()->ClearDepthStencil(
        dsv, CLEAR_DEPTH_FLAG, clearDepth, 0,
        RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
    return texture;
}

bool readbackRgba32f(
    VulkanGpuDevice& gpu,
    ITexture* source,
    std::array<float, kPixelCount * 4>& pixels)
{
    auto desc = source->GetDesc();
    desc.Name = "Post process contract readback";
    desc.Usage = USAGE_STAGING;
    desc.BindFlags = BIND_NONE;
    desc.CPUAccessFlags = CPU_ACCESS_READ;

    RefCntAutoPtr<ITexture> staging;
    gpu.device()->CreateTexture(desc, nullptr, &staging);
    if (!staging) {
        return false;
    }

    CopyTextureAttribs copy;
    copy.pSrcTexture = source;
    copy.SrcTextureTransitionMode = RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
    copy.pDstTexture = staging;
    copy.DstTextureTransitionMode = RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
    gpu.context()->CopyTexture(copy);
    gpu.flushAndWait();

    MappedTextureSubresource mapped;
    gpu.context()->MapTextureSubresource(
        staging, 0, 0, MAP_READ, MAP_FLAG_DO_NOT_WAIT, nullptr, mapped);
    if (!mapped.pData) {
        return false;
    }

    for (unsigned y = 0; y < kHeight; ++y) {
        const auto* row = static_cast<const std::byte*>(mapped.pData) +
                          static_cast<std::size_t>(y) * mapped.Stride;
        std::memcpy(pixels.data() + static_cast<std::size_t>(y) * kWidth * 4,
                    row, static_cast<std::size_t>(kWidth) * 4 * sizeof(float));
    }
    gpu.context()->UnmapTextureSubresource(staging, 0, 0);
    return true;
}

bool readbackRgba32f(
    VulkanGpuDevice& gpu,
    ITexture* source,
    std::array<float, kDofCapturePixelCount * 4>& pixels,
    unsigned width,
    unsigned height)
{
    auto desc = source->GetDesc();
    desc.Name = "DOF visual capture readback";
    desc.Usage = USAGE_STAGING;
    desc.BindFlags = BIND_NONE;
    desc.CPUAccessFlags = CPU_ACCESS_READ;

    RefCntAutoPtr<ITexture> staging;
    gpu.device()->CreateTexture(desc, nullptr, &staging);
    if (!staging) return false;

    CopyTextureAttribs copy;
    copy.pSrcTexture = source;
    copy.SrcTextureTransitionMode = RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
    copy.pDstTexture = staging;
    copy.DstTextureTransitionMode = RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
    gpu.context()->CopyTexture(copy);
    gpu.flushAndWait();

    MappedTextureSubresource mapped;
    gpu.context()->MapTextureSubresource(
        staging, 0, 0, MAP_READ, MAP_FLAG_DO_NOT_WAIT, nullptr, mapped);
    if (!mapped.pData) return false;

    for (unsigned y = 0; y < height; ++y) {
        const auto* row = static_cast<const std::byte*>(mapped.pData) +
                          static_cast<std::size_t>(y) * mapped.Stride;
        std::memcpy(pixels.data() + static_cast<std::size_t>(y) * width * 4,
                    row, static_cast<std::size_t>(width) * 4 * sizeof(float));
    }
    gpu.context()->UnmapTextureSubresource(staging, 0, 0);
    return true;
}

std::size_t pixelOffset(unsigned x, unsigned y)
{
    return (static_cast<std::size_t>(y) * kWidth + x) * 4;
}

} // namespace

TEST(PostProcessPassContractTest, PassesRejectUseBeforeInitialization)
{
    Artifact::DepthOfFieldPass depthOfField;
    Artifact::MotionBlurPass motionBlur;
    Artifact::DepthOfFieldSettings dofSettings;
    Artifact::MotionBlurSettings motionSettings;

    EXPECT_FALSE(depthOfField.ready());
    EXPECT_FALSE(depthOfField.initialize(nullptr, nullptr));
    EXPECT_FALSE(depthOfField.apply(
        nullptr, nullptr, nullptr, nullptr, kWidth, kHeight, dofSettings));

    EXPECT_FALSE(motionBlur.ready());
    EXPECT_FALSE(motionBlur.initialize(nullptr, nullptr));
    EXPECT_FALSE(motionBlur.apply(
        nullptr, nullptr, nullptr, nullptr, nullptr, kWidth, kHeight,
        motionSettings));
}

TEST_F(PostProcessPassGpuContractTest, DepthOfFieldBlursAnOffFocusImpulse)
{
    Artifact::DepthOfFieldPass pass;
    ASSERT_TRUE(pass.initialize(gpu_.device(), gpu_.context()));
    ASSERT_TRUE(pass.ready());

    std::array<float, kPixelCount * 4> color{};
    const auto centerInput = pixelOffset(kWidth / 2, kHeight / 2);
    color[centerInput] = 1.0f;
    color[centerInput + 3] = 1.0f;

    auto colorTexture = createTexture(
        gpu_.device(), "DOF contract impulse", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, color.data(), kWidth * 4 * sizeof(float));
    auto depthTexture = createDepthTexture(gpu_, 0.0f);
    auto outputTexture = createTexture(
        gpu_.device(), "DOF contract output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(colorTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);

    auto* colorSrv = colorTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(colorSrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::DepthOfFieldSettings settings;
    settings.enabled = true;
    settings.focusDistance.value = 10.0f;
    settings.nearClip.value = 1.0f;
    settings.farClip.value = 100.0f;
    settings.maxCocRadius.value = 3.0f;
    settings.cocScale.value = 1.0f;
    settings.sampleCount = 64;

    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));

    std::array<float, kPixelCount * 4> output{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, output));
    const auto center = pixelOffset(kWidth / 2, kHeight / 2);
    const auto adjacent = pixelOffset(kWidth / 2 + 1, kHeight / 2);
    EXPECT_LT(output[center], 1.0f);
    EXPECT_GT(output[adjacent], 0.0f);
    EXPECT_LT(output[center + 3], 1.0f);
    EXPECT_GT(output[adjacent + 3], 0.0f);
}

TEST_F(PostProcessPassGpuContractTest, DepthOfFieldWritesLayeredVisualCapture)
{
    Artifact::DepthOfFieldPass pass;
    ASSERT_TRUE(pass.initialize(gpu_.device(), gpu_.context()));
    ASSERT_TRUE(pass.ready());

    static std::array<float, kDofCapturePixelCount * 4> color{};
    static std::array<float, kDofCapturePixelCount> depth{};
    static std::array<float, kDofCapturePixelCount * 4> output{};
    constexpr std::array<float, 3> planeDistances{4.0f, 10.0f, 30.0f};
    constexpr std::array<std::array<float, 3>, 3> planeColors{{
        {{0.08f, 0.22f, 0.78f}},
        {{0.10f, 0.72f, 0.22f}},
        {{0.82f, 0.18f, 0.08f}},
    }};

    for (unsigned y = 0; y < kDofCaptureHeight; ++y) {
        const unsigned plane = std::min(y / (kDofCaptureHeight / 3), 2u);
        const float distance = planeDistances[plane];
        const float windowDepth =
            (100.0f - 100.0f / distance) / 99.0f;
        for (unsigned x = 0; x < kDofCaptureWidth; ++x) {
            const auto pixel = static_cast<std::size_t>(y) * kDofCaptureWidth + x;
            const bool lightBar = ((x / 4) % 2) == 0;
            const float scale = lightBar ? 1.0f : 0.12f;
            color[pixel * 4] = planeColors[plane][0] * scale;
            color[pixel * 4 + 1] = planeColors[plane][1] * scale;
            color[pixel * 4 + 2] = planeColors[plane][2] * scale;
            color[pixel * 4 + 3] = 1.0f;
            depth[pixel] = windowDepth;
        }
    }

    const auto makeTexture = [&](const char* name, TEXTURE_FORMAT format,
                                 BIND_FLAGS bindFlags, const float* data,
                                 Uint64 stride) {
        TextureDesc desc;
        desc.Name = name;
        desc.Type = RESOURCE_DIM_TEX_2D;
        desc.Width = kDofCaptureWidth;
        desc.Height = kDofCaptureHeight;
        desc.Format = format;
        desc.MipLevels = 1;
        desc.Usage = USAGE_DEFAULT;
        desc.BindFlags = bindFlags;
        TextureSubResData subresource;
        subresource.pData = data;
        subresource.Stride = stride;
        TextureData initialData;
        initialData.pSubResources = &subresource;
        initialData.NumSubresources = 1;
        RefCntAutoPtr<ITexture> texture;
        gpu_.device()->CreateTexture(desc, data ? &initialData : nullptr, &texture);
        return texture;
    };

    auto colorTexture = makeTexture(
        "DOF visual capture color", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, color.data(), kDofCaptureWidth * 4 * sizeof(float));
    auto depthTexture = makeTexture(
        "DOF visual capture depth", TEX_FORMAT_R32_FLOAT,
        BIND_SHADER_RESOURCE, depth.data(),
        kDofCaptureWidth * sizeof(float));
    auto outputTexture = makeTexture(
        "DOF visual capture output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(colorTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);

    auto* colorSrv = colorTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(colorSrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::DepthOfFieldSettings settings;
    settings.enabled = true;
    settings.focusDistance.value = 10.0f;
    settings.nearClip.value = 1.0f;
    settings.farClip.value = 100.0f;
    settings.maxCocRadius.value = 12.0f;
    settings.cocScale.value = 1.0f;
    settings.sampleCount = 64;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kDofCaptureWidth, kDofCaptureHeight, settings));
    ASSERT_TRUE(readbackRgba32f(
        gpu_, outputTexture, output, kDofCaptureWidth, kDofCaptureHeight));

    if (const char* outputDirectory = std::getenv("ARTIFACT_DOF_IMAGE_DIR")) {
        const std::filesystem::path directory(outputDirectory);
        std::error_code error;
        std::filesystem::create_directories(directory, error);
        ASSERT_FALSE(error) << "Could not create image output directory: "
                            << error.message();
        ASSERT_TRUE(writeDofCapturePpm(directory / "dof-input.ppm", color));
        ASSERT_TRUE(writeDofCapturePpm(directory / "dof-output.ppm", output));
    }

    const auto luminance = [](const auto& pixels, unsigned x, unsigned y) {
        const auto pixel = static_cast<std::size_t>(y) * kDofCaptureWidth + x;
        return pixels[pixel * 4] * 0.2126f +
               pixels[pixel * 4 + 1] * 0.7152f +
               pixels[pixel * 4 + 2] * 0.0722f;
    };
    const auto bandContrast = [&](const auto& pixels, unsigned y) {
        float bright = 0.0f;
        float dark = 0.0f;
        unsigned brightCount = 0;
        unsigned darkCount = 0;
        for (unsigned x = 32; x < kDofCaptureWidth - 32; ++x) {
            if (((x / 4) % 2) == 0) {
                bright += luminance(pixels, x, y);
                ++brightCount;
            } else {
                dark += luminance(pixels, x, y);
                ++darkCount;
            }
        }
        return bright / brightCount - dark / darkCount;
    };
    const auto focusY = kDofCaptureHeight / 2;
    const auto nearY = kDofCaptureHeight / 6;
    const auto farY = kDofCaptureHeight * 5 / 6;
    const auto focusRetention = std::abs(bandContrast(output, focusY)) /
                                bandContrast(color, focusY);
    const auto nearRetention = std::abs(bandContrast(output, nearY)) /
                               bandContrast(color, nearY);
    const auto farRetention = std::abs(bandContrast(output, farY)) /
                              bandContrast(color, farY);
    EXPECT_GT(focusRetention, nearRetention)
        << "The known focus plane should retain more chart contrast than the near plane";
    EXPECT_GT(focusRetention, farRetention)
        << "The known focus plane should retain more chart contrast than the far plane";
}

TEST_F(PostProcessPassGpuContractTest, DisabledPassesLeaveOutputPixelsUntouched)
{
    std::array<float, kPixelCount * 4> input{};
    std::array<float, kPixelCount * 2> velocity{};
    std::array<float, kPixelCount * 4> initialOutput{};
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        input[pixel * 4 + 3] = 1.0f;
        initialOutput[pixel * 4 + 0] = 0.125f;
        initialOutput[pixel * 4 + 1] = 0.25f;
        initialOutput[pixel * 4 + 2] = 0.5f;
        initialOutput[pixel * 4 + 3] = 0.75f;
    }
    auto inputTexture = createTexture(
        gpu_.device(), "Disabled post-process input", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, input.data(), kWidth * 4 * sizeof(float));
    auto velocityTexture = createTexture(
        gpu_.device(), "Disabled motion blur velocity", TEX_FORMAT_RG32_FLOAT,
        BIND_SHADER_RESOURCE, velocity.data(), kWidth * 2 * sizeof(float));
    auto depthTexture = createDepthTexture(gpu_, 0.5f);
    auto outputTexture = createTexture(
        gpu_.device(), "Disabled post-process output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, initialOutput.data(),
        kWidth * 4 * sizeof(float));
    ASSERT_NE(inputTexture, nullptr);
    ASSERT_NE(velocityTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);

    auto* inputSrv = inputTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* velocitySrv = velocityTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputSrv = outputTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(inputSrv, nullptr);
    ASSERT_NE(velocitySrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::DepthOfFieldPass depthOfField;
    ASSERT_TRUE(depthOfField.initialize(gpu_.device(), gpu_.context()));
    Artifact::DepthOfFieldSettings depthSettings;
    EXPECT_FALSE(depthOfField.apply(gpu_.context(), inputSrv, depthSrv,
                                    outputUav, kWidth, kHeight, depthSettings));

    Artifact::MotionBlurPass motionBlur;
    ASSERT_TRUE(motionBlur.initialize(gpu_.device(), gpu_.context()));
    Artifact::MotionBlurSettings motionSettings;
    EXPECT_FALSE(motionBlur.apply(gpu_.context(), inputSrv, velocitySrv,
                                  depthSrv, outputUav, kWidth, kHeight,
                                  motionSettings));

    std::array<float, kPixelCount * 4> output{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, output));
    for (std::size_t index = 0; index < output.size(); ++index) {
        EXPECT_FLOAT_EQ(output[index], initialOutput[index])
            << "component=" << index;
    }
}

TEST_F(PostProcessPassGpuContractTest, InitializedPassesRejectNullTextureViews)
{
    Artifact::DepthOfFieldPass depthOfField;
    ASSERT_TRUE(depthOfField.initialize(gpu_.device(), gpu_.context()));
    Artifact::DepthOfFieldSettings depthSettings;
    depthSettings.enabled = true;
    EXPECT_FALSE(depthOfField.apply(gpu_.context(), nullptr, nullptr, nullptr,
                                    kWidth, kHeight, depthSettings));

    Artifact::MotionBlurPass motionBlur;
    ASSERT_TRUE(motionBlur.initialize(gpu_.device(), gpu_.context()));
    Artifact::MotionBlurSettings motionSettings;
    motionSettings.enabled = true;
    EXPECT_FALSE(motionBlur.apply(gpu_.context(), nullptr, nullptr, nullptr,
                                  nullptr, kWidth, kHeight, motionSettings));
}

TEST_F(PostProcessPassGpuContractTest, PassesRejectZeroDimensionsWithoutTouchingOutput)
{
    std::array<float, kPixelCount * 4> input{};
    std::array<float, kPixelCount * 2> velocity{};
    std::array<float, kPixelCount * 4> initialOutput{};
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        input[pixel * 4 + 3] = 1.0f;
        initialOutput[pixel * 4 + 0] = 0.125f;
        initialOutput[pixel * 4 + 1] = 0.25f;
        initialOutput[pixel * 4 + 2] = 0.5f;
        initialOutput[pixel * 4 + 3] = 0.75f;
    }
    auto inputTexture = createTexture(
        gpu_.device(), "Zero-size post-process input", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, input.data(), kWidth * 4 * sizeof(float));
    auto velocityTexture = createTexture(
        gpu_.device(), "Zero-size motion blur velocity", TEX_FORMAT_RG32_FLOAT,
        BIND_SHADER_RESOURCE, velocity.data(), kWidth * 2 * sizeof(float));
    auto depthTexture = createDepthTexture(gpu_, 0.5f);
    auto outputTexture = createTexture(
        gpu_.device(), "Zero-size post-process output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, initialOutput.data(),
        kWidth * 4 * sizeof(float));
    ASSERT_NE(inputTexture, nullptr);
    ASSERT_NE(velocityTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);

    auto* inputSrv = inputTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* velocitySrv = velocityTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(inputSrv, nullptr);
    ASSERT_NE(velocitySrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::DepthOfFieldPass depthOfField;
    ASSERT_TRUE(depthOfField.initialize(gpu_.device(), gpu_.context()));
    Artifact::DepthOfFieldSettings depthSettings;
    depthSettings.enabled = true;
    EXPECT_FALSE(depthOfField.apply(gpu_.context(), inputSrv, depthSrv, outputUav,
                                    0, kHeight, depthSettings));
    EXPECT_FALSE(depthOfField.apply(gpu_.context(), inputSrv, depthSrv, outputUav,
                                    kWidth, 0, depthSettings));

    Artifact::MotionBlurPass motionBlur;
    ASSERT_TRUE(motionBlur.initialize(gpu_.device(), gpu_.context()));
    Artifact::MotionBlurSettings motionSettings;
    motionSettings.enabled = true;
    EXPECT_FALSE(motionBlur.apply(gpu_.context(), inputSrv, velocitySrv, depthSrv,
                                  outputUav, 0, kHeight, motionSettings));
    EXPECT_FALSE(motionBlur.apply(gpu_.context(), inputSrv, velocitySrv, depthSrv,
                                  outputUav, kWidth, 0, motionSettings));

    std::array<float, kPixelCount * 4> output{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, output));
    for (std::size_t index = 0; index < output.size(); ++index) {
        EXPECT_FLOAT_EQ(output[index], initialOutput[index]) << "component=" << index;
    }
}

TEST_F(PostProcessPassGpuContractTest, DepthOfFieldThinLensModelRespondsToAperture)
{
    Artifact::DepthOfFieldPass pass;
    ASSERT_TRUE(pass.initialize(gpu_.device(), gpu_.context()));

    std::array<float, kPixelCount * 4> color{};
    const auto centerInput = pixelOffset(kWidth / 2, kHeight / 2);
    color[centerInput] = 1.0f;
    color[centerInput + 3] = 1.0f;
    auto colorTexture = createTexture(
        gpu_.device(), "DOF thin-lens impulse", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, color.data(), kWidth * 4 * sizeof(float));
    auto depthTexture = createDepthTexture(gpu_, 0.0f);
    auto outputTexture = createTexture(
        gpu_.device(), "DOF thin-lens output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(colorTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);
    auto* colorSrv = colorTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(colorSrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::DepthOfFieldSettings settings;
    settings.enabled = true;
    settings.focusDistance.value = 10.0f;
    settings.nearClip.value = 1.0f;
    settings.farClip.value = 100.0f;
    settings.maxCocRadius.value = 3.0f;
    settings.sampleCount = 64;
    settings.fStop.value = 0.1f;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> stoppedDown{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, stoppedDown));

    settings.fStop.value = 2.0f;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> wideAperture{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, wideAperture));

    const auto center = pixelOffset(kWidth / 2, kHeight / 2);
    const auto adjacent = pixelOffset(kWidth / 2 + 1, kHeight / 2);
    EXPECT_FLOAT_EQ(stoppedDown[center], 1.0f);
    EXPECT_FLOAT_EQ(stoppedDown[adjacent], 0.0f);
    EXPECT_LT(wideAperture[center], stoppedDown[center]);
    EXPECT_GT(wideAperture[adjacent], stoppedDown[adjacent]);
    EXPECT_GT(wideAperture[adjacent + 3], 0.0f);
}

TEST_F(PostProcessPassGpuContractTest, DepthOfFieldClampsCocScaleAndSampleCount)
{
    Artifact::DepthOfFieldPass pass;
    ASSERT_TRUE(pass.initialize(gpu_.device(), gpu_.context()));

    std::array<float, kPixelCount * 4> color{};
    const auto centerInput = pixelOffset(kWidth / 2, kHeight / 2);
    color[centerInput] = 1.0f;
    color[centerInput + 3] = 1.0f;
    auto colorTexture = createTexture(
        gpu_.device(), "DOF CoC scale impulse", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, color.data(), kWidth * 4 * sizeof(float));
    auto depthTexture = createDepthTexture(gpu_, 0.0f);
    auto outputTexture = createTexture(
        gpu_.device(), "DOF CoC scale output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(colorTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);
    auto* colorSrv = colorTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(colorSrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::DepthOfFieldSettings settings;
    settings.enabled = true;
    settings.focusDistance.value = 10.0f;
    settings.nearClip.value = 1.0f;
    settings.farClip.value = 100.0f;
    settings.maxCocRadius.value = 3.0f;
    settings.sampleCount = 64;
    settings.cocScale.value = 0.0f;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> noBlur{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, noBlur));

    settings.cocScale.value = 1.0f;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> atMaximum{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, atMaximum));

    settings.cocScale.value = 2.0f;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> aboveMaximum{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, aboveMaximum));

    const auto center = pixelOffset(kWidth / 2, kHeight / 2);
    const auto adjacent = pixelOffset(kWidth / 2 + 1, kHeight / 2);
    EXPECT_FLOAT_EQ(noBlur[center], 1.0f);
    EXPECT_FLOAT_EQ(noBlur[adjacent], 0.0f);
    EXPECT_LT(atMaximum[center], noBlur[center]);
    EXPECT_GT(atMaximum[adjacent], noBlur[adjacent]);
    for (std::size_t component = 0; component < atMaximum.size(); ++component) {
        EXPECT_FLOAT_EQ(aboveMaximum[component], atMaximum[component])
            << "component=" << component;
    }

    settings.cocScale.value = 1.0f;
    settings.sampleCount = 0;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> belowMinimumSamples{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, belowMinimumSamples));
    settings.sampleCount = 4;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> minimumSamples{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, minimumSamples));
    settings.sampleCount = 64;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> maximumSamples{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, maximumSamples));
    settings.sampleCount = 100;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> aboveMaximumSamples{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, aboveMaximumSamples));
    for (std::size_t component = 0; component < minimumSamples.size(); ++component) {
        EXPECT_FLOAT_EQ(belowMinimumSamples[component], minimumSamples[component])
            << "minimum component=" << component;
        EXPECT_FLOAT_EQ(aboveMaximumSamples[component], maximumSamples[component])
            << "maximum component=" << component;
    }
}

TEST_F(PostProcessPassGpuContractTest, DepthOfFieldClampsNegativeCocRadiusToZero)
{
    Artifact::DepthOfFieldPass pass;
    ASSERT_TRUE(pass.initialize(gpu_.device(), gpu_.context()));

    std::array<float, kPixelCount * 4> color{};
    const auto centerInput = pixelOffset(kWidth / 2, kHeight / 2);
    color[centerInput] = 1.0f;
    color[centerInput + 3] = 1.0f;
    auto colorTexture = createTexture(
        gpu_.device(), "DOF negative CoC radius impulse", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, color.data(), kWidth * 4 * sizeof(float));
    auto depthTexture = createDepthTexture(gpu_, 0.0f);
    auto outputTexture = createTexture(
        gpu_.device(), "DOF negative CoC radius output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(colorTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);
    auto* colorSrv = colorTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(colorSrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::DepthOfFieldSettings settings;
    settings.enabled = true;
    settings.focusDistance.value = 10.0f;
    settings.nearClip.value = 1.0f;
    settings.farClip.value = 100.0f;
    settings.maxCocRadius.value = -4.0f;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> negativeRadius{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, negativeRadius));

    settings.maxCocRadius.value = 0.0f;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> zeroRadius{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, zeroRadius));

    const auto center = pixelOffset(kWidth / 2, kHeight / 2);
    const auto adjacent = pixelOffset(kWidth / 2 + 1, kHeight / 2);
    EXPECT_FLOAT_EQ(negativeRadius[center], 1.0f);
    EXPECT_FLOAT_EQ(negativeRadius[adjacent], 0.0f);
    for (std::size_t component = 0; component < zeroRadius.size(); ++component) {
        EXPECT_FLOAT_EQ(negativeRadius[component], zeroRadius[component])
            << "component=" << component;
    }
}

TEST_F(PostProcessPassGpuContractTest, DepthOfFieldNormalizesFocusAndClipDistances)
{
    Artifact::DepthOfFieldPass pass;
    ASSERT_TRUE(pass.initialize(gpu_.device(), gpu_.context()));

    std::array<float, kPixelCount * 4> color{};
    const auto centerInput = pixelOffset(kWidth / 2, kHeight / 2);
    color[centerInput] = 1.0f;
    color[centerInput + 3] = 1.0f;
    auto colorTexture = createTexture(
        gpu_.device(), "DOF normalized clip impulse", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, color.data(), kWidth * 4 * sizeof(float));
    auto depthTexture = createDepthTexture(gpu_, 0.5f);
    auto outputTexture = createTexture(
        gpu_.device(), "DOF normalized clip output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(colorTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);
    auto* colorSrv = colorTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(colorSrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::DepthOfFieldSettings settings;
    settings.enabled = true;
    settings.focusDistance.value = 1.0f;
    settings.nearClip.value = 2.0f;
    settings.farClip.value = 1.0f;
    settings.maxCocRadius.value = 3.0f;
    settings.sampleCount = 64;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> normalizedFromInvalidValues{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, normalizedFromInvalidValues));

    settings.focusDistance.value = 2.0f;
    settings.farClip.value = 4.0f;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> explicitlyNormalized{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, explicitlyNormalized));

    for (std::size_t component = 0; component < explicitlyNormalized.size(); ++component) {
        EXPECT_FLOAT_EQ(normalizedFromInvalidValues[component], explicitlyNormalized[component])
            << "component=" << component;
    }
}

TEST_F(PostProcessPassGpuContractTest, DepthOfFieldPreservesAnInFocusImpulse)
{
    Artifact::DepthOfFieldPass pass;
    ASSERT_TRUE(pass.initialize(gpu_.device(), gpu_.context()));

    std::array<float, kPixelCount * 4> color{};
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        color[pixel * 4 + 3] = 1.0f;
    }
    color[pixelOffset(kWidth / 2, kHeight / 2)] = 1.0f;
    auto colorTexture = createTexture(
        gpu_.device(), "DOF in-focus contract impulse", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, color.data(), kWidth * 4 * sizeof(float));
    // (far - near * far / focus) / (far - near) maps to the focus plane.
    // With near=1, far=100 and focus=10, that depth is approximately 0.90909.
    auto depthTexture = createDepthTexture(gpu_, 0.90909094f);
    auto outputTexture = createTexture(
        gpu_.device(), "DOF in-focus contract output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(colorTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);
    auto* colorSrv = colorTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(colorSrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::DepthOfFieldSettings settings;
    settings.enabled = true;
    settings.focusDistance.value = 10.0f;
    settings.nearClip.value = 1.0f;
    settings.farClip.value = 100.0f;
    settings.maxCocRadius.value = 3.0f;
    settings.sampleCount = 8;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, depthSrv, outputUav,
                           kWidth, kHeight, settings));

    std::array<float, kPixelCount * 4> output{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, output));
    const auto center = pixelOffset(kWidth / 2, kHeight / 2);
    EXPECT_FLOAT_EQ(output[center], 1.0f);
    EXPECT_FLOAT_EQ(output[pixelOffset(kWidth / 2 + 1, kHeight / 2)], 0.0f);
    EXPECT_FLOAT_EQ(output[center + 3], 1.0f);
}

TEST_F(PostProcessPassGpuContractTest, MotionBlurFollowsVelocityAndPhaseAndCopiesZeroMotion)
{
    Artifact::MotionBlurPass pass;
    ASSERT_TRUE(pass.initialize(gpu_.device(), gpu_.context()));
    ASSERT_TRUE(pass.ready());

    std::array<float, kPixelCount * 4> color{};
    std::array<float, kPixelCount * 2> velocity{};
    std::array<float, kPixelCount * 2> zeroVelocity{};
    initializeStaticVelocity(zeroVelocity);
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        setVelocityPixels(velocity, pixel, 2.0f, 0.0f);
    }
    const auto centerInput = pixelOffset(kWidth / 2, kHeight / 2);
    color[centerInput] = 1.0f;
    color[centerInput + 3] = 1.0f;

    auto colorTexture = createTexture(
        gpu_.device(), "Motion blur contract impulse", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, color.data(), kWidth * 4 * sizeof(float));
    auto velocityTexture = createTexture(
        gpu_.device(), "Motion blur contract velocity", TEX_FORMAT_RG32_FLOAT,
        BIND_SHADER_RESOURCE, velocity.data(), kWidth * 2 * sizeof(float));
    auto zeroVelocityTexture = createTexture(
        gpu_.device(), "Motion blur zero velocity", TEX_FORMAT_RG32_FLOAT,
        BIND_SHADER_RESOURCE, zeroVelocity.data(), kWidth * 2 * sizeof(float));
    auto depthTexture = createDepthTexture(gpu_, 0.5f);
    auto outputTexture = createTexture(
        gpu_.device(), "Motion blur contract output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(colorTexture, nullptr);
    ASSERT_NE(velocityTexture, nullptr);
    ASSERT_NE(zeroVelocityTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);

    auto* colorSrv = colorTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* velocitySrv = velocityTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* zeroVelocitySrv = zeroVelocityTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(colorSrv, nullptr);
    ASSERT_NE(velocitySrv, nullptr);
    ASSERT_NE(zeroVelocitySrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::MotionBlurSettings settings;
    settings.enabled = true;
    settings.shutterAngle = 360.0f;
    settings.shutterPhase = 0.0f;
    settings.velocityScale = 1.0f;
    settings.sampleCount = 8;

    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, velocitySrv, depthSrv,
                           outputUav, kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> blurred{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, blurred));

    const auto center = pixelOffset(kWidth / 2, kHeight / 2);
    const auto adjacent = pixelOffset(kWidth / 2 + 1, kHeight / 2);
    EXPECT_LT(blurred[center], 1.0f);
    EXPECT_GT(blurred[adjacent], 0.0f);
    EXPECT_LT(blurred[center + 3], 1.0f);
    EXPECT_GT(blurred[adjacent + 3], 0.0f);

    settings.sampleCount = 32;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, velocitySrv, depthSrv,
                           outputUav, kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> maximumSamples{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, maximumSamples));
    settings.sampleCount = 100;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, velocitySrv, depthSrv,
                           outputUav, kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> overMaximumSamples{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, overMaximumSamples));
    for (std::size_t component = 0; component < maximumSamples.size(); ++component) {
        EXPECT_FLOAT_EQ(overMaximumSamples[component], maximumSamples[component])
            << "component=" << component;
    }

    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, zeroVelocitySrv, depthSrv,
                           outputUav, kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> unblurred{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, unblurred));
    EXPECT_FLOAT_EQ(unblurred[center], 1.0f);
    EXPECT_FLOAT_EQ(unblurred[adjacent], 0.0f);
    EXPECT_FLOAT_EQ(unblurred[center + 3], 1.0f);
    EXPECT_FLOAT_EQ(unblurred[adjacent + 3], 0.0f);

    settings.shutterAngle = 0.0f;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, velocitySrv, depthSrv,
                           outputUav, kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> zeroShutter{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, zeroShutter));
    EXPECT_FLOAT_EQ(zeroShutter[center], 1.0f);
    EXPECT_FLOAT_EQ(zeroShutter[adjacent], 0.0f);
    EXPECT_FLOAT_EQ(zeroShutter[center + 3], 1.0f);
    EXPECT_FLOAT_EQ(zeroShutter[adjacent + 3], 0.0f);

    settings.shutterAngle = 360.0f;
    settings.sampleCount = 0;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, velocitySrv, depthSrv,
                           outputUav, kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> zeroSamples{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, zeroSamples));
    EXPECT_FLOAT_EQ(zeroSamples[center], 1.0f);
    EXPECT_FLOAT_EQ(zeroSamples[adjacent], 0.0f);
    EXPECT_FLOAT_EQ(zeroSamples[center + 3], 1.0f);
    EXPECT_FLOAT_EQ(zeroSamples[adjacent + 3], 0.0f);

    settings.sampleCount = 8;
    settings.shutterAngle = 0.0f;
    settings.shutterPhase = 0.5f;
    settings.velocityScale = 1.0f;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, velocitySrv, depthSrv,
                           outputUav, kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> phaseShifted{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, phaseShifted));
    EXPECT_FLOAT_EQ(phaseShifted[center], 0.0f);
    EXPECT_FLOAT_EQ(phaseShifted[adjacent], 1.0f);
    EXPECT_FLOAT_EQ(phaseShifted[center + 3], 0.0f);
    EXPECT_FLOAT_EQ(phaseShifted[adjacent + 3], 1.0f);

    settings.velocityScale = 0.0f;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, velocitySrv, depthSrv,
                           outputUav, kWidth, kHeight, settings));
    std::array<float, kPixelCount * 4> zeroVelocityScale{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, zeroVelocityScale));
    EXPECT_FLOAT_EQ(zeroVelocityScale[center], 1.0f);
    EXPECT_FLOAT_EQ(zeroVelocityScale[adjacent], 0.0f);
    EXPECT_FLOAT_EQ(zeroVelocityScale[center + 3], 1.0f);
    EXPECT_FLOAT_EQ(zeroVelocityScale[adjacent + 3], 0.0f);
}

TEST_F(PostProcessPassGpuContractTest, MotionBlurRejectsSamplesAcrossDepthEdges)
{
    Artifact::MotionBlurPass pass;
    ASSERT_TRUE(pass.initialize(gpu_.device(), gpu_.context()));
    ASSERT_TRUE(pass.ready());

    std::array<float, kPixelCount * 4> color{};
    std::array<float, kPixelCount * 2> velocity{};
    std::array<float, kPixelCount> depth{};
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        setVelocityPixels(velocity, pixel, 2.0f, 0.0f);
        depth[pixel] = 0.5f;
    }
    const auto foreground = pixelOffset(kWidth / 2, kHeight / 2);
    color[foreground] = 1.0f;
    color[foreground + 3] = 1.0f;
    depth[foreground / 4] = 0.0f;

    auto colorTexture = createTexture(
        gpu_.device(), "Motion blur depth-edge color", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, color.data(), kWidth * 4 * sizeof(float));
    auto velocityTexture = createTexture(
        gpu_.device(), "Motion blur depth-edge velocity", TEX_FORMAT_RG32_FLOAT,
        BIND_SHADER_RESOURCE, velocity.data(), kWidth * 2 * sizeof(float));
    auto depthTexture = createTexture(
        gpu_.device(), "Motion blur depth-edge depth", TEX_FORMAT_R32_FLOAT,
        BIND_SHADER_RESOURCE, depth.data(), kWidth * sizeof(float));
    auto outputTexture = createTexture(
        gpu_.device(), "Motion blur depth-edge output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(colorTexture, nullptr);
    ASSERT_NE(velocityTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);

    auto* colorSrv = colorTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* velocitySrv = velocityTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(colorSrv, nullptr);
    ASSERT_NE(velocitySrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::MotionBlurSettings settings;
    settings.enabled = true;
    settings.shutterAngle = 360.0f;
    settings.velocityScale = 1.0f;
    settings.sampleCount = 16;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, velocitySrv, depthSrv,
                           outputUav, kWidth, kHeight, settings));

    std::array<float, kPixelCount * 4> output{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, output));
    const auto background = pixelOffset(kWidth / 2 + 1, kHeight / 2);
    EXPECT_FLOAT_EQ(output[foreground], 1.0f)
        << "Foreground samples must not be diluted by a different depth surface";
    EXPECT_FLOAT_EQ(output[foreground + 3], 1.0f)
        << "Foreground alpha must not be diluted by a different depth surface";
    EXPECT_FLOAT_EQ(output[background], 0.0f)
        << "Foreground color must not bleed across the depth discontinuity";
    EXPECT_FLOAT_EQ(output[background + 3], 0.0f)
        << "Foreground alpha must not bleed across the depth discontinuity";
}

TEST_F(PostProcessPassGpuContractTest,
       MotionBlurPreservesStaticLayerAndBlursMultipleMovingLayerRegions)
{
    Artifact::MotionBlurPass pass;
    ASSERT_TRUE(pass.initialize(gpu_.device(), gpu_.context()));
    ASSERT_TRUE(pass.ready());

    // Post-composite fixture: static background and mark, plus independently
    // moving objects at different depths and in different directions.
    std::array<float, kPixelCount * 4> color{};
    std::array<float, kPixelCount * 2> velocity{};
    std::array<float, kPixelCount> depth{};
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        color[pixel * 4 + 2] = 0.2f;
        color[pixel * 4 + 3] = 1.0f;
        depth[pixel] = 0.8f;
        setVelocityPixels(velocity, pixel, 0.0f, 0.0f);
    }

    const auto setPixel = [&](unsigned x, unsigned y, float r, float g, float b,
                              float z, float vx, float vy) {
        const auto pixel = pixelOffset(x, y) / 4;
        color[pixel * 4] = r;
        color[pixel * 4 + 1] = g;
        color[pixel * 4 + 2] = b;
        color[pixel * 4 + 3] = 1.0f;
        depth[pixel] = z;
        setVelocityPixels(velocity, pixel, vx, vy);
    };
    setPixel(2, 2, 0.0f, 1.0f, 0.0f, 0.8f, 0.0f, 0.0f); // static mark
    setPixel(2, 4, 0.0f, 0.0f, 0.2f, 0.2f, 2.0f, 0.0f);
    setPixel(3, 4, 0.0f, 0.0f, 0.2f, 0.2f, 2.0f, 0.0f);
    setPixel(4, 4, 1.0f, 0.0f, 0.0f, 0.2f, 2.0f, 0.0f); // horizontal motion
    setPixel(5, 4, 0.0f, 0.0f, 0.2f, 0.2f, 2.0f, 0.0f);
    setPixel(6, 5, 0.0f, 0.0f, 0.2f, 0.5f, 0.0f, 2.0f);
    setPixel(6, 6, 1.0f, 1.0f, 0.0f, 0.5f, 0.0f, 2.0f); // vertical motion
    setPixel(6, 7, 0.0f, 0.0f, 0.2f, 0.5f, 0.0f, 2.0f);

    auto colorTexture = createTexture(
        gpu_.device(), "Motion blur layer-combination color", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, color.data(), kWidth * 4 * sizeof(float));
    auto velocityTexture = createTexture(
        gpu_.device(), "Motion blur layer-combination velocity", TEX_FORMAT_RG32_FLOAT,
        BIND_SHADER_RESOURCE, velocity.data(), kWidth * 2 * sizeof(float));
    auto depthTexture = createTexture(
        gpu_.device(), "Motion blur layer-combination depth", TEX_FORMAT_R32_FLOAT,
        BIND_SHADER_RESOURCE, depth.data(), kWidth * sizeof(float));
    auto outputTexture = createTexture(
        gpu_.device(), "Motion blur layer-combination output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(colorTexture, nullptr);
    ASSERT_NE(velocityTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);

    auto* colorSrv = colorTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* velocitySrv = velocityTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(colorSrv, nullptr);
    ASSERT_NE(velocitySrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::MotionBlurSettings settings;
    settings.enabled = true;
    settings.shutterAngle = 360.0f;
    settings.velocityScale = 1.0f;
    settings.sampleCount = 8;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, velocitySrv, depthSrv,
                           outputUav, kWidth, kHeight, settings));

    std::array<float, kPixelCount * 4> output{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, output));
    if (const char* outputDirectory = std::getenv("ARTIFACT_MOTION_BLUR_IMAGE_DIR")) {
        const std::filesystem::path directory(outputDirectory);
        std::error_code error;
        std::filesystem::create_directories(directory, error);
        ASSERT_FALSE(error) << "Could not create image output directory: " << error.message();
        ASSERT_TRUE(writeMotionBlurPpm(directory / "motion-blur-input.ppm", color));
        ASSERT_TRUE(writeMotionBlurPpm(directory / "motion-blur-output.ppm", output));
    }
    const auto stationary = pixelOffset(2, 2);
    const auto redCenter = pixelOffset(4, 4);
    const auto redTrail = pixelOffset(3, 4);
    const auto yellowCenter = pixelOffset(6, 6);
    const auto yellowTrail = pixelOffset(6, 5);
    EXPECT_FLOAT_EQ(output[stationary], 0.0f);
    EXPECT_FLOAT_EQ(output[stationary + 1], 1.0f)
        << "Zero-velocity layer content should remain unchanged";
    EXPECT_LT(output[redCenter], 1.0f);
    EXPECT_GT(output[redTrail], 0.0f)
        << "Horizontal motion should produce a horizontal trail";
    EXPECT_LT(output[yellowCenter], 1.0f);
    EXPECT_GT(output[yellowTrail], 0.0f)
        << "Vertical motion should produce a vertical trail";
}

TEST_F(PostProcessPassGpuContractTest,
       MotionBlurScalesVelocityAndClampsDegenerateParameters)
{
    Artifact::MotionBlurPass pass;
    ASSERT_TRUE(pass.initialize(gpu_.device(), gpu_.context()));
    ASSERT_TRUE(pass.ready());

    std::array<float, kPixelCount * 4> color{};
    std::array<float, kPixelCount * 2> velocity{};
    std::array<float, kPixelCount> depth{};
    initializeStaticVelocity(velocity);
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        setVelocityPixels(velocity, pixel, 2.0f, 0.0f);
        depth[pixel] = 0.5f;
    }
    const auto center = pixelOffset(4, 4);
    color[center] = 1.0f;
    color[center + 3] = 1.0f;

    auto colorTexture = createTexture(
        gpu_.device(), "Motion blur scale color", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, color.data(), kWidth * 4 * sizeof(float));
    auto velocityTexture = createTexture(
        gpu_.device(), "Motion blur scale velocity", TEX_FORMAT_RG32_FLOAT,
        BIND_SHADER_RESOURCE, velocity.data(), kWidth * 2 * sizeof(float));
    auto depthTexture = createTexture(
        gpu_.device(), "Motion blur scale depth", TEX_FORMAT_R32_FLOAT,
        BIND_SHADER_RESOURCE, depth.data(), kWidth * sizeof(float));
    auto outputTexture = createTexture(
        gpu_.device(), "Motion blur scale output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(colorTexture, nullptr);
    ASSERT_NE(velocityTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);

    auto* colorSrv = colorTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* velocitySrv = velocityTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(colorSrv, nullptr);
    ASSERT_NE(velocitySrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    const auto run = [&](const Artifact::MotionBlurSettings& settings) {
        std::array<float, kPixelCount * 4> output{};
        EXPECT_TRUE(pass.apply(gpu_.context(), colorSrv, velocitySrv, depthSrv,
                               outputUav, kWidth, kHeight, settings));
        EXPECT_TRUE(readbackRgba32f(gpu_, outputTexture, output));
        return output;
    };
    const auto alphaSum = [](const std::array<float, kPixelCount * 4>& image) {
        double total = 0.0;
        for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
            total += static_cast<double>(image[pixel * 4 + 3]);
        }
        return total;
    };

    Artifact::MotionBlurSettings settings;
    settings.enabled = true;
    settings.shutterAngle = 360.0f;
    settings.shutterPhase = 0.0f;
    settings.velocityScale = 1.0f;
    settings.sampleCount = 8;
    const auto full = run(settings);

    settings.shutterShape = Artifact::MotionBlurShutterShape::Triangle;
    const auto triangle = run(settings);
    EXPECT_GT(triangle[center + 3], full[center + 3]);
    settings.shutterShape = Artifact::MotionBlurShutterShape::Trapezoid;
    settings.trapezoidPlateau = 0.5f;
    const auto trapezoid = run(settings);
    EXPECT_GT(trapezoid[center + 3], full[center + 3]);
    EXPECT_LT(trapezoid[center + 3], triangle[center + 3]);
    settings.shutterShape = Artifact::MotionBlurShutterShape::Rectangular;

    settings.shutterAngle = 180.0f;
    const auto finiteFallbackReference = run(settings);
    settings.shutterAngle = std::numeric_limits<float>::quiet_NaN();
    settings.shutterPhase = std::numeric_limits<float>::infinity();
    settings.velocityScale = std::numeric_limits<float>::quiet_NaN();
    const auto nonFiniteParameters = run(settings);
    for (std::size_t i = 0; i < finiteFallbackReference.size(); ++i) {
        EXPECT_FLOAT_EQ(nonFiniteParameters[i], finiteFallbackReference[i]);
    }

    settings.shutterAngle = 360.0f;
    settings.shutterPhase = 0.0f;
    settings.velocityScale = 1.0f;

    settings.velocityScale = 0.5f;
    const auto half = run(settings);
    settings.velocityScale = 2.0f;
    const auto doubled = run(settings);

    // Halving the velocity collapses every sample onto the source pixel, the
    // base velocity dilutes it across three columns, and doubling it spreads
    // over five columns.
    const auto twoColumnsAway = pixelOffset(6, 4);
    EXPECT_FLOAT_EQ(half[center + 3], 1.0f);
    EXPECT_FLOAT_EQ(full[center + 3], 0.5f);
    EXPECT_FLOAT_EQ(doubled[center + 3], 0.25f);
    EXPECT_GT(half[center + 3], full[center + 3]);
    EXPECT_GT(full[center + 3], doubled[center + 3]);
    EXPECT_FLOAT_EQ(full[twoColumnsAway + 3], 0.0f);
    EXPECT_GT(doubled[twoColumnsAway + 3], 0.0f);
    EXPECT_NEAR(alphaSum(half), 1.0, 1e-3);
    EXPECT_NEAR(alphaSum(full), 1.0, 1e-3);
    EXPECT_NEAR(alphaSum(doubled), 1.0, 1e-3);

    // A negative shutter is clamped to zero, which is an exact passthrough.
    settings.velocityScale = 1.0f;
    settings.shutterAngle = -90.0f;
    const auto negativeShutter = run(settings);
    EXPECT_FLOAT_EQ(negativeShutter[center + 3], 1.0f);
    EXPECT_FLOAT_EQ(negativeShutter[pixelOffset(3, 4) + 3], 0.0f);

    // One sample is the lower clamp of the sample count and also passthrough.
    settings.shutterAngle = 360.0f;
    settings.sampleCount = 1;
    const auto singleSample = run(settings);
    EXPECT_FLOAT_EQ(singleSample[center + 3], 1.0f);
    EXPECT_FLOAT_EQ(singleSample[pixelOffset(3, 4) + 3], 0.0f);

    // Extreme velocity still clamps every sample inside the surface.
    settings.sampleCount = 8;
    settings.velocityScale = 1000.0f;
    const auto extremeVelocity = run(settings);
    for (const float value : extremeVelocity) {
        EXPECT_TRUE(std::isfinite(value));
    }
    // At this speed every tap reaches a transparent horizontal edge.
    EXPECT_DOUBLE_EQ(alphaSum(extremeVelocity), 0.0);
}

TEST_F(PostProcessPassGpuContractTest,
       MotionBlurRotationFixtureWritesImagesForChecker)
{
    Artifact::MotionBlurPass pass;
    ASSERT_TRUE(pass.initialize(gpu_.device(), gpu_.context()));
    ASSERT_TRUE(pass.ready());

    // Tangential velocity field rotating around the centre, so a marker on the
    // left edge must smear vertically while the centre stays sharp.
    std::array<float, kPixelCount * 4> color{};
    std::array<float, kPixelCount * 2> velocity{};
    std::array<float, kPixelCount> depth{};
    initializeStaticVelocity(velocity);
    for (unsigned y = 0; y < kHeight; ++y) {
        for (unsigned x = 0; x < kWidth; ++x) {
            const auto pixel = pixelOffset(x, y) / 4;
            color[pixel * 4 + 2] = 0.2f;
            color[pixel * 4 + 3] = 1.0f;
            depth[pixel] = 0.5f;
            setVelocityPixels(
                velocity, pixel,
                -static_cast<float>(static_cast<int>(y) - 4),
                static_cast<float>(static_cast<int>(x) - 4));
        }
    }
    const auto setMarker = [&](unsigned x, unsigned y, float r, float g,
                               float b) {
        const auto pixel = pixelOffset(x, y) / 4;
        color[pixel * 4] = r;
        color[pixel * 4 + 1] = g;
        color[pixel * 4 + 2] = b;
        color[pixel * 4 + 3] = 1.0f;
    };
    setMarker(4, 4, 0.0f, 1.0f, 0.0f); // rotation centre has zero velocity
    setMarker(2, 4, 1.0f, 0.0f, 0.0f); // left marker, tangential velocity (0,-2)

    auto colorTexture = createTexture(
        gpu_.device(), "Motion blur rotation color", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, color.data(), kWidth * 4 * sizeof(float));
    auto velocityTexture = createTexture(
        gpu_.device(), "Motion blur rotation velocity", TEX_FORMAT_RG32_FLOAT,
        BIND_SHADER_RESOURCE, velocity.data(), kWidth * 2 * sizeof(float));
    auto depthTexture = createTexture(
        gpu_.device(), "Motion blur rotation depth", TEX_FORMAT_R32_FLOAT,
        BIND_SHADER_RESOURCE, depth.data(), kWidth * sizeof(float));
    auto outputTexture = createTexture(
        gpu_.device(), "Motion blur rotation output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(colorTexture, nullptr);
    ASSERT_NE(velocityTexture, nullptr);
    ASSERT_NE(depthTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);

    auto* colorSrv = colorTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* velocitySrv = velocityTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthSrv = depthTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(colorSrv, nullptr);
    ASSERT_NE(velocitySrv, nullptr);
    ASSERT_NE(depthSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    Artifact::MotionBlurSettings settings;
    settings.enabled = true;
    settings.shutterAngle = 360.0f;
    settings.shutterPhase = 0.0f;
    settings.velocityScale = 1.0f;
    settings.sampleCount = 8;
    ASSERT_TRUE(pass.apply(gpu_.context(), colorSrv, velocitySrv, depthSrv,
                           outputUav, kWidth, kHeight, settings));

    std::array<float, kPixelCount * 4> output{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, output));
    if (const char* outputDirectory = std::getenv("ARTIFACT_MOTION_BLUR_IMAGE_DIR")) {
        const std::filesystem::path directory(outputDirectory);
        std::error_code error;
        std::filesystem::create_directories(directory, error);
        ASSERT_FALSE(error) << "Could not create image output directory: " << error.message();
        ASSERT_TRUE(writeMotionBlurPpm(directory / "motion-blur-rotation-input.ppm", color));
        ASSERT_TRUE(writeMotionBlurPpm(directory / "motion-blur-rotation-output.ppm", output));
    }

    const auto stationary = pixelOffset(4, 4);
    EXPECT_FLOAT_EQ(output[stationary + 1], 1.0f)
        << "Zero-velocity rotation centre should remain unchanged";
    EXPECT_GT(output[pixelOffset(2, 3)], 0.0f)
        << "Tangential motion should smear the marker above it";
    EXPECT_GT(output[pixelOffset(2, 5)], 0.0f)
        << "Tangential motion should smear the marker below it";
    EXPECT_FLOAT_EQ(output[pixelOffset(1, 4)], 0.0f)
        << "Rotation must not leave a horizontal trail";
    EXPECT_FLOAT_EQ(output[pixelOffset(3, 4)], 0.0f)
        << "Rotation must not leave a horizontal trail";
}

// Shader hot reload (Phase 1): requires ARTIFACT_SHADER_HOT_RELOAD=1 and
// ARTIFACT_SHADER_HOT_RELOAD_DIR=<dir> in the test process environment
// (the enable flag is resolved once per process). Exercises the LUT3D
// pilot executor end to end: startup override, runtime reload swap at
// the dispatch boundary, and last-good retention on compile errors.
TEST_F(PostProcessPassGpuContractTest, Lut3dShaderHotReloadSwapsAndKeepsLastGood)
{
    if (!ArtifactCore::shaderHotReloadEnabled()) {
        GTEST_SKIP() << "Set ARTIFACT_SHADER_HOT_RELOAD=1 and "
                        "ARTIFACT_SHADER_HOT_RELOAD_DIR=<dir> to run this test";
    }
    const std::string directory = ArtifactCore::shaderHotReloadDirectory();
    ASSERT_FALSE(directory.empty());
    std::error_code dirError;
    std::filesystem::create_directories(directory, dirError);
    ASSERT_FALSE(dirError) << "Could not create hot-reload directory: " << dirError.message();

    const std::filesystem::path shaderPath =
        std::filesystem::path(directory) / "LUT3DApply.hlsl";
    const std::string embeddedSource = ArtifactCore::Shaders::LUT3D::LUT3DSource;
    std::string scaledSource = embeddedSource;
    const std::string storeLine =
        "g_OutputTexture[id.xy] = float4(result.rgb, color.a).bgra;";
    const auto storePos = scaledSource.find(storeLine);
    ASSERT_NE(storePos, std::string::npos);
    scaledSource.replace(storePos, storeLine.size(),
                         "g_OutputTexture[id.xy] = float4(result.rgb, color.a).bgra * float4(0.25f, 0.25f, 0.25f, 1.0f);");

    const auto writeShader = [&shaderPath](const std::string& source) {
        std::ofstream file(shaderPath, std::ios::binary | std::ios::trunc);
        file << source;
        return file.good();
    };

    // Variant A must be in place before the post-process object builds
    // its LUT pipeline, so startup uses the override instead of embedded.
    ASSERT_TRUE(writeShader(scaledSource));

    ArtifactCore::GpuContext context(gpu_.device(), gpu_.context());
    Artifact::ArtifactFinalPostProcess postProcess(context);

    std::array<float, kPixelCount * 4> input{};
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        input[pixel * 4 + 0] = 1.0f;
        input[pixel * 4 + 3] = 1.0f;
    }
    auto inputTexture = createTexture(
        gpu_.device(), "LUT hot reload input", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, input.data(), kWidth * 4 * sizeof(float));
    auto outputTexture = createTexture(
        gpu_.device(), "LUT hot reload output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(inputTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);
    auto* inputSrv = inputTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(inputSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    postProcess.updateFromColorLUT(invertRgbLut.data(), 2);
    ASSERT_TRUE(postProcess.hasActiveLUT());

    const auto applyAndReadPixel0 = [&]() {
        EXPECT_TRUE(postProcess.apply(
            gpu_.context(), inputSrv, outputUav, kWidth, kHeight));
        std::array<float, kPixelCount * 4> output{};
        EXPECT_TRUE(readbackRgba32f(gpu_, outputTexture, output));
        return std::array<float, 4>{output[0], output[1], output[2], output[3]};
    };

    // Startup override (scaled by 0.25) is in effect. Channel 0 is
    // checked relatively below: its absolute value currently disagrees
    // with UploadedLutTransformsPixels... expectations on this tree
    // (pre-existing, confirmed by A/B with hot reload stashed), while
    // channels 1/2 carry the scale signal this test needs.
    const auto scaledPixel = applyAndReadPixel0();
    EXPECT_NEAR(scaledPixel[1], 0.25f, 1.0e-3f);
    EXPECT_NEAR(scaledPixel[2], 0.25f, 1.0e-3f);
    EXPECT_NEAR(scaledPixel[3], 1.0f, 1.0e-3f);

    // Restore the embedded source: reload must succeed and the next
    // applies must run the restored (unscaled) pipeline.
    ASSERT_TRUE(writeShader(embeddedSource));
    EXPECT_TRUE(ArtifactCore::reloadShaderFromFile(shaderPath.string()));
    const auto restoredPixel = applyAndReadPixel0();
    EXPECT_NEAR(scaledPixel[0], 0.25f * restoredPixel[0], 1.0e-3f);
    EXPECT_NEAR(restoredPixel[1], 1.0f, 1.0e-3f);
    EXPECT_NEAR(restoredPixel[2], 1.0f, 1.0e-3f);
    EXPECT_NEAR(restoredPixel[3], 1.0f, 1.0e-3f);

    // Broken HLSL: reload fails and the last good pipeline keeps running.
    ASSERT_TRUE(writeShader("this is not valid HLSL {{{"));
    EXPECT_FALSE(ArtifactCore::reloadShaderFromFile(shaderPath.string()));
    const auto lastGoodPixel = applyAndReadPixel0();
    EXPECT_NEAR(lastGoodPixel[0], restoredPixel[0], 1.0e-3f);
    EXPECT_NEAR(lastGoodPixel[1], 1.0f, 1.0e-3f);
    EXPECT_NEAR(lastGoodPixel[2], 1.0f, 1.0e-3f);
    EXPECT_NEAR(lastGoodPixel[3], 1.0f, 1.0e-3f);

    std::error_code removeError;
    std::filesystem::remove(shaderPath, removeError);
}

// External command channel: an AI/driver process drops req-*.json files
// into <hotReloadDir>/commands and reads res-*.json replies. Same env
// gating as the direct hot-reload test above.
TEST_F(PostProcessPassGpuContractTest, Lut3dShaderHotReloadCommandChannelDrivesReload)
{
    if (!ArtifactCore::shaderHotReloadEnabled()) {
        GTEST_SKIP() << "Set ARTIFACT_SHADER_HOT_RELOAD=1 and "
                        "ARTIFACT_SHADER_HOT_RELOAD_DIR=<dir> to run this test";
    }
    const std::string directory = ArtifactCore::shaderHotReloadDirectory();
    ASSERT_FALSE(directory.empty());
    const std::filesystem::path hotDir(directory);
    const std::filesystem::path commandsDir = hotDir / "commands";
    std::error_code dirError;
    std::filesystem::create_directories(commandsDir, dirError);
    ASSERT_FALSE(dirError) << dirError.message();

    const std::filesystem::path shaderPath = hotDir / "LUT3DApply.hlsl";
    const std::string embeddedSource = ArtifactCore::Shaders::LUT3D::LUT3DSource;
    std::string scaledSource = embeddedSource;
    const std::string storeLine =
        "g_OutputTexture[id.xy] = float4(result.rgb, color.a).bgra;";
    const auto storePos = scaledSource.find(storeLine);
    ASSERT_NE(storePos, std::string::npos);
    scaledSource.replace(storePos, storeLine.size(),
                         "g_OutputTexture[id.xy] = float4(result.rgb, color.a).bgra * float4(0.25f, 0.25f, 0.25f, 1.0f);");

    const auto writeText = [](const std::filesystem::path& path, const std::string& text) {
        std::ofstream file(path, std::ios::binary | std::ios::trunc);
        file << text;
        return file.good();
    };
    ASSERT_TRUE(writeText(shaderPath, scaledSource));

    ArtifactCore::GpuContext context(gpu_.device(), gpu_.context());
    Artifact::ArtifactFinalPostProcess postProcess(context);

    std::array<float, kPixelCount * 4> input{};
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        input[pixel * 4 + 0] = 1.0f;
        input[pixel * 4 + 3] = 1.0f;
    }
    auto inputTexture = createTexture(
        gpu_.device(), "LUT command channel input", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, input.data(), kWidth * 4 * sizeof(float));
    auto outputTexture = createTexture(
        gpu_.device(), "LUT command channel output", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(inputTexture, nullptr);
    ASSERT_NE(outputTexture, nullptr);
    auto* inputSrv = inputTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outputUav = outputTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(inputSrv, nullptr);
    ASSERT_NE(outputUav, nullptr);

    postProcess.updateFromColorLUT(invertRgbLut.data(), 2);
    ASSERT_TRUE(postProcess.hasActiveLUT());

    ASSERT_TRUE(postProcess.apply(gpu_.context(), inputSrv, outputUav, kWidth, kHeight));
    std::array<float, kPixelCount * 4> scaledOutput{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, scaledOutput));
    EXPECT_NEAR(scaledOutput[1], 0.25f, 1.0e-3f);

    const auto runCommand = [&](const std::string& id, const std::string& json) -> QJsonObject {
        const std::filesystem::path requestPath = commandsDir / ("req-" + id + ".json");
        const std::filesystem::path resultPath = commandsDir / ("res-" + id + ".json");
        std::error_code ignored;
        std::filesystem::remove(resultPath, ignored);
        EXPECT_TRUE(writeText(requestPath, json));
        EXPECT_TRUE(ArtifactCore::processShaderHotReloadCommands(commandsDir.string()));
        EXPECT_FALSE(std::filesystem::exists(requestPath)) << "request must be consumed";
        std::ifstream resultFile(resultPath);
        EXPECT_TRUE(resultFile.good()) << "missing result for " << id;
        if (!resultFile.good()) {
            return QJsonObject{};
        }
        const std::string text{std::istreambuf_iterator<char>(resultFile),
                               std::istreambuf_iterator<char>()};
        const QJsonDocument doc = QJsonDocument::fromJson(QByteArray(text.data(), static_cast<qsizetype>(text.size())));
        EXPECT_FALSE(doc.isNull());
        return doc.object();
    };

    const QJsonObject status = runCommand("t-status", R"({"id":"t-status","action":"status"})");
    EXPECT_TRUE(status.value(QStringLiteral("ok")).toBool());
    const QJsonArray watched = status.value(QStringLiteral("watchedFiles")).toArray();
    ASSERT_FALSE(watched.isEmpty());
    EXPECT_TRUE(watched.first().toString().endsWith(QStringLiteral("LUT3DApply.hlsl")));

    ASSERT_TRUE(writeText(shaderPath, embeddedSource));
    const QJsonObject reload = runCommand(
        "t-reload", R"({"id":"t-reload","action":"reloadShader","file":"LUT3DApply.hlsl"})");
    EXPECT_TRUE(reload.value(QStringLiteral("ok")).toBool());
    EXPECT_TRUE(reload.value(QStringLiteral("reloaded")).toBool());

    ASSERT_TRUE(postProcess.apply(gpu_.context(), inputSrv, outputUav, kWidth, kHeight));
    std::array<float, kPixelCount * 4> restoredOutput{};
    ASSERT_TRUE(readbackRgba32f(gpu_, outputTexture, restoredOutput));
    EXPECT_NEAR(restoredOutput[1], 1.0f, 1.0e-3f);

    const QJsonObject bad = runCommand("t-bad", R"({"id":"t-bad","action":"noSuchAction"})");
    EXPECT_FALSE(bad.value(QStringLiteral("ok")).toBool());

    std::error_code ignored;
    std::filesystem::remove(shaderPath, ignored);
    for (const char* file : {"res-t-status.json", "res-t-reload.json", "res-t-bad.json"}) {
        std::filesystem::remove(commandsDir / file, ignored);
    }
}

// Graphics shader hot reload (Phase 2 pilot): the DrawSprite PSO rebuilds
// from SpritePS.hlsl overrides and DiligentImmediateSubmitter picks it up
// at its next submit boundary via ShaderManager::pipelineGeneration(),
// without setPSOs being called again. Same env gating as above.
TEST_F(PostProcessPassGpuContractTest,
       SpriteShaderHotReloadRebuildsPipelineAndSubmitterRefreshes)
{
    if (!ArtifactCore::shaderHotReloadEnabled()) {
        GTEST_SKIP() << "Set ARTIFACT_SHADER_HOT_RELOAD=1 and "
                        "ARTIFACT_SHADER_HOT_RELOAD_DIR=<dir> to run this test";
    }
    const std::string directory = ArtifactCore::shaderHotReloadDirectory();
    ASSERT_FALSE(directory.empty());
    const std::filesystem::path hotDir(directory);
    std::error_code fsError;
    std::filesystem::create_directories(hotDir, fsError);
    ASSERT_FALSE(fsError) << fsError.message();
    const std::filesystem::path spritePsPath = hotDir / "SpritePS.hlsl";
    const std::filesystem::path spriteVsPath = hotDir / "SpriteVS.hlsl";
    std::filesystem::remove(spritePsPath, fsError);
    std::filesystem::remove(spriteVsPath, fsError);

    Artifact::ShaderManager shaders(
        RefCntAutoPtr<IRenderDevice>(gpu_.device()), TEX_FORMAT_RGBA8_UNORM);
    ASSERT_TRUE(shaders.isInitialized());
    shaders.createShaders();
    shaders.createPSOs();
    Artifact::DiligentImmediateSubmitter submitter;
    submitter.createBuffers(
        RefCntAutoPtr<IRenderDevice>(gpu_.device()), TEX_FORMAT_RGBA8_UNORM);
    submitter.setPSOs(shaders);

    constexpr std::array<Uint8, 4> spriteTexel{255, 255, 255, 255};
    TextureDesc spriteTextureDesc;
    spriteTextureDesc.Name = "Sprite hot reload contract";
    spriteTextureDesc.Type = RESOURCE_DIM_TEX_2D;
    spriteTextureDesc.Width = 1;
    spriteTextureDesc.Height = 1;
    spriteTextureDesc.MipLevels = 1;
    spriteTextureDesc.Format = TEX_FORMAT_RGBA8_UNORM;
    spriteTextureDesc.Usage = USAGE_IMMUTABLE;
    spriteTextureDesc.BindFlags = BIND_SHADER_RESOURCE;
    TextureSubResData spriteSubresource;
    spriteSubresource.pData = spriteTexel.data();
    spriteSubresource.Stride = spriteTexel.size();
    TextureData spriteInitialData;
    spriteInitialData.pSubResources = &spriteSubresource;
    spriteInitialData.NumSubresources = 1;
    RefCntAutoPtr<ITexture> spriteTexture;
    gpu_.device()->CreateTexture(spriteTextureDesc, &spriteInitialData, &spriteTexture);
    ASSERT_NE(spriteTexture, nullptr);
    auto* spriteSRV = spriteTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    ASSERT_NE(spriteSRV, nullptr);

    auto outputTexture = createTextureWithSize(
        gpu_.device(), "Sprite hot reload output", TEX_FORMAT_RGBA8_UNORM,
        BIND_RENDER_TARGET | BIND_SHADER_RESOURCE, 64, 64, nullptr, 0);
    ASSERT_NE(outputTexture, nullptr);
    auto* rtv = outputTexture->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET);
    ASSERT_NE(rtv, nullptr);

    const auto drawSpriteAndReadCenter = [&]() -> std::array<float, 4> {
        const float clearColor[4] = {0.0f, 0.0f, 0.0f, 0.0f};
        gpu_.context()->ClearRenderTarget(
            rtv, clearColor, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        Artifact::RenderCommandBuffer buffer;
        buffer.setTargetRTV(rtv);
        Artifact::SpritePkt sprite{};
        sprite.xform.offset = {8.0f, 8.0f};
        sprite.xform.scale = {48.0f, 48.0f};
        sprite.xform.screenSize = {64.0f, 64.0f};
        sprite.pSRV = spriteSRV;
        buffer.append(sprite);
        submitter.submit(buffer, gpu_.context());
        gpu_.flushAndWait();

        auto desc = outputTexture->GetDesc();
        desc.Name = "Sprite hot reload readback";
        desc.Usage = USAGE_STAGING;
        desc.BindFlags = BIND_NONE;
        desc.CPUAccessFlags = CPU_ACCESS_READ;
        RefCntAutoPtr<ITexture> staging;
        gpu_.device()->CreateTexture(desc, nullptr, &staging);
        EXPECT_NE(staging, nullptr);
        if (!staging) {
            return {};
        }
        CopyTextureAttribs copy;
        copy.pSrcTexture = outputTexture.RawPtr();
        copy.SrcTextureTransitionMode = RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
        copy.pDstTexture = staging.RawPtr();
        copy.DstTextureTransitionMode = RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
        gpu_.context()->CopyTexture(copy);
        gpu_.flushAndWait();
        MappedTextureSubresource mapped;
        gpu_.context()->MapTextureSubresource(
            staging, 0, 0, MAP_READ, MAP_FLAG_DO_NOT_WAIT, nullptr, mapped);
        EXPECT_NE(mapped.pData, nullptr);
        if (!mapped.pData) {
            return {};
        }
        const auto* center = reinterpret_cast<const unsigned char*>(mapped.pData) +
                             static_cast<std::size_t>(32) * mapped.Stride + 32 * 4;
        const std::array<float, 4> pixel{
            center[0] / 255.0f, center[1] / 255.0f,
            center[2] / 255.0f, center[3] / 255.0f};
        gpu_.context()->UnmapTextureSubresource(staging, 0, 0);
        return pixel;
    };

    const auto psoBefore = shaders.spritePsoAndSrb().pPSO;
    const auto transformPsoBefore = shaders.spriteTransformPsoAndSrb().pPSO;
    const auto maskedPsoBefore = shaders.maskedSpritePsoAndSrb().pPSO;
    const auto glyphPsoBefore = shaders.glyphQuadPsoAndSrb().pPSO;
    const auto generationBefore = shaders.pipelineGeneration();
    const auto baseline = drawSpriteAndReadCenter();
    EXPECT_GT(baseline[0], 0.9f);
    EXPECT_GT(baseline[3], 0.9f);

    std::string scaledSource = ArtifactCore::g_qsBasicSprite2DImagePS.toStdString();
    const std::string scaleToken = "float4(1.0, 1.0, 1.0, alphaMultiplier)";
    const auto scalePos = scaledSource.find(scaleToken);
    ASSERT_NE(scalePos, std::string::npos);
    scaledSource.replace(scalePos, scaleToken.size(),
                         "float4(0.25, 0.25, 0.25, alphaMultiplier)");
    {
        std::ofstream file(spritePsPath, std::ios::binary | std::ios::trunc);
        file << scaledSource;
        ASSERT_TRUE(file.good());
    }

    EXPECT_TRUE(shaders.reloadSpriteShadersFromDisk());
    EXPECT_GT(shaders.pipelineGeneration(), generationBefore);
    EXPECT_NE(shaders.spritePsoAndSrb().pPSO, psoBefore);
    // Rollout: every PSO sharing the sprite shaders is rebuilt too.
    EXPECT_NE(shaders.spriteTransformPsoAndSrb().pPSO, transformPsoBefore);
    EXPECT_NE(shaders.maskedSpritePsoAndSrb().pPSO, maskedPsoBefore);
    EXPECT_NE(shaders.glyphQuadPsoAndSrb().pPSO, glyphPsoBefore);

    // No setPSOs() recall: submitImpl must refresh from the generation.
    const auto scaled = drawSpriteAndReadCenter();
    EXPECT_NEAR(scaled[0], 0.25f, 0.03f);
    EXPECT_NEAR(scaled[1], 0.25f, 0.03f);
    EXPECT_NEAR(scaled[2], 0.25f, 0.03f);
    EXPECT_GT(scaled[3], 0.9f);

    {
        std::ofstream file(spritePsPath, std::ios::binary | std::ios::trunc);
        file << "this is not valid HLSL {{{";
        ASSERT_TRUE(file.good());
    }
    const auto generationAfterGood = shaders.pipelineGeneration();
    const auto psoAfterGood = shaders.spritePsoAndSrb().pPSO;
    EXPECT_FALSE(shaders.reloadSpriteShadersFromDisk());
    EXPECT_EQ(shaders.pipelineGeneration(), generationAfterGood);
    EXPECT_EQ(shaders.spritePsoAndSrb().pPSO, psoAfterGood);

    const auto lastGood = drawSpriteAndReadCenter();
    EXPECT_NEAR(lastGood[0], 0.25f, 0.03f);

    // Release ShaderManager/Submitter device resources explicitly (PSO
    // cache etc.) so the next test's Vulkan device can be created; the
    // Vulkan backend allows only one live instance/device at a time.
    submitter.destroy();
    shaders.destroy();
    gpu_.flushAndWait();

    std::filesystem::remove(spritePsPath, fsError);
    std::filesystem::remove(spriteVsPath, fsError);
}

// Blend-mode compute hot reload: per-mode override files
// (Blend_<Mode>.hlsl) registered by LayerBlendPipeline. Same env gating.
TEST_F(PostProcessPassGpuContractTest, BlendShaderHotReloadSwapsNormalModeOutput)
{
    if (!ArtifactCore::shaderHotReloadEnabled()) {
        GTEST_SKIP() << "Set ARTIFACT_SHADER_HOT_RELOAD=1 and "
                        "ARTIFACT_SHADER_HOT_RELOAD_DIR=<dir> to run this test";
    }
    const std::string directory = ArtifactCore::shaderHotReloadDirectory();
    ASSERT_FALSE(directory.empty());
    const std::filesystem::path hotDir(directory);
    std::error_code fsError;
    std::filesystem::create_directories(hotDir, fsError);
    ASSERT_FALSE(fsError) << fsError.message();
    const std::filesystem::path shaderPath = hotDir / "Blend_Normal.hlsl";
    std::filesystem::remove(shaderPath, fsError);

    auto gpuContext = std::make_shared<ArtifactCore::GpuContext>(
        gpu_.device(), gpu_.context());
    ArtifactCore::LayerBlendPipeline pipeline{
        ArtifactCore::SharedPtr<ArtifactCore::GpuContext>(gpuContext)};
    ASSERT_TRUE(pipeline.initialize());

    std::array<float, kPixelCount * 4> srcData{};
    std::array<float, kPixelCount * 4> dstData{};
    for (std::size_t pixel = 0; pixel < kPixelCount; ++pixel) {
        srcData[pixel * 4 + 0] = 1.0f;
        srcData[pixel * 4 + 3] = 1.0f;
        dstData[pixel * 4 + 2] = 1.0f;
        dstData[pixel * 4 + 3] = 1.0f;
    }
    auto srcTexture = createTexture(
        gpu_.device(), "Blend hot reload src", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, srcData.data(), kWidth * 4 * sizeof(float));
    auto dstTexture = createTexture(
        gpu_.device(), "Blend hot reload dst", TEX_FORMAT_RGBA32_FLOAT,
        BIND_SHADER_RESOURCE, dstData.data(), kWidth * 4 * sizeof(float));
    auto outTexture = createTexture(
        gpu_.device(), "Blend hot reload out", TEX_FORMAT_RGBA32_FLOAT,
        BIND_UNORDERED_ACCESS | BIND_SHADER_RESOURCE, nullptr, 0);
    ASSERT_NE(srcTexture, nullptr);
    ASSERT_NE(dstTexture, nullptr);
    ASSERT_NE(outTexture, nullptr);
    auto* srcSrv = srcTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* dstSrv = dstTexture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* outUav = outTexture->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ASSERT_NE(srcSrv, nullptr);
    ASSERT_NE(dstSrv, nullptr);
    ASSERT_NE(outUav, nullptr);

    const auto blendAndRead = [&]() -> std::array<float, 4> {
        EXPECT_TRUE(pipeline.blend(
            gpu_.context(), srcSrv, dstSrv, outUav,
            ArtifactCore::BlendMode::Normal, 1.0f));
        gpu_.flushAndWait();
        std::array<float, kPixelCount * 4> output{};
        EXPECT_TRUE(readbackRgba32f(gpu_, outTexture, output));
        return {output[0], output[1], output[2], output[3]};
    };

    const auto baseline = blendAndRead();
    EXPECT_NEAR(baseline[0], 1.0f, 1.0e-3f);
    EXPECT_NEAR(baseline[1], 0.0f, 1.0e-3f);
    EXPECT_NEAR(baseline[2], 0.0f, 1.0e-3f);

    std::string scaledSource = ArtifactCore::normalBlendShaderText.toStdString();
    const std::string blendLine = "float3 blended = srcRGB + dst.rgb * (1.0 - srcA);";
    const auto blendPos = scaledSource.find(blendLine);
    ASSERT_NE(blendPos, std::string::npos);
    scaledSource.replace(blendPos, blendLine.size(),
                         "float3 blended = (srcRGB + dst.rgb * (1.0 - srcA)) * 0.25;");
    {
        std::ofstream file(shaderPath, std::ios::binary | std::ios::trunc);
        file << scaledSource;
        ASSERT_TRUE(file.good());
    }

    EXPECT_TRUE(ArtifactCore::reloadShaderFromFile(shaderPath.string()));
    const auto scaled = blendAndRead();
    EXPECT_NEAR(scaled[0], 0.25f, 1.0e-3f);
    EXPECT_NEAR(scaled[1], 0.0f, 1.0e-3f);
    EXPECT_NEAR(scaled[2], 0.0f, 1.0e-3f);

    {
        std::ofstream file(shaderPath, std::ios::binary | std::ios::trunc);
        file << "this is not valid HLSL {{{";
        ASSERT_TRUE(file.good());
    }
    EXPECT_FALSE(ArtifactCore::reloadShaderFromFile(shaderPath.string()));
    const auto lastGood = blendAndRead();
    EXPECT_NEAR(lastGood[0], 0.25f, 1.0e-3f);

    std::filesystem::remove(shaderPath, fsError);
}

// Thick-line/gizmo file-ization: ThickLineVS/PS.hlsl and GizmoVS.hlsl
// overrides rebuild the Line/ThickLine/SolidTriangle/Gizmo3D/
// Gizmo3DTriangle PSOs, and the submitter follows via generation.
TEST_F(PostProcessPassGpuContractTest,
       ThickLineGizmoShaderHotReloadRebuildsPipelines)
{
    if (!ArtifactCore::shaderHotReloadEnabled()) {
        GTEST_SKIP() << "Set ARTIFACT_SHADER_HOT_RELOAD=1 and "
                        "ARTIFACT_SHADER_HOT_RELOAD_DIR=<dir> to run this test";
    }
    const std::string directory = ArtifactCore::shaderHotReloadDirectory();
    ASSERT_FALSE(directory.empty());
    const std::filesystem::path hotDir(directory);
    std::error_code fsError;
    std::filesystem::create_directories(hotDir, fsError);
    ASSERT_FALSE(fsError) << fsError.message();
    const std::filesystem::path thickVsPath = hotDir / "ThickLineVS.hlsl";
    const std::filesystem::path thickPsPath = hotDir / "ThickLinePS.hlsl";
    const std::filesystem::path gizmoVsPath = hotDir / "GizmoVS.hlsl";
    std::filesystem::remove(thickVsPath, fsError);
    std::filesystem::remove(thickPsPath, fsError);
    std::filesystem::remove(gizmoVsPath, fsError);

    Artifact::ShaderManager shaders(
        RefCntAutoPtr<IRenderDevice>(gpu_.device()), TEX_FORMAT_RGBA8_UNORM);
    ASSERT_TRUE(shaders.isInitialized());
    shaders.createShaders();
    shaders.createPSOs();
    Artifact::DiligentImmediateSubmitter submitter;
    submitter.createBuffers(
        RefCntAutoPtr<IRenderDevice>(gpu_.device()), TEX_FORMAT_RGBA8_UNORM);
    submitter.setPSOs(shaders);

    auto outputTexture = createTextureWithSize(
        gpu_.device(), "Thick-line hot reload output", TEX_FORMAT_RGBA8_UNORM,
        BIND_RENDER_TARGET | BIND_SHADER_RESOURCE, 64, 64, nullptr, 0);
    ASSERT_NE(outputTexture, nullptr);
    auto* rtv = outputTexture->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET);
    ASSERT_NE(rtv, nullptr);

    const auto drawLineAndReadCenter = [&]() -> std::array<float, 4> {
        const float clearColor[4] = {0.0f, 0.0f, 0.0f, 0.0f};
        gpu_.context()->ClearRenderTarget(
            rtv, clearColor, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        Artifact::RenderCommandBuffer buffer;
        buffer.setTargetRTV(rtv);
        Artifact::LinePkt line{};
        line.xform.scale = {1.0f, 1.0f};
        line.xform.screenSize = {64.0f, 64.0f};
        line.p1 = {8.0f, 32.5f};
        line.p2 = {56.0f, 32.5f};
        line.c1 = {1.0f, 1.0f, 1.0f, 1.0f};
        line.c2 = {1.0f, 1.0f, 1.0f, 1.0f};
        buffer.append(line);
        submitter.submit(buffer, gpu_.context());
        gpu_.flushAndWait();

        auto desc = outputTexture->GetDesc();
        desc.Name = "Thick-line hot reload readback";
        desc.Usage = USAGE_STAGING;
        desc.BindFlags = BIND_NONE;
        desc.CPUAccessFlags = CPU_ACCESS_READ;
        RefCntAutoPtr<ITexture> staging;
        gpu_.device()->CreateTexture(desc, nullptr, &staging);
        EXPECT_NE(staging, nullptr);
        if (!staging) {
            return {};
        }
        CopyTextureAttribs copy;
        copy.pSrcTexture = outputTexture.RawPtr();
        copy.SrcTextureTransitionMode = RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
        copy.pDstTexture = staging.RawPtr();
        copy.DstTextureTransitionMode = RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
        gpu_.context()->CopyTexture(copy);
        gpu_.flushAndWait();
        MappedTextureSubresource mapped;
        gpu_.context()->MapTextureSubresource(
            staging, 0, 0, MAP_READ, MAP_FLAG_DO_NOT_WAIT, nullptr, mapped);
        EXPECT_NE(mapped.pData, nullptr);
        if (!mapped.pData) {
            return {};
        }
        // A 1px line may land on either adjacent row depending on the
        // rasterizer's orientation convention; take the per-channel max
        // of rows 31/32 (the line is drawn at y=32.5 either way).
        const auto* bytes = reinterpret_cast<const unsigned char*>(mapped.pData);
        const auto* row31 = bytes + static_cast<std::size_t>(31) * mapped.Stride + 32 * 4;
        const auto* row32 = bytes + static_cast<std::size_t>(32) * mapped.Stride + 32 * 4;
        const std::array<float, 4> pixel{
            std::max(row31[0], row32[0]) / 255.0f, std::max(row31[1], row32[1]) / 255.0f,
            std::max(row31[2], row32[2]) / 255.0f, std::max(row31[3], row32[3]) / 255.0f};
        gpu_.context()->UnmapTextureSubresource(staging, 0, 0);
        return pixel;
    };

    const auto checkSharedLineShaders = [&]() {
        const auto line = shaders.lineShaders();
        const auto thick = shaders.thickLineShaders();
        ASSERT_NE(line.VS, nullptr);
        ASSERT_NE(line.PS, nullptr);
        EXPECT_EQ(line.VS, thick.VS);
        EXPECT_EQ(line.PS, thick.PS);
    };
    checkSharedLineShaders();
    const auto lineBefore = shaders.linePsoAndSrb().pPSO;
    const auto thickBefore = shaders.thickLinePsoAndSrb().pPSO;
    const auto triangleBefore = shaders.solidTrianglePsoAndSrb().pPSO;
    const auto gizmoBefore = shaders.gizmo3DPsoAndSrb().pPSO;
    const auto gizmoTriangleBefore = shaders.gizmo3DTrianglePsoAndSrb().pPSO;
    const auto generationBefore = shaders.pipelineGeneration();

    const auto baseline = drawLineAndReadCenter();
    EXPECT_GT(baseline[0], 0.5f);

    std::string scaledSource = Artifact::g_thickLinePS.toStdString();
    const std::string returnToken = "return input.color;";
    const auto returnPos = scaledSource.find(returnToken);
    ASSERT_NE(returnPos, std::string::npos);
    scaledSource.replace(returnPos, returnToken.size(),
                         "return input.color * 0.25;");
    {
        std::ofstream file(thickPsPath, std::ios::binary | std::ios::trunc);
        file << scaledSource;
        ASSERT_TRUE(file.good());
    }

    EXPECT_TRUE(shaders.reloadThickLineAndGizmoShadersFromDisk());
    EXPECT_GT(shaders.pipelineGeneration(), generationBefore);
    EXPECT_NE(shaders.linePsoAndSrb().pPSO, lineBefore);
    EXPECT_NE(shaders.thickLinePsoAndSrb().pPSO, thickBefore);
    checkSharedLineShaders();
    EXPECT_NE(shaders.solidTrianglePsoAndSrb().pPSO, triangleBefore);
    EXPECT_NE(shaders.gizmo3DPsoAndSrb().pPSO, gizmoBefore);
    EXPECT_NE(shaders.gizmo3DTrianglePsoAndSrb().pPSO, gizmoTriangleBefore);

    const auto scaled = drawLineAndReadCenter();
    EXPECT_LT(scaled[0], 0.5f * baseline[0]);
    EXPECT_GT(scaled[0], 0.03f);

    {
        std::ofstream file(thickPsPath, std::ios::binary | std::ios::trunc);
        file << "this is not valid HLSL {{{";
        ASSERT_TRUE(file.good());
    }
    const auto generationAfterGood = shaders.pipelineGeneration();
    const auto lineAfterGood = shaders.linePsoAndSrb().pPSO;
    EXPECT_FALSE(shaders.reloadThickLineAndGizmoShadersFromDisk());
    EXPECT_EQ(shaders.pipelineGeneration(), generationAfterGood);
    EXPECT_EQ(shaders.linePsoAndSrb().pPSO, lineAfterGood);

    const auto lastGood = drawLineAndReadCenter();
    EXPECT_LT(lastGood[0], 0.5f * baseline[0]);

    submitter.destroy();
    shaders.destroy();
    gpu_.flushAndWait();

    std::filesystem::remove(thickVsPath, fsError);
    std::filesystem::remove(thickPsPath, fsError);
    std::filesystem::remove(gizmoVsPath, fsError);
}

// Dot-line file-ization: DotLineVS/PS.hlsl overrides rebuild the
// DrawDotLine PSO, and the submitter follows via the same generation.
TEST_F(PostProcessPassGpuContractTest,
       DotLineShaderHotReloadRebuildsPipeline)
{
    if (!ArtifactCore::shaderHotReloadEnabled()) {
        GTEST_SKIP() << "Set ARTIFACT_SHADER_HOT_RELOAD=1 and "
                        "ARTIFACT_SHADER_HOT_RELOAD_DIR=<dir> to run this test";
    }
    const std::string directory = ArtifactCore::shaderHotReloadDirectory();
    ASSERT_FALSE(directory.empty());
    const std::filesystem::path hotDir(directory);
    std::error_code fsError;
    std::filesystem::create_directories(hotDir, fsError);
    ASSERT_FALSE(fsError) << fsError.message();
    const std::filesystem::path dotVsPath = hotDir / "DotLineVS.hlsl";
    const std::filesystem::path dotPsPath = hotDir / "DotLinePS.hlsl";
    std::filesystem::remove(dotVsPath, fsError);
    std::filesystem::remove(dotPsPath, fsError);

    Artifact::ShaderManager shaders(
        RefCntAutoPtr<IRenderDevice>(gpu_.device()), TEX_FORMAT_RGBA8_UNORM);
    ASSERT_TRUE(shaders.isInitialized());
    shaders.createShaders();
    shaders.createPSOs();
    Artifact::DiligentImmediateSubmitter submitter;
    submitter.createBuffers(
        RefCntAutoPtr<IRenderDevice>(gpu_.device()), TEX_FORMAT_RGBA8_UNORM);
    submitter.setPSOs(shaders);

    auto outputTexture = createTextureWithSize(
        gpu_.device(), "Dot-line hot reload output", TEX_FORMAT_RGBA8_UNORM,
        BIND_RENDER_TARGET | BIND_SHADER_RESOURCE, 64, 64, nullptr, 0);
    ASSERT_NE(outputTexture, nullptr);
    auto* rtv = outputTexture->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET);
    ASSERT_NE(rtv, nullptr);

    const auto drawDotLineAndReadSample = [&]() -> std::array<float, 4> {
        const float clearColor[4] = {0.0f, 0.0f, 0.0f, 0.0f};
        gpu_.context()->ClearRenderTarget(
            rtv, clearColor, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        Artifact::RenderCommandBuffer buffer;
        buffer.setTargetRTV(rtv);
        Artifact::DotLinePkt dotLine{};
        dotLine.xform.scale = {1.0f, 1.0f};
        dotLine.xform.screenSize = {64.0f, 64.0f};
        dotLine.verts[0] = {{8.0f, 30.0f}, {1.0f, 1.0f, 1.0f, 1.0f}, 0.0f, 0.0f};
        dotLine.verts[1] = {{56.0f, 30.0f}, {1.0f, 1.0f, 1.0f, 1.0f}, 48.0f, 0.0f};
        dotLine.verts[2] = {{8.0f, 34.0f}, {1.0f, 1.0f, 1.0f, 1.0f}, 0.0f, 0.0f};
        dotLine.verts[3] = {{56.0f, 34.0f}, {1.0f, 1.0f, 1.0f, 1.0f}, 48.0f, 0.0f};
        dotLine.thickness = 4.0f;
        dotLine.spacing = 6.0f;
        buffer.append(dotLine);
        submitter.submit(buffer, gpu_.context());
        gpu_.flushAndWait();

        auto desc = outputTexture->GetDesc();
        desc.Name = "Dot-line hot reload readback";
        desc.Usage = USAGE_STAGING;
        desc.BindFlags = BIND_NONE;
        desc.CPUAccessFlags = CPU_ACCESS_READ;
        RefCntAutoPtr<ITexture> staging;
        gpu_.device()->CreateTexture(desc, nullptr, &staging);
        EXPECT_NE(staging, nullptr);
        if (!staging) {
            return {};
        }
        CopyTextureAttribs copy;
        copy.pSrcTexture = outputTexture.RawPtr();
        copy.SrcTextureTransitionMode = RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
        copy.pDstTexture = staging.RawPtr();
        copy.DstTextureTransitionMode = RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
        gpu_.context()->CopyTexture(copy);
        gpu_.flushAndWait();
        MappedTextureSubresource mapped;
        gpu_.context()->MapTextureSubresource(
            staging, 0, 0, MAP_READ, MAP_FLAG_DO_NOT_WAIT, nullptr, mapped);
        EXPECT_NE(mapped.pData, nullptr);
        if (!mapped.pData) {
            return {};
        }
        // Sample inside the first dash (dist ~2 < thickness 4), taking the
        // max of rows 31/32 as in the thick-line test.
        const auto* bytes = reinterpret_cast<const unsigned char*>(mapped.pData);
        const auto* row31 = bytes + static_cast<std::size_t>(31) * mapped.Stride + 10 * 4;
        const auto* row32 = bytes + static_cast<std::size_t>(32) * mapped.Stride + 10 * 4;
        const std::array<float, 4> pixel{
            std::max(row31[0], row32[0]) / 255.0f, std::max(row31[1], row32[1]) / 255.0f,
            std::max(row31[2], row32[2]) / 255.0f, std::max(row31[3], row32[3]) / 255.0f};
        gpu_.context()->UnmapTextureSubresource(staging, 0, 0);
        return pixel;
    };

    const auto dotLineBefore = shaders.dotLinePsoAndSrb().pPSO;
    const auto generationBefore = shaders.pipelineGeneration();

    const auto baseline = drawDotLineAndReadSample();
    EXPECT_GT(baseline[0], 0.5f);

    std::string scaledSource = Artifact::g_dotLinePS.toStdString();
    const std::string returnToken = "return input.color;";
    const auto returnPos = scaledSource.find(returnToken);
    ASSERT_NE(returnPos, std::string::npos);
    scaledSource.replace(returnPos, returnToken.size(),
                         "return input.color * 0.25;");
    {
        std::ofstream file(dotPsPath, std::ios::binary | std::ios::trunc);
        file << scaledSource;
        ASSERT_TRUE(file.good());
    }

    EXPECT_TRUE(shaders.reloadDotLineShadersFromDisk());
    EXPECT_GT(shaders.pipelineGeneration(), generationBefore);
    EXPECT_NE(shaders.dotLinePsoAndSrb().pPSO, dotLineBefore);

    const auto scaled = drawDotLineAndReadSample();
    EXPECT_LT(scaled[0], 0.5f * baseline[0]);
    EXPECT_GT(scaled[0], 0.03f);

    {
        std::ofstream file(dotPsPath, std::ios::binary | std::ios::trunc);
        file << "this is not valid HLSL {{{";
        ASSERT_TRUE(file.good());
    }
    const auto generationAfterGood = shaders.pipelineGeneration();
    const auto dotLineAfterGood = shaders.dotLinePsoAndSrb().pPSO;
    EXPECT_FALSE(shaders.reloadDotLineShadersFromDisk());
    EXPECT_EQ(shaders.pipelineGeneration(), generationAfterGood);
    EXPECT_EQ(shaders.dotLinePsoAndSrb().pPSO, dotLineAfterGood);

    const auto lastGood = drawDotLineAndReadSample();
    EXPECT_LT(lastGood[0], 0.5f * baseline[0]);

    submitter.destroy();
    shaders.destroy();
    gpu_.flushAndWait();

    std::filesystem::remove(dotVsPath, fsError);
    std::filesystem::remove(dotPsPath, fsError);
}

// Remaining graphics families (Solid/Outline/Gradient/Checker/Grid/
// Batch/Skybox): override files rebuild all nine PSOs all-or-nothing.
TEST_F(PostProcessPassGpuContractTest,
       RemainingGraphicsShaderHotReloadRebuildsPipelines)
{
    if (!ArtifactCore::shaderHotReloadEnabled()) {
        GTEST_SKIP() << "Set ARTIFACT_SHADER_HOT_RELOAD=1 and "
                        "ARTIFACT_SHADER_HOT_RELOAD_DIR=<dir> to run this test";
    }
    const std::string directory = ArtifactCore::shaderHotReloadDirectory();
    ASSERT_FALSE(directory.empty());
    const std::filesystem::path hotDir(directory);
    std::error_code fsError;
    std::filesystem::create_directories(hotDir, fsError);
    ASSERT_FALSE(fsError) << fsError.message();
    const std::array<const char*, 14> pilotFiles{
        "SolidRectVS.hlsl", "SolidRectPS.hlsl", "SolidRectTransformVS.hlsl",
        "GradientPS.hlsl", "OutlineVS.hlsl", "OutlinePS.hlsl",
        "CheckerboardPS.hlsl", "GridPS.hlsl", "BatchSolidRectVS.hlsl",
        "BatchSolidRectPS.hlsl", "BatchSolidRectAAVS.hlsl",
        "BatchSolidRectAAPS.hlsl", "SkyboxVS.hlsl", "SkyboxPS.hlsl"};
    for (const char* file : pilotFiles) {
        std::filesystem::remove(hotDir / file, fsError);
    }
    const std::filesystem::path solidPsPath = hotDir / "BatchSolidRectAAPS.hlsl";

    Artifact::ShaderManager shaders(
        RefCntAutoPtr<IRenderDevice>(gpu_.device()), TEX_FORMAT_RGBA8_UNORM);
    ASSERT_TRUE(shaders.isInitialized());
    shaders.createShaders();
    shaders.createPSOs();
    Artifact::DiligentImmediateSubmitter submitter;
    submitter.createBuffers(
        RefCntAutoPtr<IRenderDevice>(gpu_.device()), TEX_FORMAT_RGBA8_UNORM);
    submitter.setPSOs(shaders);

    auto outputTexture = createTextureWithSize(
        gpu_.device(), "Remaining graphics output", TEX_FORMAT_RGBA8_UNORM,
        BIND_RENDER_TARGET | BIND_SHADER_RESOURCE, 64, 64, nullptr, 0);
    ASSERT_NE(outputTexture, nullptr);
    auto* rtv = outputTexture->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET);
    ASSERT_NE(rtv, nullptr);

    const auto drawSolidAndReadCenter = [&]() -> std::array<float, 4> {
        const float clearColor[4] = {0.0f, 0.0f, 0.0f, 0.0f};
        gpu_.context()->ClearRenderTarget(
            rtv, clearColor, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        Artifact::RenderCommandBuffer buffer;
        buffer.setTargetRTV(rtv);
        Artifact::SolidRectPkt rect{};
        rect.xform.offset = {8.0f, 8.0f};
        rect.xform.scale = {48.0f, 48.0f};
        rect.xform.screenSize = {64.0f, 64.0f};
        rect.color = {1.0f, 1.0f, 1.0f, 1.0f};
        buffer.append(rect);
        submitter.submit(buffer, gpu_.context());
        gpu_.flushAndWait();

        auto desc = outputTexture->GetDesc();
        desc.Name = "Remaining graphics readback";
        desc.Usage = USAGE_STAGING;
        desc.BindFlags = BIND_NONE;
        desc.CPUAccessFlags = CPU_ACCESS_READ;
        RefCntAutoPtr<ITexture> staging;
        gpu_.device()->CreateTexture(desc, nullptr, &staging);
        EXPECT_NE(staging, nullptr);
        if (!staging) {
            return {};
        }
        CopyTextureAttribs copy;
        copy.pSrcTexture = outputTexture.RawPtr();
        copy.SrcTextureTransitionMode = RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
        copy.pDstTexture = staging.RawPtr();
        copy.DstTextureTransitionMode = RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
        gpu_.context()->CopyTexture(copy);
        gpu_.flushAndWait();
        MappedTextureSubresource mapped;
        gpu_.context()->MapTextureSubresource(
            staging, 0, 0, MAP_READ, MAP_FLAG_DO_NOT_WAIT, nullptr, mapped);
        EXPECT_NE(mapped.pData, nullptr);
        if (!mapped.pData) {
            return {};
        }
        const auto* center = reinterpret_cast<const unsigned char*>(mapped.pData) +
                             static_cast<std::size_t>(32) * mapped.Stride + 32 * 4;
        const std::array<float, 4> pixel{
            center[0] / 255.0f, center[1] / 255.0f,
            center[2] / 255.0f, center[3] / 255.0f};
        gpu_.context()->UnmapTextureSubresource(staging, 0, 0);
        return pixel;
    };

    const auto solidBefore = shaders.solidRectPsoAndSrb().pPSO;
    const auto solidTransformBefore = shaders.solidRectTransformPsoAndSrb().pPSO;
    const auto gradientBefore = shaders.gradientRectPsoAndSrb().pPSO;
    const auto outlineBefore = shaders.outlinePsoAndSrb().pPSO;
    ASSERT_NE(outlineBefore, nullptr);
    EXPECT_EQ(shaders.outlinePsoAndSrb().pPSO, outlineBefore);
    EXPECT_EQ(shaders.spriteSampler().RawPtr(), shaders.glyphAtlasSampler().RawPtr());
    const auto checkerBefore = shaders.checkerboardPsoAndSrb().pPSO;
    const auto gridBefore = shaders.gridPsoAndSrb().pPSO;
    const auto batchBefore = shaders.batchSolidRectPsoAndSrb().pPSO;
    const auto batchAaBefore = shaders.batchSolidRectAAPsoAndSrb().pPSO;
    const auto skyboxBefore = shaders.skyboxPsoAndSrb().pPSO;
    const auto generationBefore = shaders.pipelineGeneration();

    const auto baseline = drawSolidAndReadCenter();
    EXPECT_GT(baseline[0], 0.9f);

    // SolidRectPkt draws take the batched AA path by default
    // (Render/SolidRectBatch), so the pixel-driving variant targets the
    // BatchSolidRectAA PS. Interface mirrors the embedded AA shader.
    const std::string scaledSource = R"(
struct PSInput {
    float4 pos   : SV_POSITION;
    float4 color : COLOR0;
    float2 uv    : TEXCOORD0;
};
float4 main(PSInput input) : SV_TARGET
{
    return input.color * float4(0.25f, 0.25f, 0.25f, 1.0f);
}
)";
    {
        std::ofstream file(solidPsPath, std::ios::binary | std::ios::trunc);
        file << scaledSource;
        ASSERT_TRUE(file.good());
    }

    EXPECT_TRUE(shaders.reloadRemainingGraphicsShadersFromDisk());
    EXPECT_GT(shaders.pipelineGeneration(), generationBefore);
    EXPECT_NE(shaders.solidRectPsoAndSrb().pPSO, solidBefore);
    EXPECT_NE(shaders.solidRectTransformPsoAndSrb().pPSO, solidTransformBefore);
    EXPECT_NE(shaders.gradientRectPsoAndSrb().pPSO, gradientBefore);
    EXPECT_NE(shaders.outlinePsoAndSrb().pPSO, outlineBefore);
    EXPECT_NE(shaders.checkerboardPsoAndSrb().pPSO, checkerBefore);
    EXPECT_NE(shaders.gridPsoAndSrb().pPSO, gridBefore);
    EXPECT_NE(shaders.batchSolidRectPsoAndSrb().pPSO, batchBefore);
    EXPECT_NE(shaders.batchSolidRectAAPsoAndSrb().pPSO, batchAaBefore);
    // createSkyboxPSO currently has no caller, so the skybox PSO may not
    // exist yet; only assert the swap when it was created.
    if (skyboxBefore != nullptr) {
        EXPECT_NE(shaders.skyboxPsoAndSrb().pPSO, skyboxBefore);
    }

    const auto scaled = drawSolidAndReadCenter();
    EXPECT_NEAR(scaled[0], 0.25f, 0.03f);
    EXPECT_NEAR(scaled[1], 0.25f, 0.03f);
    EXPECT_NEAR(scaled[2], 0.25f, 0.03f);

    {
        std::ofstream file(solidPsPath, std::ios::binary | std::ios::trunc);
        file << "this is not valid HLSL {{{";
        ASSERT_TRUE(file.good());
    }
    const auto generationAfterGood = shaders.pipelineGeneration();
    const auto solidAfterGood = shaders.solidRectPsoAndSrb().pPSO;
    EXPECT_FALSE(shaders.reloadRemainingGraphicsShadersFromDisk());
    EXPECT_EQ(shaders.pipelineGeneration(), generationAfterGood);
    EXPECT_EQ(shaders.solidRectPsoAndSrb().pPSO, solidAfterGood);

    const auto lastGood = drawSolidAndReadCenter();
    EXPECT_NEAR(lastGood[0], 0.25f, 0.03f);

    submitter.destroy();
    shaders.destroy();
    gpu_.flushAndWait();

    for (const char* file : pilotFiles) {
        std::filesystem::remove(hotDir / file, fsError);
    }
}

// External (app-layer) actions on the command channel: a registered
// handler (e.g. OFX rescan in the app) receives unknown actions first;
// clearing the handler restores the unknown-action error.
TEST_F(PostProcessPassGpuContractTest, ShaderHotReloadCommandExternalActionDispatch)
{
    if (!ArtifactCore::shaderHotReloadEnabled()) {
        GTEST_SKIP() << "Set ARTIFACT_SHADER_HOT_RELOAD=1 and "
                        "ARTIFACT_SHADER_HOT_RELOAD_DIR=<dir> to run this test";
    }
    const std::string directory = ArtifactCore::shaderHotReloadDirectory();
    ASSERT_FALSE(directory.empty());
    const std::filesystem::path commandsDir =
        std::filesystem::path(directory) / "commands";
    std::error_code fsError;
    std::filesystem::create_directories(commandsDir, fsError);
    ASSERT_FALSE(fsError) << fsError.message();

    auto calls = std::make_shared<int>(0);
    ArtifactCore::setShaderHotReloadActionHandler(
        [calls](const std::string& action) -> ArtifactCore::ShaderHotReloadActionResult {
            if (action == "rescanOfxPlugins") {
                ++*calls;
                return {true, true, "rescanned (test)"};
            }
            return {};
        });

    const auto runCommand = [&](const std::string& id, const std::string& json) -> QJsonObject {
        const std::filesystem::path requestPath = commandsDir / ("req-" + id + ".json");
        const std::filesystem::path resultPath = commandsDir / ("res-" + id + ".json");
        std::error_code ignored;
        std::filesystem::remove(resultPath, ignored);
        {
            std::ofstream file(requestPath, std::ios::binary | std::ios::trunc);
            file << json;
            EXPECT_TRUE(file.good());
        }
        EXPECT_TRUE(ArtifactCore::processShaderHotReloadCommands(commandsDir.string()));
        EXPECT_FALSE(std::filesystem::exists(requestPath)) << "request must be consumed";
        std::ifstream resultFile(resultPath);
        EXPECT_TRUE(resultFile.good()) << "missing result for " << id;
        if (!resultFile.good()) {
            return QJsonObject{};
        }
        const std::string text{std::istreambuf_iterator<char>(resultFile),
                               std::istreambuf_iterator<char>()};
        const QJsonDocument doc = QJsonDocument::fromJson(QByteArray(text.data(), static_cast<qsizetype>(text.size())));
        EXPECT_FALSE(doc.isNull());
        return doc.object();
    };

    const QJsonObject handled = runCommand("x1", R"({"id":"x1","action":"rescanOfxPlugins"})");
    EXPECT_TRUE(handled.value(QStringLiteral("ok")).toBool());
    EXPECT_EQ(*calls, 1);
    EXPECT_TRUE(handled.value(QStringLiteral("message")).toString().contains(QStringLiteral("rescanned")));

    const QJsonObject unknown = runCommand("x2", R"({"id":"x2","action":"unknownThing"})");
    EXPECT_FALSE(unknown.value(QStringLiteral("ok")).toBool());
    EXPECT_EQ(*calls, 1);

    ArtifactCore::setShaderHotReloadActionHandler({});

    const QJsonObject cleared = runCommand("x3", R"({"id":"x3","action":"rescanOfxPlugins"})");
    EXPECT_FALSE(cleared.value(QStringLiteral("ok")).toBool());
    EXPECT_EQ(*calls, 1);

    for (const char* file : {"res-x1.json", "res-x2.json", "res-x3.json"}) {
        std::filesystem::remove(commandsDir / file, fsError);
    }
}
