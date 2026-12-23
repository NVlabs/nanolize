"""Site 39A | LC39 mound and the two drainage landscapes

Metres in the permanent Cape and Ground frames. No cache or scene settings.
L01/03 and L17 for plan and colour. L27/28 for the scale of the berm and
the east gas arcade. Small details and the eroded shore are reconstructions.
"""
from math import cos, sin, radians, tau, pi, sqrt, atan2, exp
from random import Random

import bpy
from mathutils import Vector
import numpy as np
import shared as s
import base as b

# The 19 principal equipment and terrain entries already live in s.hardstand() and s.cape().
# Layouts in metres along the transect of shared._barrier, NOT screen space.
SEED_MARSH, SEED_WIND, SEED_FILL = 691607, 506031, 390054
SEED_ROADS, SEED_MOUND, SEED_CABIN = 8391, 390112, 503911
CHANNELS = ((1,-6),(-1,27),(1,27),(-1,-6))
GRILLES = ((37.,-27.4),(-41.,44.3),(38.,13.9))
JOINTS = ((1,-35.45),(1,-15.45),(-1,4.55),(1,34.55),(-1,59.55))
BURNS = ((-1,-51.,5.4),(1,-53.1,2.75),(-1,-4.,5.3),(1,1.,7.5),
         (1,76.,6.25),(-1,78.9,3.25))
ROOF_PATCHES = ((0,-4.3,2.6,1.),(2,8.2,1.7,.64),(4,-.86,3.62,.91))
REPAIRS = (((-101.,-219.),(-220.,-219.),.09,.19),
           ((-220.,-219.),(-296.,-351.),.73,.77),
           ((-112.,-166.),(-86.,-78.),.08,.14))
# Heights at sea, on grade and on top of the mound.
S, G, Z = b.SEA, b.GRADE, b.APRON_Z
TX, SY, NY = b.TRENCH[0]*.5, *b.MOUTHS
AX = b.HARDSTAND[0]/2
V = Vector

# The existing grass runs from d=-145 to +90. The 56 mm mount
# sees across to d=-42..239. Keep breaks between the lower clumps.
SCALLOPS = ((7.,3.4,1.4),(24.,1.8,1.8),(65.,4.,1.8),(88.,2.6,5.1),
            (147.,10.,4.2),(173.,2.1,3.7),(198.,5.5,3.9))
OUTFALLS = ((24.,.37),(88.,.56),(173.,.36),(198.,.42))
ISLANDS = ((12.,11.,3.7,.73),(54.,7.4,2.3,.52),(187.,9.3,4.1,.68))
GRASS = ((63.,22.,.8),(132.,26.,.53),(198.,13.,.62))
SCRUB = ((-6.,9.,.91),(37.,8.3,1.46),(54.,3.4,.81),(85.,7.4,.78),
         (128.,8.7,.92),(165.,13.5,.81),(195.,9.,1.29))
BANK_SPLITS = 10

N_RUSH, N_FAN, N_MANGROVE = 4, 4, 5
RUSH_SHOOTS, FAN_HEADS, SHRUB_SPRAYS = 37, 8, 13

# Swales, caliche and mower stripes on the SSW quarter in the S3 port.
# The perimeter octagon and the service drives remain those in shared.
SEED_SILT, SEED_SCRUB, SEED_FAR = 425701, 57390, 11593
N_MANGAL, N_LOW = 209, 6
N_TURF_CLUMPS = 261
SHOULDERS = (
    ((-220.,-219.),(-100.,-219.),7.,.139),
    ((-100.,-219.),(-74.,-119.),7.,.149),
    ((-112.,-166.),(-86.,-78.),7.,.166),
    ((-112.,-166.),(-220.,-166.),7.,.149),
    ((-220.,-219.),(-296.,-351.),6.5,.104),
    ((-220.,-166.),(-220.,-219.),7.,.158),
    ((-189.2996,-457.),(-457.,-189.2996),9.,.139),
    ((-34.,-457.),(-189.2996,-457.),9.,.139))

SEED_ARCADE, SEED_GLASS = 396012, 3735
METRIC_SITES = (-15.,57.,120.,165.,233.,293.)
SPARE_BAYS = 7

SEED_RIPRAP, SEED_DUNES = 7571, 390672
ROCK_COUNT, DUNE_PATCHES = 7, 168
GUARD_RODS = (-.53,-.18,.167,.511)
OVERFLOW_GUARD, SANDED_IN, IRON_OXIDE = 198.,173.,88.
SEED_BOUNDARY = 94757
FENCE_GRASS = ((-161.,5.,.73),(-142.,10.,.65),(-124.,4.,.89),(-103.,3.,.5),(-93.,10.,.78))
JACKETS = ((5.34,1.44),(15.62,2.11))
SHOES = (4,9,12,20,29,35,39)
SEED_VERGE, SEED_RUSH = 39593, 134157
N_VOLUNTEER, N_FRINGE = 66,76
SW_CUTS, SEED_ESTUARY = 4, 75257
# Tapered tongues of dredged sand on the western tidal flats.
FLATS = ((-379.,-927.,17.,7.,.85),(-392.,-894.,23.,8.6,.81),
         (-426.,-804.,8.2,31.,.54),(-461.,-744.,19.,13.,.52),
         (-283.,-581.,6.,24.,.47),(-306.,-542.,11.,14.,.54))
MSS_TIER_COUNT, MSS_LANDINGS = 7,13
MSS_LEVELS=tuple(51.4+i*9.6 for i in range(MSS_TIER_COUNT))
SHELTERED=((83.,8.3,.62),(126.,10.3,.84))


def finish(k, title, light, dark, scale=.44, grain=4., relief=.007, rough=.79):
    return s._ground_finish(k, title, light, dark, scale, grain, relief, rough)


def part(name):
    return bpy.data.objects['Cape.'+name]


def cap_material(name):
    return bpy.data.materials['Cape.'+name]


def solid(f, pos, dims, mat):
    x,y,z=pos
    w,d,h=dims
    f.member((x-w*.5,y,z), (x+w*.5,y,z), d,mat,h)


def channels(k):
    """Finish the four exposed trays that already end at x=21 in shared.
    Over the existing three runs, discontinuous shields leave the feeds visible."""
    f=s._Steel(k,b.GROUND)
    tin=k.mat('Duct zinc','9C9C97',.52,.54)
    cap=finish(k,'Cover plates','ACAFA4','6D7678')
    black=k.mat('Water traps','353431',.26,.68)
    for i,(side,y) in enumerate(CHANNELS):
        for offset in (-.524,.524):
            f.member((21.1*side,y+offset,Z+.325),(49.*side,y+offset,Z+.325),.067,tin,.49)
        for j in range(18):
            x=side*(21.75+j*1.54)
            solid(f,(x-.7*side,y,Z+.52),(.085,1.19,.09),tin)
            if (j+2*i)%7 not in (1,2,3):
                solid(f,(x,y,Z+.574),(1.42,1.16,.047),cap)
        # Junction box at the cable descent into the embankment.
        solid(f,(side*48.78,y,Z+.61),(1.36,1.7,1.14),tin)
        solid(f,(side*48.78,y,Z+1.211),(1.44,1.81,.09),black)
    for x,y in GRILLES:
        solid(f,(x,y,Z+.006),(1.04,3.5,.031),black)
        for dx in (-.54,.54,-.08):
            solid(f,(x+dx,y,Z+.029),(.053,3.55,.076),tin)
        for j in range(25):
            solid(f,(x,y-1.70+j*.142,Z+.03),(1.09,.042,.032),tin)
    for side,y in JOINTS:
        f.member((side*23.55,y,Z+.010),(side*AX,y,Z+.010),.072,black,.014)
    f.flush('Cable and drainage')


def trench(k):
    """Char at six lengths of upper brickwork. Inside the lining envelope.
    The ridge, spare, running gear and the 2 x 17 heads stay in place."""
    f=s._Steel(k,b.GROUND)
    rng=Random(SEED_MOUND)
    brick=finish(k,'Spalled fireclay','584033','1C1917',1.5,17.,.013,.9)
    clinker=finish(k,'Fused lip','342C26','131414',3,19.,.008,.53)
    for side,y,length in BURNS:
        n=round(length/.485)
        for j in range(n):
            w=length/n
            depth=rng.uniform(.1,.202)
            solid(f,(side*(TX+.105),y+(j+.5)*w,Z+.004),
                  (depth,w-.019,rng.uniform(.011,.057)),rng.choice([clinker,brick,clinker]))
    # Retaining clips, one on either side of each wheel path.
    for x in (-6.72,6.72):
        for y in (SY+1,SY+3,-b.WEDGE[1]*.5-1, b.WEDGE[1]*.5+1,NY-8,NY-3):
            solid(f,(x,y,G+.031),(.56,.19,.058),clinker)
    f.flush('Lining')


def patches(k):
    f=s._Steel(k,b.CAPE)
    rng=Random(SEED_ROADS)
    tar=finish(k,'Resurfaced','68665F','393931',.61,4,.005)
    tyre=finish(k,'Rubber and shade','76664E','494537',.82,6.,.018)
    for i,(a,c,u,v) in enumerate(REPAIRS):
        p,q=V((*a,G+(.151,.106,.172)[i])), V((*c,G+(.151,.106,.172)[i]))
        f.member(p.lerp(q,u),p.lerp(q,v),[4.5,5.94,3.2][i],tar,.014)
    # Gradually fading parallel compressions in loose approach stone.
    f.flush('Seal coats')
    f=s._Steel(k,b.GROUND)
    for side in (1,-1):
        for x0 in (12.14,16.84):
            y0=rng.uniform(-287.,-254.)
            w0=rng.uniform(.28,.41)
            drift=0.
            for j in range(27):
                a=y0+j*6.
                c=a+6
                drift=.71*drift+rng.uniform(-.17,.17)
                def wheel(y,dx):
                    return (side*x0+dx,y,Z+.039+(y-SY)*.05)
                if rng.random()>.12:
                    f.member(wheel(a,drift),wheel(c,drift*.85),w0*rng.uniform(.48,1.24),tyre,.012)
    f.flush('Dry tracks')


def buildings(k):
    """The crane in S4 is the only high key yellow. Dirty whites on the
    temporary buildings, air handlers, downpipes, short parapet returns."""
    f=s._Steel(k,b.CAPE)
    rng=Random(SEED_CABIN)
    wall=finish(k,'Painted panels','C7C0AD','95968B',.34,3,.012)
    coping=finish(k,'Salt bleached tin','B7B5A2','79766B',.42,3,.008,.55)
    failed=finish(k,'Tar felt','645849','403931')
    zinc=k.mat('Galvanised steel','858782',.51,.52)
    dark=k.mat('Cabin vents','464A48',.22,.68)
    for o in b.CAPE.children:
        if o.name.startswith('Cape.Cabin'):
            o.data.materials[0]=wall
        if o.name.startswith('Cape.Roof'):
            o.data.materials[0]=coping
    for i,(x,y,h) in enumerate(b.CABINS):
        z=h+2.105
        solid(f,(x,y,G+.225),(8.18,23.19,.26),dark)
        for off in (-4.,4.):
            solid(f,(x+off,y,z-.127),(.19,23.6,.24),zinc)
            for j in (-10.7,9.49):
                f.member((x+off*1.025,y+j,G+.11),(x+off*1.025,y+j,z),.16,zinc,sides=6)
            for j in range(11):
                solid(f,(x+off*1.008,y-11.3+2.24*j,z-2.045),(.056,.041,3.87),coping)
        # One service group per roof, tying the original paired banks together.
        p=x+rng.uniform(-1.9,1.98)
        q=y+(-1 if i%2 else 8.1)
        w=rng.uniform(1.,1.8)
        solid(f,(p,q,z+.31),(w,2.46,.65),zinc)
        solid(f,(p,q,z+.70),(w+.26,2.68,.18),coping)
        for u in (0,.13,.26):
            solid(f,(p+w*.505,q,z+.18+u),(.045,1.94,.065),dark)
        for j in range((i%3)+1):
            a=x+2.52+.49*j
            f.member((a,q+.88,z),(a,q+.88,z+rng.uniform(.43,1.41)),.24,zinc,sides=8)
        f.member((x-2.68,y-8.,z+.145),(x-2.68,y+6.,z+.145),.41,failed,.26)
    sunworn=finish(k,'Hot sheet','D0C8AC','958B76',.39,3,.012,.77)
    for i,off,w,frac in ROOF_PATCHES:
        x,y,h=b.CABINS[i]
        solid(f,(x+3.99*(1.-frac),y+off,h+2.13),(7.98*frac,w,.047),sunworn if i else zinc)
    x,y,z=b.PARKED_SERVICE
    dark=k.mat('Galvanized toe','829599',.07,.81)
    zinc=k.mat('Service grey','879699',.13,.7)
    for d in (-1,1):
        for level in MSS_LEVELS:
            h=G+level
            solid(f,(x+11.8*d,y,h),(3.8,24.4,.94),dark)
            solid(f,(x,y+12.7*d,h),(22.,2.75,.94),dark)
        solid(f,(x+16.1*d,y+15.7,G+60.),(3.8,2.7,119.),zinc)
        solid(f,(x+17*d,y,G+121.6),(1.48,35.,1.8),zinc)
        solid(f,(x,y+17*d,G+121.6),(34.,1.48,1.8),zinc)
    solid(f,(x-3.,y+2.,G+117.8),(13.9,16.,4.),zinc)
    f.flush('Plant rooms')


def coast(r,d,z):
    return (.815*r+.58*d,-.58*r+.815*d,z)


def cross(x,y):
    return ((.815*x-.58*y)/1.000625,(.58*x+.815*y)/1.000625)


class Shader:
    """Minimal socket wiring, all coordinates in real metres."""
    def __init__(self,m):
        self.t=m.node_tree
        self.p=self.t.nodes.get('Principled BSDF')
        self.lk=self.t.links.new
        self.n=self.t.nodes
    def node(self,kind,x,y,label):
        n=self.n.new('ShaderNode'+kind)
        n.label=label
        n.location=(x,y)
        return n
    def wire(self,src,n,slot):
        if hasattr(src,'node'):
            self.lk(src,n.inputs[slot])
        else:
            n.inputs[slot].default_value=src
    def op(self,x,y,act,a,c,name=''):
        n=self.node('Math',x,y,name)
        n.operation=act
        self.wire(a,n,0)
        self.wire(c,n,1)
        return n.outputs[0]
    def vec(self,x,y,act,a,c,name=''):
        n=self.node('VectorMath',x,y,name)
        n.operation=act
        self.wire(a,n,0)
        self.wire(c,n,3 if act=='SCALE' else 1)
        return n.outputs[0]
    def mix(self,x,y,fac,a,c,name='',blend='MIX'):
        n=self.node('MixRGB',x,y,name)
        n.blend_type=blend
        for i,v in enumerate((fac,a,c)):
            self.wire(s._rgba(v) if isinstance(v,str) else v,n,i)
        return n.outputs[0]
    def remap(self,x,y,val,a,c,d,e,name=''):
        n=self.node('MapRange',x,y,name)
        self.wire(val,n,0)
        for i,u in enumerate((a,c,d,e),1):
            n.inputs[i].default_value=u
        return n.outputs[0]
    def noise(self,x,y,source,scale,depth,rough=.66,label=''):
        n=self.node('TexNoise',x,y,label)
        self.wire(source,n,0)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=depth
        n.inputs['Roughness'].default_value=rough
        return n
    def here(self,x,y):
        return self.node('NewGeometry',x,y,'').outputs['Position']
    def ramp(self,x,y,socket,cols,name=''):
        n=self.node('ValToRGB',x,y,name)
        self.lk(socket,n.inputs[0])
        r=n.color_ramp
        r.elements.remove(r.elements[1])
        for i,(p,c) in enumerate(cols):
            e=r.elements.new(p) if i else r.elements[0]
            e.position=p
            e.color=s._rgba(c)
        return n.outputs[0]
    def to(self,output,name):
        self.lk(output,self.p.inputs[name])


def bank_paint(k):
    m=k.mat('Dredge spoil','ADA182',rough=.78)
    n=Shader(m)
    p=n.here(-1910,470)
    sep=n.node('SeparateXYZ',-1730,750,'Local elevation')
    n.lk(p,sep.inputs[0])
    h=n.op(-1520,730,'SUBTRACT',sep.outputs[2],S)
    stain=n.noise(-1690,370,p,.43,5.,.68,'Tidal flats').outputs[0]
    shell=n.noise(-1690,-130,p,5.,3.,.68,'Shell fragments').outputs[0]
    w=n.remap(-1440,355,stain,.25,.75,-.16,.16)
    tide=n.op(-1230,630,'ADD',h,w)
    tideline=n.remap(-1050,660,tide,0.,1.27,0.,1.)
    patina=n.ramp(-840,630,tideline,[(.01,'2A2922'),(.163,'2D281F'),(.23,'50402D'),
                     (.33,'837153'),(.61,'B3A380'),(1.,'DBC9A7')],'Tannin line')
    mottled=n.ramp(-955,210,stain,[(.31,'4B4532'),(.47,'9C9178'),(.56,'D7CCBC'),
                   (.67,'FEFDF9')],'Pale blow outs')
    wash=n.mix(-540,425,.87,patina,mottled,'','MULTIPLY')
    brightness=n.remap(-1090,-160,shell,.23,.69,.3,1.13)
    n.to(n.mix(-289,302,.71,wash,brightness,'','MULTIPLY'),'Base Color')
    n.p.inputs['Specular IOR Level'].default_value=.22
    n.to(n.remap(-544,-33,tide,.08,.62,.56,.88),'Roughness')
    bump=n.node('Bump',-315,-160,'Shell ridges')
    bump.inputs['Distance'].default_value=.059
    bump.inputs['Strength'].default_value=.72
    n.lk(shell,bump.inputs['Height'])
    n.to(bump.outputs[0],'Normal')
    return m


def estuary(bm):
    """The western lagoon is a 100-pixel sliver in the port. Keep the
    featureless centre. Only break the edges of the 13 m grid at tide level."""
    import bmesh
    from mathutils.noise import noise
    def bounds(x,y):
        return ((-961.<y<-709. and -552.<x<-345.) or
                (-651.<y<-466. and -398.<x<-223. and x+y < -765.))
    edges=set()
    for f in bm.faces:
        x,y,z=f.calc_center_median()
        if bounds(x,y) and -.97 < z-S < .58:
            edges.update(f.edges)
    bmesh.ops.subdivide_edges(bm,edges=sorted(edges,key=lambda e:e.index),
                              cuts=SW_CUTS,use_grid_fill=True)
    for v in bm.verts:
        x,y,z=v.co
        if not bounds(x,y) or not -1.24<z-S<.69: continue
        strength=max(0.,min(1.,(z-S+1.24)/.48,(.69+S-z)/.54))
        a=noise((x*.086,y*.046,51.47),noise_basis='PERLIN_NEW')
        c=noise((x*.18,y*.28,13.73),noise_basis='PERLIN_NEW')
        h=a*.44+c*.226+.061
        for u,w,dx,dy,rise in FLATS:
            h+=rise*exp(-((x-u+c*3.1+.22*(y-w))/dx)**2-((y-w+2.*a)/dy)**2)
        v.co.z+=strength*max(-.12,h)


