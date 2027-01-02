#include <gtest/gtest.h>

#include <array>

extern "C" void artifact_d_tritone_argb32(
    unsigned int* pixels, int count, const float* settings, int preserveLuma);

TEST(DTritoneKernelTest, ZeroMixPreservesPixels)
{
    std::array<unsigned int, 3> pixels{0x00000000u, 0x017F80FFu, 0x80FF0000u};
    const auto original = pixels;
    const float settings[16]{0, 0, 0, 0.5f, 0.5f, 0.5f, 1, 1, 1,
                           0.5f, 0.5f, 1, 1, 1, 1, 0};
    artifact_d_tritone_argb32(pixels.data(), static_cast<int>(pixels.size()), settings, 0);
    EXPECT_EQ(pixels, original);
}

TEST(DTritoneKernelTest, ShadowColorPreservesAlphaAndNeighbors)
{
    std::array<unsigned int, 3> pixels{0x12345678u, 0x80000000u, 0xABCDEF01u};
    const float settings[16]{1, 0, 0, 0, 0, 0, 0, 0, 0,
                           0.5f, 0.5f, 1, 1, 1, 1, 1};
    artifact_d_tritone_argb32(pixels.data() + 1, 1, settings, 0);
    EXPECT_EQ(pixels[0], 0x12345678u);
    EXPECT_EQ(pixels[1], 0x80FF0000u);
    EXPECT_EQ(pixels[2], 0xABCDEF01u);
}
