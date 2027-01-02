from compare_animation import *
def verify():
    d=folder/'graph-test'
    d.mkdir(exist_ok=True)
    exe=d/'gen.exe'
    run(ldc,'-O2','-singleobj','-J'+str(lab),'-of='+str(exe),lab/'animation.d',cwd=d)
    for ref in folder.glob('??[13][62]/*_*/profiles.bin'):
        count,r,kind=ref.parent.name.split('_')
        run(exe,','.join(str(i%4) for i in range(int(count)-1)),r,ref.parent.parent.name[-2:],kind,cwd=d)
        for f in [ref,*ref.parent.glob('*.hlsl')]:
            assert (d/f.name).read_bytes()==f.read_bytes(),f
    (d/'keys.txt').write_text('100 100 4\n100 100 1\n100 100 1\n'+9*'80 50 4\n')
    run(exe,'0,1,2,3','24','16','dirty','keys.txt',cwd=d)
    frames=np.fromfile(d/'profiles.bin','f4').reshape(12,8)
    assert list(frames[1,:4])==[571,347,2225,1553]
    assert not frames[2,:4].any()
    assert list(frames[3,:4])==[56,26,2225,1553]
    print('graph OK')

def single():
    # Transparent background isolates the Gaussian from the rest of the stack.
    radius=24
    src=np.fromfile(folder/'input2.raw','f2').reshape(1024,1024,4)[::2,::2].astype('f8')
    mask=np.fromfile(folder/'input4.raw','f2').reshape(1024,1024,4)[::2,::2,:1]
    tile=np.pad(src*mask,((radius,radius),(radius,radius),(0,0)))
    oracle=cv2.GaussianBlur(tile,(49,49),8,borderType=cv2.BORDER_CONSTANT)
    expected=[]
    for api in ('dx','vk'):
        d=folder/(api+'32')/'single'
        d.mkdir(exist_ok=True)
        for i in range(6):
            path=d/f'input{i}.raw'
            if not path.exists():os.link(folder/path.name,path)
        run(folder/'graph-test/gen.exe','-','24','32','dirty',cwd=d)
        cache=d/'cache'
        invoke(d,api,32,2,cache,'prepare')
        opts=env.copy()
        opts['LAB_SHADER_CACHE']=str(cache)
        if api=='vk':opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
        key=identity(api)+sp.check_output(['nvidia-smi','--query-gpu=uuid,driver_version','--format=csv,noheader']).decode().strip().replace(' ','')
        result=sp.run([d.parent/'check.exe',dxc(api),key,'capture','0','2'],env=opts,cwd=d,capture_output=True,check=True,timeout=150)
        assert b'VUID-' not in result.stdout+result.stderr
        worst=0
        hashes=[]
        for j,params in enumerate(np.fromfile(d/'profiles.bin','f4').reshape(12,8)):
            path=d/f'{j}.raw'
            a=np.memmap(path,'f4','r',shape=(2160,3840,4))
            hashes.append(hashlib.sha256(a).hexdigest())
            if j>0:
                x,y=params[4:6].astype(int)-radius
                left=max(0,x)
                err=np.abs(a[y:y+560,left:x+560]-oracle[:,left-x:]).max()
                assert err<5e-6,err
                worst=max(worst,err)
                assert not np.any(a[:y]) and not np.any(a[y+560:]) and not np.any(a[y:y+560,:left]) and not np.any(a[y:y+560,x+560:])
            del a
            path.unlink()
        if expected:assert hashes==expected
        expected=hashes
        print(api,'max absolute error',worst,flush=True)
if __name__=='__main__':
    verify()
    single()