def shape_bank(k):
    """Cut only the 13 m cells adjoining the western edge of the tidal pool.
    Shared land stays continuous. Query the resulting triangles for root contacts."""
    import bmesh
    from mathutils.bvhtree import BVHTree
    from mathutils.noise import noise
    me=part('Merritt').data
    me.materials.append(bank_paint(k))
    bm=bmesh.new()
    bm.from_mesh(me)
    start=len(bm.faces)
    estuary(bm)
    bm.edges.index_update()
    edges=set()
    for face in bm.faces:
        x,y,_=face.calc_center_median()
        if 340<x<690 and -390<y<-75:
            r,d=cross(x,y)
            if 533<r<591 and -55<d<264:
                edges.update(face.edges)
    bmesh.ops.subdivide_edges(bm,edges=sorted(edges,key=lambda e:e.index),cuts=BANK_SPLITS,use_grid_fill=True)
    for v in bm.verts:
        x,y,h=v.co
        if not (340<x<690 and -390<y<-75):
            continue
        r,d=cross(x,y)
        if not (538<r<589 and -52<d<263):
            continue
        # Short discontinuous scarps. No change under the perimeter road.
        fall=min(1.,(r-538)/9,(589-r)/5,(d+52)/10,(263-d)/12)
        a,c,e=(noise((x*.252+4.,y*.252,z),noise_basis="PERLIN_NEW") for z in (3.64,15.792,37.24))
        shelf=.15+e*.43
        profile=h-S
        for u,w,depth in SCALLOPS:
            shelf-=.145*depth*exp(-((d-u+a*.71)/w)**2)*exp(-((r-557.)/7.)**2)
        # Keep the roots of the shared sea oats below the bank.
        if d<92:
            shelf=max(shelf,-.15)
        v.co.z+=fall*(shelf+.071*noise((x*1.9,y*1.9,SEED_FILL*.1),noise_basis="PERLIN_NEW"))
        # Slightly more earth at the points with overhanging vegetation.
        if 0.<profile<1.5:
            v.co.z+=fall*c*.14
    for face in bm.faces:
        x,y,_=face.calc_center_median()
        if 345<x<685 and -390<y<-75:
            r,d=cross(x,y)
            if 531<r<598 and -56<d<267:
                face.material_index=len(me.materials)-1
                face.smooth=True
    bm.normal_update()
    added=len(bm.faces)-start
    tree=BVHTree.FromBMesh(bm)
    bm.to_mesh(me)
    me.update()
    bm.free()
    print('SITE | additional faces in Cape.Merritt:',added)
    b.CAPE['SITE_bank_polygons']=added
    def ground(x,y):
        p=tree.ray_cast((x,y,0.),(0.,0.,-1.))[0]
        return p.z if p is not None else S-2.
    def waterline(d):
        a,c=538.,583.
        for i in range(12):
            r=.5*(a+c)
            if ground(*coast(r,d,0.)[:2])>S:
                a=r
            else:
                c=r
        return (a+c)/2
    return ground,waterline


def culverts(k,waterline):
    """Four short culvert collars. Wet invert, dark flanks and exposed ends."""
    f=s._Steel(k,b.CAPE)
    moss=finish(k,'Algae','565337','24281B',.88,6,.024,.61)
    sill=finish(k,'Precast','B9A886','776959',1.2,14,.01)
    black=k.mat('Bore','1C1C19',rough=.86)
    brown=finish(k,'Scale','74593F','463024',3.,10,.012,.63)
    guard=finish(k,'Galvanized guard','A19277','715339',5.,9,.006,.57)
    sand=finish(k,'Silt','72604E','3E3A25',2.,8.,.021,.68)
    for d,a in OUTFALLS:
        r=waterline(d)
        def p(u,v,w):
            return coast(r+u*a,d+v*a,S+a*w)
        f.member(p(-5.,0,-.22),p(3.,0,-.22),4.47*a,moss,.21)
        head=1.78 if d==SANDED_IN else (2.44 if d==OVERFLOW_GUARD else 2.23)
        f.member(p(-4.,0,head*.5-.03),p(-.1,0,head*.5-.03),4.47*a,sill,head*a)
        for side in (-1,1):
            f.member(p(-1,side*1.75,.22),p(2.4,side*2.28,.22),.46*a,brown,1.21*a)
        # Short annular lip with an actual reveal.
        for j in range(14):
            t=j*tau/14
            u=t+tau/14
            def q(ang,depth,radius):
                return p(depth,radius*cos(ang),.86+radius*sin(ang))
            s._ground_face(f,brown if j>6 else sill,q(t,.8,1),q(u,.8,1),q(u,.8,.76),q(t,.8,.76))
            s._ground_face(f,moss,q(t,-.1,1),q(u,-.1,1),q(u,.8,1),q(t,.8,1))
            s._ground_face(f,black,q(t,-.1,.76),q(t,.8,.76),q(u,.8,.76),q(u,-.1,.76))
        f.member(p(-.18,0,.86),p(-.03,0,.86),a*1.68,black,sides=14)
        if d==OVERFLOW_GUARD:
            # A coarse hinged grating. One bar has bowed in at the foot.
            for t in GUARD_RODS:
                h=sqrt(.8**2-t**2)
                f.member(p(.777,t-.059*(t<-.4),.86-h),p(.777,t,.86+h),.075*a,guard,sides=6)
            f.member(p(.819,-.91,1.09),p(.819,.91,1.09),.105*a,brown)
            for t in (-.863,.863):
                f.member(p(.785,t,1.09),p(.938,t,1.09),.16*a,guard,sides=7)
            f.member(p(-.42,-2.32,2.42),p(-.42,2.26,2.42),.76*a,sill,.19*a)
        elif d==SANDED_IN:
            # A little sill of sand, piled higher against the south cheek.
            prev=None
            for t,h,run in ((-1.7,.33,1.06),(-1.37,.91,1.91),(-.57,.78,2.25),
                            (-.12,.49,1.7),(.38,.37,1.95),(.7,.11,1.38),(1.77,.33,1.06)):
                seg=(p(-.12,t,h+.17),p(.94,t,h),p(run,t,h*.38),p(run+.68,t,-.17))
                if prev:
                    for j in range(3):
                        s._ground_face(f,sand,prev[j],prev[j+1],seg[j+1],seg[j])
                prev=seg
        elif d==IRON_OXIDE:
            for t,w,h in ((-1.39,.18,1.31),(-1.3,.14,.98),(-.98,.23,.89),(.87,.29,1.27),
                          (1.11,.24,.98),(1.29,.08,1.44),(1.53,.29,.78)):
                s._ground_face(f,brown,p(-.086,t-w,-.06),p(-.086,t+.87*w,-.06),
                               p(-.086,t+w*.58,h*.61),p(-.086,t-w*.12,h))
    f.flush('Tidal returns')


def water():
    """Preserve both animated short waves. Add slowly varying fetch, a broad
    cross swell and a skin of narrow cat's paws driven by the shared Drift."""
    n=Shader(b.CAPE['cape_water'])
    original=next(nd for nd in n.n if nd.type=='VECT_MATH' and nd.operation=='NORMALIZE')
    src=original.inputs[0].links[0].from_socket
    drift=n.n['Drift'].outputs[0]
    p=n.vec(-1290,-1050,'MULTIPLY',drift,(.033,.097,.028),'Wind shadows')
    scalar=n.noise(-1015,-1040,p,1.,3.,.61).outputs[0]
    strength=n.remap(-715,-1050,scalar,.27,.72,.51,1.35,'Rough and sheltered')
    q=n.vec(-1250,-670,'MULTIPLY',drift,(.105,.53,1.),'Crossing wind')
    broad=n.noise(-1000,-665,q,1.,2.4,.52,'Swell').outputs[1]
    center=n.vec(-750,-661,'SUBTRACT',broad,(.5,.5,.5))
    swell=n.vec(-517,-665,'MULTIPLY',center,(.128,.24,0.))
    mix=n.vec(-237,-505,'ADD',src,swell,'Two scales of chop')
    axes=n.node('CombineXYZ',-437,-911,'Vary slope only')
    n.lk(strength,axes.inputs[0])
    n.lk(strength,axes.inputs[1])
    axes.inputs[2].default_value=1.
    variable=n.vec(-69,-580,'MULTIPLY',mix,axes.outputs[0])
    n.lk(variable,original.inputs[0])
    rough=n.remap(111,-746,scalar,.28,.67,.052,.139,'Sheltered lanes')
    n.to(rough,'Roughness')
    n.p.inputs['Metallic'].default_value=.08
    n.p.inputs['Base Color'].default_value=s._rgba('14384A')

# New leaves nearest the lens are 0.05-0.15 m across (1-3 px at 4K).
# Stamps carry their own forks, fronds and dead tips. One mesh per variant.


class Plant:
    def __init__(self):
        self.points,self.faces,self.slots=[],[],[]
    def leaf(self,i,*pts):
        a=len(self.points)
        self.points.extend(pts)
        self.faces.append(tuple(range(a,len(self.points))))
        self.slots.append(i)
    def taper(self,a,b,w,i):
        axis=(b-a).normalized()
        x=axis.orthogonal().normalized()*w
        y=axis.cross(x)
        for v1,v2 in ((x,y),(y,-x),(-x,-y),(-y,x)):
            self.leaf(i,a+v1,a+v2,b+.62*v2,b+.62*v1)
    def prototype(self,k,label,mats):
        o=k.mesh(label,self.points,self.faces,mats[0],b.CAPE)
        for m in mats[1:]:
            o.data.materials.append(m)
        o.data.polygons.foreach_set('material_index',self.slots)
        # Source only, referenced by Object Info inside the instance modifier.
        o.hide_render=True
        o.hide_set(True)
        return o


def radial(t,r,h):
    return V((r*cos(t),r*sin(t),h))


def grasses(rng):
    tuft=Plant()
    U=rng.uniform
    spread=U(.23,.47)
    for j in range(RUSH_SHOOTS):
        t=U(0,tau)
        h=U(.57,1.27)
        foot=radial(t,U(.01,.19),-.19)
        mid=foot+radial(t,U(.07,.34)*spread,h*.67)
        top=mid+radial(t,U(.08,1.05)*spread,U(.07,.48)*h)
        w=radial(t+1.57,U(.012,.037),0.)
        c=rng.choice([0,0,1,1,1,2,3])
        tuft.leaf(c,foot-w,foot+w,mid+.66*w,mid-.66*w)
        tuft.leaf(c if j%7 else 3,mid-.66*w,mid+.66*w,top)
        if j%9==2:
            tuft.leaf(4,top-.63*w,top+.77*w,top+radial(t,.04,.13))
    return tuft


def palmetto(rng):
    plant=Plant()
    U=rng.uniform
    for j in range(FAN_HEADS):
        t=(j+U(-.18,.18))*2.40
        base=radial(t,.04,-.12)
        h=U(.42,.78)
        shoulder=radial(t,U(.18,.61),h)
        plant.taper(base,shoulder,.026,0)
        L=U(.32,.58)
        slope=U(.45,1.42) if j!=0 else -.39
        # Forked palmate ribs; the outermost leaves curl back under.
        for q in range(-5,6):
            a=t+q*.177
            tip_h=(slope-.027*q*q)*L
            r=U(.79,1.13)*L
            joint=shoulder+radial(a,r*.54,tip_h*.65+.051)
            end=shoulder+radial(a,r,tip_h+U(-.084,.075))
            w=radial(a+pi/2,.074*L,0.)
            ridge=joint+V((0.,0.,.032))
            c=rng.choice([1,1,1,2,2,3]) if j else rng.choice([0,4])
            plant.leaf(c,shoulder,joint-w,ridge)
            plant.leaf(c,shoulder,ridge,joint+w)
            plant.leaf(c,joint-w,end,joint+w)
    return plant


def buttonwood(rng):
    plant=Plant()
    U=rng.uniform
    # Forks of wind-pruned woody scrub. Clusters made of overlapping
    # leaf sprays with a raised rib and turned edges.
    for j in range(SHRUB_SPRAYS):
        t=j*2.4+U(-.4,.4)
        r=U(.13,.77)
        tip=radial(t,r,U(.76,1.12)-.54*r)
        fork=.54*tip+radial(t+1.2,.11,.14)
        plant.taper(radial(t,.11,-.13),fork,.063,0)
        plant.taper(fork,tip,.028,0)
        for q in range(12):
            a=t+q*2.39996
            end=tip+radial(a,U(.13,.45),U(-.19,.24))
            center=tip.lerp(end,.55)
            span=radial(a+1.57,U(.048,.139),U(-.075,.075))
            c=rng.choice([0,1,1,1,2,2,2,3,4])
            plant.leaf(c,tip,center-span,center+V((0,0,.062)),center+span)
            plant.leaf(c,center-span,end,center+span,center+V((0,0,.062)))
    return plant


def scatter(k,name,plants,sources,amplitude):
    """Keep each root fixed. Apply the passage of a gust with its delay
    at that XY. The smallest stems bend through the largest arc."""
    obj=k.mesh(name,[p[:3] for p in plants],[],None,b.CAPE)
    a=obj.data.attributes.new('SITE_size','FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',np.array([p[3:] for p in plants],dtype=np.float32).ravel())
    group=bpy.data.node_groups.new('SITE_'+name,'GeometryNodeTree')
    group.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    group.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    def new(kind,x,y):
        n=group.nodes.new(kind)
        n.location=(x,y)
        return n
    L=group.links.new
    points=new('NodeGroupInput',410,195)
    dst=new('NodeGroupOutput',1040,220)
    inst=new('GeometryNodeInstanceOnPoints',807,250)
    L(points.outputs[0],inst.inputs['Points'])
    L(inst.outputs[0],dst.inputs[0])
    info=new('GeometryNodeInputNamedAttribute',460,-261)
    info.data_type='FLOAT_VECTOR'
    info.inputs[0].default_value='SITE_size'
    L(info.outputs[0],inst.inputs['Scale'])
    variants=new('GeometryNodeGeometryToInstance',443,-560)
    inst.inputs['Pick Instance'].default_value=True
    for i,prototype in enumerate(sources):
        data=new('GeometryNodeObjectInfo',105,-534-i*233)
        data.inputs['Object'].default_value=prototype
        data.transform_space='ORIGINAL'
        L(data.outputs['Geometry'],variants.inputs[0])
    L(variants.outputs[0],inst.inputs['Instance'])
    rand=new('FunctionNodeRandomValue',20,-166)
    rand.data_type='FLOAT'
    rand.inputs[3].default_value=tau
    rand.inputs['Seed'].default_value=SEED_WIND
    rot=new('ShaderNodeCombineXYZ',446,20)
    L(rand.outputs[1],rot.inputs[2])
    L(rot.outputs[0],inst.inputs['Rotation'])
    if amplitude==0.:
        obj.modifiers.new('SITE_Stones','NODES').node_group=group
        obj['SITE_stands']=len(plants)
        print('SITE |',name,len(plants),'instances')
        return obj
    # Rotation in world axes AFTER yaw. All tips bend close to north.
    after=new('GeometryNodeRotateInstances',1032,270)
    dst.location=(1260.,210.)
    after.inputs['Local Space'].default_value=False
    L(inst.outputs[0],after.inputs['Instances'])
    L(after.outputs[0],dst.inputs[0])
    loc=new('GeometryNodeInputPosition',-1120,509)
    L(loc.outputs[0],after.inputs['Pivot Point'])
    motion=new('ShaderNodeVectorMath',-815,552)
    motion.operation='ADD'
    L(loc.outputs[0],motion.inputs[0])
    for f in (0,b.N+1):
        t=b.time_at(f)
        motion.inputs[1].default_value=tuple(-v*t for v in b.WIND)
        motion.inputs[1].keyframe_insert('default_value',frame=f)
    action=group.animation_data.action
    action.name='SITE_'+name+' gust'
    for fc in action.fcurves:
        for pt in fc.keyframe_points:
            pt.interpolation='LINEAR'
    field=new('ShaderNodeTexNoise',-548,579)
    field.inputs['Scale'].default_value=.43
    field.inputs['Roughness'].default_value=.61
    field.inputs['Detail'].default_value=2.65
    L(motion.outputs[0],field.inputs[0])
    angle=new('ShaderNodeMapRange',-272,490)
    for j,v in enumerate((.26,.71,-.06*amplitude,-amplitude)):
        angle.inputs[1+j].default_value=v
    L(field.outputs[0],angle.inputs[0])
    tilt=new('ShaderNodeVectorMath',61,484)
    tilt.operation='SCALE'
    tilt.inputs[0].default_value=(.996195,.087156,0.)
    L(angle.outputs[0],tilt.inputs['Scale'])
    L(tilt.outputs[0],after.inputs['Rotation'])
    obj.modifiers.new('SITE_Wind','NODES').node_group=group
    obj['SITE_stands']=len(plants)
    print('SITE |',name,len(plants),'instances')
    return obj


def islands(k,rushes,rng,waterline):
    """Saltgrass on three low irregular shelly bars. The central channel
    under the launch column is kept free of islands."""
    U=rng.uniform
    soil=finish(k,'Mud flats','726248','392D21',1.16,3.7,.031,.52)
    for i,(d,w,r,h) in enumerate(ISLANDS):
        u=waterline(d)+(16.,29.,21.)[i]
        v=[coast(u,d,S+h*.54)]
        f=[]
        N=26
        for j in range(3):
            for l in range(N):
                t=l*tau/N
                a=(.33,.79,1.19)[j]*U(.84,1.15)
                v.append(coast(u+r*a*sin(t),d+w*a*cos(t),S+(.38,.11,-.64)[j]*h+U(-.1,.06)))
                p=1+j*N+l
                q=1+j*N+(l+1)%N
                f.append((0,q,p) if not j else (p-N,q-N,q,p))
        k.mesh('Wrack bar',v,f,soil,b.CAPE,True)
        for j in range(round(29*w)):
            a=U(-1.,1.)
            t=sqrt(1.-a*a)
            rushes.append((*coast(u+U(-.68,.68)*r*t,d+w*a,S-U(.003,.121)),.76,.77,
                           (.18+U(.47,1.32)*t)*h))


def mangals(ground,brush,rng):
    """The SSW port looks across shallow water to scrub on long wet ridges."""
    U=rng.uniform
    for j in range(223):
        y=rng.uniform(-1850.,-501.)
        x=y*U(.284,.765)
        if abs(x-((y+706.)*.56-43.))<78.:continue
        z=ground(x,y)
        if z<S+.1:continue
        size=U(.55,2.8)
        for i in range(rng.randint(7,29)):
            dx=x+rng.gauss(0.,7.1)
            dy=y+rng.gauss(0.,14.)
            t=ground(dx,dy)
            if t<S-.16:continue
            brush.append((dx,dy,t-.23,U(1.26,4.95),U(1.83,5.1),size*U(.45,1.19)))


def fence_grass(ground,reeds):
    """Thin, broken rag of higher grass beyond the mown security strip."""
    rng=Random(SEED_BOUNDARY)
    U=rng.uniform
    for y0,w,h in FENCE_GRASS:
        for i in range(round(4.3*w)):
            y=y0+U(-w,w)
            x=485.+U(-6.,4.)+.15*(y-y0)
            growth=h*U(.47,1.12)
            for j in range(rng.randint(3,10)):
                u,v=rng.gauss(x,.72),rng.gauss(y,1.56)
                z=ground(u,v)
                if z<S+.52: continue
                a=U(.67,1.31)
                reeds.append((u,v,z-.07,a,a*.75,a*growth))


