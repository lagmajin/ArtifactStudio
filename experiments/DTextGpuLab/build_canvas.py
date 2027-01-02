"""Compile the canvas backend as a single betterC object for ArtifactRender."""
from pathlib import Path
import subprocess as sp
import sys
import re

lab = Path(__file__).resolve().parent

def build_grid_vk(folder, dxc):
    header = lab.parents[1] / 'Artifact/include/Render/ClonerGridShader.hpp'
    source = header.read_text(encoding='utf8').split('R"hlsl(', 1)[1].split(')hlsl"', 1)[0]
    start, body = source.split('[numthreads', 1)
    fields = start.split('cbuffer ClonerGridParams', 1)[1].split('};', 1)[0]
    declarations = re.findall(r'\b(uint|float[234]?)\s+(\w+)\s*;', fields)
    types = [kind for kind, _ in declarations]
    expected = (['uint'] * 4 + ['float'] * 3 + ['uint'] * 2 + ['float'] * 3 +
                ['float3', 'float'] * 2 + ['float2', 'float', 'float'])
    if types != expected:
        raise ValueError("Review the 96-byte grid push constant layout")
    names = [name for _, name in declarations]
    start = start.replace('cbuffer ClonerGridParams : register(b0)', 'struct ClonerGridParams')
    start = start.replace('RWStructuredBuffer<CloneGridPlacementRecord>',
        '[[vk::push_constant]] ConstantBuffer<ClonerGridParams> gridParams;\n'
        '[[vk::binding(0,0)]] RWStructuredBuffer<CloneGridPlacementRecord>').replace(' : register(u0)', '')
    body = re.sub(r'\b(' + '|'.join(names) + r')\b', r'gridParams.\1', body)
    path = folder / 'cloner_grid.hlsl'
    path.write_text(start + '[numthreads' + body, encoding='utf8')
    sp.run([dxc, '-spirv', '-fspv-target-env=vulkan1.0', '-T', 'cs_6_0', '-E', 'main',
            path.resolve(), '-Fo', 'cloner_grid.spv'], cwd=folder, check=True)

