"""Raster app icons generated locally from the existing arrow brand."""
import io
from functools import lru_cache
from PIL import Image,ImageDraw

@lru_cache(maxsize=3)
def icon_png(size):
    if size not in (180,192,512):raise ValueError('Unsupported icon size')
    im=Image.new('RGB',(1024,1024),'#b3f6ac')
    d=ImageDraw.Draw(im)
    points=[(310,714),(714,310),(454,310),(714,310),(714,570)]
    width=92
    d.line(points,fill='#102215',width=width,joint='curve')
    for x,y in points:
        d.ellipse((x-width//2,y-width//2,x+width//2,y+width//2),fill='#102215')
    out=io.BytesIO()
    im.resize((size,size),Image.Resampling.LANCZOS).save(out,format='PNG')
    return out.getvalue()
