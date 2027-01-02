from test_draw import *
folder=out.parent/'live'
folder.mkdir(exist_ok=True)
def build(api,bits,check=False):
    d=folder/(api+str(bits))
    d.mkdir(exist_ok=True)
    flags=['-d-version='+v for v in ['Live','Fusion','AsyncHDR','HDR',api.upper()]+(['Half'] if bits==16 else [])+(['CheckGPU'] if check else [])]
    run(ldc,'-O2','-singleobj',*flags,'-of='+str(d/('check.exe' if check else 'live.exe')),
        *[lab/(m+'.d') for m in ['live','shadercache','compute',api,'tex'+api,'asynchdr','hdrpool','residency']],
        'dxgi.lib','d3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',cwd=d)
    return d
import hashlib,time,json
def dxc(api):
    return sdk/'Bin/dxc.exe' if api=='vk' else Path(os.environ['WindowsSdkVerBinPath'])/'x64/dxc.exe'
def identity(api):
    binary=dxc(api)
    h=hashlib.sha256()
    for file in [binary,binary.with_name('dxcompiler.dll'),binary.with_name('dxil.dll')]:
        if file.is_file():h.update(hashlib.sha256(file.read_bytes()).digest())
    return h.hexdigest()
def generator():
    obj=folder/'gen.obj'
    run(ldc,'-betterC','-O2','-c','-singleobj','-d-version=Live','-of='+str(obj),lab/'fusion.d',lab/'rendergraph.d')
    run(link,'/subsystem:console','/out:'+str(folder/'gen.exe'),obj,
        'libcmt.lib','libvcruntime.lib','libucrt.lib','kernel32.lib')
def sources(d,bits):
    for order in ['egkca','cegka']:
        run(folder/'gen.exe',str(bits),'fuse',order,cwd=d)
        if order=='egkca':shutil.copyfile(d/'1.hlsl',d/'2.hlsl')
    (d/'invalid.hlsl').write_text('invalid syntax !')
    np.array([[1.125,.875,1,2,.5,.5,.625,.25],
              [1,.75,1.25,1,1,.25,.5,.125],
              [.875,1.125,1,.5,.75,.625,.875,.5]],dtype='<f4').tofile(d/'profiles.bin')
