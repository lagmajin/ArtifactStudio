import ctypes as c
import numpy as np
from build_canvas import build
from test_draw import out,ldc,sdk,link,run
import os
import time
import subprocess
import sys

def test(api):
    d=out.parent/'canvas'/api
    build(api,d,ldc,sdk/'Bin/dxc.exe',True)
    run(link,'/dll','/out:canvas.dll','canvas.obj','dxgi.lib',
        'd3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',
        'libucrt.lib','libcmt.lib','libvcruntime.lib','kernel32.lib',
        *(['/export:dg_vk_canvas_devices'] if api=='vk' else []),
        '/export:dg_canvas_allocations','/export:dg_resize','/export:dg_release','/export:dg_over',cwd=d)
    lib=c.CDLL(str(d/'canvas.dll'))
    u=c.c_uint64
    lib.dg_canvas_allocations.restype=u
    if api=='vk': lib.dg_vk_canvas_devices.restype=u
    lib.dg_resize.restype=u
    lib.dg_resize.argtypes=[u,c.c_uint,c.c_uint]
    lib.dg_release.argtypes=[u]
    lib.dg_over.argtypes=[u,c.c_void_p,u,c.c_void_p,u,c.c_uint,c.c_uint,c.c_int,c.c_int]
    t=0
    rng=np.random.default_rng(123)
    for w,h in [(1,1),(257,131),(251,128),(257,131),(1920,1080),(65,37)]:
        old=t
        t=lib.dg_resize(t,w,h)
        assert t and t!=old and lib.dg_resize(t,w,h)==t
        assert not lib.dg_release(old) and not lib.dg_resize(t,0,h)
        for x,y in [(0,0),(-2,3),(5,-4),(w,0)]:
            a=rng.integers(0,256,(h,w+3,4),dtype=np.uint8)
            b=rng.integers(0,256,(h+3,w+5,4),dtype=np.uint8)
            for v in (a,b):
                v[:,:,:3]=np.minimum(v[:,:,:3],v[:,:,3:])
            ref=a.copy()
            yy,xx=max(y,0),max(x,0)
            dst=ref[yy:max(yy,min(h,y+h+3)),xx:w]
            src=b[yy-y:yy-y+dst.shape[0],xx-x:xx-x+dst.shape[1]].astype('u4')
            m=dst.astype('u4')*(255-src[:,:,3:])
            if dst.size: dst[:]=src+((m+(m>>8)+128)>>8)
            args=(a.ctypes.data,a.strides[0],b.ctypes.data,b.strides[0],w+2,h+3,x,y)
            assert not lib.dg_over(old,*args)
            assert lib.dg_over(t,*args)
            np.testing.assert_array_equal(a,ref)
        print(api,w,h,t,flush=True)
        if w==1920:
            # Same input with feedback into the destination. Includes both transfers and wait.
            args=(*args[:-2],0,0)
            samples=[]
            for i in range(35):
                start=time.perf_counter_ns()
                assert lib.dg_over(t,*args)
                if i>=5:
                    samples.append((time.perf_counter_ns()-start)/1e6)
            print('1080p ms median/p95',np.percentile(samples,[50,95]),flush=True)
    assert lib.dg_canvas_allocations()==4
    if api=='vk': assert lib.dg_vk_canvas_devices()==1
    assert lib.dg_release(t) and not lib.dg_release(t)

if __name__=='__main__':
    os.environ['VK_INSTANCE_LAYERS']='VK_LAYER_KHRONOS_validation'
    if len(sys.argv)==2:
        test(sys.argv[1])
    else:
        for api in ('dx','vk'):
            result=subprocess.run([sys.executable,'-B',__file__,api],
                                  capture_output=True,timeout=120)
            log=result.stdout+result.stderr
            print(log.decode(errors='replace'),flush=True)
            result.check_returncode()
            if any(marker in log for marker in (b'VUID-',b'Validation Error',b'ID3D12',b'SYNC-HAZARD')):
                raise RuntimeError('GPU validation failed')
            if api=='dx' and b'DX validation enabled' not in log:
                raise RuntimeError('missing debug layer')
