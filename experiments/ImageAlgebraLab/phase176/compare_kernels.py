"""Compare the inherited 16x16 fused kernel with the generalised one directly."""
import os
import subprocess
from pathlib import Path

root = Path(r'J:\dev\ArtifactStudio')
out = root / 'output/ImageAlgebraLab/phase175'
lab = root / 'experiments/ImageAlgebraLab'
dxc = r'C:\VulkanSDK\1.4.341.1\Bin\dxc.exe'
env = dict(os.environ)
env['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + \
    r';C:\VulkanSDK\1.4.341.1\Bin;' + env['PATH']


def run(tag, dxil_cmd):
    subprocess.run([dxc] + dxil_cmd, check=True)
    r = subprocess.run([str(out / 'probe.exe'), '257', '131', '0', '7', '0'],
                       cwd=out, env=env, capture_output=True, text=True, timeout=600)
    data = (out / 'B.bin').read_bytes()
    (out / f'{tag}.bin').write_bytes(data)
    print(tag, 'exit', r.returncode, 'bytes', len(data))
    return data


inherited = run('ref_inherited', ['-E', 'PairCS', '-T', 'cs_6_0', '-O3', '-Gis',
                                  '-Fo', str(out / 'skip.dxil'),
                                  str(lab / 'phase161_165/Cached.hlsl')])
mine = run('ref_generalised', ['-E', 'PairCS', '-T', 'cs_6_0', '-O3', '-Gis',
                               '-Fo', str(out / 'skip.dxil'),
                               str(lab / 'phase176/FusedTile.hlsl')])

import numpy as np
a = np.frombuffer(inherited, dtype=np.float32)
b = np.frombuffer(mine, dtype=np.float32)
d = np.abs(a - b)
print('components', a.size, 'max |diff|', float(d.max()), 'over 1e-3', int((d > 1e-3).sum()))
if d.max() > 0:
    idx = int(np.argmax(d))
    print('worst component index', idx, 'pixel', (idx // 4) % 257, (idx // 4) // 257, 'channel', idx % 4,
          'inherited', float(a[idx]), 'generalised', float(b[idx]))
