#include <gtest/gtest.h>

#include <QImage>
#include <QMatrix4x4>
#include <QString>
#include <filesystem>
#include <fstream>
#include <string>

import Artifact.Layer.Factory;
import Artifact.Layer.InitParams;
import Artifact.Layers.GaussianSplat;
import Memory.SharedPtr;

namespace {

std::filesystem::path writeAsciiSplatPly()
{
    const std::filesystem::path path =
        std::filesystem::temp_directory_path() / "gaussian_splat_layer.ply";
    std::ofstream out(path);
    out << "ply\n"
           "format ascii 1.0\n"
           "element vertex 2\n"
           "property float x\n"
           "property float y\n"
           "property float z\n"
           "property float f_dc_0\n"
           "property float f_dc_1\n"
           "property float f_dc_2\n"
           "property float opacity\n"
           "property float scale_0\n"
           "property float scale_1\n"
           "property float scale_2\n"
           "property float rot_0\n"
           "property float rot_1\n"
           "property float rot_2\n"
           "property float rot_3\n"
           "end_header\n"
           "0 0 0 0 0 0 0 0 0 0 1 0 0 0\n"
           "10 20 5 0 0 0 0 0 0 0 1 0 0 0\n";
    return path;
}

} // namespace

TEST(GaussianSplatLayerTest, FactoryCreatesLoadedLayer)
{
    const std::filesystem::path path = writeAsciiSplatPly();

    ArtifactGaussianSplatLayerInitParams params(QStringLiteral("Splats"));
    params.setSourcePath(QString::fromStdString(path.string()));

    ArtifactLayerFactory factory;
    const auto result = factory.createLayer(params);
    ASSERT_TRUE(result.success);
    ASSERT_TRUE(result.layer);
    auto* splatLayer = dynamic_cast<ArtifactGaussianSplatLayer*>(result.layer.get());
    ASSERT_NE(splatLayer, nullptr);
    EXPECT_EQ(splatLayer->splatCount(), 2);
    EXPECT_EQ(splatLayer->sourceSize().width, 10);
    EXPECT_EQ(splatLayer->sourceSize().height, 20);

    std::filesystem::remove(path);
}

TEST(GaussianSplatLayerTest, JsonRoundTripPreservesSource)
{
    const std::filesystem::path path = writeAsciiSplatPly();

    auto layer = ArtifactCore::makeShared<ArtifactGaussianSplatLayer>();
    ASSERT_TRUE(layer);
    layer->setSourcePath(QString::fromStdString(path.string()));
    layer->setPointScale(2.5f);
    ASSERT_EQ(layer->splatCount(), 2);

    const auto json = layer->toJson();
    auto restored = ArtifactCore::makeShared<ArtifactGaussianSplatLayer>();
    ASSERT_TRUE(restored);
    restored->fromJsonProperties(json);

    EXPECT_EQ(restored->splatCount(), 2);
    EXPECT_EQ(restored->sourcePath(), layer->sourcePath());
    EXPECT_FLOAT_EQ(restored->pointScale(), 2.5f);

    std::filesystem::remove(path);
}

TEST(GaussianSplatLayerTest, RasterizedImageHasSourceSize)
{
    const std::filesystem::path path = writeAsciiSplatPly();

    auto layer = ArtifactCore::makeShared<ArtifactGaussianSplatLayer>();
    ASSERT_TRUE(layer);
    layer->setSourcePath(QString::fromStdString(path.string()));

    const QImage image = layer->toQImage();
    ASSERT_FALSE(image.isNull());
    EXPECT_EQ(image.width(), 10);
    EXPECT_EQ(image.height(), 20);

    std::filesystem::remove(path);
}

TEST(GaussianSplatLayerTest, BillboardsSortedFarFirstWithWorldTranslation)
{
    const std::filesystem::path path =
        std::filesystem::temp_directory_path() / "gaussian_splat_billboards.ply";
    {
        std::ofstream out(path);
        ASSERT_TRUE(out);
        out << "ply\n"
               "format ascii 1.0\n"
               "element vertex 2\n"
               "property float x\n"
               "property float y\n"
               "property float z\n"
               "property float f_dc_0\n"
               "property float f_dc_1\n"
               "property float f_dc_2\n"
               "property float opacity\n"
               "property float scale_0\n"
               "property float scale_1\n"
               "property float scale_2\n"
               "property float rot_0\n"
               "property float rot_1\n"
               "property float rot_2\n"
               "property float rot_3\n"
               "end_header\n"
               "2 3 -10 1 0 0 0 0 0 0 1 0 0 0\n"
               "4 5 -5 0 0 0 0 0 0 0 1 0 0 0\n";
    }

    auto layer = ArtifactCore::makeShared<ArtifactGaussianSplatLayer>();
    ASSERT_TRUE(layer);
    layer->setSourcePath(QString::fromStdString(path.string()));
    ASSERT_EQ(layer->splatCount(), 2);

    const auto instances = layer->buildBillboardInstances(QMatrix4x4());
    ASSERT_EQ(instances.size(), 2u);
    // Far (z=-10, dc=1 -> color 0.782) must come first.
    EXPECT_NEAR(instances[0].color[0], 0.78209479f, 1e-6f);
    EXPECT_NEAR(instances[1].color[0], 0.5f, 1e-6f);
    // Row-major translation lives at indices 3/7/11; the delta between
    // near and far must match the world-space position delta.
    EXPECT_NEAR(instances[1].transform[3] - instances[0].transform[3], 2.0f, 1e-4f);
    EXPECT_NEAR(instances[1].transform[7] - instances[0].transform[7], 2.0f, 1e-4f);
    EXPECT_NEAR(instances[0].color[3], 0.5f, 1e-6f);

    std::filesystem::remove(path);
}

TEST(GaussianSplatLayerTest, BillboardCountCapsAt4096)
{
    const std::filesystem::path path =
        std::filesystem::temp_directory_path() / "gaussian_splat_many.ply";
    {
        std::ofstream out(path);
        ASSERT_TRUE(out);
        out << "ply\n"
               "format ascii 1.0\n"
               "element vertex 5000\n"
               "property float x\n"
               "property float y\n"
               "property float z\n"
               "property float f_dc_0\n"
               "property float f_dc_1\n"
               "property float f_dc_2\n"
               "property float opacity\n"
               "property float scale_0\n"
               "property float scale_1\n"
               "property float scale_2\n"
               "property float rot_0\n"
               "property float rot_1\n"
               "property float rot_2\n"
               "property float rot_3\n"
               "end_header\n";
        for (int i = 0; i < 5000; ++i) {
            out << i << " 0 -5 0 0 0 0 0 0 0 1 0 0 0\n";
        }
    }

    auto layer = ArtifactCore::makeShared<ArtifactGaussianSplatLayer>();
    ASSERT_TRUE(layer);
    layer->setSourcePath(QString::fromStdString(path.string()));
    ASSERT_EQ(layer->splatCount(), 5000);

    const auto instances = layer->buildBillboardInstances(QMatrix4x4());
    EXPECT_EQ(instances.size(), ArtifactGaussianSplatLayer::kMaxBillboardInstances);

    std::filesystem::remove(path);
}

TEST(GaussianSplatLayerTest, EmptyCloudYieldsNoBillboards)
{
    auto layer = ArtifactCore::makeShared<ArtifactGaussianSplatLayer>();
    ASSERT_TRUE(layer);
    EXPECT_TRUE(layer->buildBillboardInstances(QMatrix4x4()).empty());
}
