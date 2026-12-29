"""Surface continuity, flight 376. Work in the local frame of each instrument.

The small printed maps describe change to the existing finish, never replacement
colour. R is density, G is change of roughness, B is penetration to the next
layer. They are made and packed at assembly time. Measurements below in mm.
"""
import os
import re
import math
from collections import defaultdict

import bpy
import numpy as np

def SAT(a):
    return np.clip(a, 0., 1.)


def fall(d, r):
    u = SAT(1. - d/r)
    return u*u*(3. - 2.*u)


class _Shop:
    """Sample only the scalar channels of the photographed finishes.
    Read existing data blocks without changing colours, mapping or filenames.
    """
    def __init__(self):
        self.mono = {}
        self.stack = {}
        self.maps = {}

    def source(self, key):
        if key not in self.mono:
            import assets
            file = {'prints': ('acg_fingerprints009','opacity'),
                    'rag': ('acg_surfaceimperfections003','opacity'),
                    'cut': ('acg_paintedmetal004','rough'),
                    'roll': ('acg_metal009','rough')}[key]
            path = assets.path(*file)
            img = next((i for i in bpy.data.images if i.filepath and
                        os.path.realpath(bpy.path.abspath(i.filepath))==os.path.realpath(path)
                        and i.colorspace_settings.name=='Non-Color'), None)
            if img is None:
                img = bpy.data.images.load(path, check_existing=False)
                img.name = 'SF · '+file[0]
                img.colorspace_settings.name = 'Non-Color'
            w,h = img.size
            p = np.empty(w*h*4, dtype=np.float32)
            img.pixels.foreach_get(p)
            self.mono[key] = p.reshape(h,w,4)[:,:,0].copy()
            self.stack[key] = img
        return self.mono[key]


class _Print:
    """Local planar mask. A little more than a pixel of film per texel
    on the close panels. Different origins for different lots of plate."""
    def __init__(self,shop,rect,density,seed):
        self.shop = shop
        self.rect = rect
        x0,y0,x1,y1 = rect
        h = self.h = round((y1-y0)*density)
        w = self.w = round((x1-x0)*density)
        self.x = x0 + (np.arange(w,dtype='f')[None,:]+.5)*((x1-x0)/w)
        self.y = y0 + (np.arange(h,dtype='f')[:,None]+.5)*((y1-y0)/h)
        self.rng = np.random.default_rng(seed)
        self.tone = np.ones((h,w),'f')
        self.gloss = np.zeros((h,w),'f')
        self.metal = np.zeros((h,w),'f')
        self.density = density

    def field(self, mm, high=None):
        # Smooth random field, zero mean. Separate lengths along and across grain.
        w,h = self.w,self.h
        def spans(n,r):
            t = (np.arange(n,dtype='f')/(r*self.density)+self.rng.random())
            k = t.astype('i')
            a = t-k.astype('f')
            return k,a*a*(3.-2.*a)
        ix,tx = spans(w,mm)
        iy,ty = spans(h,high or mm)
        v = self.rng.uniform(-1,1,(iy[-1]+2,ix[-1]+2)).astype('f')
        f = (1.-ty[:,None])*v[iy,:]+ty[:,None]*v[iy+1,:]
        return (1.-tx)*f[:,ix]+tx*f[:,ix+1]

    def photo(self, key, mm, angle=0., dx=.5, dy=.5):
        # Never copy a whole PBR set onto the prop. Use its cut marks,
        # brush or contact traces inside the part's own wear pattern.
        plate = self.shop.source(key)
        h,w = plate.shape
        c,s = math.cos(angle)/mm, math.sin(angle)/mm
        u = (self.x*c-self.y*s+dx)*w
        v = (self.x*s+self.y*c+dy)*h
        i,j = np.floor(u).astype('i'),np.floor(v).astype('i')
        u -= i
        v -= j
        i %= w
        j %= h
        k,l = (i+1)%w,(j+1)%h
        return (1.-v)*((1.-u)*plate[j,i]+u*plate[j,k])+v*((1.-u)*plate[l,i]+u*plate[l,k])

    def circle(self,x=0.,y=0.):
        return np.sqrt((self.x-x)**2 + (self.y-y)**2)

    def border(self,x,y,a,b,r=1.):
        # Distance outside a radiused blank, half dimensions a, b.
        u = np.abs(self.x-x)-a+r
        v = np.abs(self.y-y)-b+r
        return np.sqrt(np.maximum(u,0.)**2+np.maximum(v,0.)**2) + np.minimum(np.maximum(u,v),0.)-r

    def dab(self,x,y,a,b):
        return fall(((self.x-x)/a)**2+((self.y-y)/b)**2,1.)

    def seam(self, distance, width, strength, tooth):
        # Packed dry residue at the seat, dull to either side of the contact.
        narrow = fall(distance,width*.32)
        w = strength*(.63*narrow+.37*fall(distance,width))*(.92+.49*tooth)
        self.tone *= 1.-w
        self.gloss += w*.26

    def screws(self,centres,r):
        # Small enough to work on subregions, including the long camera plate.
        x0,y0,x1,y1 = self.rect
        for x,y in centres:
            l,u = (max(0,int((t-r*3)*self.density)) for t in (x-x0,y-y0))
            h,v = (int((t+r*3)*self.density) for t in (x-x0,y-y0))
            if h<=0 or v<=0 or l>=self.w or u>=self.h: continue
            q = np.s_[u:v,l:h]
            xx,yy = self.x[:,l:h]-x,self.y[u:v]-y
            d = np.sqrt(xx**2+yy**2)-r
            grit = self.rng.random(d.shape,dtype='f')
            pat = (.35+.55*grit)*(.65*fall(d,r*.76)+.27*fall(d,2*r))
            self.tone[q] *= 1.-pat
            self.gloss[q] += .19*pat
            a = self.rng.uniform(-3.,3.)
            nick = fall(np.abs(d-self.rng.uniform(.29,1.15)-.22*grit),.35)
            span = SAT((xx*math.sin(a)+yy*math.cos(a))/r - .36)
            self.metal[q] += nick*span*grit*.94

    def pack(self,title):
        img = bpy.data.images.new('SF · '+title,width=self.w,height=self.h,alpha=False)
        p = np.ones((self.h,self.w,4),dtype='f')
        p[:,:,0] = self.tone*.5
        p[:,:,1] = self.gloss+.5
        p[:,:,2] = self.metal
        np.clip(p,0.,1.,out=p)
        img.colorspace_settings.name = 'Non-Color'
        img.pixels.foreach_set(p.ravel())
        img.update()
        img.pack()
        return img,self.rect


