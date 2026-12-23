"""Rain, sun and boot traffic on the outer faces of the forward bays.
Deposit the tracks in metres, in bridge space, once at build time. Channels
are oxide runoff, exposed undercoat/steel, oil/wet shade. Nothing in the
surface maps is keyed to camera or to scene time.
"""
import math
import bpy
import numpy as np
import shared as s

U,V=3328,3072
# x, y of origin on the sheet and samples per metre
WEST=(418,2535,625)
END=(811,1040,625)
WALK=(2225,234,550)
PLATE=(3030,770,920)
UV='SPAN_Patina'

class Marks:
    def __init__(self):
        self.rng=np.random.default_rng(17746)
        self.uniform=self.rng.uniform
        self.sheet=np.zeros((V,U,4),np.float32)
        self.sheet[:,:,3]=1.0
        self.surface=WEST

    def stamp(self,x,y,a,b,channel,strength,shear=0.,rough=.4):
        # Soft bleed, broken perimeter. Small flecks lie beyond the main run.
        ox,oy,k=self.surface
        x,y=x*k+ox,y*k+oy
        a,b=max(1.,a*k),max(1.,b*k)
        p=(a+abs(shear)*b)*1.35
        l,r=max(0,int(x-p)),min(U,int(x+p+2))
        lo,hi=max(0,int(y-1.35*b)),min(V,int(y+1.35*b+2))
        if r<=l or hi<=lo:return
        sl=self.sheet[lo:hi,l:r,channel]
        h,w=sl.shape
        dy=np.arange(lo,hi,dtype='f')[:,None]-y
        dx=np.arange(l,r,dtype='f')[None,:]-x-dy*shear
        rnd=self.rng.random
        jitter=(rnd((h,w),dtype='f')-.5)*.72
        jitter+=rnd(((h+3)//4,(w+3)//4),dtype='f').repeat(4,0).repeat(4,1)[:h,:w]-.5
        falloff=1.-(dx/a)**2-(dy/b)**2
        m=np.clip(falloff+rough*jitter,0,1)**.68*strength
        np.maximum(sl,m,out=sl)

    def fall(self,x,y,length,width=.014,opacity=.78):
        """Washes thin downstream. Hot edge on one side of the wet track."""
        rand=self.uniform
        off=rand(-.41,.41)*width
        slope=rand(-.035,.035)
        self.stamp(x,y-.18*length,width*1.45,length*.31,0,opacity*.62,slope,.44)
        self.stamp(x,y-.006,width*1.7,width*1.8,2,.57,rough=.23)
        for i in range(3):
            s=rand(.35,1.1)
            h=length*s
            self.stamp(x+off+h*.5*slope,y-h*.47,width*rand(.38,.77),h*.58,
                       0,opacity*rand(.68,1.07),-slope,.30)
            self.stamp(x+off+.27*width+h*.34*slope,y-h*.34,.18*width,h*.4,
                       2,opacity*rand(.37,.87),-slope,.28)
            off+=rand(-.77,.77)*width

    def drag(self,x,y,length,width,up=False,metal=.85):
        """Long tool scars with islands of intact paint and darker margins."""
        rand=self.uniform
        def local(dx,dy,a,b,ch,power,rough):
            if up: self.stamp(x+dy,y+dx,b,a,ch,power,rough=rough)
            else: self.stamp(x+dx,y+dy,a,b,ch,power,rough=rough)
        local(0,0,length*.62,width*.87,0,.53,.51)
        local(0,0,length*.51,width*.5,1,metal*.76,.7)
        for j in range(int(rand(4,10))):
            off=rand(-.6,.6)*length
            v=rand(-.57,.57)*width
            local(off,v,length*rand(.018,.16),width*rand(.09,.43),1,metal,.52)

    def run(self,pitch):
        rand=self.uniform
        # The plate seams drain from the lower fastenings. Water accumulates
        # in the channel, then breaks at the free edge in several places.
        for i in range(4):
            y=i*pitch
            for height in (-1.422,.410):
                h=.441 if not i and height>0 else height
                for a in (-1,1):
                    for v in (-1,1):
                        x=(y if i else .018)+a*.065
                        z=h+(.027 if not i and h>0 else .059)*v
                        self.stamp(x,z,.032,.033,0,rand(.29,.75),rough=.29)
                        if rand()<.64:
                            self.fall(x+rand(-.012,.012),z-.013,rand(.061,.286),rand(.006,.016))
                for m in range(2):
                    self.drag(y+rand(-.096,.097),h+.107,rand(.022,.104),rand(.003,.011))
                self.fall(y+rand(-.04,.045),h-.104,rand(.133,.286))
                if i>=3: continue
                for j in range(14):
                    x=y+rand(.13,1.41)
                    self.stamp(x,h-.078,rand(.079,.38),rand(.014,.041),2,rand(.17,.52))
                    if rand()<.74:
                        self.stamp(x,h+.07,rand(.054,.257),.029,0,rand(.16,.41))
                        self.drag(x,h+.101,rand(.014,.121),rand(.003,.009))
                for j in range(6):
                    x=y+rand(.122,1.452)
                    self.fall(x,h+.08,rand(.054,.184),rand(.004,.023),rand(.21,.62))
            for j in range(8):
                self.drag(y+rand(-.061,.061),rand(-1.2,.29),rand(.012,.114),rand(.002,.007),True)
            if i<3:
                for j in range(8):
                    x=y+rand(.064,1.5)
                    self.fall(x,-.951,rand(.066,.216),rand(.006,.025),rand(.25,.63))
                    self.drag(x,-.958,rand(.025,.087),rand(.005,.013))
                for j in range(2):
                    x=y+rand(.19,1.45)
                    self.stamp(x,-1.177,rand(.14,.35),.077,2,.43)
        for x in (.368,.5):
            for z in (.354,.467):
                self.fall(x,z,.083,.009)
        # Marks on the push side of the gate. Dirt collects against the
        # lower seam of the catch. Avoid uniformly outlining all edges.
        self.surface=END
        for i,x in enumerate((-1.099,.91)):
            z=-.103 if i==0 else -.182
            for v in (.45,.338,z+.131,z-.122,-.51,-.93,-1.297):
                l=rand(.15,.336) if v not in (.45,-1.297) else .07
                self.fall(x+rand(-.014,.013),v-.011,l,rand(.008,.019),rand(.63,.95))
                self.stamp(x,v-.001,.033,.036,2,rand(.46,.82),rough=.28)
            for v in (.299,z-.158,-.56,-.98,-1.243):
                self.stamp(x,v-.003,.068,.015,2,.80,rough=.3)
                self.fall(x+rand(-.047,.047),v-.004,rand(.084,.251),rand(.005,.013))
                self.drag(x+rand(-.03,.04),v,rand(.027,.061),.007)
            for side in (-1,1):
                for v in (.263,z+.029,-.456,-.844,-1.153):
                    if rand()<.8:
                        self.drag(x+side*.055,v,rand(.028,.161),rand(.003,.012),True)
            for j in range(4):
                self.drag(x+rand(-.045,.046),z+rand(-.231,.12),rand(.008,.063),.004,True)
            self.drag(x+.041*z,.4,.052,.003,True)
            # Lubricant bled from the pivot and a rag wipe underneath.
            self.stamp(x,z-.015,.054,.141,2,.86,rough=.21)
            self.stamp(x+.009,z-.157,.019,.12,2,.48,.04)
        for z in (-1.261,-1.422):
            for j in range(17):
                x=rand(-1.068,.895)
                self.stamp(x,z-.046,rand(.073,.19),.022,2,rand(.26,.6))
                # Heavy knocks cluster at the two landings. Keep several
                # lengths of intact coating on the intervening sill.
                l,w=rand(.012,.14),rand(.004,.014)
                self.drag(x,z+.05,l,w,metal=.9 if abs(x)>.48 else .31)
                if j%2:self.fall(x,z+.051,rand(.032,.14),.016,rand(.33,.75))
        # Heels on the six raised tread noses, compressed dirt on the
        # bearing bars. Small oil spots cluster below the actuators.
        self.surface=WALK
        for j in range(6):
            y=-.30+.291*j
            self.stamp(.01,y,.254,.346,2,.43,rough=.23)
            for k in range(8):
                x=rand(-.235,.242)
                self.drag(x,y+rand(-.021,.02),rand(.017,.191),rand(.004,.012),metal=rand(.43,.98))
            for side in (-1,1):
                self.stamp(.513*side,y,.022,.021,0,rand(.55,.91))
                self.stamp(.689*side,y+.019,.151,.15,2,rand(.49,.84))
        for j in range(13):
            x=rand(.293,.57)*(-1 if j%2 else 1)
            y=rand(-.248,1.06)
            self.stamp(x,y,rand(.031,.119),rand(.029,.097),2,rand(.62,.99))
            self.stamp(x-.01,y,.034,.03,0,.55)
        # Separate enamel space, so nothing from the truss can cross the 2.
        self.surface=PLATE
        for x in (-.214,.214):
            self.fall(x,.212,rand(.17,.248),.011,.62 if x<0 else .44)
            self.stamp(x,-.229,.03,.036,0,.43)
            self.stamp(x,.229,.032,.036,2,.34)
        for x,y in [(-.262,.188),(-.263,-.202),(.265,.158),(-.236,-.28),(.117,-.28),(.225,.279)]:
            self.drag(x,y,rand(.021,.072),.011,abs(x)>.26,metal=.94)
        for j in range(9):
            self.stamp(rand(-.248,.25),-.283,.075,rand(.012,.027),2,.18)
        # Black margin for mesh parts with no patina UVs.
        self.sheet[:6,:,:3]=0
        self.sheet[:,-8:,:3]=0
        im=bpy.data.images.new('SPAN_Weather',width=U,height=V,alpha=False)
        im.colorspace_settings.name='Non-Color'
        im.pixels.foreach_set(self.sheet.ravel())
        im.update()
        im.pack()
        return im

def project(obj):
    # Only the outward faces have these tracks. A fresh cut through a
    # cleaned-up edge leaves a cross-section behind, not a stretched drip.
    key=obj.name[5:]
    if key not in ('Gate columns','Gate shoes','Truss hardware','X lattice',
                   'Rolled chords','Splice plates','Guard returns','Cross ties',
                   'Field repairs','Landing gussets','Tread angles','Open floor',
                   'Sole plate returns','Bearing castings','ID','Gate web',
                   'Guard clips','Old clamp pads','Fairlead spurs','Rub strakes'):
        return
    mesh=obj.data
    coords=np.empty((len(mesh.vertices),3),'f')
    vi=np.empty(len(mesh.loops),'i')
    n=np.empty((len(mesh.polygons),3),'f')
    counts=np.empty(len(n),'i')
    mesh.vertices.foreach_get('co',coords.ravel())
    mesh.loops.foreach_get('vertex_index',vi)
    mesh.polygons.foreach_get('normal',n.ravel())
    mesh.polygons.foreach_get('loop_total',counts)
    x,y,z=coords[vi].T
    nx,ny,nz=np.repeat(n,counts,axis=0).T
    uv=np.zeros((len(vi),2),'f')
    def place(plane,selection,a,b):
        ox,oy,scale=plane
        uv[selection,0]=(ox+a[selection]*scale)/U
        uv[selection,1]=(oy+b[selection]*scale)/V
    if key=='ID':
        place(PLATE,(nx<-.6)&(x<0),y-.71,z+.56)
    elif key in ('Tread angles','Open floor'):
        place(WALK,nz>.7,x,np.minimum(1.58,y))
    else:
        # A single projection for a complete face avoids streaks over a
        # bevel on the taper of the post.
        starts=np.zeros(len(counts),dtype=int)
        starts[1:]=np.cumsum(counts[:-1])
        cx=np.repeat(np.add.reduceat(x,starts)/counts,counts)
        place(WEST,(nx<-.54)&(cx<-.85),y,np.clip(z,-1.56,.77))
        # Keep side to front transitions off of the flat lands of the posts.
        if key in ('Gate columns','Gate shoes','Gate web','Landing gussets',
                   'Sole plate returns','Bearing castings','Rub strakes'):
            place(END,ny<-.54,x,z)
    if not np.any(uv):return
    layer=mesh.uv_layers.new(name=UV)
    layer.data.foreach_set('uv',uv.ravel())
    mesh.update()


def apply(b,objs):
    for obj in objs:
        project(obj)
    photo=Marks().run(b.pitch)
    for name in ('red','weather','wine','flush','repair','edge','rolled','plaquette','iron','deck'):
        m=b.mats[name]
        plate=name=='plaquette'
        deck=name in ('iron','deck')
        # The weather sheet has no response away from these forward bays.
        # Cap the wet specular response so oil never reads as a mirror.
        nt=m.node_tree
        lk=nt.links.new
        p=nt.nodes['Principled BSDF']
        def node(kind,x,y):
            n=nt.nodes.new('ShaderNode'+kind)
            n.location=(x,y)
            return n
        def arg(src,socket):
            if isinstance(src,bpy.types.NodeSocket):lk(src,socket)
            else:socket.default_value=src
        def mix(f,src,tgt,x,y):
            n=node('MixRGB',x,y)
            arg(f,n.inputs[0])
            arg(src,n.inputs[1])
            arg(s._rgba(tgt),n.inputs[2])
            return n.outputs[0]
        def mathnode(operation,a,b,x,y):
            n=node('Math',x,y)
            n.operation=operation
            arg(a,n.inputs[0])
            arg(b,n.inputs[1])
            return n.outputs[0]
        def src(socket):
            return socket.links[0].from_socket if socket.links else socket.default_value
        coord=node('UVMap',-270,-1450)
        coord.uv_map=UV
        tex=node('TexImage',-60,-1450)
        tex.image=photo
        tex.extension='EXTEND'
        lk(coord.outputs[0],tex.inputs[0])
        mask=node('SeparateColor',270,-1420)
        lk(tex.outputs[0],mask.inputs[0])
        rust,scrub,wet=mask.outputs[:3]
        paint=p.inputs['Base Color']
        rough=p.inputs['Roughness']
        metal=p.inputs['Metallic']
        tint=mix(rust,src(paint),'8B603C' if plate else '563520' if deck else '602C1E',460,740)
        tint=mix(scrub,tint,'49352C' if plate else '9F9990' if deck else 'A78C74',660,740)
        tint=mix(wet,tint,'826F5D' if plate else '2F2924' if deck else '421C16',870,740)
        lk(tint,paint)
        delta=mathnode('ADD',mathnode('MULTIPLY',wet,.158,470,220),
                       mathnode('MULTIPLY',scrub,.094,470,30),665,200)
        gloss=mathnode('SUBTRACT',src(rough),delta,850,220)
        lk(mathnode('MAXIMUM',gloss,.155,1040,220),rough)
        metallic=mathnode('ADD',src(metal),mathnode('MULTIPLY',scrub,
                          .21 if deck else .49,680,-210),880,-215)
        lk(mathnode('MINIMUM',metallic,.87,1070,-220),metal)
        bump=next(n for n in nt.nodes if n.type=='BUMP')
        h=bump.inputs['Height']
        relief=mathnode('SUBTRACT',src(h),mathnode('MULTIPLY',scrub,.73,460,-635),680,-630)
        lk(relief,h)
        bump.location=(975,-585)
        p.location=(1400,360)
        nt.nodes['Material Output'].location=(1690,360)
