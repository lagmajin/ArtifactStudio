from pathlib import Path
import os
import re
import subprocess
import hashlib
import cv2
import numpy as np

root = Path(__file__).resolve().parents[3]
os.chdir(root/'output/ImageAlgebraLab/phase148_152')
os.environ['PATH'] = str(root/'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64')+';'+os.environ['VULKAN_SDK']+'/Bin;'+os.environ['PATH']
y,x = np.mgrid[:360,:640]
tile = np.ones((360,640,4),np.float32)
tile[:,:,:3] = np.stack([x/639,y/359,0.45+0*x],axis=2)
tile[:160,:,:3] = (((x[:160]+y[:160]*0.37)%64)<32)[...,None]
tile[160:240,:,:3] = ((x[160:240]%11)==0)[...,None]
tile[240:,480:,:3] = 0.6
print('chart',hashlib.sha256(tile.tobytes()).hexdigest())
np.tile(tile,(6,6,1)).tofile('input.bin')
refs=[]
for taps in (32,4):
    log = Path(f'{taps}.log')
    with log.open('wb') as f:
        subprocess.run(['./probe.exe','3840','2160','30','0',str(taps)],stdout=f,check=True)
    lines = re.sub(r'\x1b\[[0-9;]*m','',log.read_text(errors='replace'))
    times = np.array([s.split()[3:] for s in lines.splitlines() if s.startswith('frame ')],float)
    assert times.shape==(60,5) and np.all(times>0)
    print(taps,np.percentile(times,[50,95],axis=0),flush=True)
    views=[]
    for j in range(2):
        for i in range(5):
            a=np.fromfile(f'{i}-{j}.bin',np.float32).reshape(2160,3840,4)
            assert np.isfinite(a).all() and np.all(a[:,:,3]==1) and a.min()>=0 and a.max()<=1
            if i==0:
                ref=a
                if taps==32:
                    refs.append(a)
                else:
                    diff=a[:,:,:3]-refs[j][:,:,:3]
                    print('error',j,np.sqrt(np.mean(diff**2,dtype=float)),np.abs(diff).max())

                views.append(np.hstack([cv2.resize(a,(480,270),interpolation=cv2.INTER_AREA),
                    cv2.resize(a[850:940,1290:1410],(360,270),interpolation=cv2.INTER_NEAREST)]))
            mismatch=np.any(a.view(np.uint32)!=ref.view(np.uint32),axis=2)
            print(taps,j,i,mismatch.sum(),mismatch.reshape(6,360,3840)[:,160:240].sum(),
                  np.abs(a-ref).max(),flush=True)
            assert not mismatch[::8].any() and not mismatch[7::8].any()
            assert not mismatch[:,::16].any() and not mismatch[:,15::16].any()
            assert not mismatch[:,[0,-1]].any() and not mismatch.any()
    assert cv2.imwrite(f'{taps}.png',np.rint(np.vstack(views)[:,:,2::-1]*255).astype('uint8'))
