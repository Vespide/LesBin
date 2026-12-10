# recolours mklive's splash.png: each lit pixel keeps its brightness as alpha, colour comes from its stripe
import sys
from PIL import Image
im=Image.open(sys.argv[1]).convert('RGB');px=im.load();w,h=im.size
C=[(91,206,250),(245,169,184),(255,255,255),(245,169,184),(91,206,250)]
x0,y0,x1,y1=im.getbbox()
# full value: light arcs (171,194,171), dark arc (71,128,97); the dark arc has no lighter neighbour on its edges
for y in range(y0,y1):
    for x in range(x0,x1):
        r,g,b=px[x,y]
        if not g: continue
        full=194 if r/g>.72 else 128
        a=min(1,g/full); c=C[min(4,(y-y0)*5//(y1-y0))]
        px[x,y]=tuple(round(v*a) for v in c)
im.save(sys.argv[2])
