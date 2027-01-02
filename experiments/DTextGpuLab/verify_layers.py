from pathlib import Path
import json, hashlib
import numpy as np
import cv2

base=Path(__file__).resolve().parents[2]/'output/d-gpu/layers'
data=json.loads((base/'results.json').read_text())
textures=[np.memmap(base/f'input{i}.raw','<f2','r',shape=(1024,1024,4)) for i in range(6)]

def sample(i,u,v):
    a,b=u>>4,v>>4
    fx,fy=[(k&15).astype('f4')[:,None]/16 for k in (u,v)]
    def fetch(x,y):
        valid=(x>=0)&(x<1024)&(y>=0)&(y<1024)
        return textures[i][y.clip(0,1023),x.clip(0,1023)].astype('f4')*valid[:,None]
    return ((1-fx)*fetch(a,b)+fx*fetch(a+1,b))*(1-fy)+((1-fx)*fetch(a,b+1)+fx*fetch(a+1,b+1))*fy

def oracle(x,y,dtype):
    def store(v):
        return v.astype(dtype).astype('f4')
    def over(bg,s):
        return store(s+(1-s[:,3:])*bg)
    blur=np.zeros((len(x),4),'f4')
    for j in range(-1,2):
        for i in range(-1,2):
            a,b=(x+i).clip(0,3839),(y+j).clip(0,2159)
            u,v=8*a+2*b-6000,-2*a+8*b+2600
            s=sample(1,u,v)*sample(4,u,v)[:,:1]*sample(5,4*a+512,7*b+640)[:,3:]
            blur+=s*((2-abs(i))*(2-abs(j))/16)
    bg=store(sample(0,5*x-1408,8*y-448))
    v=over(bg,blur)
    v=over(v,sample(2,13*x-3*y-21000,3*x+13*y-10000))
    return over(v,sample(3,18*x+2*y-12000,-2*x+18*y-18500))

rng=np.random.default_rng(239)
x,y=[np.r_[rng.integers(n,size=32768),np.tile([0,1,7,8,n-1,n-2],128),rng.integers(n//8,size=4096)*8] for n in (3840,2160)]
for bits in ('16','32'):
    dt='<f'+str(int(bits)//8)
    expected=oracle(x,y,dt)
    hashes=[{data[api+bits][mode][kind+str(p)]['sha'] for api in ('dx','vk') for mode in ('split','auto') for kind in ('run','ref')} for p in range(3)]
    assert all(len(h)==1 for h in hashes) and len(set.union(*hashes))==3
    for api in ('dx','vk'):
        for mode in ('auto','split'):
            path=base/(api+bits)/mode/'result.raw'
            with path.open('rb') as f:
                assert hashlib.file_digest(f,'sha256').hexdigest() in hashes[2]
            a=np.memmap(path,dt,'r',shape=(2160,3840,4))
            assert np.isfinite(a).all()
            diff=np.abs(a[y,x].astype('f4')-expected).max(axis=0)
            print(api,bits,mode,len(x),diff)
            assert diff.max()<=1e-6
    assert a.min()<0 and a.max()>1 and a[:,:,3].min()==0 and a[:,:,3].max()==1

def preview(name,v):
    y,x=np.ogrid[:v.shape[0],:v.shape[1]]
    rgb=np.maximum(0,v[:,:,:3]+(1-v[:,:,3:])*(.1+.2*((x//20+y//20)%2))[:,:,None])
    assert cv2.imwrite(str(base/name),np.rint((rgb/(1+rgb))**(1/2.2)*255).astype('u1')[:,:,::-1])
preview('preview.png',a[::4,::4])
preview('detail.png',a[600:900,870:1260])
