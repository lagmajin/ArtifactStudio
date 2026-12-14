from pathlib import Path
import os
import re
import subprocess
import hashlib
import cv2
import numpy as np

root = Path(__file__).resolve().parents[3]
os.chdir(root/'output/ImageAlgebraLab/phase125_129')
os.environ['PATH'] = str(root/'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64')+';'+os.environ['VULKAN_SDK']+'/Bin;'+os.environ['PATH']
y,x = np.mgrid[:360,:640]
tile = np.ones((360,640,4),np.float32)
tile[:,:,:3] = np.stack([x/639,y/359,0.45+0*x],axis=2)
tile[:160,:,:3] = (((x[:160]+y[:160]*0.37)%64)<32)[...,None]
tile[160:240,:,:3] = ((x[160:240]%11)==0)[...,None]
tile[240:,480:,:3] = 0.6
print('chart',hashlib.sha256(tile.tobytes()).hexdigest())
local = cv2.dilate(tile[:,:,0],None)-cv2.erode(tile[:,:,0],None)
views = []
for w,h in [(3840,2160),(7680,4320)]:
    for scale in (50,90):
        low = cv2.resize(tile,(640*scale//100,360*scale//100),interpolation=cv2.INTER_AREA)
        with open('input.bin','wb') as f:
            strip = np.tile(low,(1,w//640,1))
            for _ in range(h//360):
                strip.tofile(f)
        log = Path(f'{w}-{scale}.log')
        with log.open('wb') as f:
            subprocess.run(['./probe.exe',str(w),str(h),'50','0',str(scale)],stdout=f,check=True)
        lines = re.sub(r'\x1b\[[0-9;]*m','',log.read_text(errors='replace'))
        times = np.array([s.split()[3:] for s in lines.splitlines() if s.startswith('frame ')],float)
        assert times.shape==(100,3) and np.all(times>0)
        ref = np.tile(tile,(1,w//640,1))
        edge = np.tile(local>0.1,(1,w//640))
        def view(img):
            crop = img[128:208,80:240]
            return np.hstack([img,cv2.resize(crop,(720,360),interpolation=cv2.INTER_NEAREST)])
        views=[view(tile)]
        for i,name in enumerate(('linear','easu','nis')):
            data = np.memmap(name+'.bin',np.float32,'r',shape=(h,w,4))
            sums = np.zeros(3)
            outside = 0
            for j in range(0,h,360):
                a = data[j:j+360]
                assert np.isfinite(a).all() and np.max(np.abs(a[:,:,3]-1))<1e-5
                rgb = a[:,:,:3]
                outside += np.count_nonzero((rgb<0)|(rgb>1))
                err = np.square(rgb-ref[:,:,:3]).mean(axis=2)
                sums += [err.mean(dtype=float),err[edge].mean(dtype=float),err[~edge].mean(dtype=float)]
            views.append(view(data[360:720,640:1280].copy()))
            del a,rgb,data
            print(w,scale,name,*np.round(np.percentile(times[:,i],[50,95]),5),
                  *np.round(np.sqrt(sums*360/h),6),outside,flush=True)
        cv2.imwrite(f'{w}-{scale}.png',np.rint(np.clip(np.vstack(views)[:,:,2::-1],0,1)*255).astype('uint8'))