def cordgrass(ground,reeds):
    rng=Random(SEED_ESTUARY)
    U=rng.uniform
    for u,w,dx,dy,rise in FLATS:
        for i in range(round(dx+dy)):
            x,y=rng.gauss(u,dx*.81),rng.gauss(w,dy*.93)
            h=U(.26,.91)
            for j in range(rng.randint(7,23)):
                a,c=rng.gauss(x,.85),rng.gauss(y,1.34)
                z=ground(a,c)
                if S-.16<z<S+.32:
                    reeds.append((a,c,z-.064,U(.85,1.6),U(.86,1.82),h*U(.58,1.2)))


def low_growth(reeds,fans,brush):
    """L27–28. Keep open patches of bleached sand on the windward bank.
    Shared scrub and the new crowns grow taller in two sheltered pockets."""
    def shelter(d):
        return sum(strength*np.exp(-((d-centre)/span)**2) for centre,span,strength in SHELTERED)
    def wind(d):
        w=np.clip(np.minimum((d-35.)/22.,(180.-d)/27.),0.,1.)
        return w*(1.-shelter(d))
    for pts in (reeds,fans,brush):
        arr=np.asarray(pts,dtype=np.float64)
        x,y,z=arr.T[:3]
        r,d=cross(x,y)
        if pts is reeds:
            arr[:,5]*=1.-.32*(x>300.)*np.clip(np.minimum((d-27.)/23.,(175.-d)/22.),0.,1.)
        else:
            arr[:,3:]*=(1.-.23*(x>300.)*wind(d))[:,None]
        pts[:]=arr.tolist()
    for obj in b.CAPE.children:
        if not obj.name.startswith('Cape.Hammocks'):continue
        me=obj.data
        arr=np.empty(len(me.vertices)*3,dtype=np.float32)
        me.vertices.foreach_get('co',arr)
        x,y,z=arr.reshape(-1,3).T
        r,d=cross(x,y)
        w=(x>300.)&(r>465.)&(r<590.)
        if not np.any(w):continue
        z[w]-=np.maximum(0.,z[w]-G+.31)*.25*wind(d[w])
        me.vertices.foreach_set('co',arr)
        me.update()


def windward(ground,waterline,reeds,fans,brush):
    """Break up the abrupt end of the planted shelf at the perimeter.
    Only a few taller, wind-torn plants rise above it. Keep the central
    reflection lane open. Low broken clusters on the west tidal pool."""
    rng=Random(391468)
    U=rng.uniform
    for d,exposure,reach,rise in ((-33.,10.,9.,1.32),(-17.,6.,9.,.81),
            (32.,12.,3.4,1.21),(78.,6.,3.8,.69),(142.,7.,3.3,.81),
            (167.,9.,5.8,1.04),(211.,11.,4.4,1.62),(228.,4.,7.,.96),(242.,12.,4.,1.32)):
        toe=waterline(d)
        for j in range(int(reach*4.6)):
            start=rng.gauss(d,.72*reach)
            r=toe-exposure+U(-1.7,3.4)
            for i in range(rng.randint(2,10)):
                t=start+rng.gauss(0.,1.36)
                x,y,_=coast(r+rng.gauss(0.,1.17),t,0.)
                z=ground(x,y)
                if z<S+.16 or min(abs(t-p[0]) for p in OUTFALLS)<1.65:continue
                area=U(.51,1.34)
                tuft=rng.choice((fans,brush,brush)) if j%4==0 else reeds
                tuft.append((x,y,z-.055,area,area*U(.84,1.46),U(.39,1.02)*rise))
    # Taller sabal heads among the lower salt grass, against distant steel.
    for d,h,w in ((-26.,1.74,1.3),(19.,1.62,1.82),(41.,1.89,1.1),
                  (112.,1.02,1.1),(161.,1.52,.78),(190.6,2.24,1.11),
                  (213.,2.02,1.1),(234.1,1.55,.89)):
        r=waterline(d)-U(8.,13.)
        for j in range(rng.randint(3,8)):
            x,y,_=coast(r+U(-1.,1.),d+rng.gauss(0.,w),0.)
            z=ground(x,y)
            if z<S+.23:continue
            scale=U(.61,1.15)
            fans.append((x,y,z-.12,1.33*scale,1.32*scale,h*scale))
    # Foreground of the western wetlands. Branching ridges of dark brush
    # follow the higher ground, leaving lower wet, open channels between.
    for j in range(43):
        x=U(-779.,-347.)
        y=U(-1560.,-842.)
        u=U(-.65,.36)
        spread=U(3.42,17.)
        for i in range(rng.randint(16,46)):
            offset=U(-44.,44.)
            a=x+offset
            c=y+offset*u+rng.gauss(0.,spread)
            if abs(a-((c+706.)*.56-43.))<61.:continue
            z=ground(a,c)
            if z<S+.05:continue
            v=U(1.7,4.74)
            brush.append((a,c,z-.27,v,v*U(.54,1.1),U(1.02,2.97)))


def wrack(k,ground,waterline):
    """A windrow of washed up palmetto ribs plus dark shell drifts on
    the water side of two outfalls. Set the ends against the real bank."""
    rng=Random(36367)
    U=rng.uniform
    f=s._Steel(k,b.CAPE)
    bark=finish(k,'Tidal debris','7C6747','383120',2.2,4.,.012,.83)
    old=finish(k,'Grey limb','A08F72','534730',1.8,3.,.01,.83)
    for d,l in ((-23.,2.63),(6.,.99),(16.,3.12),(21.,2.4),(68.,1.7),
               (72.,3.1),(103.,2.12),(152.,2.42),(158.,1.5),(176.,2.88),
               (201.,1.72),(207.,1.52),(223.,4.05),(229.,2.76),(236.,3.03)):
        r=waterline(d)-U(.29,3.12)
        a=U(-.71,.64)
        w=U(.104,.245)
        def along(u):
            x,y,_=coast(r+a*u,d+u,0.)
            return V((x,y,ground(x,y)+.258*w))
        p,q,t=along(-l*.5),along(0),along(l*.5)
        f.member(p,q,w,old if l>2.7 else bark,sides=6)
        f.member(q,t,w*.73,bark,sides=5)
        if l>2.2:
            end=q.lerp(t,.68)+V((.52,-.37,.16))
            f.member(q,end,.086,old)
    f.flush('Wrack')


def marsh(k,ground,waterline):
    rng=Random(SEED_MARSH)
    U=rng.uniform
    reeds,fans,brush=[],[],[]
    islands(k,reeds,rng,waterline)
    for d,w,h in GRASS:
        # Drifts, interrupted by miniature bare runnels.
        for j in range(int(w*5.8)):
            t=rng.gauss(d,.51*w)
            if min(abs(t-p[0]) for p in OUTFALLS)<1.74: continue
            r=waterline(t)-U(-1.8,12.)
            for i in range(rng.randint(4,15)):
                x,y,_=coast(r+rng.gauss(0.,.74),t+rng.gauss(0.,1.13),0)
                z=ground(x,y)
                if z<S-.31: continue
                scale=U(.54,1.41)
                reeds.append((x,y,z-.028,scale,scale,U(.4,1.25)*h))
    for d,w,h in SCRUB:
        # Patch sizes are decoupled from the backing scrub in shared.cape.
        r0=U(543.,551.)
        for j in range(int(3.26*w)):
            t=rng.gauss(d,.65*w)
            if min(abs(t-p[0]) for p in OUTFALLS)<1.9:continue
            r=rng.gauss(r0,2.81)
            scale=U(.51,1.29)*h
            for i in range(rng.randint(2,8)):
                x,y,_=coast(r+U(-1.1,1.1),t+U(-1.67,1.67),0)
                z=ground(x,y)
                if z<S+.1:continue
                u=U(.47,1.21)*scale
                dst=fans if rng.random()<.68 else brush
                dst.append((x,y,z-.064,u,u,u*U(.74,1.34)))
    mangals(ground,brush,Random(SEED_MARSH+13))
    fence_grass(ground,reeds)
    cordgrass(ground,reeds)
    low_growth(reeds,fans,brush)
    windward(ground,waterline,reeds,fans,brush)
    wrack(k,ground,waterline)
    for j,(name,points,proto,variants,palette,bend) in enumerate((
          ('Saltgrass',reeds,grasses,N_RUSH,('3C422A','656637','898347','A79158','AE9F76'),.231),
          ('Sabal',fans,palmetto,N_FAN,('342F20','333D22','505833','767233','78613C'),.176),
          ('Buttonwood',brush,buttonwood,N_MANGROVE,('202617','2E3C22','414822','555E31','77743D'),.121))):
        mats=[k.mat(name+' '+str(i),c,0,.88) for i,c in enumerate(palette)]
        gen=Random(SEED_MARSH+100+j)
        sources=[proto(gen).prototype(k,name+' clump',mats) for i in range(variants)]
        scatter(k,name,points,sources,bend)



def pigment(n,loc,alt):
    p=n.p.inputs[loc]
    if p.is_linked:
        return p.links[0].from_socket
    return alt


def fields():
    """Low coastal scrub, streaks of spoil, dry fill, powdery lime and
    returning green in the wheel paths. All wavelengths are in metres."""
    for name in ('Cut grass','Scrub','Service road','Sand','Drain'):
        mat=cap_material(name)
        n=Shader(mat)
        pt=n.here(-2310,-664)
        long=n.vec(-2090,-638,'MULTIPLY',pt,(.251,.036,.5),'Grader streaks')
        sweep=n.noise(-1770,-635,long,.81,3.7,.67,'Patches').outputs[0]
        mid=n.noise(-2070,-1125,pt,.37,5.4,.72,'Silt').outputs[0]
        fine=n.noise(-1780,-1256,pt,2.83,2.5,.57,'Rubble').outputs[0]
        raw=pigment(n,'Base Color',tuple(mat.diffuse_color))
        if name in ('Cut grass','Scrub'):
            turf=name=='Cut grass'
            colours=(('2E3423','454931','5D5F3B','70623C','857247','BCA881') if turf
                        else ('182B20','293A26','39432A','474F33','6E7044','998F6E'))
            channel=n.op(-1570,-704,'MULTIPLY',sweep,.45 if turf else .18)
            wide=n.noise(-1990,-165,pt,.036,5.41,.76,'Abandoned runs').outputs[0]
            mass=n.op(-1555,-462,'MULTIPLY',wide,.32 if turf else .61)
            marks=n.op(-1510,-937,'MULTIPLY',mid,.23 if turf else .21)
            layers=n.op(-1370,-649,'ADD',channel,mass)
            bed=n.op(-1174,-673,'ADD',layers,marks)
            blend=n.ramp(-973,-782,bed,list(zip((.315,.415,.471,.516,.578,.654),colours)),'Marl showing through')
            coat=n.mix(-666,-419,.88,raw,blend)
            patch=n.remap(-1225,-1079,mid,.32,.62,.55,1.15)
            grass=n.mix(-686,-712,.75,coat,patch,'Broken cover','MULTIPLY')
            dry=n.remap(-1073,-1371,fine,.24,.69,.42,1.38)
            n.to(n.mix(-361,-773,.77,grass,dry,'Sun dried clippings','MULTIPLY'),'Base Color')
            n.p.inputs['Specular IOR Level'].default_value=.12
            if not turf:
                # L05 has sweeps of rusty grass among the darker pods.
                # Share a coarse colour field between ground and leaves.
                rz=n.vec(-3015,-1470,'MULTIPLY',pt,(.018,.043,.02))
                field=n.noise(-2680,-1330,rz,1.,3.24,.63,'Low fields').outputs[0]
                dyes=n.ramp(-1960,-2336,field,[(.29,'18271B'),(.443,'2B3922'),
                            (.535,'364326'),(.603,'665732'),(.70,'8F7348')],'Salt meadows')
                tone=n.mix(-560,-2126,.53,pigment(n,'Base Color','3F4D33'),dyes)
                n.to(tone,'Base Color')
                # Avoid half-metre normal relief at the lagoon margin.
                for node in n.n:
                    if node.type=='BUMP':
                        node.inputs['Distance'].default_value=.114
                # Exposed mud under the lowest clumps, with small pockets
                # of shells caught at the edge of the rising grass.
                xyz=n.node('SeparateXYZ',-2510,-1714,'Water level')
                n.lk(pt,xyz.inputs[0])
                h=n.op(-2300,-1714,'SUBTRACT',xyz.outputs[2],S)
                shift=n.remap(-2050,-1876,mid,.34,.66,-.11,.11)
                offset=n.op(-1820,-1705,'ADD',h,shift)
                mask=n.remap(-1560,-1693,offset,0.,.51,0.,1.,'Growing edge')
                mud=n.ramp(-1297,-2012,mask,[(0.,'37362B'),(.29,'776249'),
                        (.51,'AC9B74'),(.8,'968554')],'Wet margin')
                fleck=n.mix(-995,-1845,.85,mud,patch,'','MULTIPLY')
                n.to(n.mix(-264,-1603,mask,fleck,pigment(n,'Base Color','4B4933')),'Base Color')
        else:
            palette={
                'Sand':('827461','DED2AF',.92),
                'Service road':('43423F','928F85',.73),
                'Drain':('353323','5F633C',.93)}[name]
            p=n.remap(-1432,-852,mid,.29,.69,0.,1.)
            fleck=n.mix(-1111,-762,p,palette[0],palette[1])
            tinted=n.mix(-743,-765,.62,raw,fleck)
            shade=n.remap(-1054,-1190,fine,.25,.72,.46,1.17)
            n.to(n.mix(-320,-685,.62,tinted,shade,'','MULTIPLY'),'Base Color')
            n.to(n.remap(-631,-1148,sweep,.33,.7,.46,palette[2]),'Roughness')


def washout(k):
    """Broken aggregate at each side of the marked service runs.
    The pale lines are interrupted where other roads cross."""
    f=s._Steel(k,b.CAPE)
    rng=Random(SEED_SILT)
    U=rng.uniform
    chalk=finish(k,'Road base','978967','796A4C',1.28,6,.009)
    stone=finish(k,'Shell rock','AC9D80','746750',.43,6,.008)
    shoulder=finish(k,'Dust on seal coat','998B61','564B2B',1.9,5.,.02)
    pitch=finish(k,'Rubber','888479','575551',1.67,5,.009)
    worn=finish(k,'Wheel scuff','897A56','564A2E',1.19,5,.014)
    rub=Random(SEED_ROADS+2)
    cut=k.mat('Tar cut','323128',rough=.82)
    def strip(p,q,dirn,r,layer,w,t,drift=0.):
        count=max(1,round((p-q).length/1.35))
        last=None
        bias=0.
        for j in range(count+1):
            center=p.lerp(q,j/count)
            bias=.84*bias+U(-.37,.37)*w
            a=center+dirn*(r+bias+drift*sin(pi*j/count))
            u=dirn*U(.25,1.1)*w
            if layer in (pitch,worn):
                u*=min(1.,j/count*7.,(count-j)/count*6.)+.01
            a.z=G+t
            left,right=a-u,a+u
            if last and (layer not in (pitch,worn) or rub.random()>.14):
                mat=layer if not isinstance(layer,list) else rng.choice(layer)
                # Both edges follow the small rolling crown of the shoulder.
                shape=(last[0],left,right,last[1])
                if (left-last[0]).cross(right-left).z<0: shape=shape[::-1]
                if not (-88.<a.x<-66. and a.y>(-131. if a.x<-80.6 else -139.) and layer not in (pitch,worn)):
                    s._ground_face(f,mat,*shape)
            last=left,right
    for j,(a,c,width,h) in enumerate(SHOULDERS):
        p=V((*a,0))
        q=V((*c,0))
        up=(q-p).normalized()
        u=V((-up.y,up.x,0.))
        for sign in (-1.,1.):
            # Outer loose fill banked against the raised road.
            for i in range(2):
                strip(p,q,sign*u,width*.5+(.18 if i else .31),
                      [chalk,shoulder,shoulder] if not i else shoulder,
                      .73 if i==0 else .23,.030 if i==0 else .058)
            start=U(.03,.09)
            while start<.92:
                end=min(.975,start+U(.016,.151))
                strip(p.lerp(q,start),p.lerp(q,end),sign*u,width*.5+.96,
                      rng.choice([chalk,stone,shoulder]),U(.11,.58),.063)
                start=end+U(.02,.11)
            for i in range(5):
                a=U(.03,.83)
                c=min(a+U(.03,.25),.95)
                strip(p.lerp(q,a),p.lerp(q,c),sign*u,width*.5-.056,shoulder,
                      U(.05,.135),h+.006)
            # Rubber compressed into the crown. Interrupt at turnouts.
            start=U(.105,.29)
            for l in range(2):
                strip(p.lerp(q,start+.01*l),p.lerp(q,.896-.019*l),
                      sign*u,1.06+l*1.62,pitch,.163,h+.004,.43)
        # Crack sealant every few bays, in short non-square lengths.
        for i in range(round((p-q).length/31.)):
            center=p.lerp(q,U(.09,.91))+V((0.,0.,G+h+.006))
            st=center-u*U(.32,width*.47)
            for j in range(rng.randint(6,14)):
                en=st+u*U(.17,.43)+up*U(-.17,.14)
                # The thin tar is brushed onto the asphalt with no raised lip.
                half=(en-st).cross(V((0.,0.,1.))).normalized()*.029
                dh=V((0.,0.,.004))
                s._ground_face(f,cut,st+half+dh,en+half+dh,en-half+dh,st-half+dh)
                st=en
    # Old twin-wheel arcs pressed into the fill below the ditch and along
    # the back of the cabins, small grass patches reclaiming the centre.
    for a,c,o in (((-109.,-399.),(-109.,-242.),1.34),((-126.,-228.),(-211.,-378.),1.85),
                   ((-70.,-130.),(-103.,-247.),1.12),((-195.,-252.),(-225.,-372.),2.14)):
        p,q=V((*a,0.)),V((*c,0.))
        u=(q-p).cross(V((0.,0.,1.))).normalized()
        for sign in (-1,1):
            strip(p.lerp(q,.02),p.lerp(q,.38),u,sign*o*.5,worn,.154,.012,1.21)
            strip(p.lerp(q,.392),p.lerp(q,.81),u,sign*o*.5,worn,.185,.012,-1.9)
    f.flush('Ragged shoulders')


def swales(k):
    rng=Random(SEED_SILT+1)
    U=rng.uniform
    f=s._Steel(k,b.CAPE)
    mud=finish(k,'Swale','534D33','272A20',1.44,5.,.011,.54)
    salt=finish(k,'Caked shells','A89570','594F33',.97,8.,.012,.84)
    concrete=finish(k,'Utility caps','BFB39C','857963')
    dark=k.mat('Mineral stain','484741',rough=.63)
    tin=k.mat('Pull box','807D6C',.37,.67)
    # The shared swale is 3.4 m wide alongside the pale aggregate path.
    for x in (-111.,111.):
        for y0,y1 in ((-447.,-223.05),(-214.96,-170.56),(-162.1,-102.)):
            for i in (-1.,1.):
                prev=None
                w=0.
                for y in np.linspace(y0,y1,round(y1-y0)):
                    w=.69*w+U(-.21,.21)
                    wet=x+i*(1.41+w+U(-.14,.14))
                    crest=x+i*(2.08+w+U(-.03,.13))
                    bank=x+i*(2.5+w+U(-.39,.32))
                    here=((x+i*1.07,y,G+.016),(wet,y,G+.048),(crest,y,G+.156+w*.12),(bank,y,G-.007))
                    if prev:
                        for j in range(3):
                            pts=(prev[j],prev[j+1],here[j+1],here[j])
                            s._ground_face(f,mud if not j else salt,*(pts if i>0 else pts[::-1]))
                    prev=here
            for y in (y0-.044,y1+.046):
                solid(f,(x,y,G+.137),(4.82,.35,.41),concrete)
                solid(f,(x,y,G+.344),(4.95,.416,.072),dark)
                for u in (-2.,1.86):
                    solid(f,(x+u,y,G+.41),(.16,.19,.95),tin)
                    solid(f,(x+u,y,G+.86),(.18,.21,.16),concrete)
    # Junction boxes and low cable markers, clear of the technical roads.
    for x,y in ((-120.,-228.),(-122.,-171.),(-166.,-225.),(-122.,-357.),(-162.,-442.)):
        solid(f,(x,y,G+.11),(2.74,1.81,.22),concrete)
        solid(f,(x,y,G+.76),(1.5,.68,1.24),tin)
        solid(f,(x,y,G+1.398),(1.63,.76,.082),dark)
        for side in (-1,1):
            solid(f,(x+.369*side,y+.353,G+.75),(.706,.043,1.06),tin)
            solid(f,(x+1.1*side,y+.66,G+.598),(.124,.12,1.12),dark)
        solid(f,(x+.16,y+.388,G+.71),(.065,.082,.19),dark)
    f.flush('Swales')