class _Layer:
    """Append to the actual linked shader. Leave source sockets, including
    animated ones, in place. No geometry, extra ray queries or shadow tricks."""
    def __init__(self, shop, mat, bs, obs):
        self.shop,self.mat,self.bs,self.obs = shop,mat,bs,obs
        self.tree = mat.node_tree
        self.co = None
        self.frame = None
        self.depth = {}
        self.rows = defaultdict(int)
        self.before = {}
        self.added = []

    def node(self,what,*args,op=None,label=''):
        if self.frame is None:
            self.frame = self.tree.nodes.new('NodeFrame')
            self.added.append(self.frame)
            self.frame.label = '376   /   Surface · '+self.mat.name
            self.frame.location = (self.bs.location.x-2250,min(n.location.y for n in self.tree.nodes)-440)
        n = self.tree.nodes.new('ShaderNode'+what)
        self.added.append(n)
        n.parent = self.frame
        if op: n.operation = op
        n.label=label
        col=0
        for i,s in enumerate(args):
            if s is not None:
                self.link(s,n.inputs[i])
                if isinstance(s,bpy.types.NodeSocket):
                    col=max(col,self.depth.get(s.node,-1)+1)
        n.location = (col*252, -self.rows[col])
        self.rows[col] += 430 if what.startswith('Tex') else 214
        n.hide = not bool(label)
        self.depth[n] = col
        return n

    def link(self,value,slot):
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,slot)
        else:
            if slot.type=='RGBA':
                value=(*value[:3],1.) if isinstance(value,(list,tuple)) else (value,value,value,1.)
            slot.default_value=value

    def get(self,what):
        s=self.bs.inputs[what]
        if s.is_linked: return s.links[0].from_socket
        return tuple(s.default_value) if s.type=='RGBA' else s.default_value

    def set(self,what,value):
        if what not in self.before:
            self.before[what]=self.get(what)
        self.link(value,self.bs.inputs[what])

    def restore(self):
        for n in reversed(self.added):
            self.tree.nodes.remove(n)
        for key,value in self.before.items():
            self.link(value,self.bs.inputs[key])

    def calc(self,op,*args):
        return self.node('Math',*args,op=op).outputs[0]

    def add(self,a,b): return self.calc('ADD',a,b)
    def mul(self,a,b): return self.calc('MULTIPLY',a,b)
    def mad(self,a,b,c): return self.calc('MULTIPLY_ADD',a,b,c)
    def ramp(self,f,a,b,l,h):
        return self.node('MapRange',f,a,b,l,h).outputs[0]
    def coords(self):
        if self.co is None:
            self.co=self.node('TexCoord').outputs['Object']
        return self.co

    def tint(self,c,amount=1.,mode='MULTIPLY'):
        n=self.node('MixRGB',amount,self.get('Base Color'),c)
        n.blend_type=mode
        self.set('Base Color',n.outputs[0])

    def rough(self,v,minimum=.11):
        r=self.add(self.get('Roughness'),v)
        self.set('Roughness',self.calc('MAXIMUM',r,minimum))

    def noise(self,f,detail=1.55,co=None):
        n=self.node('TexNoise',self.coords() if co is None else co)
        n.inputs['Scale'].default_value=f
        n.inputs['Detail'].default_value=detail
        return n.outputs[0]

    def image(self,name,mm,shift=(.5,.5,.5)):
        if name not in self.shop.stack:self.shop.source(name)
        vec=self.node('VectorMath',self.coords(),(1000./mm,)*3,shift,op='MULTIPLY_ADD').outputs[0]
        tex=self.node('TexImage',vec,label=name)
        tex.image=self.shop.stack[name]
        tex.projection='BOX'
        tex.projection_blend=.12
        return tex.outputs[0]

    def plate(self,key,maker,plane='XZ',alloy=(.34,.32,.284),expose=.67,weight=1.):
        if key not in self.shop.maps:
            self.shop.maps[key] = maker(self.shop).pack(key)
        img,(x,y,u,v)=self.shop.maps[key]
        coord=self.coords()
        if plane!='XY':
            axes=self.node('SeparateXYZ',coord)
            coord=self.node('CombineXYZ',*(axes.outputs[a] for a in plane)).outputs[0]
        uv=self.node('VectorMath',coord,(1000/(u-x),1000/(v-y),0.),
                      (-x/(u-x),-y/(v-y),0.),op='MULTIPLY_ADD')
        tex=self.node('TexImage',uv.outputs[0],label=key)
        tex.image=img
        tex.extension='EXTEND'
        split=self.node('SeparateXYZ',tex.outputs[0])
        tone,rough,chip=split.outputs
        self.tint(self.mul(tone,2.),weight)
        self.rough(self.mad(rough,weight,-.5*weight))
        if expose:
            if weight != 1.:
                chip=self.mul(chip,weight)
            self.tint(alloy,chip,'MIX')
            self.set('Metallic',self.mad(chip,expose,self.get('Metallic')))


