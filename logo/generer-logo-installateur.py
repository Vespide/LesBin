# draws the installer logo: menu logo + "LesBin" (white, night blue outline), text as paths
import sys,re,cairo
src,out=sys.argv[1:3]
c=cairo.Context(cairo.RecordingSurface(cairo.CONTENT_ALPHA,None))
c.select_font_face('Exo',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD); c.set_font_size(230)
c.text_path('LesBin'); x0,y0,x1,y1=c.path_extents()
k=760/(x1-x0); dx=500-k*(x0+x1)/2; dy=968-k*y1; d=''
for t,p in c.copy_path():
    q=[f'{p[i]*k+dx:.1f},{p[i+1]*k+dy:.1f}' for i in range(0,len(p),2)]
    d+={0:'M',1:'L',2:'C',3:'Z'}[t]+' '.join(q)
print('text height',k*(y1-y0))
s=open(src).read(); inner=re.search(r'<svg[^>]*>(.*)</svg>',s,re.S)[1]
N='#15152a'
# white hexagon on the white installer page: same outline as the penguin
inner=re.sub(r'(<path d="[^"]+" fill="#fff" fill-rule="evenodd")',rf'\1 stroke="{N}" stroke-width="18" stroke-linejoin="round" paint-order="stroke"',inner,1)
m=re.search(r'<path d="([^"]+)"[^>]*paint-order[^>]*/>',inner)
# Qt has no paint-order: outline drawn first, fill on top
inner=inner.replace(m[0],f'<path d="{m[1]}" fill="{N}" fill-rule="evenodd" stroke="{N}" stroke-width="24" stroke-linejoin="round"/><path d="{m[1]}" fill="#fff" fill-rule="evenodd"/>',1)
h=k*(y1-y0); g=(968-h-40)/720
svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1000" viewBox="0 0 1000 1000"><g transform="translate({500-370*g:.2f} {-8*g:.2f}) scale({g:.4f})">{inner}</g><path d="{d}" fill="{N}" stroke="{N}" stroke-width="34" stroke-linejoin="round"/><path d="{d}" fill="#fff"/></svg>'
open(out,'w').write(svg)
import gi; gi.require_version('GdkPixbuf','2.0'); from gi.repository import GdkPixbuf
for n in(1000,440,80): GdkPixbuf.Pixbuf.new_from_file_at_size(out,n,n).savev(out[:-4]+f'-{n}.png','png',[],[])