def bluestem(rng):
    # Sparse coarse flowers. This is the mown, grazed ground within the fence.
    plant=Plant()
    U=rng.uniform
    for i in range(34):
        t=i*2.4+U(-.32,.32)
        u=radial(t,U(.13,.63),-.067)
        w=radial(t+pi/2,U(.026,.11),0.)
        plant.leaf(rng.randrange(5),u-w,u+w,u+radial(t,U(.021,.136),U(.103,.264)))
    return plant


def clippings(k,z_at,ground):
    rng=Random(SEED_SCRUB)
    U=rng.uniform
    patches=[]
    def drift(x,y,amt):
        patches.append((x,y,z_at(x,y),amt,amt*U(.68,1.41),amt*U(.58,1.24)))
    # Sedges follow the swale. Tiny bare crossings at the culvert heads.
    for y0,y1 in ((-448.,-224.),(-214.,-171.),(-160.,-110.)):
        for a in range(int((y1-y0)*.49)):
            u=U(y0,y1)
            x=-111.+rng.choice((-1,1))*U(1.28,2.18)
            for j in range(rng.randint(6,18)):
                y=rng.gauss(u,1.94)
                if y0<y<y1:
                    drift(rng.gauss(x,.45),y,U(.64,1.93))
    for a,c,w,h in SHOULDERS:
        p=V((*a,0.))
        q=V((*c,0.))
        side=(p-q).cross(V((0.,0.,1.))).normalized()
        for i in range(int((p-q).length*.26)):
            u=p.lerp(q,U(.044,.95))+side*rng.choice((-1,1))*(w*.5+U(.71,2.51))
            for j in range(rng.randint(4,16)):
                x0,y0,h0=rng.gauss(u.x,.78),rng.gauss(u.y,.85),U(.32,1.14)
                if not (-88.<x0<-66. and y0>-138.): drift(x0,y0,h0)
    for i in range(N_TURF_CLUMPS):
        y=U(-436.,-232.)
        x=U(-218.,-122.)
        size=U(.38,1.51)*min(1.,.48+(-y-235.)/30.,.39+(y+436.)/100.)
        for j in range(rng.randint(6,19)):
            drift(rng.gauss(x,2.17),rng.gauss(y,5.),size*U(.68,1.34))
    # Narrow catches of volunteer yellow grass snag on the outer berm.
    # Their roots are buried below the very thin sand cap.
    for j in range(109):
        y=U(-451.,-253.)
        x=-674.-y+U(-1.,5.)
        for a in range(rng.randint(8,34)):
            u=rng.gauss(0.,1.44)
            v=rng.gauss(0.,.77)
            drift(x+u+v,y-u+v,U(.71,1.74))
    colors=('524E2B','3B3E23','606634','777239','987E46')
    mats=[k.mat('Grass '+str(i),c,rough=.95) for i,c in enumerate(colors)]
    sources=[bluestem(rng).prototype(k,'Grass clump',mats) for i in range(N_LOW)]
    # A few patches of rooted weeds in the last sandy corner beside the
    # diagonal and its return. Follow the crown where the natural soil rises.
    rng=Random(SEED_VERGE)
    U=rng.uniform
    for j in range(N_VOLUNTEER):
        x=U(-237.,-139.)
        y=max(-478.,-677.-x)+U(-1.67,3.22)
        for i in range(rng.randint(7,17)):
            u,v=rng.gauss(x,2.01),rng.gauss(y,1.28)
            h=U(1.34,2.88)
            patches.append((u,v,max(ground(u,v),z_at(u,v))-.043,h*.68,h*.52,h))
    # Unmown tufts along the drainage strip between the ramp and its
    # service road. Sparse enough to expose most of the aggregate.
    rng=Random(175506)
    for j in range(108):
        y=rng.uniform(-165.,-89.)
        margin=rng.choice((-1.,1.))
        if margin<0 and -141.<y<-103.:continue
        x=-52.-(y+192.)*34./114.+margin*rng.uniform(3.43,5.1)
        for i in range(rng.randint(8,28)):
            a=x+rng.gauss(0.,.43)
            c=y+rng.gauss(0.,.77)
            if z_at(a,c)>G+.108: continue
            drift(a,c,rng.uniform(.43,1.27))
    scatter(k,'Broomsedge',patches,sources,.154)


def coppice(rng):
    """Broken fine silhouettes at the tops of the older Cape hummocks."""
    plant=Plant()
    U=rng.uniform
    for j in range(9):
        t=j*2.40
        base=radial(t,.10,-.34)
        a=radial(t,U(.06,.33),U(.19,.78))
        side=radial(t+pi/2,U(.12,.29),.05)
        plant.leaf(0,base,a-side,a+side)
        for q in range(6):
            u=t+U(-2.,2.)
            w=radial(u+pi/2,U(.039,.14),U(-.098,.105))
            p=a+radial(u,U(.22,.47),U(.09,.38))
            z=p.lerp(a,.46)+radial(t+.4,.08,.04)
            plant.leaf(rng.choice([1,1,1,2,2,3,4]),a,z-w,p,z+w)
    return plant


def hammocks(k,ground):
    rng=Random(SEED_FAR)
    U=rng.uniform
    stems=[]
    batches=[]
    for o in b.CAPE.children:
        if not (o.name.startswith('Cape.Hammocks') and
                o.data.materials[0].name.startswith('Cape.Coastal')):continue
        co=np.empty(len(o.data.vertices)*3,dtype='f')
        o.data.vertices.foreach_get('co',co)
        hulls=co.reshape(-1,15,3)
        batches.append(hulls)
        # Thin sprays throw shadows on domed masses of leaves. The shared
        # convex hulls use seven sides which can otherwise read as facets.
        hx,hy=hulls[:,0,0],hulls[:,0,1]
        north=(hy>469.)&(hy<1520.)&(hx<0.)&(hy+.77*hx>248.)&(hy+hx<534.)
        sm=((hx<-70.)&(hy<-352.))|north
        o.data.polygons.foreach_set('use_smooth',np.repeat(sm,14))
        o.data.update()
        # Low crests beyond the northern fence, seen against the lagoon.
        # Root clusters in the actual top triangles instead of leaving
        # the polygonal facets bare at a grazing angle.
        crown=Random(89311+len(hulls))
        for hull in hulls[north]:
            lush=crown.uniform(.35,1.37)
            for j in range(1,8):
                for w in ((0.,.4,.76) if lush>1.03 else (0.,.53)):
                    p=hull[j]*(1.-w)+hull[1+j%7]*w
                    width=crown.uniform(.89,1.98)
                    stems.append((float(p[0]),float(p[1]),float(p[2])-.27,
                                  width,width*.91,lush*crown.uniform(.52,1.23)))
                if j%2 and lush>.49:
                    p=hull[0]*.39+hull[j]*.61
                    stems.append((float(p[0]),float(p[1]),float(p[2])-.21,
                                  1.91,1.62,crown.uniform(.47,1.12)))
        for hull in hulls:
            x,y,z=hull[0]
            if y>=-356 or x>.26*y or x<.94*y: continue
            for j,p in enumerate(hull[:8]):
                if not j or rng.random()<.77:
                    extent=U(1.05,2.54)
                    stems.append((float(p[0]),float(p[1]),float(p[2])-.27,extent,1.7*extent,U(.49,1.53)))
    # Broad skirts of low brush on either side of the lagoon, interrupted
    # by channels and bare sand. The bare land between has mottled sward.
    for j in range(N_MANGAL):
        y=U(-735.,-486.) if j%2 else U(-1777.,-882.)
        x=U(.241,.87)*y
        if (abs(x)+abs(y))*.7071<503: continue
        if abs(x-((y+706.)*.56-43.))<86. and y<-690: continue
        if ground(x,y)<S-.6:continue
        scale=U(.48,1.34)
        for i in range(rng.randint(21,80)):
            dx=rng.gauss(x,9.12)
            dy=rng.gauss(y,17.71)
            z=ground(dx,dy)
            if z<S-.08:continue
            if (abs(dx)+abs(dy))*.7071<490. or abs(dy)<477.:continue
            w=scale*U(1.21,4.29)
            stems.append((dx,dy,z-.06,w,w*U(.83,1.59),U(.7,1.76)*scale))
    dunes(ground,stems,batches)
    # Shaggy margins over the shared low-poly crowns nearest the port.
    # Bury the large angular base in a skirt of smaller asymmetric tufts.
    groom=Random(80247)
    for hulls in batches:
        for hull in hulls:
            x,y,z=hull[0]
            if not (-707.<y<-453. and .23*y>x>.85*y): continue
            for j in range(1,8):
                a,c,_=hull[j+7]
                for i in range(4):
                    dx=groom.gauss(a,1.72)
                    dy=groom.gauss(c,2.23)
                    h=ground(dx,dy)
                    if h<S-.21 or (abs(dx)+abs(dy))*.7071<484.:continue
                    w=groom.uniform(1.28,3.42)
                    stems.append((dx,dy,h-.32,w,w*groom.uniform(.83,1.78),
                                  groom.uniform(.67,1.8)))
    colors=('18241A','283729','334023','3D4925','5F5C2A')
    mats=[k.mat('Hammock '+str(i),c,rough=.92) for i,c in enumerate(colors)]
    sources=[coppice(rng).prototype(k,'Hammock clump',mats) for i in range(N_LOW)]
    # Distant western fill, where it cuts through the lagoon. Vegetation
    # breaks up only its wet outer toe, leaving the twin stone lanes bare.
    rng=Random(SEED_RUSH)
    U=rng.uniform
    for j in range(N_FRINGE):
        x=U(-1820.,-1206.)
        length=U(2.,18.)
        h=U(.66,1.66)
        for i in range(rng.randint(6,19)):
            a=x+U(-length,length)
            y=-2648.5+U(-.37,1.27)
            z=ground(a,y)
            if z<S+.063:continue
            w=U(1.58,3.49)
            stems.append((a,y,z-.11,w,w*.48,h*U(.63,1.56)))
    scatter(k,'Saltbush',stems,sources,.071)


def spoil():
    """The scraped octagon has a pale shoulder right beside the kerb.
    Farther out the displaced sand and native scrub merge across the fill."""
    me=part('Site.Sand').data
    m=cap_material('Sand').copy()
    m.name='SITE_Cape.Octagon shoulder'
    me.materials.append(m)
    face=max(me.polygons,key=lambda f: len(f.vertices))
    face.material_index=len(me.materials)-1
    n=Shader(m)
    p=n.here(-3110,-1800)
    absolute=n.node('VectorMath',-2860,-1760,'Perimeter axes')
    absolute.operation='ABSOLUTE'
    n.lk(p,absolute.inputs[0])
    xyz=n.node('SeparateXYZ',-2670,-1760,'')
    n.lk(absolute.outputs[0],xyz.inputs[0])
    cardinal=n.op(-2470,-1616,'MAXIMUM',xyz.outputs[0],xyz.outputs[1])
    merged=n.op(-2470,-1890,'ADD',xyz.outputs[0],xyz.outputs[1])
    diag=n.op(-2250,-1914,'MULTIPLY',merged,.70710678)
    octo=n.op(-1980,-1646,'MAXIMUM',cardinal,diag)
    rough_edge=n.noise(-2840,-2250,p,.341,3.,.68,'Crab grass').outputs[0]
    dark=n.noise(-2577,-2512,p,.122,5.9,.74,'Wetting').outputs[0]
    noisy=n.remap(-2328,-2192,rough_edge,.28,.71,-3.6,3.08)
    mask=n.op(-1660,-1900,'ADD',octo,noisy)
    fade=n.remap(-1365,-1887,mask,464.,476.,0.,1.,'Reclaimed turf')
    color=n.ramp(-1788,-2491,dark,[(.26,'18281C'),(.39,'2F3720'),(.52,'525631'),
                   (.63,'777142'),(.75,'A38D59')],'Vegetation')
    grain=n.remap(-2128,-2266,rough_edge,.28,.74,.53,1.32)
    turf=n.mix(-1173,-2245,.93,color,grain,'','MULTIPLY')
    n.to(n.mix(-753,-1882,fade,pigment(n,'Base Color','AF997C'),turf),'Base Color')


def far_coast():
    """Colour recession of the large land masses at the far end of the
    barrier island. Only terrain and sea. The sky, camera and air pass
    belong to lighting. Allow the photographic sky to meet the Atlantic."""
    for title in ('Scrub','Sand','Sea oats','Atlantic','Service road','Cut grass','River stone'):
        n=Shader(cap_material(title))
        m=n.node('CameraData',-1160,991,'Optical distance')
        z=m.outputs['View Distance']
        fac=n.remap(-774,901,z,790.,6700.,0.,.93,'Distant land')
        farsea=title=='Atlantic'
        n.to(n.mix(-385,837,fac,pigment(n,'Base Color',tuple(n.p.inputs['Base Color'].default_value)),
                   '617589' if not farsea else '657C91'),'Base Color')
        rough=pigment(n,'Roughness',n.p.inputs['Roughness'].default_value)
        n.to(n.mix(-401,1091,fac,rough,(.91,.91,.91,1.)),'Roughness')
        if title in ('Scrub','Atlantic','Sea oats','Sand'):
            out=n.n['Material Output']
            m=n.remap(111,899,z,4275.,10600.,0.,1.,'Fade into horizon')
            path=n.node('LightPath',37,1448,'Only through the lens')
            direct=n.op(327,965,'MULTIPLY',m,path.outputs['Is Camera Ray'])
            mix=n.node('MixShader',711,590,'Long view')
            tr=n.node('BsdfTransparent',449,726,'')
            n.lk(direct,mix.inputs[0])
            n.lk(n.p.outputs[0],mix.inputs[1])
            n.lk(tr.outputs[0],mix.inputs[2])
            n.lk(mix.outputs[0],out.inputs[0])
            out.location=(922.,258.)


def double_channels(me):
    """The two end assemblies in shared return beams along the same lines.
    Separate them into paired channels inside the original 740 mm envelope."""
    x,y,z=b.PARKED_SERVICE
    by_vertex={}
    for f in me.polygons:
        if abs(f.center.x-x)>21. or abs(f.center.y-y)>21.: continue
        for v in f.vertices:
            by_vertex.setdefault(v,set()).update(f.vertices)
    visited=set()
    centers=set()
    for idx in by_vertex:
        if idx in visited: continue
        stack=[idx]
        component=set()
        while stack:
            current=stack.pop()
            if current in component: continue
            component.add(current)
            stack.extend(by_vertex[current]-component)
        visited.update(component)
        if len(component)!=8:continue
        coords=[me.vertices[i].co for i in sorted(component)]
        center=sum((v for v in coords),V((0,0,0)))/8.
        line=1 if abs(coords[0].x-center.x)>1. else 0
        key=tuple(round(c,2) for c in center)
        side=1 if key in centers else -1
        centers.add(key)
        for p in coords:
            p[line]=center[line]+side*.227+(p[line]-center[line])*.378
            p.z=center.z+.83*(p.z-center.z)
    me.update()


def folded_platforms(k,slate,cloud,cream):
    """L05 has an open middle, a heavy head and a stack of pale decks.
    Concentrate the mass of the shared 23 x 24 x 66 m platform envelope
    against its lift. Place the working decks on the existing outer rims."""
    o=part('Parked platforms')
    o.data.materials[0]=slate
    for v in o.data.vertices:
        v.co.x=v.co.x*.258+1.67
        v.co.y=v.co.y*.33-1.35
    o.data.update()
    f=s._Steel(k,o)
    iron=k.mat('Lift gantry','726F67',.31,.73)
    dark=k.mat('Park screens','686F73',.19,.81)
    # Coordinates relative to the platform assembly at grade +83m.
    for i,level in enumerate(MSS_LEVELS):
        h=level-83.
        solid(f,(0.,0.,h),(8.98,23.8,.77),cream)
        for d in (-1,1):
            solid(f,(d*7.45,-6.,h),(5.94,11.6,.89),cloud)
            solid(f,(d*7.45,7.5,h+.19),(5.94,8.9,1.29),slate)
            f.member((d*8.,-10.7,h),(d*8.,-.66,h-1.37),.48,slate)
            if i>3 or i==0:
                solid(f,(d*5.3,5.28,h+1.82),(6.2,8.37,2.86),dark if d>0 else cream)
            if i>4:
                solid(f,(d*5.12,.2,h+4.74),(2.6,9.6,8.43),iron if d==1 else slate)
        solid(f,(.43,9.74,h+1.24),(3.4,1.64,2.53),dark if i in (0,3) else slate)
    # Lift shaft continues to the service pad below the platform bank.
    for dx in (-1.03,4.39):
        for dy in (-4.89,1.97):
            f.member((dx,dy,-82.5),(dx,dy,-32.21),.92,cloud)
    for j in range(6):
        h=-82.+8.1*j
        f.member((-1.,1.97,h),(4.39,1.97,h+8.13),.61,dark)
        solid(f,(1.67,-1.35,h),(6.,8.34,.88),slate)
    # Offset blocks of hoisting tackle under the roof, below the shared ridge.
    for dx in (-5.57,4.27):
        solid(f,(dx,4.82,31.11),(5.5,6.3,3.77),iron)
        f.member((dx-2.84,4.8,36.89),(dx+2.84,4.8,36.89),3.87,dark,sides=10)
        for side in (-1,1):
            solid(f,(dx+side*2.78,4.8,36.18),(.61,5.53,4.62),slate)
    # Interrupted footings and the transverse frames between the long bogie beds.
    for dx in (-16.5,16.5):
        for dy in (-12.,-4.,4.,12.):
            solid(f,(dx*1.115,dy,-78.54),(.45,5.1,5.2),dark)
            solid(f,(dx*1.138,dy,-75.64),(.5,6.54,.56),cream)
    for dy in (-14.5,13.2):
        solid(f,(0.,dy,-73.),(30.4,3.2,2.76),slate)
        solid(f,(4.4,dy,-70.),(14.8,2.73,3.9),cloud)
    f.flush('Lift works')


