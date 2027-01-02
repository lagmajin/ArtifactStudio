"""Independent local runtime selection for the graphics experiment."""
import argparse, json, hashlib
from test_draw import lab, out, sdk, ldc, link, run, inputs, env, Path, shutil, re

def package(path):
    base=Path(path).resolve()/'build/native'
    header=base/'include/d3d12.h'
    binary=base/'bin/x64/D3D12Core.dll'
    if not header.is_file() or not binary.is_file():
        raise ValueError('Expected extracted Microsoft.Direct3D.D3D12 package')
    version=int(re.search(r'^#define\s+D3D12_SDK_VERSION\s+\(\s*(\d+)',header.read_text(errors='replace'),re.M)[1])
    return base,version

def build(api,agility=None,check=False,opt='-O2',graph=False,alias=False):
    d=(out.parent/'alias' if alias else out.parent/'graph' if graph else out)/api
    d.mkdir(parents=True,exist_ok=True)
    files=['graphics'+api,'compute',api,'tex'+api,'draw'+api,'drawcommands','drawtest']
    if api=='vk':files.append('vkoptions')
    flags=['-d-version=CheckGPU'] if check else []
    if graph:
        files.append('rendergraph')
        flags.append('-d-version=GraphTest')
    if alias:
        files.append('residency')
        flags.append('-d-version=AliasTest')
    tag='check' if check else 'native'+opt
    extra=[]
    if agility:
        if api!='dx':raise ValueError('Agility requires DX12')
        base,version=package(agility)
        folder='Agility'+str(version)
        tag+='-'+folder
        dest=d/folder
        dest.mkdir(exist_ok=True)
        for dll in ('D3D12Core.dll','d3d12SDKLayers.dll'):
            src=base/'bin/x64'/dll
            if src.is_file():shutil.copy2(src,dest/dll)
        exports=d/'sdkexports.d'
        exports.write_text('module sdkexports;\nextern(C) __gshared uint D3D12SDKVersion='+str(version)+';\n'
            'extern(C) __gshared const(char)* D3D12SDKPath="./'+folder+'/";\n')
        extra=[exports]
    obj=d/(tag+'.obj')
    exe=d/(tag+'.exe')
    stamp=exe.with_suffix('.stamp')
    sources=[lab/(file+'.d') for file in files]
    key=hashlib.sha256()
    for path in [Path(__file__),*sources,*extra]:
        key.update(path.read_bytes())
    for tool in [Path(ldc),link]:
        key.update(str((tool,tool.stat().st_mtime_ns)).encode())
    if exe.exists() and stamp.exists() and stamp.read_text()==key.hexdigest():
        print('reusing',exe.name,flush=True)
        return exe
    stamp.unlink(missing_ok=True)
    run(ldc,'-betterC',opt,'-c','-singleobj','-d-version='+api.upper(),*flags,'-of='+str(obj),
        *[lab/(file+'.d') for file in files],*extra)
    symbols=['/export:D3D12SDKVersion,DATA','/export:D3D12SDKPath,DATA'] if agility else []
    run(link,'/subsystem:console','/out:'+str(exe),obj,*symbols,'dxgi.lib',
        'd3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',
        'libcmt.lib','libvcruntime.lib','libucrt.lib','kernel32.lib')
    stamp.write_text(key.hexdigest())
    return exe

def extension_list(values):
    prefix={'required':'+','optional':'?','off':'-'}
    return ','.join(prefix[mode]+name for name,mode in values.items())

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('api',choices=['dx','vk'])
    cli.add_argument('--profile',type=Path)
    cli.add_argument('--system',action='store_true')
    cli.add_argument('--agility',type=Path)
    cli.add_argument('--device')
    cli.add_argument('--instance')
    cli.add_argument('--list',action='store_true')
    cli.add_argument('--reflect',action='store_true')
    cli.add_argument('--validate',action='store_true')
    a=cli.parse_args()
    if a.system and (a.agility or a.api!='dx'):cli.error('--system requires dx without --agility')
    if a.profile:
        profile=json.loads(a.profile.read_text(encoding='utf8'))[a.api]
        if a.api=='dx' and not a.system and not a.agility and profile.get('agility'):
            a.agility=a.profile.parent/profile['agility']
        if a.api=='vk':
            if a.device is None:a.device=extension_list(profile.get('device',{}))
            if a.instance is None:a.instance=extension_list(profile.get('instance',{}))
            a.reflect=a.reflect or profile.get('reflect',False)
    if a.api=='dx' and (a.device or a.instance or a.list or a.reflect):cli.error('Vulkan options require vk')
    exe=build(a.api,a.agility,a.validate)
    if a.api=='vk':
        env.update(DRAW_VK_DEVICE=a.device or "",DRAW_VK_INSTANCE=a.instance or "")
        if a.list:env['DRAW_VK_LIST']='1'
        if a.validate:env['VK_INSTANCE_LAYERS']='VK_LAYER_KHRONOS_validation'
    inputs(exe.parent,a.api=='vk',a.reflect)
    run(exe,cwd=exe.parent)
