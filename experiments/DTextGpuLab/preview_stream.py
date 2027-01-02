from compare_stream import *
def preview():
    api='dx'
    d=folder/api/'indirect'
    opts=env.copy()
    row=json.loads((folder/'results.json').read_text())['dxindirect']
    opts['LAB_SHADER_CACHE']=str(d/row['cache'])
    key=identity(api)+sp.check_output(['nvidia-smi','--query-gpu=uuid,driver_version','--format=csv,noheader']).decode().strip().replace(' ','')
    with (d/'preview.log').open('wb') as f:
        sp.run([d.parent/'bench.exe',dxc(api),key,'indirect','preview'],cwd=d,env=opts,stdout=f,check=True)
    path=d/'small.rgba'
    frames=np.memmap(path,'<f2','r',shape=(300,432,768,4))
    cmd=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','768x432','-r','30','-i','-','-c:v','libx264','-crf','14','-pix_fmt','yuv420p','-movflags','+faststart',str(folder/'preview.mp4')]
    with sp.Popen(cmd,stdin=sp.PIPE) as process:
        for j,a in enumerate(frames):
            assert np.isfinite(a).all()
            rgb=a[:,:,:3].astype('f4').clip(0)
            u=np.rint(255*(rgb/(1+rgb))**(1/2.2)).astype('u1')
            if j in (0,149,150,299):cv2.imwrite(str(folder/f'{j}.png'),u[:,:,::-1])
            process.stdin.write(u.tobytes())
        process.stdin.close()
        assert process.wait()==0
    del a,frames
    path.unlink()
if __name__=='__main__':preview()