def park_apron(k):
    """L05. The grey service structure has no orange launcher arms.
    Emphasise the raised platform decks on the near return and the pair
    of lighter end trusses. Place its feet on the shared parking apron."""
    f=s._Steel(k,b.CAPE)
    light=k.mat('Service canopy','ACABA0',.13,.73)
    steel=k.mat('Cool braces','697984',.26,.69)
    iron=k.mat('Parker frame','656A68',.3,.71)
    x,y,z=b.PARKED_SERVICE
    for j,h in enumerate(MSS_LEVELS):
        width=(17.8,12.33,24.4,14.53,11.91,22.01,18.97)[j]
        mid=x+(-1.37 if j%2 else 2.24)
        solid(f,(mid,y+15.87,G+h+.57),(width,2.16,1.25),light if j!=4 else steel)
        solid(f,(mid,y+15.84,G+h-.62),(width-.17,2.05,1.01),steel)
        for off in (-.38,.38):
            f.member((mid+width*off,y+15.91,G+h-.84),
                     (mid+width*off,y+8.3,G+h-5.36),.88,iron)
    for j in (0,3,7,9,12):
        h=G+8.75*(j+1)
        f.member((x+17.,y-16.68,h+.66),(x+17.,y+16.68,h+.66),1.46,light,.91)
    # Under the first platform, the legs and diagonal returns remain open.
    for dx in (-16.62,16.62):
        for i in range(4):
            v=y+16 if i%2 else y-16
            f.member((x+dx,v,G+8.75*i),(x+dx,2*y-v,G+8.75*(i+1)),1.13,iron)
    # A strip of compacted marl and the wheel beds under the two tall shoes.
    gravel=finish(k,'Parking apron','928877','736D5D',.13,.8,.02)
    for dx in (-16.53,16.53):
        solid(f,(x+dx,y,G+.44),(8.3,46.,.57),iron)
        solid(f,(x+dx,y+20.,G+1.99),(8.12,2.18,3.56),gravel)
    for dx,dy,w,h in ((29.,28.,7.2,2.4),(-20.,39.,11.36,3.2),(38.,27.,4.83,1.9)):
        solid(f,(x+dx,y+dy,G+.19+h/2),(w,4.6,h),iron if dx>0 else steel)
        solid(f,(x+dx,y+dy,G+.31+h),(w+.54,5.17,.37),light)
    f.flush('Lift aprons')
    # Reduce the contrast of the bare pad edge against the lagoon.
    part('Parking').data.materials[0]=gravel


def parked_mss(k):
    """L05. In the port this is an 80 px landmark. Muted, with a few light
    platforms and the sense of air right through the square lower frame."""
    cloud=k.mat('Park silver','8796A3',.13,.72)
    slate=k.mat('Park steel','8E9BA8',.085,.84)
    cream=k.mat('Park platforms','A8AFA9',.13,.62)
    x,y,h=b.PARKED_SERVICE
    z=h-61.25
    double_channels(part('Site.Target').data)
    for ob in (part('Site.Galvanized'),part('Site.Target')):
        me=ob.data
        me.materials.append(cloud if 'Galvanized' in ob.name else slate)
        for face in me.polygons:
            if face.center.y<y+128:
                face.material_index=len(me.materials)-1
    folded_platforms(k,slate,cloud,cream)
    f=s._Steel(k,b.CAPE)
    # Weather guards on alternating levels, an open central shaft, lift
    # rails on the two returned corners. Keep the shared top datum and feet.
    for j in range(MSS_LANDINGS):
        u=z+5.4+8.75*j
        solid(f,(x-12.,y+10.,u),(6.,7.,.94),cloud)
        f.member((x-14.,y+13.,u),(x-9.,y+13.,u+4.28),.64,cream)
        f.member((x-9.,y+13.,u+4.28),(x-14.,y+13.,u+8.72),.64,cloud)
        if j>4:
            solid(f,(x,y+12.4,u),(25.,1.47,.72),cream)
            if j in (6,7,11,12):
                solid(f,(x+6.2,y+13.,u+2.4),(9.3,2.1,4.1),cloud)
            else:
                solid(f,(x-7.2,y+13.,u+1.2),(4.7,2.31,2.5),slate)
    for dx in (-13.6,-7.4,8.,13.1):
        f.member((x+dx,y+14.5,z+1.9),(x+dx,y+14.5,z+119.9),.66,cloud)
    for dy in (-7.,7.):
        solid(f,(x+12.,y+dy,z+84.),(2.15,8.41,60.),cloud)
    for off in (-16.5,16.5):
        solid(f,(x+off,y,z+4.7),(3.64,35.,8.98),slate)
        solid(f,(x+off,y-2.,z+11.98),(3.28,9.35,5.56),cloud)
    solid(f,(x,y,z+121.5),(5.32,27.,1.88),slate)
    f.flush('Parked lift')


def canopy():
    """Light through the thin foliage at the far side of the lagoon.
    Keep the closer water plants and the low dry grass distinct."""
    for mat in bpy.data.materials:
        if mat.name.startswith(('SITE_Cape.Hammock ', 'SITE_Cape.Buttonwood ', 'Cape.Coastal')):
            n=Shader(mat)
            z=n.node('CameraData',-1115,1108,'Distance').outputs['View Distance']
            # Unresolved leaflets throw their shadows back onto a
            # continuous darker crown, visible through gaps in the sprays.
            crown=mat.name.startswith('Cape.Coastal')
            tips=mat.name.startswith('SITE_Cape.Hammock ')
            far=n.remap(-846,1023,z,486.,1770.,.044,.375 if crown else (.72 if tips else .58))
            if crown:
                for node in n.n:
                    if node.type=='BUMP':
                        node.inputs['Distance'].default_value=.123
            base=pigment(n,'Base Color',tuple(mat.diffuse_color))
            p=n.vec(-1713,-591,'MULTIPLY',n.here(-1943,-603),(.018,.043,.02))
            noise=n.noise(-1485,-589,p,1.,3.24,.63,'Stands').outputs[0]
            tones=n.ramp(-1173,-557,noise,[(.32,'15271B'),(.49,'33452B'),
                                        (.62,'6B602D'),(.73,'906433')],'Old tops')
            cover=n.mix(-783,-601,.63,base,tones)
            tone='8E9995' if tips else ('687668' if crown else '748282')
            n.to(n.mix(-525,801,far,cover,tone,'Distant foliage'),'Base Color')
            n.p.inputs['Specular IOR Level'].default_value=.1
            m=n.node('MixShader',505,278,'Leaf scatter')
            a=n.node('BsdfTranslucent',195,449,'Dry underside')
            a.inputs[0].default_value=s._rgba('596135')
            m.inputs[0].default_value=.155
            n.lk(n.p.outputs[0],m.inputs[1])
            n.lk(a.outputs[0],m.inputs[2])
            if tips:
                # At these distances many leaves occupy a single pixel.
                # Approximate the upward facing canopy at long range,
                # while preserving the individual facets on this bank.
                patch=n.remap(-1255,-1022,z,603.,1470.,.0,1.55)
                up=n.vec(-972,-1011,'SCALE',(0.,0.,1.),patch)
                local=n.node('NewGeometry',-1034,-1175,'Leaf angle')
                broad=n.vec(-651,-1054,'ADD',local.outputs['Normal'],up)
                avg=n.vec(-365,-974,'NORMALIZE',broad,(0.,0.,0.))
                n.to(avg,'Normal')
            out=n.n['Material Output']
            n.lk(m.outputs[0],out.inputs[0])
            out.location=(753,370)


def tidal_field(ground):
    """Compute two distance bands from the actual land/water contact.
    A small, packed data texture, no second water surface and no animating
    the shoreline. One texel every 3.25 m under the two shallow lagoons."""
    x0,y0=-910.,-1313.
    w,h,step=560,448,3.25
    bed=np.fromiter((ground(x0+(x+.5)*step,y0+(y+.5)*step)
                     for y in range(h) for x in range(w)),float,w*h).reshape(h,w)
    land=np.clip((bed-S)*2.7+.53,0.,1.)
    # Fraction of neighbouring texels at or above water. At an open beach
    # this falls monotonically from half to zero, faster in deep water.
    def mean(a,r):
        n=r*2+1
        p=np.pad(a,((r+1,r),(r+1,r)),mode='edge').cumsum(0).cumsum(1)
        return (p[n:,n:]+p[:-n,:-n]-p[n:,:-n]-p[:-n,n:])/(n*n)
    rgba=np.zeros((h,w,4),dtype=np.float32)
    yy,xx=np.ogrid[:h,:w]
    gate=np.clip(np.minimum(np.minimum(xx,w-1-xx),np.minimum(yy,h-1-yy))*.061,0.,1.)
    rgba[:,:,0]=gate*np.clip(mean(mean(land,9),3)*2.02,0.,1.)
    rgba[:,:,1]=gate*np.clip(mean(land,2)*2.27,0.,1.)
    rgba[:,:,2]=gate*np.clip((bed-S+1.01)*.91,0.,1.)
    rgba[:,:,3]=1.
    im=bpy.data.images.new('SITE_Tidal survey',width=w,height=h,alpha=False,is_data=True)
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    n=Shader(b.CAPE['cape_water'])
    p=n.here(-2702,-2610)
    uv=n.vec(-2421,-2750,'SUBTRACT',p,(x0,y0,S))
    uv=n.vec(-2206,-2790,'MULTIPLY',uv,(1./(w*step),1./(h*step),0.))
    chart=n.node('TexImage',-1982,-2861,'Computed shoals')
    chart.image=im
    chart.extension='CLIP'
    n.lk(uv,chart.inputs[0])
    band=n.node('SeparateXYZ',-1638,-2850,'Mud, beach and shallows')
    n.lk(chart.outputs[0],band.inputs[0])
    return band.outputs


def gust_mapping(n,drift):
    """The wind overtakes the travelling ripples. Derive its offset from
    the existing clock even at subframes and on the overcranked camera."""
    origin=n.n['Drift'].inputs[0].links[0].from_socket
    delta=n.vec(-2411,-1953,'SUBTRACT',drift,origin)
    wind=n.vec(-2118,-1935,'SCALE',delta,3.29/.52,'Surface wind')
    return n.vec(-1813,-1900,'ADD',origin,wind)


def lagoon_skin(ground):
    """A little shadow between wavelets, most in the wind lanes. Avoid a
    uniformly pale specular carpet beneath the luminous bank of steam.
    Changing the sun or the moving core still changes every reflection."""
    n=Shader(b.CAPE['cape_water'])
    drift=n.n['Drift'].outputs[0]
    # Small wind ripples, laid over the two ruffling wavelengths in Cape.
    p=n.vec(-1230,-1493,'MULTIPLY',drift,(1.74,4.29,.21))
    noise=n.noise(-982,-1495,p,1.,1.65,.56,'Wavelets')
    gust=gust_mapping(n,drift)
    p=n.vec(-1212,-1964,'MULTIPLY',gust,(.045,.176,.066))
    band=n.noise(-951,-1924,p,1.,3.1,.61,'Wind lanes')
    # Water darkened by suspended silt. Let the roughness decide how
    # much of the indirect, body-coloured response reaches the eye.
    micro=n.op(-685,-1466,'MULTIPLY',noise.outputs[0],.52)
    under=n.op(-679,-1860,'MULTIPLY',band.outputs[0],.48)
    weight=n.op(-411,-1668,'ADD',micro,under)
    fac=n.remap(-120,-1647,weight,.31,.69,.57,.95,'Unresolved reflection loss')
    cam=n.node('CameraData',67,-1925,'').outputs['View Distance']
    offshore=n.remap(318,-1846,cam,410.,910.,1.,.56)
    patch=n.vec(-1260,-2350,'MULTIPLY',gust,(.017,.027,.01))
    swath=n.noise(-959,-2390,patch,1.,3.,.66,'Fetch')
    surf=n.remap(-659,-2368,swath.outputs[0],.318,.65,.147,-.108,'Slick to riffle')
    total=n.op(-324,-2248,'ADD',fac,surf)
    soft=n.op(87,-2158,'MINIMUM',total,.961)
    gate=n.op(501,-1515,'MULTIPLY',soft,offshore)
    body=n.node('BsdfDiffuse',733,-1423,'Subsurface return')
    # The wind lanes weaken at the margin. Expose some submerged shell
    # and the reflected shadow of the bank, preserving the true glare.
    shoal,edge,bed=tidal_field(ground)
    fetch=n.remap(-1353,-2696,band.outputs[0],.31,.68,.64,1.3)
    stain=n.op(-1010,-2792,'MULTIPLY',shoal,fetch)
    cloud=n.mix(-834,-2887,bed,'294041','544C34','Sandy bottom')
    tone=n.mix(-585,-2723,stain,'192B33',cloud,'Shallows')
    lip=n.remap(-1044,-3168,edge,.27,.93,0.,.91)
    shadow=n.mix(-258,-2940,lip,tone,'1F2420','Wet margin')
    n.lk(shadow,body.inputs[0])
    sea=pigment(n,'Base Color','14384A')
    n.to(n.mix(64,-2811,shoal,sea,shadow,'Lagoon bed'),'Base Color')
    # The smallest wavelets steepen under a gust and go smooth in its
    # lee. Never replace the shared wave normal or its Drift keys.
    norm=next(nd for nd in n.n if nd.type=='VECT_MATH' and nd.operation=='NORMALIZE')
    mag=n.remap(-483,-3443,band.outputs[0],.30,.687,.71,1.59)
    bend=n.remap(-486,-3722,edge,.08,.91,1.,.54)
    tilt=n.op(-189,-3421,'MULTIPLY',mag,bend)
    axes=n.node('CombineXYZ',76,-3485,'Gust slope')
    n.lk(tilt,axes.inputs[0])
    n.lk(tilt,axes.inputs[1])
    axes.inputs[2].default_value=1.
    both=n.vec(331,-3422,'MULTIPLY',norm.inputs[0].links[0].from_socket,axes.outputs[0])
    n.lk(both,norm.inputs[0])
    body.inputs[1].default_value=.91
    mix=n.node('MixShader',1029,-1176,'Shadow and glint')
    n.lk(gate,mix.inputs[0])
    n.lk(n.p.outputs[0],mix.inputs[1])
    n.lk(body.outputs[0],mix.inputs[2])
    for node in n.n:
        if node.label=='Long view':
            n.lk(mix.outputs[0],node.inputs[1])


def spillways(k):
    """L03 and L27. Use the actual limits of each concrete pour as a
    coordinate system. This also follows the splay either side of the arcade.
    Only the upper lip sheds rain. The ramp itself is dry."""
    rng=Random(390650)
    U=rng.uniform
    f=s._Steel(k,b.GROUND)
    gravel=finish(k,'Split curb','BDB9AA','7E7667',1.9,6,.01)
    shoe=finish(k,'Pitted outlet','726957','494437',.66,8,.006)
    throat=k.mat('Downfall','3C3831',.12,.73)
    channel=finish(k,'Flashed return','8A867B','59554F',.4,4,.004)
    openings=0
    count=0
    for obj in b.GROUND.children:
        if not obj.name.startswith('Pad.G.Earthworks.Beton'): continue
        me=obj.data
        me.attributes.new('SITE_Pour','FLOAT_VECTOR','CORNER')
        me.attributes.new('SITE_Wash','FLOAT_VECTOR','CORNER')
        bed,stain=me.attributes['SITE_Pour'],me.attributes['SITE_Wash']
        for face in me.polygons:
            if face.normal.z<.4 or len(face.vertices)!=4:continue
            loc={a:me.vertices[me.loops[a].vertex_index].co.copy() for a in face.loop_indices}
            lo=sorted([a for a,v in loc.items() if abs(v.z-G)<.002],key=lambda a:loc[a].y)
            hi=sorted([a for a,v in loc.items() if v.z>G+.01],key=lambda a:loc[a].y)
            if len(lo)!=2 or len(hi)!=2:continue
            x,y,z=face.center
            ramp=y<SY
            if x<0 and not (ramp and y>-171.):continue
            # The north-facing fan has different local axes.
            if min(abs(p.x) for p in loc.values()) < 28.99:continue
            if not ramp and max(p.y for p in loc.values())>73.451 and min(p.y for p in loc.values())>72.:continue
            if abs(loc[hi[1]].x-loc[hi[0]].x)>.01:continue
            width=(loc[hi[0]]-loc[hi[1]]).length
            if width<2.:continue
            count+=1
            gain=U(.70,1.13) if rng.random()<.84 else U(.57,.75)
            # Several older joints run ochre all the way down to the toe.
            # Most deposits just make a short dark head below the scupper.
            scuppers=(-213.,-189.,-156.,-147.,-126.,-115.,-99.,-82.,-61.,
                      -38.,-32.,-15.,-11.,3.,45.,52.,59.,62.5,69.)
            spill=any(loc[hi[0]].y<u<=loc[hi[1]].y for u in scuppers)
            center=U(.18,.8)
            strength=U(.49,.87) if spill else U(.07,.26)
            extent=U(.33,1.33) if spill else U(.25,.9)
            span=U(.46,1.48)
            for row,pair in enumerate((hi,lo)):
                for col,a in enumerate(pair):
                    bed.data[a].vector=(2.*col-1.,float(row),gain)
                    stain.data[a].vector=((col-center)*width/span,strength,extent)
            if spill:
                openings+=1
                pos=loc[hi[0]].lerp(loc[hi[1]],center)
                # Cast curb in two pieces either side of a galvanized throat.
                for side in (-1.,1.):
                    reach=U(.42,1.41)
                    p=pos+V((0.,side*.39,.0))
                    q=p+V((0.,reach*side,.05*side*reach if ramp else 0.))
                    f.member(p,q,.38,gravel,U(.21,.41))
                sign=1. if x>0 else -1.
                end=pos.lerp(loc[lo[0]].lerp(loc[lo[1]],center),.046)
                f.member(pos,end,.735,shoe,.089)
                f.member(pos+V((0,0,.071)),end+V((0,0,.054)),.416,throat,.057)
                if not ramp:
                    solid(f,(pos.x-sign*.19,pos.y,pos.z+.09),(.54,.79,.21),channel)
            if ramp and y>-226.:
                # Mud in the open drain at the bottom of the revetment.
                p,q=loc[lo[0]],loc[lo[1]]
                step=V((.38 if x>0 else -.38,0.,.031))
                f.member(p+step,q+step,.74,shoe,.091)
                f.member(p+2*step,q+2*step,.217,gravel,U(.178,.329))
                if rng.random()<.35:
                    f.member(p.lerp(q,.08)+step,p.lerp(q,U(.27,.83))+step,.48,throat,.113)
        me.update()
    print('SITE | formed strips',count,'scuppers',openings)
    f.flush('Runoff')


def formwork(n,grade,pt,dirt):
    """Narrow construction joints, differences between truck loads,
    and mineral runs which begin at the openings modelled above."""
    def layer(name,y):
        a=n.node('Attribute',-3340,y,'Mould coordinates')
        a.attribute_name='SITE_'+name
        sep=n.node('SeparateXYZ',-3130,y,'')
        n.lk(a.outputs['Vector'],sep.inputs[0])
        return sep.outputs
    u,v,albedo=layer('Pour',-2120)
    offset,mass,reach=layer('Wash',-2950)
    marked=n.op(-2880,-1784,'GREATER_THAN',albedo,.01)
    across=n.op(-2910,-2074,'ABSOLUTE',u,0.)
    chip=n.remap(-2750,-2310,dirt,.32,.67,-.023,.018)
    cut=n.op(-2500,-2085,'ADD',across,chip)
    caulk=n.remap(-2255,-2110,cut,.939,.998,1.,.29,'Recessed seals')
    cure=n.op(-1950,-1940,'MULTIPLY',caulk,albedo,'Cure by pour')
    # Down-slope scalloped rivulets. Accelerate the fade near grade.
    tex=n.vec(-3100,-2650,'MULTIPLY',pt,(.084,1.23,.144))
    threads=n.noise(-2810,-2620,tex,1.07,3.8,.62,'Rivulets').outputs[0]
    jog=n.remap(-2550,-2650,threads,.28,.68,-.195,.211)
    dist=n.op(-2340,-2910,'ADD',offset,jog)
    absx=n.op(-2120,-2920,'ABSOLUTE',dist,0.)
    penumbra=n.remap(-1875,-2820,absx,.0,.84,.97,.0)
    depth=n.op(-2150,-3240,'DIVIDE',v,reach)
    loss=n.remap(-1910,-3140,depth,.0,1.,1.,0.)
    rough=n.remap(-1920,-2530,dirt,.3,.69,.58,1.36)
    ink=n.op(-1630,-2774,'MULTIPLY',mass,penumbra)
    ink=n.op(-1410,-2774,'MULTIPLY',ink,rough)
    ink=n.op(-1180,-2774,'MULTIPLY',ink,loss)
    changed=n.mix(-1220,-2051,1.,grade,cure,'Formwork','MULTIPLY')
    rusty=n.mix(-897,-2210,ink,changed,'665037','Silt tracks')
    return n.mix(-375,-1993,marked,grade,rusty,'Only the formed strips')