def build_sprites_vk(folder, dxc):
    root = lab.parents[1]
    grid = (root / 'Artifact/include/Render/ClonerGridShader.hpp').read_text(encoding='utf8')
    vertex = grid.split('kClonerSpriteVertexHlsl[] = R"hlsl(', 1)[1].split(')hlsl"', 1)[0]
    constants, body = vertex.split('struct CloneGridPlacementRecord', 1)
    constants = constants.replace('cbuffer ClonerSpriteCB : register(b0)', 'struct ClonerSpriteCB')
    fields = re.findall(r'\b(?:float[234]?|uint)\s+(\w+)\s*;', constants)
    if len(fields) != 15:
        raise ValueError("Review the 96-byte grid and 112-byte plain sprite layouts")
    body = re.sub(r'\b(' + '|'.join(fields) + r')\b', r'params.\1', body)
    vertex = (constants + '[[vk::push_constant]] ConstantBuffer<ClonerSpriteCB> params;\n'
              'struct CloneGridPlacementRecord' + body)
    vertex = vertex.replace('StructuredBuffer<CloneGridPlacementRecord>',
                            '[[vk::binding(0,0)]] StructuredBuffer<CloneGridPlacementRecord>')
    basic = (root / 'ArtifactCore/src/Graphics/Shader/BasicShaders.cpp').read_text(encoding='utf8')
    pixel = basic.split('g_qsBasicSprite2DImagePS = R"(', 1)[1].split(')";', 1)[0]
    for stage, source, args in [('vs', vertex, ['-DDG_PROCEDURAL_CLONER=1']),
                                ('ps', pixel, ['-fvk-t-shift', '1', '0', '-fvk-s-shift', '2', '0'])]:
        name = 'cloner_sprite.' + stage
        (folder / (name + '.hlsl')).write_text(source, encoding='utf8')
        sp.run([dxc, '-spirv', '-fspv-target-env=vulkan1.0', '-T', stage + '_6_0', '-E', 'main',
                *args, name + '.hlsl', '-Fo', name + '.spv'], cwd=folder, check=True)

    sp.run([dxc, '-spirv', '-fspv-target-env=vulkan1.0', '-T', 'vs_6_0', '-E', 'main',
            '-DDG_PROCEDURAL_CLONER=1', '-DDG_PLAIN_SPRITE=1', 'cloner_sprite.vs.hlsl',
            '-Fo', 'plain_sprite.vs.spv'], cwd=folder, check=True)

    atlas = grid.split('kAtlasBatchVertexHlsl[] = R"hlsl(', 1)[1].split(')hlsl"', 1)[0]
    (folder / 'atlas_batch.hlsl').write_text(atlas, encoding='utf8')
    sp.run([dxc, '-spirv', '-fspv-target-env=vulkan1.0', '-T', 'vs_6_0', '-E', 'main',
            '-DDG_VULKAN=1', 'atlas_batch.hlsl', '-Fo', 'atlas_batch.vs.spv'],
           cwd=folder, check=True)

    for stage, kind in [('vs', 'Vertex'), ('ps', 'Pixel')]:
        source = grid.split('kQuadBatch' + kind + 'Hlsl[] = R"hlsl(', 1)[1].split(')hlsl"', 1)[0]
        name = 'quad_batch.' + stage
        (folder / (name + '.hlsl')).write_text(source, encoding='utf8')
        sp.run([dxc, '-spirv', '-fspv-target-env=vulkan1.0', '-T', stage + '_6_0', '-E', 'main',
                name + '.hlsl', '-Fo', name + '.spv'], cwd=folder, check=True)

    primitives = (root / 'Artifact/include/Render/ThickLineShaders.ixx').read_text(encoding='utf8')
    for stage in ('vs', 'ps'):
        source = primitives.split('g_thickLine' + stage.upper() + ' = R"HLSL(', 1)[1].split(')HLSL"', 1)[0]
        if stage == 'vs':
            block, body = source.split('};', 1)
            if re.findall(r'float2\s+(\w+)\s*;', block) != ['offset', 'scale', 'screenSize']:
                raise ValueError('Review the primitive push constant layout')
            block = block.replace('cbuffer TransformCB : register(b0)', 'struct TransformCB')
            body = re.sub(r'\b(offset|scale|screenSize)\b', r'transform.\1', body)
            source = block + '};\n[[vk::push_constant]] ConstantBuffer<TransformCB> transform;\n' + body
        name = 'primitive.' + stage
        (folder / (name + '.hlsl')).write_text(source, encoding='utf8')
        sp.run([dxc, '-spirv', '-fspv-target-env=vulkan1.0', '-T', stage + '_6_0', '-E', 'main',
                name + '.hlsl', '-Fo', name + '.spv'], cwd=folder, check=True)
    gizmo = primitives.split('g_gizmoVS = R"HLSL(', 1)[1].split(')HLSL"', 1)[0]
    block, body = gizmo.split('};', 1)
    if block.split() != ['cbuffer', 'TransformCB', '{', 'float4x4', 'g_WorldViewProj;']:
        raise ValueError('Review the 64-byte gizmo push constant layout')
    gizmo = (block.replace('cbuffer TransformCB', 'struct TransformCB') +
             '};\n[[vk::push_constant]] ConstantBuffer<TransformCB> transform;\n' +
             body.replace('g_WorldViewProj', 'transform.g_WorldViewProj'))
    (folder / 'gizmo.vs.hlsl').write_text(gizmo, encoding='utf8')
    sp.run([dxc, '-spirv', '-fspv-target-env=vulkan1.0', '-T', 'vs_6_0', '-E', 'main',
            'gizmo.vs.hlsl', '-Fo', 'gizmo.vs.spv'], cwd=folder, check=True)

def build(api, folder, ldc, dxc, check=False):
    folder.mkdir(parents=True, exist_ok=True)
    for stage in ('vs','ps'):
        flags = ['-spirv','-fspv-target-env=vulkan1.0'] if api=='vk' else []
        sp.run([dxc,'-T',stage+'_6_0','-E',stage+'Main',lab/'canvas.hlsl',
                *flags,'-Fo','canvas.'+stage],check=True,cwd=folder)
    from resident_shaders import build_viewer
    build_viewer(folder, dxc, api == "vk")
    modules=['canvas','texture_upload','drawcommands','compute',api,'tex'+api,'draw'+api,'graphics'+api]
    if api=='dx':
        from resident_shaders import build_pack
        build_pack(folder, dxc)
        modules.extend(['residentdx','native_device'])
    if api=='vk':
        build_grid_vk(folder, dxc)
        build_sprites_vk(folder, dxc)
        modules.extend(['vkoptions', 'gridvk', 'drawqueuevk', 'windowvk'])
    sp.run([ldc,'-betterC','-O2','-singleobj','-c','-J.','-d-version=Canvas',
            '-d-version='+api.upper(),*(['-d-version=CheckGPU'] if check else []),
            '-of=canvas.obj',*[lab/(m+'.d') for m in modules]],check=True,cwd=folder)

if __name__=='__main__':
    build(sys.argv[1],Path(sys.argv[2]),*sys.argv[3:])
