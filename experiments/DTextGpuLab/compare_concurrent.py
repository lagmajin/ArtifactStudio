from compare_scrub import *
import compare_scrub as old
dest=folder.parent/'concurrent'
dest.mkdir(exist_ok=True)
for name in ('fine.raw','coarse.raw'):
    if not (dest/name).exists():os.link(folder/name,dest/name)
binary='check.exe' if 'debug' in sys.argv else 'play.exe'
def buildNew(api,prior=False):
    d=dest/api
    d.mkdir(exist_ok=True)
    shutil.copyfile(lab/'concurrent.hlsl',d/'concurrent.hlsl')
    flags=['-d-version='+v for v in ['Scrub','Adaptive','StreamGPU','Animation','Layers','Live','Fusion','AsyncHDR','HDR',api.upper(),'Half']]
    if api=='vk':flags+=['-d-version=Predict']
    if 'debug' in sys.argv:flags+=['-d-version=CheckGPU']
    name='predict' if prior else 'concurrent'
    if prior:flags.append('-d-version=QueueTrace')
    t=time.perf_counter()
    run(ldc,'-O2','-singleobj','-J'+str(lab),*flags,'-of='+str(d/('previous.exe' if prior else binary)),
        *[lab/(m+'.d') for m in [name,name+'data','queueprofile','scrubdata',name+api,'tilehash','stream'+api,'shadercache','compute',api,'tex'+api,'asynchdr','hdrpool','residency']],
        'bcrypt.lib','dxgi.lib','d3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',cwd=d)
    print('build',api,time.perf_counter()-t,flush=True)
def test(api,mode):
    d=dest/api
    opts=env.copy()
    prior=mode.startswith('prior')
    ref=mode.startswith('ref')
    capture='capture' in mode
    opts['LAB_SHADER_CACHE']=str(d/('cache-old' if prior else 'cache-debug' if 'debug' in sys.argv else 'cache'))
    if capture and api=='vk' and not ref:opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
    if prior:
        cwd=d/'old'
        cwd.mkdir(exist_ok=True)
        for f in ['fine.raw','coarse.raw']:
            if not (d/f).exists():os.link(dest/f,d/f)
        shutil.copyfile(lab/'scrub.hlsl',cwd/'scrub.hlsl')
    else:cwd=d
    cmd=[folder/'reference.exe',api,'16','1',str(int(capture))] if ref else [(d/'previous.exe' if prior else d/binary),dxc(api),identity(api),'capture' if capture else 'time']
    log=d/(mode+'.log')
    with log.open('wb') as f:
        result=sp.run(cmd,cwd=cwd,env=opts,stdout=f,stderr=sp.STDOUT,timeout=600)
    s=log.read_text(errors='replace')
    print(api,mode,result.returncode,re.findall(r'(?:wall|loads|settle) .*',s)[:3],flush=True)
    if result.returncode or any(w in s for w in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR']):
        raise RuntimeError(s[:600],s[-300:])
    if not ref and not prior:
        shutil.copyfile(d/'plan.bin',d/(mode+'.bin'))
if __name__=='__main__':
    if 'setup' in sys.argv:reference(fusion=True,live=True,tiles=True,scrub=True)
    for api in ('dx','vk'):
        if api not in sys.argv:continue
        if 'build' in sys.argv:buildNew(api)
        if 'baseline' in sys.argv:buildNew(api,True)
        for mode in sys.argv[1:]:
            if mode.startswith(('prior','time','ref','capture','cold')):test(api,mode)
