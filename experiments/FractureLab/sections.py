"""Draw dual cut segments on the image plane and projected central 3D slabs."""
from strike_layers import *
root=Path(sys.argv[1])
out=Image.new("RGB",(1080,630),"#111927")
d=ImageDraw.Draw(out)
font=ImageFont.truetype("arial.ttf",16)
for i,(kind,nx,ny,nz,mm) in enumerate([("glass",80,60,3,3),("wall",48,36,12,5)]):
    x0=20+i*530
    d.text((x0,12),("GLASS" if i==0 else "CONCRETE")+"    /    2D    +    3D CENTRAL SLAB",font=font)
    overlay=Image.new("RGBA",(960,720))
    draw=ImageDraw.Draw(overlay)
    cuts=np.loadtxt(root/(kind+"2_cuts.csv"),delimiter=",",dtype=int)-1
    for a,b in cuts:
        xa,ya=a%nx,a//nx
        xb,yb=b%nx,b//nx
        u,v=(xa+xb+1)*.5,(ya+yb+1)*.5
        dx,dy=(yb-ya)*.5,(xa-xb)*.5
        draw.line([(4*mm*(u-dx),4*mm*(v-dy)),(4*mm*(u+dx),4*mm*(v+dy))],(230,250,255,255),2)
    overlay.save(root/(kind+"_cracks.png"))
    d.rectangle((x0,40,x0+500,415),fill=("#25546b" if i==0 else "#575557"))
    out.paste(overlay.resize((500,375)),(x0,40),overlay.resize((500,375)))
    x=np.loadtxt(root/(kind+"3_pose.csv"),delimiter=",")*1000
    cuts=np.loadtxt(root/(kind+"3_cuts.csv"),delimiter=",",dtype=int)
    u=x0+250;v=492
    def xy(p):
        return (u+p[0]*1.7,v+p[2]*1.7)
    cx,cy=xy(x[0])
    d.ellipse((cx-37.4,cy-37.4,cx+37.4,cy+37.4),fill="#859eba",outline="white")
    for p in x[1:]:
        if abs(p[1])<mm:
            a,b=xy(p)
            d.rectangle((a-2,b-2,a+2,b+2),fill="#77dcdf")
    for a,b in cuts:
        if abs(x[a,1])<mm and abs(x[b,1])<mm:
            d.line([xy(x[a]),xy(x[b])],fill="#ff9152",width=1)
d.text((20,605),"160 us    /    white: dual cuts     cyan: nodes     orange: failed links     gray: steel sphere",font=font)
out.save(root/"sections.png")
