#include <gtest/gtest.h>
#include "../../Artifact/include/Render/TextureUploadPlan.hpp"
#include <QImage>
#include <QString>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <utility>
import Artifact.Render.Offscreen;
import Graphics.Compute;
import Artifact.Render.RenderCommandBuffer;
import Artifact.Render.IRenderer;

extern "C" int dg_circle_vertices(void*, unsigned, float, float, float, const void*);

TEST(DCanvas, CircleWritesOneClosedTriangleFanWithinTheBatch) {
    float vertices[97][6]{};
    const float tint[] = {1, 0.25f, 0, 0.75f};
    vertices[96][0] = 42;
    ASSERT_EQ(dg_circle_vertices(vertices, 95, 3, 4, 2, tint), 0);
    EXPECT_EQ(vertices[0][0], 0);
    ASSERT_EQ(dg_circle_vertices(vertices, 96, 3, 4, 2, tint), 1);
    EXPECT_EQ(vertices[96][0], 42);
    EXPECT_FLOAT_EQ(vertices[1][0], 5);
    EXPECT_FLOAT_EQ(vertices[25][1], 6);
    EXPECT_FLOAT_EQ(vertices[49][0], 1);
    EXPECT_FLOAT_EQ(vertices[73][1], 2);
    for (unsigned i = 0; i < 96; i += 3) {
        EXPECT_FLOAT_EQ(vertices[i][0], 3);
        EXPECT_FLOAT_EQ(vertices[i][1], 4);
        for (unsigned axis = 0; axis < 2; ++axis)
            EXPECT_FLOAT_EQ(vertices[i+2][axis], vertices[(i+3)%96+1][axis]);
        const float x = vertices[i+1][0] - 3;
        const float y = vertices[i+1][1] - 4;
        EXPECT_NEAR(x*x + y*y, 4.0f, 0.00001f);
        EXPECT_GT(x*(vertices[i+2][1]-4) - y*(vertices[i+2][0]-3), 0.0f);
        for (unsigned j = 0; j < 3; ++j)
            for (unsigned c = 0; c < 4; ++c)
                EXPECT_FLOAT_EQ(vertices[i+j][c+2], tint[c]);
    }
}

extern "C" int dg_quad_geometry_data(void*, unsigned long long, unsigned, unsigned);

TEST(DCanvas, SharedGeometryKeepsIndexAndVertexRangesSeparate) {
    struct Indices {
        unsigned triangles[512 * 6];
        unsigned short strip[1024 * 6 - 2];
        unsigned padding;
        float rect[4][6];
        float sprite[4][8];
    } data{};
    static_assert(offsetof(Indices, strip) == 12288 && offsetof(Indices, rect) == 24576 && sizeof(Indices) == 24800);
    data.triangles[0] = 99;
    EXPECT_EQ(dg_quad_geometry_data(&data, sizeof(data) - 2, 512, 1024), 0);
    EXPECT_EQ(dg_quad_geometry_data(&data, sizeof(data), 0, 1024), 0);
    EXPECT_EQ(data.triangles[0], 99u);
    ASSERT_EQ(dg_quad_geometry_data(&data, sizeof(data), 512, 1024), 1);
    EXPECT_EQ(data.triangles[0], 0u);
    EXPECT_EQ(data.triangles[5], 3u);
    EXPECT_EQ(data.triangles[3071], 2047u);
    EXPECT_EQ(data.strip[0], 0);
    EXPECT_EQ(data.strip[6141], 4095);
    EXPECT_EQ(data.padding, 0u);
    for (unsigned i = 0; i < 4; ++i) {
        for (unsigned j = 0; j < 6; ++j)
            EXPECT_FLOAT_EQ(data.rect[i][j], j < 2 ? float((i >> j) & 1) : 1.0f);
        for (unsigned j = 0; j < 8; ++j)
            EXPECT_FLOAT_EQ(data.sprite[i][j], j < 4 ? float((i >> (j & 1)) & 1) : 1.0f);
    }
}

extern "C" unsigned dg_sprite_strip(unsigned short*, unsigned, unsigned);
extern "C" void dg_quad_vertices(void*, const void*, const void*, int);

TEST(DCanvas, SpriteStripConnectorsPreserveWindingAndRespectCapacity) {
    unsigned short indices[11] = {99};
    indices[10] = 77;
    EXPECT_EQ(dg_sprite_strip(indices, 9, 2), 0u);
    EXPECT_EQ(indices[0], 99);
    EXPECT_EQ(dg_sprite_strip(indices, 10, 16385), 0u);
    ASSERT_EQ(dg_sprite_strip(indices, 10, 2), 10u);
    const unsigned short expected[] = {0,1,2,3,3,4,4,5,6,7,77};
    for (unsigned i = 0; i < 11; ++i) EXPECT_EQ(indices[i], expected[i]);
}

TEST(DCanvas, RectBatchPreservesColorAndLocalUV) {
    float output[4][8]{};
    const float rect[] = {10, 5, 20, 10, 40, 20};
    const float color[] = {1, 0, 0.25f, 0.5f};
    dg_quad_vertices(output, rect, color, 0);
    for (unsigned i = 0; i < 4; ++i) {
        EXPECT_FLOAT_EQ(output[i][0], (i & 1) ? 0.5f : -0.5f);
        EXPECT_FLOAT_EQ(output[i][1], (i & 2) ? -0.5f : 0.5f);
        for (unsigned c = 0; c < 4; ++c) EXPECT_FLOAT_EQ(output[i][2+c], color[c]);
        EXPECT_FLOAT_EQ(output[i][6], float(i & 1));
        EXPECT_FLOAT_EQ(output[i][7], float(i >> 1));
    }
}

extern "C" int dg_sprite_triangle(void*, const void*, const void*, const void*, const void*);

