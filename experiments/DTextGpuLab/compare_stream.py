from compare_tiles import *
folder=out.parent/'stream'
folder.mkdir(exist_ok=True)
def build(api,check=False):
    d=folder/api
    d.mkdir(exist_ok=True)
    flags=['-d-version='+v for v in ['StreamGPU','Animation','Layers','Live','Fusion','AsyncHDR','HDR',api.upper(),'Half']+(['CheckGPU'] if check else [])]
    run(ldc,'-O2','-singleobj','-J'+str(lab),*flags,'-of='+str(d/('check.exe' if check else 'bench.exe')),
        *[lab/(m+'.d') for m in ['tilehash','streaming','tiles','stream'+api,'persistent','shadercache','compute',api,'tex'+api,'asynchdr','hdrpool','residency']],
        'bcrypt.lib','dxgi.lib','d3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',cwd=d)
def inputs():
    src=out.parent/'tiles'
    if not (src/'input0.raw').exists():fixtures()
    tex=[np.fromfile(src/f'input{i}.raw','<f2').reshape(1024,1024,4).astype('f4') for i in range(5)]
    manifest={}
    for i in range(100):
        y,x=(i*83)%512,(i*139)%512
        a=cv2.resize(tex[i%4][y:y+512,x:x+512] if i else tex[0],(256,256),interpolation=cv2.INTER_AREA)
        a[:,:,:3]*=.7+i*.006
        if i:a*=tex[4][::4,::4,:1]
        path=folder/f'input{i}.raw'
        a.astype('<f2').tofile(path)
        manifest[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
    assert len(set(manifest.values()))==100
    (folder/'inputs.json').write_text(json.dumps(manifest,indent=2))
def setup_stream():
    inputs()
    for api in ('dx','vk'):
        build(api)
        build(api,True)
    reference(fusion=True,live=True,ring=True,layers=True,animation=True,tiles=True,stream=True)
if __name__=='__main__' and 'setup' in sys.argv:setup_stream()
def bench(api,variant,mode,cache):
    ref=variant in ('ref','refearly')
    capture=mode=='capture'
    d=folder/api/('early' if variant=='refearly' else 'direct' if ref else variant)
    d.mkdir(exist_ok=True)
    for i in range(100):
        path=d/f'input{i}.raw'
        if not path.exists():os.link(folder/path.name,path)
    opts=env.copy()
    opts['LAB_SHADER_CACHE']=str(cache)
    opts.pop('VK_INSTANCE_LAYERS',None)
    check=capture or mode=='check'
    if check and api=='vk' and not ref:opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
    key=identity(api)+sp.check_output(['nvidia-smi','--query-gpu=uuid,driver_version','--format=csv,noheader']).decode().strip().replace(' ','')
    cmd=[folder/'reference.exe',api,'16','3',str(int(capture))] if ref else [
        d.parent/('check.exe' if check else 'bench.exe'),dxc(api),key,variant,mode]
    logpath=d/(variant+'_'+mode+'.log')
    with logpath.open('wb') as f:
        r=sp.run(cmd,cwd=d,env=opts,stdout=f,stderr=sp.STDOUT,timeout=600)
    log=logpath.read_text(errors='replace')
    if r.returncode or any(x in log for x in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR']):
        raise RuntimeError(d,mode,r.returncode,log[:550],log[-300:])
    if capture:
        hashes=re.findall(r'sha ([0-9a-f]{64})',log)
        assert len(hashes)==len(set(hashes))==300,len(hashes)
        print(api,variant,mode,hashes[0][:10],flush=True)
        return hashes
    row=dict(pso=field(log,'pso'),newpso=field(log,'newpso'),local=[int(v)/2**20 for v in re.findall(r'local (\d+)',log)])
    if ref:row['gpu']=[float(v) for v in re.findall(r'gpu_ms ([0-9.]+)',log)]
    else:
        for name in ('dxc','delta','edit','restored','plan','touched','wall','wait','overlap','fallback'):
            row[name]=field(log,name)
        row['gpu']=[float(v) for v in re.findall(r'gpu_ms ([0-9.]+)',log)]
        if api=='vk' and mode=='cold':
            for i in ([0,1,2,3,4] if variant=='indirect' else [0,1,2,4]):run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',d/f'{i}.bin')
    assert len(row['gpu'])==300 and min(row['gpu'])>0
    print(api,variant,mode,np.mean(row['gpu']),row['local'],row.get('overlap'),flush=True)
    return row
def compare():
    path=folder/'results.json'
    results=json.loads(path.read_text()) if 'resume' in sys.argv else {}
    for api in ['dx','vk']:
        for variant in ['direct','indirect','ref','early','refearly']:
            row=results.setdefault(api+variant,{'cache':str(folder/api/('cache-'+str(time.time_ns())))})
            for mode in ['cold','run','run2']:
                if mode not in row:
                    row[mode]=bench(api,variant,mode,row['cache'])
                    path.write_text(json.dumps(results,indent=2))
    for api in ['dx','vk']:
        for variant in ['ref','indirect','direct','refearly','early']:
            row=results[api+variant]
            if 'capture' not in row:
                row['capture']=bench(api,variant,'capture',row['cache'])
                path.write_text(json.dumps(results,indent=2))
            expected=results['dxref']['capture']
            assert row['capture']==expected,(api,variant,[i for i in range(300) if row['capture'][i]!=expected[i]][:12])
if __name__=='__main__' and 'setup' not in sys.argv:
    if 'check' in sys.argv:
        for api in ['dx','vk']:
            bench(api,'indirect','check',folder/api/'test-cache')
    else:compare()
