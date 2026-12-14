"""Exercise partial groups using the first 257x131 pixels of the 4K chart."""
from pathlib import Path
import os
import subprocess
import shutil
import numpy as np

root=Path(__file__).resolve().parents[3]
out=root/'output/ImageAlgebraLab/phase148_152'
os.environ['PATH']=str(root/'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64')+';'+os.environ['VULKAN_SDK']+'/Bin;'+os.environ['PATH']
test=out/'odd'
test.mkdir(exist_ok=True)
os.chdir(test)
np.memmap(out/'input.bin',np.float32,'r',shape=(2160,3840,4))[:131,:257].tofile('input.bin')
for taps in (4,32):
    for i in range(6):
        shutil.copyfile(out/f'{taps}-{i}.dxil',f'{taps}-{i}.dxil')
    with open(f'{taps}.log','wb') as f:
        subprocess.run([out/'probe.exe','257','131','0','0',str(taps)],stdout=f,check=True,timeout=60)
    for j in range(2):
        a=np.fromfile(f'0-{j}.bin',np.float32).reshape(131,257,4)
        assert np.isfinite(a).all() and a.min()>=0 and a.max()<=1 and np.all(a[:,:,3]==1)
        for i in range(1,5):
            assert Path(f'{i}-{j}.bin').read_bytes()==a.tobytes()
    print(taps,'partial groups exact')
