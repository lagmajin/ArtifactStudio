from pathlib import Path
import os,subprocess as sp,shutil
lab=Path(__file__).resolve().parent
out=lab.parents[1]/'output/d-gpu/async'
out.mkdir(exist_ok=True,parents=True)
os.chdir(out)
sdk=Path(os.environ['VULKAN_SDK'])
ldc=shutil.which('ldc2') or Path(os.environ['LOCALAPPDATA'])/'Programs/ldc2-1.43.0-windows-x64/bin/ldc2.exe'
link=Path(os.environ['VSINSTALLDIR'])/'VC/Tools/Llvm/x64/bin/lld-link.exe'
def run(*cmd):
    sp.run(cmd,check=True,timeout=90)
Path('bad.bin').write_bytes(bytes(64))
for api in ('dx','vk'):
    obj=api+'.obj'
    run(ldc,'-betterC','-O2','-c','-singleobj','-d-version='+api.upper(),'-of='+obj,
        *[lab/(file+'.d') for file in ['compute',api,'tex'+api,'texturequeue','texturetest']])
    run(link,'/subsystem:console','/out:'+api+'.exe',obj,
        'd3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',
        'libcmt.lib','libvcruntime.lib','libucrt.lib','kernel32.lib')
    for i in range(2):
        binary=api+str(i)+'.bin'
        flags=['-spirv','-fspv-target-env=vulkan1.0'] if api=='vk' else []
        run(sdk/'Bin/dxc.exe','-T','cs_6_0','-E','main',lab/'texture.hlsl','-D',f'INVERT={i}',*flags,'-Fo',binary)
        if api=='vk':run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',binary)
    print(api,flush=True)
    env=os.environ.copy()
    if api=='vk':
        env['VK_INSTANCE_LAYERS']='VK_LAYER_KHRONOS_validation'
    r=sp.run([out/(api+'.exe'),api+'0.bin',api+'1.bin','bad.bin'],
             env=env, capture_output=True, timeout=90)
    log=r.stdout+r.stderr
    Path(api+'.log').write_bytes(log)
    print(log.decode(errors='replace'))
    if r.returncode or b'VUID-' in log or b'Validation Error' in log:
        raise RuntimeError((api,r.returncode))