def _spoke(shop,right):
    # The rolled grain stays with each flange. The keyed runout, machining
    # rings and grease pencil in the original surface remain visible.
    p=_Print(shop,(-135,-135,135,135),4.3,81+right)
    radius=p.circle()
    mill=p.photo('roll',284,1.32 if right else -.21,.44,.28 if right else .55)
    marks=p.photo('prints',106,-.76 if right else 1.76,.51,.59)
    rag=p.photo('rag',309,-.7 if right else .18,.72,.63)
    # Hands lift at the narrow rim and hold down the flange beside the dog.
    touch=fall(np.abs(radius-43),13)+fall(abs(radius-123),13)
    land=fall(abs(radius-36),4)+fall(abs(radius-130.4),2.6)
    prints=touch*SAT((marks-.054)*2.7)
    scuffs=p.photo('cut',284,-.26 if right else .78,.22,.42)
    drag=SAT((scuffs-.165)*3.7)*(.18+.82*touch)
    d=(mill-.45)
    p.tone += .53*d-.093*prints-.12*land+.22*drag-.19*(rag-.11)
    p.gloss += .43*d+.066*prints-.039*land-.068*drag+.133*(rag-.11)-.017
    return p


def _glass(g):
    # The two bowed meter fronts are cut from different areas of a single
    # mask. The range of clear acrylic is protected above the needles.
    p=_Print(g.shop,(-30,-17,90,17),13,195)
    distance=np.maximum(-p.border(0.,0.,29.07,16.295,2.78),
                        -p.border(60.,0.,29.07,16.295,2.78))
    trace=p.photo('prints',106,.101,.34,.17)
    debris=p.photo('rag',133,-.204,.71,.83)
    haze=SAT((debris-.028)*4.)
    split=np.where(p.x<30.,p.x,p.x-60.)
    stroke=fall(abs(p.circle(-14,43)-49+.084*p.field(3.)),.105)*SAT((22-abs(p.x-10))/7)
    crescent=fall(abs(p.circle(74.,-24.)-31.),.139)*SAT((14-abs(p.x-57))/14)
    # A dull border and deposits at the bottom of the two shallow grooves.
    grit=.56+.62*p.field(.22)+.37*p.field(1.4)
    corners=SAT((abs(split)-13)/13)*SAT((6-p.y)/10)
    film=SAT(fall(distance,1.73)*grit+fall(distance,6.8)*haze*.86+
             corners*SAT(trace*2.65)*.61+.82*stroke+.61*crescent)
    p.gloss+=.183*film+.014*haze
    p.tone-=.086*film+.005*haze
    img,_=p.pack('Meter windows')
    xy=g.coords()
    uv=g.node('VectorMath',xy,(1000/120,1000/34,0.),(.25,.5,0.),op='MULTIPLY_ADD').outputs[0]
    location=g.node('ObjectInfo').outputs['Location']
    meter_x=g.node('SeparateXYZ',location).outputs['X']
    import base
    second=g.calc('GREATER_THAN',meter_x,(base.VU[0][0]+base.VU[1][0])*.5)
    uv=g.node('VectorMath',second,(.5,0.,0.),uv,op='MULTIPLY_ADD').outputs[0]
    tex=g.node('TexImage',uv,label='Acrylic')
    tex.image=img
    tex.extension='EXTEND'
    scale,rough,_=g.node('SeparateXYZ',tex.outputs[0]).outputs
    outer=g.node('SeparateXYZ',xy).outputs['Z']
    front=g.ramp(outer,.0059,.0079,0.,1.)
    g.rough(g.mul(front,g.add(rough,-.5)),.02)
    tint=g.node('MixRGB',front,g.get('Color'),g.mul(scale,2.))
    tint.blend_type='MULTIPLY'
    g.set('Color',tint.outputs[0])