def invoke(d,api,bits,ident,mode,phase=0,check=False,label=''):
    cfg=env.copy()
    cfg['LAB_SHADER_CACHE']=str(d/cache_id)
    cfg.pop('VK_INSTANCE_LAYERS',None)
    if check and api=='vk':cfg.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
    cmd=[folder/'reference.exe',api,str(bits),'2',str(phase)] if mode=='ref' else [
        d/('check.exe' if check else 'live.exe'),dxc(api),ident,mode,str(phase)]
    raw=d/'result.raw'
    raw.unlink(missing_ok=True)
    r=sp.run(cmd,cwd=d,env=cfg,capture_output=True,timeout=120)
    log=(r.stdout+r.stderr).decode(errors='replace')
    (d/f'{mode}{phase}{label}.log').write_text(log,encoding='utf8')
    if r.returncode or any(x in log for x in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR']):
        raise RuntimeError(d,mode,r.returncode,log[:400])
    return log
def read_image(d,bits,phase):
    path=d/'result.raw'
    image=np.memmap(path,mode='r',dtype='<f'+str(bits//8),shape=(2160,3840,4))
    assert path.stat().st_size==image.nbytes
    opacity=[.625,.5,.875][phase]
    expected=np.array([0,.25,.5,1])*opacity
    for row in range(0,2160,120):
        y,x=np.ogrid[row:row+120,:3840]
        block=image[row:row+120]
        if not np.array_equal(block[:,:,3],expected[(x+17*y)%4]) or not np.isfinite(block).all():
            raise ValueError((phase,row))
    return hashlib.sha256(image).hexdigest()

def number(log,key):
    return float(re.search(key+r' ([0-9.]+)',log)[1])

def uncached(d,api,index):
    flags=['-spirv','-fspv-target-env=vulkan1.0'] if api=='vk' else ['-Gis']
    start=time.perf_counter()
    for i,src in enumerate([0,index]):
        run(dxc(api),*flags,'-E','main','-T','cs_6_0',f'{src}.hlsl','-Fo',f'{i}.bin',cwd=d)
    return (time.perf_counter()-start)*1000

def main():
    global cache_id
    generator()
    reference(fusion=True,live=True)
    report={}
    for bits in [16,32]:
        for api in ['dx','vk']:
            key=api+str(bits)
            d=build(api,bits)
            build(api,bits,True)
            sources(d,bits)
            ident=identity(api)
            data=report[key]=dict(cold=[],warm=[],dxc=[],uncached=[],hashes=[],
                run=dict(gpu=[],pso=[],local=[]),ref=dict(gpu=[],pso=[],local=[]))
            for i in range(3):
                cache_id='cache-'+str(time.time_ns())
                cold=invoke(d,api,bits,ident,'prepare',label=f'cold{i}')
                warm=invoke(d,api,bits,ident,'prepare',label=f'warm{i}')
                if 'hits 0 misses 2' not in cold or 'hits 2 misses 0' not in warm:raise ValueError(cold+warm)
                data['cold'].append(number(cold,'prepare'))
                data['dxc'].append(number(cold,'dxc'))
                data['warm'].append(number(warm,'prepare'))
                originals=[(d/f'{j}.bin').read_bytes() for j in range(2)]
                data['uncached'].append(uncached(d,api,1))
                if originals!=[(d/f'{j}.bin').read_bytes() for j in range(2)]:raise ValueError('bytecode mismatch')
            if api=='vk':
                for i in range(2):run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',d/f'{i}.bin')
            log=invoke(d,api,bits,ident,'run',check=True,label='check')
            checked=read_image(d,bits,0)
            for phase in range(3):
                digests=[]
                for mode in (['run','ref'] if phase!=1 else ['ref','run']):
                    log=invoke(d,api,bits,ident,mode,phase)
                    if mode=='run' and 'hits 2' not in log:raise ValueError(log)
                    digests.append(read_image(d,bits,phase))
                    row=data[mode]
                    row['pso'].append(number(log,'pso'))
                    row['local'].append(number(log,'local')/2**20)
                    times=list(map(float,re.findall(r'(?:gpu|pair)_ms ([0-9.]+)',log)))
                    if len(times)!=24 or min(times)<=0:raise ValueError(times)
                    row['gpu'].extend(times)
                if digests[0]!=digests[1] or (phase==0 and checked!=digests[0]):raise ValueError((key,phase,digests))
                data['hashes'].append(digests[0])
                print(key,phase,digests[0][:12],flush=True)
            if len(set(data['hashes']))!=3:raise ValueError('stale frame')
            before=set((d/cache_id).glob('*.blob'))
            log=invoke(d,api,bits,ident,'fail',check=True)
            if read_image(d,bits,0)!=checked or set((d/cache_id).glob('*.blob'))!=before:raise ValueError('fallback')
            log=invoke(d,api,bits,ident,'swap',check=True)
            swapped=read_image(d,bits,0)
            if swapped==checked or 'misses 1' not in log:raise ValueError('swap')
            data['swap']={k:number(log,k) for k in ['async','frames','publish']}
            if data['swap']['frames']<1:raise ValueError('no progress')
            uncached(d,api,2)
            invoke(d,api,bits,ident,'ref',label='changed')
            if read_image(d,bits,0)!=swapped:raise ValueError('changed output')
            log=invoke(d,api,bits,ident,'swap',label='cached')
            if 'misses 0' not in log or read_image(d,bits,0)!=swapped:raise ValueError('reuse')
            # Damage just one entry of this newly created test cache.
            next(iter(before)).write_bytes(b'broken')
            log=invoke(d,api,bits,ident,'prepare',label='repair')
            if 'hits 1 misses 1' not in log:raise ValueError(log)
            print(key,'OK',data['swap'],flush=True)
            (folder/'results.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
