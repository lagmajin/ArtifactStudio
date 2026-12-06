#include <gtest/gtest.h>

#include <QApplication>
#include <QColor>
#include <QCoreApplication>
#include <QDir>
#include <QElapsedTimer>
#include <QFileInfo>
#include <QEventLoop>
#include <QImage>
#include <QStandardPaths>
#include <QThread>
#include <QWidget>

#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <iostream>

import Artifact.Application.Manager;
import Artifact.Composition.InitParams;
import Artifact.Layer.Light;
import Artifact.Layer.EnvironmentMap;
import Artifact.Layers.Model3D;
import Artifact.Render.IRenderer;
import Artifact.Widgets.CompositionRenderController;
import Composition3D;
import Color.Float;
import Core.Light;
import Graphics.RayTracingManager;
import Math.Vec;
import Memory.SharedPtr;
import Time.Rational;
import UI.View.Orientation.Navigator;
import Utils.Id;
import Utils.String.UniString;

namespace {

QApplication& application()
{
    static int argc = 1;
    static char applicationName[] =
        "ArtifactCompositionViewportRayTracingIntegrationTest";
    static char* argv[] = {applicationName, nullptr};
    static QApplication instance(argc, argv);
    return instance;
}

QString experimentFixturePath(const QString& fixtureName)
{
    QDir sourceRoot(QFileInfo(QString::fromUtf8(
        ARTIFACT_TEST_MODEL_OBJ_PATH)).absolutePath());
    if (!sourceRoot.cdUp() || !sourceRoot.cdUp()) {
        return {};
    }
    return sourceRoot.filePath(
        QStringLiteral("experiments/CompositionViewportRayTracing/fixtures/") +
        fixtureName);
}

QString experimentKhronosModelPath(const QString& modelName)
{
    QDir sourceRoot(QFileInfo(QString::fromUtf8(
        ARTIFACT_TEST_MODEL_OBJ_PATH)).absolutePath());
    if (!sourceRoot.cdUp() || !sourceRoot.cdUp()) {
        return {};
    }
    return sourceRoot.filePath(
        QStringLiteral("experiments/CompositionViewportRayTracing/third_party/Khronos/") +
        modelName);
}

QString experimentPolyHavenModelPath(const QString& relativePath)
{
    QDir sourceRoot(QFileInfo(QString::fromUtf8(
        ARTIFACT_TEST_MODEL_OBJ_PATH)).absolutePath());
    if (!sourceRoot.cdUp() || !sourceRoot.cdUp()) {
        return {};
    }
    return sourceRoot.filePath(
        QStringLiteral("experiments/CompositionViewportRayTracing/third_party/PolyHaven/") +
        relativePath);
}

bool waitForDispatch(Artifact::CompositionRenderController& controller,
                     std::uint32_t dispatchCount)
{
    auto& app = application();
    QElapsedTimer elapsed;
    elapsed.start();
    while (elapsed.elapsed() < 60000) {
        controller.renderOneFrame();
        app.processEvents(QEventLoop::AllEvents, 20);
        auto* renderer = controller.renderer();
        auto* manager = renderer ? renderer->rayTracingManager() : nullptr;
        if (manager && manager->capabilities().traceDispatchCount >= dispatchCount) {
            return true;
        }
        QThread::msleep(4);
    }
    return false;
}

::testing::AssertionResult expectRayTracedPresentation(
    Artifact::CompositionRenderController& controller,
    const QString& captureName = {})
{
    auto* renderer = controller.renderer();
    if (!renderer) {
        return ::testing::AssertionFailure() << "The Composition renderer is unavailable";
    }
    auto* manager = renderer->rayTracingManager();
    if (!manager || !manager->traceOutputSRV()) {
        return ::testing::AssertionFailure() << "The ray tracing output is unavailable";
    }

    const QImage rayTracedImage =
        renderer->readbackTextureViewToImage(manager->traceOutputSRV());
    const QImage presentedImage = controller.readbackPresentedFrameImage();
    if (rayTracedImage.isNull() || presentedImage.isNull()) {
        return ::testing::AssertionFailure() << "A viewport readback is empty";
    }
    EXPECT_EQ(presentedImage.size(), rayTracedImage.size());
    EXPECT_EQ(presentedImage, rayTracedImage)
        << "The Composition viewport did not present the RT output texture";

    const QColor corner = presentedImage.pixelColor(0, 0);
    int differentFromCorner = 0;
    for (int y = 0; y < presentedImage.height(); ++y) {
        for (int x = 0; x < presentedImage.width(); ++x) {
            differentFromCorner +=
                presentedImage.pixelColor(x, y) != corner ? 1 : 0;
        }
    }
    if (differentFromCorner <= presentedImage.width() *
                                   presentedImage.height() / 100) {
        return ::testing::AssertionFailure()
               << "The traced viewport image appears to contain no scene detail";
    }
    if (!captureName.isEmpty()) {
        const QString captureDirectory = QDir::cleanPath(
            QCoreApplication::applicationDirPath() +
            QStringLiteral("/../../../rt-captures/CompositionViewportRayTracing"));
        if (!QDir().mkpath(captureDirectory)) {
            return ::testing::AssertionFailure()
                   << "Could not create ray tracing capture directory: "
                   << captureDirectory.toStdString();
        }
        const QString capturePath = QDir(captureDirectory).filePath(captureName);
        if (!presentedImage.save(capturePath, "PNG")) {
            return ::testing::AssertionFailure()
                   << "Could not save ray tracing viewport capture: "
                   << capturePath.toStdString();
        }
        std::cout << "Composition VP capture: "
                  << capturePath.toStdString() << '\n';
    }
    return ::testing::AssertionSuccess();
}

TEST(CompositionViewportRayTracingIntegrationTest,
     PresentsTheProductionRayTracedPbrSceneInPerspectiveAndOrthographicViews)
{
    auto& app = application();
    QCoreApplication::setApplicationName(
        QStringLiteral("ArtifactCompositionViewportRayTracingIntegrationTest"));
    QStandardPaths::setTestModeEnabled(true);
    Artifact::ArtifactApplicationManager::instance();

    QWidget host;
    host.resize(640, 480);
    host.setAttribute(Qt::WA_DontShowOnScreen, true);
    host.show();
    app.processEvents();

    Artifact::CompositionRenderController controller;
    controller.initialize(&host);
    if (!controller.isInitialized() || !controller.renderer()) {
        GTEST_SKIP() << "The offscreen production viewport could not initialize";
    }
    auto* manager = controller.renderer()->rayTracingManager();
    if (!manager || !manager->isSupported()) {
        controller.destroy();
        GTEST_SKIP() << "The selected GPU backend has no ray tracing support";
    }

    Artifact::ArtifactCompositionInitParams params;
    params.setCompositionName(
        ArtifactCore::UniString(QStringLiteral("VP Ray Tracing Fixture")));
    params.setResolution(640, 480);
    params.setFrameRate(24.0);
    params.setDurationFrames(24);
    params.setBackgroundColor(ArtifactCore::FloatColor(0.0f, 0.0f, 0.0f, 0.0f));
    auto composition = ArtifactCore::makeShared<Artifact::ArtifactComposition3D>(
        ArtifactCore::CompositionID(QStringLiteral("vp-ray-tracing-fixture")),
        params);
    ASSERT_NE(composition, nullptr);

    auto model = ArtifactCore::makeShared<Artifact::Artifact3DLayer>();
    const QString trefoilPath = experimentFixturePath(
        QStringLiteral("studio_trefoil.obj"));
    ASSERT_TRUE(QFileInfo::exists(trefoilPath)) << trefoilPath.toStdString();
    model->loadFromFile(trefoilPath);
    ASSERT_GT(model->mesh().vertexCount(), 4000u);
    model->setLayerName(QStringLiteral("Copper Trefoil / Textured Clearcoat"));
    model->transform3D().setScale(ArtifactCore::RationalTime(0, 24),
                                  38.0f, 38.0f, 38.0f);
    model->transform3D().setCurrentPosition(-360.0f, -150.0f);
    model->transform3D().setCurrentPositionZ(-180.0f);
    ASSERT_TRUE(model->setLayerPropertyValue(
        QStringLiteral("material.base.color"), QColor(214, 112, 61)));
    ASSERT_TRUE(model->setLayerPropertyValue(
        QStringLiteral("material.baseColorTexture"),
        experimentFixturePath(QStringLiteral("trefoil_albedo.png"))));
    ASSERT_TRUE(model->setLayerPropertyValue(
        QStringLiteral("material.metallicRoughnessTexture"),
        experimentFixturePath(QStringLiteral("trefoil_metallic_roughness.png"))));
    ASSERT_TRUE(model->setLayerPropertyValue(
        QStringLiteral("material.normalTexture"),
        experimentFixturePath(QStringLiteral("trefoil_normal.png"))));
    ASSERT_TRUE(model->setLayerPropertyValue(
        QStringLiteral("material.metallic"), 0.82f));
    ASSERT_TRUE(model->setLayerPropertyValue(
        QStringLiteral("material.roughness"), 0.23f));
    ASSERT_TRUE(model->setLayerPropertyValue(
        QStringLiteral("material.clearcoat"), 0.72f));
    ASSERT_TRUE(model->setLayerPropertyValue(
        QStringLiteral("material.clearcoatRoughness"), 0.10f));
    ASSERT_TRUE(model->setLayerPropertyValue(
        QStringLiteral("material.anisotropy"), 0.48f));
    ASSERT_TRUE(composition->appendLayerTop(model).success);

    auto sphere = ArtifactCore::makeShared<Artifact::Artifact3DLayer>();
    sphere->loadFromFile(QString::fromUtf8(ARTIFACT_TEST_MODEL_OBJ_PATH));
    ASSERT_GT(sphere->mesh().vertexCount(), 0u);
    sphere->setLayerName(QStringLiteral("Warm Ceramic"));
    sphere->transform3D().setScale(ArtifactCore::RationalTime(0, 24),
                                   25.0f, 25.0f, 25.0f);
    sphere->transform3D().setCurrentPosition(-80.0f, -150.0f);
    sphere->transform3D().setCurrentPositionZ(0.0f);
    ASSERT_TRUE(sphere->setLayerPropertyValue(
        QStringLiteral("material.base.color"), QColor(48, 157, 190)));
    ASSERT_TRUE(sphere->setLayerPropertyValue(
        QStringLiteral("material.metallic"), 0.16f));
    ASSERT_TRUE(sphere->setLayerPropertyValue(
        QStringLiteral("material.roughness"), 0.29f));
    ASSERT_TRUE(sphere->setLayerPropertyValue(
        QStringLiteral("material.clearcoat"), 0.92f));
    ASSERT_TRUE(sphere->setLayerPropertyValue(
        QStringLiteral("material.clearcoatRoughness"), 0.08f));
    ASSERT_TRUE(sphere->setLayerPropertyValue(
        QStringLiteral("material.sheen"), 0.38f));
    ASSERT_TRUE(composition->appendLayerTop(sphere).success);

    auto avocado = ArtifactCore::makeShared<Artifact::Artifact3DLayer>();
    const QString avocadoPath = experimentKhronosModelPath(
        QStringLiteral("Avocado.glb"));
    ASSERT_TRUE(QFileInfo::exists(avocadoPath)) << avocadoPath.toStdString();
    avocado->loadFromFile(avocadoPath);
    ASSERT_GT(avocado->mesh().vertexCount(), 400u);
    ASSERT_GT(avocado->mesh().materialSlotCount(), 0);
    ASSERT_FALSE(avocado->sourcePath().isEmpty());
    const QString avocadoBaseColorPath =
        avocado->material().baseColorTexture().toQString();
    ASSERT_TRUE(QFileInfo(avocadoBaseColorPath).isFile())
        << "Resolved Avocado base-color texture path: "
        << avocadoBaseColorPath.toStdString();
    ASSERT_TRUE(QFileInfo::exists(
        avocado->material().metallicRoughnessTexture().toQString()));
    ASSERT_TRUE(QFileInfo::exists(
        avocado->material().normalTexture().toQString()));
    avocado->setLayerName(QStringLiteral("Khronos Avocado / Textured PBR"));
    avocado->transform3D().setScale(ArtifactCore::RationalTime(0, 24),
                                   800.0f, 800.0f, 800.0f);
    avocado->transform3D().setCurrentPosition(260.0f, -150.0f);
    avocado->transform3D().setCurrentPositionZ(180.0f);
    ASSERT_TRUE(composition->appendLayerTop(avocado).success);

    auto metalRoughSpheres =
        ArtifactCore::makeShared<Artifact::Artifact3DLayer>();
    const QString metalRoughSpheresPath = experimentKhronosModelPath(
        QStringLiteral("importable/MetalRoughSpheres/MetalRoughSpheres.obj"));
    ASSERT_TRUE(QFileInfo::exists(metalRoughSpheresPath))
        << metalRoughSpheresPath.toStdString();
    metalRoughSpheres->loadFromFile(metalRoughSpheresPath);
    ASSERT_GT(metalRoughSpheres->mesh().vertexCount(), 70000u);
    const auto metalRoughRenderData =
        metalRoughSpheres->mesh().generateRenderData();
    ASSERT_GT(metalRoughRenderData.positions.size(), 70000);
    ASSERT_GT(metalRoughRenderData.indices.size(), 70000);
    ASSERT_FALSE(metalRoughSpheres->sourcePath().isEmpty());
    ASSERT_TRUE(QFileInfo::exists(
        metalRoughSpheres->material().baseColorTexture().toQString()));
    ASSERT_TRUE(QFileInfo::exists(
        metalRoughSpheres->material().metallicRoughnessTexture().toQString()));
    metalRoughSpheres->setLayerName(
        QStringLiteral("Khronos Metal-Roughness Sphere Set"));
    metalRoughSpheres->transform3D().setScale(
        ArtifactCore::RationalTime(0, 24), 5.5f, 5.5f, 5.5f);
    metalRoughSpheres->transform3D().setCurrentPosition(-190.0f, 180.0f);
    metalRoughSpheres->transform3D().setCurrentPositionZ(180.0f);
    ASSERT_TRUE(composition->appendLayerTop(metalRoughSpheres).success);

    auto torus = ArtifactCore::makeShared<Artifact::Artifact3DLayer>(
        Artifact::FixedGeometry3D::Torus);
    torus->setLayerName(QStringLiteral("Brushed Gold Torus"));
    torus->transform3D().setScale(ArtifactCore::RationalTime(0, 24),
                                  0.42f, 0.42f, 0.42f);
    torus->transform3D().setCurrentPosition(190.0f, 180.0f);
    torus->transform3D().setCurrentPositionZ(-180.0f);
    torus->transform3D().setCurrentRotationX(32.0f);
    torus->transform3D().setCurrentRotationY(-24.0f);
    ASSERT_TRUE(torus->setLayerPropertyValue(
        QStringLiteral("material.base.color"), QColor(218, 164, 77)));
    ASSERT_TRUE(torus->setLayerPropertyValue(
        QStringLiteral("material.metallic"), 0.94f));
    ASSERT_TRUE(torus->setLayerPropertyValue(
        QStringLiteral("material.roughness"), 0.19f));
    ASSERT_TRUE(torus->setLayerPropertyValue(
        QStringLiteral("material.anisotropy"), 0.72f));
    ASSERT_TRUE(composition->appendLayerTop(torus).success);

    auto loungeChair = ArtifactCore::makeShared<Artifact::Artifact3DLayer>();
    const QString loungeChairPath = experimentPolyHavenModelPath(
        QStringLiteral("mid_century_lounge_chair/mid_century_lounge_chair_1k.gltf"));
    ASSERT_TRUE(QFileInfo::exists(loungeChairPath)) << loungeChairPath.toStdString();
    loungeChair->loadFromFile(loungeChairPath);
    ASSERT_GT(loungeChair->mesh().vertexCount(), 1000u);
    ASSERT_GT(loungeChair->mesh().materialSlotCount(), 0);
    ASSERT_FALSE(loungeChair->sourcePath().isEmpty());
    ASSERT_TRUE(QFileInfo::exists(
        loungeChair->material().baseColorTexture().toQString()));
    ASSERT_TRUE(QFileInfo::exists(
        loungeChair->material().metallicRoughnessTexture().toQString()));
    ASSERT_TRUE(QFileInfo::exists(
        loungeChair->material().normalTexture().toQString()));
    loungeChair->setLayerName(QStringLiteral("Poly Haven / Mid-Century Lounge Chair"));
    loungeChair->transform3D().setScale(ArtifactCore::RationalTime(0, 24),
                                        150.0f, 150.0f, 150.0f);
    loungeChair->transform3D().setCurrentPosition(-170.0f, 0.0f);
    loungeChair->transform3D().setCurrentPositionZ(-120.0f);
    loungeChair->transform3D().setCurrentRotationY(-18.0f);
    ASSERT_TRUE(composition->appendLayerTop(loungeChair).success);

    auto portableGenerator =
        ArtifactCore::makeShared<Artifact::Artifact3DLayer>();
    const QString portableGeneratorPath = experimentPolyHavenModelPath(
        QStringLiteral("portable_generator/portable_generator_1k.gltf"));
    ASSERT_TRUE(QFileInfo::exists(portableGeneratorPath))
        << portableGeneratorPath.toStdString();
    portableGenerator->loadFromFile(portableGeneratorPath);
    ASSERT_GT(portableGenerator->mesh().vertexCount(), 1000u);
    ASSERT_GT(portableGenerator->mesh().materialSlotCount(), 1);
    ASSERT_FALSE(portableGenerator->sourcePath().isEmpty());
    ASSERT_TRUE(QFileInfo::exists(
        portableGenerator->material().baseColorTexture().toQString()));
    ASSERT_TRUE(QFileInfo::exists(
        portableGenerator->material().metallicRoughnessTexture().toQString()));
    ASSERT_TRUE(QFileInfo::exists(
        portableGenerator->material().normalTexture().toQString()));
    portableGenerator->setLayerName(QStringLiteral("Poly Haven / Portable Generator"));
    portableGenerator->transform3D().setScale(ArtifactCore::RationalTime(0, 24),
                                              190.0f, 190.0f, 190.0f);
    portableGenerator->transform3D().setCurrentPosition(170.0f, 0.0f);
    portableGenerator->transform3D().setCurrentPositionZ(120.0f);
    portableGenerator->transform3D().setCurrentRotationY(18.0f);
    ASSERT_TRUE(composition->appendLayerTop(portableGenerator).success);

    auto environment = ArtifactCore::makeShared<
        Artifact::ArtifactEnvironmentMapLayer>();
    const QString hdriPath = experimentFixturePath(
        QStringLiteral("studio_softboxes.hdr"));
    ASSERT_TRUE(QFileInfo::exists(hdriPath)) << hdriPath.toStdString();
    environment->setHdriPath(hdriPath);
    environment->setIntensity(0.85f);
    environment->setRotation(28.0f);
    environment->setVisibleAsBackground(false);
    ASSERT_TRUE(composition->appendLayerTop(environment).success);

    auto areaLight = ArtifactCore::makeShared<Artifact::ArtifactLightLayer>();
    areaLight->setLayerName(QStringLiteral("Warm Rectangular Softbox"));
    areaLight->setLightType(Artifact::LightType::Area);
    areaLight->setColor(ArtifactCore::FloatColor(1.0f, 0.72f, 0.48f, 1.0f));
    areaLight->setIntensity(ArtifactCore::Units::Percent{280.0f});
    areaLight->setAreaSize(ArtifactCore::Units::Pixels{270.0f},
                           ArtifactCore::Units::Pixels{150.0f});
    areaLight->setShadowRadius(ArtifactCore::Units::Pixels{30.0f});
    areaLight->transform3D().setCurrentPosition(320.0f, 85.0f);
    areaLight->transform3D().setCurrentPositionZ(175.0f);
    areaLight->transform3D().setCurrentRotationY(180.0f);
    ASSERT_TRUE(composition->appendLayerTop(areaLight).success);

    auto spotLight = ArtifactCore::makeShared<Artifact::ArtifactLightLayer>();
    spotLight->setLayerName(QStringLiteral("Cool Rim Spot"));
    spotLight->setLightType(Artifact::LightType::Spot);
    spotLight->setColor(ArtifactCore::FloatColor(0.32f, 0.60f, 1.0f, 1.0f));
    spotLight->setIntensity(ArtifactCore::Units::Percent{240.0f});
    spotLight->setConeAngle(ArtifactCore::Units::Degrees{58.0f});
    spotLight->setConeFeather(ArtifactCore::Units::Degrees{22.0f});
    spotLight->setConeLength(ArtifactCore::Units::Pixels{720.0f});
    spotLight->setShadowRadius(ArtifactCore::Units::Pixels{18.0f});
    spotLight->transform3D().setCurrentPosition(510.0f, 150.0f);
    spotLight->transform3D().setCurrentPositionZ(126.0f);
    spotLight->transform3D().setCurrentRotationY(180.0f);
    ASSERT_TRUE(composition->appendLayerTop(spotLight).success);

    auto pointLight = ArtifactCore::makeShared<Artifact::ArtifactLightLayer>();
    pointLight->setLayerName(QStringLiteral("Blue Fill Point"));
    pointLight->setLightType(Artifact::LightType::Point);
    pointLight->setColor(ArtifactCore::FloatColor(0.38f, 0.76f, 1.0f, 1.0f));
    pointLight->setIntensity(ArtifactCore::Units::Percent{140.0f});
    pointLight->setRange(ArtifactCore::Units::Pixels{460.0f});
    pointLight->setCastsShadows(false);
    pointLight->transform3D().setCurrentPosition(130.0f, 320.0f);
    pointLight->transform3D().setCurrentPositionZ(105.0f);
    ASSERT_TRUE(composition->appendLayerTop(pointLight).success);

    controller.setComposition(composition);
    controller.setShowGizmoOverlay(false);
    controller.setShowOriginOverlay(false);
    controller.setShowAnchorCenterOverlay(false);
    controller.setViewportOrientation(
        ArtifactCore::ViewOrientationHotspot::Front);
    controller.setViewportShadingMode(
        Artifact::CompositionViewportShadingMode::RayTraced);
    constexpr float sceneZoom = 0.62f;
    controller.renderer()->setZoom(sceneZoom);
    controller.renderer()->setPan(
        static_cast<float>(host.width()) * 0.5f * (1.0f - sceneZoom),
        static_cast<float>(host.height()) * 0.5f * (1.0f - sceneZoom));
    const auto rayTracingCacheKey = [](const Artifact::Artifact3DLayer& layer) {
        QString key = QStringLiteral("%1|layer=%2")
            .arg(layer.sourcePath().isEmpty() ? layer.id().toString()
                                             : layer.sourcePath(),
                 layer.id().toString());
        if (layer.fixedGeometry() != Artifact::FixedGeometry3D::Auto) {
            key += QStringLiteral("|fixed=%1|w=%2|h=%3|d=%4|seg=%5|ring=%6")
                .arg(static_cast<int>(layer.fixedGeometry()))
                .arg(200.0f, 0, 'g', 9)
                .arg(200.0f, 0, 'g', 9)
                .arg(200.0f, 0, 'g', 9)
                .arg(20)
                .arg(12);
        }
        return ArtifactCore::UniString(key);
    };
    const auto initialDispatchCount = manager->capabilities().traceDispatchCount;
    controller.start();
    ASSERT_TRUE(waitForDispatch(controller, initialDispatchCount + 1))
        << "The orthographic Composition frame did not dispatch ray tracing; "
        << "supported=" << manager->isSupported()
        << ", featureState="
        << static_cast<int>(manager->capabilities().featureState)
        << ", dispatchCount=" << manager->capabilities().traceDispatchCount
        << ", activeInstances="
        << manager->capabilities().activeInstanceCount
        << ", registeredBLAS="
        << manager->capabilities().registeredBLASCount
        << ", maxPrimitivesPerBLAS="
        << manager->capabilities().maxPrimitivesPerBLAS
        << ", transparentModels={trefoil:"
        << model->hasTransparentMaterial() << ", sphere:"
        << sphere->hasTransparentMaterial() << ", avocado:"
        << avocado->hasTransparentMaterial() << ", metalRoughSpheres:"
        << metalRoughSpheres->hasTransparentMaterial() << ", torus:"
        << torus->hasTransparentMaterial() << '}'
        << ", multiMeshCounts={trefoil:"
        << model->meshMaterials().size() << '/'
        << model->meshLocalTransforms().size() << ", sphere:"
        << sphere->meshMaterials().size() << '/'
        << sphere->meshLocalTransforms().size() << ", avocado:"
        << avocado->meshMaterials().size() << '/'
        << avocado->meshLocalTransforms().size() << ", metalRoughSpheres:"
        << metalRoughSpheres->meshMaterials().size() << '/'
        << metalRoughSpheres->meshLocalTransforms().size() << ", torus:"
        << torus->meshMaterials().size() << '/'
        << torus->meshLocalTransforms().size() << '}'
        << ", materialAlphaModes={trefoil:"
        << static_cast<int>(model->material().alphaMode()) << ", sphere:"
        << static_cast<int>(sphere->material().alphaMode()) << ", avocado:"
        << static_cast<int>(avocado->material().alphaMode())
        << ", metalRoughSpheres:"
        << static_cast<int>(metalRoughSpheres->material().alphaMode())
        << ", torus:" << static_cast<int>(torus->material().alphaMode()) << '}'
        << ", modelBLAS={trefoil:"
        << manager->hasBLAS(rayTracingCacheKey(*model)) << ", sphere:"
        << manager->hasBLAS(rayTracingCacheKey(*sphere)) << ", avocado:"
        << manager->hasBLAS(rayTracingCacheKey(*avocado))
        << ", metalRoughSpheres:"
        << manager->hasBLAS(rayTracingCacheKey(*metalRoughSpheres))
        << ", torus:" << manager->hasBLAS(rayTracingCacheKey(*torus)) << '}'
        << ", tlasBuilt=" << manager->capabilities().tlasBuilt
        << ", lastBuildSucceeded="
        << manager->capabilities().lastBuildSucceeded
        << ", pipeline=" << manager->capabilities().pipelineCreated
        << ", sbt=" << manager->capabilities().sbtCreated
        << ", sbtBound=" << manager->capabilities().sbtBound
        << ", output=" << manager->capabilities().outputTextureCreated
        << ", outputBound=" << manager->capabilities().outputResourcesBound
        << ", traceSize=" << manager->capabilities().lastTraceWidth << 'x'
        << manager->capabilities().lastTraceHeight;

    auto capabilities = manager->capabilities();
    EXPECT_EQ(capabilities.activeInstanceCount, 7u);
    EXPECT_TRUE(manager->hasBLAS(rayTracingCacheKey(*avocado)));
    EXPECT_TRUE(manager->hasBLAS(rayTracingCacheKey(*metalRoughSpheres)));
    EXPECT_TRUE(manager->hasBLAS(rayTracingCacheKey(*loungeChair)));
    EXPECT_TRUE(manager->hasBLAS(rayTracingCacheKey(*portableGenerator)));
    ASSERT_NE(controller.renderer()->environmentMapView(), nullptr)
        << "The studio HDRI did not produce a renderer environment cubemap";
    ASSERT_EQ(controller.renderer()->getSceneLights().size(), 3u);
    ASSERT_TRUE(expectRayTracedPresentation(
        controller, QStringLiteral("front-orthographic-lit.png")));

    controller.setViewportOrientation(
        ArtifactCore::ViewOrientationHotspot::Right);
    controller.markRenderDirty();
    ASSERT_TRUE(waitForDispatch(controller, capabilities.traceDispatchCount + 1))
        << "The perspective Composition frame did not dispatch ray tracing; "
        << "supported=" << manager->isSupported()
        << ", featureState="
        << static_cast<int>(manager->capabilities().featureState)
        << ", dispatchCount=" << manager->capabilities().traceDispatchCount
        << ", activeInstances="
        << manager->capabilities().activeInstanceCount
        << ", tlasBuilt=" << manager->capabilities().tlasBuilt
        << ", lastBuildSucceeded="
        << manager->capabilities().lastBuildSucceeded
        << ", pipeline=" << manager->capabilities().pipelineCreated
        << ", sbt=" << manager->capabilities().sbtCreated
        << ", sbtBound=" << manager->capabilities().sbtBound
        << ", output=" << manager->capabilities().outputTextureCreated
        << ", outputBound=" << manager->capabilities().outputResourcesBound
        << ", traceSize=" << manager->capabilities().lastTraceWidth << 'x'
        << manager->capabilities().lastTraceHeight;
    ASSERT_TRUE(expectRayTracedPresentation(
        controller, QStringLiteral("right-perspective-lit.png")));

    const QImage litImage = controller.readbackPresentedFrameImage();
    ASSERT_FALSE(litImage.isNull());
    const auto litDispatchCount = manager->capabilities().traceDispatchCount;
    areaLight->setIntensity(ArtifactCore::Units::Percent{0.0f});
    spotLight->setIntensity(ArtifactCore::Units::Percent{0.0f});
    pointLight->setIntensity(ArtifactCore::Units::Percent{0.0f});
    environment->setIntensity(0.0f);
    controller.markRenderDirty();
    ASSERT_TRUE(waitForDispatch(controller, litDispatchCount + 1))
        << "The Composition frame did not redispatch after changing light intensity";
    ASSERT_TRUE(expectRayTracedPresentation(
        controller, QStringLiteral("right-perspective-unlit.png")));
    const QImage unlitImage = controller.readbackPresentedFrameImage();
    ASSERT_EQ(unlitImage.size(), litImage.size());
    std::uint64_t totalLightingDifference = 0;
    for (int y = 0; y < litImage.height(); ++y) {
        for (int x = 0; x < litImage.width(); ++x) {
            const QColor lit = litImage.pixelColor(x, y);
            const QColor unlit = unlitImage.pixelColor(x, y);
            totalLightingDifference += static_cast<std::uint64_t>(
                std::abs(lit.red() - unlit.red()) +
                std::abs(lit.green() - unlit.green()) +
                std::abs(lit.blue() - unlit.blue()));
        }
    }
    const auto pixelCount = static_cast<std::uint64_t>(litImage.width()) *
                            static_cast<std::uint64_t>(litImage.height());
    EXPECT_GT(totalLightingDifference, pixelCount / 4u);

    const auto beforeOrthographicSwitch =
        manager->capabilities().traceDispatchCount;
    controller.setViewportOrientation(
        ArtifactCore::ViewOrientationHotspot::Front);
    controller.markRenderDirty();
    ASSERT_TRUE(waitForDispatch(controller, beforeOrthographicSwitch + 1))
        << "The perspective-to-orthographic switch did not redispatch ray tracing";
    ASSERT_TRUE(expectRayTracedPresentation(controller));

    controller.stop();
    controller.destroy();
}

} // namespace
