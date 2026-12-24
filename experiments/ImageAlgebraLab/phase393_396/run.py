"""Phase393-396: run the unchanged probe on valid premultiplied materials.

Phase389-392 concluded mode304 double-weights alpha on premultiplied input. A
source audit (meter.cu, measure.py, tilesum.hlsl, reduce.hlsl, phase369 reference)
shows the shipped statistic is SUM(premul luma)/SUM(alpha): the single alpha is
folded into premultiplied RGB and dividing by SUM(alpha) is the coverage-weighted
mean of straight colour. The phase389 "double" oracle SUM(luma*alpha)/SUM(alpha)
does not match the reference, and its alphaRamp was not premultiplied by the ramp
alpha (RGB stayed premultiplied by the chart pattern while alpha was overwritten
with a 0..1 ramp). Every mode304 gain then clamped to 0.25, so the GPU could not
tell the formulas apart.

This script regenerates physically valid premultiplied materials and runs the
verbatim phase389 probe/shaders on them for modes 301 and 304:
  grayRamp  straight gray 0.5, alpha = horizontal 0..1 ramp, RGB = 0.5*alpha
  grayHole  opaque gray 0.5 with a correct cutout quadrant (alpha=0 AND RGB=0)
The discriminating case is grayRamp-304: the shipped single formula gives about
0.36 while the erroneous extra-alpha formula gives about 0.54.
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase393_396'
out.mkdir(parents=True, exist_ok=True)
os.chdir(out)
sdk = os.environ.get('VULKAN_SDK', r'C:\VulkanSDK\1.4.341.1')
os.environ['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + \
    ';' + sdk + '/Bin;' + os.environ.get('PATH', '')

W, H = 3840, 2160
MODES = [301, 304]
GRAY = 0.5


def gray_ramp():
    x = np.arange(W)[None, :]
    a = np.broadcast_to(x / (W - 1), (H, W)).astype(np.float64)
    rgb = np.full((H, W, 3), GRAY, dtype=np.float64) * a[..., None]
    return np.concatenate([rgb, a[..., None]], axis=-1)


def gray_hole():
    img = np.empty((H, W, 4), dtype=np.float64)
    img[..., :3] = GRAY
    img[..., 3] = 1.0
    img[:H // 2, :W // 2, :] = 0.0  # correct premul cutout: alpha 0 and RGB 0
    return img


def main():
    mats = {}
    for name, img in (('grayRamp', gray_ramp()), ('grayHole', gray_hole())):
        path = out / f'{name}.rgba32f'
        img.astype(np.float32).tofile(path)
        mats[name] = str(path)
        a = img[..., 3]
        print(f'{name}: alpha min {a.min():.3f} max {a.max():.3f} '
              f'opaque(>.99) {(a > .99).mean():.4f} rgb max {img[..., :3].max():.3f}', flush=True)

    results = {}
    for name, path in mats.items():
        for mode in MODES:
            key = f'{name}-{mode}'
            log = out / f'{key}.log'
            with log.open('wb') as f:
                r = subprocess.run([str(out / 'probe.exe'), str(W), str(H), str(mode), path, '10'], stdout=f)
            if r.returncode:
                raise SystemExit(f'{key} failed rc={r.returncode}; see {log}')
            text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
            gain = None
            for line in text.splitlines():
                if line.startswith('gain gpu'):
                    gain = [float(v) for v in line.split()[2:6]]
            if gain is None:
                raise SystemExit(f'{key}: no gain line; see {log}')
            graded = out / 'graded.bin'
            if graded.exists():
                shutil.move(str(graded), str(out / f'graded-{key}.bin'))
            results[key] = dict(material=name, mode=mode, gain=gain, size=[W, H])
            print(f'{key:18} gain {gain[0]:.6f} {gain[1]:.6f} {gain[2]:.6f}', flush=True)

    (out / 'results.json').write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