def _sill(shop):
    import base
    p=_Print(shop,(-338,-157,338,157),3.0,107)
    center=1000*(base.SLOT[2]-sum(base.TAPE_Z)/2.)
    half=base.SLOT_H*500
    x,y=p.x,p.y-center
    rim=p.border(0,center,base.SLOT_W*500,half,11.)
    stain=p.photo('rag',371,-.036,.47,.14)
    rub=p.photo('cut',238,-.41,.39,.74)
    grain=.54*p.field(.72)+.46*p.field(6.2,2.4)
    # Top: fingernails catch when threading. Bottom: sleeves rest on either
    # side of the latch. Existing chips on this edge don't need enlarging.
    land=fall(abs(rim),20)
    touch=SAT(p.dab(-90,center-half,132,35)+p.dab(24,center-half,84,54)
              +p.dab(-52,center+half,81,23)+p.dab(132,center+half,74,20))
    old=SAT((stain-.038)*3.5)
    damage=SAT((rub-.164)*3.14)*(.15+.66*touch+.15*land)
    # The existing finish below the latch carries primer and the larger
    # chips. Keep this modulation shallow where the two finishes overlap.
    amount=.69+.31*SAT((y+half-4.)/35.)
    p.tone *= 1.+amount*(-.03+.08*grain-.092*old-.086*touch-.17*damage)
    p.gloss += amount*(.09*grain+.064*(old-.28)-.087*touch-.085*damage)
    p.metal += .24*damage*amount
    # Exposed primer under the lip opposite the heavily worn bottom edge.
    chipped=SAT(7*(grain+.65*old-.3*abs(rim-1.12)-.26))*SAT(y/44.)
    p.metal += .86*chipped
    p.tone -= .24*chipped
    p.seam(p.circle(0,center-half-11)-7,10,.5,grain)
    p.seam(abs(y-(half+17.4)),5,.32,grain)
    top=base.TAPE_Z[1]*1000-9-sum(base.TAPE_Z)*500
    p.screws([(s*x,top) for x in (94,229) for s in (-1,1)]+
             [(s*264,z-sum(base.TAPE_Z)*500) for z in (-303,-382) for s in (-1,1)],4.)
    return p


def _clock(shop):
    p=_Print(shop,(-59,-59,59,59),11,142)
    edge=-p.border(0,0,57.8,57.8,1.85)
    radius=p.circle(0,-23)
    dust=p.photo('rag',144,.09,.46,.41)
    prints=p.photo('prints',101,-.33,.64,.43)
    tooth=.54*p.field(.41)+.46*p.field(1.85,.63)
    scuff=p.photo('cut',124,.275,.16,.23)
    belt=fall(abs(radius-16),9)
    finger=SAT(p.dab(14,-31,23,20)+p.dab(-13,-20,14,18)+.56*belt)
    touch=finger*SAT(prints*2.48+.36)
    damage=SAT((scuff-.15)*3.26)
    # The case is handled by the corners, not the centre of the face.
    scuffed=damage*(.11+.54*fall(edge,9)+.38*touch)
    lost=SAT(4.2*(tooth+fall(edge,1.3)*.62-.733))*(.36+.59*fall(abs(p.x)-37,13))
    p.tone += .192*tooth+.52*(dust-.116)+.22*touch
    p.gloss += -.074*touch-.031*belt+.057*tooth+.215*(dust-.14)-.089*scuffed
    p.metal += .11*scuffed+.17*lost
    p.seam(p.border(0,19,52.4,11.9,1.26),3.8,.60,tooth)
    p.seam(radius-11.72,3.2,.56,tooth)
    p.screws([(x,y) for x in (-51,51) for y in (-51,51)],4.5)
    return p


def _stove(shop):
    p=_Print(shop,(-100,-360,136,333),5.2,194)
    dirt=SAT((p.photo('rag',346,.086,.13,.23)-.025)*3.12)
    n=p.field(2.45)
    tooth=.46*n+.54*p.field(.56)
    box=p.border(0,0,68.8,66,5)
    film=p.photo('cut',267,-.124,.27,.31)
    rub=SAT((film-.154)*3.8)*(.28+.53*fall(abs(box),23))
    patina=dirt*(.34+.52*fall(np.abs(box),51))
    p.tone *= .998-.108*patina+.049*tooth-.18*rub
    p.gloss += -.071*patina+.059*tooth-.114*rub
    p.metal += rub*.22
    p.seam(box,14,.51,n)
    p.seam(np.minimum(p.x+79.5,117.5-p.x),8,.58,tooth)
    for xx,yy in ((92,-32),(85,-68),(-44,-152),(6,-152),(54,-152)):
        p.seam(p.circle(xx,yy)-10,8,.45,tooth)
    return p


def _backplate(shop):
    p=_Print(shop,(-68,-75,68,75),7,413)
    n=.41*p.field(.54)+.59*p.field(4.)
    rub=SAT(3.37*(p.photo('cut',187,.5,.28,.12)-.15))
    dirt=p.photo('rag',173,-.43,.45,.75)
    finger=SAT((p.photo('prints',124,-.18,.38,.19)-.02)*2.41)
    edge=-p.border(0,0,66,72.5,4)
    d=p.circle(-8,-19)
    ring=fall(abs(d-39),18)
    p.tone += -.036+.12*n-.32*(dirt-.095)-.27*rub-.14*finger*ring
    p.gloss += .067*n-.11*finger*ring-.109*rub-.057*ring+.13*(dirt-.1)
    p.metal += rub*.34+SAT(5*(n+.7*fall(edge,1.75)-.50))*.59
    p.seam(d-34,8,.37,n)
    p.seam(edge,3,.2,n)
    return p



