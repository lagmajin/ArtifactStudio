"""Compile the canonical blend kernels, indexed by the production BlendMode enum."""
from pathlib import Path
import re
import subprocess
import struct

core = Path(__file__).resolve().parents[2] / "ArtifactCore/include"
shader = core / "Graphics/Shader/Compute/LayerBlendComputeShader.ixx"
enum_file = core / "Layer/LayerBlend.ixx"

def build_pack(folder, dxc):
    grid = core.parents[1] / "Artifact/include/Render/ClonerGridShader.hpp"
    source = grid.read_text(encoding="utf-8").split('R"hlsl(', 1)[1].split(')hlsl"', 1)[0]
    (folder / "cloner_grid.hlsl").write_text(source, encoding="utf-8")
    subprocess.run([dxc, "-T", "cs_6_0", "-E", "main", "cloner_grid.hlsl",
                    "-Fo", "cloner_grid.dxil"], cwd=folder, check=True)
    vertex = grid.read_text(encoding="utf-8").split('kClonerSpriteVertexHlsl[] = R"hlsl(', 1)[1].split(')hlsl"', 1)[0]
    (folder / "cloner_sprite.hlsl").write_text(vertex, encoding="utf-8")
    subprocess.run([dxc, "-T", "vs_6_0", "-E", "main", "-DDG_PROCEDURAL_CLONER=1",
                    "cloner_sprite.hlsl", "-Fo", "cloner_sprite.dxil"], cwd=folder, check=True)
    subprocess.run([dxc, "-T", "vs_6_0", "-E", "main", "-DDG_PROCEDURAL_CLONER=1",
                    "-DDG_PLAIN_SPRITE=1", "cloner_sprite.hlsl", "-Fo", "plain_sprite.dxil"],
                   cwd=folder, check=True)
    atlas = grid.read_text(encoding="utf-8").split('kAtlasBatchVertexHlsl[] = R"hlsl(', 1)[1].split(')hlsl"', 1)[0]
    (folder / "atlas_batch.hlsl").write_text(atlas, encoding="utf-8")
    subprocess.run([dxc, "-T", "vs_6_0", "-E", "main", "atlas_batch.hlsl",
                    "-Fo", "atlas_batch.dxil"], cwd=folder, check=True)
    quad = grid.read_text(encoding="utf-8")
    for stage, symbol in (("vs", "kQuadInputVertexHlsl"), ("ps", "kQuadBatchPixelHlsl")):
        body = quad.split(symbol + '[] = R"hlsl(', 1)[1].split(')hlsl"', 1)[0]
        name = "quad_input." + stage
        (folder / (name + ".hlsl")).write_text(body, encoding="utf-8")
        subprocess.run([dxc, "-T", stage + "_6_0", "-E", "main", name + ".hlsl",
                        "-Fo", name + ".dxil"], cwd=folder, check=True)
    primitives = (grid.parent / "ThickLineShaders.ixx").read_text(encoding="utf-8")
    for stage in ("vs", "ps"):
        marker = 'g_thickLine' + stage.upper() + ' = R"HLSL('
        body = primitives.split(marker, 1)[1].split(')HLSL"', 1)[0]
        if stage == "vs":
            cb = body.split("cbuffer TransformCB : register(b0)", 1)[1].split("};", 1)[0]
            if cb.split() != ["{", "float2", "offset;", "float2", "scale;", "float2", "screenSize;"]:
                raise ValueError("Review the D3D12 primitive transform layout")
        name = "primitive_input." + stage
        (folder / (name + ".hlsl")).write_text(body, encoding="utf-8")
        subprocess.run([dxc, "-T", stage + "_6_0", "-E", "main", name + ".hlsl",
                        "-Fo", name + ".dxil"], cwd=folder, check=True)
    gizmo = primitives.split('g_gizmoVS = R"HLSL(', 1)[1].split(')HLSL"', 1)[0]
    (folder / "gizmo.vs.hlsl").write_text(gizmo, encoding="utf-8")
    subprocess.run([dxc, "-T", "vs_6_0", "-E", "main", "gizmo.vs.hlsl",
                    "-Fo", "gizmo.vs.dxil"], cwd=folder, check=True)
    basic = (core.parent / "src/Graphics/Shader/BasicShaders.cpp").read_text(encoding="utf-8")
    pixel = basic.split('g_qsBasicSprite2DImagePS = R"(', 1)[1].split(')";', 1)[0]
    (folder / "cloner_pixel.hlsl").write_text(pixel, encoding="utf-8")
    subprocess.run([dxc, "-T", "ps_6_0", "-E", "main", "cloner_pixel.hlsl",
                    "-Fo", "cloner_pixel.dxil"], cwd=folder, check=True)
    text = shader.read_text(encoding="utf-8")
    enum = enum_file.read_text(encoding="utf-8").split("enum class BlendMode {",1)[1].split("};",1)[0]
    modes = [part.strip() for part in enum.replace("Normal = 0","Normal").split(",")]
    bindings = dict(re.findall(r"\{BlendMode::(\w+),\s*(\w+)\}",text))
    if set(modes)!=set(bindings) or len(modes)!=34:
        raise ValueError("BlendMode layout changed; check native ABI")
    sources = dict(re.findall(r'\b(\w+)\s*=\s*[^;\n]*?R"\((.*?)\)"\)?;',text,re.S))
    binary = bytearray()
    for mode in modes:
        name = bindings[mode]
        declaration = text.split(" "+name+" =",1)[1].split('R"(',1)[0]
        parts = ["blendShaderHeader"]
        for helper in ("hslHelpers","matteSrgbToLinearHelper"):
            if helper in declaration:
                parts.append(helper)
        parts.append(name)
        path = folder / (mode+".hlsl")
        path.write_text("\n".join(sources[key] for key in parts), encoding="utf-8")
        output = path.with_suffix(".dxil")
        subprocess.run([dxc,"-T","cs_6_0","-E","main",path,"-Fo",output],check=True)
        code = output.read_bytes()
        binary.extend(struct.pack("<I",len(code)))
        binary.extend(code)
    (folder/"resident.pack").write_bytes(binary)


