import os
from pathlib import Path
from test_draw import lab, out, sdk, env, ldc, link, run, reference
import subprocess as sp
import numpy as np
import hashlib, json, re, sys

folder=out.parent/'mixed'
folder.mkdir(exist_ok=True)

def build(d,api,bits,check,trace=False,dedicated=False):
    name='validate' if check else 'native'
    flags=['-d-version=Half'] if bits==16 else []
    if trace:
        flags.append('-d-version=TraceMixed')
        name='trace'
    if dedicated:
        flags.append('-d-version=Dedicated')
        name='dedicated-'+name
    if check:flags.append('-d-version=CheckGPU')
    obj=d/(name+'.obj')
    run(ldc,'-betterC','-O2','-c','-singleobj','-d-version='+api.upper(),
        '-d-version=Mixed','-d-version=HDR','-d-version=AsyncHDR',*flags,'-of='+str(obj),
        *[lab/(file+'.d') for file in ['graphics'+api,'compute',api,'tex'+api,'hdrpool','asynchdr','residency']])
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

    for i in [0,4]:
        compiler=sdk/'Bin/dxc.exe' if api=='vk' else Path(os.environ['WindowsSdkVerBinPath'])/'x64/dxc.exe'
        run(compiler,'-T','cs_6_0','-E','main',lab/'hdr.hlsl','-D','FUSE=1',
            '-D',f'HALF_STORAGE={int(bits==16)}','-D',f'SPECIAL_PASS={i}',*flags,'-Fo',d/f'f{i}.bin')
        for stage in (['vs','ps'] if i==0 else ['ps']):
            name='vs' if stage=='vs' else 'ps'+str(i//4)
            run(compiler,'-T',stage+'_6_0','-E',stage+'Main',lab/'mixed.hlsl','-D',f'FRAME={i//4}',*flags,'-Fo',d/(name+'.bin'))
    if api=='vk':
        for path in d.glob('*.bin'):run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',path)

def execute(d,api,bits,mode,frames,fuse,label,check=False,trace=False,dedicated=False):
    opts=env.copy()
    opts.pop('VK_INSTANCE_LAYERS',None)
    if check and api=='vk':
        opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
    cmd=[folder/'reference.exe',api,str(bits)] if mode=='ref' else [d/('trace.exe' if trace else 'validate.exe' if check else 'native.exe'),mode]
    if dedicated:cmd[0]=d/('dedicated-'+cmd[0].name)
    path=d/'result.raw'
    path.unlink(missing_ok=True)
    proc=sp.run([*cmd,str(frames),'fused' if fuse else 'split'],cwd=d,env=opts,capture_output=True,timeout=90)
    log=(proc.stdout+proc.stderr).decode(errors='replace')
    (d/(label+'.log')).write_text(log,encoding='utf8')
    if proc.returncode or any(x in log for x in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR','ID3D12 ERROR']):
        raise RuntimeError(d,label,proc.returncode,log[-320:])
    if mode!='ref' and f'edges {2 if mode=="dual" else 0} ' not in log:raise ValueError(log)
    gpu=[float(t)/frames for t in re.findall('pair_ms ([0-9.]+)',log)]
    wall=[float(t)/frames for t in re.findall('wall_ms ([0-9.]+)',log)]
    mem=int(re.search('local ([0-9]+)',log)[1])
    if not mem or len(gpu)!=24 or len(wall)!=24 or min(gpu+wall)<=0:raise ValueError(log)
    if path.stat().st_size!=frames*2*3840*2160*4*bits//8:raise ValueError('size')
    with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    return gpu,wall,mem,digest

def oracle(d,bits):
    pixels=np.memmap(d/'result.raw',mode='r',dtype='<f'+str(bits//8),shape=(2,2,2160,3840,4))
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
    graphics=np.column_stack([(index%1024)/256.,(index%257-128)/256.,(index%31)/8.,np.ones(len(index))])
    for frame in range(2):
        for row in range(0,2160,60):
            y,x=np.ogrid[row:row+60,:3840]
            for channel,table in enumerate([rgba,graphics]):
                expected=table[x+17*y+29*frame]
                block=pixels[frame,channel,row:row+60]
                if not np.array_equal(block,expected):raise ValueError((frame,channel,row,np.max(np.abs(block-expected))))
    return {i:hashlib.sha256(pixels[:i]).hexdigest() for i in [1,2]}

cases={
 'ref1':('ref',1,False),'single1':('single',1,False),'dual1':('dual',1,False),
 'ref2':('ref',2,False),'single2':('single',2,False),'dual2':('dual',2,False),
 'refF':('ref',2,True),'singleF':('single',2,True),'dualF':('dual',2,True),
 'dualF1':('dual',1,True)
}

def main():
    reference(mixed=True)
    results={}
    for bits in [16,32]:
        expected=None
        for api in ['dx','vk']:
            d=folder/(api+str(bits))
            d.mkdir(exist_ok=True)
            shaders(d,api,bits)
            build(d,api,bits,True)
            build(d,api,bits,False)
            for name in ['dualF','dual2','single1']:
                _,_,_,digest=execute(d,api,bits,*cases[name],name+'check',True)
                if expected is None:expected=oracle(d,bits)
                if digest!=expected[cases[name][1]]:raise ValueError((d,name,digest))
            print(d.name,'verified',expected,flush=True)
            data=results[d.name]={name:dict(gpu=[],wall=[],local=[],sha256=expected[case[1]]) for name,case in cases.items()}
            for i in range(2):
                for name in (cases if not i else reversed(cases)):
                    gpu,wall,mem,digest=execute(d,api,bits,*cases[name],name+str(i))
                    if digest!=data[name]['sha256']:raise ValueError((d,name,i,digest))
                    data[name]['gpu'].extend(gpu)
                    data[name]['wall'].extend(wall)
                    data[name]['local'].append(mem)
                    print(d.name,name,i,np.median(gpu),flush=True)
            (folder/'results.json').write_text(json.dumps(results,indent=2)+'\n')

if __name__=='__main__':main()