def _liner(shop):
    # The liner is assembled in airframe coordinates. This is a low-frequency
    # map, common to both sides of each split in the vinyl. A darker and warmer
    # trace beside the central punched strip, interrupted at each well.
    import base
    import sys
    liner=sys.modules.get('region_liner')
    p=_Print(shop,(30800,-910,42900,910),.202,374)
    n=.58*p.field(62,37)+.42*p.field(14,13)
    grain=p.field(11,9)
    slope=p.field(166,235)
    spine=abs(p.y)-500*getattr(liner,'SPINE_W',.096)
    collar=10000
    for x,d in zip(base.CROWN_X,base.WELLS):
        collar=np.minimum(collar,p.circle(x*1000,0.)-d*500-7)
    a=fall(abs(spine),92)*SAT(collar/42)
    shadow=a*(.53+.41*n+.32*slope)
    edge=np.abs(abs(p.y)-1000*math.sqrt(base.RAD**2-base.CEILING**2))
    p.seam(edge,67,.34,n)
    p.seam(abs(collar),49,.39,n)
    p.seam(abs(spine)+25*fall(collar,31),20,.39,n)
    p.tone += -.26*shadow+.071*n+.064*slope
    p.gloss += .122*n+.085*slope+.042*shadow+.046*grain
    if callable(getattr(liner,'roof_edges',None)):
        edge=1.e4
        for xpos in liner.roof_edges():
            edge=np.minimum(edge,np.abs(p.x-xpos*1000))
        p.seam(edge,34,.265,n)
        p.tone -= .067*fall(edge,112)*(.56+n)
    # Return to neutral on outlying pieces of the same lining, including
    # where the airframe continues outside the optical stations.
    fade=fall(abs(p.y)-622,277)*fall(abs(p.x-36850)-4910,1080)
    p.tone=1.+fade*(p.tone-1.)
    p.gloss*=fade
    return p


def _well(shop):
    # Black dish seen in the steering flat. Pin seats and the hand wipe
    # belong to the reflected pressure frame. No work on the silver or ZnS.
    import base
    x0=base.IR*1000
    p=_Print(shop,(x0-355,-355,x0+355,355),1.96,121)
    r=p.circle(x0,0)
    scratch=p.photo('cut',323,.46,.74,.31)
    smear=p.photo('rag',372,.11,.16,.25)
    d=p.circle(x0+58,-33)
    prints=SAT(p.photo('prints',109,.41,.83,.72)*2.6-.15)
    clear=fall(abs(r-114),139)
    corners=p.dab(x0+90,-91,57,83)+p.dab(x0-92,87,41,76)
    wear=SAT((scratch-.144)*2.41)*(.14+.84*corners)
    tooth=p.field(6.,3.4)
    # Last pass of the chamois under the thumb. Abrade the paint at the
    # lip but leave the polished faces completely alone.
    stroke=fall(abs(d-139.),19.)*SAT((p.y+20)/102)
    track=fall(abs(d-144.6+.24*tooth),.52)
    haze=SAT((smear-.04)*3.06)
    p.tone += (.295*tooth+.46*haze-.13)*clear+.38*prints*corners
    p.gloss += clear*(.163*haze-.092+.075*tooth)+corners*prints*.145
    p.gloss -= (.145+.044*np.cos(d*3.16))*stroke
    p.metal += clear*(.266*wear+.166*track*stroke*SAT(.54+tooth))
    studs=[]
    for a,b in ((90,0),(-90,0),(0,90),(0,-90)):
        z=p.circle(x0+a,b)
        p.seam(np.abs(z-60),6.7,.58,tooth)
        p.metal += fall(abs(z-60.25),.76)*SAT((tooth+.16)*1.86)*.22
        for k in range(6):
            q=(k+.5)*math.pi/3
            studs.append((x0+a+55*math.cos(q),b+55*math.sin(q)))
    p.screws(studs,2.73)
    return p


def _station(shop):
    # This is the cream panel shared by the HAND and CHART inserts.
    # Slight dark lip where it is hard to clean underneath the screw-on plates.
    import base
    x=(base.GRIP[0]-base.QMC)*1000+8.
    z=base.GRIP[2]*1000+19.-(base.TAPE_Z[1]*1000+2.4)/2
    p=_Print(shop,(-440,-127,440,127),2.4,751)
    rim=p.border(x,z,66.,72.5,4.)
    paper=p.border(198.5,-14.7,142.5,101.,4.)
    n=.61*p.field(3.3)+.39*p.field(.92)
    rag=SAT((p.photo('rag',474,-.306,.71,.25)-.03)*3.84)
    rub=p.photo('cut',347,.25,.17,.45)
    field=fall(abs(rim),86)
    worn=SAT((rub-.148)*2.86)*field
    p.tone *= .962+.057*n-.120*rag*(.28+field)-.142*worn
    p.gloss += .067*n-.069*rag-.096*worn
    p.metal += worn*.241
    p.seam(rim,14,.66,n)
    p.seam(paper,11,.56,n)
    p.seam(126-abs(p.y),6.6,.39,n)
    return p


def _housing(shop):
    # Shallow change in sheen over the black pressed face. Leave the
    # builder's scratches intact. Concentrate cleaning at the swept sector.
    p=_Print(shop,(-210,-301,126,302),2.7,373)
    r=p.circle()
    smear=p.photo('rag',524,-.32,.7,.29)
    dirt=SAT((smear-.04)*2.7)
    n=p.field(2.42)*.44+p.field(14.2,7.1)*.56
    arc=fall(abs(r-121),40)*SAT(.55+p.x*.012)
    p.seam(r-82.,18,.74,n)
    p.seam(abs(r-112.),13,.49*SAT((p.x+15)*.029)*SAT((p.y+47)*.057),n)
    p.seam(294-abs(p.y),19,.54,n)
    p.tone *= .889+.173*n+.31*dirt-.078*arc
    p.gloss += .094*n+.112*(dirt-.26)-.022-.062*arc
    return p


