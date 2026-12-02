#include <QGuiApplication>
#include <QFileInfo>
#include <QMatrix4x4>
#include <QStandardPaths>
#include <QTemporaryDir>
#include <QVariant>
#include <QVector3D>

#include <cmath>
#include <iostream>

import Artifact.Composition.InitParams;
import Artifact.Composition.Result;
import Artifact.Layer.Abstract;
import Artifact.Layer.InitParams;
import Artifact.Layer.Result;
import Artifact.Project.Manager;
import Animation.Transform3D;
import Memory.SharedPtr;
import Time.Rational;
import Utils.String.UniString;

namespace {

bool fail(const char* message)
{
    std::cerr << "FAIL: " << message << '\n';
    return false;
}

struct ProjectCleanup {
    Artifact::ArtifactProjectManager& manager;
    ~ProjectCleanup() { manager.closeCurrentProject(); }
};

} // namespace

int main(int argc, char** argv)
{
    QGuiApplication app(argc, argv);
    QTemporaryDir tempDir;
    if (!tempDir.isValid()) return fail("could not create temporary directory") ? 0 : 1;

    qputenv("ARTIFACT_UI_TEST_PROJECT_ROOT", tempDir.path().toUtf8());
    QCoreApplication::setApplicationName(QStringLiteral("ArtifactLayerRoundTrip"));
    QStandardPaths::setTestModeEnabled(true);

    auto& projects = Artifact::ArtifactProjectManager::getInstance();
    ProjectCleanup cleanup{projects};
    projects.closeCurrentProject();
    projects.suppressDefaultCreate(true);
    projects.createProject(QStringLiteral("LayerPersistenceProbe"), true);
    if (!projects.isProjectCreated()) return fail("project creation failed") ? 0 : 1;

    Artifact::ArtifactCompositionInitParams compositionParams;
    compositionParams.setCompositionName(ArtifactCore::UniString(
        QStringLiteral("RoundTripComposition")));
    compositionParams.setResolution(320, 180);
    compositionParams.setFrameRate(30.0);
    compositionParams.setDurationFrames(48);
    const auto compositionResult = projects.createComposition(compositionParams);
    if (!compositionResult.success) return fail("composition creation failed") ? 0 : 1;

    Artifact::ArtifactLayerInitParams layerParams(
        QStringLiteral("RoundTripSolid"), Artifact::LayerType::Solid);
    const auto layerResult = projects.addLayerToComposition(
        compositionResult.id, layerParams);
    if (!layerResult.success || !layerResult.layer)
        return fail("solid layer creation failed") ? 0 : 1;

    constexpr float expectedOpacity = 0.375f;
    layerResult.layer->setOpacity(expectedOpacity);
    layerResult.layer->setIs3D(true);
    layerResult.layer->transform3D().setCurrentPosition(90.0f, 60.0f);
    layerResult.layer->transform3D().setCurrentAnchor(8.0f, 12.0f);
    constexpr double spin = 35.0;
    if (!layerResult.layer->setLayerPropertyValue(QStringLiteral("orbit.enabled"), QVariant(true)) ||
        !layerResult.layer->setLayerPropertyValue(QStringLiteral("orbit.orientToVelocity"), QVariant(true)) ||
        !layerResult.layer->setLayerPropertyValue(QStringLiteral("orbit.semiMajorAxis"), QVariant(20.0)) ||
        !layerResult.layer->setLayerPropertyValue(QStringLiteral("orbit.period"), QVariant(4.0)) ||
        !layerResult.layer->setLayerPropertyValue(QStringLiteral("orbit.spin"), QVariant(spin)))
        return fail("could not configure orbital layer properties") ? 0 : 1;
    const ArtifactCore::RationalTime orbitTime(1, 1);
    const QVector3D anchor(8.0f, 12.0f, 0.0f);
    const QVector3D expectedAnchorPosition(90.0f, 80.0f, 0.0f);
    const auto orbitTransform = layerResult.layer->getLocalTransform4x4At(orbitTime);
    if ((orbitTransform.map(anchor) - expectedAnchorPosition).length() > 1.0e-3f)
        return fail("orbit orientation or spin displaced the anchor") ? 0 : 1;
    const QString projectPath = tempDir.filePath(QStringLiteral("layer-roundtrip.artifact"));
    const auto saveResult = projects.saveToFile(projectPath);
    if (!saveResult.success || !QFileInfo(projectPath).isFile())
        return fail("project save failed") ? 0 : 1;

    projects.closeCurrentProject();
    if (!projects.loadFromFile(projectPath)) return fail("project reload failed") ? 0 : 1;

    const auto reloadedCompositionResult = projects.findComposition(compositionResult.id);
    if (!reloadedCompositionResult.success)
        return fail("saved composition was not found after reload") ? 0 : 1;
    auto reloadedComposition = reloadedCompositionResult.ptr.lock();
    if (!reloadedComposition || reloadedComposition->layerCount() != 1)
        return fail("reloaded composition does not contain exactly one layer") ? 0 : 1;

    const auto reloadedLayer = reloadedComposition->frontMostLayer();
    if (!reloadedLayer) return fail("reloaded layer is null") ? 0 : 1;
    if (reloadedLayer->layerName() != QStringLiteral("RoundTripSolid"))
        return fail("reloaded layer name differs") ? 0 : 1;
    if (std::abs(reloadedLayer->opacity() - expectedOpacity) > 1.0e-6f)
        return fail("reloaded layer opacity differs") ? 0 : 1;

    const auto reloadedOrbit = reloadedLayer->celestialOrbitSettings();
    if (!reloadedLayer->is3D() || !reloadedOrbit.enabled || !reloadedOrbit.orientToVelocity ||
        reloadedOrbit.spin != spin)
        return fail("reloaded layer orbital settings differ") ? 0 : 1;
    const auto reloadedTransform = reloadedLayer->getLocalTransform4x4At(orbitTime);
    if ((reloadedTransform.map(anchor) - expectedAnchorPosition).length() > 1.0e-3f)
        return fail("reloaded layer orbital anchor position differs") ? 0 : 1;
    const QVector3D localPoint = anchor + QVector3D(1.0f, 2.0f, 3.0f);
    if ((reloadedTransform.map(localPoint) - orbitTransform.map(localPoint)).length() > 1.0e-3f)
        return fail("reloaded layer orbital orientation differs") ? 0 : 1;

    std::cout << "PASS: solid layer name, opacity and orbital transform survived project save/reload\n";
    return 0;
}
