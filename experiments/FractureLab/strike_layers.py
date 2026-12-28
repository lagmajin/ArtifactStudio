"""CPU diagnostic and straight-alpha overlay export from SimCore strike results."""
import csv, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

def export(root):
    canvas = Image.new("RGB",(1120,698),"#0d1825")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype("arial.ttf",16)
    small = ImageFont.truetype("arial.ttf",13)
    draw.text((24,14),"IMPACT   /   160 us      +      damage = fraction of broken bonds",font=font,fill="white")
    for j,title in enumerate(["PHYSICS","HALF STEP","LINEAR","NEURAL","NEURAL  |  ERROR"]):
        draw.text((147+193*j,52),title,font=small,fill="#afc8dc")
    data = {}
    with (root/"metrics.csv").open() as f:
        for r in csv.DictReader(f):
            key,mode=r["name"],r["mode"]
            a=np.fromfile(root/f"{key}_{mode}.f32","<f4").reshape(*(int(r[k]) for k in ("nz","ny","nx")))
            assert np.isfinite(a).all() and a.min()>=0 and a.max()<=1
            data[key,mode]=a
            if a.shape[0]==1 and mode in ("base","net"):
                layer=Image.new("RGBA",(a.shape[2],a.shape[1]),(238,249,255,0))
                layer.putalpha(Image.fromarray(np.rint(a[0]*255).astype("uint8")))
                layer.resize((800,600),Image.Resampling.NEAREST).save(root/f"{key}_{mode}.png")
    for i,key in enumerate(["glass2","glass3","wall2","wall3"]):
        y=77+i*150
        draw.text((23,y+46),("GLASS" if i<2 else "CONCRETE"),font=font,fill="white")
        draw.text((23,y+70),("2D" if i%2==0 else "3D  /  MAX Z"),font=small,fill="#94d9dc")
        for j,mode in enumerate(["base","fine","linear","net","error"]):
            a=data[key,mode] if j<4 else abs(data[key,"net"]-data[key,"fine"])
            m=a.max(axis=0)
            bg=np.array([24,43,62])
            fg=np.array([255,107,57] if j==4 else [115,235,240])
            rgb=bg+(fg-bg)*np.sqrt(m[...,None])
            im=Image.fromarray(rgb.astype("uint8")).resize((184,138),Image.Resampling.NEAREST)
            canvas.paste(im,(147+193*j,y))
    canvas.save(root/"compare.png")
    # Adjacent slices use identical scaling, with impact on the leftmost layer.
    for key in ("glass3","wall3"):
        a=data[key,"base"]
        stack=Image.new("RGB",(960,180*((len(a)+3)//4)),"#101822")
        for i,m in enumerate(a):
            im=Image.fromarray((255*np.sqrt(m)).astype("uint8")).resize((236,177),Image.Resampling.NEAREST)
            stack.paste(im,(240*(i%4),180*(i//4)))
        stack.save(root/f"{key}_slices.png")

if __name__=="__main__":
    export(Path(sys.argv[1]))
