#include <gtest/gtest.h>
#include <DiligentCore/Graphics/GraphicsEngine/interface/DeviceContext.h>
#include <DiligentCore/Graphics/GraphicsEngine/interface/RenderDevice.h>
#include <DiligentCore/Common/interface/RefCntAutoPtr.hpp>
import Image.ImageF32x4RGBAWithCache;
import Image.ImageF32x4_RGBA;

TEST(CacheStudy, CpuCopyAndSwap) {
    float pixels[24]{};
    ArtifactCore::ImageF32x4_RGBA image;
    image.setFromBGRA32F(pixels, 3, 2);
    ArtifactCore::ImageF32x4RGBAWithCache cache(image);
    auto copy = cache.DeepCopy();
    EXPECT_EQ(copy.width(), 3);
    EXPECT_EQ(copy.height(), 2);
    EXPECT_FALSE(copy.IsGpuTextureValid());
    ArtifactCore::ImageF32x4RGBAWithCache empty;
    copy.swap(empty);
    EXPECT_EQ(empty.width(), 3);
    EXPECT_EQ(empty.height(), 2);
}
int main(int argc, char** argv) {
    testing::InitGoogleTest(&argc, argv);
    return RUN_ALL_TESTS();
}
