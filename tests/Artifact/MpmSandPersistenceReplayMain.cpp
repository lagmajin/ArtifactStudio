#include <QByteArray>
#include <QGuiApplication>
#include <QFileInfo>
#include <QStandardPaths>
#include <QTemporaryDir>
#include <QImage>
#include <QJsonObject>
#include <QLatin1Char>
#include <QVariant>
#include <QDir>
#include <QFile>
#include <QRectF>
#include <QTextStream>

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>

import Artifact.Composition.Abstract;
import Artifact.Composition.InitParams;
import Artifact.Composition.Result;
import Artifact.Layer.Abstract;
import Artifact.Layer.InitParams;
import Artifact.Layer.MpmSand2D;
import Artifact.Layer.PhysicsBridge;
import Artifact.Layer.Result;
import Artifact.Project.Manager;
import Frame.Position;
import Physics.Mpm2D;
import Memory.SharedPtr;
import Utils.String.UniString;

namespace {

int fail(const char* message)
{
    std::cerr << "FAIL: " << message << '\n';
    return 1;
}

struct ProjectCleanup {
    Artifact::ArtifactProjectManager& manager;
    ~ProjectCleanup() { manager.closeCurrentProject(); }
};

bool closeFloat(float lhs, float rhs);

bool validateConstitutiveProjection()
{
    constexpr float pi = 3.14159265358979323846f;
    constexpr float lambda = 1.5f;
    constexpr float shear = 1.0f;
    const float alpha = std::sin(35.0f * pi / 180.0f) /
                        std::sqrt(2.0f);

    const auto hydrostatic = ArtifactCore::projectMpmGranularHencky2D(
        -0.1f, -0.1f, lambda, shear, alpha);
    if (!hydrostatic.valid || hydrostatic.projected ||
        !closeFloat(hydrostatic.logStretch0, -0.1f) ||
        !closeFloat(hydrostatic.logStretch1, -0.1f)) {
        std::cerr << "constitutive failure: hydrostatic valid=" << hydrostatic.valid
                  << " projected=" << hydrostatic.projected
                  << " stretches=" << hydrostatic.logStretch0 << ','
                  << hydrostatic.logStretch1 << '\n';
        return false;
    }

    const auto extension = ArtifactCore::projectMpmGranularHencky2D(
        0.05f, 0.02f, lambda, shear, alpha);
    if (!extension.valid || !extension.projected || !extension.extensionTip ||
        !closeFloat(extension.logStretch0, 0.0f) ||
        !closeFloat(extension.logStretch1, 0.0f)) {
        return false;
    }

    const auto plastic = ArtifactCore::projectMpmGranularHencky2D(
        -0.5f, 0.3f, lambda, shear, alpha);
    const auto invalidAlpha = ArtifactCore::projectMpmGranularHencky2D(
        -0.1f, -0.1f, lambda, shear, 1.0f);
    const auto invalidMaterial = ArtifactCore::projectMpmGranularHencky2D(
        -0.1f, -0.1f, -1.0f, 1.0f, alpha);
    const auto nonFiniteInput = ArtifactCore::projectMpmGranularHencky2D(
        std::numeric_limits<float>::quiet_NaN(), -0.1f,
        lambda, shear, alpha);
    return plastic.valid && plastic.projected && !plastic.extensionTip &&
        closeFloat(plastic.plasticMultiplier, 0.36289553f) &&
        closeFloat(plastic.logStretch0, -0.24339411f) &&
        closeFloat(plastic.logStretch1, 0.04339411f) &&
        closeFloat(plastic.logStretch0 + plastic.logStretch1, -0.2f) &&
        !invalidAlpha.valid && !invalidMaterial.valid && !nonFiniteInput.valid;
}

bool sameImage(const QImage& lhs, const QImage& rhs)
{
    if (lhs.isNull() || rhs.isNull() || lhs.size() != rhs.size() ||
        lhs.format() != rhs.format()) {
        return false;
    }
    for (int y = 0; y < lhs.height(); ++y) {
        const auto* left = reinterpret_cast<const QRgb*>(lhs.constScanLine(y));
        const auto* right = reinterpret_cast<const QRgb*>(rhs.constScanLine(y));
        for (int x = 0; x < lhs.width(); ++x) {
            if (left[x] != right[x]) return false;
        }
    }
    return true;
}

bool anyPixelDiffers(const QImage& lhs, const QImage& rhs)
{
    if (lhs.isNull() || rhs.isNull() || lhs.size() != rhs.size() ||
        lhs.format() != rhs.format()) {
        return false;
    }
    for (int y = 0; y < lhs.height(); ++y) {
        const auto* left = reinterpret_cast<const QRgb*>(lhs.constScanLine(y));
        const auto* right = reinterpret_cast<const QRgb*>(rhs.constScanLine(y));
        for (int x = 0; x < lhs.width(); ++x) {
            if (left[x] != right[x]) return true;
        }
    }
    return false;
}

bool closeFloat(float lhs, float rhs)
{
    return std::isfinite(lhs) && std::isfinite(rhs) &&
        std::abs(lhs - rhs) <= 1.0e-6f;
}

bool sameSimulationState(const ArtifactCore::MpmSnapshot2D& lhs,
                         const ArtifactCore::MpmSnapshot2D& rhs)
{
    if (lhs.particles.size() != rhs.particles.size() ||
        lhs.fracturedIndices != rhs.fracturedIndices ||
        lhs.particleGridColumns != rhs.particleGridColumns ||
        lhs.particleGridRows != rhs.particleGridRows ||
        lhs.solverGridColumns != rhs.solverGridColumns ||
        lhs.solverGridRows != rhs.solverGridRows ||
        lhs.gridExpansionLimitReached != rhs.gridExpansionLimitReached ||
        !closeFloat(lhs.gridOrigin.x, rhs.gridOrigin.x) ||
        !closeFloat(lhs.gridOrigin.y, rhs.gridOrigin.y) ||
        !closeFloat(lhs.accumulatedTime, rhs.accumulatedTime) ||
        !closeFloat(lhs.physicsWorldAccumulator, rhs.physicsWorldAccumulator) ||
        !closeFloat(lhs.solverGridCellSize, rhs.solverGridCellSize)) {
        return false;
    }
    for (std::size_t i = 0; i < lhs.particles.size(); ++i) {
        const auto& a = lhs.particles[i];
        const auto& b = rhs.particles[i];
        if (!closeFloat(a.pos.x, b.pos.x) || !closeFloat(a.pos.y, b.pos.y) ||
            !closeFloat(a.vel.x, b.vel.x) || !closeFloat(a.vel.y, b.vel.y) ||
            !closeFloat(a.mass, b.mass) || !closeFloat(a.volume0, b.volume0) ||
            !closeFloat(a.F.m00, b.F.m00) || !closeFloat(a.F.m01, b.F.m01) ||
            !closeFloat(a.F.m10, b.F.m10) || !closeFloat(a.F.m11, b.F.m11) ||
            !closeFloat(a.Fp.m00, b.Fp.m00) || !closeFloat(a.Fp.m01, b.Fp.m01) ||
            !closeFloat(a.Fp.m10, b.Fp.m10) || !closeFloat(a.Fp.m11, b.Fp.m11) ||
            !closeFloat(a.C.m00, b.C.m00) || !closeFloat(a.C.m01, b.C.m01) ||
            !closeFloat(a.C.m10, b.C.m10) || !closeFloat(a.C.m11, b.C.m11) ||
            !closeFloat(a.plasticStrain, b.plasticStrain) ||
            a.active != b.active || !closeFloat(a.r, b.r) ||
            !closeFloat(a.g, b.g) || !closeFloat(a.b, b.b)) {
            return false;
        }
    }
    return true;
}

bool captureSimulationState(
    Artifact::ArtifactAbstractComposition* composition,
    Artifact::ArtifactMpmSand2DLayer* layer,
    ArtifactCore::MpmSnapshot2D& output)
{
    if (!composition || !layer) return false;
    const auto solver = Artifact::LayerPhysicsBridge::granularMaterialSolver(
        composition->runtimePhysicsWorldId(), layer->id());
    if (!solver) return false;
    output = solver->snapshot();
    return !output.particles.empty();
}

QImage captureSand(Artifact::ArtifactMpmSand2DLayer* layer)
{
    if (!layer) return {};
    const QImage surface =
        layer->getSoftwareRenderSurface(640, 480, nullptr, true);
    return surface.isNull() ? QImage{}
                            : surface.convertToFormat(QImage::Format_ARGB32);
}

// Composite a straight-alpha surface over a checkerboard so transparent
// regions, thin layers, and holes stay visible in saved PNG evidence.
QImage compositeOnCheckerboard(const QImage& surface)
{
    const QImage src = surface.convertToFormat(QImage::Format_ARGB32);
    QImage out(src.size(), QImage::Format_ARGB32);
    out.fill(qRgba(210, 210, 210, 255));
    constexpr int kCell = 16;
    for (int y = 0; y < src.height(); ++y) {
        const auto* srcLine =
            reinterpret_cast<const QRgb*>(src.constScanLine(y));
        auto* dstLine = reinterpret_cast<QRgb*>(out.scanLine(y));
        for (int x = 0; x < src.width(); ++x) {
            const QRgb pixel = srcLine[x];
            const int alpha = qAlpha(pixel);
            if (alpha == 0) {
                const bool light = (((x / kCell) + (y / kCell)) & 1) == 0;
                dstLine[x] = light ? qRgba(210, 210, 210, 255)
                                   : qRgba(150, 150, 150, 255);
            } else if (alpha == 255) {
                dstLine[x] = pixel;
            } else {
                const bool light = (((x / kCell) + (y / kCell)) & 1) == 0;
                const int bg = light ? 210 : 150;
                const int inv = 255 - alpha;
                dstLine[x] = qRgba(
                    (qRed(pixel) * alpha + bg * inv) / 255,
                    (qGreen(pixel) * alpha + bg * inv) / 255,
                    (qBlue(pixel) * alpha + bg * inv) / 255, 255);
            }
        }
    }
    return out;
}

bool saveCaptureFrame(const QString& directory, int frame,
                      Artifact::ArtifactAbstractComposition* composition,
                      Artifact::ArtifactMpmSand2DLayer* layer,
                      QTextStream& metrics)
{
    if (!layer) return false;
    QRectF localBounds;
    const QImage surface =
        layer->getSoftwareRenderSurface(640, 480, &localBounds, true);
    if (surface.isNull()) return false;
    const QString path = QDir(directory).filePath(
        QStringLiteral("frame_%1.png").arg(frame, 4, 10, QLatin1Char('0')));
    const QImage composited = compositeOnCheckerboard(surface);
    if (!composited.save(path, "PNG")) return false;

    ArtifactCore::MpmSnapshot2D state;
    double minX = 0.0, minY = 0.0, maxX = 0.0, maxY = 0.0;
    double centroidX = 0.0, centroidY = 0.0, maxSpeed = 0.0, speedSum = 0.0;
    int activeCount = 0, invertedCount = 0, nonFiniteCount = 0;
    if (captureSimulationState(composition, layer, state)) {
        bool first = true;
        for (const auto& particle : state.particles) {
            if (!particle.active) continue;
            ++activeCount;
            if (!std::isfinite(particle.pos.x) ||
                !std::isfinite(particle.pos.y) ||
                !std::isfinite(particle.vel.x) ||
                !std::isfinite(particle.vel.y) ||
                !std::isfinite(particle.F.m00) ||
                !std::isfinite(particle.F.det())) {
                ++nonFiniteCount;
                continue;
            }
            if (particle.F.det() <= 0.0f) ++invertedCount;
            if (first) {
                minX = maxX = particle.pos.x;
                minY = maxY = particle.pos.y;
                first = false;
            } else {
                minX = std::min(minX, static_cast<double>(particle.pos.x));
                minY = std::min(minY, static_cast<double>(particle.pos.y));
                maxX = std::max(maxX, static_cast<double>(particle.pos.x));
                maxY = std::max(maxY, static_cast<double>(particle.pos.y));
            }
            centroidX += particle.pos.x;
            centroidY += particle.pos.y;
            const double speed = std::hypot(
                static_cast<double>(particle.vel.x),
                static_cast<double>(particle.vel.y));
            maxSpeed = std::max(maxSpeed, speed);
            speedSum += speed;
        }
        if (activeCount > 0) {
            centroidX /= activeCount;
            centroidY /= activeCount;
        }
    }
    const double meanSpeed =
        activeCount > 0 ? speedSum / activeCount : 0.0;
    metrics << QStringLiteral(
                   "frame=%1 bounds=(%2,%3,%4,%5) active=%6 inverted=%7 "
                   "nonFinite=%8 aabb=(%9,%10)-(%11,%12) "
                   "centroid=(%13,%14) maxSpeed=%15 meanSpeed=%16\n")
                   .arg(frame)
                   .arg(localBounds.left(), 0, 'f', 1)
                   .arg(localBounds.top(), 0, 'f', 1)
                   .arg(localBounds.right(), 0, 'f', 1)
                   .arg(localBounds.bottom(), 0, 'f', 1)
                   .arg(activeCount)
                   .arg(invertedCount)
                   .arg(nonFiniteCount)
                   .arg(minX, 0, 'f', 1)
                   .arg(minY, 0, 'f', 1)
                   .arg(maxX, 0, 'f', 1)
                   .arg(maxY, 0, 'f', 1)
                   .arg(centroidX, 0, 'f', 1)
                   .arg(centroidY, 0, 'f', 1)
                   .arg(maxSpeed, 0, 'f', 1)
                   .arg(meanSpeed, 0, 'f', 2);
    metrics.flush();
    std::cout << "capture frame=" << frame << " active=" << activeCount
              << " inverted=" << invertedCount
              << " centroidY=" << centroidY << " maxSpeed=" << maxSpeed
              << '\n';
    return true;
}

} // namespace