def _tube(g):
    # Sparse cross-grain on the tube catches the two long reflections
    # differently. A lower collar shelters a narrow band from cleaning.
    handled=any(n.type=='TEX_IMAGE' and n.image and 'finger' in n.image.name.lower()
                for n in g.tree.nodes)
    axis=g.node('SeparateXYZ',g.coords()).outputs['Z']
    band=g.ramp(axis,.028,.11,1.,0.)
    grain=g.image('roll',267,(.2,.77,.39))
    cut=g.image('cut',477,(.74,.62,.07))
    score=g.ramp(cut,.165,.451,0.,1.)
    damage=g.mul(score,g.mad(band,.87,.13))
    amount=.57 if handled else 1.
    g.rough(g.mad(grain,.62*amount,g.mad(damage,-.106*amount,-.312*amount)))
    g.tint((.139,.118,.093),g.mul(damage,.22*amount),'MIX')


def _flesh(g):
    # Use rest attributes already on the moving hand. Keep the animated
    # blanching on top of the wheel. Less specular in the web and palm,
    # a narrower return off the flexed fingers and nail.
    if 'nail' in g.mat.name.lower():
        g.tint((1.018,1.047,1.096))
        g.rough(-.037,.192)
        if not g.bs.inputs['Specular IOR Level'].is_linked:
            g.set('Specular IOR Level',.465)
        return
    rest=next((n for n in g.tree.nodes if n.type=='ATTRIBUTE' and 'dermis' in n.attribute_name.lower()),None)
    if rest is None:return
    xyz=rest.outputs['Vector']
    x=g.node('SeparateXYZ',xyz).outputs['X']
    fingers=g.ramp(x,-112.,-18.,0.,1.)
    satiny=g.noise(.145,1.8,xyz)
    polish=g.mul(fingers,g.ramp(satiny,.29,.69,.0,1.))
    g.rough(g.mad(polish,-.103,-.024),.264)
    if not g.bs.inputs['Specular IOR Level'].is_linked:
        g.set('Specular IOR Level',g.mad(polish,.163,.415))
    g.tint((.963,1.004,1.054))
    g.tint((1.032,.976,1.012),fingers)
    if not g.bs.inputs['Subsurface Weight'].is_linked and 0.<g.get('Subsurface Weight')<.265:
        g.set('Subsurface Weight',min(.265,g.get('Subsurface Weight')*1.22))


def _hardware(g,k):
    # Small local responses. Skip self-lit parts, indicators and optical
    # surfaces. There is no single overlay for the set.
    name=g.mat.name.lower()
    part=name.split('_',1)[0].split('.')[0]
    if k in ('Tool steel','Cable jackets'):
        # The F and H clocks must survive a cut as the same physical unit.
        rand=g.node('ObjectInfo').outputs['Random'] if len(g.obs)>1 and part!='ut' else .48
    if k=='Tool steel':
        # Tiny fasteners with fixed finishes need a little burnishing.
        mill=g.image('roll',83,(.37,.54,.11))
        g.rough(g.mad(mill,.41,g.mad(rand,.117,-.235)))
        g.tint(g.mad(rand,.246,.827))
    elif k=='Instrument racks':
        # Racks at the far station are bluer and further away. A slightly
        # lower value on the panels keeps the eye on working instruments.
        if part in ('alamos','racks'):
            g.tint((.895,.873,.841))
        if not g.bs.inputs['Normal'].is_linked:
            smear=g.image('rag',552,(.44,.28,.61))
            g.rough(g.mad(smear,.31,-.023))
            g.tint(g.ramp(smear,.028,.37,1.,.807))
    elif k=='Cable jackets':
        # Thin PVC is distinct from a rubber boot, a little glossier at
        # the raised bends. Preserve all tricolour, thread and tape work.
        g.rough(g.mad(rand,.088,-.066))
        g.tint(g.mad(rand,.181,.879))
    elif k=='Satin mounts':
        d=g.image('rag',177,(.68,.24,.65))
        g.rough(g.mad(d,.41,-.061))
        g.tint((.49,.405,.283),g.ramp(d,.015,.43,0.,.288))
    elif k=='Bottle green':
        g.tint((1.062,.765,.875),1. if 'paint' in name else .61)
        g.rough(.014)
    elif k=='Patch bay':
        g.tint((.79,.78,.742))
        g.rough(.048)
    elif k=='Chart stock':
        # Dark wet ink and letterpress read by their very different
        # specularity. The UV drawing and wet track still move together.
        if not g.bs.inputs['Specular IOR Level'].is_linked:
            g.set('Specular IOR Level',g.ramp(g.get('Roughness'),.43,.74,.52,.235))
        g.tint((1.,1.019,1.049))
    elif k=='Grip':
        g.tint((.689,.616,.54))
        g.rough(.059)
    elif k=='Window surrounds':
        z=g.node('SeparateXYZ',g.coords()).outputs['Z']
        pressure=g.ramp(z,.24,-.16,0.,1.)
        g.rough(g.mad(pressure,-.146,-.025))
        g.tint((.748,.713,.67),pressure)
    elif k=='Cast keys':
        # Reduce the visual weight of the buttons against the moving
        # return from the aluminium. A worn cap retains the brighter edge.
        g.tint((.844,.807,.775))
        trace=g.image('prints',116,(.51,.28,.45))
        g.rough(g.mad(trace,.227,-.064))
    elif k=='Meter trim':
        # Recesses dull with oxidation around the nickel-plated bezel.
        trace=g.image('rag',179,(.37,.75,.71))
        g.rough(g.mad(trace,.357,-.079))
        g.tint((.41,.373,.298),g.ramp(trace,.022,.31,0.,.52))
    elif k=='Clock knob':
        rub=g.image('prints',114,(.79,.39,.57))
        g.rough(g.mad(rub,.236,-.083))
        g.tint((.115,.081,.062),g.ramp(rub,.05,.49,0.,.22),'MIX')


