#include <gtest/gtest.h>
#include <QString>
#include <string>
#include <cmath>
import Utils.String.UniString;
import Utils.Id;
import FloatRGBA;
import Image.ImageF32x4_RGBA;
import Math.Vec;

using namespace ArtifactCore;

TEST(FoundationStudy, Utf16Order) {
    const QString values[] = {QString(), QStringLiteral(""), QStringLiteral("a"),
        QStringLiteral("A"), QStringLiteral("a\0b"), QStringLiteral("a\0c"),
        QStringLiteral("日本語"), QStringLiteral("\U0001F603"), QStringLiteral("\uE000"),
        QStringLiteral("e\u0301"), QStringLiteral("\u00E9")};
    for (const auto& a : values) for (const auto& b : values) {
        const UniString x(a), y(b);
        EXPECT_EQ(x.length(), a.size());
        EXPECT_EQ(x.toQString(), a);
        EXPECT_EQ(x == y, a == b);
        EXPECT_EQ(x != y, a != b);
        EXPECT_EQ(x < y, a < b);
        EXPECT_EQ(x <= y, a <= b);
        EXPECT_EQ(x > y, a > b);
        EXPECT_EQ(x >= y, a >= b);
    }
}

TEST(FoundationStudy, UuidOrder) {
    const Id a(QStringLiteral("00000000-0000-0000-0000-0000000000ff"));
    const Id b(QStringLiteral("00000000-0000-0000-0000-000000000100"));
    EXPECT_FALSE(a.isNil());
    EXPECT_TRUE(Id::Nil() < a);
    EXPECT_TRUE(a < b);
    EXPECT_FALSE(b < a);
    EXPECT_EQ(Id(a.toQString()), a);
}

TEST(FoundationStudy, BgraPixels) {
    float source[24] = {};
    ImageF32x4_RGBA image;
    image.setFromBGRA32F(source, 3, 2);
    ASSERT_EQ(image.width(),3);
    ASSERT_EQ(image.height(),2);
    for (int i = 0; i < 6; ++i) {
        const FloatRGBA c(-0.5f*i, 0.25f*i, 2.f+i, i/8.f);
        image.setPixel(i%3,i/3,c);
        const auto p = image.getPixel(i%3,i/3);
        EXPECT_EQ(p.r(), c.r());
        EXPECT_EQ(p.g(), c.g());
        EXPECT_EQ(p.b(), c.b());
        EXPECT_EQ(p.a(), c.a());
        const auto data = image.rgba32fData();
        ASSERT_NE(data,nullptr);
        EXPECT_EQ(data[i*4], c.b());
        EXPECT_EQ(data[i*4+2], c.r());
        EXPECT_EQ(data[i*4+3], c.a());
    }
    image.setPixel(-1,0,FloatRGBA(1,1,1));
    EXPECT_EQ(image.getPixel(3,0).a(),0.f);
    EXPECT_EQ(image.getPixel(-1,0).a(),0.f);
}

TEST(FoundationStudy, Normalization) {
    for (int i = -128; i <= 128; ++i) {
        const vec3 v(float(i), 0.25f, -0.125f*i);
        const auto u = safeNormalize(v);
        const auto len = std::sqrt(v.x*v.x+v.y*v.y+v.z*v.z);
        EXPECT_FLOAT_EQ(u.x,v.x/len);
        EXPECT_FLOAT_EQ(u.y,v.y/len);
        EXPECT_FLOAT_EQ(u.z,v.z/len);
    }
}

int main(int argc,char** argv) {
    testing::InitGoogleTest(&argc,argv);
    return RUN_ALL_TESTS();
}