def east_feed(k):
    """Raised, shaded cable runs either side of the storage recess.
    The pipes are already in shared. Add the lower tray and shield joints,
    turnout elbows, and a pair of small breaker boxes on the return."""
    f=s._Steel(k,b.GROUND)
    tin=finish(k,'Capped tray','8D8879','5F584C',1.8,4,.005,.58)
    dark=k.mat('Asphalt wrap','383939',.27,.64)
    deep=k.mat('Rubber curb','2C2B27',.03,.84)
    side=finish(k,'Pipe seat','B7B1A1','756F62',.47,6,.008)
    for i,y in enumerate((-9.,49.7)):
        def p(t,dy,dz):
            return V((AX+(79.-AX)*t,y+dy,Z+(G-Z)*t+dz))
        f.member(p(0.,1.,.071),p(1.,1.,.071),3.13,dark,.15)
        for dy in (-.39,2.47):
            f.member(p(.003,dy,.194),p(.998,dy,.194),.23,side,.32)
        for dy,sz in ((.23,.47),(1.47,.36)):
            f.member(p(0.,dy,.44),p(1.,dy,.44),sz,dark,sides=7)
            for t in (.14,.48,.86):
                f.member(p(t,dy,.44),p(t+.016,dy,.44),sz+.09,tin,sides=7)
        for t in (.018,.317,.607,.91):
            f.member(p(t,-.379,.73),p(t,2.49,.73),.32,tin,.22)
        f.member(p(.01,.21,.44),p(.01,.21,1.16),.49,dark,sides=8)
        f.member(p(.01,.21,1.16),p(-.062,.21,.202),.49,dark,sides=8)
        for j in range(2 if i else 1):
            x=80.52+1.9*j
            base=G+.141
            solid(f,(x,y+1.2,base),(1.91,3.2,.244),side)
            solid(f,(x,y+.81,base+.94),(1.24,1.52,1.73),tin)
            solid(f,(x,y+.81,base+1.82),(1.36,1.63,.171),dark)
            solid(f,(x+.628,y+.81,base+1.15),(.048,1.12,.42),deep)
    # In L27 the tall bright fittings in the dark arcade are not a fence.
    # Several risers in front and a manifold deeper in the return.
    for j,y in enumerate((12.8,15.41,18.24,25.7,36.9)):
        h=(5.82,6.6,5.51,4.62,5.01)[j]
        x=61.11-(j%3)*.49
        f.member((x,y,G+.12),(x,y,G+h),.79,side,sides=8)
        for a in (.41,h-.36):
            f.member((x,y,G+a),(x,y,G+a+.25),.91,tin,sides=8)
        f.member((x,y,G+h),(x-2.93,y,G+h),.43,side,sides=7)
        f.member((x-2.93,y,G+h),(x-2.93,y,G+2.),.34,dark,sides=7)
    solid(f,(61.58,31.1,G+.48),(1.33,3.34,.85),tin)
    for j in range(3):
        solid(f,(61.91,31.1,G+.3+j*.287),(1.41,3.71,.11),deep)
    f.flush('Service returns')


def pours():
    """Tropical runoff on the individual precast strips. The lower edge
    takes the most mud. The unquenched ramp stays dry."""
    for i in range(3):
        m=bpy.data.materials['Pad.G.Beton'+str(i)]
        n=Shader(m)
        pt=n.here(-2238,-915)
        xyz=n.node('SeparateXYZ',-1995,-427,'Invert level')
        n.lk(pt,xyz.inputs[0])
        h=n.op(-1737,-433,'SUBTRACT',xyz.outputs[2],G)
        stain_coord=n.vec(-1958,-981,'MULTIPLY',pt,(.055,1.81,.08))
        streak=n.noise(-1710,-984,stain_coord,.95,3.54,.67,'Drainage').outputs[0]
        run=n.remap(-1499,-999,streak,.34,.7,.99,.49,'Mineral traces')
        dirt=n.noise(-1986,-1413,pt,.81,4.16,.69,'Spatter').outputs[0]
        height=n.remap(-1420,-1226,dirt,.3,.7,-.31,.74)
        spatter=n.op(-1254,-477,'ADD',h,height)
        factor=n.remap(-985,-593,spatter,.39,1.92,.032,1.,'Damp foot')
        patina=n.mix(-696,-439,.56,pigment(n,'Base Color','AA9980'),run,'','MULTIPLY')
        grade=n.mix(-388,-470,factor,'484334',patina)
        chalk=n.remap(-767,-959,dirt,.30,.75,.62,1.1)
        grain=n.mix(-149,-782,.66,grade,chalk,'','MULTIPLY')
        n.to(formwork(n,grain,pt,dirt),'Base Color')
        n.to(n.remap(-559,-1167,dirt,.35,.74,.64,.93),'Roughness')
        n.p.inputs['Specular IOR Level'].default_value=.27
    # The vertical faces under the concrete arcade sit well in shadow.
    m=bpy.data.materials['Pad.G.Apron']
    n=Shader(m)
    p=n.here(-1798,-966)
    streak=n.vec(-1544,-1023,'MULTIPLY',p,(.73,.81,.062))
    streak=n.noise(-1271,-1003,streak,2.11,3.1,.64,'Downwash').outputs[0]
    scale=n.remap(-934,-791,streak,.23,.72,.55,1.05)
    n.to(n.mix(-632,-535,.58,pigment(n,'Base Color','9A9682'),scale,'','MULTIPLY'),'Base Color')


def arcade(k):
    # The east and west end slabs share these two meshes. Allow clearance
    # at y=9 and y=43 so the faces don't coincide with the poured returns.
    for label in ('Pad.G.Canopy','Pad.G.Recess'):
        me=b.obj(label).data
        for pt in me.vertices:
            pt.co.y=(17.-.055)*(1. if pt.co.y>0. else -1.)
        me.update()
    f=s._Steel(k,b.GROUND)
    rng=Random(SEED_ARCADE)
    U=rng.uniform
    tar=finish(k,'Coal tar','47463D','211F1E',1.71,5.2,.019,.61)
    rain=finish(k,'Rusting drip line','826647','453727',.94,7,.018)
    pipe=k.mat('Dull aluminium','958F82',.66,.61)
    dull=finish(k,'Salt corrosion','9DA194','626969',1.21,7,.013)
    flake=finish(k,'Spalling','AC9A83','736750',2.6,10.,.009)
    white=k.mat('Steam grey','C2BBAE',.29,.63)
    for side in (1.,-1.):
        def box(x,y,h,w,l,t,m):
            solid(f,(side*x,y,G+h),(w,l,t),m)
        # Canted steel gutter and blade along the exposed eave of the recess.
        box(63.09,26.,9.44,.212,34.25,.194,dull)
        box(62.98,26.,9.192,.16,33.98,.097,tar)
        for j in range(7):
            y=9.+j*34./6.
            box(62.35,y,.41,.81,.84,.82,flake)
            box(62.35,y,.832,.91,.91,.12,dull)
            box(62.34,y,8.93,.85,1.15,.55,flake)
            box(62.42,y,9.217,1.,1.29,.084,tar)
            if j in (0,3,6):
                x=62.93*side
                y1=y+(.19 if j>0 else -.13)
                f.member((x,y1,G+.53),(x,y1,G+9.46),.243,pipe,sides=9)
                f.member((x,y1,G+.61),(x+side*.52,y1,G+.14),.266,rain,sides=9)
                for h in (1.5,4.7,8.39):
                    box(62.76,y1,h,.58,.36,.12,tar)
                box(63.6,y1,.06,1.06,1.62,.141,tar)
            if j==6:continue
            box(59.5,y+.66,.15,5.4,.35,.36,dull)
            box(58.1,y+2.718,8.94,.38,4.61,.44,pipe)
            box(61.2,y+2.841,9.074,1.,2.43,.14,tar)
            box(61.2,y+2.841,8.936,.38,1.77,.16,white)
            # Louver motors and asymmetric cabinets on the rear wall.
            box(51.4,y+.59,3.14,.59,.57,6.29,dull)
            box(51.31,y+2.8,6.19,.81,5.3,.57,tar)
            if j%2==0 or j==5:
                w=U(.86,1.62)
                box(52.,y+1.7,1.41,.82,w,2.82,pipe)
                box(52.5,y+1.7,2.82,.71,w+.14,.16,tar)
                box(52.36,y+1.7,1.71,.28,w*.66,.66,white)
            # Valve risers inside the eastern storage arcade.
            if side>0 and j in (1,2,4):
                for p in range(4):
                    x=55.4+1.3*(j==2)
                    u=y+1.51+p*.921
                    h=U(3.24,4.79)
                    f.member((x,u,G+.24),(x,u,G+h),.58,pipe if p%2 else dull,sides=10)
                    f.member((x,u,G+h),(x-2.,u,G+h),.22,rain,sides=8)
                    f.member((x,u,G+1.18),(x,u,G+1.33),.75,tar,sides=10)
                box(x,y+2.88,.22,1.16,4.51,.47,flake)
                box(x+.41,y+2.93,1.15,.16,4.61,.12,white)
        # Floor edge and external seals below the mound. The reference
        # exposes a narrow dark strip here, then the inside face of the fence.
        box(65.1,26.,.084,.47,34.7,.086,rain)
        for y in (11.3,12.9,23.6,31.7,42.):
            box(64.2,y,.64,.19,.19,1.32,tar)
            box(64.2,y,1.22,.214,.213,.27,dull)
        for h in (6.41,7.21,7.62):
            box(52.39,26.,h,.33,32.93,.27,pipe)
    # Stains at the toe and on either side of the stairs. A ragged seam
    # runs down the joins of the concrete strips, cut short of the traffic.
    for y in (-41.,-33.,-19.,-10.5,-6.33,.3,5.66,46.,54.,59.,72.):
        x0=AX
        y1=y if y>=9. else (SY+(y-(14.-b.HARDSTAND[1]*.5))*(9.-SY)/(9.-14.+b.HARDSTAND[1]*.5))
        if y>43.:y1=43.+(y-43.)*56./(14.+b.HARDSTAND[1]/2-43.)
        d=U(.016,.07)
        a=V((x0,y,Z+.009))
        p=V((79.,y1,G+.012))
        if abs(y+10.5)<.2 or abs(y-54.)<.2:
            f.member(a,p,.104,tar,.058)
        else:
            f.member(a.lerp(p,U(.04,.34)),a.lerp(p,U(.78,.991)),d,rain,.025)
    f.flush('Arcade')


def alignment_house(k):
    """Keep all six existing ports and the optical axis over the median.
    Salt weathering on the return, replacement screen and a shallow shade
    over the sunny end, following the service huts in L01 and L04."""
    x,y,z=b.AZIMUTH_HOUSE
    f=s._Steel(k,b.CAPE)
    wall=finish(k,'Lime wash','C3BDAE','868574',.36,4.,.011,.79)
    trim=k.mat('Mullions','86877C',.46,.59)
    brown=k.mat('Dry oxide','645949',.16,.81)
    rubber=k.mat('Outlet','40443E',.27,.71)
    slate=k.mat('Screen','4E575A',.17,.36)
    pale=k.mat('Replacement flashing','ABA692',.17,.56)
    part('Azimuth building').data.materials[0]=wall
    n=Shader(wall)
    xyz=n.node('SeparateXYZ',-1575,-710,'Elevation')
    n.lk(n.here(-1798,-647),xyz.inputs[0])
    foot=n.remap(-1215,-789,xyz.outputs[2],z-1.71,z-.73,.07,1.)
    n.to(n.mix(-887,-633,foot,'63594C',pigment(n,'Base Color','ACA697'),'Damp sill'),'Base Color')
    for i in range(6):
        yy=y-4.+i*1.57
        if i in (1,3,4):
            solid(f,(x+4.31,yy,z+.56),(.057,1.33,1.24),slate if i!=4 else rubber)
            solid(f,(x+4.349,yy,z+.34),(.094,1.39,.089),trim)
        if i==5:
            for h in (.16,.46,.76,1.06):
                solid(f,(x+4.366,yy,z+h),(.22,1.39,.11),trim)
    for h in (-.16,1.42):
        solid(f,(x+4.36,y,z+h),(.48,10.1,.143),brown if h<0 else trim)
    solid(f,(x+4.46,y-1.99,z+1.712),(.99,6.41,.126),pale)
    for d in (-4.91,-1.87,1.01):
        f.member((x+4.244,y+d,z+.982),(x+4.91,y+d,z+1.69),.109,brown)
    for d in (-5.52,5.37):
        f.member((x+4.19,y+d,z-2.209),(x+4.19,y+d,z+2.33),.195,trim)
        solid(f,(x+4.19,y+d,z+2.32),(.43,.42,.32),rubber)
    # Shade ports on the south end, a capped tube and a shallow weather hood.
    solid(f,(x+1.48,y-6.1,z+.224),(2.16,.246,2.88),trim)
    solid(f,(x+1.48,y-6.24,z+.706),(1.73,.098,.91),rubber)
    for h in (.49,.78,1.07):
        solid(f,(x+1.46,y-6.34,z+h),(1.79,.25,.11),trim)
    solid(f,(x+2.44,y+2.8,z+2.459),(1.71,2.33,.42),trim)
    solid(f,(x+2.42,y+2.8,z+2.716),(1.86,2.61,.134),pale)
    for dx,h in ((1.62,2.91),(2.22,3.32)):
        f.member((x+dx,y-4.82,z+2.29),(x+dx,y-4.82,z+h),.232,brown,sides=6)
        solid(f,(x+dx,y-4.82,z+h),(.29,.32,.139),trim)
    f.flush('Alignment hut')


def boundary(k):
    """Two reinforced bays and a tensioned return of the existing fence.
    The right-hand transfer trunk is on a different line farther in."""
    f=s._Steel(k,b.CAPE)
    stain=k.mat('Fenced run','62675F',.37,.67)
    dark=k.mat('Strap','47443C',.45,.69)
    grey=k.mat('Socket','8C897D',.12,.73)
    x=457.*1.022
    span=x*(sqrt(2.)-1.)
    def post(i,h):
        return V((x,span*(1.-i*2./65.),G+h))
    for i in (39,56,64):
        a,c=post(i,0.),post(i+1,0.)
        for t in (0.,1.):
            p=a.lerp(c,t)
            f.member(p,p+V((0.,0.,2.06)),.149,stain,sides=6)
            f.member(p,p+V((0.,0.,.37)),.267,grey)
        f.member(post(i,.26),post(i+1,1.87),.108,stain)
        if i==64:f.member(post(i,1.79),post(i+1,.22),.098,stain)
    # Re-lashed lower cable on the two more exposed lengths. Slack
    # confined to each span between the original steel posts.
    for i in (*range(34,43),*range(52,65)):
        p=post(i,.69)
        for j in range(1,4):
            u=j/3.
            q=post(i+u,.69-(.143 if i not in (37,61) else .294)*4.*u*(1.-u))
            f.member(p,q,.053,stain)
            p=q
    a=V((80.,50.8,G+1.1))
    end=V((b.TANKS[1][0]-6.54,b.TANKS[1][1]-7.54,G+1.1))
    d=(end-a).normalized()
    v=V((0.,0.,1.))
    for j,span in ((3.7,1.84),(8.2,.73),(17.48,2.86),(23.74,2.16),(24.52,.68)):
        p=a.lerp(end,j/45.)-V((.61,0.,0.))
        f.member(p-d*span*.5,p+d*span*.5,.732,stain,sides=8)
        for sgn in (1.,-1.):
            q=p+d*sgn*span*.43
            f.member(q-d*.077,q+d*.072,.811,dark,sides=8)
        if j in (3.7,23.74):
            f.member(p-v*1.125,p+v*1.2,.39,stain,sides=6)
            f.member(p+v*1.17,p+v*1.35,.714,grey,sides=8)
            solid(f,(p.x-1.1,p.y+.21,G+.79),(1.0,1.6,1.58),grey)
            solid(f,(p.x-1.11,p.y+.21,G+1.65),(1.16,1.68,.151),dark)
    f.flush('Fence end')


