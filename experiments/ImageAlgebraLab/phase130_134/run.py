from pathlib import Path
import os
import re
import subprocess
import hashlib
import cv2
import numpy as np

root = Path(__file__).resolve().parents[3]
os.chdir(root/'output/ImageAlgebraLab/phase130_134')
os.environ['PATH'] = str(root/'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64')+';'+os.environ['VULKAN_SDK']+'/Bin;'+os.environ['PATH']
y,x = np.mgrid[:360,:640]
tile = np.ones((360,640,4),np.float32)
tile[:,:,:3] = np.stack([x/639,y/359,0.45+0*x],axis=2)
tile[:160,:,:3] = (((x[:160]+y[:160]*0.37)%64)<32)[...,None]
tile[160:240,:,:3] = ((x[160:240]%11)==0)[...,None]
tile[240:,480:,:3] = 0.6
print('chart',hashlib.sha256(tile.tobytes()).hexdigest())
np.tile(tile,(6,6,1)).tofile('input.bin')
names = ('native','color','light','linear')
for scale in (50,90):
    log = Path(f'{scale}.log')
    with log.open('wb') as f:
        subprocess.run(['./probe.exe','3840','2160','30','0',str(scale)],stdout=f,check=True)
    lines = re.sub(r'\x1b\[[0-9;]*m','',log.read_text(errors='replace'))
    times = np.array([s.split()[3:] for s in lines.splitlines() if s.startswith('frame ')],float)
    assert times.shape==(60,4) and np.all(times>0)
    views = []
    for i,name in enumerate(names):
        a = np.fromfile(name+'.bin',np.float32).reshape(2160,3840,4)
        assert np.isfinite(a).all() and np.all(a[:,:,3]==1)
        if i==0:
            ref = a
            digest = hashlib.sha256(a.tobytes()).hexdigest()
            if scale==50:
                expected = digest
            assert digest==expected
        err = np.abs(a[:,:,:3]-ref[:,:,:3])
        mse = np.square(err).mean(axis=2)
        print(scale,name,*np.round(np.percentile(times[:,i],[50,95]),5),
              *np.round([np.sqrt(mse.mean()),np.sqrt(mse.reshape(6,360,3840)[:,160:240].mean()),
                         err.max(),a.min(),a.max()],7),np.count_nonzero((a<0)|(a>1)),flush=True)
        views.append(np.hstack([cv2.resize(a,(480,270),interpolation=cv2.INTER_AREA),
                                cv2.resize(a[850:940,1290:1410],(360,270),interpolation=cv2.INTER_NEAREST)]))
    assert cv2.imwrite(f'{scale}.png',np.rint(np.clip(np.vstack(views)[:,:,2::-1],0,1)*255).astype('uint8'))