def _kind(mat,obs,bs):
    name=re.sub(r'\.\d+$','',mat.name.lower())
    part=re.split(r'[._ ]',name)[0]
    tail=re.split(r'[._]',name)[-1]
    objects=' '.join(obj.name.lower() for obj in obs[:9])
    # The builder may have given a fresh finish the name of a stock alloy.
    # A consistent prefix on its users can still identify the instrument.
    inst={re.split(r'[._ ]',o.name.lower())[0] for o in obs}
    if len(inst)==1 and next(iter(inst)) in {'camera','panel','tape','hand','ut','london','liner'}:
        part=next(iter(inst))
    if part=='tape':
        if (re.search('silver|mist|flange|platter|alumi',name) and
             any(re.search('flange|spoked|platter',o.name.lower()) and .25<o.dimensions.x<.28
                 and .25<o.dimensions.y<.28 for o in obs)): return 'Flanges'
        if re.search('cassette|slot|fascia',objects) and len(obs)==1 and obs[0].dimensions.x>.5: return 'Slot'
        if 'satin' in name and 'step' in objects:return 'Meter trim'
    if part=='panel':
        if 'stove' in name and 'plate' in objects:return 'Instrument enamel'
        if 'lacquer' in name and 'clearcoat' in objects:return 'Clock face'
    if part=='ut' and tail=='ink' and 'panel' in objects:return 'Clock face'
    if part=='hand' and 'backplate' in objects and 'plate' in name:return 'Crank plate'
    if part=='liner':
        if (tail=='lining' or tail.endswith('cloth')) and ('canopy' in objects or 'shoulder' in objects):
            return 'Headlining'
        if tail in ('quilt','lot2') and 'fields' in objects:return 'Window surrounds'
    if part in ('roof','crown') and tail in ('well','dark'):return 'Clover cell'
    if part=='camera':
        if ('port skin' in objects or 'port cover' in objects) and len(obs)==1:return 'Selector cover'
        if ('black tube' in objects or 'optical tube' in objects) and any(o.dimensions.z>.60 for o in obs):
            return 'Camera barrel'
    if part=='london':
        if re.search('operator.?panel|operator.?plate',objects) and len(obs)==1:return 'Fascia'
        if re.search('cell.?paint|green.?paint',name) or tail in ('bottle','green'):return 'Bottle green'
    if part=='hand':
        if (tail=='skin' or 'nail' in tail) and any(n.type=='ATTRIBUTE' and 'dermis' in n.attribute_name.lower()
                                                   for n in mat.node_tree.nodes):return 'Fingers'
        if 'knurl' in tail and 'cross cut' in objects:return 'Grip'
    if part=='paris' and re.match('cheek|knuckle|cream|ivory',tail):return 'Satin mounts'
    if part=='chart' and 'stock' in tail and 'strip' in objects:return 'Chart stock'
    if part=='tape' and re.match(r'(key|play cap|red|spare)$',tail) and 'cap' in objects:return 'Cast keys'
    if part=='ut' and tail=='rubber' and 'knob' in objects:return 'Clock knob'
    if part=='racks' and tail=='nickel':return 'Patch bay'
    if (tail in ('rack','drawer','panel') and 'crystal' not in name and
            (part in ('alamos','racks') or len(mat.node_tree.nodes)<31)):
        return 'Instrument racks'
    if (tail in ('testlead','loom','coax','flex','pvc') and part in
        ('alamos','camera','paris','london','hand','looms','side','racks','panel')):
        return 'Cable jackets'
    if (tail in ('steel','alloy','brass','dural','bronze','nickel','copper','gilt','silvered','braze','woodruff')
        and not bs.inputs['Metallic'].is_linked and bs.inputs['Metallic'].default_value>.5
        and not bs.inputs['Normal'].is_linked and len(mat.node_tree.nodes)<30):
        return 'Tool steel'
    return None