TEST(DCanvas, TexturedTriangleRetainsClipWAndIndependentUvs) {
    struct Block {
        float rows[16], uv[4], tint[4];
        unsigned mode, padding[3];
    } result{};
    static_assert(sizeof(Block) == 112);
    const float matrix[] = {2,0,0,1, 0,3,0,-1, 0,0,1,0, 0.5f,0.25f,0,1};
    const float points[] = {0,0, 1,0, 0,2};
    const float uv[] = {0.1f,0.2f, 0.4f,0.5f, 0.7f,0.8f};
    const float tint[] = {1,0,0,0.75f};
    EXPECT_FALSE(dg_sprite_triangle(nullptr, matrix, points, uv, tint));
    ASSERT_TRUE(dg_sprite_triangle(&result, matrix, points, uv, tint));
    EXPECT_EQ(result.mode, 2u);
    EXPECT_FLOAT_EQ(result.rows[3], 1);
    EXPECT_FLOAT_EQ(result.rows[4], 3);
    EXPECT_FLOAT_EQ(result.rows[7], 1.5f);
    EXPECT_FLOAT_EQ(result.rows[9], 5);
    EXPECT_FLOAT_EQ(result.rows[11], 1.5f);
    EXPECT_FLOAT_EQ(result.uv[2], 0.4f);
    EXPECT_FLOAT_EQ(result.rows[12], 0.7f);
    EXPECT_FLOAT_EQ(result.rows[13], 0.8f);
    EXPECT_FLOAT_EQ(result.tint[3], 0.75f);
}

extern "C" unsigned dg_grid_extend(const void*, const void*, unsigned, unsigned);

TEST(DCanvas, ClonerInstancesRequireContiguousPlacementAndIdenticalDrawConstants) {
    Artifact::ClonerSpriteDraw base{};
    base.constants.firstPlacement = 7;
    auto next = base;
    next.constants.firstPlacement = 8;
    EXPECT_EQ(dg_grid_extend(&base, &next, 1, 9), 2u);
    EXPECT_EQ(dg_grid_extend(&base, &next, 1, 7), 0u);
    next.constants.firstPlacement = 9;
    EXPECT_EQ(dg_grid_extend(&base, &next, 1, 9), 0u);
    EXPECT_EQ(dg_grid_extend(&base, &next, 2, 9), 3u);
    next.constants.opacity = 0.5f;
    EXPECT_EQ(dg_grid_extend(&base, &next, 2, 9), 0u);
    next.constants.opacity = base.constants.opacity;
    next.constants.localY = 42.0f;
    EXPECT_EQ(dg_grid_extend(&base, &next, 2, 9), 0u);
    next.constants.localY = base.constants.localY;
    base.mat.row0.x = 1.0f;
    next.mat.row0.x = 2.0f;
    EXPECT_EQ(dg_grid_extend(&base, &next, 2, 9), 0u);
    base.constants.firstPlacement = 0xffffffffu;
    next = base;
    next.constants.firstPlacement = 0;
    EXPECT_EQ(dg_grid_extend(&base, &next, 1, 0xffffffffu), 0u);
}

extern "C" int dg_grid_pack(const void*, unsigned long long, unsigned, void*, unsigned);

TEST(DCanvas, PlacementChunksPreserveBaseAndGlobalCloneIndices) {
    Artifact::ClonerGridDispatchParams p{};
    p.columns = p.candidateCount = 257;
    p.outputOffset = 2;
    p.outputCapacity = 260;
    p.distributionParamX = 2;
    p.modifierScaleX = 3;
    p.modifierScaleY = 4;
    Artifact::ClonerGridPlacementRecord records[2]{};
    constexpr auto bytes = 260ull * sizeof(records[0]);
    ASSERT_TRUE(dg_grid_pack(&p, bytes, 0, records, 2));
    EXPECT_EQ(records[0].cloneIndex, 0xffffffffu);
    EXPECT_EQ(records[0].valid, 1u);
    EXPECT_FLOAT_EQ(records[0].localScaleX, 1);
    EXPECT_FLOAT_EQ(records[1].offsetX, 2);
    ASSERT_TRUE(dg_grid_pack(&p, bytes, 256, records, 2));
    EXPECT_EQ(records[0].cloneIndex, 255u);
    EXPECT_EQ(records[1].cloneIndex, 256u);
    EXPECT_FLOAT_EQ(records[1].offsetX, 514);
    EXPECT_FLOAT_EQ(records[1].localScaleY, 4);
    EXPECT_FALSE(dg_grid_pack(&p, bytes, 257, records, 2));
    EXPECT_FALSE(dg_grid_pack(&p, bytes - 1, 0, records, 1));
    EXPECT_EQ(records[0].cloneIndex, 255u);
}

TEST(DCanvas, RadialPlacementRotatesTranslationBeforeAddingModifierRotation) {
    Artifact::ClonerGridDispatchParams p{};
    p.columns = p.candidateCount = 2;
    p.depth = 1;
    p.outputCapacity = 3;
    p.distributionParamX = 10;
    p.distributionParamZ = 90;
    p.modifierTranslationX = 2;
    p.modifierRotationDegrees = 30;
    Artifact::ClonerGridPlacementRecord records[2]{};
    ASSERT_TRUE(dg_grid_pack(&p, 96, 1, records, 2));
    EXPECT_FLOAT_EQ(records[0].offsetX, 12);
    EXPECT_NEAR(records[1].offsetX, 0, 1e-5);
    EXPECT_NEAR(records[1].offsetY, 12, 1e-5);
    EXPECT_FLOAT_EQ(records[1].rotationDegrees, 120);
}

TEST(DCanvas, GridPlacementCentersEachAxisAndWrapsRows) {
    Artifact::ClonerGridDispatchParams p{};
    p.columns = p.rows = p.depth = 2;
    p.candidateCount = 8;
    p.outputCapacity = 9;
    p.spacingX = 2;
    p.spacingY = 4;
    p.spacingZ = 6;
    Artifact::ClonerGridPlacementRecord records[2]{};
    ASSERT_TRUE(dg_grid_pack(&p, 288, 4, records, 2));
    EXPECT_FLOAT_EQ(records[0].offsetX, 1);
    EXPECT_FLOAT_EQ(records[0].offsetY, 2);
    EXPECT_FLOAT_EQ(records[0].offsetZ, -3);
    EXPECT_FLOAT_EQ(records[1].offsetX, -1);
    EXPECT_FLOAT_EQ(records[1].offsetY, -2);
    EXPECT_FLOAT_EQ(records[1].offsetZ, 3);
}

TEST(DCanvas, EmptyComputeCommandsStayInertAcrossPacketCopies) {
    ArtifactCore::ComputeCommand empty;
    auto copy = empty;
    auto moved = std::move(copy);
    empty = moved;
    EXPECT_FALSE(empty);
    EXPECT_FALSE(copy);
    EXPECT_FALSE(moved);
    EXPECT_FALSE(empty.record(nullptr, nullptr, 0));
}

