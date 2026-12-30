#include <gtest/gtest.h>

#include <cmath>
#include <cstdint>

// C ABI implemented in DSlabFrameAbi.d and compiled with LDC (betterC).
// D `long` is 64-bit on this target, so it maps to int64_t; D `int` maps
// to int32_t.
extern "C" {

int64_t frameScale(double fps, int64_t fallback);
int64_t frameAdd(int64_t a, int64_t b);
int64_t frameSub(int64_t a, int64_t b);
int64_t frameMul(int64_t a, int64_t b);
int64_t frameDiv(int64_t a, int64_t b);
int32_t frameContains(int64_t a, int64_t b, int64_t n);
int32_t frameOverlap(int64_t a, int64_t b, int64_t c, int64_t d);
double frameSeconds(int64_t n, double fps);
int64_t frameFromSeconds(double t, double fps);

}  // extern "C"

namespace {

TEST(DSlabFrameAbiTest, IntegerArithmeticMatchesCpp)
{
    for (int64_t a = -40; a <= 40; ++a) {
        for (int64_t b = -40; b <= 40; ++b) {
            EXPECT_EQ(frameAdd(a, b), a + b);
            EXPECT_EQ(frameSub(a, b), a - b);
            EXPECT_EQ(frameMul(a, b), a * b);
        }
    }
    EXPECT_EQ(frameDiv(7, 2), 3);
    EXPECT_EQ(frameDiv(-7, 2), -3);
    EXPECT_EQ(frameDiv(7, -2), -3);
}

TEST(DSlabFrameAbiTest, RangePredicates)
{
    EXPECT_EQ(frameContains(0, 10, 5), 1);
    EXPECT_EQ(frameContains(0, 10, 0), 1);
    EXPECT_EQ(frameContains(0, 10, 10), 1);
    EXPECT_EQ(frameContains(0, 10, 11), 0);
    EXPECT_EQ(frameContains(0, 10, -1), 0);

    EXPECT_EQ(frameOverlap(0, 10, 5, 15), 1);
    EXPECT_EQ(frameOverlap(0, 10, 10, 20), 1);
    EXPECT_EQ(frameOverlap(0, 4, 5, 9), 0);
    EXPECT_EQ(frameOverlap(10, 20, 0, 4), 0);
}

TEST(DSlabFrameAbiTest, ScaleHandlesValidInvalidAndFallback)
{
    EXPECT_EQ(frameScale(24.0, 1), 24);
    EXPECT_EQ(frameScale(29.97, 1), std::llround(29.97));
    EXPECT_EQ(frameScale(60.0, 1), 60);

    EXPECT_EQ(frameScale(0.0, 7), 7);
    EXPECT_EQ(frameScale(-5.0, 7), 7);
    EXPECT_EQ(frameScale(std::nan(""), 3), 3);

    // A valid rate ignores the fallback value entirely.
    EXPECT_EQ(frameScale(24.0, 0), 24);
}

TEST(DSlabFrameAbiTest, SecondsAndFramesRoundTripOnIntegerRates)
{
    const double rates[] = {24.0, 25.0, 30.0, 60.0};
    for (double fps : rates) {
        for (int64_t n = -100; n <= 100; ++n) {
            const double seconds = frameSeconds(n, fps);
            EXPECT_DOUBLE_EQ(seconds, static_cast<double>(n) / fps);
            EXPECT_EQ(frameFromSeconds(seconds, fps), n);
        }
    }
}

}  // namespace
