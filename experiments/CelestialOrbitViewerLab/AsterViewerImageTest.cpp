#include <array>
#include <gtest/gtest.h>
#include <QColor>
#include <QDir>
#include <QGuiApplication>
#include <QImage>
#include <QMatrix4x4>
#include <QScopeGuard>
#include <QSize>
#include <QString>
#include <QTemporaryDir>
#include <QVector3D>
#include <RefCntAutoPtr.hpp>
#include <RenderDevice.h>

import Artifact.Composition.Abstract;
import Artifact.Composition.Result;
import Artifact.Layer.Abstract;
import Artifact.Project.Manager;
import Artifact.Render.CompositionViewDrawing;
import Artifact.Render.IRenderer;
import Color.Float;
import Memory.SharedPtr;
import Time.Rational;

TEST(CelestialOrbitViewerLab, AsterSystemHeadlessFrames)
{
    const QString projectPath = qEnvironmentVariable("ARTIFACT_ASTER_VIEWER_PROJECT");
    if (projectPath.isEmpty()) {
        GTEST_SKIP() << "Set ARTIFACT_ASTER_VIEWER_PROJECT to enable this experiment";
    }
    ASSERT_EQ(QGuiApplication::platformName(), QStringLiteral("offscreen"));
    ASSERT_TRUE(QGuiApplication::allWindows().isEmpty());
    const QString capturePath = qEnvironmentVariable("ARTIFACT_ASTER_VIEWER_CAPTURE_DIR");
    ASSERT_FALSE(capturePath.isEmpty());
    ASSERT_TRUE(QDir().mkpath(capturePath));

    QTemporaryDir projectRoot;
    ASSERT_TRUE(projectRoot.isValid());
    qputenv("ARTIFACT_UI_TEST_PROJECT_ROOT", projectRoot.path().toUtf8());
    auto& projects = Artifact::ArtifactProjectManager::getInstance();
    const auto closeProject = qScopeGuard([&] { projects.closeCurrentProject(); });
    ASSERT_TRUE(projects.loadFromFile(projectPath));
    const auto composition = projects.currentComposition();
    ASSERT_NE(composition.get(), nullptr);
    const auto layers = composition->allLayer();
    ASSERT_EQ(layers.size(), 8);
    const auto findLayer = [&](const QString& name) -> Artifact::ArtifactAbstractLayer* {
        for (const auto& layer : layers) {
            if (layer && layer->layerName() == name) return layer.get();
        }
        return nullptr;
    };
    const auto* moon = findLayer(QStringLiteral("Tethys"));
    const auto* submoon = findLayer(QStringLiteral("Skiff"));
    const auto* retrograde = findLayer(QStringLiteral("Nix"));
    ASSERT_NE(moon, nullptr);
    ASSERT_NE(submoon, nullptr);
    ASSERT_NE(retrograde, nullptr);
    ASSERT_NE(findLayer(QStringLiteral("Pelagos")), nullptr);
    EXPECT_EQ(moon->parentLayer().get(), findLayer(QStringLiteral("Pelagos")));
    EXPECT_EQ(submoon->parentLayer().get(), moon);
    EXPECT_TRUE(retrograde->celestialOrbitSettings().enabled);
    EXPECT_LT(retrograde->celestialOrbitSettings().direction, 0.0f);
    Artifact::ArtifactAbstractLayer::CelestialOrbitLandmarks landmarks;
    EXPECT_TRUE(retrograde->celestialOrbitMotionAt(
        ArtifactCore::RationalTime(3, 1), &landmarks).enabled);
    EXPECT_EQ(landmarks.focusOffset, QVector3D());
    EXPECT_NEAR((landmarks.periapsisOffset - landmarks.focusOffset).length(),
                84.0 * (1.0 - 0.18), 0.01);
    EXPECT_DOUBLE_EQ(landmarks.periodSeconds, 6.0);
    // Independent ellipse coordinates at 3 s, including the animated ancestors.
    const ArtifactCore::RationalTime threeSeconds(3, 1);
    EXPECT_LT((submoon->getGlobalTransform4x4At(threeSeconds).map(QVector3D()) -
               QVector3D(434.52294f, 506.64161f, 88.08564f)).length(), 0.02f);
    EXPECT_LT((retrograde->getGlobalTransform4x4At(threeSeconds).map(QVector3D()) -
               QVector3D(428.20592f, 513.75555f, 167.03492f)).length(), 0.02f);

    const auto duplicateResult = projects.duplicateComposition(composition->id());
    ASSERT_TRUE(duplicateResult.success);
    const auto duplicate = projects.findComposition(duplicateResult.id).ptr.lock();
    ASSERT_NE(duplicate.get(), nullptr);
    EXPECT_EQ(duplicate->effectiveCompositionSize(), composition->effectiveCompositionSize());
    const auto copiedLayers = duplicate->allLayer();
    ASSERT_EQ(copiedLayers.size(), layers.size());
    for (const auto& copied : copiedLayers) {
        ASSERT_NE(copied.get(), nullptr);
        const auto* original = findLayer(copied->layerName());
        ASSERT_NE(original, nullptr);
        EXPECT_NE(copied->id(), original->id());
        EXPECT_EQ(copied->celestialOrbitSettings().enabled,
                  original->celestialOrbitSettings().enabled);
        const auto originalParent = original->parentLayer();
        const auto copiedParent = copied->parentLayer();
        if (originalParent) {
            ASSERT_NE(copiedParent.get(), nullptr);
            EXPECT_EQ(copiedParent->layerName(), originalParent->layerName());
            EXPECT_NE(copiedParent->id(), originalParent->id());
        } else {
            EXPECT_EQ(copiedParent.get(), nullptr);
        }
        EXPECT_LT((copied->getGlobalTransform4x4At(threeSeconds).map(QVector3D()) -
                   original->getGlobalTransform4x4At(threeSeconds).map(QVector3D())).length(),
                  0.02f) << copied->layerName().toStdString();
    }

    constexpr int width = 1280;
    constexpr int height = 720;
    Artifact::ArtifactIRenderer renderer;
    renderer.initializeHeadless(width, height);
    ASSERT_TRUE(renderer.isInitialized());
    ASSERT_FALSE(renderer.hasSwapChain());
    const auto device = renderer.device();
    ASSERT_NE(device.RawPtr(), nullptr);
    const QString backend = qEnvironmentVariable("ARTIFACT_RENDER_BACKEND");
    if (backend == QStringLiteral("vulkan")) {
        ASSERT_EQ(device->GetDeviceInfo().Type, Diligent::RENDER_DEVICE_TYPE_VULKAN);
    } else if (backend == QStringLiteral("d3d12")) {
        ASSERT_EQ(device->GetDeviceInfo().Type, Diligent::RENDER_DEVICE_TYPE_D3D12);
    } else {
        FAIL() << "Specify vulkan or d3d12 for a reproducible capture";
    }
    renderer.setCanvasSize(width, height);
    renderer.setViewportSize(width, height);
    renderer.setClearColor(composition->backgroundColor());
    const QVector3D focus(640.0f, 360.0f, 0.0f);
    QMatrix4x4 view;
    view.lookAt(focus + QVector3D(440.0f, -560.0f, 1270.0f), focus,
                QVector3D(0.0f, 1.0f, 0.0f));
    QMatrix4x4 projection;
    projection.perspective(38.0f, static_cast<float>(width) / height, 1.0f, 5000.0f);
    renderer.set3DCameraMatrices(view, projection);
    renderer.setGizmoCameraMatrices(view, projection);

    const auto render = [&](const Artifact::ArtifactAbstractLayer* excluded = nullptr) {
        renderer.clear();
        for (const auto& layer : layers) {
            if (layer && layer.get() != excluded) {
                Artifact::drawLayerForCompositionView(layer.get(), &renderer);
            }
        }
        renderer.flush();
        return renderer.readbackToImage();
    };

    std::array<bool, 8> visible{};
    QImage initial;
    for (const int frame : {0, 90, 240, 480}) {
        SCOPED_TRACE(frame);
        composition->goToFrame(frame);
        const QImage image = render();
        ASSERT_FALSE(image.isNull());
        EXPECT_EQ(image.size(), QSize(width, height));
        ASSERT_TRUE(image.save(QDir(capturePath).filePath(
            QStringLiteral("aster-%1.png").arg(frame, 3, 10, QLatin1Char('0'))), "PNG"));
        if (frame == 0) initial = image;
        else EXPECT_NE(image, initial);
        for (int index = 0; index < layers.size(); ++index) {
            if (visible[index]) continue;
            const QImage withoutLayer = render(layers.at(index).get());
            ASSERT_FALSE(withoutLayer.isNull());
            visible[index] = image != withoutLayer;
        }
    }
    for (int index = 0; index < layers.size(); ++index) {
        EXPECT_TRUE(visible[index]) << layers.at(index)->layerName().toStdString();
    }
    composition->goToFrame(0);
    EXPECT_EQ(render(), initial);
    EXPECT_TRUE(QGuiApplication::allWindows().isEmpty());
}