TEST(DCanvas, ComputeDispatchHandlesEdgesWithoutUnsignedWrap) {
    const auto groups = ArtifactCore::ComputeExecutor::makeDispatchAttribs(
        std::numeric_limits<unsigned>::max(), 17, 3, 8, 8, 2);
    EXPECT_EQ(groups.x, 536870912u);
    EXPECT_EQ(groups.y, 3u);
    EXPECT_EQ(groups.z, 2u);
    const auto empty = ArtifactCore::ComputeExecutor::makeDispatchAttribs(0, 8, 1, 8, 0, 1);
    EXPECT_EQ(empty.x, 0u);
    EXPECT_EQ(empty.y, 0u);
    EXPECT_EQ(empty.z, 1u);
}

TEST(DCanvas, ComputePipelineUsesDeclaredBindingCountAndRates) {
    using Rate = ArtifactCore::ComputeBindingRate;
    static constexpr ArtifactCore::ComputeBinding bindings[]{
        {"Params", Rate::Static}, {"Source", Rate::Mutable}, {"Target"}};
    ArtifactCore::ComputePipelineDesc desc;
    desc.setBindings(bindings);
    EXPECT_EQ(desc.bindingCount, 3u);
    EXPECT_EQ(desc.bindings[0].rate, Rate::Static);
    EXPECT_EQ(desc.bindings[1].rate, Rate::Mutable);
    EXPECT_EQ(desc.bindings[2].rate, Rate::Dynamic);
}


extern "C" std::uint64_t dg_canvas_frames();
#ifdef ARTIFACT_TEST_CANVAS_VK
extern "C" std::uint64_t dg_vk_direct_lists();
#endif
#ifdef ARTIFACT_D_CANVAS_BOTH
extern "C" std::uint64_t dg_vk_canvas_frames();
#endif

static std::uint64_t canvasFrames() {
#ifdef ARTIFACT_D_CANVAS_BOTH
    if (qEnvironmentVariable("ARTIFACT_RENDER_BACKEND") == QStringLiteral("vk"))
        return dg_vk_canvas_frames();
#endif
    return dg_canvas_frames();
}

TEST(DCanvas, RendererDrawsAndReleases) {
    const auto initial = canvasFrames();
#ifdef ARTIFACT_TEST_CANVAS_VK
    const auto submitted = dg_vk_direct_lists();
#endif
    for (int width : {257, 17}) {
        Artifact::OffscreenRenderer2D renderer;
        renderer.resize(width, 19);
        renderer.renderStart();
        QImage source(11, 7, QImage::Format_ARGB32_Premultiplied);
        source.fill(0x80402010u);
        renderer.drawImage(-2, 1, source);
        renderer.drawImage(-2, 1, source);
        auto image = renderer.toImage();
        ASSERT_EQ(image.width(), width);
        EXPECT_EQ(image.pixel(0, 1), 0xc0603018u);
        EXPECT_EQ(image.pixel(8, 7), 0xc0603018u);
        EXPECT_EQ(image.pixel(9, 7), 0u);
        renderer.resize(23, 13);
        renderer.drawImage(2, 0, source);
        EXPECT_EQ(renderer.toImage().pixel(2, 0), 0x80402010u);
    }
    EXPECT_EQ(canvasFrames()-initial, 6u);
#ifdef ARTIFACT_TEST_CANVAS_VK
    // Each composite submits once, even on first use and after resize.
#ifdef ARTIFACT_D_CANVAS_BOTH
    const auto backend = qEnvironmentVariable("ARTIFACT_RENDER_BACKEND");
    const bool vulkan = backend == QStringLiteral("vk") || backend == QStringLiteral("vulkan");
    EXPECT_EQ(dg_vk_direct_lists() - submitted, vulkan ? 6u : 0u);
#else
    EXPECT_EQ(dg_vk_direct_lists() - submitted, 6u);
#endif
#endif
}

TEST(DCanvas, SecondRendererUsesExistingPathAndCanAcquireAfterRelease) {
    Artifact::OffscreenRenderer2D primary, secondary;
    primary.resize(65, 37);
    secondary.resize(65, 37);
    QImage source(71, 41, QImage::Format_ARGB32_Premultiplied);
    for (int y = 0; y < source.height(); ++y) {
        for (int x = 0; x < source.width(); ++x) {
            source.setPixel(x, y, qPremultiply(qRgba(x * 3, y * 5, 137, (x + 7 * y) & 255)));
        }
    }
    const auto before = canvasFrames();
    for (int offset : {-3, 0, 11}) {
        primary.drawImage(offset, -2, source);
        secondary.drawImage(offset, -2, source);
        EXPECT_TRUE(primary.toImage() == secondary.toImage());
    }
    EXPECT_EQ(canvasFrames()-before, 3u);
    primary.resize(0, 0);
    secondary.resize(31, 17);
    secondary.drawImage(0, 0, source);
    EXPECT_EQ(canvasFrames()-before, 4u);
}

extern "C" std::uint64_t dg_upload_extent(unsigned, unsigned, unsigned, unsigned,
                                           unsigned, std::uint64_t, std::uint64_t);
extern "C" int dg_canvas_span(unsigned char*, std::size_t, const unsigned char*,
                              std::size_t, unsigned, unsigned, unsigned);

TEST(DCanvas, UploadExtentChecksPaddedAndCompressedRows) {
    EXPECT_EQ(dg_upload_extent(3, 2, 1, 1, 4, 16, 28), 28u);
    EXPECT_EQ(dg_upload_extent(3, 2, 1, 1, 4, 16, 27), 0u);
    EXPECT_EQ(dg_upload_extent(9, 7, 4, 4, 16, 64, 112), 112u);
    EXPECT_EQ(dg_upload_extent(9, 7, 4, 4, 16, 47, 112), 0u);
    constexpr auto max = std::numeric_limits<std::uint64_t>::max();
    EXPECT_EQ(dg_upload_extent(1, 3, 1, 1, 4, max, max), 0u);
    EXPECT_EQ(dg_upload_extent(1, 1, 0, 1, 4, 4, 4), 0u);
}

