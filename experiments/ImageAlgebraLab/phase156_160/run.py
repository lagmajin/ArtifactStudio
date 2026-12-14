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
os.chdir(root/'output/ImageAlgebraLab/phase156_160')
os.environ['PATH']=str(root/'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64')+';'+os.environ['VULKAN_SDK']+'/Bin;'+os.environ['PATH']
names=['direct','tile16','front16','back16','front24','back24','half']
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
    approx=np.memmap('half.bin',np.float32,'r',shape=(h,w,4))
    total=boundary=peak=alpha_peak=0.
    changed=n=0
    for start in range(0,h,128):
        sl=slice(start,start+128)
        a=approx[sl]
        assert np.isfinite(a).all() and a[:,:,3].min()>=0 and a[:,:,3].max()<=1
        diff=np.abs(a-image[sl])
        rgb=diff[:,:,:3]
        mask=(alpha[sl]>0)&(alpha[sl]<1)
        total+=np.square(rgb).sum(dtype=float)
        boundary+=np.square(rgb[mask]).sum(dtype=float)
        n+=mask.sum()
        peak=max(peak,float(rgb.max()))
        changed+=int(np.count_nonzero(diff[:,:,3]))
        alpha_peak=max(alpha_peak,float(diff[:,:,3].max()))
    result['half']=dict(rmse=float(np.sqrt(total/(w*h*3))),partial_alpha_rmse=float(np.sqrt(boundary/(n*3))),
                        max_rgb=peak,alpha_changes=changed,max_alpha=alpha_peak)
    if w==3840:
        delta=np.abs(approx[:90,:160,:3]-image[:90,:160,:3])
        assert cv2.imwrite('delta.png',cv2.resize(np.rint(np.clip(delta[:,:,::-1]*32,0,1)*255).astype('uint8'),
                                                  (640,360),interpolation=cv2.INTER_NEAREST))
    del a,approx,alpha,image
    if w>257:
        frames=[line.split()[1:] for line in text.splitlines() if line.startswith('frame ')]
        assert [(int(a),int(b)) for a,b,*_ in frames]==[(i,j) for i in range(2) for j in range(20)]
        values=np.array([row[2:] for row in frames],float)
        assert values.shape==(40,7) and np.isfinite(values).all() and values.min()>0
        result['p50_p95_ms']=dict(zip(names,np.percentile(values,[50,95],axis=0).T.tolist()))
    print(w,result,flush=True)
    report[w]=result
Path('summary.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')
