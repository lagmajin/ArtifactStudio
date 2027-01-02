from compare_tiles import *
folder=out.parent/'feedback'
folder.mkdir(exist_ok=True)
def build(api,check=False):
    d=folder/api
    d.mkdir(exist_ok=True)
    flags=['-d-version='+v for v in ['Feedback','Paged','Adaptive','StreamGPU','Animation','Layers','Live','Fusion','AsyncHDR','HDR',api.upper(),'Half']+(['CheckGPU'] if check else [])]
    run(ldc,'-O2','-singleobj','-J'+str(lab),*flags,'-of='+str(d/('check.exe' if check else 'bench.exe')),
        *[lab/(m+'.d') for m in ['feedback','feedbackmap','pagetime','page'+api,'adaptive','tilehash','streaming','tiles','stream'+api,'persistent','shadercache','compute',api,'tex'+api,'asynchdr','hdrpool','residency']],
        'bcrypt.lib','dxgi.lib','d3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',cwd=d)


def invoke(api,mode,cache,scene):
    d=folder/api
    for i in range(100):
        for prefix in ['input','mip'] if i else ['input']:
            name=f'{prefix}{i}.raw'
            if not (d/name).exists():os.link(folder/name,d/name)
    ref=mode.startswith('ref')
    capture='capture' in mode
    opts=env.copy()
    opts['LAB_SHADER_CACHE']=str(cache)
    opts.pop('VK_INSTANCE_LAYERS',None)
    check=capture or mode=='check'
    if check and api=='vk' and not ref:opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
    key=identity(api)+sp.check_output(['nvidia-smi','--query-gpu=uuid,driver_version','--format=csv,noheader']).decode().strip().replace(' ','')
    if ref:
        profiles=np.fromfile(d/(scene+'.bin'),'<u4').reshape(300,2176,4)
        if 'early' not in mode:profiles[:,100:2140,3]|=0x80000000
        profiles.tofile(d/'profiles.bin')
    cmd=[folder/'reference.exe',api,'16','3',str(int(capture))] if ref else [
        d/('check.exe' if check else 'bench.exe'),dxc(api),key,mode,scene]
    path=d/(scene+mode+'.log')
    with path.open('wb') as f:
        r=sp.run(cmd,cwd=d,env=opts,stdout=f,stderr=sp.STDOUT,timeout=600)
    log=path.read_text(errors='replace')
    if r.returncode or any(x in log for x in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR']):
        raise RuntimeError(d,mode,r.returncode,log[:450],log[-400:])
    if not ref:shutil.copyfile(d/'profiles.bin',d/'saved.bin')
    if capture:
        hashes=re.findall(r'sha ([0-9a-f]{64})',log)
        assert len(hashes)==300,len(hashes)
        print(api,mode,'frames',len(set(hashes)),flush=True)
        return hashes
    row=dict(pso=float(re.search(r'(?<!new)pso ([0-9.]+)',log)[1]),wall=field(log,'wall'),
        local=[int(v)/2**20 for v in re.findall(r'local (\d+)',log)],gpu=[float(v) for v in re.findall(r'gpu_ms ([0-9.]+)',log)])
    assert len(row['gpu'])==300
    if ref:
        for name in ('newpso','load_ms','upload_ms'):row[name]=field(log,name)
    else:
        for name in ('initial','dxc','restored'):row[name]=field(log,name)
        row['batch']=[[float(v) for v in line.split()[1:]] for line in log.splitlines() if line.startswith('batch ')]
        assert len(row['batch'])==20 and min(x[2] for x in row['batch'])>0
        if api=='vk':
            for i in range(4):run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',d/f'{i}.bin')
    print(api,mode,np.mean(row['gpu']),row['wall'],row['local'],flush=True)
    return row

if __name__=='__main__':
    if 'mips' in sys.argv:
        run(ldc,'-O3',lab/'miptiles.d','-of=miptiles.exe',cwd=folder)
        run(folder/'miptiles.exe','check' if 'check' in sys.argv else 'generate',cwd=folder)
        if not (folder/'input0.raw').exists():os.link(folder.parent/'adaptive/input0.raw',folder/'input0.raw')
    if 'setup' in sys.argv:reference(fusion=True,live=True,ring=True,layers=True,animation=True,tiles=True,stream=True,adaptive=True,paged=True,feedback=True)
    for api in ('dx','vk'):
        if api not in sys.argv:continue
        d=folder/api
        if 'build' in sys.argv:
            build(api)
            build(api,True)
        cache=d/'feedbackcache'
        for scene in ('forward','seek','ideal'):
            if scene not in sys.argv:continue
            path=d/(scene+'.json')
            results=json.loads(path.read_text()) if path.exists() else {}
            for mode in sys.argv[1:]:
                if mode not in ('cold','warm','warm2','warm3','capture','refearly','refearlycapture','refearly2','refearly3','refcapture'):continue
                results[mode]=invoke(api,mode,cache,scene)
                if mode=='capture':
                    for j in [0,14,15,30,45,90,105,149,150,299]:
                        (d/f'{j}.raw').replace(d/f'{scene}{j}.raw')
                    shutil.copyfile(d/'profiles.bin',d/(scene+'.bin'))
                path.write_text(json.dumps(results,indent=2))
                if mode.startswith('ref') and 'capture' in mode:assert results[mode]==results['capture']