def station_back(k):
    """Ground side of the 120 degree camera bank. The optics stay on
    their five surveyed axes. Vary only the sunshields and instrument
    cases that grew around them, with boots to the shared cable duct."""
    f=s._Steel(k,b.CAPE)
    black=k.mat('Sleeves','343739',.08,.69)
    tan=finish(k,'Worn phenolic','9D865A','645C4C',1.9,4,.006)
    blue=finish(k,'Slate cabinet','747C79','555D60',.65,4,.005)
    chalk=finish(k,'Cowl','ACA898','898A7D',.99,5,.008)
    angle=radians(METRIC_SITES[2])
    x,y=sin(angle),cos(angle)
    def p(r,d,h):
        return V((x*r-y*d,y*r+x*d,G+h))
    def chest(r,d,h,length,width,height,m):
        f.member(p(r-length*.5,d,h),p(r+length*.5,d,h),width,m,height)
    f.member(p(399.04,-12.43,.59),p(399.04,10.96,.59),.41,blue,.46)
    # One old span of conduit has been recoated.
    for u,v in ((-12.26,-10.12),(-10.08,-8.85),(-4.33,2.7),(2.77,5.)):
        f.member(p(399.27,u,.653),p(399.27,v,.653),.089,black,.18)
    for i,(dx,ht,shade) in enumerate(((-10.,.97,blue),(-5.,1.37,tan),
                               (0.,1.95,blue),(5.,1.02,chalk),(10.,1.6,blue))):
        # Compact service boxes with backs at different stand-offs.
        d=dx+(-.94,.63,1.,-1.41,.41)[i]
        r=398.23+(i%3)*.141
        reach=(1.24,1.73,1.18,.74,1.54)[i]
        chest(r,d,.27+ht*.5,.77,reach,ht,shade)
        chest(r,d,.30+ht,.93,reach+.129,.12,black)
        if i in (0,1,4):
            chest(r+.376,d,.21+ht*.69,.064,reach-.17,.286,black)
            chest(r+.415,d,.206+ht*.679,.056,reach-.22,.062,chalk)
        if i in (0,3):
            chest(396.26,dx,2.501,1.91,1.81,.112,shade)
            chest(397.15,dx,2.29,.13,1.79,.324,shade)
        if i==1:
            chest(396.98,dx,1.99,.42,1.43,.763,blue)
            chest(397.2,dx,2.01,.065,1.06,.426,black)
        # Back of the head drops to a strain relief, then to a hanging loop.
        a=q=p(397.08,dx-.22,2.07)
        m=p(397.51,dx-.184,1.)
        b1=p(r-.2,d,.37+.68*ht)
        for j in range(5):
            t=(j+1)/5
            dest=q.lerp(m,t).lerp(m.lerp(b1,t),t)
            f.member(a,dest,.103,black)
            a=dest
    # Keep one end of the rack bare. A pair of high instrument conduits
    # and canvas-clad termination covers are grouped by the large locker.
    for d,h in ((-12.94,2.74),(-11.98,2.36)):
        f.member(p(400.38,d,.39),p(400.38,d,h),.18,black)
        f.member(p(400.52,d,h),p(399.58,d,h),.266,tan)
    for d in (-11.5,-6.87,-3.43,1.74,8.94):
        f.member(p(399.07,d,.17),p(399.07,d,.98),.136,blue)
    # Sheltered compressor by the E cabin. The roof deck is above eye
    # height, so only the short edge of the replacement sheets is seen.
    x,y,z=b.CABINS[-1]
    for a in (-10.94,-2.24,9.8):
        solid(f,(x+4.22,y+a,z+.04),(.36,.22,3.87),blue)
    solid(f,(x+4.73,y-3.4,z+1.673),(1.56,4.14,.171),blue)
    for d in (-5.21,-1.63):
        f.member((x+4.19,y+d,z+.52),(x+5.38,y+d,z+1.621),.138,tan)
    solid(f,(x+5.1,y+8.3,G+.26),(2.36,4.15,.32),blue)
    solid(f,(x+5.1,y+8.3,G+1.342),(1.87,3.38,1.867),chalk)
    solid(f,(x+5.1,y+8.3,G+2.314),(2.13,3.55,.136),blue)
    for j in range(4):
        solid(f,(x+6.03,y+8.52,G+1.19+.255*j),(.117,2.32,.136),black)
    for dx,dy,h in ((4.17,10.76,4.49),(4.65,10.14,3.08)):
        f.member((x+dx,y+dy,G+.35),(x+dx,y+dy,G+h),.164,blue,sides=6)
        f.member((x+dx,y+dy,G+h),(x+dx,y+dy-.95,G+h),.222,tan,sides=6)
    # Small rooftop flue, cable trunk and tarred repair wrapped over fascia.
    solid(f,(x+1.05,y-8.18,z+2.58),(1.78,2.74,1.14),blue)
    solid(f,(x+1.05,y-8.18,z+3.21),(1.97,2.88,.17),chalk)
    solid(f,(x+3.94,y-.86,z+2.017),(.59,3.62,.26),tan)
    solid(f,(x+1.08,y+1.47,z+2.35),(.79,8.48,.51),black)
    for d in (-8.52,-7.97,-7.42):
        solid(f,(x+1.97,y+d,z+2.61),(.049,.31,.65),black)
    f.flush('Instrumentation')


def siding_wear(k):
    """Keep a yellow silhouette under the brown bank, but knock down
    the brilliant, uniform leading surface. Weathering follows the rolled
    plates to a dark iron wash at the low end."""
    m=bpy.data.materials['Pad.G.Bare primer']
    n=Shader(m)
    loc=n.here(-2210,-1670)
    xyz=n.node('SeparateXYZ',-1990,-1420,'Fall')
    n.lk(loc,xyz.inputs[0])
    y=n.op(-1740,-1470,'SUBTRACT',xyz.outputs[1],150.-b.WEDGE[0]*.5)
    band=n.op(-1509,-1460,'DIVIDE',y,b.WEDGE[0]/SPARE_BAYS)
    index=n.op(-1310,-1440,'FLOOR',band,0.)
    patch=n.node('TexWhiteNoise',-1117,-1440,'Individual plate')
    patch.noise_dimensions='1D'
    n.lk(index,patch.inputs['W'])
    gain=n.remap(-913,-1410,patch.outputs[0],0.,1.,.63,1.1)
    p=n.vec(-1990,-1845,'MULTIPLY',loc,(.36,.42,.32))
    grit=n.noise(-1740,-1877,p,.83,5.6,.74,'Flakes').outputs[0]
    wear=n.remap(-1430,-1914,grit,.35,.71,-1.41,1.78)
    ht=n.op(-1210,-1908,'ADD',xyz.outputs[2],wear)
    mask=n.remap(-932,-1785,ht,G+1.5,G+4.36,.25,1.)
    primer=n.mix(-693,-1722,1.,pigment(n,'Base Color','CAA54E'),gain,'Oxidized sheets','MULTIPLY')
    n.to(n.mix(-471,-1678,mask,'63543B',primer,'Washed feet'),'Base Color')
    n.p.inputs['Metallic'].default_value=.11
    n.p.inputs['Specular IOR Level'].default_value=.26
    n=Shader(bpy.data.materials['Pad.G.Ochre truss'])
    n.p.inputs['Base Color'].default_value=s._rgba('8D692E')
    n.p.inputs['Roughness'].default_value=.71

    # Make only the white insulating jacket on the northeast feed less
    # reflective. Shared Cape.Enamel also covers the two cryogenic spheres.
    me=part('Site.Enamel').data
    m=finish(k,'Old lagging','B6B3A6','898474',.26,2,.01,.62)
    me.materials.append(m)
    for poly in me.polygons:
        x,y,z=poly.center
        if x>70. and y>40. and z<G+1.55:
            poly.material_index=len(me.materials)-1
    me.update()


def spare(k):
    """Expose plate laps and the uncoated primer beneath early sun.
    Details are local to the shared rail car parked on the curved siding."""
    parent=b.obj('Pad.G.Spare')
    f=s._Steel(k,parent)
    ochre=k.mat('Zinc yellow wear','AF8344',.28,.59)
    truss=k.mat('Faded yellow','CA9B3F',.23,.47)
    shadow=k.mat('Weld shadow','76532D',.57,.51)
    dark=k.mat('Steel guide','3D3832',.65,.48)
    coating=bpy.data.materials['Pad.G.Bare primer']
    n=Shader(coating)
    mark=n.vec(-1784,-826,'MULTIPLY',n.here(-2016,-703),(.054,.89,.12))
    rust=n.noise(-1502,-789,mark,1.1,5.8,.67,'Weathered primer').outputs[0]
    mix=n.remap(-1121,-631,rust,.268,.68,0.,.96)
    n.to(n.mix(-657,-716,mix,'90682C','D1AA55'),'Base Color')
    n.to(n.remap(-812,-1155,rust,.31,.66,.84,.59),'Roughness')
    curve=s.PAD_DEFLECTOR_PROFILE
    w=b.WEDGE[0]
    for side in (-1.,1.):
        for j in (2,4,6,7,8):
            y,h=curve[j]
            f.member((-w/2,side*y,h+.016),(w/2,side*y,h+.016),.093,shadow,.071)
        for j in range(SPARE_BAYS+1):
            x=(w-.062)*(j/SPARE_BAYS-.5)
            for (y0,z0),(y1,z1) in zip(curve,curve[1:]):
                edge=j==0 or j==SPARE_BAYS
                f.member((x,y0*side,z0+.015),(x,y1*side,z1+.015),
                         .211 if edge else .081,shadow,.068)
        # Side pin plates, carriage rests and unpainted bogie ends.
        for x in (-7.47,7.47):
            for y in (1.45,6.48,9.16,13.2):
                solid(f,(x,y*side,.72),(.31,.63,.59),ochre)
                f.member((x,y*side,.72),(x*1.029,y*side,.72),.26,dark,sides=8)
            f.member((x,side*4.31,5.1),(x,side*1.46,.79),.18,truss)
            f.member((x,side*12.45,1.43),(x,side*9.16,.71),.135,shadow)
            solid(f,(x,side*15.38,.69),(.37,.35,.78),dark)
    f.flush('Panel laps')


def transfer_line(k):
    """Collars, expansion shoes and low valve boxes on the straight pair of
    north-east feeds. Keep the white pipe itself, surveyed sphere & plinth."""
    f=s._Steel(k,b.CAPE)
    x,y,r=b.TANKS[1]
    v=V((80.,50.8,G+1.1))
    end=V((x-6.54,y-7.54,G+1.1))
    d=(end-v).normalized()
    tin=k.mat('Flanges','92968E',.61,.46)
    steel=k.mat('Thermal grey','5C5E59',.39,.61)
    insulation=k.mat('Mastic','B5B09F',.01,.76)
    for i in range(1,46):
        p=v.lerp(end,(i-.43)/45.)-V((.61,0.,0.))
        f.member(p-d*.072,p+d*.072,.689,tin,sides=10)
        if i not in SHOES: continue
        p=v.lerp(end,i/45.)
        solid(f,(p.x,p.y,G+.175),(3.46,1.73,.34),steel)
        for side,diam in ((-.61,.62),(.61,.32)):
            a=p+V((side,0.,0.))
            f.member(a-d*.61,a+d*.63,diam+.114,insulation,sides=10)
            for t in (-.64,.68):
                f.member(a+d*t,a+d*(t+.12),diam+.19,steel,sides=10)
        f.member(p,p+V((0.,0.,1.17)),.27,tin,sides=8)
        solid(f,(p.x,p.y,G+2.23),(.58,.23,.17),steel)
        solid(f,(p.x+1.32,p.y,G+.61),(.73,.88,1.12),insulation)
    # Lapped galvanized jackets straddle the expansion joints. Feet and
    # isolators stay below the feed so the only tall silhouette is the spare.
    cross=V((d.y,-d.x,0.))
    up=V((0.,0.,1.))
    joint=finish(k,'Jacket','86847C','494D45',1.6,6,.015,.53)
    for i,length in JACKETS:
        base=v.lerp(end,i/45.)-.61*V((1.,0.,0.))
        def point(u,w,h): return base+d*u+cross*w+up*h
        f.member(point(-length-1.,0.,-1.03),point(length+1.,0.,-1.03),2.82,steel,.22)
        f.member(point(-length,0.,0.),point(length,0.,0.),.844,joint,sides=12)
        for t in (-.95,-.68,.14,.92):
            u=t*length
            f.member(point(u-.048,0.,0.),point(u+.048,0.,0.),.91,tin,sides=12)
        for t in (-.81,.74):
            u=length*t
            f.member(point(u,-.03,-.86),point(u,-.03,-.32),.68,insulation)
            f.member(point(u-.23,0.,-.89),point(u+.23,0.,-.89),1.03,tin,.1)
        f.member(point(-.42,.2,.88),point(.72,.2,.88),.87,steel,.73)
        f.member(point(-.51,.2,1.27),point(.79,.2,1.27),.98,tin,.095)
        f.member(point(.28,.23,.31),point(.28,.23,.56),.19,tin,sides=8)
        if i==JACKETS[0][0]:
            # Short dogleg of instrument line, back to the terminal.
            a=point(.21,.56,.82)
            b1=point(.21,.85,.82)
            c=point(.21,.85,-.28)
            for p,q in ((a,b1),(b1,c),(c,point(-length,.85,-.28))):
                f.member(p,q,.113,steel,sides=8)
            f.member(point(-length,.85,-.28),point(-length,.85,-.94),.11,steel,sides=8)
        else:
            f.member(point(-.68,.42,.04),point(-.68,.42,1.02),.26,steel,sides=9)
            f.member(point(-.68,.42,.98),point(-.68,.42,1.11),.61,joint,sides=10)
    f.flush('Transfer line')


def cabin_glazing(k):
    f=s._Steel(k,b.CAPE)
    rng=Random(SEED_GLASS)
    wall=bpy.data.materials['SITE_Cape.Painted panels']
    glass=[k.mat('Insect screen '+str(j),c,.23,.32) for j,c in enumerate(
           ('394446','505451','646964','555D59'))]
    trim=k.mat('Sash steel','888781',.26,.49)
    tin=k.mat('Frame caps','A9A497',.14,.57)
    tar=k.mat('Rubber boots','4A4942',.36,.61)
    n=Shader(wall)
    pos=n.here(-1850,-805)
    sep=n.node('SeparateXYZ',-1610,-610,'')
    n.lk(pos,sep.inputs[0])
    streak=n.vec(-1609,-931,'MULTIPLY',pos,(1.77,3.1,.112))
    track=n.noise(-1356,-847,streak,1.,3.24,.68).outputs[0]
    bleach=n.remap(-920,-665,track,.22,.72,.36,.853)
    patina=n.mix(-615,-539,.88,pigment(n,'Base Color','C1BAAB'),bleach,'','MULTIPLY')
    foot=n.remap(-1107,-379,sep.outputs[2],G+.39,G+1.64,.0,1.)
    n.to(n.mix(-276,-610,foot,'736958',patina),'Base Color')
    # The base has 6 openings through both sides of each cabin, with an
    # air-conditioning rack on each end of the roof. Dress the sight sides.
    for i,(x,y,z) in enumerate(b.CABINS):
        for j in range(6):
            Y=y-8.+3.*j
            t=x+4.054
            tint=glass[rng.choice((0,1,2,1,3))]
            solid(f,(t,Y,z+.5),(.041,1.19,1.21),tint)
            solid(f,(t+.039,Y,z+.482),(.093,1.38,.081),tin)
            solid(f,(t+.092,Y,z-.19),(.339,1.51,.068),trim)
            solid(f,(t+.129,Y,z+1.206),(.446,1.62,.078),tin)
            if (i+j)%3==1:
                for off in (.18,.36,.54,.72,.90,1.08):
                    solid(f,(t+.077,Y,z+off),(.117,1.29,.092),trim)
            elif j%2:
                solid(f,(t+.07,Y,z+.5),(.12,.073,1.28),trim)
            if j in (2,5):
                solid(f,(t+.233,Y,z-.47),(.51,1.21,.53),tin)
                solid(f,(t+.505,Y,z-.47),(.058,.82,.37),tar)
        for u in (-9.56,-3.5,2.47,8.63):
            solid(f,(x+4.072,y+u,z-.097),(.148,.158,3.65),trim)
        # Discoloured service ends with short risers and seal boots.
        for side in (-1,1):
            solid(f,(x+2.47,y+side*11.57,z+.18),(1.09,.24,1.44),trim)
            solid(f,(x+2.47,y+side*11.766,z+.18),(.77,.157,1.18),tar)
            for off in (-.42,-.18,.06,.3,.54):
                solid(f,(x+2.47,y+side*11.85,z+.18+off),(.79,.155,.105),tin)
        for u in (1.07,1.43):
            solid(f,(x+u,y+11.625,z-.477),(.128,.19,2.79),tar)
        solid(f,(x+3.064,y+9.09,z+2.395),(1.137,1.649,.573),trim)
        for u in (3.97,4.08):
            solid(f,(x+u,y,z-1.155),(.114,22.2,.096),trim)
    f.flush('Screened cabins')


def camera_cases(k):
    # All six banks, 4 sequential and a central metric head. Camera windows
    # look toward the pad. No exposed glass or burning lamps on this side.
    f=s._Steel(k,b.CAPE)
    trim=k.mat('Bellows','484B46',.29,.57)
    alloy=k.mat('Housings','ABADA3',.18,.61)
    cool=k.mat('Cool cases','7E898C',.36,.57)
    for idx,angle in enumerate(METRIC_SITES):
        x=sin(radians(angle))
        y=cos(radians(angle))
        def pt(r,d,h):
            return (x*r-y*d,y*r+x*d,G+h)
        # Narrow mounting clips on each landmark pole.
        for h in (1.65,8.2,20.2):
            f.member(pt(327.5,-7.8,h),pt(327.5,-7.8,h+.126),.354,cool,sides=8)
        if angle not in (-15.,120.,233.): continue
        for j in range(-2,3):
            d=5.*j
            f.member(pt(396.73,d,2.04),pt(397.03,d,2.04),.61,trim,.42)
            f.member(pt(397.02,d,2.065),pt(397.185,d,2.065),.49,cool,.36)
            f.member(pt(395.57,d,2.393),pt(396.73,d,2.393),1.41,alloy,.112)
            if j==0:
                f.member(pt(395.93,d,2.54),pt(396.74,d,2.54),.8,cool,.31)
                f.member(pt(396.67,d,1.91),pt(397.3,d,1.91),.34,alloy,sides=9)
            if j!=1:
                f.member(pt(398.55,d+.69,.23),pt(398.55,d+.69,1.41-.15*(j%3)),.72,
                         alloy if j==-1 else cool)
                f.member(pt(398.55,d+.69,1.41-.15*(j%3)),pt(398.55,d+.69,1.53-.15*(j%3)),.795,trim)
            for u in (-.49,.49):
                f.member(pt(396.26,d+u,1.89),pt(396.89,d+u,.49),.077,trim)
                f.member(pt(396.89,d+u,.49),pt(398.04,d+u,.48),.089,cool)
        # One ventilated instrument locker beside the camera bank.
        f.member(pt(398.77,-12.48,1.06),pt(400.41,-12.48,1.06),1.66,cool,2.02)
        f.member(pt(398.63,-12.48,2.12),pt(400.53,-12.48,2.12),1.78,alloy,.136)
        for h in (.49,.65,.81,.97):
            f.member(pt(400.21,-12.48,h),pt(400.49,-12.48,h),1.44,trim,.085)
    f.flush('Survey fittings')

# Tumbled shell and limestone armouring. A couple of small breaks in
# the bank have failed, leaving detached fragments in the shallows.


def armour_stone(rng):
    stone=Plant()
    U=rng.uniform
    n=rng.randrange(5,9)
    c=rng.choice([0,0,1,2,2,3,4])
    rings=[]
    twist=rng.uniform(-.35,.35)
    for j,(r,z) in enumerate(((.72,-.46),(1.,.05),(.62,.48))):
        pts=[]
        for u in range(n):
            t=tau*u/n+U(-.21,.19)+twist*j
            pts.append(radial(t,r*U(.8,1.23),z+U(-.18,.17))+V((j*.115,0.,0.)))
        rings.append(pts)
    for a,b1 in zip(rings,rings[1:]):
        for i in range(n):
            stone.leaf(c,a[i-1],a[i],b1[i],b1[i-1])
    for i in range(n):
        stone.leaf(c,rings[-1][i-1],rings[-1][i],V((.16,.02,.62)))
    stone.leaf(c,*reversed(rings[0]))
    return stone


def riprap(k,ground,waterline):
    rng=Random(SEED_RIPRAP)
    U=rng.uniform
    rocks=[]
    mats=[finish(k,'Bank stone %d'%i,h,l,3.,8,.028,.71) for i,(h,l) in enumerate((
          ('877762','524431'),('645B4A','332F25'),('BFAE8F','826D55'),
          ('84785C','474238'),('6D6248','423622')))]
    def add(d,r,w):
        x,y,z=coast(r,d,0)
        z=ground(x,y)
        size=U(.43,1.23)*w
        if z<S-.87*size: return
        # Most of the wet stone is below the sand.
        rocks.append((x,y,z+size*U(-.22,.04),size*U(.93,1.41),size*U(.58,1.19),size*U(.57,1.27)))
    for d,a in OUTFALLS:
        u=waterline(d)
        for side in (1,-1):
            for j in range(rng.randint(57,132)):
                t=u+rng.gauss(.18,1.66)
                w=(rng.random()**1.5+.15)*a*.9
                add(d+side*(a*2.12+abs(rng.gauss(0.,1.64))),t,w)
    for d,span,depth in SCALLOPS:
        for j in range(rng.randint(4,11)):
            c=rng.gauss(d,span*1.4)
            u=waterline(c)-U(-.23,6.5)
            if min(abs(c-p[0]) for p in OUTFALLS)<1.2:continue
            for i in range(rng.randint(12,43)):
                add(c+rng.gauss(0.,1.41),u+rng.gauss(0.,1.16),U(.043,.286))
    # A few larger stones break the profile. Avoid an even revetment.
    for d,w in ((-28.,.43),(9.,.41),(20.,.55),(64.,.49),(86.,.52),
                (118.,.31),(146.,.43),(202.,.51),(228.,.41),(235.,.48)):
        for _ in range(rng.randint(5,12)):
            a=rng.gauss(d,1.74)
            if min(abs(a-p[0]) for p in OUTFALLS)<1.28:continue
            add(a,waterline(a)-U(-.31,2.41),w*U(.61,1.29))
    sources=[armour_stone(rng).prototype(k,'Shellstone',mats) for _ in range(ROCK_COUNT)]
    scatter(k,'Scour stone',rocks,sources,0.)


