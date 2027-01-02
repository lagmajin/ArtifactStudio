from compare_scrub import *
dest=folder.parent/'pulse'
dest.mkdir(exist_ok=True)
for name in ('fine.raw','coarse.raw'):
    if not (dest/name).exists():os.link(folder/name,dest/name)
def buildD(api,prior=False):
    d=dest/api
    d.mkdir(exist_ok=True)
    for name in ['concurrent.hlsl']+([] if prior else ['pulse.hlsl']):
        shutil.copyfile(lab/name,d/name)
    flags=['-d-version='+v for v in ['Scrub','Adaptive','StreamGPU','Animation','Layers','Live','Fusion','AsyncHDR','HDR',api.upper(),'Half']]
    if api=='vk':flags+=['-d-version=Predict']
    if not prior:flags+=['-d-version=Pulse']
    if 'debug' in sys.argv:flags+=['-d-version=CheckGPU']
    t=time.perf_counter()
    binary='prior.exe' if prior else 'check.exe' if 'debug' in sys.argv else 'live.exe' if 'live' in sys.argv else 'pulse.exe'
    modules=['pulse','concurrentdata','queueprofile','scrubdata',('concurrent' if prior else 'pulse')+api,'tilehash','stream'+api,'shadercache','compute',api,'tex'+api,'asynchdr','hdrpool','residency']
    if not prior:modules.append('pulseweights')
    run(ldc,'-O2','-singleobj','-J'+str(lab),*flags,'-of='+str(d/binary),*[lab/(m+'.d') for m in modules],
        'bcrypt.lib','dxgi.lib','d3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',cwd=d)
    print('build',api,binary,time.perf_counter()-t,flush=True)
def test(api,mode):
    d=dest/api
    opts=env.copy()
    prior=mode.startswith('prior')
    ref=mode.startswith('ref')
    capture='capture' in mode
    auto='auto' in mode
    binary='prior.exe' if prior else 'check.exe' if 'debug' in sys.argv else 'live.exe' if 'live' in sys.argv else 'pulse.exe'
    opts['LAB_SHADER_CACHE']=str(d/('cache-'+binary))
    if (capture or 'validate' in mode) and api=='vk' and not ref:opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
    if ref:
        shutil.copyfile(d/('autocapture.bin' if auto else 'priorcapture.bin'),d/'plan.bin')
    cmd=[folder/'reference.exe',api,'16','1',str(int(capture))] if ref else [d/binary,dxc(api),identity(api),'capture' if capture else 'time','auto' if auto else 'fixed']
    path=d/(mode+'.log')
    with path.open('wb') as f:
        result=sp.run(cmd,cwd=d,env=opts,stdout=f,stderr=sp.STDOUT,timeout=600)
    s=path.read_text(errors='replace')
    print(api,mode,result.returncode,re.findall(r'(?:wall|loads|settle) .*',s)[:3],flush=True)
    if result.returncode or any(w in s for w in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR']):
        raise RuntimeError(s[:400],s[-300:])
    if not ref:
        shutil.copyfile(d/'plan.bin',d/(mode+'.bin'))
        if not auto and (d/'priorcapture.bin').exists():assert (d/'priorcapture.bin').read_bytes()==(d/'plan.bin').read_bytes()
if __name__=='__main__':
    for api in ('dx','vk'):
        if api not in sys.argv:continue
        if 'build' in sys.argv:buildD(api)
        if 'baseline' in sys.argv:buildD(api,True)
        for mode in sys.argv[1:]:
            if mode.startswith(('prior','time','ref','capture','cold','auto','validate')):test(api,mode)
