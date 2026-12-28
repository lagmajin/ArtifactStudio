"""Offline nearest UV gather with orthographic depth, no Artifact UI dependency."""
from fragment_preview import texture
from pathlib import Path
import numpy as np
import cupy as cp
from PIL import Image,ImageDraw
import time,sys
W,H=960,720
kernel=cp.RawKernel(r'''
extern "C" __global__ void warpPlate(const unsigned int* src,const int* ids,
const double* mat,int n,unsigned int* dst){
 int i=blockIdx.x*blockDim.x+threadIdx.x;
 if(i>=960*720)return;
 int x=i%960,y=i/960;
 double best=1.e20;
 unsigned int pixel=ids[i]?0:src[i];
 for(int k=0;k<n;k++){
  const double* m=mat+9*k;
  int u=__double2int_rn(m[0]*x+m[1]*y+m[2]);
  int v=__double2int_rn(m[3]*x+m[4]*y+m[5]);
  if(u<0||u>=960||v<0||v>=720)continue;
  int j=v*960+u;
  double z=m[6]*x+m[7]*y+m[8];
  if(ids[j]==k+1 && z<best){pixel=src[j];best=z;}
 }
 dst[i]=pixel;
}''','warpPlate')
def cpu(src,ids,mat):
    y,x=np.indices(ids.shape)
    best=np.full(ids.shape,1e20)
    dst=np.where(ids==0,src,0)
    for k,m in enumerate(mat,1):
        u,v,z=[a*x+b*y+c for a,b,c in m]
        u=np.rint(u).astype(int);v=np.rint(v).astype(int)
        ok=(u>=0)&(v>=0)&(u<W)&(v<H)&(z<best)
        u=u.clip(0,W-1);v=v.clip(0,H-1)
        ok&=ids[v,u]==k
        dst[ok]=src[v[ok],u[ok]];best[ok]=z[ok]
    return dst
def bench(root,name,f):
    points=np.loadtxt(root/(name+'_poly.csv'),delimiter=',')
    poses=np.atleast_2d(np.loadtxt(root/(name+'_map.csv'),delimiter=','))
    mask=Image.new('I',(W,H));d=ImageDraw.Draw(mask)
    mats=[]
    for k,row in enumerate(poses,1):
        d.polygon([tuple(p*4000+[480,360]) for p in points[points[:,0]==k,1:]],fill=k)
        a,b,R=row[:3],row[3:6],row[6:].reshape(3,3).T
        proj=np.array([[1,0,.45],[0,1,-.2]])
        inv=np.linalg.inv(proj@R[:,:2])
        origin=np.array([480,360])
        t=inv@(-origin-4000*(proj@b))
        mats.append(np.vstack([np.column_stack([inv,t+origin+4000*a[:2]]),
                               np.r_[R[2,:2]@inv,R[2,:2]@t+b[2]*4000]]))
    ids=np.array(mask,dtype=np.int32)
    mat=np.ascontiguousarray(mats)
    src=np.array(texture()).view(np.uint32).reshape(H,W)
    def gpu(A,B,C):
        dst=cp.empty((H,W),cp.uint32)
        kernel(((H*W+255)//256,),(256,),(A,B,C,np.int32(len(C)),dst))
        return dst
    args=tuple(map(cp.asarray,(src,ids,mat)))
    gpu(*args).get()
    def measure(call,n):
        times=[]
        for _ in range(n):
            t=time.perf_counter();res=call();cp.cuda.Stream.null.synchronize()
            times.append((time.perf_counter()-t)*1000)
        return res,np.median(times)
    ref,ct=measure(lambda:cpu(src,ids,mat),3)
    _,gt=measure(lambda:gpu(*args),15)
    result,total=measure(lambda:gpu(*map(cp.asarray,(src,ids,mat))).get(),9)
    identity=np.tile(np.eye(3),(len(mat),1,1))
    assert np.array_equal(gpu(args[0],args[1],cp.asarray(identity)).get(),src)
    print(name,ct,gt,total,np.count_nonzero(result!=ref),np.count_nonzero(result==0),sep=',',file=f,flush=True)
    Image.fromarray(result.view(np.uint8).reshape(H,W,4)).save(root/(name+'_cuda.png'))
if __name__=='__main__':
    root=Path(sys.argv[1])
    with (root/'cuda.csv').open('w') as f:
        print('case,cpu_ms,gpu_ms,roundtrip_ms,differ,holes',file=f)
        for name in ('glass2','wall2'):bench(root,name,f)