def floodlights(k):
    """Protect the six shared poles, the weather vane and the measured
    sight lines. Daytime fittings only, no lights or emissive materials."""
    f=s._Steel(k,b.GROUND)
    grey=k.mat('Mast plugs','7C7B72',.43,.59)
    dull=k.mat('Clips','4B4D4E',.54,.58)
    for i,(x,y) in enumerate(b.POLES):
        h=Z+18.3
        t=atan2(-x,y)
        def p(a,r,c):
            return (x+a*cos(t)-r*sin(t),y+a*sin(t)+r*cos(t),c)
        for side in (-1,1):
            f.member(p(0,.04,h-1.11),p(1.19*side,.073,h),.074,dull)
        f.member(p(0,.12,Z+1.14),p(0,.12,h-.07),.063,dull,sides=6)
        for t0 in (3.1,7.81,12.79,16.43):
            f.member((x,y,Z+t0),(x,y,Z+t0+.104),.286,dull,sides=8)
        solid(f,(x+.28,y,Z+.79),(.36,.43,.82),grey)
        for q in (-.17,.17):
            solid(f,(x+.49,y+q,Z+.79),(.06,.04,.71),dull)
        solid(f,(x+.33,y,Z+1.23),(.5,.51,.087),dull)
    f.flush('Poles')


def dunes(ground,stems,collections):
    """Atlantic barrier across the narrow gap from the deck. Top out at
    saltbush height. Do not put any newly grown vegetation at the water lens."""
    rng=Random(SEED_DUNES)
    U=rng.uniform
    def clear(x,y):
        return (x-b.WATER[0])**2+(y-b.WATER[1])**2>88.**2
    for hulls in collections:
        for hull in hulls:
            x,y,z=hull[0]
            if x<868. or y<-1350. or y>-.19*x or not clear(x,y): continue
            for j,p in enumerate(hull[:8]):
                extent=U(1.11,2.12)
                stems.append((float(p[0]),float(p[1]),float(p[2])-.26,extent,extent*1.39,U(.37,1.51)))
    for j in range(DUNE_PATCHES):
        y=U(-1060.,-211.)
        x=1080.-.276*y-U(104.,246.)
        for i in range(rng.randint(8,46)):
            a=rng.gauss(x,9.)
            c=rng.gauss(y,18.51)
            z=ground(a,c)
            if z<S-.03 or not clear(a,c):continue
            w=U(.71,2.15)
            stems.append((a,c,z-.1,w,w*U(.82,1.81),w*U(.49,1.09)))


def road_joints():
    """Seat each diagonal bearer a little below the neighbour. Their
    projecting ends meet beneath the existing crown of each intersection."""
    for suffix,level in (('Sand',.064),('Service road',.1395)):
        me=part('Site.'+suffix).data
        for face in me.polygons:
            z=face.center.z
            if abs(z-G-level)>.0003 or len(face.vertices)!=4: continue
            x,y,_=face.center
            if abs(x)<250. or abs(y)<250.: continue
            for v in face.vertices:
                me.vertices[v].co.z-=.006
        me.update()
    me=part('Site.Service road').data
    for face in me.polygons:
        if len(face.vertices)!=16:continue
        if abs(face.center.z-G-.182)>.001:continue
        p=face.center
        # Soften the internal radius of the west service turn-in.
        if abs(p.x+100.)>.01 or abs(p.y+219.)>.01:continue
        for v in face.vertices:
            q=me.vertices[v].co
            if q.y>p.y and q.x<p.x:
                q.x=p.x+(q.x-p.x)*1.23
                q.y=p.y+(q.y-p.y)*1.23
    me.update()


def inside_curve(k):
    """Fanned concrete at the SW truck turn, a low crowned edge tapering
    into the two original road strips. The gravels collect in the lee."""
    n=Shader(cap_material('Service road'))
    # Edge wear in local coordinates of each approach. Scuffing is strongest
    # over the last 0.45 m of seal coat and fades before the intersection.
    p=n.here(-2940,-2085)
    ends=[]
    for i,(a,c,width,h) in enumerate(SHOULDERS[:2]):
        center=V((.5*(a[0]+c[0]),.5*(a[1]+c[1]),0.))
        d=V((c[0]-a[0],c[1]-a[1],0.))
        across=d.cross(V((0.,0.,1.))).normalized()
        pos=n.vec(-2650,-2085-500*i,'SUBTRACT',p,tuple(center))
        edge=[]
        for j,(vec,size) in enumerate(((d.normalized(),d.length/2.),(across,width/2.))):
            y=-2020-500*i-240*j
            dot=n.node('VectorMath',-2410,y,'Inside road')
            dot.operation='DOT_PRODUCT'
            dot.inputs[1].default_value=vec
            n.lk(pos,dot.inputs[0])
            v=n.node('Math',-2160,y,'')
            v.operation='ABSOLUTE'
            n.lk(dot.outputs[1],v.inputs[0])
            edge.append(n.op(-1950,y,'SUBTRACT',v.outputs[0],size))
        ends.append(n.op(-1720,-2150-500*i,'MAXIMUM',edge[0],edge[1]))
    distance=n.op(-1520,-2220,'MINIMUM',*ends)
    aggregate=n.noise(-2110,-1577,p,1.21,3.5,.62,'Crumbling asphalt').outputs[0]
    shift=n.remap(-1521,-1799,aggregate,.31,.62,-.38,.32)
    df=n.op(-1309,-2100,'ADD',distance,shift)
    edge=n.remap(-1070,-2103,df,-.65,.04,0.,.91)
    mask=n.remap(-1066,-1781,distance,.08,.59,1.,0.)
    grit=n.op(-835,-1874,'MULTIPLY',edge,mask)
    # The fork is surfaced across its full width. Fade the straight
    # shoulder mask where the two lanes actually merge.
    xy=n.node('SeparateXYZ',-1570,-3380,'Fork')
    n.lk(p,xy.inputs[0])
    clear=n.remap(-1280,-3380,xy.outputs[1],-145.,-138.,1.,0.)
    grit=n.op(-720,-2421,'MULTIPLY',grit,clear)
    dust=n.ramp(-875,-1618,aggregate,[(.24,'565349'),(.45,'706859'),(.73,'B3A482')],'Dust')
    worn=n.mix(-495,-1592,grit,pigment(n,'Base Color','6B645B'),dust)
    grain=n.noise(-1340,-3000,p,5.2,2.2,.66,'Shell flecks').outputs[0]
    breakup=n.remap(-963,-2474,grain,.23,.67,.56,1.21)
    n.to(n.mix(-233,-1718,.48,worn,breakup,'','MULTIPLY'),'Base Color')
    # An inside radius and a weathered cap over the old mitre.
    road=cap_material('Service road')
    curb=finish(k,'Gravel cheeks','9E8B68','59503C',1.76,6,.012)
    f=s._Steel(k,b.CAPE)
    t=-atan2(26.,100.)
    side=V((-cos(t),-sin(t),0.))
    axis=V((0.,1.,0.))
    start=V((-100.,-219.,G+.161))
    reach=(side+axis)/(1.+side.dot(axis))
    r=5.33
    pin=start+3.39*reach
    center=start+reach*(3.5+r)
    prev=None
    for i in range(27):
        u=i/26.
        a=-pi/2+u*(pi/2+t)
        normal=radial(a,1.,0.)
        p=center+normal*r
        p.z+=.003*sin(pi*u)
        q=p-normal*.62-V((0.,0.,.117))
        if i:
            s._ground_face(f,road,pin,p,prev[0])
            s._ground_face(f,curb,prev[0],p,q,prev[1])
        prev=p,q
    f.flush('Inside corner')

def service_fork(k):
    """Beneath the S3 port, the drive from the huts joins the ramp road.
    Radius both corners of the fork and roll a gravel shoulder down from the
    asphalt to grade. These two roads are at slightly different elevations."""
    f=s._Steel(k,b.CAPE)
    rng=Random(40691)
    U=rng.uniform
    ash=finish(k,'Cold patch','776F5D','514D45',.61,7.,.009,.82)
    sand=finish(k,'Banked grit','AD9B76','6D5F46',.78,5.,.019,.88)
    lime=finish(k,'Regraded edge','A29473','7F7153',1.2,9.,.021)
    bit=finish(k,'Sealant','4B4740','38372F',1.74,3.,.004)
    grey=finish(k,'Brake scuff','7C7770','5F5C55',.76,5.,.009)
    rubber=finish(k,'Ghost tyre','857E74','56554E',1.49,5.,.007)
    tin=k.mat('Marker','9D9B8B',.46,.51)
    seat=k.mat('Fine rust','725134',.2,.79)
    mat=cap_material('Service road')
    up=V((0.,0.,1.))
    def layer(a):
        return V((a[0],a[1],G))
    def face(m,*points):
        a,c,d=points[:3]
        s._ground_face(f,m,*(points if (c-a).cross(d-c).z>=0 else points[::-1]))
    def strip(point,tangent,a,c,offset,width,h,m,count,crumble=.28):
        normal=tangent.cross(up)
        prev=None
        drift=0.
        for j in range(count+1):
            u=j/count
            drift=.76*drift+U(-.052,.052)
            center=point+tangent*(a+(c-a)*u)+normal*(offset+drift)+up*h
            w=width*U(1.-crumble,1.+crumble)*min(1.,.16+10.*u,.12+9.*(1.-u))
            left,right=center-normal*w,center+normal*w
            if prev:face(m,prev[0],left,right,prev[1])
            prev=left,right

    a=layer(SHOULDERS[1][1])
    d=(a-layer(SHOULDERS[1][0])).normalized()
    u0=layer((-52.,-192.))
    u1=layer((-86.,-78.))
    t=(u1-u0).normalized()
    n=t.cross(up)
    r=d.cross(up)
    pin=a+.36*d
    # Pin the inside and outside tangents to both edges of the seal coat.
    # The wedge of gravel inside the fork is worn through at its nose.
    def turn(sign,run,span):
        q=a+sign*3.5*r
        h=(u0-2.5*n-q).cross(t).z/d.cross(t).z
        tip=q+d*h
        p0=tip-d*run
        p1=tip-sign*t*span
        back=pin+up*.158
        prev=None
        for j in range(21):
            u=j/20.
            p=p0.lerp(tip,u).lerp(tip.lerp(p1,u),u)
            direction=(tip-p0).lerp(p1-tip,u).normalized()
            norm=direction.cross(up)*sign
            # One connected fillet under both worn inside corners.
            lip=p+up*(.158-.019*u)
            shoulder=lip+.21*norm-up*.034
            foot=p+U(.69,1.036)*norm+up*.017
            if prev:
                face(mat,back,prev[0],lip)
                face(ash,prev[0],prev[1],shoulder,lip)
                face(sand if j not in (2,5,6,12,13) else lime,prev[1],prev[2],foot,shoulder)
            prev=lip,shoulder,foot
        face(mat,back,p0+up*.158,p0-sign*r*.27+up*.157)
        face(mat,back,p1+up*.139,p1+n*.28+up*.14)
        return (p1-u0).dot(t)
    gap=(turn(1.,9.21,10.57),turn(-1.,13.6,10.32))

    # Loose spoil and a broken skin of re-applied tar. Give the ground-level
    # sides full contact with the exposed 13 cm of the pavement.
    for side in (-1,1):
        spans=[(12.,104.)] if side>0 else [(12.,gap[0]),(gap[1],110.)]
        for start,end in spans:
            prev=None
            for j in range(int(end-start)+1):
                y=start+(end-start)*j/int(end-start)
                p=u0+t*y+side*n*2.5
                lip=p-side*n*.065+up*.133
                grit=p+side*n*U(.23,.59)+up*U(.051,.093)
                lo=p+side*n*U(.637,1.44)-up*.008
                if prev:
                    face(sand,prev[0],lip,grit,prev[1])
                    face(lime if rng.random()<.15 else sand,prev[1],grit,lo,prev[2])
                prev=lip,grit,lo
        for i in range(5):
            y=U(21.,87.)
            strip(u0,t,y,y+U(3.2,14.6),side*U(.86,1.06),U(.061,.148),.136+i*.001,rubber,9)
        # Grass advances on the verge except where wheels leave the pavement.
        for y in (28.,37.,61.,83.,94.):
            if side<0 and gap[0]<y<gap[1]:continue
            strip(u0,t,y,y+U(2.4,7.),side*2.421,U(.09,.28),.137,sand,11,.62)

    # Replaced strips of seal coat and saw cuts across the lanes. Laid on
    # the crowned surfaces, with a 25 mm overlap where materials meet.
    for point,axis,h,radius,spans in (
            (u0,t,.131,2.5,[(25.6,29.8,-2.31,.32),(47.2,51.72,.51,2.49),
                              (80.6,86.2,-1.9,1.1),(94.4,102.,-.71,2.31)]),
            (a,d,.149,3.5,[(-63.,-51.1,-3.24,.41),(-28.31,-24.13,.39,3.47)])):
        norm=axis.cross(up)
        def pt(y,x,z):
            return point+axis*y+norm*x+up*(h+z)
        for i,(y0,y1,x0,x1) in enumerate(spans):
            face(ash if i in (0,2) else grey,pt(y0,x0,.006),pt(y1+.28,x0,.006),
                 pt(y1,x1,.006),pt(y0+.09,x1,.006))
            edge=pt(y0+.017,x0,.008)
            for j in range(6):
                nxt=pt(y0+.09*(j+1)/6+U(-.066,.074),x0+(x1-x0)*(j+1)/6,.008)
                face(bit,edge,nxt,nxt-.056*axis,edge-.061*axis)
                edge=nxt
        for y in np.arange(spans[0][0]-1.,spans[-1][1]+1.,8.62):
            if point is u0 and 54.<y<81.:continue
            if point is a and y>-25.:continue
            end=U(-.35,1.)*radius if rng.random()<.41 else radius
            p,q=pt(y,-radius,.012),pt(y+U(-.37,.21),end,.012)
            face(bit,p,q,q+axis*.061,p+axis*.058)
    # Concrete witness posts either side of the buried conduit. A dented
    # access lid and its cable vanish into the grass. No signage.
    for i,(dist,shift) in enumerate(((36.,-4.48),(40.4,-4.14),(60.1,4.22),(93.4,-4.11))):
        p=u0+t*dist+n*shift
        h=U(.61,1.12)
        q=p+h*up+U(-.074,.026)*n
        f.member(p,q,.156,seat)
        f.member(q,q+up*.208,.175,tin)
        if i==0:
            f.member(p-up*.09,p+up*.145,1.23,ash,1.45)
            f.member(p+up*.142,p+up*.191,.86,bit,.89)
    # Low protection for the swale crossing. A raised cover a few metres
    # from the break in the two tyre furrows, tucked into yellow grass.
    for j,(x,y,w) in enumerate(((-74.63,-143.82,1.23),(-110.91,-225.1,2.48))):
        solid(f,(x,y,G+.087),(w,1.14,.223),ash)
        solid(f,(x,y-.09,G+.203),(.84*w,.71,.057),bit)
        for i in range(4):
            solid(f,(x,y-.31+.145*i,G+.227),(.81*w,.083,.043),grey)
        if j==0:
            for dx in (-.94,.89):
                f.member((x+dx,y+.16,G),(x+dx-.08,y+.16,G+.71),.105,seat)
                f.member((x+dx-.08,y+.16,G+.71),(x+dx-.09,y+.16,G+.91),.123,tin)
    f.flush('West junction')


def verge_contacts():
    """Ray queries on the existing verge and its little ramps. The joined
    parts here are all in the local coordinate system of Cape.Cape."""
    from mathutils.bvhtree import BVHTree
    verts,faces=[],[]
    names=('Cape.Site.Sand','Cape.Site.Service road','Cape.Site.Drain',
           'Cape.Site.Cut grass','SITE_Cape.Ragged shoulders','SITE_Cape.Swales',
           'SITE_Cape.Seal coats','SITE_Cape.Inside corner','SITE_Cape.West junction')
    for obj in b.CAPE.children:
        if not obj.name.startswith(names):continue
        start=len(verts)
        verts.extend(v.co.copy() for v in obj.data.vertices)
        faces.extend(tuple(i+start for i in face.vertices) for face in obj.data.polygons)
    tree=BVHTree.FromPolygons(verts,faces)
    def z(x,y):
        hit=tree.ray_cast((x,y,G+.33),(0.,0.,-1.),.71)[0]
        return hit.z if hit is not None else G-.011
    return z


def verge_stone(k,z_at):
    """Material shed at the edge of the paved access roads on the flat.
    Keep the light and dark aggregate local to the visible road margins."""
    rng=Random(SEED_ROADS+9)
    U=rng.uniform
    mats=[k.mat('Track stone '+str(i),c,rough=.87) for i,c in enumerate(
          ('83745A','796449','645747','97896D','A79474'))]
    stones=[]
    for a,c,width,h in (*SHOULDERS[:3],((-52.,-192.),(-86.,-78.),5.,.131)):
        p,q=V((*a,G)),V((*c,G))
        along=(q-p).normalized()
        side=(q-p).cross(V((0.,0.,1.))).normalized()
        for i in range(int((q-p).length*.8)):
            start=p.lerp(q,U(.043,.96))
            sign=rng.choice((-1,1))
            off=U(-.22,1.09)
            for j in range(rng.randint(4,22)):
                r=rng.gauss(off,.26)
                pos=start+along*rng.gauss(.0,1.12)+side*(width*.5+r)*sign
                pos.z=z_at(pos.x,pos.y)-.002
                if a[0]==-100. and pos.y>-139.:continue
                if a[0]==-52. and pos.z>G+.14:continue
                s=U(.03,.166)
                stones.append((*pos,s*1.41,s,s*U(.24,.61)))
    src=[armour_stone(rng).prototype(k,'Gravel chip',mats) for _ in range(ROCK_COUNT)]
    scatter(k,'Road chips',stones,src,0.)


def build():
    with b.active('SITE'):
        k=s._Kit('SITE_Cape')
        channels(k)
        trench(k)
        patches(k)
        buildings(k)
        ground,waterline=shape_bank(k)
        culverts(k,waterline)
        water()
        marsh(k,ground,waterline)
        fields()
        spoil()
        washout(k)
        swales(k)
        hammocks(k,ground)
        far_coast()
        canopy()
        parked_mss(k)
        park_apron(k)
        lagoon_skin(ground)
        spillways(k)
        pours()
        east_feed(k)
        arcade(k)
        spare(k)
        transfer_line(k)
        cabin_glazing(k)
        camera_cases(k)
        station_back(k)
        alignment_house(k)
        boundary(k)
        siding_wear(k)
        road_joints()
        inside_curve(k)
        service_fork(k)
        z_at=verge_contacts()
        clippings(k,z_at,ground)
        verge_stone(k,z_at)
        floodlights(k)
        riprap(k,ground,waterline)
