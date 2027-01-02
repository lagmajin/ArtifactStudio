"""Compile the D probes and check final GPU images against a separate CPU oracle."""
import os
from pathlib import Path
import shutil
import subprocess as sp
import numpy as np

lab = Path(__file__).resolve().parent
out = lab.parents[1]/'output/d-gpu/hdr'
out.mkdir(exist_ok=True, parents=True)
os.chdir(out)
sdk = Path(os.environ['VULKAN_SDK'])
ldc = shutil.which('ldc2') or Path(os.environ['LOCALAPPDATA'])/'Programs/ldc2-1.43.0-windows-x64/bin/ldc2.exe'
link = Path(os.environ['VSINSTALLDIR'])/'VC/Tools/Llvm/x64/bin/lld-link.exe'

def run(*cmd):
    sp.run(cmd, check=True, timeout=120)

def build(api, bits, even=False):
    name = api+str(bits)+('_rne' if even else '')
    flags = ['-d-version=Half'] if bits==16 else []
    run(ldc,'-betterC','-O2','-c','-singleobj','-d-version='+api.upper(),
        '-d-version=HDR',*flags,'-of='+name+'.obj',
        *[lab/(file+'.d') for file in ['compute',api,'tex'+api,'hdrpool','hdrtest']])
    run(link,'/subsystem:console','/out:'+name+'.exe',name+'.obj',
        'd3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',
        'libcmt.lib','libvcruntime.lib','libucrt.lib','kernel32.lib')
    flags = ['-spirv','-fspv-target-env=vulkan1.0'] if api=='vk' else []
    run(sdk/'Bin/dxc.exe','-T','cs_6_0','-E','main',lab/'hdr.hlsl',
        '-D',f'HALF_STORAGE={int(bits==16)}','-D',f'ROUND_EVEN={int(even)}',*flags,'-Fo',name+'.bin')
    env=os.environ.copy()
    if api=='vk':
        run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',name+'.bin')
        env['VK_INSTANCE_LAYERS']='VK_LAYER_KHRONOS_validation'
    r=sp.run([out/(name+'.exe'),name+'.bin',name+'.raw'],env=env,capture_output=True,timeout=120)
    log=r.stdout+r.stderr
    Path(name+'.log').write_bytes(log)
    print(name,log.decode(errors='replace')[:900],flush=True)
    if r.returncode or b'VUID-' in log or b'Validation Error' in log:
        raise RuntimeError((name,r.returncode))

if __name__=='__main__':
    for bits in [16,32]:
        for api in ['dx','vk']:
            build(api,bits)
    for api in ['dx','vk']:
        build(api,16,True)
    from verify_hdr import verify
    verify(out)
