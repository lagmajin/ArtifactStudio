"""Two ordered layers. Opaque test pattern seen through two cutout slabs."""
import cupy as cp
import numpy as np
from PIL import Image, ImageDraw
from fragment_preview import texture
from pathlib import Path
import sys,time
W,H=960,720
source=r'''
extern "C" __global__ void layers(const unsigned char *mask, const unsigned char *tex,
 unsigned char *dst,int mode,int thick,int offset,int glass){
 int i=blockIdx.x*blockDim.x+threadIdx.x;
 if(i>=960*720)return;
 int x=i%960,y=i/960,u=480+__double2int_rn((x-480-91)*1.25),v=y+48;
 bool face=u>=0 && u<960 && v>=0 && v<720 && mask[v*960+u];
 int side=0;
 if(mode>=2 && !face && v>=0 && v<720)
   for(int k=1;k<=thick;k++) if(x>=k){
     int a=480+__double2int_rn((x-k-480-91)*1.25);
     if(a>=0 && a<960 && mask[v*960+a]){side=k;break;}
   }
 int b=x-((mode==3 && face)?offset:0); b=b<0?0:b;
 int j=y*960+b;
 for(int c=0;c<3;c++){
   int bg=tex[3*j+c],col=bg;
   if(!mask[j]) col=glass ? (bg*3+((c==0)?46:188))/4:bg;
   if(side) col=glass ? (col+((c==0)?66:188))/2:90+side%9;
   if(face){
      int t=tex[3*(v*960+u)+c];
      col=mode==0||!glass?t:(col*3+t)/4;
   }
   dst[3*i+c]=col;
 }
}'''
warp=cp.RawKernel(source,'layers')
def reference(mask,tex,k,h,offset,glass):
    y,x=np.indices(mask.shape)
    v=y+48
    def locate(d):
        u=480+np.rint((x-d-571)*1.25).astype(int)
        ok=(u>=0)&(u<W)&(v<H)
        return u,ok & mask[v.clip(0,H-1),u.clip(0,W-1)]
    u,face=locate(0)
    side=np.zeros_like(x)
    if k>=2:
        for j in range(1,h+1):
            side[(side==0)&~face&locate(j)[1]&(x>=j)]=j
    b=np.maximum(0,x-(offset*face if k==3 else 0))
    bg=tex[y,b].astype(int)
    col=bg.copy()
    if glass:
        col[~mask[y,b]]=(3*bg[~mask[y,b]]+[46,188,188])//4
        col[side>0]=(col[side>0]+[66,188,188])//2
    else:
        col[side>0]=90+side[side>0,None]%9
    front=tex[v[face],u[face]].astype(int)
    col[face]=(3*col[face]+front)//4 if k and glass else front
    return col.astype('uint8')
def run(root):
    tex=np.ascontiguousarray(np.array(texture())[:,:,:3])
    canvas=Image.new('RGB',(1200,490),'#112030')
    d=ImageDraw.Draw(canvas)
    with (root/'layers.csv').open('w') as f:
        print('name,mode,gpu_ms,total_ms,mismatch,changed',file=f)
        for row,(name,nx,ny,depth) in enumerate([('glass3',80,60,36),('wall3',48,36,240)]):
            mask=np.loadtxt(root/(name+'_1.csv'),delimiter=',')[:,0].reshape(ny,nx)>0
            mask=mask.repeat(H//ny,0).repeat(W//nx,1)
            glass=row==0
            thick=round(.6*depth)
            # Orthographic lateral shift through a parallel slab, n_air/n_glass.
            offset=round(depth*(.6-.8*np.tan(np.arcsin(.6/1.52))))
            if not glass:offset=0
            A,B=cp.asarray(mask),cp.asarray(tex)
            def render(a,b):
                result=cp.empty_like(b)
                warp(((W*H+255)//256,),(256,),(a,b,result,*map(np.int32,(mode,thick,offset,glass))))
                return result
            last=None
            for mode,title in enumerate(['SINGLE','TWO LAYERS','CUT FACE','REFRACTION']):
                gpu=render(A,B).get()
                times=[]
                for transfer in (False,True):
                    values=[]
                    for _ in range(11):
                        t=time.perf_counter()
                        if transfer:render(cp.asarray(mask),cp.asarray(tex)).get()
                        else:render(A,B)
                        cp.cuda.Stream.null.synchronize()
                        values.append(1000*(time.perf_counter()-t))
                    times.append(np.median(values))
                ref=reference(mask,tex,mode,thick,offset,glass)
                err=np.count_nonzero((gpu!=ref).any(2))
                print(name,mode,*times,err,0 if last is None else np.count_nonzero((gpu!=last).any(2)),sep=',',file=f,flush=True)
                assert err==0
                last=gpu
                canvas.paste(Image.fromarray(gpu).crop((262,167,802,563)).resize((297,218)),(300*mode,245*row+24))
                d.text((300*mode+8,245*row+4),name+'   '+title,fill='white')
    canvas.save(root/'layers.png')
if __name__=='__main__':run(Path(sys.argv[1]))
