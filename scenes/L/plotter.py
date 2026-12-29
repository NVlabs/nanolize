"""Metric vector pen and type outlines. Local paper coordinates in mm, +y down.
Build-time only. Cairo rasterises original paths into the packed ink separation.
"""
import math, ctypes as C
from pathlib import Path
from contextlib import contextmanager

lib=C.CDLL('libcairo.so.2')
ft=C.CDLL('libfreetype.so.6')
P,D,I,S=C.c_void_p,C.c_double,C.c_int,C.c_char_p
def fn(name,ret,*args):
    x=getattr(lib,'cairo_'+name)
    x.restype=ret
    x.argtypes=args
    return x
flib=P()
ft.FT_Init_FreeType(C.byref(flib))
fonts={}
for name in ['Medium','SemiBold']:
    face=P()
    path=Path(__file__).parent/'fonts'/('Inter-'+name+'.ttf')
    if not path.exists():path=Path(__import__('assets').ROOT)/'fonts'/'Inter'/path.name   # by hand 2026-12-21: a lock takes over modules only; the library holds the same two files
    if ft.FT_New_Face(flib,str(path).encode(),0,C.byref(face)):raise RuntimeError(path)
    fonts[name]=fn('ft_font_face_create_for_ft_face',P,P,I)(face,2)
create=fn('image_surface_create',P,I,I,I)
png=fn('surface_write_to_png',I,P,S)
destroy=fn('destroy',None,P)
dispose=fn('surface_destroy',None,P)
class Pen:
    def __init__(self,w,h,px):
        self.measure=.35/px
        self.s=create(0,round(w*px),round(h*px))
        self.c=fn('create',P,P)(self.s)
        def bind(name,*args):
            call=fn(name,None,P,*args)
            setattr(self,name,lambda *values:call(self.c,*values))
        for name in 'paint stroke fill fill_preserve save restore close_path new_path clip'.split():bind(name)
        for name in 'translate move_to line_to scale'.split():bind(name,D,D)
        for name in 'set_line_width set_font_size rotate'.split():bind(name,D)
        bind('curve_to',*[D]*6)
        bind('arc',*[D]*5)
        bind('set_source_rgba',*[D]*4)
        bind('rectangle',*[D]*4)
        bind('set_line_cap',I)
        bind('set_line_join',I)
        bind('set_dash',P,I,D)
        bind('set_font_face',P)
        bind('text_path',S)
        bind('path_extents',P,P,P,P)
        self.scale(px,px)
        self.set_line_join(1)
        self.set_line_cap(1)
        self.col('ffffff')
        self.paint()
    def col(self,t):
        if isinstance(t,tuple):self.set_source_rgba(*t)
        elif isinstance(t,str):self.set_source_rgba(*[int(t[i:i+2],16)/255 for i in (0,2,4)],1)
        else:self.set_source_rgba(.062,.08,.11,t)
    def mark(self,w=.35,c=1,fill=None,dash=()):
        if fill!=None:
            self.col(fill)
            self.fill_preserve()
        if w:
            self.col(c)
            self.set_line_width(w)
            if dash:self.set_dash((D*len(dash))(*dash),len(dash),0)
            self.stroke()
            if dash:self.set_dash(None,0,0)
        else:self.new_path()
    def line(self,points,w=.35,c=1,fill=None,dash=(),close=False):
        self.move_to(*points[0])
        for p in points[1:]:
            if len(p)==2:self.line_to(*p)
            else:self.curve_to(*p)
        if close:self.close_path()
        self.mark(w,c,fill,dash)
    def box(self,x,y,a,b,w=.35,c=1,fill=None,dash=()):
        self.rectangle(x,y,a,b)
        self.mark(w,c,fill,dash)
    def circle(self,x,y,r,w=.35,c=1,fill=None,part=(0,360),dash=()):
        self.arc(x,y,r,*map(math.radians,part))
        self.mark(w,c,fill,dash)
    def word(self,text,x,y,cap,ink=1,weight='Medium',angle=0):
        # Trace the exact outlines, including counters, at large em before scaling.
        with self.at(x,y,angle):
            self.scale(self.measure,self.measure)
            self.set_font_face(fonts[weight])
            self.set_font_size(256)
            def bounds(s):
                self.move_to(0,0)
                self.text_path(s.encode())
                a,b,c,d=[D() for i in range(4)]
                self.path_extents(*map(C.byref,(a,b,c,d)))
                self.new_path()
                return a.value,b.value,c.value,d.value
            size=cap/-bounds('H')[1]
            l,_,r,_=bounds(text)
            self.scale(size/self.measure,size/self.measure)
            self.move_to(-(l+r)/2,0)
            self.text_path(text.encode())
            self.col(ink)
            self.fill()
            return size*(r-l)
    @contextmanager
    def at(self,x=0,y=0,rot=0,sx=1,sy=None):
        self.save()
        self.translate(x,y)
        self.rotate(math.radians(rot))
        self.scale(sx,sy if sy!=None else sx)
        try:yield self
        finally:self.restore()
    def write(self,path):
        assert png(self.s,str(path).encode())==0
        destroy(self.c)
        dispose(self.s)