TEST(DCanvas, CpuSpanBlendsWithoutTouchingRowPadding) {
    std::uint32_t pixels[]{0, 0, 0xdeadbeefu, 0, 0, 0xabcdef01u};
    auto* target = reinterpret_cast<unsigned char*>(pixels);
    ASSERT_TRUE(dg_canvas_span(target, 12, nullptr, 0, 2, 2, 0x80402010u));
    ASSERT_TRUE(dg_canvas_span(target, 12, nullptr, 0, 2, 2, 0x80402010u));
    for (int i : {0, 1, 3, 4}) EXPECT_EQ(pixels[i], 0xc0603018u);
    EXPECT_EQ(pixels[2], 0xdeadbeefu);
    EXPECT_EQ(pixels[5], 0xabcdef01u);
    EXPECT_FALSE(dg_canvas_span(target, 4, nullptr, 0, 2, 2, 0u));
}

TEST(DCanvas, UploadPlanReusesOnlyRetiredPagesAndRespectsPitch) {
    const std::uint64_t capacity[]{1024, 512, 256};
    const std::uint64_t retire[]{9, 3, 1};
    Artifact::UploadPlan plan{};
    // Three 4-byte pixels per row. The source has four padding bytes.
    EXPECT_FALSE(Artifact::dg_upload_plan(1, 3, 2, 28, 16, 28,
                                          capacity, retire, 3, 2, &plan));
    ASSERT_TRUE(Artifact::dg_upload_plan(1, 3, 2, 28, 16, 28,
                                         capacity, retire, 3, 3, &plan));
    EXPECT_EQ(plan.pitch, 256u);
    EXPECT_EQ(plan.rowBytes, 12u);
    EXPECT_EQ(plan.slot, 1u);
    unsigned char source[28]{};
    source[0] = 1;
    source[12] = 99;
    source[16] = 2;
    source[27] = 3;
    unsigned char packed[512]{};
    ASSERT_TRUE(Artifact::dg_upload_pack(&plan, source, 16, 28, packed, sizeof(packed)));
    EXPECT_EQ(packed[0], 1);
    EXPECT_EQ(packed[12], 0);
    EXPECT_EQ(packed[256], 2);
    EXPECT_EQ(packed[267], 3);
    EXPECT_FALSE(Artifact::dg_upload_pack(&plan, source, 16, 27, packed, sizeof(packed)));
    EXPECT_FALSE(Artifact::dg_upload_pack(&plan, source, 16, 28, packed, 511));

    ASSERT_TRUE(Artifact::dg_upload_plan(2, 3, 2, 28, 16, 28,
                                         capacity, retire, 3, 3, &plan));
    EXPECT_EQ(plan.pitch, 12u);
    EXPECT_EQ(plan.slot, 2u);
    ASSERT_TRUE(Artifact::dg_upload_pack(&plan, source, 16, 28, packed, 24));
    EXPECT_EQ(packed[12], 2);
    EXPECT_EQ(packed[23], 3);
    EXPECT_FALSE(Artifact::dg_upload_plan(2, 3, 2, 0, 16, 28,
                                          capacity, retire, 3, 9, &plan));
}

namespace {
struct UploadTrace {
    int steps = 0;
    int phase = 0;
    bool failEnd = false;
    unsigned resets = 0, submits = 0, waits = 0, destroyed = 0;
    VkResult submitResult = VK_SUCCESS;
    VkResult fenceStatus = VK_NOT_READY;
    VkBuffer source = VK_NULL_HANDLE;
    VkImage image = VK_NULL_HANDLE;
};

VKAPI_ATTR void VKAPI_CALL traceUploadCopy(VkCommandBuffer commands, VkBuffer buffer,
    VkImage image, VkImageLayout layout, std::uint32_t count, const VkBufferImageCopy* regions)
{
    auto& trace = *reinterpret_cast<UploadTrace*>(commands);
    EXPECT_EQ(trace.steps++, 1);
    EXPECT_EQ(buffer, trace.source);
    EXPECT_EQ(image, trace.image);
    EXPECT_EQ(layout, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL);
    ASSERT_EQ(count, 1u);
    ASSERT_NE(regions, nullptr);
    EXPECT_EQ(regions->bufferOffset, 0u);
    EXPECT_EQ(regions->bufferRowLength, 0u);
    EXPECT_EQ(regions->imageSubresource.aspectMask, VK_IMAGE_ASPECT_COLOR_BIT);
    EXPECT_EQ(regions->imageSubresource.layerCount, 1u);
    EXPECT_EQ(regions->imageExtent.width, 17u);
    EXPECT_EQ(regions->imageExtent.height, 9u);
    EXPECT_EQ(regions->imageExtent.depth, 1u);
}

VKAPI_ATTR void VKAPI_CALL traceUploadBarrier(VkCommandBuffer commands,
    VkPipelineStageFlags src, VkPipelineStageFlags dst, VkDependencyFlags,
    std::uint32_t, const VkMemoryBarrier*, std::uint32_t, const VkBufferMemoryBarrier*,
    std::uint32_t count, const VkImageMemoryBarrier* barriers)
{
    auto& trace = *reinterpret_cast<UploadTrace*>(commands);
    ASSERT_EQ(count, 1u);
    ASSERT_NE(barriers, nullptr);
    if (!trace.steps) {
        ++trace.steps;
        EXPECT_EQ(src, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT);
        EXPECT_EQ(dst, VK_PIPELINE_STAGE_TRANSFER_BIT);
        EXPECT_EQ(barriers->srcAccessMask, 0u);
        EXPECT_EQ(barriers->dstAccessMask, VK_ACCESS_TRANSFER_WRITE_BIT);
        EXPECT_EQ(barriers->oldLayout, VK_IMAGE_LAYOUT_UNDEFINED);
        EXPECT_EQ(barriers->newLayout, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL);
        EXPECT_EQ(barriers->image, trace.image);
        return;
    }
    EXPECT_EQ(trace.steps++, 2);
    EXPECT_EQ(src, VK_PIPELINE_STAGE_TRANSFER_BIT);
    EXPECT_EQ(dst, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT);
    EXPECT_EQ(barriers->sType, VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER);
    EXPECT_EQ(barriers->image, trace.image);
    EXPECT_EQ(barriers->srcAccessMask, VK_ACCESS_TRANSFER_WRITE_BIT);
    EXPECT_EQ(barriers->dstAccessMask, VK_ACCESS_SHADER_READ_BIT);
    EXPECT_EQ(barriers->oldLayout, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL);
    EXPECT_EQ(barriers->newLayout, VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL);
    EXPECT_EQ(barriers->srcQueueFamilyIndex, VK_QUEUE_FAMILY_IGNORED);
    EXPECT_EQ(barriers->dstQueueFamilyIndex, VK_QUEUE_FAMILY_IGNORED);
    EXPECT_EQ(barriers->subresourceRange.levelCount, 1u);
    EXPECT_EQ(barriers->subresourceRange.layerCount, 1u);
}
} // namespace

