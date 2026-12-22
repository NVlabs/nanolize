"""One more portion | kitchen fabric and the path between the worktops.

Survey space in metres. No build on import. All work is in ROOM. Main entry
point at the bottom. The side wall geometry is in walls(), floor in floor()
and drains(). Wear is rasterised in memory once per build, packed as two
non-colour images. Change floor_imprint() or lime_atlas() to adjust a layer.
The water film, trapped peel, paper, shallot scales and leaking valve
water are keyed for random-access playback.

Local seeds are offsets from SEED. The main cutouts and seat locations are
shared with their wear maps. Grouping is by material and type of work, so
the next pass can move or replace components independently.
"""
import math
import random
from math import pi, tau, cos, sin

import bpy
import numpy as np
from mathutils import Vector

import base as B
import shared as S

P = 'ROOM_'
X, Y0, Y1, F, C = B.HALF_ROOM, B.FRONT_IN, B.BACK, B.FLOOR, B.CEILING
W = B.WALL
A0, A1 = B.AISLE_X
XR, YR, _ = B.RANGE_POS
XL, YL, _ = B.LADLE_TIP

# Fixed stage-two survey and inventory.
SEED = 186918
LEAK = (-.190,.18)
JOISTS, BATTENS, STRAPS, KERBS = 9,24,4,14
PIPE_LENGTHS, COUPLINGS, CLAMPS, REPLACED = 6,13,21,3
WIRES, JUNCTIONS, CLEATS, SPLICES = 7,3,14,3
LOSSES, BLISTERS, OLDER, RUST_RUNS = 32,8,15,5
PATCHES, SEAMS, DAMP, TAR = 26,17,7,6
GOUGES, SOLES, BROOM = 11,12,6
CINDERS, FIBRES, LEAVES = 56,21,9
SPLASH, SPECK = 19,63

# (x, y, width, length, nominal slots, missing divider indices)
DRAINS = ((.575,Y0+.395,.255,.167,13,(3,9)),(.153,3.61,.206,.158,11,(7,)))
DRAIN_BOLTS = 8
PIPE_FLANGES = 2
SILT = 65
PINNED = 7
FLOOR_PPM = 526

# Individual prints and the extra scatter counts below supplement the brief.
PRINTS = ((.611,1.012,.32,1,.74),(.261,1.36,-.17,-1,.42),
        (.035,3.951,-2.65,1,.61),(.512,3.426,3.39,-1,.67))
COAL_DUST = 270
AGGREGATE = 624
PAIL_MARKS = 3
FLOUR_FALL = 142
WALL_PPM = 406
DRIP_FANS = 17
SALT_CHIPS = 290
PLUGS = 24
WASH_REPAIRS = 12
WALL_CRACKS = 10
RUBS = 7

# Indices of larger apertures with red brick visible in the bottom.
EXPOSED = {0,3,5,7,8,10,12,20,27,30}
KINDLING = 3
CHIPS = 278
ASHES = 143
STARCH = 48
SHOOTS = 7
BRISTLES = 17


# Static batches and material helpers

def rng(n):
    return random.Random(SEED+n)

def mat(n,h,*args,**kw):
    return S._mat(P+n,h,*args,**kw)

class Parts:
    """Static geometry in survey space, one object per group."""

    def __init__(self,name):
        self.name=P+name
        self.v,self.faces,self.mats,self.indices,self.smooth=[],[],[],[],[]

    def add(self,m,v,faces,smooth=False):
        if m not in self.mats: self.mats.append(m)
        k=len(self.v)
        self.v.extend(v)
        self.faces.extend(tuple(k+a for a in f) for f in faces)
        self.indices.extend([self.mats.index(m)]*len(faces))
        self.smooth.extend([smooth]*len(faces))

    def box(self,m,loc,sz):
        self.add(m,S._cuboid(loc,sz),S._FACES)

    def quad(self,m,*p):
        self.add(m,p,[(0,1,2,3)])

    def rod(self,m,a,b,r,n=10,cap=True):
        self.pipe(m,[a,b],r,n,cap)

    def pipe(self,m,points,r,n=8,cap=True):
        # Transport a ring from point to point, preserving its roll.
        v=[]; faces=[]; vs=[Vector(a) for a in points]
        for i,pt in enumerate(vs):
            d=(vs[min(i+1,len(vs)-1)]-vs[max(i-1,0)]).normalized()
            u=d.orthogonal().normalized() if not i else (u-d*u.dot(d)).normalized()
            w=d.cross(u)
            radius=r[i] if isinstance(r,(tuple,list)) else r
            for j in range(n):
                ang=tau*j/n
                v.append(tuple(pt+radius*(u*cos(ang)+w*sin(ang))))
                k=n*i+j; f=n*i+(j+1)%n
                if i: faces.append((k-n,f-n,f,k))
        self.add(m,v,faces,True)
        if cap:
            self.add(m,v[:n]+v[-n:],[tuple(reversed(range(n))),tuple(range(n,2*n))])

    def screw(self,m,a,d,r=.005):
        a=Vector(a); d=Vector(d)
        self.rod(m,a-d*.001,a+d*.0012,r*1.55,12)
        self.rod(m,a+d*.001,a+d*.0048,r,6)

    def finish(self,bevel=0):
        if not self.faces: return
        ob=S._mesh(self.name,self.v,self.faces,self.mats[0],col=COL)
        for m in self.mats[1:]: ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',self.indices)
        ob.data.polygons.foreach_set('use_smooth',self.smooth)
        if bevel:
            b=ob.modifiers.new(P+'worn corners','BEVEL')
            b.width=bevel
            b.segments=2
            b.harden_normals=True
        return ob

class Graph:

    def __init__(self,m):
        self.nt=m.node_tree
        self.bs=self.nt.nodes.get('Principled BSDF')
        self.xyz=self.node('NewGeometry',-1850,720).outputs['Position']

    def node(self,kind,x,y,**params):
        a=self.nt.nodes.new('ShaderNode'+kind)
        a.location=(x,y)
        for k,v in params.items(): setattr(a,k,v)
        return a

    def set(self,socket,val):
        if isinstance(val,bpy.types.NodeSocket): self.nt.links.new(val,socket)
        else: socket.default_value=val

    def input(self,name):
        return self.bs.inputs[name].links[0].from_socket

    def math(self,op,a,b,x,y):
        n=self.node('Math',x,y,operation=op)
        self.set(n.inputs[0],a); self.set(n.inputs[1],b)
        return n.outputs[0]

    def vec(self,op,a,b,x,y):
        n=self.node('VectorMath',x,y,operation=op)
        self.set(n.inputs[0],a);self.set(n.inputs[1],b)
        return n.outputs[0]

    def tex(self,im,uv):
        n=self.node('TexImage',-1190,-710,extension='EXTEND',image=im)
        self.set(n.inputs['Vector'],uv)
        split=self.node('SeparateXYZ',-864,-710)
        self.set(split.inputs[0],n.outputs[0])
        return split.outputs

    def noise(self,freq,coord,x,y,detail=3.,distortion=.13):
        n=self.node('TexNoise',x,y)
        self.set(n.inputs['Vector'],coord)
        for k,v in [('Scale',freq),('Detail',detail),('Roughness',.67),('Distortion',distortion)]: self.set(n.inputs[k],v)
        return n.outputs['Fac']

    def mix(self,kind,fac,a,b,x,y):
        n=self.node('MixRGB',x,y,blend_type=kind)
        for k,v in enumerate((fac,a,b)): self.set(n.inputs[k],v)
        return n.outputs[0]

    def ramp(self,signal,points,x,y):
        n=self.node('ValToRGB',x,y)
        self.set(n.inputs[0],signal)
        e=n.color_ramp.elements
        for i,(at,h) in enumerate(points):
            item=e[i] if i<2 else e.new(at)
            item.position=at
            item.color=(*S.linear(h),1.) if isinstance(h,str) else (h,h,h,1)
        return n.outputs[0]

    def relief(self,s,depth,strength,normal,x,y):
        n=self.node('Bump',x,y)
        self.set(n.inputs['Strength'],strength)
        self.set(n.inputs['Distance'],depth)
        self.set(n.inputs['Height'],s)
        if normal is not None:self.set(n.inputs['Normal'],normal)
        return n.outputs[0]



# Structure, water supply and electrical runs

def roof():
    p=Parts('flat roof')
    p.box(S.plaster(P+'overhead_','#9C8E72'),(0,(Y0+Y1)/2,C+.09),(2*(X+W),Y1-Y0,.18))
    p.finish()
    r=rng(100)
    timber=mat('black rafters','#514031',.71,0,13,.001,(.22,4,3),wear='#998261')
    cross=mat('furring','#695342',.76,0,15,.001,(4,.3,3),wear='#433327')
    p=Parts('roof beams')
    stations=[];heights=[]
    for i in range(JOISTS):
        y=Y0+.265+i*(Y1-Y0-.53)/(JOISTS-1)+r.uniform(-.02,.02)
        stations.append(y)
        h=r.uniform(.123,.159)
        heights.append(h)
        p.box(timber,(0,y,C-h/2),(2*X,.108,h))
    p.finish(.005)
    p=Parts('furring strips')
    for a,b in zip(stations,stations[1:]):
        for x in (-1.13,.018,1.03):
            p.box(cross,(x+r.uniform(-.006,.006),(a+b)*.5,C-.016),(.07,b-a-.104,.032))
    p.finish(.002)

    services(stations,heights)

