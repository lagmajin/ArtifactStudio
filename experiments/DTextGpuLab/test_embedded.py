"""Build a Diligent-free C++ draw client and compare to the graph fixture."""
import argparse
from test_draw import lab, out, sdk, ldc, link, run, inputs, reference
from compare_draw import execute
from compare_graph import verify

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--reference', action='store_true')
    args = parser.parse_args()
    root = out.parent/'embedded'
    root.mkdir(exist_ok=True)
    if args.reference:
        reference(graph=True)
    run('V:/clang-sloc/build/bin/clang-cl.exe','/nologo','/std:c++20','/D_CRT_SECURE_NO_WARNINGS','/MT','/O2','/c',
        lab/'embedded_draw.cpp','/Fo'+str(root/'host.obj'),cwd=root)
    for api in ('dx','vk'):
        folder = root/api
        inputs(folder,api=='vk',graph=True)
        modules = ['graphics'+api,'compute',api,'tex'+api,'draw'+api,'drawcommands','drawtest','rendergraph']
        if api=='vk':
            modules.append('vkoptions')
        run(ldc,'-betterC','-O2','-c','-singleobj','-d-version='+api.upper(),
            '-d-version=GraphTest','-d-version=EmbeddedDraw','-d-version=CheckGPU',
            '-of=device.obj',*[lab/(name+'.d') for name in modules],cwd=folder)
        run(link,'/subsystem:console','/out:host.exe',root/'host.obj','device.obj',
            'dxgi.lib','d3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',
            'libcmt.lib','libvcruntime.lib','libucrt.lib','kernel32.lib',cwd=folder)
        opts={'VK_INSTANCE_LAYERS':'VK_LAYER_KHRONOS_validation'} if api=='vk' else {}
        log,img=execute(folder/'host.exe',folder,'host',opts)
        if api=='dx' and ('DX validation enabled' not in log or 'ID3D12' in log):
            raise RuntimeError(log[:512])
        if args.reference:
            target=folder/'reference.raw'
            target.unlink(missing_ok=True)
            run(out.parent/'graph/reference.exe',api,'single',cwd=folder,log=folder/'single.log')
            if target.read_bytes()!=(folder/'single.raw').read_bytes():
                raise ValueError('single draw mismatch')
        ref=execute(out.parent/'graph/reference.exe',folder,'reference')[1] if args.reference else img
        result=verify(ref,img)
        print(api,result)
        if result['sha256']!='81397a4419092545884b526a646e359063b17b421414d3b4bd1065b640a12c62' or result['different_pixels']:
            raise ValueError('unexpected graph output')

if __name__=='__main__':
    main()
