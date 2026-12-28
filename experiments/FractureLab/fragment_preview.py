"""Offline straight-alpha, cell UV transfer from a SimCore strike. No UI."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import time,sys,csv
import numpy as np

def texture():
    y,x=np.indices((720,960))
    u=x/960;v=y/720
    c=np.stack([25+100*u,62+110*(1-v),103+112*u],axis=-1)
    c[(x%80<2)|(y%80<2)]+=30
    c[abs(np.hypot(x-480,y-360)-94)<8]=[255,187,91]
    c[abs(y-.5*x-120)<6]=[250,248,214]
    return Image.fromarray(c.clip(0,255).astype('uint8')).convert('RGBA')

def layers(src,m,nx,ny,move):
    w,h=src.size
    assert w%nx==0 and h%ny==0
    a,b=w//nx,h//ny
    out=Image.new('RGBA',src.size)
    for i in np.argsort(-m[:,6]) if move else range(len(m)):
        x=i%nx*a;y=i//nx*b
        dx,dy,dz=m[i,4:]-m[i,1:4] if move and m[i,0] else (0,0,0)
        dest=x+round(w*(dx+.45*dz)/.24),y+round(h*(dy-.2*dz)/.18)
        out.alpha_composite(src.crop((x,y,x+a,y+b)),dest)
    return out

def plot(root):
    sheet=Image.new("RGB",(1240,690),"#0c1825")
    d=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('arial.ttf',16)
    d.text((20,14),"IMPACT    /    160 us                  FRAGMENTS    /    +1 ms                 PREVIEW    /    40 us input",font=font)
    for j,title in enumerate(["BASE","JITTER","MATERIAL","DETACHED","RIGID","NEURAL"]):
        d.text((122+185*j,52),title,font=font,fill='#aacada')
    with (root/'layers.csv').open('w') as f:
        print('name,ms,static_pixel_errors,holes',file=f)
        for i,(name,nx,ny,nz) in enumerate([('glass2',80,60,1),('glass3',80,60,3),('wall2',48,36,1),('wall3',48,36,12)]):
            y=79+i*149
            d.text((16,y+50),('GLASS' if i<2 else 'WALL')+'  '+name[-1]+'D',font=font)
            m=np.loadtxt(root/(name+'_motion.csv'),delimiter=',')
            for j in (0,1,2,5):
                path=('pred'+name if j==5 else 'd'+name+str(j))+'.bin'
                field=np.fromfile(root/path,'<f4').reshape(nz,ny,nx).max(0)
                rgb=np.array([24,44,62])+np.sqrt(field[...,None])*np.array([92,194,176])
                sheet.paste(Image.fromarray(rgb.astype('uint8')).resize((176,132),0),(122+185*j,y))
            for j in (3,4):
                x0=122+185*j
                d.rectangle((x0,y,x0+175,y+131),fill='#182c3e')
                for r in m[m[:,0]>0]:
                    x1,y1,z1=r[1:4] if j==3 else r[4:]
                    u=x0+88+1450*(x1+.45*z1)
                    v=y+66+1450*(y1-.2*z1)
                    if x0+2<u<x0+173 and y+2<v<y+129:
                        d.ellipse((u-2,v-2,u+2,v+2),fill=(255,130+int(r[0]*17)%120,70))
            if nz==1:
                src=texture()
                assert layers(src,m,nx,ny,False).tobytes()==src.tobytes()
                start=time.perf_counter()
                dest=layers(src,m,nx,ny,True)
                ms=1000*(time.perf_counter()-start)
                dest.save(root/(name+'_texture.png'))
                print(name,ms,0,np.count_nonzero(np.asarray(dest)[:,:,3]==0),sep=',',file=f)
    sheet.save(root/'steps.png')
    diag=Image.new('RGB',(1080,410),'#0c1825')
    d=ImageDraw.Draw(diag)
    for j,label in enumerate(['RADIAL  /  GLASS 3D','RING  /  GLASS 3D','CRUSH  /  WALL 3D']):
        d.text((16+360*j,14),label,font=font)
        d.rectangle((10+360*j,54,350+360*j,309),fill='#182c3e')
    with (root/'failure.csv').open() as file:
        for r in csv.DictReader(file):
            if not r['name'].endswith('3'): continue
            a,b,c,e=[float(r[t]) for t in ('ax','ay','bx','by')]
            j=['radial','ring','crush'].index(r['mode'])
            x,y=180+j*360+700*(a+c),181+700*(b+e)
            u,v=700*(e-b),700*(a-c)
            d.line((x-u,y-v,x+u,y+v),fill=['#67dedd','#feb958','#ff7148'][j])
    for j,key in enumerate(['glass2','wall2']):
        tile=Image.open(root/(key+'_texture.png')).crop((360,270,600,450)).resize((104,78))
        diag.paste(tile,(12+360*j,322),tile)
        d.text((132+360*j,350),key.upper()+'   UV CROP',font=font)
    diag.save(root/'modes.png')
if __name__=='__main__':
    plot(Path(sys.argv[1]))
