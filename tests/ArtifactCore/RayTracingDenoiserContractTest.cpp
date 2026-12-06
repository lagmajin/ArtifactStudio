#include <gtest/gtest.h>

#include <cstdint>

import Graphics.RayTracingManager;

namespace {

using ArtifactCore::RTDenoiserFrameInputs;
using ArtifactCore::RTDenoiserResult;
using ArtifactCore::RTDenoiserSettings;
using ArtifactCore::createRayTracingDenoiser;

template <typename T>
T fakePtr()
{
    return reinterpret_cast<T>(static_cast<std::uintptr_t>(0x1000));
}

} // namespace

TEST(RayTracingDenoiserContractTest, FactoryCreatesUnavailableFallback)
{
    auto denoiser = createRayTracingDenoiser();
    ASSERT_NE(denoiser, nullptr);
    EXPECT_FALSE(denoiser->isAvailable());
}

TEST(RayTracingDenoiserContractTest, NullInputsAreInvalid)
{
    auto denoiser = createRayTracingDenoiser();
    ASSERT_NE(denoiser, nullptr);

    const RTDenoiserFrameInputs inputs;
    EXPECT_EQ(denoiser->denoise(nullptr, inputs, RTDenoiserSettings{}),
              RTDenoiserResult::InvalidInputs);
}

TEST(RayTracingDenoiserContractTest, ValidPointersFallBackToRawOutput)
{
    auto denoiser = createRayTracingDenoiser();
    ASSERT_NE(denoiser, nullptr);

    RTDenoiserFrameInputs inputs;
    inputs.radiance = fakePtr<decltype(inputs.radiance)>();
    inputs.denoisedOut = fakePtr<decltype(inputs.denoisedOut)>();
    inputs.width = 640;
    inputs.height = 360;

    EXPECT_EQ(denoiser->denoise(nullptr, inputs, RTDenoiserSettings{}),
              RTDenoiserResult::FallbackRawOutput);
}

TEST(RayTracingDenoiserContractTest, ZeroSizeIsInvalidEvenWithTextures)
{
    auto denoiser = createRayTracingDenoiser();
    ASSERT_NE(denoiser, nullptr);

    RTDenoiserFrameInputs inputs;
    inputs.radiance = fakePtr<decltype(inputs.radiance)>();
    inputs.denoisedOut = fakePtr<decltype(inputs.denoisedOut)>();
    inputs.width = 0;
    inputs.height = 360;

    EXPECT_EQ(denoiser->denoise(nullptr, inputs, RTDenoiserSettings{}),
              RTDenoiserResult::InvalidInputs);
}

TEST(RayTracingDenoiserContractTest, LifecycleCallsAreSafeWithoutDevice)
{
    auto denoiser = createRayTracingDenoiser();
    ASSERT_NE(denoiser, nullptr);

    EXPECT_TRUE(denoiser->initialize(nullptr));
    denoiser->resetHistory();
    denoiser->destroy();
    EXPECT_FALSE(denoiser->isAvailable());
}
