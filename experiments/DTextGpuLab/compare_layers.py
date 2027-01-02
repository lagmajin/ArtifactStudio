from compare_live import dxc,identity
from test_draw import *
import hashlib,time,json
folder=out.parent/'layers'
folder.mkdir(exist_ok=True)
def build(api,bits,check=False):
    d=folder/(api+str(bits))
    d.mkdir(exist_ok=True)
    flags=['-d-version='+v for v in ['Layers','Ring','Live','Fusion','AsyncHDR','HDR',api.upper()]+(['Half'] if bits==16 else [])+(['CheckGPU'] if check else [])]
    run(ldc,'-O2','-singleobj',*flags,'-of='+str(d/('check.exe' if check else 'ring.exe')),
        *[lab/(m+'.d') for m in ['ring','persistent','shadercache','compute',api,'tex'+api,'asynchdr','hdrpool','residency']],
        'dxgi.lib','d3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',cwd=d)
    return d
def field(log,k):
    return float(re.search(k+r' ([0-9.]+)',log)[1])

def invoke(d,api,bits,key,mode,phase,cache,label,check=False):
    n=5 if d.name=='split' else 1
    opts=env.copy()
    opts['LAB_SHADER_CACHE']=str(cache)
    opts.pop('VK_INSTANCE_LAYERS',None)
    if check and api=='vk':opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
    ref=mode=='ref'
    cmd=[folder/'reference.exe',api,str(bits),str(n),str(phase)] if ref else [
        d.parent/('check.exe' if check else 'ring.exe'),dxc(api),key,mode,str(phase),str(n)]
    path=d/'result.raw'
    path.unlink(missing_ok=True)
    r=sp.run(cmd,cwd=d,env=opts,capture_output=True,timeout=120)
    log=(r.stdout+r.stderr).decode(errors='replace')
    (d/(label+'.log')).write_text(log,encoding='utf8')
    if r.returncode or any(x in log for x in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR']):
        raise RuntimeError(d,label,r.returncode,log[:500],log[-280:])
    if mode=='prepare':return log
    if path.stat().st_size!=3840*2160*4*(bits//8):raise ValueError('size')
    with path.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    ms=[float(v)/(3 if ref else 1) for v in re.findall(r'(?:pair|gpu)_ms ([0-9.]+)',log)]
    if len(ms)!=24 or min(ms)<=0:raise ValueError(log)
    row=dict(gpu=ms,pso=field(log,'pso'),local=field(log,'local')/2**20,sha=sha)
    if not ref:
        for k in ['setup','restored','bytes','shader','dxc','hits']:row[k]=field(log,k)
    if mode=='edit':
        if 'generation 3 canceled 2 rejected 1' not in log:raise ValueError(log)
        row['frames']=field(log,'frames')
    print(d.parent.name,d.name,label,sha[:10],round(np.median(ms),4),flush=True)
    return row

import cv2

def fixtures():
    src=lab.parent/'CompositionViewportRayTracing/third_party'
    paths=[src/f'PolyHaven/{k}/textures/{k}_diff_1k.jpg' for k in ['portable_generator','mid_century_lounge_chair']]
    paths+=[src/f'Khronos/importable/{k}/{k}_image_0.png' for k in ['Avocado','MetalRoughSpheres']]
    y,x=np.ogrid[-512:512,-512:512]
    manifest={}
    for i in range(6):
        img=np.ones((1024,1024,4),dtype='f4')
        if i<4:
            raw=cv2.imread(str(paths[i]),cv2.IMREAD_COLOR)
            rgb=cv2.resize(raw,(1024,1024),interpolation=cv2.INTER_AREA)[:,:,::-1].astype('f4')/255
            rgb=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
            img[:,:,:3]=rgb*[3.,5.,3.,4.][i]-.025
            if i>=2:img[:,:,3]=np.clip((477-np.sqrt(x*x+y*y))/32,0,1)
            img[:,:,:3]*=img[:,:,3:]
            manifest[str(paths[i].relative_to(src))]=hashlib.sha256(paths[i].read_bytes()).hexdigest()
        elif i==4:
            img[:,:,0]=np.clip((458-np.sqrt(x*x+y*y))/40,0,1)
        else:
            img[:,:,3]=np.clip(.5+np.sin(x/42+y/83)*.8,0,1)
        dest=folder/f'input{i}.raw'
        img.astype('f2').tofile(dest)
        manifest[dest.name]=hashlib.sha256(dest.read_bytes()).hexdigest()
    (folder/'inputs.json').write_text(json.dumps(manifest,indent=2)+'\n')

def sources(d,bits):
    d.mkdir(exist_ok=True,parents=True)
    for i in range(6):
        path=d/f'input{i}.raw'
        if not path.exists():os.link(folder/path.name,path)
    profiles=np.ones((3,8),dtype='<f4')
    profiles[:,6]=[0,.5,1]
    profiles.tofile(d/'profiles.bin')
    run(folder/'gen.exe',str(bits),d.name,cwd=d)

def generator():
    run(ldc,'-O2','-singleobj','-J'+str(lab),'-of='+str(folder/'gen.exe'),lab/'rendergraph.d',lab/'layergraph.d',cwd=folder)
    fixtures()
    reference(fusion=True,live=True,ring=True,layers=True)
def main():
    generator()
    report={}
    stamp=hashlib.sha256(sp.check_output(['nvidia-smi','--query-gpu=uuid,driver_version','--format=csv,noheader'])).hexdigest()
    for bits in [16,32]:
        expected={}
        for api in ['dx','vk']:
            base=build(api,bits)
            build(api,bits,True)
            key=identity(api)+stamp
            group=report[base.name]={}
            for variant in ['auto','split']:
                d=base/variant
                sources(d,bits)
                n=1 if variant=='auto' else 5
                cache=d/('cache-'+str(time.time_ns()))
                rows=group[variant]={}
                prep=invoke(d,api,bits,key,'prepare',0,cache,'prepare')
                rows['compile']=field(prep,'dxc')
                if api=='vk':
                    for i in range(n):run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',d/f'{i}.bin')
                for phase in range(3):
                    for mode in (['ref','run'] if phase==1 else ['run','ref']):
                        label=mode+str(phase)
                        row=invoke(d,api,bits,key,mode,phase,cache,label)
                        if mode=='run' and (row['restored']!=(n if phase else 0) or row['hits']!=n):raise ValueError(row)
                        rows[label]=row
                        if phase not in expected:expected[phase]=row['sha']
                        if row['sha']!=expected[phase]:print('DIFFERENT',base.name,variant,label,flush=True)
                    if rows['run'+str(phase)]['sha']!=rows['ref'+str(phase)]['sha']:raise ValueError('backend')
                valid=invoke(d,api,bits,key,'run',2,cache,'validation',True)
                if valid['sha']!=rows['run2']['sha']:raise ValueError('validation')
                (folder/'results.json').write_text(json.dumps(report,indent=2)+'\n')
            if len(set(expected.values()))!=3:raise ValueError('parameters')
if __name__=='__main__':main()