def build_viewer(folder, dxc, vulkan):
    helpers = (core.parents[1] / "Artifact/include/Render/ViewerHelperShaders.ixx").read_text(encoding="utf8")
    flags = ["-spirv", "-fspv-target-env=vulkan1.0"] if vulkan else []
    cull = Path(__file__).resolve().with_name("particle_cull.hlsl")
    subprocess.run([dxc, *flags, "-T", "cs_6_0", "-E", "main", str(cull),
                    "-Fo", "particle_cull" + (".spv" if vulkan else ".dxil")], cwd=folder, check=True)
    particles = (core.parent / "src/Graphics/ParticleRenderer.cpp").read_text(encoding="utf8")
    for stage in ("vs", "ps"):
        symbol = "Particle" + stage.upper() + 'Source = R"('
        body = particles.split(symbol, 1)[1].split(')";', 1)[0]
        name = "particles." + stage
        (folder / (name + ".hlsl")).write_text(body, encoding="utf8")
        bindings = ["-DDG_VULKAN=1"] if stage == "vs" else ["-fvk-t-shift", "1", "0", "-fvk-s-shift", "2", "0"]
        subprocess.run([dxc, *flags, *(bindings if vulkan else []), "-DDG_PARTICLE_STREAM=1",
                        "-T", stage + "_6_0", "-E", stage.upper() + "Main", name + ".hlsl",
                        "-Fo", name + (".spv" if vulkan else ".dxil")], cwd=folder, check=True)
    for name, stage, symbol in (("glyph_batch", "vs", "g_glyphBatchVS"),
                                ("glyph_batch", "ps", "g_glyphQuadPS"),
                                ("masked_sprite", "ps", "g_maskedSpritePS"),
                                ("depth_shape", "vs", "g_depthShapeVS"),
                                ("depth_shape", "ps", "g_depthShapePS"),
                                ("projected_card", "vs", "g_projectedCardVS"),
                                ("projected_card", "ps", "g_projectedCardPS"),
                                ("depth_card", "ps", "g_depthCardPS"),
                                ("billboard", "ps", "g_billboardPS")):
        body = helpers.split(symbol + ' = R"HLSL(', 1)[1].split(')HLSL"', 1)[0]
        name += "." + stage
        (folder / (name + ".hlsl")).write_text(body, encoding="utf8")
        bindings = ["-DDG_VULKAN=1"] if stage == "vs" else ["-DDG_VULKAN=1", "-fvk-t-shift", "1", "0", "-fvk-s-shift", "2", "0"]
        subprocess.run([dxc, *flags, *(bindings if vulkan else []), "-T", stage + "_6_0", "-E", "main",
                        name + ".hlsl", "-Fo", name + (".spv" if vulkan else ".dxil")], cwd=folder, check=True)
    header = "cbuffer Viewer : register(b0) { float2 offset; float2 scale; float2 screenSize; float2 alignmentPad; "
    vertex = header + """float4 unused[3]; };
struct Output { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; };
Output main(uint id : SV_VertexID) {
    Output o;
    o.uv = float2(id & 1, id >> 1);
    float2 p = (o.uv * scale + offset) / screenSize * 2.0 - 1.0;
    o.pos = float4(p.x, -p.y, 0, 1);
    return o;
}
"""
    stages = [("viewer.vs", vertex)]
    for name in ("checkerboard", "grid"):
        source = helpers.split("g_" + name + 'PS = R"HLSL(', 1)[1].split(')HLSL"', 1)[0]
        fields = source.split("cbuffer ViewerHelperCB : register(b1)", 1)[1].split("{", 1)[1]
        stages.append(("viewer_" + name + ".ps", header + fields))
    # Keep the solid shader's straight RGB at partially covered pixels.
    basic = (core.parent / "src/Graphics/Shader/BasicShaders.cpp").read_text(encoding="utf8")
    solid = basic.split('g_qsSolidColorPSSource = R"(', 1)[1].split(')";', 1)[0]
    pixel = header + "float4 unused; float4 uColor; float4 tail; };\n" + solid.split("};", 1)[1]
    outline = header + """float4 unused[3]; };
struct Output { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; };
Output main(uint id : SV_VertexID, uint strip : SV_InstanceID) {
    Output o;
    o.uv = float2(id & 1, id >> 1);
    float2 origin = offset;
    float2 extent = float2(scale.x, 1.0);
    if (strip == 1) origin.y = offset.y + scale.y - 1.0;
    if (strip >= 2) {
        origin.y += 1.0;
        if (strip == 3) origin.x = offset.x + scale.x - 1.0;
        extent = float2(1.0, scale.y - 2.0);
    }
    float2 p = (o.uv * extent + origin) / screenSize * 2.0 - 1.0;
    o.pos = float4(p.x, -p.y, 0, 1);
    return o;
}
"""
    stages.extend([("viewer_outline.vs", outline), ("viewer_outline.ps", pixel)])
    gradient = helpers.split('g_gradientRectPS = R"HLSL(', 1)[1].split(')HLSL"', 1)[0]
    fields, code = gradient.split("cbuffer GradientCB {", 1)[1].split("};", 1)
    gradient_header = ("cbuffer Viewer : register(b0) { float4 axisX; float4 axisY; float4 origin; "
                       + fields + "};")
    gradient_vs = gradient_header + """
struct Output { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; };
Output main(uint id : SV_VertexID) {
    Output o;
    o.uv = float2(id & 1, id >> 1);
    o.pos = axisX * o.uv.x + axisY * o.uv.y + origin;
    return o;
}
"""
    stages.extend([("viewer_gradient.vs", gradient_vs), ("viewer_gradient.ps", gradient_header + code)])
    dots = (core.parents[1] / "Artifact/include/Render/ThickLineShaders.ixx").read_text(encoding="utf8")
    dot_header = """cbuffer Viewer : register(b0) {
    float4 positions[2];
    float4 colors[4];
    float4 distances;
    float2 screenSize;
    float thickness;
    float spacing;
};
"""
    dot_ps = dots.split('g_dotLinePS = R"HLSL(', 1)[1].split(')HLSL"', 1)[0].split("};", 1)[1]
    dot_vs = dot_header + dot_ps.split("float4 main(", 1)[0] + """
PSInput main(uint id : SV_VertexID) {
    PSInput o;
    float4 pairXY = positions[id >> 1];
    float2 pos = (id & 1) ? pairXY.zw : pairXY.xy;
    float2 ndc = (pos / screenSize) * 2.0f - 1.0f;
    o.pos = float4(ndc.x, -ndc.y, 0, 1);
    o.color = colors[id];
    o.dist = distances[id];
    return o;
}
"""
    stages.extend([("viewer_dot.vs", dot_vs), ("viewer_dot.ps", dot_header + dot_ps)])
    for name, body in stages:
        if vulkan:
            block, code = body.split("};", 1)
            block = block.replace("cbuffer Viewer : register(b0)", "struct Viewer")
            members = re.findall(r"\bfloat[24]?\s+(\w+)\s*(?:\[\d+\])?;", block)
            code = re.sub(r"\b(" + "|".join(members) + r")\b", r"viewer.\1", code)
            body = block + "};\n[[vk::push_constant]] ConstantBuffer<Viewer> viewer;\n" + code
        (folder / (name + ".hlsl")).write_text(body, encoding="utf8")
        subprocess.run([dxc, *flags, "-T", name[-2:] + "_6_0", "-E", "main", name + ".hlsl",
                        "-Fo", name + (".spv" if vulkan else ".dxil")], cwd=folder, check=True)
