from pathlib import Path
import numpy as np
import sys

d = Path(sys.argv[1])
rows = []
if (d / 'atlas.png').exists():
    import cv2 as cv
    atlas = cv.imread(str(d / 'atlas.png'), -1)[:76, :672, 3]
    for code, x, y, u, v, w, h, left, top in np.loadtxt(d / 'glyphs.txt'):
        rows.append([code, round(90+x+left+w/2), round(297-top+h/2), u, v, w, h])
else:
    from PIL import Image, ImageFont, ImageDraw
    image = Image.new('L', (672, 76))
    font = ImageFont.truetype('YuGothM.ttc', 68)
    text = 'FAST TITLES 高速'
    x = (960-font.getlength(text))/2
    u = 1
    for ch in text:
        if ch != ' ':
            l, t, r, b = font.getbbox(ch, anchor='ls')
            w, h = r-l, b-t
            ImageDraw.Draw(image).text((u-l, 1-t), ch, font=font, anchor='ls', fill=255)
            rows.append([ord(ch), round(x+l+w/2), round(297+t+h/2), u, 1, w, h])
            u += w+2
        x += font.getlength(ch)
    atlas = np.array(image)
    print('Using Pillow fallback, not the ArtifactCore atlas')
assert len(rows) == 12 and atlas.shape == (76, 672)
for code, x, y, u, v, w, h in np.array(rows, dtype=int):
    assert 0 <= u < u+w < 672 and 0 <= v < v+h < 76 and max(w,h) <= 72
    assert atlas[v:v+h,u:u+w].max() > 0
np.array(rows,dtype='<i4').tofile('glyphs.bin')
atlas.astype('<u4').tofile('atlas.bin')
