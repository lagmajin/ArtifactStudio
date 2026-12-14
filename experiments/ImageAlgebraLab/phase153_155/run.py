"""SimpleBench v1. Results and captures stay in the ignored output directory."""
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess

import cv2
import numpy as np

root=Path(__file__).resolve().parents[3]
os.chdir(root/'output/ImageAlgebraLab/phase153_155')
os.environ['PATH']=str(root/'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64')+';'+os.environ['VULKAN_SDK']+'/Bin;'+os.environ['PATH']
names=['direct','separable','tile16','tile32','fused']
report={}
for w,h in [(257,131),(1920,1080),(3840,2160),(7680,4320)]:
    log=Path(f'{w}.log')
    with log.open('wb') as f:
        subprocess.run(['./probe.exe',str(w),str(h),'20' if w>257 else '0'],stdout=f,check=True)
    text=re.sub(r'\x1b\[[0-9;]*m','',log.read_text(errors='replace'))
    image=np.memmap('reference.bin',np.float32,'r',shape=(h,w,4))
    alpha=image[:,:,3]
    assert np.isfinite(image).all() and alpha.min()>=0 and alpha.max()<=1
    result=dict(gpu=next(line for line in text.splitlines() if line.startswith('gpu ')),
                sha256=hashlib.sha256(image).hexdigest(),minimum=float(image.min()),maximum=float(image.max()))
    # Display only: compress positive HDR values and show alpha separately.
    def preview(a):
        rgb=np.maximum(a[:,:,2::-1],0)
        return np.vstack((rgb/(1+rgb),np.repeat(a[:,:,3:],3,axis=2)))
    if w==3840:
        view=np.hstack([preview(cv2.resize(image,(480,270),interpolation=cv2.INTER_AREA)),
                        preview(cv2.resize(image[:90,:160],(480,270),interpolation=cv2.INTER_NEAREST))])
        assert cv2.imwrite('preview.png',np.rint(view*255).astype('uint8'))
    del alpha,image
    if w>257:
        frames=[line.split()[1:] for line in text.splitlines() if line.startswith('frame ')]
        assert [(int(a),int(b)) for a,b,*_ in frames]==[(i,j) for i in range(2) for j in range(20)]
        values=np.array([row[2:] for row in frames],float)
        assert values.shape==(40,5) and np.isfinite(values).all() and values.min()>0
        result['p50_p95_ms']=dict(zip(names,np.percentile(values,[50,95],axis=0).T.tolist()))
    print(w,result,flush=True)
    report[w]=result
Path('summary.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')
