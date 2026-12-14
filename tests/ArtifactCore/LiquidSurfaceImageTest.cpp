#include <gtest/gtest.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <limits>
#include <string>

#include <QByteArray>
#include <QGuiApplication>
#include <QImage>
#include <QColor>
#include <QString>

import Physics.Fluid;
import Container.NamedVector;
import Container.Debug;

using namespace ArtifactCore;

namespace {

class LiquidImageTestEnvironment final : public testing::Environment {
public:
    void SetUp() override
    {
        static int argc = 1;
        static char appName[] = "ArtifactCoreLiquidSurfaceImageTest";
        static char* argv[] = {appName, nullptr};
        qputenv("QT_QPA_PLATFORM", QByteArray("offscreen"));
        application_ = new QGuiApplication(argc, argv);
    }
    void TearDown() override
    {
        delete application_;
        application_ = nullptr;
    }
private:
    QGuiApplication* application_ = nullptr;
};

LiquidImageTestEnvironment* const testEnv = [] {
    auto* env = new LiquidImageTestEnvironment();
    testing::AddGlobalTestEnvironment(env);
    return env;
}();

// Container-normalized solver coordinates map onto this rectangle, which
// leaves the top edge open like the solver's rectangle container.
// tests/physics2d_visual/check_liquid_surface.py mirrors these constants.
constexpr int kWidth = 512;
constexpr int kHeight = 384;
constexpr float kRectX = 36.0f;
constexpr float kRectY = 36.0f;
constexpr float kRectW = 440.0f;
constexpr float kRectH = 312.0f;

const QColor kBackground(18, 20, 26, 255);
const QColor kContainerWall(150, 155, 165, 255);
const QColor kSurfaceShallow(110, 185, 250, 255);
const QColor kSurfaceDeep(18, 72, 190, 255);
const QColor kContour(170, 220, 255, 255);
const QColor kParticleDetail(160, 210, 255, 255);
const QColor kFoam(235, 245, 255, 255);

float toPixelX(float normalizedX) { return kRectX + normalizedX * kRectW; }
float toPixelY(float normalizedY) { return kRectY + normalizedY * kRectH; }

QColor lerpColor(const QColor& a, const QColor& b, float t)
{
    const float clamped = std::clamp(t, 0.0f, 1.0f);
    return QColor(
        static_cast<int>(a.red() + (b.red() - a.red()) * clamped),
        static_cast<int>(a.green() + (b.green() - a.green()) * clamped),
        static_cast<int>(a.blue() + (b.blue() - a.blue()) * clamped),
        255);
}

bool pointInTriangle(double px, double py, double ax, double ay,
                     double bx, double by, double cx, double cy)
{
    const double v0x = cx - ax;
    const double v0y = cy - ay;
    const double v1x = bx - ax;
    const double v1y = by - ay;
    const double v2x = px - ax;
    const double v2y = py - ay;
    const double den = v0x * v1y - v1x * v0y;
    if (std::abs(den) <= 1.0e-12) return false;
    const double u = (v2x * v1y - v1x * v2y) / den;
    const double v = (v0x * v2y - v2x * v0y) / den;
    return u >= 0.0 && v >= 0.0 && u + v <= 1.0;
}

void drawDisc(QImage& image, float centerX, float centerY, float radius,
              const QColor& color)
{
    const int x0 = std::max(0, static_cast<int>(std::floor(centerX - radius)));
    const int x1 = std::min(kWidth - 1,
                            static_cast<int>(std::ceil(centerX + radius)));
    const int y0 = std::max(0, static_cast<int>(std::floor(centerY - radius)));
    const int y1 = std::min(kHeight - 1,
                            static_cast<int>(std::ceil(centerY + radius)));
    for (int y = y0; y <= y1; ++y) {
        for (int x = x0; x <= x1; ++x) {
            const double dx = (x + 0.5) - centerX;
            const double dy = (y + 0.5) - centerY;
            if (dx * dx + dy * dy <= static_cast<double>(radius) * radius) {
                image.setPixelColor(x, y, color);
            }
        }
    }
}

// Mirrors the production consumer order: continuous surface triangles,
// contour highlight, particle detail, then foam points.
QImage renderLiquidFrame(const LiquidSolver2D& solver)
{
    QImage image(kWidth, kHeight, QImage::Format_RGBA8888);
    image.fill(kBackground);

    const auto drawWallSegment = [&image](float ax, float ay, float bx,
                                          float by) {
        const float length = std::hypot(bx - ax, by - ay);
        const int steps = std::max(1, static_cast<int>(length / 2.0f));
        for (int i = 0; i <= steps; ++i) {
            const float t = static_cast<float>(i) / static_cast<float>(steps);
            drawDisc(image, ax + (bx - ax) * t, ay + (by - ay) * t, 1.6f,
                     kContainerWall);
        }
    };
    // Open-top container: left wall, bottom, right wall.
    drawWallSegment(kRectX, kRectY, kRectX, kRectY + kRectH);
    drawWallSegment(kRectX, kRectY + kRectH, kRectX + kRectW,
                    kRectY + kRectH);
    drawWallSegment(kRectX + kRectW, kRectY + kRectH, kRectX + kRectW,
                    kRectY);

    NamedVector<LiquidSurfaceSample2D> samples{
        ContainerName{"LiquidImage.SurfaceSamples"}};
    const float sampleSize = solver.particleSpacing() * kRectW * 1.15f;
    for (const auto& particle : solver.particles()) {
        LiquidSurfaceSample2D sample;
        sample.x = toPixelX(particle.x);
        sample.y = toPixelY(particle.y);
        sample.size = sampleSize;
        sample.vx = particle.vx * kRectW;
        sample.vy = particle.vy * kRectH;
        sample.foamBias = 0.45f;
        sample.collisionImpact = particle.collisionImpact * kRectW;
        samples.push_back(sample);
    }
    const LiquidSurfaceSnapshot2D surface =
        LiquidSolver2D::buildSurfaceSnapshot(samples, 65536);

    for (const auto& triangle : surface.triangles) {
        const float minX = std::min({triangle.a.x, triangle.b.x, triangle.c.x});
        const float maxX = std::max({triangle.a.x, triangle.b.x, triangle.c.x});
        const float minY = std::min({triangle.a.y, triangle.b.y, triangle.c.y});
        const float maxY = std::max({triangle.a.y, triangle.b.y, triangle.c.y});
        const int x0 = std::max(0, static_cast<int>(std::floor(minX)));
        const int x1 = std::min(kWidth - 1, static_cast<int>(std::ceil(maxX)));
        const int y0 = std::max(0, static_cast<int>(std::floor(minY)));
        const int y1 = std::min(kHeight - 1, static_cast<int>(std::ceil(maxY)));
        const QColor color = lerpColor(kSurfaceShallow, kSurfaceDeep,
                                       triangle.thickness);
        for (int y = y0; y <= y1; ++y) {
            for (int x = x0; x <= x1; ++x) {
                if (pointInTriangle(x + 0.5, y + 0.5,
                                    triangle.a.x, triangle.a.y,
                                    triangle.b.x, triangle.b.y,
                                    triangle.c.x, triangle.c.y)) {
                    image.setPixelColor(x, y, color);
                }
            }
        }
    }
    for (const auto& segment : surface.contourSegments) {
        const float length = std::hypot(segment.b.x - segment.a.x,
                                        segment.b.y - segment.a.y);
        const int steps = std::max(1, static_cast<int>(length / 2.0f));
        for (int i = 0; i <= steps; ++i) {
            const float t = static_cast<float>(i) / static_cast<float>(steps);
            drawDisc(image,
                     segment.a.x + (segment.b.x - segment.a.x) * t,
                     segment.a.y + (segment.b.y - segment.a.y) * t,
                     1.1f, kContour);
        }
    }
    for (const auto& particle : solver.particles()) {
        drawDisc(image, toPixelX(particle.x), toPixelY(particle.y), 3.0f,
                 kParticleDetail);
    }
    for (const auto& foam : surface.foamPoints) {
        drawDisc(image, foam.position.x, foam.position.y,
                 std::max(2.0f, foam.size * 0.5f), kFoam);
    }
    return image;
}

bool savePpmRgb(const QImage& image, const std::filesystem::path& path)
{
    if (image.isNull() || image.format() != QImage::Format_RGBA8888) {
        return false;
    }
    std::ofstream output(path, std::ios::binary);
    if (!output) {
        return false;
    }
    output << "P6\n" << image.width() << " " << image.height() << "\n255\n";
    for (int y = 0; y < image.height(); ++y) {
        const auto* row = image.constScanLine(y);
        for (int x = 0; x < image.width(); ++x) {
            output.write(reinterpret_cast<const char*>(row + x * 4), 3);
        }
    }
    return output.good();
}

std::filesystem::path previewDir()
{
    if (const char* env = std::getenv("ARTIFACT_LIQUID_PREVIEW_DIR")) {
        if (*env) {
            return std::filesystem::path(env);
        }
    }
    // Default outside the repo/build trees, matching the fracture check.
    return std::filesystem::temp_directory_path() / "artifact-liquid-preview";
}

bool saveFrame(const QImage& frame, const std::filesystem::path& dir,
               const char* name)
{
    const std::filesystem::path pngPath = dir / name;
    std::filesystem::path ppmPath = pngPath;
    ppmPath.replace_extension(".ppm");
    const bool savedPng = frame.save(QString::fromStdString(pngPath.string()),
                                     "PNG");
    const bool savedPpm = savePpmRgb(frame, ppmPath);
    std::printf("ARTIFACT_LIQUID_FRAME=%s\n", pngPath.string().c_str());
    std::printf("ARTIFACT_LIQUID_VISUAL=%s\n", ppmPath.string().c_str());
    return savedPng && savedPpm;
}

struct BlockStats {
    double centroidX = 0.0;
    double centroidY = 0.0;
};

BlockStats blockStats(const LiquidSolver2D& solver)
{
    BlockStats stats;
    double sumX = 0.0;
    double sumY = 0.0;
    for (const auto& particle : solver.particles()) {
        sumX += particle.x;
        sumY += particle.y;
    }
    if (!solver.particles().empty()) {
        const double count = static_cast<double>(solver.particles().size());
        stats.centroidX = sumX / count;
        stats.centroidY = sumY / count;
    }
    return stats;
}

} // namespace