TEST(DCanvas, VulkanUploadRecordsCopyAndReadBarrierInOrder) {
    UploadTrace trace;
    trace.source = reinterpret_cast<VkBuffer>(&trace.source);
    trace.image = reinterpret_cast<VkImage>(&trace.image);
    const auto commands = reinterpret_cast<VkCommandBuffer>(&trace);
    const std::uint64_t capacity = 4096, retire = 0;
    Artifact::UploadPlan plan{};
    ASSERT_TRUE(Artifact::dg_upload_plan(2, 17, 9, 28, 68, 612,
                                         &capacity, &retire, 1, 0, &plan));
    EXPECT_FALSE(Artifact::dg_upload_vk(traceUploadCopy, nullptr, commands,
                                        trace.source, trace.image, &plan));
    EXPECT_EQ(trace.steps, 0);
    ASSERT_TRUE(Artifact::dg_upload_vk(traceUploadCopy, traceUploadBarrier, commands,
                                       trace.source, trace.image, &plan));
    EXPECT_EQ(trace.steps, 3);
}

namespace {
struct PageTrace {
    unsigned cleanup = 0;
    bool failMap = false;
    unsigned allocated = 0;
    unsigned views = 0;
    bool failView = false;
    unsigned expectedWidth = 17;
};
PageTrace& pageTrace(VkDevice d) { return *reinterpret_cast<PageTrace*>(d); }

VKAPI_ATTR VkResult VKAPI_CALL mockCreate(VkDevice d, const VkBufferCreateInfo* info,
    const VkAllocationCallbacks*, VkBuffer* result) {
    EXPECT_EQ(info->sType, VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO);
    EXPECT_EQ(info->usage, VK_BUFFER_USAGE_TRANSFER_SRC_BIT);
    EXPECT_EQ(info->size, 512u);
    EXPECT_EQ(info->sharingMode, VK_SHARING_MODE_EXCLUSIVE);
    *result = reinterpret_cast<VkBuffer>(d);
    return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL mockRequirements(VkDevice, VkBuffer, VkMemoryRequirements* req) {
    *req = {1024, 256, 0x82};
}
VKAPI_ATTR VkResult VKAPI_CALL mockAllocate(VkDevice d, const VkMemoryAllocateInfo* info,
    const VkAllocationCallbacks*, VkDeviceMemory* result) {
    EXPECT_EQ(info->sType, VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO);
    EXPECT_EQ(info->allocationSize, 1024u);
    EXPECT_EQ(info->memoryTypeIndex, 7u);
    ++pageTrace(d).allocated;
    *result = reinterpret_cast<VkDeviceMemory>(d);
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL mockBind(VkDevice, VkBuffer, VkDeviceMemory, VkDeviceSize offset) {
    EXPECT_EQ(offset, 0u);
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL mockMap(VkDevice d, VkDeviceMemory, VkDeviceSize offset,
    VkDeviceSize size, VkMemoryMapFlags, void** result) {
    EXPECT_EQ(offset, 0u);
    EXPECT_EQ(size, 512u);
    if (pageTrace(d).failMap) return VK_ERROR_MEMORY_MAP_FAILED;
    *result = d;
    return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL mockUnmap(VkDevice d, VkDeviceMemory) {
    auto& n = pageTrace(d).cleanup;
    n = n * 10 + 1;
}
VKAPI_ATTR void VKAPI_CALL mockDestroy(VkDevice d, VkBuffer, const VkAllocationCallbacks*) {
    auto& n = pageTrace(d).cleanup;
    n = n * 10 + 2;
}
VKAPI_ATTR void VKAPI_CALL mockFree(VkDevice d, VkDeviceMemory, const VkAllocationCallbacks*) {
    auto& n = pageTrace(d).cleanup;
    n = n * 10 + 3;
}
VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL pageProc(VkDevice, const char* name) {
    if (!std::strcmp(name, "vkCreateBuffer")) return reinterpret_cast<PFN_vkVoidFunction>(mockCreate);
    if (!std::strcmp(name, "vkGetBufferMemoryRequirements")) return reinterpret_cast<PFN_vkVoidFunction>(mockRequirements);
    if (!std::strcmp(name, "vkAllocateMemory")) return reinterpret_cast<PFN_vkVoidFunction>(mockAllocate);
    if (!std::strcmp(name, "vkBindBufferMemory")) return reinterpret_cast<PFN_vkVoidFunction>(mockBind);
    if (!std::strcmp(name, "vkMapMemory")) return reinterpret_cast<PFN_vkVoidFunction>(mockMap);
    if (!std::strcmp(name, "vkUnmapMemory")) return reinterpret_cast<PFN_vkVoidFunction>(mockUnmap);
    if (!std::strcmp(name, "vkDestroyBuffer")) return reinterpret_cast<PFN_vkVoidFunction>(mockDestroy);
    if (!std::strcmp(name, "vkFreeMemory")) return reinterpret_cast<PFN_vkVoidFunction>(mockFree);
    return nullptr;
}
} // namespace

TEST(DCanvas, VulkanPageReleasesOnlyAcquiredResources) {
    PageTrace trace;
    auto d = reinterpret_cast<VkDevice>(&trace);
    Artifact::VulkanUploadPage page{};
    EXPECT_FALSE(Artifact::dg_upload_vk_page(pageProc, d, 1, 512, &page));
    EXPECT_EQ(trace.cleanup, 2u);
    EXPECT_EQ(trace.allocated, 0u);
    trace.cleanup = 0;
    trace.failMap = true;
    EXPECT_FALSE(Artifact::dg_upload_vk_page(pageProc, d, 0x81, 512, &page));
    EXPECT_EQ(trace.cleanup, 23u);
    EXPECT_FALSE(page.device);
    trace.cleanup = 0;
    trace.failMap = false;
    ASSERT_TRUE(Artifact::dg_upload_vk_page(pageProc, d, 0x81, 512, &page));
    EXPECT_EQ(page.mapped, static_cast<void*>(&trace));
    EXPECT_FALSE(Artifact::dg_upload_vk_page(pageProc, d, 0x81, 512, &page));
    EXPECT_EQ(trace.cleanup, 0u);
    Artifact::dg_upload_vk_drop(&page);
    Artifact::dg_upload_vk_drop(&page);
    EXPECT_EQ(trace.cleanup, 123u);
    EXPECT_FALSE(page.buffer);
    EXPECT_FALSE(page.mapped);
}

namespace {
VKAPI_ATTR VkResult VKAPI_CALL traceResetPool(VkDevice device, VkCommandPool pool,
                                               VkCommandPoolResetFlags flags) {
    auto& t = *reinterpret_cast<UploadTrace*>(device);
    EXPECT_EQ(pool, reinterpret_cast<VkCommandPool>(device));
    EXPECT_EQ(flags, 0u);
    t.phase = 1;
    t.steps = 0;
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL traceBeginCmd(VkCommandBuffer cmd, const VkCommandBufferBeginInfo* info) {
    auto& t = *reinterpret_cast<UploadTrace*>(cmd);
    EXPECT_EQ(t.phase++, 1);
    EXPECT_EQ(info->sType, VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO);
    EXPECT_EQ(info->flags, VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT);
    EXPECT_EQ(info->pInheritanceInfo, nullptr);
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL traceEndCmd(VkCommandBuffer cmd) {
    auto& t = *reinterpret_cast<UploadTrace*>(cmd);
    EXPECT_EQ(t.phase++, 2);
    EXPECT_EQ(t.steps, 3);
    return t.failEnd ? VK_ERROR_OUT_OF_HOST_MEMORY : VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL traceDropPool(VkDevice device, VkCommandPool,
                                         const VkAllocationCallbacks*) {
    auto& t = *reinterpret_cast<UploadTrace*>(device);
    EXPECT_EQ(t.phase++, 3);
}
VKAPI_ATTR VkResult VKAPI_CALL traceFenceReset(VkDevice device, std::uint32_t count,
                                                const VkFence* fences) {
    auto& t = *reinterpret_cast<UploadTrace*>(device);
    EXPECT_EQ(count, 1u);
    EXPECT_EQ(*fences, reinterpret_cast<VkFence>(device));
    ++t.resets;
    t.fenceStatus = VK_NOT_READY;
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL traceSubmit(VkQueue queue, std::uint32_t count,
                                            const VkSubmitInfo* info, VkFence fence) {
    auto& t = *reinterpret_cast<UploadTrace*>(queue);
    EXPECT_EQ(count, 1u);
    EXPECT_EQ(info->sType, VK_STRUCTURE_TYPE_SUBMIT_INFO);
    EXPECT_EQ(info->pNext, nullptr);
    EXPECT_EQ(info->waitSemaphoreCount, 0u);
    EXPECT_EQ(info->signalSemaphoreCount, 0u);
    EXPECT_EQ(info->commandBufferCount, 1u);
    EXPECT_EQ(*info->pCommandBuffers, reinterpret_cast<VkCommandBuffer>(queue));
    EXPECT_EQ(fence, reinterpret_cast<VkFence>(queue));
    EXPECT_EQ(t.phase, 3);
    EXPECT_EQ(++t.submits, t.resets);
    return t.submitResult;
}
VKAPI_ATTR VkResult VKAPI_CALL traceFenceStatus(VkDevice device, VkFence fence) {
    EXPECT_EQ(fence, reinterpret_cast<VkFence>(device));
    return reinterpret_cast<UploadTrace*>(device)->fenceStatus;
}
VKAPI_ATTR VkResult VKAPI_CALL traceFenceWait(VkDevice device, std::uint32_t count,
    const VkFence* fences, VkBool32 all, std::uint64_t timeout) {
    EXPECT_EQ(count, 1u);
    EXPECT_EQ(*fences, reinterpret_cast<VkFence>(device));
    EXPECT_EQ(all, VK_TRUE);
    EXPECT_EQ(timeout, std::numeric_limits<std::uint64_t>::max());
    ++reinterpret_cast<UploadTrace*>(device)->waits;
    return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL traceFenceDrop(VkDevice device, VkFence fence,
                                          const VkAllocationCallbacks*) {
    EXPECT_EQ(fence, reinterpret_cast<VkFence>(device));
    ++reinterpret_cast<UploadTrace*>(device)->destroyed;
}
VKAPI_ATTR VkResult VKAPI_CALL traceReadMarker(VkQueue queue, std::uint32_t count,
                                               const VkSubmitInfo* info, VkFence fence) {
    auto& t = *reinterpret_cast<UploadTrace*>(queue);
    EXPECT_EQ(count, 0u);
    EXPECT_EQ(info, nullptr);
    EXPECT_EQ(fence, reinterpret_cast<VkFence>(queue));
    EXPECT_EQ(++t.submits, t.resets);
    return t.submitResult;
}
} // namespace

TEST(DCanvas, VulkanLastReadFenceOnlyReleasesSlotsCoveredByItsSubmission) {
    UploadTrace t;
    const auto queue = reinterpret_cast<VkQueue>(&t);
    Artifact::VulkanImageRetirement r{reinterpret_cast<VkDevice>(&t),
        reinterpret_cast<VkFence>(&t), traceFenceDrop, traceReadMarker, traceFenceStatus, traceFenceReset};
    EXPECT_EQ(Artifact::dg_vk_retire_submit(&r, queue, 0), 0);
    EXPECT_EQ(Artifact::dg_vk_retire_submit(&r, queue, 256), 0);
    ASSERT_EQ(Artifact::dg_vk_retire_submit(&r, queue, 0x81), 1);
    EXPECT_EQ(Artifact::dg_vk_retire_collect(&r), 0);
    EXPECT_EQ(Artifact::dg_vk_retire_submit(&r, queue, 0x04), 0);
    EXPECT_EQ(t.resets, 1u);
    EXPECT_EQ(r.pending, 0x81u);
    t.fenceStatus = VK_SUCCESS;
    EXPECT_EQ(Artifact::dg_vk_retire_collect(&r), 0x81);
    EXPECT_EQ(Artifact::dg_vk_retire_collect(&r), 0);
    t.submitResult = VK_ERROR_OUT_OF_HOST_MEMORY;
    EXPECT_EQ(Artifact::dg_vk_retire_submit(&r, queue, 0x04), 0);
    EXPECT_EQ(r.pending, 0u);
    t.submitResult = VK_SUCCESS;
    ASSERT_EQ(Artifact::dg_vk_retire_submit(&r, queue, 0x04), 1);
    EXPECT_EQ(Artifact::dg_vk_retire_collect(&r), 0);
    t.fenceStatus = VK_ERROR_DEVICE_LOST;
    EXPECT_EQ(Artifact::dg_vk_retire_collect(&r), -1);
    EXPECT_EQ(r.pending, 0x04u);
    EXPECT_EQ(t.submits, 3u);
    Artifact::dg_vk_retire_drop(&r);
    Artifact::dg_vk_retire_drop(&r);
    EXPECT_EQ(t.destroyed, 1u);
}

TEST(DCanvas, VulkanUploadFenceProtectsReuseAndFailedSubmissions) {
    UploadTrace t;
    t.source = reinterpret_cast<VkBuffer>(&t.source);
    t.image = reinterpret_cast<VkImage>(&t.image);
    const auto queue = reinterpret_cast<VkQueue>(&t);
    Artifact::VulkanUploadCommands c{
        reinterpret_cast<VkDevice>(&t), reinterpret_cast<VkCommandPool>(&t),
        reinterpret_cast<VkCommandBuffer>(&t), traceDropPool, traceResetPool,
        traceBeginCmd, traceEndCmd, traceUploadCopy, traceUploadBarrier,
        reinterpret_cast<VkFence>(&t), traceFenceDrop, traceSubmit, traceFenceStatus,
        traceFenceReset, traceFenceWait};
    Artifact::UploadPlan plan{17, 9, 28, 68, 68, 0, 2, 0};
    const auto record = [&] { return Artifact::dg_vk_commands_copy(&c, t.source, t.image, &plan); };
    EXPECT_FALSE(Artifact::dg_vk_commands_submit(&c, queue));
    ASSERT_TRUE(record());
    ASSERT_EQ(Artifact::dg_vk_commands_submit(&c, queue), 1);
    EXPECT_FALSE(Artifact::dg_vk_commands_ready(&c));
    EXPECT_FALSE(record());
    EXPECT_FALSE(Artifact::dg_vk_commands_submit(&c, queue));
    EXPECT_EQ(t.resets, 1u);
    EXPECT_EQ(t.waits, 0u);
    t.fenceStatus = VK_SUCCESS;
    EXPECT_TRUE(Artifact::dg_vk_commands_ready(&c));
    ASSERT_TRUE(record());
    t.submitResult = VK_ERROR_OUT_OF_HOST_MEMORY;
    EXPECT_EQ(Artifact::dg_vk_commands_submit(&c, queue), 0);
    EXPECT_TRUE(Artifact::dg_vk_commands_ready(&c));
    EXPECT_FALSE(Artifact::dg_vk_commands_submit(&c, queue));
    t.submitResult = VK_SUCCESS;
    ASSERT_TRUE(record());
    ASSERT_EQ(Artifact::dg_vk_commands_submit(&c, queue), 1);
    EXPECT_TRUE(Artifact::dg_vk_commands_drain(&c));
    EXPECT_TRUE(Artifact::dg_vk_commands_drain(&c));
    EXPECT_EQ(t.waits, 1u);
    ASSERT_TRUE(record());
    t.submitResult = VK_ERROR_DEVICE_LOST;
    EXPECT_EQ(Artifact::dg_vk_commands_submit(&c, queue), -1);
    EXPECT_EQ(Artifact::dg_vk_commands_ready(&c), -1);
    EXPECT_FALSE(record());
    EXPECT_FALSE(Artifact::dg_vk_commands_drain(&c));
    EXPECT_EQ(t.submits, 4u);
    Artifact::dg_vk_commands_drop(&c);
    Artifact::dg_vk_commands_drop(&c);
    EXPECT_EQ(t.destroyed, 1u);
    EXPECT_EQ(t.phase, 4);
}

TEST(DCanvas, VulkanCommandsDiscardFailedRecordingAndResetBeforeReuse) {
    UploadTrace t;
    t.source = reinterpret_cast<VkBuffer>(&t.source);
    t.image = reinterpret_cast<VkImage>(&t.image);
    Artifact::VulkanUploadCommands c{
        reinterpret_cast<VkDevice>(&t), reinterpret_cast<VkCommandPool>(&t),
        reinterpret_cast<VkCommandBuffer>(&t), traceDropPool, traceResetPool,
        traceBeginCmd, traceEndCmd, traceUploadCopy, traceUploadBarrier};
    Artifact::UploadPlan plan{17, 9, 28, 68, 68, 0, 2, 0};
    t.failEnd = true;
    EXPECT_FALSE(Artifact::dg_vk_commands_copy(&c, t.source, t.image, &plan));
    EXPECT_EQ(t.phase, 3);
    t.failEnd = false;
    EXPECT_EQ(Artifact::dg_vk_commands_copy(&c, t.source, t.image, &plan), c.cmd);
    Artifact::dg_vk_commands_drop(&c);
    Artifact::dg_vk_commands_drop(&c);
    EXPECT_EQ(t.phase, 4);
    EXPECT_FALSE(c.cmd);
}

namespace {
VKAPI_ATTR VkResult VKAPI_CALL mockCreateImage(VkDevice d, const VkImageCreateInfo* info,
    const VkAllocationCallbacks*, VkImage* image) {
    EXPECT_EQ(info->sType, VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO);
    EXPECT_EQ(info->imageType, VK_IMAGE_TYPE_2D);
    EXPECT_EQ(info->format, VK_FORMAT_B8G8R8A8_SRGB);
    EXPECT_EQ(info->extent.width, pageTrace(d).expectedWidth);
    EXPECT_EQ(info->extent.height, 9u);
    EXPECT_EQ(info->extent.depth, 1u);
    EXPECT_EQ(info->mipLevels, 1u);
    EXPECT_EQ(info->arrayLayers, 1u);
    EXPECT_EQ(info->samples, VK_SAMPLE_COUNT_1_BIT);
    EXPECT_EQ(info->usage, VK_IMAGE_USAGE_TRANSFER_SRC_BIT |
                          VK_IMAGE_USAGE_TRANSFER_DST_BIT | VK_IMAGE_USAGE_SAMPLED_BIT);
    EXPECT_EQ(info->initialLayout, VK_IMAGE_LAYOUT_UNDEFINED);
    *image = reinterpret_cast<VkImage>(d);
    return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL mockImageRequirements(VkDevice, VkImage, VkMemoryRequirements* req) {
    *req = {1024, 256, 0x82};
}
VKAPI_ATTR VkResult VKAPI_CALL mockImageBind(VkDevice, VkImage, VkDeviceMemory, VkDeviceSize offset) {
    EXPECT_EQ(offset, 0u);
    return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL mockDestroyImage(VkDevice d, VkImage, const VkAllocationCallbacks*) {
    auto& n = pageTrace(d).cleanup;
    n = n * 10 + 2;
}
VKAPI_ATTR VkResult VKAPI_CALL mockCacheView(VkDevice d, const VkImageViewCreateInfo* info,
    const VkAllocationCallbacks*, VkImageView* result) {
    EXPECT_EQ(info->sType, VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO);
    EXPECT_EQ(info->image, reinterpret_cast<VkImage>(d));
    EXPECT_EQ(info->viewType, VK_IMAGE_VIEW_TYPE_2D);
    EXPECT_EQ(info->format, VK_FORMAT_B8G8R8A8_SRGB);
    EXPECT_EQ(info->components.r, VK_COMPONENT_SWIZZLE_IDENTITY);
    EXPECT_EQ(info->components.g, VK_COMPONENT_SWIZZLE_IDENTITY);
    EXPECT_EQ(info->components.b, VK_COMPONENT_SWIZZLE_IDENTITY);
    EXPECT_EQ(info->components.a, VK_COMPONENT_SWIZZLE_IDENTITY);
    EXPECT_EQ(info->subresourceRange.aspectMask, VK_IMAGE_ASPECT_COLOR_BIT);
    EXPECT_EQ(info->subresourceRange.baseMipLevel, 0u);
    EXPECT_EQ(info->subresourceRange.levelCount, 1u);
    EXPECT_EQ(info->subresourceRange.baseArrayLayer, 0u);
    EXPECT_EQ(info->subresourceRange.layerCount, 1u);
    auto& t = pageTrace(d);
    if (t.failView) return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    ++t.views;
    *result = reinterpret_cast<VkImageView>(&t.views);
    return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL mockDropCacheView(VkDevice d, VkImageView view, const VkAllocationCallbacks*) {
    auto& t = pageTrace(d);
    EXPECT_EQ(view, reinterpret_cast<VkImageView>(&t.views));
    t.cleanup = t.cleanup * 10 + 1;
}
VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL imageProc(VkDevice d, const char* name) {
    if (!std::strcmp(name, "vkCreateImageView")) return reinterpret_cast<PFN_vkVoidFunction>(mockCacheView);
    if (!std::strcmp(name, "vkDestroyImageView")) return reinterpret_cast<PFN_vkVoidFunction>(mockDropCacheView);
    if (!std::strcmp(name, "vkCreateImage")) return reinterpret_cast<PFN_vkVoidFunction>(mockCreateImage);
    if (!std::strcmp(name, "vkGetImageMemoryRequirements")) return reinterpret_cast<PFN_vkVoidFunction>(mockImageRequirements);
    if (!std::strcmp(name, "vkBindImageMemory")) return reinterpret_cast<PFN_vkVoidFunction>(mockImageBind);
    if (!std::strcmp(name, "vkDestroyImage")) return reinterpret_cast<PFN_vkVoidFunction>(mockDestroyImage);
    return pageProc(d, name);
}
} // namespace

TEST(DCanvas, VulkanCacheImageReusesStorageAndRejectsUnsupportedFormats) {
    PageTrace trace;
    auto device = reinterpret_cast<VkDevice>(&trace);
    Artifact::VulkanCacheImage image{};
    Artifact::UploadPlan plan{17, 9, 91, 68, 68, 0, 2, 0};
    EXPECT_FALSE(Artifact::dg_vk_image_prepare(imageProc, device, 1, &plan, &image));
    EXPECT_EQ(trace.cleanup, 2u);
    trace.cleanup = 0;
    auto first = Artifact::dg_vk_image_prepare(imageProc, device, 0x80, &plan, &image);
    ASSERT_TRUE(first);
    const auto firstView = image.view;
    const int firstKey = image.viewId;
    ASSERT_TRUE(firstView);
    ASSERT_LT(firstKey, -1);
    EXPECT_EQ(Artifact::dg_vk_image_prepare(imageProc, device, 0x80, &plan, &image), first);
    EXPECT_EQ(trace.allocated, 1u);
    EXPECT_EQ(trace.views, 1u);
    EXPECT_EQ(image.view, firstView);
    EXPECT_EQ(image.viewId, firstKey);
    plan.format = 0;
    EXPECT_FALSE(Artifact::dg_vk_image_prepare(imageProc, device, 0x80, &plan, &image));
    EXPECT_EQ(image.image, first);
    EXPECT_EQ(trace.cleanup, 0u);

    // A failed resize must roll back only the replacement allocation.
    plan.format = 91;
    trace.expectedWidth = plan.width = 18;
    plan.pitch = plan.rowBytes = plan.width * 4;
    trace.failView = true;
    EXPECT_FALSE(Artifact::dg_vk_image_prepare(imageProc, device, 0x80, &plan, &image));
    EXPECT_EQ(trace.cleanup, 23u);
    EXPECT_EQ(image.image, first);
    EXPECT_EQ(image.view, firstView);
    EXPECT_EQ(image.viewId, firstKey);
    EXPECT_EQ(image.width, 17u);
    trace.cleanup = 0;
    trace.failView = false;
    ASSERT_TRUE(Artifact::dg_vk_image_prepare(imageProc, device, 0x80, &plan, &image));
    EXPECT_EQ(trace.cleanup, 123u);
    EXPECT_EQ(trace.views, 2u);
    EXPECT_EQ(image.width, 18u);
    EXPECT_NE(image.viewId, firstKey);
    EXPECT_LT(image.viewId, -1);
    trace.cleanup = 0;
    Artifact::dg_vk_image_drop(&image);
    Artifact::dg_vk_image_drop(&image);
    EXPECT_EQ(trace.cleanup, 123u);
    EXPECT_FALSE(image.view);
    EXPECT_EQ(image.viewId, 0);
}