def _apply_kind(k,g):
    name=g.mat.name.lower()
    if k=='Flanges':
        import base
        flange=max(g.obs,key=lambda ob:ob.dimensions.x)
        right=flange.matrix_world.translation.x>base.QMC or 'mist' in name
        g.plate('Take-up' if right else 'Supply',lambda w:_spoke(w,right),'XY',expose=0.)
        if not g.bs.inputs['Metallic'].is_linked:
            old=g.get('Metallic')
            g.set('Metallic',old+max(0.,(.76-old)*.76))
        g.tint((1.129,1.03,.988))
    if k=='Meter panes':_glass(g)
    if k=='Slot':g.plate('Punched opening',_sill,'XY',weight=.86)
    if k=='Clock face':
        g.plate('Dimmer',_clock,alloy=(.202,.175,.13),weight=.73 if len(g.tree.nodes)>50 else 1.)
    if k=='Instrument enamel':
        g.plate('Socket',_stove,weight=.68 if len(g.tree.nodes)>60 else 1.)
    if k=='Crank plate':g.plate('Adjuster',_backplate)

    if k=='Headlining':
        recovered=any(n.type=='ATTRIBUTE' and 'laps' in n.attribute_name.lower() for n in g.tree.nodes)
        g.plate('Ceiling seams',_liner,'XY',expose=0.,weight=.48 if recovered else 1.)
        g.tint((.972,.942,.914),.54 if recovered else 1.)
    if k=='Clover cell':
        g.plate('Chamois at IR',_well,'XY',(.253,.254,.262),.38)
        g.tint((.73,.717,.713))
    if k=='Selector cover':
        packed=any(n.type=='TEX_IMAGE' and n.image and n.image.packed_file for n in g.tree.nodes)
        g.plate('Selector seat',_housing,expose=0.,weight=.63 if packed else 1.)
        g.tint((.802,.818,.857))
        if not g.bs.inputs['Specular IOR Level'].is_linked:
            g.set('Specular IOR Level',.833*g.get('Specular IOR Level'))
    if k=='Camera barrel':_tube(g)
    if k=='Fascia':g.plate('Operator plate',_station)
    if k=='Fingers':_flesh(g)
    if k in ('Grip','Instrument racks','Cast keys','Meter trim','Chart stock','Tool steel','Bottle green','Satin mounts',
             'Clock knob','Patch bay','Cable jackets','Window surrounds'):_hardware(g,k)


def apply():
    """Improve the materials of the set that is in the scene."""
    uses=defaultdict(list)
    for ob in bpy.context.scene.objects:
        if ob.type not in {'MESH','CURVE','SURFACE','FONT'}:continue
        for slot in ob.material_slots:
            if slot.material:uses[slot.material].append(ob)
    shop=_Shop()
    counts=defaultdict(set)
    unknown=defaultdict(list)
    preserved=defaultdict(set)
    for mat,objects in uses.items():
        g=None
        try:
            if not mat.use_nodes or not mat.node_tree:
                unknown['no shader'].append(mat.name)
                continue
            nodes=mat.node_tree.nodes
            if any(n.type=='FRAME' and n.label.startswith('376   /   Surface') for n in nodes):
                continue
            if 'emit' in mat.name.lower() or any(n.type=='EMISSION' for n in nodes):
                preserved['sources and readouts'].update(objects)
                continue
            shaders=[n for n in nodes if n.type=='BSDF_PRINCIPLED' and n.outputs[0].is_linked]
            glass=[n for n in nodes if n.type=='BSDF_GLASS' and n.outputs[0].is_linked]
            if (len(glass)==1 and not shaders and re.search('acrylic|pane|perspex',mat.name.lower())
                and all(o.name.lower().startswith('tape_window') and .052<o.dimensions.x<.061
                        for o in objects) and not glass[0].inputs['Roughness'].is_linked):
                bs,kind=glass[0],'Meter panes'
            elif len(shaders)==1:
                bs=shaders[0]
                if bs.inputs['Emission Strength'].is_linked or bs.inputs['Emission Strength'].default_value>0:
                    preserved['sources and readouts'].update(objects)
                    continue
                kind=_kind(mat,objects,bs)
            else:
                kind=None
            if not kind:
                if glass or re.search('glass|quartz|silica|zns|mirror|acrylic|glazing|perspex|crystal|lens|plexi',
                                      mat.name.lower()):
                    preserved['glass and optics'].update(objects)
                elif any(n.type in {'TEX_IMAGE','BUMP'} for n in nodes):
                    preserved['existing textured finishes'].update(objects)
                elif re.search('gasket|rubber|felt|seam|lint|fray|legend|letter|decal|marking|print|stamp|label|ink|tape|thread|chip|oxide|wire|scratch|seal|undercoat|scuff|adhesive|paper|fibre|wool|cloth|linen|cotton|leather',
                               mat.name.lower().split('_',1)[-1]):
                    preserved['lettering, trim and wear detail'].update(objects)
                else:
                    package=re.split('[_. ]',mat.name,maxsplit=1)[0]
                    unknown[package].append(mat.name)
                continue
            # Linked animated values stay upstream. If an instrument keys
            # a BSDF input directly, new links would mask those keyframes.
            anim=mat.node_tree.animation_data
            if anim:
                import base
                prefix=bs.path_from_id()+'.inputs['
                if (any(fc.data_path.startswith(prefix) for fc in anim.drivers)
                    or (anim.action and any(fc.data_path.startswith(prefix)
                                            for fc in base.action_curves(anim.action)))):
                    preserved['directly animated shaders'].update(objects)
                    continue
            g=_Layer(shop,mat,bs,objects)
            _apply_kind(kind,g)
            if g.before:
                counts[kind].update(objects)
        except Exception as e:
            if g is not None:
                try:g.restore()
                except Exception as err:print('SF restore',mat.name,repr(err))
            print('SF skipped',mat.name,repr(e))
    for key,items in sorted(counts.items()):
        print('SF %s · %d objects'%(key,len(items)))
    for key,items in sorted(preserved.items()):
        print('SF retained %s · %d objects'%(key,len(items)))
    for key,names in sorted(unknown.items()):
        print('SF unclassified ·',', '.join(sorted(names)))
