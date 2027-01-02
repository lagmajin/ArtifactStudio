import os
from pathlib import Path
from test_draw import lab, out, sdk, env, ldc, link, run, reference
import subprocess as sp
import numpy as np
import hashlib, json, re, sys

folder=out.parent/'fusion'
folder.mkdir(exist_ok=True)

def build(d,api,bits,check):
    name='validate' if check else 'native'
    flags=['-d-version=Half'] if bits==16 else []
    if check:flags.append('-d-version=CheckGPU')
    obj=d/(name+'.obj')
    run(ldc,'-betterC','-O2','-c','-singleobj','-d-version='+api.upper(),
        '-d-version=Fusion','-d-version=HDR','-d-version=AsyncHDR',*flags,'-of='+str(obj),
        *[lab/(file+'.d') for file in ['compute',api,'tex'+api,'hdrpool','asynchdr','residency']])
    run(link,'/subsystem:console','/out:'+str(d/(name+'.exe')),obj,'dxgi.lib',
        'd3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',
        'libcmt.lib','libvcruntime.lib','libucrt.lib','kernel32.lib')

def execute(d,api,bits,mode,label,count,check=False):
    opts=env.copy()
    opts.pop('VK_INSTANCE_LAYERS',None)
    if check and api=='vk':
        opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',
                    VK_LAYER_VALIDATE_SYNC='1')
    command=[folder/'reference.exe',api,str(bits)] if mode=='ref' else [d/('validate.exe' if check else 'native.exe'),mode]
    command.append(str(count))
    path=d/'result.raw'
    path.unlink(missing_ok=True)
    proc=sp.run(command,cwd=d,env=opts,capture_output=True,timeout=90)
    log=(proc.stdout+proc.stderr).decode(errors='replace')
    (d/(label+'.log')).write_text(log,encoding='utf8')
    if proc.returncode or any(x in log for x in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR','ID3D12 ERROR']):
        raise RuntimeError(d,label,proc.returncode,log[-500:])
    if mode!='ref' and f'edges {2 if mode=="dual" else 0} ' not in log:raise ValueError(log)
    ms=list(map(float,re.findall('pair_ms ([0-9.]+)',log)))
    mem=int(re.search('local ([0-9]+)',log)[1])
    if not mem or len(ms)!=24 or min(ms)<=0:raise ValueError(log)
    with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    return ms,mem,digest

def compiler():
    obj=folder/'fusion.obj'
    run(ldc,'-betterC','-O2','-c','-singleobj','-of='+str(obj),lab/'fusion.d',lab/'rendergraph.d')
    run(link,'/subsystem:console','/out:'+str(folder/'fusion.exe'),obj,
        'libcmt.lib','libvcruntime.lib','libucrt.lib','kernel32.lib')

def generate(d,api,bits,mode,chain='cegka'):
    d.mkdir(exist_ok=True,parents=True)
    count=int(sp.check_output([folder/'fusion.exe',str(bits),mode,chain],cwd=d,env=env))
    if count!=(2 if mode=='fuse' else len(chain)+1):raise ValueError(count)
    flags=['-spirv','-fspv-target-env=vulkan1.0'] if api=='vk' else ['-Gis']
    for i in range(count):
        path=d/f'{i}.bin'
        run(sdk/'Bin/dxc.exe' if api=='vk' else Path(os.environ['WindowsSdkVerBinPath'])/'x64/dxc.exe',
            '-T','cs_6_0','-E','main',d/f'{i}.hlsl',*flags,'-Fo',path)
        if api=='vk':run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',path)
    return count

def cpu(bits,chain):
    k=np.arange(3840+2160*17)
    a=np.where(k%4==3,1.,(k%4)/4.).astype('f4')[:,None]
    rgb=np.column_stack([(k%2048-256)/256.,(k%257-128)/128.,(k%509)/128.]).astype('f4')
    v=np.column_stack([rgb*a,a])
    for op in chain:
        x=v[:,:3]/np.where(v[:,3:]>0,v[:,3:],np.float32(1))
        if op=='c':x=(x-.25)*np.array([1.125,.875,1],dtype='f4')+.25
        if op=='e':x*=2
        if op=='g':x=np.sign(x)*np.sqrt(np.abs(x))
        if op=='k':x=x*.75+np.maximum(x-.25,0)*.5-np.maximum(x-1,0)*.75
        if op=='a':v*=.625
        else:v[:,:3]=x*v[:,3:]
        if bits==16:
            if np.any((v!=0)&(np.abs(v)<2**-14)) or np.abs(v).max()>65504:raise ValueError('range')
            h=v.astype('f2')
            v=np.where(np.abs(h)>np.abs(v),np.nextafter(h,np.float16(0)),h).astype('f4')
    return v

def verify(d,bits,chain):
    img=np.fromfile(d/'result.raw','<f'+str(bits//8)).reshape(2160,3840,4)
    lut=cpu(bits,chain)
    err=0
    different=0
    for row in range(0,2160,60):
        y,x=np.ogrid[row:row+60,:3840]
        block=img[row:row+60]
        expected=lut[x+17*y]
        if not np.isfinite(block).all() or not np.array_equal(block[:,:,3],expected[:,:,3]):raise ValueError('alpha')
        different+=int(np.any(block!=expected,axis=2).sum())
        err=max(err,float(np.abs(block-expected).max()))
    print(d,chain,'max error',err,'pixels',different,flush=True)
    # Always report nonzero CPU deltas. GPU-to-GPU equivalence stays bit exact.
    if not (img.min()<0 and img.max()>1):raise ValueError('range')
    if bits==16 and err:raise ValueError('half-store mismatch')
    # Observed FP32 result on the reference adapter. Flag any regression, while
    # still reporting the measured nonzero difference from the CPU separately.
    if bits==32 and chain=='cegka' and err>3.5762786865234375e-7:
        raise ValueError('FP32 error exceeds measured baseline')
    return dict(max_error=err,different_pixels=different)

def main():
    compiler()
    reference(fusion=True)
    results={}
    for bits in [16,32]:
        expected=None
        for api in ['vk','dx']:
            key=api+str(bits)
            cases={}
            for mode in ['split','fuse']:
                d=folder/key/mode
                n=generate(d,api,bits,mode)
                build(d,api,bits,True)
                build(d,api,bits,False)
                _,_,digest=execute(d,api,bits,'single','validation',n,True)
                metrics=verify(d,bits,'cegka')
                if expected is None:expected=digest
                if digest!=expected:raise ValueError((key,mode,digest,expected))
                for backend in ['ref','single']:cases[backend+mode]=(d,backend,n)
            data=results[key]={k:dict(ms=[],local=[],sha256=expected,cpu=metrics) for k in cases}
            for i in range(3):
                names=list(cases)
                if i==1:names.reverse()
                if i==2:names=names[2:]+names[:2]
                for name in names:
                    d,backend,n=cases[name]
                    ms,mem,digest=execute(d,api,bits,backend,backend+str(i),n)
                    if digest!=expected:raise ValueError((key,name,digest,expected))
                    data[name]['ms'].extend(ms)
                    data[name]['local'].append(mem)
                    print(key,name,i,np.median(ms),flush=True)
            (folder/'results.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
