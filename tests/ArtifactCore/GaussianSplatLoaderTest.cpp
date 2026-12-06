#include <gtest/gtest.h>

#include <cmath>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <limits>
#include <string>
#include <vector>

import Graphics.GaussianSplat;
import Utils.String.UniString;

namespace {

using ArtifactCore::GaussianSplatCloud;
using ArtifactCore::loadGaussianSplatPly;
using ArtifactCore::UniString;

std::filesystem::path tempPlyPath(const char* name)
{
    return std::filesystem::temp_directory_path() / name;
}

void writeBinaryFloats(std::ofstream& out, const std::vector<float>& values)
{
    for (const float value : values) {
        char buffer[sizeof(float)];
        std::memcpy(buffer, &value, sizeof(value));
        out.write(buffer, sizeof(buffer));
    }
}

std::string splatHeader(const char* format, int vertexCount, bool includeOpacity)
{
    std::string header = "ply\n";
    header += "format ";
    header += format;
    header += " 1.0\n";
    header += "element vertex " + std::to_string(vertexCount) + "\n";
    header += "property float x\n";
    header += "property float y\n";
    header += "property float z\n";
    header += "property float f_dc_0\n";
    header += "property float f_dc_1\n";
    header += "property float f_dc_2\n";
    if (includeOpacity) {
        header += "property float opacity\n";
    }
    header += "property float scale_0\n";
    header += "property float scale_1\n";
    header += "property float scale_2\n";
    header += "property float rot_0\n";
    header += "property float rot_1\n";
    header += "property float rot_2\n";
    header += "property float rot_3\n";
    header += "end_header\n";
    return header;
}

bool writeBinaryPly(const std::filesystem::path& path,
                    const std::vector<float>& rows,
                    bool includeOpacity = true)
{
    std::ofstream out(path, std::ios::binary);
    if (!out) {
        return false;
    }
    const int vertexCount = includeOpacity
        ? static_cast<int>(rows.size() / 14)
        : static_cast<int>(rows.size() / 13);
    out << splatHeader("binary_little_endian", vertexCount, includeOpacity);
    writeBinaryFloats(out, rows);
    return static_cast<bool>(out);
}

} // namespace

TEST(GaussianSplatLoaderTest, BinaryLittleEndianDecodesKnownValues)
{
    const std::filesystem::path path = tempPlyPath("gaussian_splat_binary.ply");
    const std::vector<float> rows = {
        // vertex 0: identity-ish splat
        1.0f, 2.0f, 3.0f, 0.0f, 0.0f, 0.0f, 0.0f,
        0.0f, 0.0f, 0.0f, 2.0f, 0.0f, 0.0f, 0.0f,
        // vertex 1: scaled / rotated splat
        -1.0f, 0.5f, 4.0f, 1.0f, 0.0f, -1.0f, 30.0f,
        0.6931471805599453f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 2.0f,
    };
    ASSERT_TRUE(writeBinaryPly(path, rows));

    GaussianSplatCloud cloud;
    UniString error;
    ASSERT_TRUE(loadGaussianSplatPly(UniString(path.string()), cloud, error))
        << std::string(error);
    ASSERT_EQ(cloud.splats.size(), 2u);

    const auto& first = cloud.splats[0];
    EXPECT_FLOAT_EQ(first.position[0], 1.0f);
    EXPECT_FLOAT_EQ(first.position[1], 2.0f);
    EXPECT_FLOAT_EQ(first.position[2], 3.0f);
    EXPECT_NEAR(first.color[0], 0.5f, 1e-6f);
    EXPECT_NEAR(first.color[1], 0.5f, 1e-6f);
    EXPECT_NEAR(first.color[2], 0.5f, 1e-6f);
    EXPECT_NEAR(first.opacity, 0.5f, 1e-6f);
    EXPECT_NEAR(first.scale[0], 1.0f, 1e-6f);
    EXPECT_NEAR(first.rotation[3], 1.0f, 1e-6f);
    EXPECT_NEAR(first.rotation[0], 0.0f, 1e-6f);

    const auto& second = cloud.splats[1];
    EXPECT_NEAR(second.color[0], 0.78209479f, 1e-6f);
    EXPECT_NEAR(second.color[2], 0.21790521f, 1e-6f);
    EXPECT_NEAR(second.opacity, 1.0f, 1e-6f);
    EXPECT_NEAR(second.scale[0], 2.0f, 1e-5f);
    EXPECT_NEAR(second.rotation[2], 1.0f, 1e-6f);
    EXPECT_NEAR(second.rotation[3], 0.0f, 1e-6f);

    std::filesystem::remove(path);
}