def kerbs(stone):
    # Narrow, tooled concrete cove, fits behind both rear counter feet.
    p=Parts('water stops')
    r=rng(85)
    for t in (-1,1):
        y=Y0
        for j in range(KERBS//2):
            end=Y1 if j==KERBS//2-1 else Y0+(j+1)*(Y1-Y0)/(KERBS//2)+r.uniform(-.086,.086)
            h=r.uniform(.07,.083)
            p.box(stone,(t*(X-.010),(y+end)/2,F+h*.5),(.022,end-y-.002,h))
            y=end
    p.finish(.004)

def services(stations,heights):
    r=rng(312)
    iron=mat('hot rolled strip','#433D34',.55,.52,22,.001,wear='#834324')
    zinc=mat('oxidised pipe','#6F695B',.49,.47,26,.00052,wear='#704329')
    bright=mat('new strap','#928A78',.34,.73,48,.00034)
    glaze=mat('cream porcelain','#CFBA91',.31,0,39,.00018,wear='#8D7A5D',coat=.43)
    braid=mat('cotton leads','#28211B',.72,0,95,.00032)
    rubber=mat('friction tape','#393632',.42,0,59,.00023)
    oxide=mat('rust wash','#875631',.83,0,12,.0008,(1,5,.62),wear='#543D2F',var=.85)
    p=Parts('strap irons')
    q=Parts('roof fixings')
    stains=Parts('bleeding oxide')
    for i,j in enumerate((0,2,5,7)):
        t=(-1)**i; y=stations[j]
        seat=C-heights[j]-.0047
        p.box(iron,(t*(X-.004),y,C-.194),(.01,.054,.346))
        p.box(iron,(t*(X-.072),y,seat),(.146,.054,.011))
        # Bent diagonal brace, tied into the joist.
        p.pipe(iron,[(t*(X-.014),y,C-.312),(t*(X-.018),y,C-.299),
                     (t*(X-.124),y,seat-.012),(t*(X-.134),y,seat-.008)],.010,6)
        q.screw(iron,(t*(X-.091),y,seat-.005),(0,0,-1),.008)
        for height in (.195,.253,.33):
            q.screw(zinc,(t*(X-.009),y,C-height),(-t,0,0),.007)
        for h in range(1+(i==1)):
            yy=y+r.uniform(-.021,.021)
            for l in range(4):
                a=yy+r.uniform(-.005,.005)
                z=C-.35
                inset=X-.00026-l*.000052-h*.00019
                stains.quad(oxide,(t*inset,a-.006,z),(t*inset,a+.005,z),
                       (t*inset,a+.002,z-r.uniform(.05,.26)),(t*inset,a-.002,z-.074))
    p.finish(.001)
    stains.finish()
    p=Parts('cold supply')
    # Leave room for the hatch ledger up through Z=2.75 and Y=.13.
    x=-X+.044; z=B.HIGH_LINE+.146
    joins=[Y0]+[Y0+(Y1-Y0)*(i/PIPE_LENGTHS)+r.uniform(-.24,.24) for i in range(1,PIPE_LENGTHS)]+[Y1]
    for a,b in zip(joins,joins[1:]):
        p.rod(zinc,(x,a,z),(x,b,z),.0166,14)
    for y in joins[1:-1]:
        p.rod(iron,(x,y-.032,z),(x,y+.032,z),.021,12)
        p.rod(zinc,(x,y-.025,z),(x,y+.025,z),.024,8)
    for y in (Y0+.032,Y1-.032):
        p.rod(iron,(x,y-.031,z),(x,y+.031,z),.026,12)
    # Both couplings have an inset plate where the pipe meets masonry.
    for end,sgn in ((Y0,1),(Y1,-1)):
        p.rod(iron,(x,end+sgn*.0002,z),(x,end+sgn*.009,z),.039,22)
        p.rod(zinc,(x,end+sgn*.0088,z),(x,end+sgn*.013,z),.028,18)
        for j in range(4):
            ang=.64+pi*j/2
            q.screw(zinc,(x+.0325*cos(ang),end+sgn*.009,z+.0325*sin(ang)),(0,sgn,0),.00325)
    # Six short screw sleeves on old runs; put the cheeks clear of the clamps.
    sleeves=[]
    for j,(a,b) in enumerate(zip(joins,joins[1:])):
        y=a+(b-a)*(.335 if j%2 else .661)
        sleeves.append(y)
        p.rod(iron,(x,y-.028,z),(x,y+.028,z),.0211,16)
        for t in (-1,1):
            p.rod(zinc,(x,y+t*.019,z),(x,y+t*.024,z),.0226,16)
            for k in range(3):
                p.rod(iron,(x,y+t*(.029+k*.0024),z),(x,y+t*(.0302+k*.0024),z),.0176,14)
        if j==0:
            # The one ferrule that enters S1. A folded strip, head and tail.
            p.rod(bright,(x,y-.005,z),(x,y+.005,z),.0226,18)
            p.box(iron,(x+.019,y,z-.017),(.013,.018,.012))
            q.screw(zinc,(x+.022,y,z-.021),(0,0,-1),.0039)
    # Suspension clamps, three changed for zinc.
    for i in range(CLAMPS):
        y=Y0+.168+i*(Y1-Y0-.328)/(CLAMPS-1)+r.uniform(-.041,.041)
        obstacles=joins+sleeves
        y=min((y+.005*k for k in range(-26,27)
               if all(abs(y+.005*k-a)>.055 for a in obstacles)),key=lambda u:abs(y-u),default=y)
        m=bright if i in (2,11,12) else iron
        p.rod(m,(x,y-.009,z),(x,y+.009,z),.02,14)
        p.box(m,(-X+.022,y,z),(.041,.015,.018))
        p.box(m,(-X+.004,y,z),(.009,.027,.098))
        if m==bright:
            for t in (-1,1):
                p.box(m,(x-.015,y,z+t*.017),(.028,.021,.007))
            q.screw(iron,(x+.018,y,z),(1,0,0),.0045)
        for t in (-1,1): q.screw(m,(-X+.008,y,z+t*.036),(1,0,0))
    p.finish()
    p=Parts('cotton twin flex')
    x=X-.031; z=B.HIGH_LINE+.167
    ys=[Y0+.027]+[Y0+.21+(Y1-Y0-.42)*j/(CLEATS-1)+r.uniform(-.045,.045) for j in range(CLEATS)]+[Y1-.027]
    for i,y in enumerate(ys[1:-1]):
        p.rod(glaze,(X,y,z),(x-.014,y,z),.021,14)
        for a in (.002,.018):
            p.rod(glaze,(x+a-.008,y,z),(x+a,y,z),.029,12)
        q.screw(iron,(x-.014,y,z),(-1,0,0))
    for j in (0,7,-1):
        y=ys[j]+(.113 if j==7 else (.025 if j==0 else -.025))
        for a,b,rad in [(0,.033,.047),(.03,.038,.049),(.038,.042,.044)]:
            p.rod(glaze,(X-a,y,z),(X-b,y,z),rad,18)
        for t in (-1,1): q.screw(iron,(X-.042,y,z+t*.034),(-1,0,0))
    for i,(a,b) in enumerate(zip(ys,ys[1:])):
        sag=r.uniform(.005,.022)
        for t in (-1,1):
            points=[(x-.003*sin(pi*k/6),a+(b-a)*k/6,z+t*.011-sag*sin(pi*k/6)) for k in range(7)]
            p.pipe(braid,points,.0047)
            if i in (4,6,12) and t==1:
                p.pipe(rubber,points[2:5],.007)
                for j in (-1,0,1): p.rod(iron,(x-.003,points[3][1]+j*.008,z+.011-sag),
                                                    (x-.003,points[3][1]+j*.008+.006,z+.011-sag),.0078)
    # Seven lengths of rigid surface conduit along west rim. Offset over supply.
    x=-X+.024; z=B.HIGH_LINE+.254
    for i in range(WIRES):
        a=Y0+(Y1-Y0)*i/WIRES; b=Y0+(Y1-Y0)*(i+1)/WIRES
        p.rod(iron,(x,a,z),(x,b,z),.012)
        p.rod(zinc,(x,a,z),(x,a+.036,z),.016)
        for dy in (.004,.029): p.rod(iron,(x,a+dy,z),(x,a+dy+.0045,z),.0178,12)
        for t in (-1,1):
            p.box(zinc,(-X+.003,a+.021,z+t*.019),(.0065,.022,.027))
            q.screw(iron,(-X+.006,a+.021,z+t*.024),(1,0,0),.0044)
        p.box(iron,(x-.012,a+.021,z),(.025,.023,.036))
    p.finish()
    q.finish()



# Walking surface and recessed traps

def floor(m):
    # One contiguous walking surface, real recesses with no sky beneath them.
    p=Parts('slab')
    xs=[-X-W,X+W]; ys=[Y0,Y1]
    for x,y,w,h,_,_ in DRAINS:
        xs.extend((x-w/2,x+w/2)); ys.extend((y-h/2,y+h/2))
    xs.sort();ys.sort()
    for a,b in zip(xs,xs[1:]):
        for c,d in zip(ys,ys[1:]):
            if not any(abs((a+b)/2-x)<w/2 and abs((c+d)/2-y)<h/2 for x,y,w,h,*_ in DRAINS):
                p.quad(m,(a,c,F),(b,c,F),(b,d,F),(a,d,F))
    p.box(m,(0,(Y0+Y1)*.5,F*.2),(2*(X+W),Y1-Y0,F*.4))
    for a in (-X-W,X+W): p.quad(m,(a,Y0,F*.4),(a,Y1,F*.4),(a,Y1,F),(a,Y0,F))
    for b in (Y0,Y1): p.quad(m,(-X-W,b,F*.4),(X+W,b,F*.4),(X+W,b,F),(-X-W,b,F))
    p.finish()

def drains():
    r=rng(927)
    iron=mat('cast iron','#8C8276',.364,.38,58,.00054,wear='#925231',var=.49)
    trim=mat('steel rubbed bare','#C5BBA5',.311,.46,88,.00018,wear='#865639',var=.48)
    rust=mat('packed oxide','#63432D',.55,.36,49,.00098,wear='#342823')
    mud=mat('trapped slurry','#4B4037',.46,0,99,.00028,wear='#251F1A')
    dirt=mat('sandy flakes','#827069',.69,0,87,.00042)
    wet=mat('standing in trap','#201C19',.218,grain=20,depth=.0003,coat=.4)
    crusts()
    for ix,(x,y,w,h,n,bad) in enumerate(DRAINS):
        p=Parts('trap surrounds '+str(ix))
        q=Parts('drain cover '+str(ix))
        p.box(wet,(x,y,F-.041),(w,h,.015))
        for t in (-1,1):
            p.box(rust,(x+t*(w/2-.004),y,F-.022),(.009,h,.043))
            p.box(rust,(x,y+t*(h/2-.004),F-.022),(w-.016,.009,.043))
            p.box(iron,(x+t*(w/2-.017),y,F-.008),(.017,h-.016,.0156))
            p.box(iron,(x,y+t*(h/2-.016),F-.008),(w-.05,.015,.0156))
            # Stepped bright arris on the inset flange
            q.rod(trim,(x+t*(w/2-.011),y-h/2+.012,F-.00054),(x+t*(w/2-.011),y+h/2-.012,F-.00054),.00087,7)
            q.rod(trim,(x-w/2+.012,y+t*(h/2-.011),F-.00056),(x+w/2-.012,y+t*(h/2-.011),F-.00056),.00091,7)
            for j in range(5):
                a=x+r.uniform(-w*.34,w*.34)
                b=y+t*(h*.5-.016)+r.uniform(-.003,.003)
                q.rod(trim,(a,b,F-.00036),(a+r.uniform(.002,.013),b+.0005,F-.00036),.00063,5)
        drain_bars(q,trim,iron,rust,x,y,w,h,n,bad,r)
        drain_fixings(q,r,x,y,w,h,iron,wet,rust,trim,ix)
        drain_dirt(q,r,x,y,w,h,(mud,rust,dirt),ix)
        grating_scars(q,ix,trim,iron,rust)
        p.finish(.00125)
        q.finish()


def grating_scars(p,ix,trim,iron,rust):
    """A dark gap with the galvanized underbar just visible. A repair
    wired to the back edge spans the cracked shoulder of the casting."""
    x,y,w,h,n,bad=DRAINS[ix]
    r=rng(778+ix)
    lip=mat('old zinc '+str(ix),'#C4BAA6',.34,.39,111,.00029,wear='#726857',var=.34)
    ox=mat('rust flakes '+str(ix),'#91482B',.57,.28,137,.00041,wear='#583828',var=.63)
    tie=mat('binding wire '+str(ix),'#CC904F',.302,.63,112,.00026,wear='#654239')
    dx=(w-.046)/n
    # Cross stay visible through the slots, further back on the near grate.
    u=.018 if ix==0 else -.024
    p.rod(iron,(x-w*.46,y+u,F-.012),(x+w*.46,y+u,F-.012),.0063,10)
    p.rod(lip,(x-w*.46,y+u,F-.0071),(x+w*.46,y+u,F-.0071),.002,8)
    for j in range(n):
        if j in bad: continue
        a=x+dx*(j-n/2)
        # Rust has begun eating out from the sand cast junctions.
        if j:
            sign=r.choice([-1,1])
            b=y+sign*(h/2-.024)
            for _ in range(r.randrange(2,5)):
                c=a+r.uniform(-.0027,.0027)
                d=b-sign*r.uniform(.0009,.016)
                p.rod(r.choice((rust,ox,iron)),(c,d,F-.00071),(c+r.uniform(-.0008,.0008),
                        d-sign*r.uniform(.001,.009),F-.00045),r.uniform(.00071,.00143),5)
        # Scrape across, exposing a hairline of unoxidised metal.
        if j and r.random()<.63:
            b=y-.006+(.019 if ix else -.027)*(j/n)+r.uniform(-.003,.003)
            p.rod(lip,(a-.0032,b,F-.00041),(a+.003,b-.002,F-.00037),.00069,5)
    # Fast twisted end pushed down into a gap out of the way of feet.
    a=x+dx*((2 if ix else 8)-n/2)
    b=y+(.029 if ix else -.035)
    for sign in (-1,1):
        profile=[(-.006,-.005),(-.005,-.001),(-.003,.0009),(.002,.0013),
                 (.005,-.0004),(.006,-.004),(.006,-.014),(.004,-.018),
                 (-.004,-.018),(-.006,-.014),(-.006,-.005)]
        p.pipe(tie,[(a+u,b+sign*.0023-(k/10)*.002,F+z) for k,(u,z) in enumerate(profile)],.00117,6)
        p.pipe(tie,[(a-.006-j*.00026+sign*.00083*sin(j*1.44),b+sign*.00103*cos(j*1.44),
                      F-.003-j*.00081) for j in range(11)],.00096,5)
    # Heat-stained replacement plate secured on one side only.
    if ix==0:
        c=x+w/2-.008
        for j in range(4):
            p.rod(ox if j%2==1 else trim,(c-.0032,y+.019+j*.005,F-.00026),
                  (c+.004,y+.015+j*.005,F-.00038),.00125,6)
    p.rod(lip,(x-w*.45,y+(h*.5-.009),F-.00026),
          (x+w*.43,y+(h*.5-.009),F-.00061),.00138,6)

def crusts():
    r=rng(923)
    p=Parts('pebbles in trowelled collar')
    mineral=[mat('basalt '+str(i),c,.52,0,138,.00032,var=.65) for i,c in enumerate(
             ['#6D706F','#948B7B','#373634','#BBB199','#79533D','#514535','#D5C4A4'])]
    # Partly buried, broken off flush. Uneven crushed shell, charcoal
    # and terracotta from the aggregate of the old mortar.
    for ix,(x,y,w,h,*_) in enumerate(DRAINS):
        for j in range(61):
            sign=r.choice([-1,1])
            q=.004+.048*r.random()**1.63
            if j%3:
                c=r.uniform(x-w*.51,x+w*.51)
                d=y+sign*(h*.5+q)
            else:
                c=x+sign*(w*.5+q)
                d=r.uniform(y-h*.51,y+h*.51)
            size=r.uniform(.002,.0087)
            flint(p,r,r.choice(mineral),c,d,size)
    for j in range(74):
        x,y=r.choice([(.959,.144),(.829,.13),(.478,.157),(.57,.195),
                       (-.165,.147),(.311,.394),(.816,3.897),(-.242,3.99)])
        x=r.gauss(x,.042);y=r.gauss(y,.026)
        if A0+.014<x<A1-.014 and .105<y<B.REAR_Y-.014:
            flint(p,r,r.choice(mineral),x,y,r.uniform(.0017,.0077))
    p.finish()

def flint(p,r,m,x,y,radius):
    v=[]; h=r.uniform(.11,.348)*radius
    a=r.uniform(0,tau)
    for j in range(5):
        ang=j*tau/5+a
        d=radius*r.uniform(.73,1.23)
        v.append((x+cos(ang)*d,y+sin(ang)*d*.71,F-.00039))
    v.extend([(x+.56*(v[j][0]-x),y+.52*(v[j][1]-y),F+h*r.uniform(.63,1.14)) for j in range(5)])
    p.add(m,v,[(j,(j+1)%5,(j+1)%5+5,j+5) for j in range(5)]+[(5,6,7,8,9)])


def drain_bars(p,trim,iron,rust,x,y,w,h,n,bad,r):
    """Sand cast section. Proud silver shoulders taper to black toes.
    Three bars have been hammered out, leaving two sets of rough stubs."""
    dx=(w-.046)/n
    for i in range(1,n):
        u=x+(i-n/2)*dx
        if i in bad:
            for t in (-1,1):
                length=.011+.009*(1+cos(i+t))
                v=S._cuboid((u,y+t*(h/2-.022-length/2),F-.008),(.008,length,.015))
                v=[(a+r.uniform(-.0016,.0016),b+r.uniform(-.0036,.0036),c-r.uniform(0,.003)) for a,b,c in v]
                p.add(rust,v,S._FACES)
            continue
        top=F-r.uniform(.0002,.00058)
        rad=r.uniform(.00386,.00476)
        section=[(-1,-.017),(-1,-.0021),(-.93,-.0011),(-.65,-.00021),(-.35,0),
                 (.42,0),(.76,-.00031),(.97,-.00121),(1,-.0022),(1,-.017)]
        shift=r.uniform(-.001,.001)
        for j,(a,b) in enumerate(zip(section,section[1:])):
            def pt(z,t):
                return (u+z[0]*rad+t*shift,y+t*(h/2-.0216),top+z[1])
            m=trim if j in (2,5,6) or (i==5 and j==4) else iron
            if i in (1,n-2) and j in (3,4): m=rust
            p.quad(m,pt(a,-1),pt(b,-1),pt(b,1),pt(a,1))
        for t in (-1,1):
            # fillet where the bars meet the frame
            for s in (-1,1):
                v=y+t*(h/2-.023)
                a=u+s*rad+t*shift
                p.add(iron,[(a,v,top-.00019),(a+s*.004,v,top-.00031),(a,v-t*.0058,top-.00093),
                           (a+s*.0037,v,top-.011),(a,v-t*.0056,top-.011)],[(0,1,2),(1,2,4,3)])

def drain_fixings(q,r,x,y,w,h,m,shadow,aged,trim,ix):
    for t in (-1,1):
        for s in (-1,1):
            a=x+s*(w/2-.017); b=y+t*(h/2-.018)
            q.rod(shadow,(a,b,F-.0011),(a,b,F-.00007),.00751,21)
            q.rod(aged,(a,b,F-.00011),(a,b,F+.00023),.00636,16)
            theta=r.uniform(0,tau)
            if ix and s==t==1:
                q.rod(m,(a,b,F+.00021),(a,b,F+.0019),.00491,6)
            else:
                for ds in (0,pi):
                    ring=[]
                    for j in range(11):
                        ang=theta+ds+.164+(pi-.328)*j/10
                        ring.append((a+.00486*cos(ang),b+.00486*sin(ang),F+.00082))
                    q.add(trim,ring,[tuple(range(11))])
                    for j in range(len(ring)):
                        u,v,z=ring[j]; c,d,_=ring[j-1]
                        q.quad(m,(c,d,F+.00022),(u,v,F+.00022),ring[j],ring[j-1])

def drain_dirt(q,r,x,y,w,h,ms,ix):
    for j in range(SILT):
        t=r.choice((-1,1))
        a,b=(x+t*(w/2-.004),r.uniform(y-h/2,y+h/2)) if j%2 else (r.uniform(x-w/2,x+w/2),y+t*(h/2-.004))
        v=[]
        size=.0009+r.random()**2*.0031
        for k in range(6):
            d=tau*k/6
            v.append((a+size*cos(d),b+size*r.uniform(.68,1.37)*sin(d),F-.00134))
        v.append((a+size*.23,b-size*.33,F+size*r.uniform(.061,.48)))
        q.add(r.choice(ms),v,[(j,(j+1)%6,6) for j in range(6)])
    fibre=mat('plugged scallions','#8C8450',.55,0,67,.0003,coat=.32)
    dark=mat('sodden roots','#6E4934',.42,0,52,.00026,coat=.31)
    for i in range(PINNED):
        sign=-1 if ix else 1
        a=x+sign*r.uniform(-.087,-.051)
        b=y+r.uniform(-.046,-.019)
        bend=r.uniform(-.022,.025); u=r.uniform(.018,.067);v=r.uniform(.02,.069)
        roots=[(a+sign*t*u,b+t*(v+bend*sin(t*5)),F+.0011+sin(5*t)*.0011-.021*max(0,t-.6)) for t in [j/9 for j in range(10)]]
        q.pipe(r.choice((fibre,dark)),roots,r.uniform(.00086,.00186),5)



# Lime skin, underlying masonry and chipped returns

def walls():
    """Cast the outer lime skin right around each chip, showing the returns.
    One patch per variable rectangle, with larger outcrops near the stove.
    """
    r=rng(17)
    p=Parts('masonry core')
    q=Parts('fractured lime')
    s=Parts('exfoliation')
    backing=mat('scratch coat','#84745C',.84,0,15,.0015,wear='#564D40',var=.64)
    mortar=mat('aggregate in render','#9B886C',.81,0,42,.0016,wear='#6D6350',var=.71)
    edge=mat('chalky rim','#CAB997',.9,0,21,.00084,wear='#91836A')
    undercoat=mat('old ochre wash','#A2865E',.86,0,8,.00134,wear='#6E6352')
    brick=brick_materials()
    courses=Parts("kiln red")
    debris=Parts("loose scales")
    render=Parts("scratch coat remnants")
    lime=S.plaster(P)
    holes={1:[],-1:[]}
    for t in (-1,1):
        p.box(backing,(t*(X+W/2+.00725),(Y1+Y0)/2,(C+F)/2),(W-.0145,Y1-Y0,C-F))
        # Partition only for meshing. The shader has no discontinuities at
        # these lines; no gridded joints on the wall.
        rows=[F,.58,1.34,1.93,C]
        for j,(z0,z1) in enumerate(zip(rows,rows[1:])):
            cols=[Y0]+[Y0+(Y1-Y0)*k/4+r.uniform(-.42,.37) for k in range(1,4)]+[Y1]
            for i,(y0,y1) in enumerate(zip(cols,cols[1:])):
                idx=(t==1)*16+j*4+i
                big=(idx*13+6)%LOSSES<OLDER
                rx=min((y1-y0)*.23,r.uniform(.069,.224) if big else r.uniform(.008,.06))
                rz=min((z1-z0)*.25,rx*r.uniform(.38,1.27))
                y=r.uniform(y0+rx*1.55,y1-rx*1.55)
                z=r.uniform(z0+rz*1.55,z1-rz*1.55)
                holes[t].append((y,z,rx,rz))
                corner=[(y0,z0),(y1,z0),(y1,z1),(y0,z1)]
                N=80 if big else 40
                points=[tau*k/N for k in range(N)]+[math.atan2((b-z)/rz,(a-y)/rx)%tau for a,b in corner]
                points.sort()
                rings=[[],[],[],[]]
                phase=r.uniform(0,tau)
                for k,a in enumerate(points):
                    u=rx*cos(a); v=rz*sin(a)
                    along=min(abs(((y1 if u>=0 else y0)-y)/(u or 1e-9)),
                              abs(((z1 if v>=0 else z0)-z)/(v or 1e-9)))
                    radius=.792+.176*sin(2*a+phase)+.107*sin(5*a-phase)+.047*cos(12*a-phase)+.023*sin(21*a)+r.uniform(-.105,.115)
                    for ix,(inset,dist) in enumerate([(0,along),(0,radius),
                           (r.uniform(.0009,.0036),radius*r.uniform(.945,1.052)),
                           (.0147,radius*r.uniform(.87,.99))]):
                        rings[ix].append((t*(X+inset),y+dist*u,z+dist*v))
                if big:
                    rings=split_lime(rings,t,idx,y,z)
                for a,b,m in zip(rings,rings[1:],[lime,edge,mortar]):
                    for k in range(len(a)):
                        corners=[b[k-1],a[k-1],a[k],b[k]]
                        q.quad(m,*corners[::(-t)])
                if big:
                    fragments(debris,idx,t,rings,edge,mortar,lime)
                if idx in EXPOSED:
                    exposed_courses(courses,brick,t,y,z,rx,rz,idx)
                    old_render(render,t,idx,rings,y,z,undercoat,mortar,edge)
                elif big:
                    ring=[(t*(X+.0087),y+(a-y)*1.085,z+(b-z)*1.085) for _,a,b in rings[-1]]
                    mid=(t*(X+.0087),y,z)
                    for k in range(len(ring)):
                        s.add(undercoat,[mid,ring[k-1],ring[k]],[(0,1,2) if t<0 else (2,1,0)])
                if (idx*5)%LOSSES<BLISTERS:
                    a=y+rx*1.35; b=z+.01; size=r.uniform(.014,.041)
                    v=[(t*(X-.0045),a,b)]+[(t*(X+.00025),a+size*cos(k*tau/16),b+size*.71*sin(k*tau/16)) for k in range(16)]
                    s.add(lime,v,[(0,1+k,1+(k+1)%16)[::(-t)] for k in range(16)],True)
    p.finish()
    q.finish()
    s.finish()
    courses.finish(.0021)
    debris.finish()
    render.finish()
    lime_atlas(lime,holes)

def brick_materials():
    clays=[]
    for i,col in enumerate(('#88513E','#975F47','#754637','#674336','#925744')):
        m=mat('clay '+str(i),col,.886,0,26,.0023,(1,.68,1.2),wear='#502F24',var=.69)
        g=Graph(m)
        pores=g.noise(98,g.xyz,-1280,-666,2)
        old=g.noise(15,g.xyz,-1470,-1196,4,.421)
        salts=g.ramp(old,[(.383,.95),(.436,.63),(.473,.069),(.52,.038)],-786,-1105)
        rim=g.mix('MIX',salts,g.input('Base Color'),(*S.linear('#B4A483'),1),-416,731)
        g.set(g.bs.inputs['Base Color'],g.mix('OVERLAY',.86,rim,pores,-186,681))
        g.set(g.bs.inputs['Normal'],g.relief(salts,.0026,.69,g.input('Normal'),-316,-912))
        clays.append(m)
    return clays

def exposed_courses(p,mats,t,y,z,rx,rz,idx):
    """Irregular reveals with a few real staggered courses behind them."""
    r=rng(768+idx)
    y0=max(Y0+.001,y-rx*1.31);y1=min(Y1-.001,y+rx*1.31)
    z0=max(F+.001,z-rz*1.31);z1=min(C-.002,z+rz*1.31)
    for row in range(math.floor((z0-F)/.065),math.ceil((z1-F)/.065)):
        bottom=max(z0,F+row*.065+.0041+r.uniform(-.0014,.0014))
        top=min(z1,F+(row+1)*.065-.0048+r.uniform(-.0016,.0012))
        if top-bottom<.007: continue
        start=Y0-.123*(row%2)
        for j in range(24):
            a=max(y0,start+j*.244+.005+r.uniform(-.0028,.0028))
            b=min(y1,start+(j+1)*.244-.0045+r.uniform(-.002,.002))
            if b-a<.013: continue
            depth=r.uniform(.0085,.011)
            v=S._cuboid((t*(X+depth+.0043),(a+b)/2,(bottom+top)/2),(.0086,b-a,top-bottom))
            v=[(x+r.uniform(-.0003,.0003),u+r.uniform(-.0016,.0016),h+r.uniform(-.0017,.0017)) for x,u,h in v]
            p.add(r.choice(mats),v,S._FACES)

def split_lime(rings,t,idx,y,z):
    """Add subordinate erosion between control points without perturbing
    the random sequence for the rest of the wall."""
    r=rng(3980+idx)
    # An isolated long saw tooth is very unlikely to stay attached.
    for layer in (1,2,3):
        line=rings[layer]
        blurred=[tuple(Vector(b)*.62+(Vector(line[i-1])+Vector(line[(i+1)%len(line)]))*.19)
                 for i,b in enumerate(line)]
        rings[layer]=blurred
    # Keep the outer rectangle on its boundary and add a finer crumble only
    # along the cut. Do not disturb the rectangular corner on either side.
    result=[[] for _ in rings]
    for k in range(len(rings[1])):
        a=Vector(rings[1][k-1]); b=Vector(rings[1][k])
        dist=(a-b).length
        normal=(b-a).cross(Vector((1,0,0))).normalized()
        for s in range(2 if dist>.005 else 1):
            scale=0 if not s else r.uniform(-1,1)*min(dist*.203,.0048)
            for layer,line in enumerate(rings):
                pt=Vector(line[k-1]).lerp(Vector(line[k]),s*.5)
                if layer: pt+=normal*scale*r.uniform(.72,1.01)
                result[layer].append(tuple(pt))
    # Project the eroded perimeter back onto the rectangular fan. A long
    # thin face near a corner can otherwise fold over a neighbour.
    for i,outer in enumerate(result[0]):
        direction=Vector((0,outer[1]-y,outer[2]-z)).normalized()
        for ring in result[1:]:
            x,u,v=ring[i]
            radius=math.hypot(u-y,v-z)
            ring[i]=(x,y+direction.y*radius,z+direction.z*radius)
    return result

def old_render(p,t,idx,rings,y,z,older,mortar,edge):
    """Interrupted ledge of scratch coat left on the brick, more porous
    and laminated than the top coat. Keep the centre mostly open."""
    r=rng(4621+idx)
    skin=[]; lip=[]; inner=[]
    for i,(x,a,b) in enumerate(rings[-1]):
        angle=math.atan2(b-z,a-y)
        d=.108+.111*sin(3*angle+idx*.93)+.065*sin(9*angle+.51)+.059*cos(13*angle)
        d=max(.005,d+r.uniform(-.038,.042))
        outer=Vector((t*(X+.0079),a,b))
        pos=Vector((t*(X+.0077),y,z))
        skin.append(tuple(outer.lerp(pos,-.092)))
        v=outer.lerp(pos,d)
        lip.append((t*(X+r.uniform(.0057,.0084)),v.y,v.z))
        v=outer.lerp(pos,d+.013)
        inner.append((t*(X+.01465),v.y,v.z))
    for i,a in enumerate(lip):
        m=older if r.random()<.18 else mortar
        p.quad(m,skin[i-1],lip[i-1],a,skin[i])
        p.quad(m,lip[i-1],inner[i-1],inner[i],a)
        if r.random()<.69:continue
        # Islands of lime. Kept small and shallow to retain the brick face.
        u=y+(a[1]-y)*r.uniform(.69,.98)
        v=z+(a[2]-z)*r.uniform(.61,.96)
        rad=r.uniform(.0012,.0087)
        h=X+r.uniform(.0068,.0082)
        ring=[]
        for j in range(8):
            theta=tau*j/8
            rr=rad*r.uniform(.61,1.24)
            ring.append((t*(h+r.uniform(-.00047,.0005)),u+rr*cos(theta),v+rr*sin(theta)*.62))
        p.add(edge if i%4==1 else mortar,ring,[tuple(range(8))[::(-t)]])
        for j in range(8):
            p.quad(mortar,ring[j-1],ring[j],(t*(X+.01465),ring[j][1],ring[j][2]),(t*(X+.01465),ring[j-1][1],ring[j-1][2]))

def fragments(p,idx,t,rings,edge,mortar,lime):
    """Lime curls, torn faces and grains of mortar right in the break."""
    r=rng(541+idx)
    for i,base in enumerate(rings[1]):
        if r.random()<.36:
            # Short crescent flake shearing off at the edge.
            a=Vector(base); b=Vector(rings[1][i-1])
            if (a-b).length<.004: continue
            h=a.lerp(b,.34)
            d=(Vector(rings[0][i])-a).normalized()
            u=(b-a).normalized()
            size=min(.0081,(a-b).length*.53)*r.uniform(.57,1.175)
            curl=Vector((-t*r.uniform(.0009,.0031),0,0))
            corner=h+d*size*.18
            v=[corner+d*size*1.62+u*size,corner+d*size*1.24-u*size*.57,
               corner-u*size*.43+curl,corner+.9*u*size+curl*.65]
            v=[tuple(k+Vector((t*.00016,0,0))) for k in v]
            v+= [(x+t*.00082,y,z) for x,y,z in v]
            p.add(r.choice((edge,lime,mortar)),v,S._FACES)
        if r.random()<.52: continue
        # Small aggregate along the cut.
        m=r.choice((mortar,edge))
        origin=Vector(base).lerp(Vector(rings[3][i]),r.uniform(.24,.94))
        radius=r.uniform(.001,.0037)
        v=[origin+Vector((k*radius,0,0)) for k in (-.89,.91)]
        for j in range(5):
            v.append(origin+Vector((r.uniform(-.38,.43),sin(tau*j/5),cos(tau*j/5)))*radius)
        f=[]
        for j in range(5): f.extend([(0,j+2,(j+1)%5+2),(1,(j+1)%5+2,j+2)])
        p.add(m,[tuple(w) for w in v],f)



# Common tools for packed wear maps, in metres

def sat(a):
    return np.clip(a,0,1)

class Atlas:

    def __init__(self,bounds,ppm,seed):
        self.x0,self.x1,self.y0,self.y1=bounds
        self.ppm=ppm
        self.w,self.h=[round(t*ppm) for t in (self.x1-self.x0,self.y1-self.y0)]
        self.dx=(self.x1-self.x0)/self.w
        self.dy=(self.y1-self.y0)/self.h
        self.x=self.x0+(np.arange(self.w,dtype='f')+.5)*self.dx
        self.y=self.y0+(np.arange(self.h,dtype='f')+.5)*self.dy
        self.gen=np.random.default_rng(SEED+seed)
        self.r=rng(seed)
        self.rgb=np.full((self.h,self.w,4),.5,dtype='f')
        self.rgb[:,:,3]=1
        self.grain=self.noise(.012)*.53+self.noise(.004)*.31+self.noise(.047)*.63

    def noise(self,sx,sy=None):
        # Bilinear low-frequency noise, zero centred.
        step=max(1,round(self.ppm*sx))
        rows=max(1,round(self.ppm*(sy or sx)))
        f=self.gen.standard_normal((self.h//rows+2,self.w//step+2),dtype='f')
        u=np.arange(self.w); v=np.arange(self.h)
        a=(u%step/step).astype('f'); b=(v%rows/rows).astype('f')[:,None]
        s=f[:,u//step]*(1-a)+f[:,1+u//step]*a
        return (1-b)*s[v//rows,:]+b*s[1+v//rows,:]

    def crop(self,x0,x1,y0,y1):
        i,j=self.x.searchsorted([x0,x1])
        a,b=self.y.searchsorted([y0,y1])
        return self.x[None,i:j],self.y[a:b,None],self.grain[a:b,i:j],self.rgb[a:b,i:j,:]

    def paint(self,buf,alpha,vals):
        for i,c in enumerate(vals):
            if c is not None:
                buf[:,:,i]+=alpha*(c-buf[:,:,i])

    def spot(self,x,y,rx,ry,angle,vals,strength=1,feather=.24,noise=.14,order=2):
        # Fine irregularity scales down for smaller holes.
        u=cos(angle); v=sin(angle)
        a=(abs(u)*rx+abs(v)*ry)*(1+noise*2.6+feather)
        b=(abs(v)*rx+abs(u)*ry)*(1+noise*2.6+feather)
        xx,yy,g,out=self.crop(x-a,x+a,y-b,y+b)
        dx=xx-x; dy=yy-y
        d=(abs((dx*u+dy*v)/rx)**order+abs((dy*u-dx*v)/ry)**order)**(1/order)
        d+=noise*g
        self.paint(out,sat((1-d)/feather+.5)*strength,vals)

    def stroke(self,path,radius,vals,strength=1,feather=.4,noise=.16):
        # Piecewise segments used for cracks, water channels and scuffs.
        for i,((x,y),(a,b)) in enumerate(zip(path,path[1:])):
            w=radius if not isinstance(radius,list) else radius[i]
            margin=w*(1+feather+noise*3)+.002
            xx,yy,g,out=self.crop(min(x,a)-margin,max(x,a)+margin,min(y,b)-margin,max(y,b)+margin)
            u,v=a-x,b-y
            t=sat(((xx-x)*u+(yy-y)*v)/max(u*u+v*v,1e-10))
            d=np.sqrt((xx-x-t*u)**2+(yy-y-t*v)**2)/w+noise*g
            self.paint(out,strength*sat(.5+(1-d)/max(feather,1/self.ppm/w)),vals)

    def pack(self,name):
        im=bpy.data.images.new(P+name,width=self.w,height=self.h,alpha=False,float_buffer=False)
        im.colorspace_settings.name='Non-Color'
        np.clip(self.rgb,0,1,out=self.rgb)
        im.pixels.foreach_set(self.rgb.ravel())
        im.update()
        im.pack()
        return im

def broken_line(r,coords,scale=.027):
    path=[coords[0]]

    def split(x,y,a,b,k):
        if k==0:
            path.append((a,b));return
        d=r.uniform(-scale,scale)
        xx=(x+a)*.5+(b-y)*d; yy=(y+b)*.5-(a-x)*d
        split(x,y,xx,yy,k-1);split(xx,yy,a,b,k-1)
    for a,b in zip(coords,coords[1:]):
        k=max(1,min(8,int(math.log2(math.dist(a,b)/.019))))
        split(*a,*b,k)
    return path



# Screed  |  R tone, G roughness, B relief

def cement():
    m=mat('rubbed grey cement','#65615A',.54)
    g=Graph(m)
    uv=g.vec('ADD',g.vec('MULTIPLY',g.xyz,(.5/X,1/(Y1-Y0),1),-1610,-730),
             (.5,-Y0/(Y1-Y0),0),-1410,-730)
    value,rough,depth=g.tex(floor_imprint(),uv)
    # Aggregate: smoke-dark grit, chalk inclusions, uneven porous binder.
    bed=g.noise(8.1,g.xyz,-1530,750,5)
    granules=g.noise(115,g.xyz,-1530,318,2)
    dust=g.noise(581,g.xyz,-1530,-116,1,.02)
    binder=g.ramp(bed,[(.243,'#464339'),(.445,'#5C5955'),(.574,'#68645D'),(.78,'#79786A')],-1170,705)
    quartz=g.ramp(granules,[(.25,.067),(.36,.208),(.432,.48),(.557,.54),(.666,.89),(.756,.96)],-1170,351)
    grain=g.mix('OVERLAY',.57,binder,quartz,-862,574)
    finish=g.mix('OVERLAY',1,grain,value,-536,588)
    # Crushed shell in the lighter scuffs, warmer oxide in the cuts.
    shell=g.ramp(value,[(.0,0),(.58,0),(.713,.127),(.896,.407),(1,.62)],-574,1159)
    ochre=g.ramp(value,[(.021,.48),(.184,.215),(.357,0)],-864,1250)
    aged=g.mix('MULTIPLY',ochre,finish,(1.,.627,.429,1.),-285,1103)
    worn=g.mix('MIX',shell,aged,(.534,.477,.377,1.),-161,928)
    g.set(g.bs.inputs['Base Color'],worn)
    offset=g.math('MULTIPLY',g.math('SUBTRACT',granules,.5,-910,56),.37,-718,58)
    g.set(g.bs.inputs['Roughness'],g.math('MAXIMUM',.072,g.math('ADD',rough,offset,-412,89),-242,86))
    # Shallow broad glints, plus a finer normal below the wet skin.
    damp=g.ramp(rough,[(.13,.81),(.22,.44),(.34,.03),(.45,0)],-616,-491)
    g.set(g.bs.inputs['Coat Weight'],damp)
    g.set(g.bs.inputs['Coat IOR'],1.333)
    g.set(g.bs.inputs['Coat Roughness'],g.math('MULTIPLY',rough,.58,-292,-481))
    relief=g.relief(depth,.0053,.66,None,-661,-742)
    g.set(g.bs.inputs['Coat Normal'],surface_current(g,damp,relief))
    stone=g.relief(quartz,.00129,.47,relief,-423,-749)
    g.set(g.bs.inputs['Normal'],g.relief(dust,.0004,.47,stone,-202,-746))
    return m

def floor_imprint():
    a=Atlas((-X,X,Y0,Y1),FLOOR_PPM,1337)
    traffic(a)
    worn_lane(a)
    screed(a)
    seams(a)
    scuffs(a)
    fly_ash(a)
    sole_prints(a)
    cooling_water(a)
    last_bucket(a)
    bucket_feet(a)
    stray_flour(a)
    ledges(a)
    broom_water(a)
    wet_heels(a)
    slab_flaws(a)
    passage_scars(a)
    return a.pack('screed wear')



def worn_lane(a):
    """Pacing route from passage to firebox. Shallow gradients preserve
    the less worn islands where the slab was patched and the dry toes
    at the two counters."""
    xx,yy,g,out=a.crop(-1.34,1.46,Y0,Y1)
    x=.075+.214*np.sin(yy*1.31-1.71)+.104*np.cos(yy*3.34)+.47*sat(1-yy*.99)
    old=out[:,:,2]-.421
    lane=sat((.478-np.abs(xx-x+.33*old)-.024*g)/.291)
    lane*=sat((yy-.132)/.369)*sat((Y1+.051-yy)/.227)
    out[:,:,0]+=.067*lane
    out[:,:,1]-=.086*lane
    out[:,:,2]-=.029*lane
    # Wider, still dark in the grain. The rinse was pushed to the drain
    # from both counters. Keep the grate itself mostly dry and readable.
    r=rng(7311)
    for x,y,rx,ry,angle in [(.526,.486,.414,.227,.38),(.193,3.648,.269,.223,.38),
                             (.54,4.216,.243,.127,1.021),(-.146,4.482,.179,.093,-.873)]:
        a.spot(x,y,rx,ry,angle,(.276,.246,None),.547,.335,.241)
        a.spot(x,y,rx*.84,ry*.84,angle,(.212,.169,.41),.61,.219,.264)
    # Trowelled shallow patch on the left edge, clipped corner.
    x,y=-.451,3.825
    a.spot(x,y,.279,.222,.055,(.307,.413,.316),.761,.18,.051,6)
    a.spot(x+.012,y+.004,.264,.204,.043,(.695,.521,.504),.698,.093,.052,8)
    for j in range(22):
        u=r.uniform(x-.069,x+.079)
        v=r.uniform(y-.165,y+.156)
        a.spot(u,v,r.uniform(.059,.193),r.uniform(.002,.018),.094,
               (r.choice([.706,.781,.341,.561]),.468,.417),.66,.431,.251)

def slab_flaws(a):
    r=rng(698)
    # Fractured corners, bitten out coarse bed, then recessed dark centres.
    for x,y in [(.309,.815),(.864,4.029),(-.406,4.012),(.336,2.284)]:
        for s,t in [(-1,1),(1,-1)]:
            l=r.uniform(.015,.036)
            a.spot(x+s*l*.49,y+t*l*.29,l,l*.78,r.uniform(-1,1),
                   (.753,.653,.379),.74,.17,.22,3)
            a.spot(x+s*l*.36,y+t*l*.24,l*.84,l*.686,r.uniform(-1,1),
                   (.171,.38,.198),1,.19,.289,3)
        for j in range(13):
            size=r.uniform(.0019,.0085)
            a.spot(r.gauss(x,.034),r.gauss(y,.022),size,size*.74,.28,
                   (r.choice([.037,.211,.823]),.43,.216),.88,.38,.255,3)
    for pts in [
        [(.083,.846),(.165,.782),(.156,.65),(.279,.578),(.279,.517),(.425,.452)],
        [(-.415,4.012),(-.332,4.114),(-.12,4.162),(.026,4.381),(.204,4.471)],
        [(.866,4.012),(.747,3.944),(.578,3.588),(.383,3.512),(.246,3.52)]]:
        path=broken_line(r,pts,.213)
        a.stroke(path,.0084,(.252,.296,.393),.58,.96,.511)
        a.stroke(path,.0028,(.042,.234,.159),.89,.438,.24)
        for _ in range(6):
            x,y=r.choice(path)
            crack=broken_line(r,[(x,y),(x+r.uniform(-.128,.157),y+r.uniform(-.094,.108))],.217)
            a.stroke(crack,.00164,(.101,.348,.263),.824,.47,.35)
    # A lead-grey gap where wet dirt has collected against one side.
    for pts in [[(-.421,4.537),(-.406,4.011),(-.407,3.67)],
                [(.864,4.493),(.854,4.019),(.841,3.229)],
                [(-.733,4.003),(-.42,4.013),(.063,4.01)],
                [(.302,.821),(.297,.465),(.292,.103)]]:
        path=broken_line(r,pts,.012)
        a.stroke(path,.014,(.257,.294,None),.51,.91,.491)
        a.stroke(path,.0048,(.103,.267,.195),.89,.48,.423)
    for j in range(27):
        x=r.gauss(-.195,.139)
        y=r.uniform(.248,.927)
        size=r.uniform(.005,.0185)
        a.spot(x,y,size*1.26,size,r.uniform(-1,1),(.331,.421,.31),.84,.61,.194)
        a.spot(x,y,size,size*.86,r.uniform(-1,1),(.051,.151,.412),.89,.271,.151)
        for k in range(j%5):
            a.spot(r.gauss(x,.024),r.gauss(y,.019),size*.31,size*.24,0,
                   (.102,.213,.403),.856,.26,.254)
    # Leaking shutoff wheel. A ring of lime with a shallow water lens
    # in the centre. Broad enough to contain the impact ripples.
    x,y=LEAK
    a.spot(x,y,.097,.084,.03,(.697,.532,.428),.84,.169,.137)
    a.spot(x,y,.086,.079,.03,(.213,.185,.451),1,.211,.106)
    a.spot(x,y,.076,.069,.03,(.217,.113,.474),1,.111,.043)
    a.stroke([(x,y),(-.129,.216),(-.116,.269),(-.058,.327),(-.037,.392)],
             [.03,.015,.012,.022],(.193,.171,.449),.832,.29,.331)


def ledges(a):
    """Grey lime softens around the iron. Trowelled patches break along
    the line of the old cut, leaving a lip of pale crushed aggregate."""
    r=rng(1181)
    for ix,(x,y,w,h,*_) in enumerate(DRAINS):
        # An old rectangular chase and an uneven shallow recut.
        u=w/2;v=h/2
        p=[(x-u-.038,y-v-.023),(x+.014,y-v-.035),(x+u+.024,y-v-.033),
           (x+u+.033,y+.017),(x+u+.052,y+v+.038),(x+u-.046,y+v+.063),
           (x-u-.024,y+v+.037),(x-u-.033,y+.016)]
        if ix:
            p=[(c+r.uniform(-.019,.015),d+r.uniform(-.013,.012)) for c,d in p]
        line=broken_line(r,p+[p[0]],.128)
        a.stroke(line,.015,(.257,.452,.25),.49,1.33,.35)
        a.stroke(line,.0034,(.053,.32,.124),.92,.59,.35)
        for j in range(79):
            c,d=r.choice(line)
            b=math.atan2(d-y,c-x)
            rr=r.uniform(-.021,.016)
            c+=cos(b)*rr; d+=sin(b)*rr
            L=r.uniform(.002,.019)
            a.spot(c,d,L,.62*L,b+1.2,(r.choice([.142,.214,.66,.78]),.61,.31),.83,.26,.313,3)
        # Slurry filling the gap where the grate rattled in its seat.
        p=[(x-u,y-v),(x+u,y-v),(x+u,y+v),(x-u,y+v),(x-u,y-v)]
        a.stroke(p,.014,(.25,.301,.301),.78,.66,.35)
        a.stroke(p,.004,(.081,.225,.182),.96,.23,.22)
    # Scaling directly beneath supply pipe joints on the hatch wall.
    for x,y,s in [(.505,.133,.076),(.838,.128,.051),(-.188,.169,.049),(.186,.116,.022)]:
        a.spot(x,y,s*1.69,s*1.31,.31,(.228,.475,.265),.76,.3,.331)
        a.spot(x,y,s,s*.75,.26,(.812,.677,.492),.85,.21,.217)
        a.spot(x,y,s*.84,s*.58,.26,(.174,.209,.391),.87,.5,.29)
        for j in range(29):
            t=r.uniform(0,pi)
            l=r.gauss(s,.037)
            rad=r.uniform(.002,.011)
            a.spot(x+l*cos(t),y+l*sin(t),rad,rad*.8,t,(r.choice([.103,.874,.576]),.48,.498),.79,.25,.221)
    # Damp wants the low channels, leaving powdery edges downstream.
    for pts,ws in [
        ([(.489,.133),(.532,.212),(.588,.242),(.6,.321),(.565,.405)],
         [.057,.023,.016,.03]),
        ([(.771,4.411),(.546,4.199),(.397,4.057),(.385,4.008),(.19,4.003),
          (.11,3.936),(.063,3.851),(.119,3.788),(.124,3.684)],
         [.141,.073,.04,.033,.049,.024,.064,.051]),
        ([(-.143,4.11),(-.024,4.02),(.127,4.006),(.227,3.938),(.249,3.749),(.22,3.661)],
         [.052,.032,.029,.046,.032])]:
        a.stroke(pts,[w*1.64 for w in ws],(.642,.578,None),.63,.211,.319)
        a.stroke(pts,[w*1.48 for w in ws],(.186,.39,.377),.91,.49,.342)
        a.stroke(pts,ws,(.139,.172,.46),.85,.21,.22)
        a.stroke(pts,[w*.572 for w in ws],(.183,.097,.468),.92,.16,.295)
        for j in range(40):
            i=r.randrange(len(ws));x,y=pts[i]
            rad=r.uniform(.002,.021)
            a.spot(r.gauss(x,ws[i]*1.28),r.gauss(y,ws[i]*1.67),rad,rad*.76,.24,
                   (.127,.184,.414),.87,.48,.262)

def wet_heels(a):
    """Broken dark outline, tread blocks and the dry gaps under the arch.
    The left heel slipped a little by the bench, smearing the last ridges."""
    r=rng(1036)
    for i,(x,y,ang,side,wet) in enumerate([
        (.925,.545,2.53,1,.743),(.638,.991,3.51,-1,.343),
        (-.241,4.872,-2.568,1,.392),(.056,4.312,3.524,-1,.725),
        (-.208,3.811,-2.72,1,.586),(-.073,3.246,3.26,-1,.297)]):
        def local(u,v):
            return x+u*cos(ang)-v*sin(ang),y+u*sin(ang)+v*cos(ang)
        def edge(j,sign):
            v=(j-7)*.0172
            half=.052-.012*(j<9)-.015*max(0,abs(j-7)-5)**1.44
            shift=side*(.008*sin(v*19)-.008*math.exp(-((v+.02)/.04)**2))
            return shift+sign*half,v
        a.spot(x,y,.051,.129,ang,(.123,.244,None),.543*wet,.594,.194,3)
        for sign in (-1,1):
            line=[local(*edge(j,sign)) for j in range(15)]
            for low,high in [(0,5),(7 if sign==side else 5,15)]:
                a.stroke(line[low:high],.0055,(.057,.152,None),wet*.834,.54,.46)
        for j in range(15):
            if 4<=j<=6: continue
            for sign in (-1,1):
                if r.random()<(.13 if i in (0,3) else .41): continue
                u,v=edge(j,sign)
                d=.009 if j>6 else -.005
                pts=[local(u,v),local(u*.59,v-d*.23),local(.002*sign,v-d)]
                a.stroke(pts,r.uniform(.0042,.0085),(.041,r.uniform(.095,.196),None),
                         wet*r.uniform(.59,.96),.61,.396)
                if i==0 and j<4:
                    a.stroke([local(u,v),local(u-.043,v-.022)],.006,(.20,.21,None),.58,.67,.49)
        for j in range(25):
            d=r.uniform(.002,.009)
            a.spot(*local(r.gauss(.017,.044),r.gauss(.044,.058)),d,d*.61,ang,
                   (.132,.167,None),.671*wet,.27,.35)

def broom_water(a):
    # Split bamboo broom fanning out under pressure. Each pass grazes
    # the next one. Wet leading edge, then trails of dry powdered ash.
    r=rng(1039)
    fans=[(.116,1.063,.764,4.53,.51),(.153,1.051,.746,4.98,.36),
          (1.236,.238,.524,1.715,.69),(.965,3.076,.616,1.01,.79),
          (-.61,4.227,.57,-1.39,.94),(-.685,4.192,.68,-1.37,.63)]
    for index,(x,y,rad,ang,extent) in enumerate(fans):
        for j in range(21):
            rr=rad+r.uniform(-.063,.068)
            start=ang+r.uniform(-.099,.156)
            end=extent*r.uniform(.41,1.066)
            def pt(t):
                q=start+end*t
                d=rr+t*(.072 if index%2 else -.041)+.002*sin(7*t)
                return x+d*cos(q),y+d*sin(q)
            path=[pt(k/12) for k in range(13)]
            base=r.uniform(.0016,.0063)
            dark=r.random()<.64
            v=(.121,.26,None) if dark else (.754,.584,None)
            a.stroke(path,[base*(1-.65*(k/12)**3) for k in range(12)],v,
                     r.uniform(.186,.511),.87,.586)
    # A rougher, broken skim where the hot coals stand over the water.
    xx,yy,g,out=a.crop(-.53,.211,.42,1.465)
    dry=sat((.241-np.hypot(xx+.292,(yy-1.04)*.64)+.041*g)/.156)
    out[:,:,1]+=dry*(.067+.024*g)
    out[:,:,2]+=dry*.018*g
    for j in range(26):
        x=r.gauss(-.293,.084); y=r.gauss(1.032,.061)
        size=r.uniform(.004,.024)
        a.spot(x,y,size*1.76,size,-.691,(.179,.481,None),r.uniform(.46,.99),.38,.37)


def traffic(a):
    """Trowel strokes and polished track turning toward each counter."""
    x=a.x[None,:]; y=a.y[:,None]
    broad=a.noise(.28,.35)
    fine=a.noise(.055,.089)
    # Worn to and fro from passage to fire, second lighter path by bench.
    axis=.15+.21*np.sin(y*1.3-1.4)+.063*np.cos(y*4)+broad*.053+fine*.023
    path=sat((.724-abs(x-axis)-.024*a.grain)/.579)
    edge=sat((np.maximum(abs(x)-1.31,np.maximum(.39-y,y-Y1+.32))+a.grain*.02+.07*broad)*3.2)
    foot=sat((.26-np.hypot(x-XR-.39,y-YR)*.4-a.grain*.008)*3)
    a.rgb[:,:,0]=.439+.138*path-.18*edge-.196*foot+.027*broad+.018*fine+.017*a.grain
    a.rgb[:,:,1]=.684-.232*path+.043*edge-.098*foot+.047*broad+.042*fine+.023*a.grain
    a.rgb[:,:,2]=.47-.074*path+.066*edge+.066*fine+.064*broad+.037*a.grain

def screed(a):
    """Hand rubbed repair mortar, including the recuts at both traps."""
    r=rng(143)
    for x,y,w,h,*_ in DRAINS:
        a.spot(x,y,w*.84,h*.91,0,(.315,.54,.33),.74,.28,.084,8)
        a.spot(x,y,w*.728,h*.796,0,(.598,.565,.555),.87,.061,.056,10)
        a.spot(x,y,w*.568,h*.61,0,(.245,.347,.412),.82,.042,.036,14)
    centres=[(.1,.258),(.97,.25),(-.17,.78),(.57,.893),(-.36,.221),(.78,1.6),
             (.093,3.24),(.35,3.73),(-.223,4.163),(.822,3.891),(.6,2.47)]
    for i in range(PATCHES-len(DRAINS)):
        x,y=centres[i] if i<len(centres) else (r.uniform(-X,X),r.uniform(Y0,Y1))
        w=r.uniform(.053,.24); h=w*r.uniform(.19,.69); angle=r.uniform(-.3,.3)+r.choice([0,0,pi/2])
        shade=r.choice([.32,.38,.61,.68])
        a.spot(x,y,w*1.06,h*1.13,angle,(.284,.395,.327),.43,.28,.145,5)
        a.spot(x,y,w,h,angle,(shade,r.uniform(.4,.625),r.uniform(.35,.56)),.74,.13,.123,4)
        for j in range(r.randrange(4,11)):
            delta=r.uniform(-h,h)
            a.spot(x-delta*sin(angle),y+delta*cos(angle),w*r.uniform(.62,1.19),r.uniform(.0018,.007),
                   angle+r.uniform(-.066,.076),(shade+.09,.56,.579),.37,.5,.29)

def seams(a):
    # Edges of separate pours meet a crooked join beside the stove.
    r=rng(128)
    layout=[
        [(-X,.83),(-.25,.818),(.445,.82),(X,.884)],
        [(-X,2.34),(-.79,2.29),(.41,2.28),(X,2.29)],
        [(-X,3.981),(-.136,4.013),(.488,4.012),(X,4.04)],
        [(.291,Y0),(.307,.812),(.34,2.28)],
        [(-.425,2.294),(-.402,4.014),(-.415,Y1)],
        [(.83,2.287),(.854,4.012),(.862,Y1)],
        [(-.37,.19),(-.219,.269),(-.045,.394),(.075,.384),(.299,.53)],
        [(.682,.567),(.809,.669),(.813,.783),(.886,.851)],
        [(.456,.42),(.408,.387),(.297,.37),(.234,.32)],
        [(.707,.412),(.958,.398),(1.093,.15)],
        [(-.044,.395),(-.037,.613),(.14,.82)],
        [(-.48,1.41),(-.262,1.513),(-.115,1.728)],
        [(.84,1.2),(.681,1.454),(.637,1.657),(.343,1.68)],
        [(.056,3.543),(-.183,3.43),(-.414,3.44)],
        [(.246,3.546),(.324,3.347),(.461,3.076),(.376,2.9)],
        [(.22,3.678),(.439,3.847),(.64,4.)],
        [(-.055,5.288),(.244,4.824),(.31,4.51),(.503,4.424),(.603,4.009)]]
    for i,coords in enumerate(layout):
        path=broken_line(r,coords,.006 if i<6 else .211)
        size=r.uniform(.0024,.0038) if i<6 else r.uniform(.0011,.00236)
        w=[size*r.uniform(.61,1.34) for _ in path]
        if i in (0,2,3,6,8,13,15):
            a.stroke(path[1:len(path)*3//4],size*5,(.21,.26,.381),.53,1.45,.29)
        a.stroke(path,[v*2.2 for v in w],(.33,.54,.35),.63,.63,.21)
        a.stroke(path,w,(.129,.47,.09),.89,.27,.26)
        if i>=6:
            # Finer splitting branches on shrinkage cracks.
            for j in range(3):
                x,y=r.choice(path)
                vec=r.uniform(0,tau); L=r.uniform(.033,.149)
                twig=broken_line(r,[(x,y),(x+L*cos(vec),y+L*sin(vec))],.24)
                a.stroke(twig,.00116,(.19,.53,.22),.72)
        if i in (0,2,3,5,6,15):
            start=int(len(path)*(.4 if i in (0,2,5) else .21))
            end=start+max(3,round(len(path)*r.uniform(.094,.31)))
            patch=path[start:end]
            a.stroke(patch,.0119,(.274,.326,.38),.79,.61,.254)
            a.stroke(patch,[r.uniform(.0047,.0111) for _ in patch],(.074,.227,.61),1,.35,.13)

def scuffs(a):
    r=rng(713)
    for i in range(GOUGES):
        x=XR+B.RANGE[0]/2+r.uniform(.018,.135);y=YR+(-.237 if i%2 else .226)+r.uniform(-.05,.05)
        dx=r.uniform(.135,.491);dy=r.uniform(.05,.137)
        a.stroke([(x,y),(x+dx*.68,y+dy*.52),(x+dx,y+dy)],.0052,(.083,.43,.198),.91,.41,.26)
        a.stroke([(x,y+.003),(x+dx*.68,y+dy*.52+.003),(x+dx,y+dy+.003)],.00246,(.829,.61,.627),.82)
    for x,y in [(.029,.615),(-.145,.227),(.316,.598),(.834,1.31),(.657,1.78),(.073,1.178),
                (.32,2.35),(.65,2.81),(.46,3.61),(.014,3.83),(.226,4.179),(-.12,4.751)]:
        theta=r.uniform(0,tau); extent=r.uniform(.63,1.823); radius=r.uniform(.06,.211)
        for j in range(6):
            u=theta+r.uniform(-.24,.23);rad=radius+j*.0037
            path=[(x+rad*cos(u+extent*k/15),y+rad*sin(u+extent*k/15)) for k in range(16)]
            a.stroke(path,r.uniform(.00082,.0039),(.07,.289,.36),r.uniform(.39,.75),.81,.57)
    for x,y,t in [(.136,.418,-1.56),(.326,.504,-1.37),(.892,.659,2.643),
                  (.512,1.89,2.82),(.54,3.961,2.62),(.738,3.839,2.704)]:
        for j in range(23):
            rr=r.uniform(.527,.76)
            u=t+r.uniform(-.083,.045);extent=r.uniform(.37,.91)
            path=[(x+rr*cos(u+extent*k/13),y+rr*sin(u+extent*k/13)) for k in range(14)]
            a.stroke(path,r.uniform(.0011,.0035),(.23,.296,.394),r.uniform(.08,.27),1,.21)

def sole_prints(a):
    r=rng(904)
    for x,y,angle,foot,wet in PRINTS:
        def world(u,v):
            return x+u*cos(angle)-v*sin(angle),y+v*cos(angle)+u*sin(angle)
        a.spot(x,y,.065,.133,angle,(.41,.329,None),.39*wet,.677,.131)
        for j in range(21):
            t=(j-10)*.0106; base=.009*foot*sin(j*.18)
            if 5<=j<=7: continue
            w=.041*max(.1,1-abs(j-10)/11)**.33
            if j<7: w*=.84
            for s in (-1,1):
                x0,y0=world(base+s*.002,t-.003)
                x1,y1=world(base+s*w,t+.0045)
                if r.random()<.125:continue
                a.stroke([(x0,y0),(x1,y1)],r.uniform(.00196,.0047),
                         (.184,r.uniform(.166,.312),None),r.uniform(.25,.88)*wet,.617,.57)
        for j in range(30):
            u=r.uniform(-.042,.042)
            v=r.uniform(-.117,.104)
            a.spot(*world(u,v),r.uniform(.001,.005),r.uniform(.001,.004),angle,(.207,.231,None),.48,.21,.311)

def fly_ash(a):
    # Fine dust brushed toward the edge of the range.
    r=rng(248)
    lip=XR+B.RANGE[0]/2
    for i in range(4):
        a.spot(lip+.018,YR+(i-1.5)*.19,.21,.119,-.61,(.133,.576,.39),.54,1.05,.288)
    for i in range(COAL_DUST):
        x=lip+abs(r.gauss(0,.167))
        y=YR+r.gauss(-.017,.156)
        size=r.uniform(.0016,.0079)
        a.spot(x,y,size*1.3,size,r.uniform(-1,1),(r.choice((.145,.074,.292,.467)),.688,.304),r.uniform(.38,1),.29,.271)
    # Crumbling pits along the joins, with occasional milky white flakes
    # of crushed shell lime or smoothed flat crystals in their centres.
    for i in range(AGGREGATE):
        y=r.choice((.818,2.289,4.01))
        x=r.uniform(-.733,1.11)
        if r.random()<.57:
            y=r.uniform(.149,1.22) if i%2 else r.uniform(2.38,4.78)
        else:
            y+=r.gauss(0,.032)
        size=r.uniform(.0018,.0071)
        a.spot(x,y,size,size*r.uniform(.42,.99),r.uniform(-1,1),(.16,.53,.175),.811,.271,.176)
        if i%3==1:
            a.spot(x+.001,y-.001,size*.7,size*.46,.3,(.761,.399,.458),.872,.34,.26)

def cooling_water(a):
    r=rng(19)
    a.spot(XL,YL,.159,.172,.04,(.253,.32,.392),.77,.758,.192)
    a.spot(XL,YL,.069,.051,.16,(.131,.149,.49),.92,.137,.202)
    for i in range(69):
        angle=r.uniform(0,tau);d=r.uniform(.063,.203);l=r.uniform(.002,.01)
        a.spot(XL+d*cos(angle),YL+d*sin(angle),l,l*.76,angle,(.14,.215,None),.92)
    for x,y,u,v,ang in [(-.286,.523,.203,.103,-.27),(-.156,.384,.111,.076,.29),
                          (.109,.418,.282,.064,.212),(.41,.478,.118,.096,-.78),
                          (.684,.557,.183,.097,.619),(.893,.745,.222,.041,.83),
                          (.392,3.734,.267,.097,.351),(.088,3.503,.139,.12,-.82),(.643,3.909,.176,.083,.86),
                          (.79,4.132,.28,.06,1.47),(.77,4.413,.233,.132,.965)]:
        a.spot(x,y,u*1.15,v*1.43,ang,(.239,.327,.416),.67,.75,.263)
        a.spot(x,y,u,v,ang,(.241,.181,.442),.78,.22,.36)
        a.spot(x,y,u*.86,v*.74,ang,(.315,.108,.464),.94,.119,.324)
        for j in range(14):
            dx=r.gauss(0,u*.69);dy=r.gauss(0,v*1.14);size=r.uniform(.002,.0155)
            a.spot(x+dx*cos(ang)-dy*sin(ang),y+dx*sin(ang)+dy*cos(ang),
                   size,size*r.uniform(.48,.97),ang,(.216,.157,.478),r.uniform(.51,1))

def last_bucket(a):
    """Thin wash along the low joint below the firebox, broken by islands
    that have already dried in the heat. Only the cooler end still drains."""
    r=rng(520)
    path=[(-.405,1.12),(-.282,1.039),(-.214,1.019),(-.106,.93),(-.017,.918),
          (.056,.852),(.243,.828),(.309,.811),(.318,.664),(.369,.626),(.442,.501)]
    w=[.026,.088,.068,.047,.034,.029,.013,.021,.024,.019]
    a.stroke(path,[s*1.922 for s in w],(.254,.335,None),.73,1.058,.261)
    a.stroke(path,w,(.226,.169,.474),.91,.466,.342)
    a.stroke(path,[s*.537 for s in w],(.265,.121,.472),.94,.211,.216)
    for i,(x,y) in enumerate(path[:-1]):
        for j in range(17):
            u=r.gauss(x,w[i]*1.38)
            v=r.gauss(y,w[i]*1.14)
            size=r.uniform(.0021,.018)
            if j%3:
                a.spot(u,v,size,size*.58,-.3,(.204,.162,.444),r.uniform(.33,.91),.29,.18)
            else:
                a.spot(u,v,size*1.47,size,-.41,(.412,.531,.531),r.uniform(.43,.95),.44,.269)

def surface_current(g,damp,normal):
    # Sub-millimetre motion on the wet coat alone, no moving texture on dry
    # concrete. A short drift toward the gratings, strongest at the start.
    n=g.node('VectorMath',-1750,-1509,operation='ADD')
    g.set(n.inputs[0],g.xyz)
    for frame,off in [(1,(0,0,0)),(31,(-.028,.022,.003)),(72,(-.047,.028,.006)),(120,(-.059,.036,.009))]:
        n.inputs[1].default_value=off
        n.inputs[1].keyframe_insert(data_path='default_value',frame=frame)
    g.nt.animation_data.action.name=P+'wash draining away'
    advect=g.vec('MULTIPLY',n.outputs[0],(.62,1.53,1),-1530,-1514)
    small=g.noise(19.,advect,-1296,-1514,1.74,.42)
    wave=g.relief(small,.00221,.73,None,-987,-1496)
    # Leave sharp edges in the damp halo, open up the broad reflection.
    return g.mix('MIX',damp,normal,wave,-726,-1416)

def bucket_feet(a):
    """Overlapping interrupted footings, where a pail came off the hook.
    Include water that has wicked out from the heavier edge on one side."""
    r=rng(63)
    for x,y,radius,wet in [(-.234,2.774,.129,.53),(-.285,2.817,.131,.19),(.503,4.252,.118,.66)]:
        a.spot(x,y,radius*1.07,radius*1.03,.2,(.278,.367,None),.34*wet,.24,.14)
        for start,span in [(-2.34,.94),(.065,.876),(2.34,.48)]:
            theta=start+r.uniform(-.17,.231)
            path=[(x+radius*cos(theta+j*span/19),y+radius*sin(theta+j*span/19)) for j in range(20)]
            a.stroke(path,[r.uniform(.006,.018) for j in path],(.168,.283,None),.47*wet,1.12,.24)
            a.stroke(path,[r.uniform(.002,.008) for j in path],(.204,.259,.467),.69*wet,.6,.338)
        for j in range(37):
            t=r.gauss(.3,.77)
            dist=radius+abs(r.gauss(0,.063))
            size=r.uniform(.002,.016)
            a.spot(x+dist*cos(t),y+dist*sin(t),size,size*r.uniform(.48,.986),t,
                   (.128,.163,None),r.uniform(.39,.94)*wet,.471,.223)
    # Cold wash running down the joint to the grate.
    path=[(.535,4.151),(.48,4.001),(.361,3.891),(.321,3.739),(.21,3.657)]
    a.stroke(path,[.042,.027,.051,.083],(.154,.213,None),.45,1.04,.41)
    a.stroke(path,[.017,.011,.019,.016],(.233,.139,.44),.72,.52,.271)

def stray_flour(a):
    r=rng(356)
    # A heel has turned in a spill of starch; the floor retains a fan of
    # powder, more white nearest the kneading bench.
    a.spot(.892,2.351,.118,.247,-.64,(.706,.703,None),.461,.91,.44)
    a.spot(.719,2.413,.238,.119,-.72,(.789,.733,None),.294,.96,.329)
    for j in range(26):
        radius=r.uniform(.265,.444)
        extent=r.uniform(.231,.662)
        theta=r.uniform(.231,.679)
        path=[(.429+radius*cos(theta+k*extent/12),2.173+radius*sin(theta+k*extent/12)) for k in range(13)]
        a.stroke(path,r.uniform(.0019,.0087),r.choice([(.772,.834,None),(.203,.46,None)]),.381,.61,.571)
    for i in range(FLOUR_FALL):
        x=r.gauss(.851,.151); y=r.gauss(2.364,.186)
        if x>A1-.011: continue
        j=.001+r.random()**2*.0123
        a.spot(x,y,j,j*.77,r.uniform(-1,1),(.838,.792,.6),.814,.63,.41)



# Lime on both sides  |  R smoke, G stains, B relief

def lime_atlas(lime,holes):
    sides=[]; marks=[]
    for t in (-1,1):
        a=Atlas((Y0,Y1,F,C),WALL_PPM,1282+t)
        wall_wear(a,t)
        rewash(a,t)
        wall_drips(a,t)
        wall_faults(a,t)
        utensil_rubs(a,t)
        rear_wash(a,t)
        wall_checks(a,t,holes[t])
        ghost_fixings(a,t,marks)
        sides.append(a.rgb)
    old_plugs(marks,holes)
    a.rgb=np.concatenate(sides,axis=0)
    a.h*=2
    im=a.pack('lime age')
    g=Graph(lime)
    pos=g.node('SeparateXYZ',-1710,-660)
    g.set(pos.inputs[0],g.xyz)
    xyz=g.node('CombineXYZ',-1470,-677)
    u=g.math('SUBTRACT',pos.outputs[1],Y0,-1960,-911)
    v=g.math('SUBTRACT',pos.outputs[2],F,-1960,-1091)
    side=g.math('GREATER_THAN',pos.outputs[0],0,-1940,-1289)
    g.set(xyz.inputs[0],g.math('MULTIPLY',u,1/(Y1-Y0),-1700,-897))
    g.set(xyz.inputs[1],g.math('ADD',g.math('MULTIPLY',v,.5/(C-F),-1700,-1071),
                              g.math('MULTIPLY',side,.5,-1700,-1292),-1484,-1043))
    tone,oil,depth=g.tex(im,xyz.outputs[0])
    pitted=g.noise(143.,g.xyz,-1159,-1219,2.4)
    a=g.mix('OVERLAY',1,g.input('Base Color'),tone,-328,626)
    aged=g.mix('MULTIPLY',oil,a,(.88,.62,.31,1),-87,627)
    # Cool ash underneath warm discoloured lime, broken into the edges
    # by the same oil and tide marks. No global camera colour change.
    cool=g.ramp(tone,[(.083,.46),(.19,.81),(.353,.34),(.47,0),(.529,0)],-1251,-1791)
    aged=g.mix('MULTIPLY',cool,aged,(.58,.811,.94,1),77,932)
    micro=g.ramp(pitted,[(.249,.134),(.383,.48),(.557,.526),(.724,.672)],-789,-1089)
    g.set(g.bs.inputs['Base Color'],g.mix('OVERLAY',.53,aged,micro,137,668))
    n=g.relief(depth,.005,.59,g.input('Normal'),-559,-871)
    g.set(g.bs.inputs['Normal'],g.relief(micro,.0021,.6,n,-284,-1064))
    g.set(g.bs.inputs['Roughness'],g.math('SUBTRACT',g.input('Roughness'),
                                     g.math('MULTIPLY',oil,.471,-403,-1332),-110,-1254))

def wall_wear(a,t):
    y=a.x[None,:]; z=a.y[:,None]
    blur=a.noise(.312,.41)
    vapour=a.noise(.098,.278)
    chalk=a.noise(.012,.042)
    brush=a.noise(.007,.163)
    dust=a.noise(.048,.069)
    g=a.grain
    height=z+.036*blur+.026*dust+.01*g
    top=sat((z-C+.52+.071*blur)*1.95)
    corners=sat(np.maximum((Y0+.34-y),(y-Y1+.36))*3+.034*blur+.031*vapour)
    tline=.429+.019*np.sin(y*5)+.026*np.cos(y*9.5)
    rising=sat((tline-height)*22+.71)
    band=sat(1-abs(height-tline)*42)
    tide=sat((.55-height)*2.61)
    salt=sat((g+.73*dust-.43*chalk-.33)*2.4)*rising
    grime=.116*corners+.089*top+.068*rising+.063*band+.133*tide
    if t<0:
        # Soot gathers at the flue, spreads as the wall rises.
        dist=abs(y-YR-.063*z+.082*vapour+.036*dust+.015*g)
        centre=sat((1.45+.39*z-dist)/(1.5+.28*z))
        soot=sat((z-.49+.123*blur)*.76)*centre
        grime+=.381*soot+.105*sat((.33-dist)*3.32)
        oil=.42*soot+.28*top
    else:
        oil=.69*sat((1.57-height)*2.7)*sat((2.075-y+.16*vapour))
        grime+=.059*oil
    mildew=sat((.41*blur+.54*vapour+.22*dust+.14*chalk+.1*g-.291)*2.1)
    a.rgb[:,:,0]=.527-grime+.058*salt-.059*mildew+.017*blur+.012*chalk+.013*dust+.016*g+.007*brush
    a.rgb[:,:,1]=.038+.278*rising+.226*oil+.134*mildew+.026*dust
    a.rgb[:,:,2]=.485-.165*salt+.047*chalk+.044*dust+.052*vapour+.058*g+.018*brush

def wall_drips(a,t):
    r=a.r
    for i in range(DRIP_FANS):
        y=r.uniform(Y0,Y1)
        z=r.choice([r.uniform(2.72,3.1),r.uniform(.98,1.92)])
        L=r.uniform(.096,.512)
        w=r.uniform(.025,.124)
        a.spot(y,z-L*.41,w,L*.684,.03,(.206,.564,.38),.19,.94,.267)
        for j in range(r.randrange(3,10)):
            u=r.gauss(y,.64*w); l=L*r.uniform(.19,1.34)
            thick=r.uniform(.002,.014)
            v=u+r.uniform(-.008,.011)
            a.stroke([(u,z),(v,z-l*.39),(v+.001,z-l)], [thick,thick*.49],
                     (.197,.64,None),r.uniform(.13,.36),1.26,.34)
            a.spot(v+.001,z-l,thick*.81,thick*1.67,0,(.145,.62,None),.325,.87)
    # Dried oil and splashed water. Splatter goes up and runs down.
    work=[(.61,1.13,.251),(2.2,1.07,.267),(3.64,1.19,.12)] if t<0 else [(.546,1.186,.254),(1.672,1.095,.168),(2.64,1.21,.262),(4.874,1.151,.273)]
    for y,z,spread in work:
        a.spot(y,z,.354,.237,.04,(.271,.627,.417),.32,1.1,.27)
        for i in range(109):
            u=r.gauss(y,spread); v=z+r.gauss(0,spread*.514)
            size=.0018+r.random()**4*.013
            a.spot(u,v,size,size*r.uniform(.72,1.64),r.uniform(-.3,.3),
                   (.12,.68,.445),r.uniform(.3,.76),.46,.17)
            if i%12==5:
                a.spot(u,v-.021,size*.55,.028,0,(.037,.728,None),.44,.72,.31)

def wall_checks(a,t,holes):
    r=a.r
    for y,z,rx,rz in holes:
        a.spot(y,z,rx*1.36,rz*1.53,0,(.228,.33,.339),.426,.721,.21)
        for j in range(int(11+rx*125)):
            d=r.uniform(0,tau)
            size=.002+r.random()**3*.016
            x=y+rx*cos(d)*r.uniform(.68,1.51)
            h=z+rz*sin(d)*r.uniform(.76,1.62)
            a.spot(x,h,size,size*r.uniform(.31,1),d,(.223,.51,.032),.85,.285,.28)
        if r.random()<.36: continue
        for j in range(r.randrange(1,3)):
            d=r.uniform(0,tau)
            v=[(y,z)]
            for _ in range(r.randrange(2,7)):
                d+=r.uniform(-.81,.83)
                length=r.uniform(.032,.118)
                v.append((v[-1][0]+length*cos(d),v[-1][1]+length*sin(d)))
            path=broken_line(r,v,.19)
            a.stroke(path,.0048,(.26,None,.366),.31,.92,.24)
            a.stroke(path,[.0017-.0009*j/len(path) for j in range(len(path))],(.039,.221,.063),.87,.28,.29)
            if len(path)>6:
                u,h=path[-6]
                a.stroke(broken_line(r,[(u,h),(u-.043,h+.114)],.211),.0012,(.135,.27,.294),.76)
    for j in range(SALT_CHIPS):
        y=r.uniform(Y0,Y1)
        z=r.uniform(F,.541) if j<SALT_CHIPS*.6 else r.uniform(F,C)
        size=r.uniform(.001,.013)
        a.spot(y,z,size,size*.54,r.uniform(-1.3,1.3),(.31,.24,.197),.71,.39,.34)

def old_plugs(marks,holes):
    """Lime squeezed up around filled holes and oxide blisters. These
    marks sit in the wall surface, with no hardware protruding."""
    p=Parts('old wall plugs')
    filler=mat('putty','#C7B694',.79,0,71,.00041,wear='#83725A')
    sunk=mat('plug core','#584235',.82,0,84,.00046,wear='#946444')
    scale=mat('oxide scale','#815033',.58,.14,53,.00082,wear='#503024')
    ash=mat('gummed wash','#9E8A6D',.86,0,67,.00054,wear='#715B45')
    r=rng(615)
    for t,u,v,j in marks:
        if any(math.hypot((u-y)/(rx+.018),(v-z)/(rz+.018))<1.16 for y,z,rx,rz in holes[t]):
            continue
        n=r.randint(13,22)
        filled=j==1
        size=r.uniform(.011,.0151) if filled else r.uniform(.0069,.0091)
        center=(t*(X-(.0018 if filled else .00012)),u,v)
        ring=[]
        for i in range(n):
            d=tau*i/n
            s=size*r.uniform(.741,1.28)
            du,dv=s*cos(d),s*sin(d)*1.073
            high=r.uniform(.00052,.0021)
            ring.append([(t*(X+.00022),u+du*1.3,v+dv*1.3),
                         (t*(X-high),u+du,v+dv),
                         (t*(X-high*.87),u+du*.789,v+dv*.789),
                         (t*(X-.00028),u+du*.616,v+dv*.616)])
        for i in range(n):
            a,b=ring[i-1],ring[i]
            for k in range(3):
                m=filler if filled else (ash if k==0 else scale)
                p.quad(m,*[a[k],b[k],b[k+1],a[k+1]][::(-t)])
            p.add(filler if filled else sunk,[a[3],b[3],center],[(0,1,2)[::(-t)]])
    p.finish()

def ghost_fixings(a,t,marks):
    """Old shelf footprints, lime plugs and a few rusty bleed lines."""
    r=a.r
    rows=[(.42,2.32,.55),(1.62,1.375,.64),(3.21,1.771,.56),(4.35,2.53,.48)] if t<0 else [
          (.297,1.368,.655),(.495,2.414,.52),(1.86,1.701,.842),(3.9,1.11,.52)]
    for y,z,w in rows:
        z+=r.uniform(-.021,.019)
        a.spot(y+w*.5,z,w*.568,.108,0,(.309,.316,None),.33,.791,.166,6)
        a.spot(y+w*.5,z,w*.505,.081,-.004,(.614,.082,.541),.18 if t<0 and y<.6 else .402,.315,.13,8)
        for j in range(3):
            u=y+w*(.04+.46*j);v=z+r.uniform(-.011,.012)
            marks.append((t,u,v,j))
            a.spot(u,v,.021,.022,.21,(.293,.414,.391),.78,.38,.33)
            if j==1:
                a.spot(u,v,.014,.012,.21,(.712,.209,.741),.89,.36,.214)
                continue
            a.spot(u,v-.041,.007,.055,.016,(.182,.753,None),.61,.68,.293)
            a.spot(u,v,.0069,.0069,.21,(.041,.452,.061),.976,.19,.088)

def rewash(a,t):
    r=rng(271+t)
    centres=[(.67,1.66,-.1),(1.23,1.33,.74),(2.34,1.87,-.21),(3.04,1.27,-.15),(3.56,1.95,.523),(4.26,.716,.124)] if t<0 else [
        (.341,1.24,-.74),(.977,1.143,-.291),(.754,2.27,.14),(1.94,1.55,.075),(2.42,1.829,.442),(3.228,1.145,.259)]
    for i,(y,z,theta) in enumerate(centres):
        # Broad passes of a worn brush, broken bristles along the edges.
        width=r.uniform(.039,.119)
        length=width*r.uniform(1.75,3.81)
        b=r.uniform(.557,.718)
        amount=r.uniform(.087,.24)
        if t<0 and i==0:amount*=.46
        a.spot(y,z,width,length,theta,(b,.062,.586),amount,.64,.23,6)
        for j in range(32):
            shift=r.uniform(-width,width)
            along=r.uniform(-length*.136,length*.212)
            u=y+shift*cos(theta)-along*sin(theta)
            v=z+shift*sin(theta)+along*cos(theta)
            tail=r.uniform(.65,1.28)*length
            tone=r.uniform(.504,.737)
            a.spot(u,v,r.uniform(.0013,.0083),tail,theta+r.uniform(-.011,.024),
                   (tone,.109,r.uniform(.481,.599)),r.uniform(.25,1.14)*amount,.61,.29,4)
        # A skim of pale mortar, slightly proud on the last pass.
        a.spot(y+.53*width,z-.1*length,width*.22,length*.812,theta+.11,
               (b+.071,.107,.654),amount*.85,.58,.21,4)

def wall_faults(a,t):
    r=rng(281+t)
    faults=[[(.171,2.54),(.392,2.182),(.925,1.812),(1.076,1.57)],
            [(2.272,2.56),(2.323,2.356),(2.316,2.018),(2.436,1.85)],
            [(.779,.156),(.981,.624),(1.152,.725),(1.45,1.203)],
            [(2.909,1.096),(3.152,1.148),(3.254,1.423),(3.31,1.5)],
            [(3.204,2.72),(3.419,2.349),(3.827,2.28),(4.168,2.086),(4.12,1.84)]] if t<0 else [
            [(.112,1.197),(.291,1.198),(.437,1.033),(.501,.926)],
            [(.783,1.659),(.766,1.361),(.889,1.262),(.915,1.186),(.824,1.09)],
            [(1.39,2.71),(1.54,2.354),(1.834,2.147),(1.911,1.896)],
            [(2.364,.976),(2.313,1.231),(2.411,1.474),(2.411,1.69)],
            [(3.271,1.938),(3.182,1.775),(3.12,1.763),(2.992,1.619),(2.917,1.373)]]
    for v in faults:
        path=broken_line(r,v,.117)
        # More fissures than continuous black lines. A lime lip catches light.
        a.stroke(path,.008,(.219,.427,.446),.165,.817,.52)
        for i in range(len(path)-1):
            u,b=path[i]; w,h=path[i+1]
            if r.random()<.125:continue
            width=r.uniform(.0007,.0018)
            a.stroke([(u+.002,b-.0007),(w+.002,h-.0007)],.0019,(.71,.115,.613),.46,.22,.24)
            a.stroke([(u,b),(w,h)],width,(.126,.31,.173),.793,.25,.217)
            if r.random()<.15:
                d=math.atan2(h-b,w-u)+r.choice((-.93,.726))
                l=r.uniform(.029,.115)
                twig=broken_line(r,[(u,b),(u+l*cos(d),b+l*sin(d))],.166)
                a.stroke(twig,.00093,(.192,.2,.32),.73,.68,.411)

def utensil_rubs(a,t):
    """Disturbed wall beneath an old hanging rail."""
    r=rng(953+t)
    centres=[(1.593,1.155),(2.235,1.193),(2.492,1.17),(3.912,1.44)] if t<0 else [(.487,1.236),(.931,1.299),(1.33,1.181)]
    for y,z in centres:
        radius=r.uniform(.142,.316)
        a.spot(y,z,.085,.051,0,(.296,.53,.38),.34,.813,.241)
        for j in range(13):
            rad=radius+r.uniform(-.038,.021)
            offset=r.uniform(-.242,.359)
            theta=r.uniform(.14,.83)
            p=[]
            for k in range(8):
                ang=offset+(k/7-.5)*theta
                p.append((y+sin(ang)*rad,z+radius-cos(ang)*rad))
            a.stroke(p,r.uniform(.00078,.00274),(.196,.531,.244),r.uniform(.112,.282),.692,.561)



# Aisle only  |  all scatter is south of the rear work area

def outside_traps(x,y,pad=.018):
    return all(abs(x-u)>w/2+pad or abs(y-v)>h/2+pad for u,v,w,h,*_ in DRAINS)

def scatter(r,clusters,pad=.018):
    # Leave peripheral furniture zones to the other builders.
    while True:
        a,b,s=r.choice(clusters)
        x,y=r.gauss(a,s),r.gauss(b,s*.71)
        if A0+pad<x<A1-pad and Y0+pad<y<B.REAR_Y-pad and outside_traps(x,y,pad):
            return x,y

def crumbs():
    r=rng(16)
    crumbs=Parts('spent fuel')
    ash=[mat('coal '+str(i),h,.61 if i!=2 else .33,0,86,.00061,wear='#60574C',var=.68) for i,h in enumerate(
        ('#2F2721','#61544F','#262522','#8C8175','#392322'))]
    bread=[mat('scraps '+str(i),h,.68,0,173,.00028,var=.65) for i,h in enumerate(('#BC9B66','#514433','#DED0AB','#83684F'))]
    for i in range(CINDERS):
        x,y=scatter(r,[(-.28,.45,.106),(-.33,.68,.13),(-.21,.755,.085),(.338,.387,.078),
                       (.808,1.09,.195),(.91,2.36,.23),(-.18,3.36,.24),(.83,3.84,.25)])
        m=r.choice(ash if x<.3 else bread)
        radius=r.uniform(.0021,.009) if i%5 else r.uniform(.008,.014)
        n=r.randrange(5,9)
        h=radius*r.uniform(.36,1.5)
        v=[]
        for j in range(n):
            t=tau*j/n
            rr=radius*r.uniform(.58,1.23)
            u,w=rr*cos(t),rr*sin(t)
            v.extend([(x+u,y+w*.8,F-.00035),(x+.58*u+.12*radius,y+.57*w,F+r.uniform(.53,1.09)*h)])
        top=[v[j] for j in range(1,len(v),2)]
        for j in range(0,len(v),2):
            crumbs.quad(m,v[j-2],v[j],v[j+1],v[j-1])
        crumbs.add(m,top,[tuple(range(n))])
    crumbs.finish()

def grit():
    """Window of fresh aggregate knocked loose mostly along old joints."""
    r=rng(814)
    p=Parts('sweepings')
    mats=[mat('grit '+str(i),h,.63,0,184,.00028,var=.68) for i,h in enumerate((
        '#554939','#373027','#897965','#B7AA90','#775C46','#C4B99D','#A88758','#39332D','#756D60'))]
    coal=[mat('char '+str(i),h,.54 if i!=1 else .321,.123,108,.00053,wear='#4F453E',var=.57) for i,h in enumerate(
        ('#262323','#403834','#615855','#AEA699','#64534C'))]
    chalk=mat('starchy crumbs','#C0A87F',.78,0,153,.00041)
    for i in range(CHIPS+ASHES+STARCH):
        if i<CHIPS:
            x,y=scatter(r,[(.293,.796,.071),(.601,.814,.099),(.364,.548,.056),
                         (.996,.173,.154),(.136,.256,.093),(.195,3.752,.097),
                         (-.215,4.036,.112),(.611,4.024,.129),(.933,3.324,.184),(-.22,1.624,.13)],.009)
            shade=r.choice(mats)
            d=.0011+r.random()**3*.0044
        elif i<CHIPS+ASHES:
            x,y=scatter(r,[(-.308,.63,.123),(-.269,.811,.095),(-.121,.395,.105),(-.29,1.019,.047)],.009)
            shade=r.choice(coal)
            d=.0011+r.random()**4*.0058
        else:
            x,y=scatter(r,[(.899,1.179,.113),(.886,1.084,.052),(.816,2.249,.169),(.667,2.371,.169)],.009)
            shade=r.choice((mats[3],mats[5],chalk))
            d=.0011+r.random()**2*.0035
        h=r.uniform(.39,1.49)*d
        v=[]
        for j in range(4):
            t=tau*j/4+r.uniform(-.37,.41)
            v.append((x+d*cos(t),y+d*sin(t)*r.uniform(.51,1.12),F-.00019))
        v.append((x+d*.34,y+d*.14,F+h))
        v.append((x-d*.53,y-d*.12,F+h*r.uniform(.49,1)))
        p.add(shade,v,[(0,1,4),(1,2,5),(1,5,4),(2,3,5),(3,0,4),(4,5,3)])
    p.finish()

def greens():
    r=rng(104)
    p=Parts('trampled greens')
    leaves=[mat('chive '+str(i),c,.5,0,62,.00022,(1,4,2),var=.51,coat=.17)
            for i,c in enumerate(('#626832','#ADB364','#465328','#767D34','#929B41','#363D21'))]
    pale=mat('basal pith','#D5BB8B',.56,0,123,.00017)
    roots=mat('straw skin','#B7854C',.43,0,91,.00029)
    clusters=[(.8,.29,.125),(.625,.64,.075),(.422,.46,.071),(.975,1.39,.13),
              (.945,2.23,.17),(.837,3.41,.119),(.434,3.77,.22)]
    for i in range(FIBRES):
        x,y=scatter(r,clusters,.048)
        a=r.uniform(0,tau); L=r.uniform(.018,.066); bend=r.uniform(-.8,.8)
        line=[(x+L*t*cos(a+bend*t),y+L*t*sin(a+bend*t),F+.00044+.00155*(.5+.5*sin(t*8))) for t in [j/8-.5 for j in range(9)]]
        rad=r.uniform(.00083,.00163)
        p.pipe(r.choice((pale,roots,r.choice(leaves))),line,[rad*(1-.81*(j/8)**2) for j in range(9)],5)
    for i in range(LEAVES):
        x,y=scatter(r,clusters,.059)
        a=r.uniform(0,tau); l=r.uniform(.028,.077); w=l*r.uniform(.095,.25)
        m=r.choice(leaves); stripe=r.choice(leaves)
        v=[]
        for j in range(11):
            t=j/10
            for k in (-1,0,1):
                u=(t-.5)*l; b=w*((sin(t*pi)**.67+.14)*k*r.uniform(.54,1.14)+.49*cos(5*t))
                z=F+.0005+.0005*cos(9*t)+.002*(1-abs(k))+.003*t**4+r.uniform(0,.001)
                v.append((x+u*cos(a)-b*sin(a),y+u*sin(a)+b*cos(a),z))
        closed_leaf(p,m,v,3,.00057)
        p.pipe(stripe,v[1::3],.00064,5)
    p.finish()
    for i,(x,y,w,h,*_) in enumerate(DRAINS):
        peel(x+w/2-.012,y+h/2-.008,.61-.88*i,i,roots if i else leaves[1],pale)

def peel(x,y,a,i,m,rib):
    """Two anchored strips, each with independent camber and twist keys.
    Width, curl and response differ. Contacts are fixed at the wet end.
    """
    p=Parts('caught onion peel '+str(i))
    v=[]
    length=(.087,.067)[i]
    for j in range(33):
        t=j/32; u=length*t
        width=(.0054+.0048*sin(pi*t))*(1-.814*t**5)
        for k in range(-4,5):
            s=k/4
            z=-.00027+.00174*min(1,t*11)+(.019-.004*i)*t**3+.0083*sin(7*t+.33*i)*t+.0031*s*s+.002*t*s
            v.append((u,width*s+.014*sin(t*4),z))
    closed_leaf(p,m,v,9,.00031)
    p.pipe(rib,v[4::9],[.00078*(1-.76*j/32) for j in range(33)],6)
    for lane in (1,7):
        p.pipe(m,v[lane::9],.00027,5)
    ob=p.finish()
    ob.location=(x,y,F)
    ob.rotation_euler.z=a
    ob.shape_key_add(name=P+'wetted')
    ob.data.shape_keys.name=P+'peel curl'
    bend=ob.shape_key_add(name=P+'catch wind')
    twist=ob.shape_key_add(name=P+'tip ripple')
    for j,(u,v,z) in enumerate(p.v):
        t=min(1,max(0,u/length))
        s=v-.014*sin(t*4)
        theta=t*t*(.34-.044*i)
        # Increase curvature gradually. Draw the tip back as it lifts.
        bend.data[j].co=(u-length*.065*t**3-.105*t*z,v+.005*t**3,z+.233*u*t*.95+s*sin(theta))
        twist.data[j].co=(u-.0021*t**7,v-.011*t**4,z+t**4*(.004-s*.29+.0026*cos(9*t)))
    for f,b in [(1,.06),(18,.12),(24,.021),(32,.37),(45,.152),(51,.81),(56,.31),
                (63,.095),(89,.141),(97,.92),(105,.216),(115,.43),(120,.077)]:
        frame=f if f in (1,120) else f+i*3
        bend.value=b
        bend.keyframe_insert(data_path='value',frame=frame)
        twist.value=min(1,b*.55+.171*(1+sin(f*1.37+i)))
        twist.keyframe_insert(data_path='value',frame=min(120,frame+(0 if f==1 else 2)))
    ob.data.shape_keys.animation_data.action.name=P+'drain draught'

def closed_leaf(p,m,v,columns,thick):
    offset=len(v)
    verts=v+[(x,y,z-thick) for x,y,z in v]
    faces=[]
    for j in range(columns,len(v)):
        if j%columns:
            face=(j-columns-1,j-1,j,j-columns)
            faces.append(face)
            faces.append(tuple(k+offset for k in reversed(face)))
    ends=list(range(columns-1,-1,-1))+list(range(columns,offset,columns))
    ends+=list(range(offset-columns+1,offset))+list(range(offset-1-columns,columns-1,-columns))
    for j,k in enumerate(ends):
        b=ends[j-1]
        faces.append((b,b+offset,k+offset,k))
    p.add(m,verts,faces,True)

def cut_ends():
    """Small torn ends from trimming the green onions. Some hollow, one
    split lengthwise next to a clump of root hairs."""
    r=rng(61)
    white=mat('crushed scallion','#C2C290',.521,0,92,.00017,coat=.32)
    stem=mat('flat green','#60692D',.443,0,136,.00016,coat=.12)
    yellow=mat('pith thread','#9BA455',.52,0,92,.00013)
    dark=mat('leaf shadows','#475422',.42,0,16,.00052,coat=.26)
    p=Parts('trimmings')
    centres=[(.82,.321,.74,.027),(.785,.308,-.67,.0096),
             (.894,1.119,1.832,.033),(.836,1.123,-.491,.016),
             (.493,3.803,2.78,.057),(.537,3.78,2.31,.012),
             (-.283,3.563,1.37,.027)]
    for i,(x,y,a,l) in enumerate(centres):
        u=Vector((cos(a),sin(a),0));v=Vector((-sin(a),cos(a),0));n=Vector((0,0,1))
        rad=r.uniform(.0051,.0082);h=rad*r.uniform(.59,.92)
        mid=Vector((x,y,F+h-.00019))
        m=white if i==4 else r.choice((dark,stem,yellow))
        rings=[]
        for j in range(15):
            ang=tau*j/14;d=v*(rad*cos(ang))+n*(h*sin(ang))
            line=[]
            for k in range(6):
                t=k/5
                line.append(mid+u*(l*(t-.5)+.0016*cos(ang)+r.uniform(-.00072,.00072))
                        +d*(1+.1*t*cos(3*ang))+.002*t*t*v)
            rings.append(line)
            if j and (i!=6 or j<10):
                for k in range(1,6):
                    p.quad(m if j%4 else yellow,tuple(rings[-2][k-1]),tuple(line[k-1]),tuple(line[k]),tuple(rings[-2][k]))
        for k in (0,5):
            p.pipe(white if m==white else yellow,[row[k] for row in rings[:10 if i==6 else 15]],.00057,5)
        if i not in (4,6):continue
        for j in range(9):
            a=r.uniform(-.66,.66)
            d=(u*cos(a)+v*sin(a))*r.uniform(.017,.043)
            path=[]
            for k in range(8):
                t=k/7
                pos=mid-u*l*.49-d*t+v*.003*sin(4*t+j)
                pos.z=F+.00049+(h-.00036)*(1-t)**3+.0011*(.5+.5*sin(t*7+j))
                path.append(pos)
            p.pipe(white if j%3 else yellow,path,[.00087-.00061*k/7 for k in range(8)],5)
    p.finish()

def sweeper():
    # A split cane tie, broken reeds and short threads caught in the wet.
    r=rng(612)
    reed=mat('split reed','#9E7142',.61,0,72,.00023,wear='#635038')
    rush=mat('straw ends','#C59960',.52,0,183,.00018,var=.68)
    thread=mat('twine','#98836E',.75,0,99,.00018,wear='#625849')
    p=Parts('snapped cane')
    for j in range(BRISTLES):
        a=r.uniform(-.81,.51)
        x,y=r.choice([(-.263,4.014),(.637,3.966),(.972,.217)])
        x+=r.uniform(-.068,.032)
        y+=r.uniform(-.028,.035)
        length=r.uniform(.036,.106)
        line=[]
        for k in range(10):
            t=k/9
            b=a+t*.219
            line.append((x-length*t*cos(b),y-length*t*sin(b),F+.00072+.0012*sin(t*6+j)**2))
        if min(pt[0] for pt in line)<A0+.003:
            line=[(u+.115,v,w) for u,v,w in line]
        p.pipe(r.choice((reed,rush)),line,r.uniform(.00068,.00157),5)
    # Dropped loop with an unravelled end.
    centre=(.819,3.38)
    line=[]
    for i in range(59):
        t=i/58
        b=t*8.88+.369
        line.append((centre[0]+.067*cos(b)+.073*t,centre[1]+.035*sin(b)+t*.037,F+.00163+.00126*(1+cos(12*t))+.005*t**8))
    for j in range(2):
        p.pipe(thread if j else reed,[(u+.00083*cos(k*1.87+j*pi),v,w+.00083*sin(k*1.87+j*pi)) for k,(u,v,w) in enumerate(line)],.00117,6)
        for k in range(4):
            u,v,w=line[-1]; off=r.uniform(-.012,.012)
            p.pipe(thread,[(u,v,w),(u-.013,v+off*.43,w*.48+F*.52),(u-.027,v+off,F+.00033)],.00048,5)
    p.finish()

def matches():
    r=rng(92)
    p=Parts('spent matches')
    wood=mat('match pine','#BB975D',.65,0,126,.0003,var=.7)
    char=mat('spent match','#383330',.81,0,136,.00012,wear='#5C574E')
    end=mat('match clay','#713426',.64,0,166,.00014,wear='#312725')
    for i,(x,y,a) in enumerate([(-.28,.682,.543),(-.301,.695,-.724),(-.226,.267,.74)]):
        u=Vector((cos(a),sin(a),0));v=Vector((-sin(a),cos(a),0))
        n=Vector((0,0,1))
        tip=Vector((x,y,F+.00099))
        black=r.uniform(.021,.034)
        p.rod(wood,tip,tip+u*black,.00164,4)
        pts=[tip+u*(black+t*(.046-black))+v*.0018*t*t+n*.00154*t*t for t in [j/5 for j in range(6)]]
        p.pipe(char,pts,.00152,5)
        p.pipe(char if i<2 else end,[pts[-1]+u*(j-.5)*.0015 for j in range(4)],[.0017,.0025,.0022,.0012],8)
        for j in range(4):
            p.rod(char,pts[-1]+n*.001+u*.0013,pts[-1]+u*.0016+j*.00037*v,.00061,5)
    p.finish()

def coin():
    m=mat('copper','#B37549',.378,.54,181,.00009,wear='#426450',var=.72)
    rim=mat('copper rim','#D8995C',.32,.64,224,.000064,wear='#755438')
    c=(.862,.721,F+.00045)
    S._turn(P+'lost change',[(0,-.0007),(.011,-.0007),(.01152,-.00042),(.01152,.00065,1),
        (.0112,.00102,1),(.0103,.001),(.00998,.00066),(0,.00066)],[m,rim],c,N=36,col=COL)
    p=Parts('milled relief')
    for i in range(26):
        a=i*tau/26
        p.rod(rim,(c[0]+.0083*cos(a),c[1]+.0083*sin(a),c[2]+.00069),
                 (c[0]+.0096*cos(a+.07),c[1]+.0096*sin(a+.07),c[2]+.00069),.00031,5)
    for a,b in [((-.004,0),(0,.005)),((0,.005),(.001,-.004)),((-.003,-.004),(.004,-.004))]:
        p.rod(rim,(c[0]+a[0],c[1]+a[1],c[2]+.0007),(c[0]+b[0],c[1]+b[1],c[2]+.0007),.00074,7)
    p.finish()

def water_flecks():
    """Low irregular drops. The rim dives into the rough concrete, so a
    highlight rolls off the film before reaching the contact line."""
    r=rng(43)
    p=Parts('splashed slurry')
    slurry=mat('damp slurry','#655844',.193,0,53,.00012,wear='#534D43',var=.59,coat=.54)
    clear=mat('rinse beads','#B4A997',.126,0,37,.000016,coat=.52)
    for m,w in [(slurry,.24),(clear,.87)]:
        bs=m.node_tree.nodes['Principled BSDF']
        bs.inputs['IOR'].default_value=1.333
        bs.inputs['Transmission Weight'].default_value=w
        bs.inputs['Coat IOR'].default_value=1.333
        bs.inputs['Coat Roughness'].default_value=.074
    places=[(-.26,YR,.081),(-.18,.421,.073),(.039,.565,.058),(.375,.443,.095),
            (.746,.58,.091),(.49,3.859,.23),(.205,3.392,.16),(-.168,1.629,.24)]
    for i in range(SPLASH+SPECK):
        big=i<SPLASH
        x,y=scatter(r,places,.058 if big else .01)
        size=r.uniform(.013,.041) if big else r.uniform(.0019,.0078)
        angle=r.uniform(0,tau)
        n=36 if big else 12
        squash=r.uniform(.36,.89) if big else r.uniform(.59,1)
        ht=r.uniform(.00048,.00091)*(1.13 if big else 1.72)
        v=[(x,y,F+ht)]
        faces=[]
        for j in range(n):
            t=tau*j/n
            rad=size*(.84+.081*sin(t*3+angle)+.071*cos(t*7)+r.uniform(-.099,.107)) if big else size*r.uniform(.91,1.064)
            a=rad*cos(t); b=squash*rad*sin(t)
            u,w=a*cos(angle)-b*sin(angle),b*cos(angle)+a*sin(angle)
            profile=[(.69,.989),(.897,.96),(.968,.751),(1,-.12)] if big else [(.39,.95),(.72,.74),(.93,.381),(1,-.08)]
            for scale,h in profile:
                v.append((x+u*scale,y+w*scale,F+h*ht))
            k=1+4*j; s=1+4*((j+1)%n)
            faces.append((0,k,s))
            faces.extend((k+l-1,k+l,s+l,s+l-1) for l in range(1,4))
        p.add(slurry if big else clear,v,faces,True)
    p.finish()

def paper_corner():
    """Waterlogged scrap of the coarse wrapping used under the vegetables.
    Folded twice, with a deckled edge and a dirtier contact face."""
    r=rng(647)
    p=Parts('torn market wrapping')
    straw=mat('oiled rag paper','#825935',.65,0,87,.00027,(.39,1,1),wear='#59402B',var=.71)
    old=mat('paper water stain','#574029',.54,0,68,.00032,wear='#4F3F31',var=.74)
    edge=mat('kraft fibres','#A78051',.84,0,109,.00012)
    v=[]
    x,y=.765,2.916
    a=-.419
    for i in range(21):
        t=i/20
        radius=.021+.005*cos(t*9)+.007*sin(t*6.51)
        if i>14: radius*=1-.69*(i-14)/6
        for k in range(11):
            u=.107*(t-.5)
            w=radius*(k/5-1)
            if k==10 or k==0:
                w+=r.uniform(-.003,.003)
            if i in (0,20):u+=r.uniform(-.003,.003)
            # The last third has crumpled up against the wet joint.
            z=.00033+.0051*abs(sin(5*t+2*w))**3+.0036*sin(4*t+k*.63)**4
            z+=.025*max(0,(t-.64)/.36)**2+.0061*abs((k-6)/6)**6*t
            z*=min(1,abs(t-.272)*7+.024)
            u-=.018*max(0,(t-.72)/.28)**2
            v.append((x+u*cos(a)-w*sin(a),y+w*cos(a)+u*sin(a),F+z))
    closed_leaf(p,straw,v,11,.00049)
    if old not in p.mats: p.mats.append(old)
    for i in range(75):
        if r.random()<.783: p.indices[2*i]=1
    for k in range(0,21,2):
        b=Vector(v[k*11])
        d=Vector((r.uniform(-.004,.002),r.uniform(-.005,-.001),r.uniform(.0001,.0011)))
        p.rod(edge,b,b+d,.00036,5)
    p.finish()




def seepage():
    """Water from the leaky valve drops the last 5 cm to a shallow skim.
    Rings dim by sinking below the concrete. No external dependencies."""
    clear=mat('valve water','#B8CED1',.069,coat=.23)
    bs=clear.node_tree.nodes['Principled BSDF']
    bs.inputs['IOR'].default_value=1.333
    bs.inputs['Transmission Weight'].default_value=.79
    bs.inputs['Coat IOR'].default_value=1.333
    skin=mat('puddle crest','#4F4841',.102,coat=.57)
    bs=skin.node_tree.nodes['Principled BSDF']
    bs.inputs['IOR'].default_value=1.333
    bs.inputs['Coat IOR'].default_value=1.333
    bs.inputs['Coat Roughness'].default_value=.073
    x,y=LEAK
    z=.1734
    d=S._turn(P+'slow release',[(0,-.0034),(.0018,-.003),(.00277,-.00187),(.0032,-.00021),
              (.00289,.00129),(.00203,.00263),(.00095,.00353),(0,.00391)],[clear],(x,y,z),col=COL,N=12)
    def pose(ob,frame,level,radius,height):
        ob.location=(x,y,level)
        ob.scale=(radius,radius,height)
        ob.keyframe_insert(data_path='location',frame=frame,index=2)
        ob.keyframe_insert(data_path='scale',frame=frame)
    releases=(11,55,105)
    prev=-21
    for key in releases:
        for t,r,h in [(prev,.118,.139),(prev+6,.48,.32),(key-7,.872,.684),(key-1,1.,1.12),(key,.92,1.375)]:
            pose(d,t,z-.00346*h,r,h)
        for t in [.51,1.,1.56,2.,2.21]:
            pose(d,key+t,z-.00476-4.905*(t/24)**2,.93,1.31-.148*t)
        pose(d,key+2.41,F+.0001,1.87,.642)
        pose(d,key+2.72,F-.001,.075,.043)
        pose(d,key+3,F-.002,.002,.002)
        pose(d,key+3.19,z,.002,.002)
        prev=key+3.32
    d.animation_data.action.name=P+'valve gravity'
    for fc in d.animation_data.action.fcurves:
        for pt in fc.keyframe_points:
            pt.interpolation='LINEAR'
    for i in range(2):
        def ripple(r,z,a,j):
            return r*(1+.013*sin(7*a)+.022*cos(3*a)),z*(1+.126*cos(6*a))
        profile=[(1.12,-.00011),(1.078,.000093),(1.015,.00069),(.972,.00077),(.93,.000568),(.864,-.00011)]
        ring=S._turn(P+'water crest '+str(i),profile,[skin],(x,y,F),col=COL,N=43,warp=ripple)
        ring.rotation_euler.z=1.31*i
        for k in releases:
            hit=k+2.26+i*1.81
            for t,r,h in [(-.14,.001,.001),(0,.006,.61),(1,.018,1.36),(3,.037,.87),
                          (5,.051,.49),(8,.061,.157),(10,.068,.023),(11,.069,.003)]:
                pose(ring,hit+t,F-.00005,r,h*(1-i*.34))
        ring.animation_data.action.name=P+'spreading contact '+str(i)


def cap():
    """One enamel crown cap from a condiment bottle. Crooked, 21 pleats
    and a cork liner, the skirt flared out by the bottle opener."""
    lacquer=mat('crown lacquer','#8D3621',.317,.346,111,.00007,wear='#D3AE60',coat=.226)
    tin=mat('crown worn lip','#CEB880',.301,.627,123,.00009,wear='#965737')
    cork=mat('crown cork','#A88A5D',.693,0,263,.00021,wear='#6D4935')
    def warp(r,z,t,j):
        crush=max(0,cos(t+.44))**22
        rr=r+max(0,min(1,(r-.012)*520))*(.00078*cos(21*t)+.0027*crush)*min(1,z*179)
        return rr,z*(1-.52*crush)+.00024*sin(t*4)*min(1,z*170)
    profile=[(0,0),(.0124,0),(.01308,.00018),(.01349,.00063),(.01386,.002),
             (.0152,.00588,1),(.0152,.00611,1),(.01491,.00608,1),
             (.01336,.00192,1),(.01298,.00172,2),(.01264,.00202,2),(.0101,.00206,2),
             (.0097,.00183,2),(0,.00183)]
    S._turn(P+'discarded bottle cap',profile,[lacquer,tin,cork],(.949,.327,F-.00008),col=COL,N=84,warp=warp)

def peppertip():
    """A wrinkled broken dry chilli with a collar, exposed pith, seeds."""
    p=Parts('fallen pepper')
    red=mat('red pod','#B7371E',.45,0,91,.00017,(.64,3,4),wear='#742017',coat=.27,var=.51)
    ochre=mat('dried inner membrane','#D88E49',.654,0,138,.00016)
    stem=mat('papery calyx','#88804C',.587,0,87,.00019,wear='#55412B')
    gold=mat('chilli seed','#DCC18A',.523,0,183,.00012)
    r=rng(897)
    x,y=.356,.294
    def centre(t):return (x+.062*t,y+.023*t+.0098*sin(3.64*t),F+.00726+.0044*t**3)
    v=[]; faces=[]; n=15
    for j in range(17):
        t=j/16
        a,b,z=centre(t)
        for k in range(n):
            q=tau*k/n
            rad=.0073*(.66+.334*sin(.7+t*4.04)+.11*cos(4*q+7*t)+.125*sin(7*q-t*6)+r.uniform(-.063,.071))
            v.append((a+r.uniform(-.0013,.0013),b+rad*cos(q),z+rad*sin(q)))
            if j:
                u=j*n+k; w=j*n+(k+1)%n
                faces.append((u-n,w-n,w,u))
    p.add(red,v,faces,True)
    p.pipe(ochre,v[-n:]+[v[-n]],.00054,5)
    a,b,z=centre(0)
    p.pipe(stem,[(a-.021,b-.008,z+.005),(a-.016,b-.004,z+.009),(a-.004,b-.002,z+.002),(a,b,z),(a+.002,b+.001,z)],
           [.0013,.0016,.0027,.005,.0065],7)
    for j in range(6):
        t=j*tau/6
        p.rod(stem,(a,b+.003*cos(t),z+.003*sin(t)),(a+.005,b+.0073*cos(t)+.004,z+.0073*sin(t)),.00144,5)
    for j in range(11):
        a=r.gauss(.411,.037); b=r.gauss(.314,.024)
        size=r.uniform(.0014,.00283)
        p.pipe(gold,[(a,b,F-.0001),(a,b,F+.00054),(a,b,F+.00073)],[size*.81,size,size*.613],7)
    p.finish()


def stems_in_trap():
    """Catchments with matted husks and long split leaf blades pointing
    back up the channels. Broken blades change width and twist as they bend."""
    p=Parts('leaves at drain mouths')
    r=rng(273)
    bronze=mat('husk bronze','#AE6932',.477,0,117,.000113,coat=.26)
    reed=mat('yellow cane','#C8A361',.462,0,112,.00014,wear='#77502B',coat=.19)
    green=mat('wet tops','#66912D',.39,0,63,.000218,coat=.38)
    wilt=mat('wilted tips','#667137',.451,0,82,.000147,coat=.29)
    light=mat('pale midribs','#ABAC65',.437,0,141,.000154,coat=.32)
    for ix,(x,y,w,h,*_) in enumerate(DRAINS):
        sx=1 if ix else -1
        sy=1 if ix else -1
        for j in range(7):
            u=x+sx*(w*.465+r.uniform(-.017,.021))
            v=y+sy*(h*.381+r.uniform(-.016,.027))
            a=r.uniform(-.47,.719)
            length=r.uniform(.039,.114)
            width=r.uniform(.0036,.01)
            peak=r.uniform(.0011,.0067)
            bend=r.uniform(-.02,.019)
            m=r.choice((bronze,wilt,reed)) if j%3 else green
            verts=[]
            for k in range(12):
                t=k/11
                z=F+.000714+.00127*t+peak*sin(t*pi)+.00076*sin(8*t+j)
                for lane in [-1,0,1]:
                    cross=lane*width*(.38+.75*sin(pi*t))*(1-.638*t)*r.uniform(.62,1.246)
                    d=cross+bend*sin(5*t)
                    verts.append((u+sx*(length*cos(a)*t-d*sin(a)),v+sy*(length*t*sin(a)+cos(a)*d),
                                  z+abs(cross)*.246+lane*.00117*sin(7*t+j)))
            closed_leaf(p,m,verts,3,.00046)
            if j%2==0:p.pipe(light if j==0 else reed,verts[1::3],.00061,4)
        for j in range(6):
            u=x+sx*(w*.39+r.uniform(-.02,.031))
            v=y+sy*(h*.39+r.uniform(-.027,.018))
            a=r.uniform(.26,1.79)
            l=r.uniform(.039,.101)
            curve=[(u+sx*l*t*cos(a+.127*t),v+sy*l*t*sin(a+.127*t),
                    F+.0011+.0021*sin(pi*t)+.00292*t**3) for t in [k/5 for k in range(6)]]
            p.pipe(r.choice([reed,light,wilt]),curve,r.uniform(.00076,.00158),5)
    p.finish()

def paper_breath():
    """A torn strip of fibrous wrapping caught along the dry left edge
    of the rear aisle. The stained foot sticks. The rest bends around
    a moving crease as a draught comes through the reed curtain."""
    p=Parts('market wrapping strip')
    r=rng(921)
    dry=mat('rag fibre','#C2B79C',.719,0,45,.00032,(.5,1,1),wear='#978165',var=.52)
    wet=mat('dipped rag fibre','#806147',.424,0,38,.00029,(.46,1,1),wear='#594938')
    line=mat('faded print','#446663',.72,0,127,.00016,wear='#8F7C58')
    pale=mat('torn edge','#D9C9A1',.745,0,177,.00013)
    v=[]
    L=.152
    # The bottom layer of the fold makes contact. No unsupported flying prop.
    for j in range(23):
        t=j/22
        for k in range(13):
            s=(k-6)/6
            u=L*t
            # Spread the torn diagonals over several rows of fibres.
            u-=.029*(1-s)*.5*max(0,(j-12)/10)
            u+=.011*(s+.51)**2*max(0,(8-j)/8)
            if j==22:u-=r.uniform(-.0037,.0034)
            if j==0:u+=r.uniform(-.0016,.002)
            w=s*(.03+.006*cos(4*t))+.0039*sin(4*t)+r.uniform(-.00068,.00068)
            if abs(s)==1:w+=r.uniform(-.0033,.0031)
            z=.00031+.0024*sin(9*t+1.63*s)**4+.0046*sin(2*t+3.67*s)**6
            z+=.023*max(0,t-.49)**1.6+.009*sin(t*5.42)**2+.008*max(0,s+.319)**3*t**4
            z+=.0068*max(0,-s)**2*(.84-.82*t)
            z*=.027+.945*min(1.,abs(t-.213)*5.42)
            v.append((u,w,z))
    closed_leaf(p,dry,v,13,.00043)
    p.mats.extend((wet,line,pale))
    for j in range(22):
        for k in range(12):
            idx=2*(12*j+k)
            if j<5+r.uniform(-1,2):
                p.indices[idx]=1
                p.indices[idx+1]=1
            elif k==9 or j in (15,17) and 1<k<10:
                if r.random()<.931:p.indices[idx]=2
            elif k==11 and r.random()<.39: p.indices[idx]=3
    for j in range(0,13,2):
        u,w,z=v[22*13+j]
        p.rod(pale,(u,w,z),(u+r.uniform(.002,.009),w+r.uniform(-.002,.002),z+.00048),.00069,5)
    ob=p.finish()
    ob.location=(-.334,3.751,F)
    ob.rotation_euler.z=-.081
    ob.shape_key_add(name=P+'crease')
    ob.data.shape_keys.name=P+'rag strip'
    lift=ob.shape_key_add(name=P+'wrap lifts')
    flutter=ob.shape_key_add(name=P+'wrap edge')
    for j,(u,w,z) in enumerate(p.v):
        # Bend the free half in an arc, rotating the crimp around its root.
        s=max(0,u-.051)
        t=s/(L-.051)
        angle=1.271*t
        radius=(L-.051)/1.271
        lift.data[j].co=(u-s+radius*sin(angle)-z*sin(angle),
                         w-.009*t*t,radius*(1-cos(angle))+z*cos(angle)+.264*w*t*t)
        flutter.data[j].co=(u-.004*t*t,w+.007*t*t,z+.019*t**3-.441*w*t*t)
    for f,b,e in [(1,.051,.243),(17,.214,.527),(26,.042,.116),(41,.119,.195),
                  (48,.034,.17),(55,.564,.173),(59,.961,.354),(63,.547,.396),
                  (66,.67,.675),(73,.356,.298),(82,.048,.127),(94,.156,.316),
                  (99,.624,.481),(102,.314,.737),(113,.042,.218),(120,.146,.247)]:
        lift.value=b
        lift.keyframe_insert(data_path='value',frame=f)
        flutter.value=e
        flutter.keyframe_insert(data_path='value',frame=f)
    ob.data.shape_keys.animation_data.action.name=P+'wrapping in door draught'

def loose_scales():
    """Shallot skins. Parallel capillaries, pleats, split points. Brittle
    released edges catch the same two gusts that lift the paper."""
    r=rng(690)
    pink=mat('shallot skin','#B76B50',.424,0,62,.00018,(.31,2.,2.),wear='#824C3E',coat=.22)
    straw=mat('yellow parchment','#CE9752',.431,0,73,.00013,(.28,2.,2.),wear='#996338',coat=.273)
    pearl=mat('inner skin','#D0B592',.419,0,109,.00014,(.26,2.,2.),wear='#AE8461',coat=.295)
    vein=mat('skin rib','#DAAD72',.527,0,121,.00014)
    specs=[(.783,.208,-2.693,.091,.019,straw),(.774,.183,.267,.054,.011,pearl),
           (.091,.694,2.678,.074,.018,pink),
           (.968,3.759,-2.429,.131,.031,pink),(.897,3.656,2.083,.071,.019,straw),
           (.367,3.959,-.453,.076,.022,pearl)]
    for i,(x,y,ang,L,width,m) in enumerate(specs):
        p=Parts('brittle shallot scale '+str(i))
        v=[];phase=r.uniform(0,tau)
        for j in range(17):
            t=j/16
            d=width*(.255+.77*sin(pi*t)**.66)
            for lane in range(9):
                s=(lane-4)/4
                w=d*s*(1+r.uniform(-.06,.05))+.181*width*sin(7*t)
                u=t*L+.073*L*(1-s*s)*sin(6*t)
                if j==16:u-=r.uniform(-.002,.035*L)
                if lane in (0,8):w+=r.uniform(-.002,.002)
                # The lowest crease is held in a wet patch.
                z=(.91*d*s*s+.071*d*(1+cos(13*s+2*t))+
                   width*.84*t**3+.51*width*sin(3.4*t+phase)**2)*min(1,abs(t-.1875)*4)
                z+=.00113*(1-cos(t*11.4+s*6.2))+.00016
                v.append((u,w,z))
        closed_leaf(p,m,v,9,.00031)
        for lane in (2,5):
            p.pipe(vein if lane==5 else pearl,v[lane::18],.00044,4)
        ob=p.finish()
        ob.location=(x,y,F)
        ob.rotation_euler.z=ang
        if i not in (0,2,3):continue
        ob.shape_key_add(name=P+'base skin')
        ob.data.shape_keys.name=P+'shallot skin'
        key=ob.shape_key_add(name=P+'flutter')
        for j,(u,w,z) in enumerate(p.v):
            t=min(1,max(0,(u/L-.23)/.77))
            theta=(.978 if i==0 else .734)*t
            key.data[j].co=(u-.113*L*t**3-z*sin(theta),
                           w+.136*L*t**2,z*cos(theta)+.352*L*t*t+w*.32*t**3)
        for f,b in [(1,.09),(7,.18),(14,.821),(19,.403),(24,.14),(41,.28),(46,.117),
                    (51,.962),(56,.52),(60,.815),(66,.297),(73,.041),(86,.135),
                    (96,.86),(102,.36),(106,.611),(112,.118),(120,.062)]:
            key.value=b
            key.keyframe_insert(data_path='value',frame=f+(i if 1<f<120 else 0))
        ob.data.shape_keys.animation_data.action.name=P+'loose skin '+str(i)


def passage_scars(a):
    """Worn contact patches in the foreground of the threshold. Old legs
    gouged the screed when the sink and bench were shifted apart."""
    r=rng(464)
    for x,y,rad,theta in [(-.644,4.341,.138,4.12),(.516,4.433,.144,2.05),
                           (1.189,.346,.156,3.046)]:
        a.spot(x,y,rad,rad*.97,.011,(.259,.42,None),.53,.46,.35)
        for i in range(4):
            start=theta+1.51*i
            arc=r.uniform(.374,1.634)
            line=[(x+rad*cos(start+arc*j/19),y+rad*sin(start+arc*j/19)) for j in range(20)]
            a.stroke(line,r.uniform(.012,.029),(.719,.633,.599),r.uniform(.313,.561),.33,.319)
            a.stroke(line,[.0059*(1+.46*sin(k*.23+i*3)) for k in range(19)],
                     (.151,.353,.385),r.uniform(.41,.76)*(.59 if x>1 else 1),.76,.471)
            for j in range(9):
                c,d=r.choice(line)
                size=r.uniform(.002,.017)
                a.spot(c+r.gauss(0,.021),d+r.gauss(0,.026),size,size*.72,j,
                       (r.choice([.109,.243,.689,.808]),.379,.413),.806,.466,.261)
    for x,y,ang in [(-.803,4.731,.118),(.578,4.951,-1.32),(1.18,3.951,-1.756),
                    (1.104,.688,.992),(-.861,4.264,-.883),(.871,4.491,2.646)]:
        for j in range(7):
            q=ang+r.uniform(-.038,.061)
            o=r.uniform(-.021,.022)
            length=r.uniform(.112,.426)
            line=[(x+cos(q)*u*length+o*sin(q),y+sin(q)*u*length-o*cos(q)) for u in (0,.79,1)]
            a.stroke(line,r.uniform(.0019,.0058),r.choice([(.128,.321,.138),(.763,.471,.607)]),
                     r.uniform(.39,.74),.57,.52)
    # A loaded heel turned in coal dust, leaving short staggered
    # streaks beside the broader track in the opening wide.
    rr=rng(389)
    for j in range(14):
        start=rr.uniform(.51,.75)
        length=rr.uniform(.37,1.241)
        rad=.19+rr.uniform(-.028,.023)
        line=[(.118+rad*cos(start+length*k/14),.911+rad*sin(start+length*k/14)) for k in range(15)]
        a.stroke(line,rr.uniform(.0014,.0042),(.12,.315,.36),rr.uniform(.27,.62),.87,.581)
    for j in range(49):
        c=rr.gauss(.237,.077)
        d=rr.gauss(1.076,.031)
        size=rr.uniform(.0014,.0082)
        a.spot(c,d,size*1.67,size,-.716,(rr.choice([.082,.236,.655]),.537,.306),.73,.52,.42)
    # A darker silty edge below the back step, dry arches in the dirt.
    path=broken_line(r,[(-.96,5.216),(-.602,5.203),(.335,5.221),(.567,5.209)],.038)
    a.stroke(path,.128,(.196,.551,None),.49,1.1,.227)
    a.stroke(path,.039,(.119,.417,.281),.712,.61,.21)
    for j in range(120):
        x=r.uniform(-.74,.48)
        y=r.gauss(5.121,.078)
        size=r.uniform(.0019,.014)
        a.spot(x,y,size*1.37,size,r.uniform(-1,1),
               (r.choice([.738,.047,.145,.466]),.41,.239),.855,.578,.271)
    # A damp rag has left a darker mark on a rectangle of cement.
    a.spot(.886,4.069,.136,.071,-.173,(.164,.258,.418),.874,.26,.219,4)
    for j in range(23):
        x=r.gauss(.804,.064); y=r.gauss(4.05,.072)
        size=r.uniform(.002,.014)
        a.spot(x,y,size,size*.97,0,(.145,.184,None),.842,.46,.31)

def rear_wash(a,t):
    if t>0:return
    # A bare strip of the west return shows between the rack and larder
    # behind the ladle. Mineral bleed, old lime and a broken tide edge.
    r=rng(447)
    for x,z,w,h in [(4.121,1.067,.169,.084),(4.589,1.267,.077,.174),
                    (4.356,1.572,.139,.058)]:
        a.spot(x,z,w*1.53,h*1.66,.26,(.269,.513,.397),.47,.61,.283)
        a.spot(x,z,w,h,.274,(.649,.106,.516),.68,.267,.283,3)
        for j in range(26):
            u=r.gauss(x,w*.64);v=r.gauss(z,h*.84)
            size=r.uniform(.002,.023)
            a.spot(u,v,size,size*.87,.117,(.157,.493,.111),.847,.251,.268)
            if j%7==0:
                a.stroke([(u,v),(u+.001,v-r.uniform(.061,.138))],.00457,(.266,.561,.372),.563,.77,.367)
    for j in range(7):
        y=r.uniform(3.962,4.71)
        z=r.gauss(1.101,.016)
        a.spot(y,z,r.uniform(.043,.142),r.uniform(.001,.009),.032,
               (.129,.573,.268),r.uniform(.432,.841),.57,.239)

def wiping_cloth():
    """A small wet scrap of old striped towelling by the foot of the
    bench. Pinched warp, rumpled ridges and a fraying selvedge."""
    p=Parts('sink wiping cloth')
    warp=mat('oatmeal cotton','#9D8E70',.786,0,135,.00024,wear='#615749',var=.531)
    wet=mat('sodden fold','#655749',.61,0,137,.00026,wear='#423933',var=.394)
    blue=mat('washed indigo','#40565B',.712,0,187,.00029,wear='#313739',var=.48)
    hem=mat('old selvedge','#B7A67E',.83,0,143,.00023,wear='#76664E',var=.387)
    for m in (warp,wet,blue,hem):
        bs=m.node_tree.nodes['Principled BSDF']
        bs.inputs['Sheen Weight'].default_value=.214
        bs.inputs['Sheen Roughness'].default_value=.18
    r=rng(844)
    v=[]
    rows,cols=35,25
    for j in range(rows):
        t=j/(rows-1)
        for k in range(cols):
            s=k/(cols-1)
            billow=.5+.5*cos(6.14*t-1.4)
            # Two loose ridges across the narrow end. One folds back on
            # itself and runs into a lower, skewed bunch of fabric.
            q=sin(10.3*t+3.78*s-.76*cos(7*s))
            q2=sin(12*s-4.9*t+.31*sin(13*t))
            peak=math.exp(-((t-.647-.146*s)/.127)**2)
            fold=.014*q*q+.008*q2*q2+.014*max(0,q)**2
            tuck=math.exp(-((s-.455+.136*t)/.156)**2)
            x=.197*(t-.5)+.0074*q+.007*s-.009*peak-.004*tuck
            y=.119*(s-.5)*(.88+.185*cos(9*t))+.0058*q2+.004*q
            z=(.68*fold+.017*peak+.014*tuck+billow*.0041)*(.34+.66*sin(pi*t))
            z*=min(1,abs(t-.121)*11+.21*abs(s-.4),abs(s-.827)*9+.81*t)
            # Heavy damp cloth collapses at the hem.
            z*=min(1,.156+3.7*s+.139*sin(11*t))
            z+=.0024*abs(sin(t*13+s*11))+.00155*abs(s*2-1)**7
            if k in (0,cols-1): y+=r.uniform(-.0017,.0017)
            v.append((x,y,z+.00061))
    # Seat several ridges in the damp patch, without a straight cut.
    v=[(x,y,max(.00054,z-.0021)) for x,y,z in v]
    closed_leaf(p,warp,v,cols,.00133)
    p.mats.extend([wet,blue,hem])
    for j in range(rows-1):
        for k in range(cols-1):
            ix=2*(j*(cols-1)+k)
            slot=0
            if v[j*cols+k][2]<.008*r.uniform(.68,1.29): slot=1
            if k in (2,4,5,20) or j in (3,5,6,31): slot=2
            if j in (0,33) or k in (0,23):slot=1 if slot==1 else 3
            p.indices[ix]=p.indices[ix+1]=slot
    for j in (0,rows-1):
        p.pipe(hem,v[j*cols:j*cols+cols],.00111,6)
        sign=1 if j else -1
        for k in range(0,cols):
            x,y,z=v[j*cols+k]
            l=r.uniform(.003,.013)
            delta=r.uniform(-.004,.005)
            line=[(x+sign*l*t,y+delta*t-.0017*sin(5*t),max(.00049,z-l*t*.68)) for t in (0,.38,.68,1)]
            p.pipe(hem if k%4 else blue,line,[.00094,.00083,.00063,.00034],4)
    ob=p.finish()
    ob.location=(.876,4.067,F)
    ob.rotation_euler.z=.239

def chaff():
    """Splintered tips around the two old joints, a little cooked rice
    caught in the gutter and black coal flakes just under the stand."""
    r=rng(409)
    p=Parts('soggy sweepings')
    mats=[mat('grain '+str(i),c,.541,0,152,.000162,var=.48) for i,c in enumerate((
          '#CEAF78','#E0D0AA','#A79065','#524331','#60482D','#3A3027','#81431E'))]
    for i in range(24):
        x,y=scatter(r,[(-.314,4.107,.063),(.774,4.159,.042),(.524,.349,.037),
                       (.323,.289,.055),(-.148,.481,.081)],.029)
        length=r.uniform(.004,.009)
        t=r.uniform(0,tau)
        u=length*cos(t);v=length*sin(t)
        p.pipe(r.choice(mats[:3]),[(x+u*s,y+v*s,F+.00131+.00029*cos(s*5)) for s in (-.5,-.26,.17,.471)],
               [.00062,.00171,.00168,.00089],5)
    for i in range(13):
        x,y=scatter(r,[(-.313,4.082,.081),(.72,4.125,.042),(.973,.151,.06)],.052)
        t=r.uniform(-.53,.94)
        L=r.uniform(.021,.074)
        p.pipe(r.choice(mats[2:5]),[(x+L*s*cos(t+s*.227),y+L*s*sin(t+s*.227),
              F+.00126+.0028*(s+.5)**2) for s in (-.5,-.25,0,.25,.5)],r.uniform(.00086,.0021),4)
    for i in range(29):
        x,y=scatter(r,[(-.291,.42,.14),(-.308,.277,.051),(-.273,.791,.071),
                (-.328,4.039,.06),(.913,3.631,.065)],.036)
        flint(p,r,r.choice(mats[3:]),x,y,r.uniform(.0029,.0094))
    p.finish()


# Assembly

def build():
    """Build the shell and wear in the survey frame, leaving cameras and light untouched."""
    global COL
    COL=bpy.data.collections.new('ROOM')
    bpy.context.scene.collection.children.link(COL)
    stone=cement()
    kerbs(stone)
    floor(stone)
    drains()
    walls()
    roof()
    crumbs()
    greens()
    coin()
    water_flecks()
    grit()
    matches()
    cut_ends()
    sweeper()
    paper_corner()
    cap()
    peppertip()
    seepage()
    stems_in_trap()
    paper_breath()
    loose_scales()
    wiping_cloth()
    chaff()
