import os
from pathlib import Path
from test_draw import lab, out, sdk, env, ldc, link, run, reference
import subprocess as sp
import numpy as np
import hashlib, json, re, sys

folder=out.parent/'async'
folder.mkdir(exist_ok=True)

def build(d,api,bits,check):
    name='validate' if check else 'native'
    flags=['-d-version=Half'] if bits==16 else []
    if check:flags.append('-d-version=CheckGPU')
    obj=d/(name+'.obj')
    run(ldc,'-betterC','-O2','-c','-singleobj','-d-version='+api.upper(),
        '-d-version=HDR','-d-version=AsyncHDR',*flags,'-of='+str(obj),
        *[lab/(file+'.d') for file in ['compute',api,'tex'+api,'hdrpool','asynchdr','residency']])
    run(link,'/subsystem:console','/out:'+str(d/(name+'.exe')),obj,'dxgi.lib',
        'd3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',
        'libcmt.lib','libvcruntime.lib','libucrt.lib','kernel32.lib')

def shaders(d,api,bits):
    for i in range(8):
        path=d/f'{i}.bin'
        flags=['-spirv','-fspv-target-env=vulkan1.0'] if api=='vk' else []
        run(sdk/'Bin/dxc.exe' if api=='vk' else Path(os.environ['WindowsSdkVerBinPath'])/'x64/dxc.exe','-T','cs_6_0','-E','main',lab/'hdr.hlsl',
            '-D',f'HALF_STORAGE={int(bits==16)}','-D',f'SPECIAL_PASS={i}',*flags,'-Fo',path)
        if api=='vk':run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',path)

def execute(d,api,bits,mode,label,check=False):
    opts=env.copy()
    opts.pop('VK_INSTANCE_LAYERS',None)
    if check and api=='vk':
        opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',
                    VK_LAYER_VALIDATE_SYNC='1')
    command=[folder/'reference.exe',api,str(bits)] if mode=='ref' else [d/('validate.exe' if check else 'native.exe'),mode]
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

def oracle(d,bits):
    # All inputs are binary fractions. Match native FP16 stores on this adapter.
    pixels=np.memmap(d/'result.raw',mode='r',dtype='<f'+str(bits//8),shape=(2,2160,3840,4))
    for frame in range(2):
        index=np.arange(3840+17*2160+30)
        rgba=np.zeros((len(index),4))
        for step in range(4):
            k=index+11*step
            a=(k%5)[:,None]/4.
            color=np.column_stack([(k%4096)/1024.,(k%257-128)/256.,(k%31)/8.,np.ones(len(k))])
            value=color*a+rgba*(1-a)
            rounded=value.astype('f4' if bits==32 else 'f2')
            if bits==16:
                rounded=np.where(np.abs(rounded)>np.abs(value),np.nextafter(rounded,np.float16(0)),rounded)
            rgba=rounded.astype('f8')
        for row in range(0,2160,60):
            y,x=np.ogrid[row:row+60,:3840]
            expected=rgba[x+17*y+29*frame]
            block=pixels[frame,row:row+60]
            if not np.array_equal(block,expected):raise ValueError((frame,row,np.max(np.abs(block-expected))))
    if not (pixels.min()<0 and pixels.max()>1):raise ValueError('HDR range')

def main():
    reference(hdr=True)
    results={}
    for bits in [16,32]:
        expected=None
        for api in ['dx','vk']:
            d=folder/(api+str(bits))
            d.mkdir(exist_ok=True)
            shaders(d,api,bits)
            build(d,api,bits,True)
            build(d,api,bits,False)
            for mode in ['dual','single']:
                _,_,digest=execute(d,api,bits,mode,mode+'check',True)
                if expected is None:
                    oracle(d,bits)
                    expected=digest
                if digest!=expected:raise ValueError(d)
            print(d.name,'verified',expected,flush=True)
            modes=['ref','single','dual']
            data=results[d.name]={name:dict(ms=[],local=[],sha256=expected) for name in modes}
            for i in range(6):
                order=modes if i<3 else modes[::-1]
                for name in order[i%3:]+order[:i%3]:
                    ms,mem,digest=execute(d,api,bits,name,name+str(i))
                    if digest!=expected:raise ValueError((d,name,i,digest))
                    data[name]['ms'].extend(ms)
                    data[name]['local'].append(mem)
            for name,row in data.items():
                print(d.name,name,np.percentile(row['ms'],[50,90]),np.median(row['local'])/2**20,flush=True)
            (folder/'results.json').write_text(json.dumps(results,indent=2)+'\n')

if __name__=='__main__':main()
