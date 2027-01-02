from compare_tiles import *
folder=out.parent/'adaptive'
folder.mkdir(exist_ok=True)
def build(api,check=False):
    d=folder/api
    d.mkdir(exist_ok=True)
    flags=['-d-version='+v for v in ['Adaptive','StreamGPU','Animation','Layers','Live','Fusion','AsyncHDR','HDR',api.upper(),'Half']+(['CheckGPU'] if check else [])]
    run(ldc,'-O2','-singleobj','-J'+str(lab),*flags,'-of='+str(d/('check.exe' if check else 'bench.exe')),
        *[lab/(m+'.d') for m in ['adaptive','tilehash','streaming','tiles','stream'+api,'persistent','shadercache','compute',api,'tex'+api,'asynchdr','hdrpool','residency']],
        'bcrypt.lib','dxgi.lib','d3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',cwd=d)

def setup_adaptive():
    for api in ('dx','vk'):
        build(api)
        build(api,True)
        for exe in ('check.exe','bench.exe'):
            shutil.copyfile(folder/api/exe,folder/api/('future'+exe))
    reference(fusion=True,live=True,ring=True,layers=True,animation=True,tiles=True,stream=True,adaptive=True)
if __name__=='__main__' and 'setup' in sys.argv:setup_adaptive()
def invoke(api,mode,cache):
    d=folder/api
    for i in range(100):
        path=d/f'input{i}.raw'
        if not path.exists():os.link(folder/path.name,path)
    ref=mode.startswith('ref')
    capture='capture' in mode
    opts=env.copy()
    opts['LAB_SHADER_CACHE']=str(cache)
    opts.pop('VK_INSTANCE_LAYERS',None)
    if capture and api=='vk' and not ref:opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
    key=identity(api)+sp.check_output(['nvidia-smi','--query-gpu=uuid,driver_version','--format=csv,noheader']).decode().strip().replace(' ','')
    if ref:
        profiles=np.fromfile(d/'adaptive.bin','<u4').reshape(300,2176,4)
        if 'early' not in mode:profiles[:,100:2140,3]|=0x80000000
        profiles.tofile(d/'profiles.bin')
    cmd=[folder/'reference.exe',api,'16','3',str(int(capture))] if ref else [
        d/(('future' if mode.startswith('future') else '')+('check.exe' if capture else 'bench.exe')),dxc(api),key,mode]
    path=d/(mode+'.log')
    with path.open('wb') as f:
        r=sp.run(cmd,cwd=d,env=opts,stdout=f,stderr=sp.STDOUT,timeout=900)
    log=path.read_text(errors='replace')
    if r.returncode or any(x in log for x in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR']):
        raise RuntimeError(d,mode,r.returncode,log[:300],log[-400:])
    if not ref:shutil.copyfile(d/'profiles.bin',d/'adaptive.bin')
    if capture:
        hashes=re.findall(r'sha ([0-9a-f]{64})',log)
        assert len(hashes)==300,len(hashes)
        print(api,mode,'frames',len(set(hashes)),flush=True)
        return hashes
    if ref:
        row=dict(pso=float(re.search(r'(?<!new)pso ([0-9.]+)',log)[1]),newpso=field(log,'newpso'),wall=field(log,'wall'),
            local=[int(v)/2**20 for v in re.findall(r'local (\d+)',log)],gpu=[float(v) for v in re.findall(r'gpu_ms ([0-9.]+)',log)])
        assert len(row['gpu'])==300
        print(api,mode,np.mean(row['gpu']),row['wall'],row['local'],flush=True)
        return row
    row=dict(initial=field(log,'initial'),restored=field(log,'restored'))
    if mode=='future':row['index']=field(log,'index')
    for tag in ('pool','bucket','shader','pass'):
        row[tag]=[[float(v) for v in line.split()[1:]] for line in log.splitlines() if line.startswith(tag+' ')]
    for i in range(4):
        row[str(i)]=[float(v) for v in re.findall(r'gpu '+str(i)+r' ([0-9.]+)',log)]
        assert len(row[str(i)])==300
    if api=='vk':
        for i in range(5):run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',d/f'{i}.bin')
    print(api,mode,row['pass'][-1],row['bucket'],row['pool'][-1],flush=True)
    return row

def main():
    path=folder/'results.json'
    results=json.loads(path.read_text()) if 'resume' in sys.argv else {}
    for api in ['dx','vk']:
        row=results.setdefault(api,{'cache':str(folder/api/('cache-'+str(time.time_ns())))})
        for mode in ('cold','ref','refearly','warm','refcapture','capture','future','futurecapture','refearlycapture'):
            if mode not in row:
                row[mode]=invoke(api,mode,row['cache'])
                path.write_text(json.dumps(results,indent=2))
            if 'capture' in mode:
                gold=results['dx']['refcapture']
                assert row[mode]==gold,(api,mode,[i for i in range(300) if row[mode][i]!=gold[i]][:16])
if __name__=='__main__' and 'setup' not in sys.argv:main()