TEST(GaussianSplatLoaderTest, AsciiDecodesKnownValues)
{
    const std::filesystem::path path = tempPlyPath("gaussian_splat_ascii.ply");
    {
        std::ofstream out(path);
        ASSERT_TRUE(out);
        out << splatHeader("ascii", 1, true);
        out << "1 2 3 0 0 0 0 0 0 0 1 0 0 0\n";
    }

    GaussianSplatCloud cloud;
    UniString error;
    ASSERT_TRUE(loadGaussianSplatPly(UniString(path.string()), cloud, error))
        << std::string(error);
    ASSERT_EQ(cloud.splats.size(), 1u);
    EXPECT_FLOAT_EQ(cloud.splats[0].position[1], 2.0f);
    EXPECT_NEAR(cloud.splats[0].rotation[3], 1.0f, 1e-6f);

    std::filesystem::remove(path);
}

TEST(GaussianSplatLoaderTest, MissingRequiredPropertyFails)
{
    const std::filesystem::path path = tempPlyPath("gaussian_splat_missing.ply");
    const std::vector<float> rows = {
        1.0f, 2.0f, 3.0f, 0.0f, 0.0f, 0.0f,
        0.0f, 0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 0.0f,
    };
    ASSERT_TRUE(writeBinaryPly(path, rows, false));

    GaussianSplatCloud cloud;
    UniString error;
    EXPECT_FALSE(loadGaussianSplatPly(UniString(path.string()), cloud, error));
    EXPECT_FALSE(std::string(error).empty());
    EXPECT_TRUE(cloud.splats.empty());

    std::filesystem::remove(path);
}

TEST(GaussianSplatLoaderTest, UnsupportedFormatFails)
{
    const std::filesystem::path path = tempPlyPath("gaussian_splat_be.ply");
    {
        std::ofstream out(path, std::ios::binary);
        ASSERT_TRUE(out);
        out << splatHeader("binary_big_endian", 0, true);
    }

    GaussianSplatCloud cloud;
    UniString error;
    EXPECT_FALSE(loadGaussianSplatPly(UniString(path.string()), cloud, error));
    EXPECT_FALSE(std::string(error).empty());

    std::filesystem::remove(path);
}

TEST(GaussianSplatLoaderTest, TruncatedBinaryFails)
{
    const std::filesystem::path path = tempPlyPath("gaussian_splat_truncated.ply");
    {
        std::ofstream out(path, std::ios::binary);
        ASSERT_TRUE(out);
        out << splatHeader("binary_little_endian", 2, true);
        writeBinaryFloats(out, {1.0f, 2.0f, 3.0f});
    }

    GaussianSplatCloud cloud;
    UniString error;
    EXPECT_FALSE(loadGaussianSplatPly(UniString(path.string()), cloud, error));
    EXPECT_TRUE(cloud.splats.empty());

    std::filesystem::remove(path);
}

TEST(GaussianSplatLoaderTest, NonFiniteSplatIsSkipped)
{
    const std::filesystem::path path = tempPlyPath("gaussian_splat_nan.ply");
    const float nan = std::numeric_limits<float>::quiet_NaN();
    const std::vector<float> rows = {
        nan, 2.0f, 3.0f, 0.0f, 0.0f, 0.0f, 0.0f,
        0.0f, 0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 0.0f,
        4.0f, 5.0f, 6.0f, 0.0f, 0.0f, 0.0f, 0.0f,
        0.0f, 0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 0.0f,
    };
    ASSERT_TRUE(writeBinaryPly(path, rows));

    GaussianSplatCloud cloud;
    UniString error;
    ASSERT_TRUE(loadGaussianSplatPly(UniString(path.string()), cloud, error))
        << std::string(error);
    ASSERT_EQ(cloud.splats.size(), 1u);
    EXPECT_FLOAT_EQ(cloud.splats[0].position[0], 4.0f);

    std::filesystem::remove(path);
}

TEST(GaussianSplatLoaderTest, MissingFileFails)
{
    GaussianSplatCloud cloud;
    UniString error;
    EXPECT_FALSE(loadGaussianSplatPly(
        UniString("/nonexistent/gaussian_splat_missing_file.ply"), cloud, error));
    EXPECT_FALSE(std::string(error).empty());
}
