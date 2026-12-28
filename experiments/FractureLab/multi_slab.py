"""Offline CUDA plate compositing. Layers in fixed display depth order."""
from fragment_preview import texture
from PIL import Image,ImageDraw
from pathlib import Path
import numpy as np, cupy as cp
import sys,time
W,H=960,720
kernel=cp.RawKernel(r'''
extern "C" __global__ void slabs(const unsigned char* src,const unsigned char* masks,
 const int* params,const double* R,int n,int mode,unsigned char* dst){
 int i=threadIdx.x+blockIdx.x*blockDim.x;
 if(i>=960*720)return;
 int x=i%960,y=i/960;
 double sum[3]={0,0,0},weight=1.;
 for(int j=0;j<n;j++){
   int u=x-params[3*j],v=y-params[3*j+1];
   if(u<0||u>=960||v<0||v>=720||!masks[j*960*720+v*960+u])continue;
   double r=R[j],reflection=mode==2?2*r/(1+r):r;
   int env=y*960+959-x;
   for(int c=0;c<3;c++){
     double e=src[env*3+c]/255.;
     sum[c]+=weight*reflection*e*e;
   }
   weight*=1-reflection;
   x=max(0,min(959,x+params[3*j+2]));
   if(mode==0)break;
 }
 for(int c=0;c<3;c++){
   double bg=src[(y*960+x)*3+c]/255.;
   dst[i*3+c]=__double2int_rn(255*sqrt(sum[c]+weight*bg*bg));
 }
}''','slabs')
def setup(root):
    ids=np.loadtxt(root/'glass_10_175_160.csv',delimiter=',')[:,0].reshape(-1,60,80)
    masks=[];params=[];coeff=[]
    for i in range(1,int(ids.max())+1):
        mask=np.any(ids==i,axis=0)
        yy,xx=np.where(mask)
        # Inspection pose: gather each extracted footprint around the image centre.
        dx=round(480-12*(xx.mean()+.5)+32*np.sin(2*i))
        dy=round(360-12*(yy.mean()+.5)+26*np.cos(3*i))
        a=np.deg2rad(38+7*(i%5));b=np.arcsin(np.sin(a)/1.52)
        r=.5*((np.sin(a-b)/np.sin(a+b))**2+(np.tan(a-b)/np.tan(a+b))**2)
        params.append((dx,dy,round((-1)**i*36*np.sin(a-b)/np.cos(b))))
        coeff.append(r)
        masks.append(mask.repeat(12,0).repeat(12,1))
    return np.array(masks,np.uint8),np.array(params,np.int32),np.array(coeff)
def reference(src,masks,params,R,mode):
    rgb=(src/255.)**2
    y,x=np.indices((H,W))
    w=np.ones((H,W));color=np.zeros_like(rgb);depth=np.zeros_like(x)
    for mask,(dx,dy,shift),r in zip(masks,params,R):
        u=x-dx;v=y-dy
        a=(u>=0)&(v>=0)&(u<W)&(v<H)&(mask[v.clip(0,H-1),u.clip(0,W-1)]>0)
        if mode==0:a&=depth==0
        depth[a]+=1
        if mode==2:r=2*r/(1+r)
        color[a]+=w[a,None]*r*rgb[y[a],W-1-x[a]]
        w[a]*=1-r
        x[a]=(x[a]+shift).clip(0,W-1)
    return np.rint(255*np.sqrt(color+w[:,:,None]*rgb[y,x])).astype('uint8'),depth
def run(root):
    src=np.ascontiguousarray(np.array(texture())[:,:,:3])
    args=(src,*setup(root));dev=tuple(map(cp.asarray,args))
    im=Image.new("RGB",(1200,340),"#132337");draw=ImageDraw.Draw(im)
    last=None
    with (root/'gpu.csv').open('w') as f:
        print("mode,layers,max_depth,overlap,resident_ms,total_ms,max_error,changed",file=f)
        for mode,label in enumerate(('First hit','Depth ordered','Internal reflections')):
            def gpu(data):
                out=cp.empty_like(data[0])
                kernel((2700,),(256,),(*data,np.int32(len(data[1])),np.int32(mode),out))
                return out
            ref,depth=reference(*args,mode)
            out=gpu(dev).get()
            timings=[]
            for transfer in (False,True):
                ts=[]
                for _ in range(15):
                    start=time.perf_counter()
                    if transfer:gpu(tuple(map(cp.asarray,args))).get()
                    else:gpu(dev)
                    cp.cuda.Stream.null.synchronize()
                    ts.append((time.perf_counter()-start)*1000)
                timings.append(np.median(ts))
            err=abs(out.astype(int)-ref).max()
            assert err<=1
            print(mode,len(args[1]),depth.max(),(depth>1).sum(),*timings,err,0 if last is None else (last!=out).any(2).sum(),sep=',',file=f)
            last=out
            im.paste(Image.fromarray(out).crop((330,245,630,475)).resize((396,304)),(400*mode,30))
            draw.text((12+400*mode,8),label)
    im.save(root/'gpu.png')
if __name__=='__main__':run(Path(sys.argv[1]))