int main(int argc, char** argv)
{
    if (!validateConstitutiveProjection())
        return fail("Hencky-Drucker-Prager projection contract failed");
    qputenv("QT_QPA_PLATFORM", QByteArrayLiteral("offscreen"));
    QGuiApplication app(argc, argv);

    // Optional visual-evidence mode: set MPM_SAND_CAPTURE_DIR to a directory
    // to dump composited PNG frames + per-frame particle metrics there.
    // The default (unset) run keeps the original numeric assertions only.
    const QString captureRoot =
        QString::fromUtf8(qgetenv("MPM_SAND_CAPTURE_DIR"));
    const bool captureMode = !captureRoot.isEmpty();
    if (captureMode && !QDir().mkpath(captureRoot))
        return fail("could not create MPM capture directory");
    QTemporaryDir tempDir;
    if (!tempDir.isValid()) return fail("could not create temporary directory");

    qputenv("ARTIFACT_UI_TEST_PROJECT_ROOT", tempDir.path().toUtf8());
    QCoreApplication::setApplicationName(QStringLiteral("ArtifactMpmSandPersistenceReplay"));
    QStandardPaths::setTestModeEnabled(true);

    auto& projects = Artifact::ArtifactProjectManager::getInstance();
    ProjectCleanup cleanup{projects};
    projects.closeCurrentProject();
    projects.suppressDefaultCreate(true);
    projects.createProject(QStringLiteral("MpmSandPersistenceReplay"), true);
    if (!projects.isProjectCreated()) return fail("project creation failed");

    Artifact::ArtifactCompositionInitParams compositionParams;
    compositionParams.setCompositionName(
        ArtifactCore::UniString(QStringLiteral("MpmReplay")));
    compositionParams.setResolution(640, 480);
    compositionParams.setFrameRate(30.0);
    compositionParams.setDurationFrames(captureMode ? 240 : 48);
    const auto compositionResult = projects.createComposition(compositionParams);
    if (!compositionResult.success) return fail("composition creation failed");

    Artifact::ArtifactLayerInitParams layerParams(
        QStringLiteral("MPM Sand"), Artifact::LayerType::MpmSand2D);
    const auto layerResult = projects.addLayerToComposition(
        compositionResult.id, layerParams);
    if (!layerResult.success || !layerResult.layer)
        return fail("MPM sand layer creation/attachment failed");
    auto* sandLayer = dynamic_cast<Artifact::ArtifactMpmSand2DLayer*>(
        layerResult.layer.get());
    if (!sandLayer) return fail("factory returned the wrong layer type");
    const auto originalLayerId = sandLayer->id();
    if (!sandLayer->setLayerPropertyValue(
            QStringLiteral("mpmSand.columns"), QVariant(24)) ||
        !sandLayer->setLayerPropertyValue(
            QStringLiteral("mpmSand.rows"), QVariant(12)) ||
        !sandLayer->setLayerPropertyValue(
            QStringLiteral("mpmSand.gravityY"), QVariant(720.0))) {
        return fail("could not apply the round-trip simulation settings");
    }

    constexpr std::int64_t targetFrame = 18;
    const auto compositionLookup = projects.findComposition(compositionResult.id);
    if (!compositionLookup.success)
        return fail("created composition could not be resolved");
    auto composition = compositionLookup.ptr.lock();
    if (!composition) return fail("created composition pointer was null");

    ArtifactCore::MpmSnapshot2D stateBeforeRejectedEdit;
    if (!captureSimulationState(
            composition.get(), sandLayer, stateBeforeRejectedEdit)) {
        return fail("could not snapshot the MPM state before validation probe");
    }
    if (sandLayer->setLayerPropertyValue(
            QStringLiteral("mpmSand.rows"), QVariant(1))) {
        return fail("invalid MPM seed-grid dimensions were accepted");
    }
    ArtifactCore::MpmSnapshot2D stateAfterRejectedEdit;
    if (!captureSimulationState(
            composition.get(), sandLayer, stateAfterRejectedEdit)) {
        return fail("could not snapshot the MPM state after validation probe");
    }
    if (!sameSimulationState(stateBeforeRejectedEdit, stateAfterRejectedEdit) ||
        sandLayer->toJson().value(QStringLiteral("mpmSandRows")).toInt() != 12) {
        return fail("rejected MPM setting edit changed solver or authored state");
    }

    QFile coarseMetricsFile;
    QTextStream coarseMetrics;
    const QString coarseCaptureDir =
        QDir(captureRoot).filePath(QStringLiteral("coarse"));
    if (captureMode) {
        if (!QDir().mkpath(coarseCaptureDir))
            return fail("could not create coarse capture directory");
        coarseMetricsFile.setFileName(
            QDir(coarseCaptureDir).filePath(QStringLiteral("metrics.txt")));
        if (!coarseMetricsFile.open(QIODevice::WriteOnly |
                                    QIODevice::Text | QIODevice::Truncate))
            return fail("could not open coarse metrics file");
        coarseMetrics.setDevice(&coarseMetricsFile);
    }

    const QImage frameZero = captureSand(sandLayer);
    if (frameZero.isNull()) return fail("initial MPM surface capture failed");
    if (captureMode &&
        !saveCaptureFrame(coarseCaptureDir, 0, composition.get(), sandLayer,
                          coarseMetrics))
        return fail("initial coarse capture save failed");
    for (std::int64_t frame = 1; frame <= targetFrame; ++frame) {
        composition->setFramePosition(ArtifactCore::FramePosition(frame));
        if (captureMode && (frame == 6 || frame == 12 || frame == 18) &&
            !saveCaptureFrame(coarseCaptureDir, static_cast<int>(frame),
                              composition.get(), sandLayer, coarseMetrics))
            return fail("coarse capture save failed during playback");
    }
    const QImage sequentialPlayback = captureSand(sandLayer);
    if (sequentialPlayback.isNull()) return fail("advanced MPM surface capture failed");
    if (!anyPixelDiffers(frameZero, sequentialPlayback))
        return fail("simulation did not visibly advance by the target frame");
    ArtifactCore::MpmSnapshot2D sequentialState;
    if (!captureSimulationState(composition.get(), sandLayer, sequentialState))
        return fail("could not snapshot the sequential MPM state");

    composition->goToFrame(0);
    composition->goToFrame(targetFrame);
    const QImage seekReplay = captureSand(sandLayer);
    ArtifactCore::MpmSnapshot2D seekState;
    if (!captureSimulationState(composition.get(), sandLayer, seekState))
        return fail("could not snapshot the seek-replayed MPM state");
    if (!sameSimulationState(sequentialState, seekState))
        return fail("seek replay changed the MPM solver state");
    if (!sameImage(sequentialPlayback, seekReplay))
        return fail("seek replay changed the rendered MPM surface");

    const QString projectPath = tempDir.filePath(
        QStringLiteral("mpm-sand-roundtrip.artifact"));
    const auto saveResult = projects.saveToFile(projectPath);
    if (!saveResult.success || !QFileInfo(projectPath).isFile())
        return fail("project save at the target frame failed");

    projects.closeCurrentProject();
    if (!projects.loadFromFile(projectPath)) return fail("project reload failed");
    const auto reloadedCompositionLookup =
        projects.findComposition(compositionResult.id);
    if (!reloadedCompositionLookup.success)
        return fail("composition was missing after reload");
    auto reloadedComposition = reloadedCompositionLookup.ptr.lock();
    if (!reloadedComposition)
        return fail("reloaded composition pointer was null");
    if (reloadedComposition->layerCount() != 1)
        return fail("project reload changed the composition layer count");
    auto reloadedLayerBase = reloadedComposition->frontMostLayer();
    auto* reloadedSand = dynamic_cast<Artifact::ArtifactMpmSand2DLayer*>(
        reloadedLayerBase.get());
    if (!reloadedSand) return fail("MPM sand layer was missing or had the wrong type");
    if (reloadedSand->id() != originalLayerId)
        return fail("MPM sand layer identity changed on project reload");
    if (reloadedComposition->framePosition().framePosition() != targetFrame)
        return fail("saved current frame was not restored on project reload");
    const QJsonObject reloadedSettings = reloadedSand->toJson();
    if (reloadedSettings.value(QStringLiteral("mpmSandColumns")).toInt() != 24 ||
        reloadedSettings.value(QStringLiteral("mpmSandRows")).toInt() != 12 ||
        std::abs(reloadedSettings.value(QStringLiteral("mpmSandGravityY")).toDouble() -
                 720.0) > 1.0e-6) {
        return fail("MPM sand authoring settings did not survive project reload");
    }
    const QImage reloadedAtSavedFrame = captureSand(reloadedSand);
    if (!sameImage(sequentialPlayback, reloadedAtSavedFrame))
        return fail("project reload did not reproduce the saved MPM frame");
    ArtifactCore::MpmSnapshot2D reloadedState;
    if (!captureSimulationState(
            reloadedComposition.get(), reloadedSand, reloadedState)) {
        return fail("could not snapshot the reloaded MPM state");
    }
    if (!sameSimulationState(sequentialState, reloadedState))
        return fail("project reload changed the MPM solver state");

    reloadedComposition->goToFrame(0);
    reloadedComposition->goToFrame(targetFrame);
    const QImage reloadedSeekReplay = captureSand(reloadedSand);
    ArtifactCore::MpmSnapshot2D reloadedSeekState;
    if (!captureSimulationState(
            reloadedComposition.get(), reloadedSand, reloadedSeekState)) {
        return fail("could not snapshot the post-reload replay state");
    }
    if (!sameSimulationState(sequentialState, reloadedSeekState))
        return fail("post-reload seek replay changed the MPM solver state");
    if (!sameImage(sequentialPlayback, reloadedSeekReplay))
        return fail("post-reload seek replay changed the rendered MPM surface");

    if (captureMode) {
        // Extended settling evidence on the coarse scene (24x12, gravity 720):
        // first floor contact happens well after the asserted frame 18, so
        // play to frame 240 (8 s at 30 fps) and dump contact/settling frames.
        reloadedComposition->goToFrame(0);
        for (std::int64_t frame = 1; frame <= 240; ++frame) {
            reloadedComposition->setFramePosition(
                ArtifactCore::FramePosition(frame));
            if (frame == 24 || frame == 30 || frame == 36 || frame == 48 ||
                frame == 60 || frame == 90 || frame == 120 || frame == 180 ||
                frame == 240) {
                if (!saveCaptureFrame(coarseCaptureDir,
                                      static_cast<int>(frame),
                                      reloadedComposition.get(), reloadedSand,
                                      coarseMetrics))
                    return fail("extended coarse capture save failed");
            }
        }
        coarseMetrics.flush();
        coarseMetricsFile.close();

        // Default-resolution scene (96x48, gravity 980, friction 30 deg):
        // the authored defaults, dumped through contact and settling.
        const QString defaultCaptureDir =
            QDir(captureRoot).filePath(QStringLiteral("default"));
        if (!QDir().mkpath(defaultCaptureDir))
            return fail("could not create default capture directory");
        QFile defaultMetricsFile(
            QDir(defaultCaptureDir).filePath(QStringLiteral("metrics.txt")));
        if (!defaultMetricsFile.open(QIODevice::WriteOnly | QIODevice::Text |
                                     QIODevice::Truncate))
            return fail("could not open default metrics file");
        QTextStream defaultMetrics(&defaultMetricsFile);

        Artifact::ArtifactCompositionInitParams defaultParams;
        defaultParams.setCompositionName(
            ArtifactCore::UniString(QStringLiteral("MpmCaptureDefault")));
        defaultParams.setResolution(640, 480);
        defaultParams.setFrameRate(30.0);
        defaultParams.setDurationFrames(240);
        const auto defaultCompositionResult =
            projects.createComposition(defaultParams);
        if (!defaultCompositionResult.success)
            return fail("default capture composition creation failed");
        Artifact::ArtifactLayerInitParams defaultLayerParams(
            QStringLiteral("MPM Sand Default"),
            Artifact::LayerType::MpmSand2D);
        const auto defaultLayerResult = projects.addLayerToComposition(
            defaultCompositionResult.id, defaultLayerParams);
        if (!defaultLayerResult.success || !defaultLayerResult.layer)
            return fail("default capture layer creation failed");
        auto* defaultSand =
            dynamic_cast<Artifact::ArtifactMpmSand2DLayer*>(
                defaultLayerResult.layer.get());
        if (!defaultSand) return fail("default capture layer type mismatch");
        const auto defaultLookup =
            projects.findComposition(defaultCompositionResult.id);
        if (!defaultLookup.success)
            return fail("default capture composition could not be resolved");
        auto defaultComposition = defaultLookup.ptr.lock();
        if (!defaultComposition)
            return fail("default capture composition pointer was null");
        if (!saveCaptureFrame(defaultCaptureDir, 0,
                              defaultComposition.get(), defaultSand,
                              defaultMetrics))
            return fail("default capture initial save failed");
        for (std::int64_t frame = 1; frame <= 240; ++frame) {
            defaultComposition->setFramePosition(
                ArtifactCore::FramePosition(frame));
            if (frame == 12 || frame == 22 || frame == 30 || frame == 48 ||
                frame == 90 || frame == 150 || frame == 240) {
                if (!saveCaptureFrame(defaultCaptureDir,
                                      static_cast<int>(frame),
                                      defaultComposition.get(), defaultSand,
                                      defaultMetrics))
                    return fail("default capture save failed");
            }
        }
        defaultMetrics.flush();
        defaultMetricsFile.close();
    }

    std::cout << "PASS: MPM constitutive projection, playback, seek, project reload, and replay invariants hold (state tolerance 1e-6; rendered pixels exact)\n";
    return 0;
}
