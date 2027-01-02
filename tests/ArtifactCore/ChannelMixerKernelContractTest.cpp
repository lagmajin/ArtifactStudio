#include <gtest/gtest.h>

#include <array>
#include <cstdint>

extern "C" void artifact_d_channel_mixer_argb32(
    unsigned int* pixels, int count, const float* matrix, float strength,
    int monochrome, int preserveLuma);

TEST(DChannelMixerKernelTest, ZeroStrengthPreservesPackedPixels)
{
    std::array<unsigned int, 4> pixels{0x00000000u, 0x017F80FFu, 0x80FF0000u, 0xFFFFFFFFu};
    const auto original = pixels;
    const float matrix[9]{0, 1, 0, 0, 0, 1, 1, 0, 0};
    artifact_d_channel_mixer_argb32(pixels.data(), static_cast<int>(pixels.size()), matrix, 0, 0, 1);
    EXPECT_EQ(pixels, original);
}

TEST(DChannelMixerKernelTest, RowSegmentsPreserveAlphaAndNeighbors)
{
    std::array<unsigned int, 4> pixels{0x12345678u, 0x80FF0000u, 0x0100FF00u, 0xABCDEF01u};
    const float matrix[9]{0, 1, 0, 0, 0, 1, 1, 0, 0};
    artifact_d_channel_mixer_argb32(pixels.data() + 1, 2, matrix, 1, 0, 0);
    EXPECT_EQ(pixels[0], 0x12345678u);
    EXPECT_EQ(pixels[1], 0x800000FFu);
    EXPECT_EQ(pixels[2], 0x01FF0000u);
    EXPECT_EQ(pixels[3], 0xABCDEF01u);
}
