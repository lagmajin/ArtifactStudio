from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys
import time

import numpy as np

lab = Path(__file__).resolve().parent
output = lab.parents[1] / 'output/d-gpu'
output.mkdir(exist_ok=True, parents=True)
os.chdir(output)
sdk = Path(os.environ['VULKAN_SDK'])
ldc = shutil.which('ldc2') or Path(os.environ['LOCALAPPDATA']) / 'Programs/ldc2-1.43.0-windows-x64/bin/ldc2.exe'
link = Path(os.environ['VSINSTALLDIR']) / 'VC/Tools/Llvm/x64/bin/lld-link.exe'
if not link.exists():
    link = shutil.which('lld-link')
parser = argparse.ArgumentParser()
parser.add_argument('--rebuild', action='store_true')
parser.add_argument('--video', action='store_true')
parser.add_argument('--layers', action='store_true')
args = parser.parse_args()
prefix = 'layers-' if args.layers else ''

def run(*cmd):
    start = time.perf_counter()
    subprocess.run(cmd, check=True)
    print(Path(cmd[0]).name, round(1000*(time.perf_counter()-start), 1), 'ms', flush=True)

def dirty(name, sources):
    target = Path(name)
    return args.rebuild or not target.exists() or any(
        p.stat().st_mtime_ns > target.stat().st_mtime_ns for p in [*sources, Path(__file__)])

if not args.layers:
    run(sys.executable, lab/'prepare.py', output.parent/'fast-text-core')
for backend, lib in [('dx','d3d12.lib'), ('vk',sdk/'Lib/vulkan-1.lib')]:
    src = [lab/'compute.d',  lab/(backend+'.d')]
    src += [lab/'layers.d'] if args.layers else [lab/'main.d',lab/'scene.d']
    backend = prefix+backend
    exe = backend+'.exe'
    if dirty(exe, src):
        run(ldc, '-betterC', '-O2', '-d-version='+backend[-2:].upper(), '-c', '-singleobj',
            *src, '-of='+backend+'.obj')
        run(link, '/subsystem:console', '/out:'+exe, backend+'.obj', lib,
            'libcmt.lib', 'libvcruntime.lib', 'libucrt.lib', 'kernel32.lib')
    shader = lab/('layers.hlsl' if args.layers else 'composite.hlsl')
    binary = backend+'.bin'
    if dirty(binary, [shader]):
        flags = ['-spirv','-fspv-target-env=vulkan1.0'] if backend.endswith('vk') else []
        run(sdk/'Bin/dxc.exe','-T','cs_6_0','-E','main', shader, *flags, '-Fo',binary)
        if backend.endswith('vk'):
            run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',binary)

if args.layers:
    run(sys.executable, lab/'test_layers.py')
    sys.exit(0)

for backend in ['cpu','dx','vk']:
    run(output/('vk.exe' if backend.endswith('vk') else 'dx.exe'),
        'cpu' if backend=='cpu' else backend+'.bin', backend+'.raw')

def frames(name):
    path = Path(name+'.raw')
    assert path.stat().st_size == 90*540*960*4
    return np.memmap(path,'u1','r',shape=(90,540,960,4))

ref = frames('cpu')
for name in ['dx','vk']:
    other = frames(name)
    for i,(a,b) in enumerate(zip(ref,other)):
        if not np.array_equal(a,b):
            raise ValueError(f'{name} mismatch at frame {i}')
    print(name,'90 frames identical')
bg = [9,14,25,255]
assert np.all(ref[0]==bg) and np.all(ref[-1]==bg)
assert np.all(ref[:,:,:,3]==255)
assert np.any(ref[38,:,:,0]>200)
if args.video:
    import imageio_ffmpeg as ff
    import cv2 as cv
    video = ff.write_frames('titles.mp4',(960,540),pix_fmt_in='rgba',fps=30,
        codec='libx264',quality=9,macro_block_size=1,output_params=['-threads','2','-movflags','+faststart'])
    video.send(None)
    for frame in frames('vk'):
        video.send(frame)
    video.close()
    cv.imwrite('frames.png',cv.cvtColor(np.vstack([other[i,140:400] for i in (14,38,74)]),cv.COLOR_RGBA2BGR))