// Headless visual counterpart to LiquidBehaviorTest's dam-break contract:
// the same solver scene is rasterized through the production surface
// snapshot so the collapse can be reviewed as images, while the solver
// state assertions keep the capture honest.
TEST(LiquidSurfaceImageTest, DamBreakBlockSettlesIntoFullWidthPool)
{
    LiquidSolver2D solver;
    solver.setGravity(0.0f, 1.8f);
    solver.setViscosity(0.02f);
    solver.setSurfaceTension(0.1f);
    solver.setSubsteps(3);
    solver.setSolverIterations(4);
    solver.reset(0.0f, 0.045f);

    LiquidSnapshot2D initial;
    const float spacing = 0.045f;
    const float rowStep = spacing * 0.8660254f;
    int row = 0;
    for (float y = 0.30f; y <= 0.62f; y += rowStep, ++row) {
        const float stagger = (row & 1) ? spacing * 0.5f : 0.0f;
        for (float x = 0.08f + stagger; x <= 0.42f; x += spacing) {
            initial.particles.push_back({x, y, 0.0f, 0.0f, 0.0f});
        }
    }
    ASSERT_TRUE(solver.restore(initial));
    const std::size_t initialCount = solver.particles().size();
    ASSERT_GT(initialCount, 30u);
    const BlockStats initialStats = blockStats(solver);

    const std::filesystem::path dir = previewDir();
    std::error_code ec;
    std::filesystem::create_directories(dir, ec);
    ASSERT_FALSE(ec) << ec.message();

    const QImage initialFrame = renderLiquidFrame(solver);
    ASSERT_TRUE(saveFrame(initialFrame, dir, "liquid_frame00_initial.png"));
    QImage settledFrame;

    for (int step = 1; step <= 360; ++step) {
        solver.update(1.0f / 30.0f);
        if (step == 20) {
            ASSERT_TRUE(saveFrame(renderLiquidFrame(solver), dir,
                                  "liquid_frame01_collapsing.png"));
        } else if (step == 60) {
            ASSERT_TRUE(saveFrame(renderLiquidFrame(solver), dir,
                                  "liquid_frame02_spreading.png"));
        } else if (step == 360) {
            settledFrame = renderLiquidFrame(solver);
            ASSERT_TRUE(saveFrame(settledFrame, dir,
                                  "liquid_frame03_settled.png"));
        }
    }

    EXPECT_EQ(solver.particles().size(), initialCount);
    for (const auto& particle : solver.particles()) {
        EXPECT_TRUE(std::isfinite(particle.x));
        EXPECT_TRUE(std::isfinite(particle.y));
        EXPECT_TRUE(std::isfinite(particle.vx));
        EXPECT_TRUE(std::isfinite(particle.vy));
    }
    const BlockStats finalStats = blockStats(solver);
    EXPECT_GT(finalStats.centroidX, initialStats.centroidX + 0.12)
        << "the rendered pool must come from a centroid that moved right";
    EXPECT_GT(finalStats.centroidY, initialStats.centroidY + 0.15)
        << "the rendered pool must come from a centroid that settled down";

    // The settled image must visibly differ from the suspended block.
    int diffPixels = 0;
    for (int y = 0; y < kHeight; ++y) {
        for (int x = 0; x < kWidth; ++x) {
            if (settledFrame.pixelColor(x, y) != initialFrame.pixelColor(x, y)) {
                ++diffPixels;
            }
        }
    }
    EXPECT_GT(diffPixels, 1000) << "settled frame is identical to the start";
}
