"""Gando, June 1973. Low Atlantic through the long lens, military side of 03.

Field coordinates throughout. The shade of the sea borrows the actual background
seen through the marine layer so the transition follows the lighting pass.

S2 sweeps from the southern bay across the wind to the northern headland.
The lowest visible water is already more than a kilometre offshore. Keep
the broken tops in that band, and sand and grass on the lip of the shelf.
The service tracks and plants are seated against the finished terrain.
"""
import math
from math import sin, cos, pi, radians, exp, sqrt
from random import Random
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import base
import shared

SEED = 37603
SAND_SEED, ROCK_SEED, SCRUB_SEED, SHOP_SEED = [SEED+i for i in range(4)]
P = 'COAST_'
R = shared.EARTH_RADIUS
L = base.LITTORAL
Z = base.SHOULDER_Z
PAD = base.PAD_Z
TX, SY, W, D = base.EAST_PAD
MIL = base.HANGARS
TRANSPORT = base.PARKED[-1]
# Locations in t,s space. Sea bank radii across / along the trades.
ROUGH_WATER = ((1690,2230,315,740),(2440,4260,480,1550),(3680,2960,620,1790))
LEE_LANES = ((1120,2280,56,460),(1480,2830,82,540),(2090,2680,94,870),
             (1960,3850,104,990),(2530,3500,58,1080),(3010,5750,133,1200),
             (3760,4180,124,1110))
SPINDRIFT = ((1380,2070,55,240),(1650,2610,69,406),(2070,3420,55,245),
             (1800,4220,73,490),(2700,2790,84,355))
# The apron pan sees much farther south than the original tripod. Rough
# reaches face the wind. Long quiet streaks of smoother water slip between.
ROUGH_WATER += ((1830,110,405,670),(1470,1210,230,690),(3100,1520,430,1310))
LEE_LANES += ((1510,-330,97,510),(2100,210,74,715),(1590,730,63,595),
              (2450,1080,104,968),(1980,1650,78,540),(1290,1450,68,450),
              (2820,2000,123,1120))
SOUTH_BANKS = ((1690,197,48,249),(2200,383,73,435),(1550,854,84,382),
               (1810,1420,62,303),(2460,1535,68,523))
# Channels run to the scarp, south of the concrete stand.
WASHES = ((1288,-.23,3.6),(1488,.34,5.1),(1645,-.26,4.0),(1890,.20,6.7))
ROCKS = ((239,1424,15,8),(342,1822,25,13))
# Service roads on opposite sides of the low wind-scoured trough.
ROADS = (((470,179),(820,183),(1317,182),(1490,191),(1691,190),(1810,202),
          (1910,203),(2100,226),(2150,244),(2234,253)),
         ((1558,195),(1600,235),(1738,305),(1852,320),(1980,292),(2140,280)))
PULL_OFFS = ((0,1360,1),(0,1536,-1),(0,1744,1),(1,1937,-1))
CAR_AT = PULL_OFFS[1]
CAR_YAW, CAR_AXLE, CAR_HALF_TRACK = radians(17.), 2.29, .686
TURNOUT_CHIPS = 65
BUSHES = ((210,1315,12,17),(221,1385,19,13),(174,1427,6,16),(218,1528,14,8),
          (253,1591,13,24),(212,1663,10,15),(301,1804,17,11),(221,1870,15,21),
          (368,2025,24,22))
BRUSH_PER_PATCH = (32,51,37,31,42,49,30,45,47)
ROCK_COUNT = 58
# Exposed sand and broken caliche in the scallops above the sea.
CREST_FANS = ((255,1346,8),(265,1401,8),(269,1520,13),(315,1613,12),(340,1650,9),
              (347,1719,7),(339,1766,11),(357,1874,17),(381,1960,14),(411,2062,8),
              (413,2094,11),(415,2149,16),(430,2237,17))
STONE_BEDS = (1388,1404,1414,1495,1536,1621,1701,1756,1809,1824,1911,1974,2022,2064)
FORE_SEED = SEED+5
HEARTS = ((171.1,1785.,3,.43),(188.5,1812.4,6,.51),
          (185.9,1810.2,3,.39),(168.6,1843.9,4,.44))
# Patches at the foot of S4. Centres, half-spans, number of fans, height.
SWATHS = ((166.8,1784,1.7,4.5,17,.19),(171.4,1789,4.7,1.4,27,.38),
          (181.8,1795,5.6,3.4,18,.22),(179.3,1802,1.9,2.8,24,.43),
          (168.1,1808,2.3,4.7,23,.23),(169.8,1813,3.2,2.7,31,.39),
          (185.3,1816,4.6,2.5,30,.31),(175.4,1822,6.1,4.9,32,.18),
          (167.6,1828,1.8,4.3,23,.15),(170.4,1838,3.1,3.1,21,.34),
          (169.6,1847,4.2,4.3,15,.19),(166.5,1853,1.3,2.9,17,.27),
          (175.9,1858,4.2,3.6,14,.31),(168.2,1869,2.3,5.1,16,.14))
MASTS = ((275,2143,10.3),(382,2235,16.4),(284,2347,12.6),(316,2422,13.7))
TANKS = ((410,2355,6.6,6.1),(432,2360,7.7,6.1),(417,2376,5.1,5.4))
# Longitudinal offsets, span, depth and height of the shaded service bays.
RETURNS = ((.26,9.2,3.2,3.3),(-.17,6.7,2.8,3.8),(.28,9.6,2.6,3.1),
           (.16,7.1,1.9,2.7),(-.29,13.3,3.2,3.3))
BAY_COUNT = (7,6,5,4,7)
REPAIRS = ((0,2),(0,8),(1,6))
NEW_DOORS = ((0,5),(2,4))
TYRE_ARCS = ((272,2217,13,.4,1.3),(278,2230,20,1.6,2.5),(258,2324,17,-1.6,.2))
WIND = radians(base.WIND_FROM-base.HEADING)
WAVE_SPEED = .48*base.WIND_SPEED
SWELL_SEED = SEED+4
CRESTS_PER_BANK, BREAKS_PER_STREAK = 182, 23
# The long-lens sector has finer sampling for the weather map. The other
# sectors only have to carry curvature beneath the surrounding land.
N_SEA_RINGS, N_FAR_SECTORS, N_PAN_SECTORS = 54, 26, 121
SEA_RADIUS = 43000.
HAZE_RANGE = (190.,9150.)      # camera distance at onset / complete fade
SEA_SKY_WEIGHT = .71           # clear component before the horizon fade
SEA_PALE = (.416,.516,.651,1.) # linear RGB transmission in shelter
SEA_ROUGH = (.214,.294,.414,1.)
SHELF_SLOPE = (.0115,.017)    # grades south and north of the basalt shoulder
N_SHORE_STRIPS = 57

def mix(a,b,f):
    return a+(b-a)*f

def ramp(a,b,x):
    return min(1.,max(0.,(x-a)/(b-a)))

def lerp_table(table,s):
    for (a,x),(b,y) in zip(table,table[1:]):
        if s<=b:
            return mix(x,y,ramp(a,b,s))
    return table[-1][1]

def rgb(c):
    return shared._linear(c) if isinstance(c,str) else c

class Surface:
    """Socket helpers for the few field-space materials."""
    def __init__(self, label, color, rough=.8, metal=0.):
        m = bpy.data.materials.new(P+label)
        m.use_nodes = True
        m.diffuse_color = rgb(color)
        self.mat, self.tree = m,m.node_tree
        self.bs = self.tree.nodes.get('Principled BSDF')
        self.out = self.tree.nodes.get('Material Output')
        self.set('Base Color',rgb(color))
        self.set('Roughness',rough)
        self.set('Metallic',metal)
    def put(self,v,target):
        if isinstance(v,bpy.types.NodeSocket):
            self.tree.links.new(v,target)
        else:
            target.default_value = rgb(v)
    def set(self,k,v):
        self.put(v,self.bs.inputs[k])
    def node(self,t,*args,op=None,label=''):
        n = self.tree.nodes.new('ShaderNode'+t)
        if op: n.operation = op
        if label: n.label = label
        for i,v in enumerate(args):
            self.put(v,n.inputs[i])
        return n
    def calc(self,op,*values):
        return self.node('Math',*values,op=op).outputs[0]
    def vec(self,op,*values):
        return self.node('VectorMath',*values,op=op).outputs[0]
    def map(self,x,a,b,c=0.,d=1.,smooth=True):
        n = self.node('MapRange',x,a,b,c,d)
        if smooth: n.interpolation_type = 'SMOOTHSTEP'
        return n.outputs[0]
    def blend(self,w,c1,c2):
        return self.node('MixRGB',w,c1,c2).outputs[0]
    def noise(self,v,scale,detail=2.,rough=.53):
        t = self.node('TexNoise',v)
        t.inputs['Scale'].default_value = scale
        t.inputs['Detail'].default_value = detail
        t.inputs['Roughness'].default_value = rough
        return t.outputs['Fac']
    def coords(self):
        return self.node('TexCoord').outputs['Object']
    def attr(self,name):
        n = self.node('Attribute')
        n.attribute_name = P+name
        return self.node('SeparateXYZ',n.outputs['Vector']).outputs

def paint(label,color,rough=.8,metal=0):
    return Surface(label,color,rough,metal).mat

class Batch:
    """Join related solid parts. Each assembly can be moved independently."""
    def __init__(self):
        self.v=[]; self.f=[]; self.slots={}; self.mi=[]; self.smooth=[]
    def add(self,verts,faces,m,smooth=False):
        i=len(self.v)
        self.v.extend(verts)
        self.f.extend(tuple(i+j for j in face) for face in faces)
        self.mi.extend([self.slots.setdefault(m,len(self.slots))]*len(faces))
        self.smooth.extend([smooth]*len(faces))
    def quad(self,p,m):
        self.add(p,[tuple(range(len(p)))],m)
    def box(self,c,size,m,ang=0):
        x,y,z=c
        a,b,h=(v*.5 for v in size)
        ca,sa=cos(ang),sin(ang)
        self.add([(x+ca*i-sa*j,y+ca*j+sa*i,z+k) for k in (-h,h)
                  for i,j in ((-a,-b),(a,-b),(a,b),(-a,b))],
                 [(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)],m)
    def tube(self,a,b,r,m,n=8,end=None):
        a,b=Vector(a),Vector(b)
        w=(b-a).normalized()
        u=w.orthogonal().normalized()
        v=w.cross(u)
        ring=[u*cos(pi*2*i/n)+v*sin(pi*2*i/n) for i in range(n)]
        self.add([tuple(k+j*rad) for k,rad in ((a,r),(b,r if end is None else end)) for j in ring],
                 [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]+
                 [tuple(reversed(range(n))),tuple(range(n,n*2))],m)
    def finish(self,label,loc=(0,0,0),ang=0):
        name=P+label
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.f)
        for m in self.slots: mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',self.mi)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        mesh.update()
        ob=bpy.data.objects.new(name,mesh)
        bpy.data.collections['COAST'].objects.link(ob)
        ob.parent=base.field()
        ob.location=loc
        ob.rotation_euler.z=ang
        return ob

def vector_attr(ob,name,values):
    a=ob.data.attributes.new(P+name,'FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',[x for row in values for x in row])

def sea_material():
    # Far range uses a tinted clear ray through to the actual horizon. No
    # emission or independent sky colour, even at the grazing tangent.
    s=Surface('Sea • wind and salt','#364957',.43)
    s.set('IOR',1.333)
    v=s.coords()
    dist=s.node('CameraData').outputs['View Distance']
    banks,lanes,spray=s.attr('gusts')
    # Rotate the coordinates into a wind-aligned basis and advect the crests.
    q=s.node('VectorRotate')
    q.rotation_type='Z_AXIS'
    q.inputs['Angle'].default_value=WIND
    s.put(v,q.inputs['Vector'])
    adv=s.node('VectorMath',q.outputs[0],op='ADD',label='Trade wind • metres')
    for f in (0,281):
        seconds=f/base.FPS
        adv.inputs[1].default_value=(0,seconds*WAVE_SPEED,.34*seconds)
        adv.inputs[1].keyframe_insert('default_value',frame=f)
    base.master(s.tree,linear=True)
    mul=lambda a,b:s.calc('MULTIPLY',a,b)
    add=lambda a,b:s.calc('ADD',a,b)
    wave=adv.outputs[0]
    # At grazing incidence a metre on the sea occupies 6–10 pixels across
    # the frame but less than a quarter pixel in depth. Short wind waves
    # primarily soften the reflection. The visible light/dark shapes come
    # from groups of waves and the longer, ragged wakes of gusts over them.
    def field(scale,octaves):
        return s.noise(s.vec('MULTIPLY',wave,scale),1.,octaves)
    chop=field((.12,.41,.59),1.8)
    swell=field((.0078,.039,.11),2.4)
    torn=field((.022,.019,.043),2.9)
    reach=field((.0037,.0019,.01),2.41)
    # Interference between the oblique Atlantic swell and short, steep
    # wind waves. Cross seas shorten the bright tops as they break.
    drift=s.vec('MULTIPLY',wave,(.0061,.024,.046))
    shift=s.vec('MULTIPLY',s.node('CombineXYZ',torn,swell,0).outputs[0],(1.7,2.1,0))
    packet=s.noise(s.vec('ADD',drift,shift),1.,2.3)
    # Wind strength along the broken convergences. Lose the specular sky
    # on the broken faces. Keep the intervening glassier patches cooler.
    pressure=add(add(mul(banks,.26),mul(lanes,-.34)),
                 s.map(reach,.29,.73,-.29,.24))
    breeze=add(pressure,s.map(torn,.34,.67,-.34,.43))
    crest=add(mul(swell,.49),mul(chop,.51))
    foam=mul(s.map(add(crest,add(mul(breeze,.043),mul(spray,.05))),.656,.77),
             s.map(torn,.34,.69,.08,1))
    foam.node.label='Overlapping crests'
    body=s.blend(s.map(torn,.32,.68),'#1E304A','#445B77')
    s.set('Base Color',s.blend(foam,body,'#CFD8D9'))
    s.set('Roughness',s.map(breeze,-.91,1,.345,.51))
    normal=s.node('Bump',.47,.137)
    s.put(chop,normal.inputs['Height'])
    s.set('Normal',normal.outputs['Normal'])
    # The salt inversion is uneven along the coast, soft and broader
    # than any group of waves. The final tangent sees the actual sky.
    haze=s.noise(s.vec('NORMALIZE',v),11.2,2.8,.58)
    effective_range=mul(dist,s.map(haze,.32,.67,.79,1.19))
    far=s.map(effective_range,*HAZE_RANGE)
    far.node.label='Marine haze'
    peel=mul(s.map(packet,.485,.654),s.map(swell,.368,.649))
    face=add(breeze,mul(peel,-.54))
    air=s.blend(s.map(face,-1.23,1.31),SEA_PALE,SEA_ROUGH)
    air.node.label='Sheltered and windward water'
    veil=s.blend(far,air,(1.,1.,1.,1.))
    tr=s.node('BsdfTransparent',veil)
    weight=s.map(far,0,1,SEA_SKY_WEIGHT,1.,False)
    weight.node.label='Sky at close range'
    result=s.node('MixShader',weight,s.bs.outputs[0],tr.outputs[0])
    s.put(result.outputs[0],s.out.inputs[0])
    return s.mat

def water_bank(t,s,patches):
    # Elongated shear corridors and patches of white water. Each tapers
    # independently. Stored as low-frequency envelope, no shader loops.
    val=0.
    for x,y,w,d in patches:
        a,b=t-x,s-y
        u=(a*cos(WIND)-b*sin(WIND)+.16*w*sin(b*.012+x))/w
        v=(a*sin(WIND)+b*cos(WIND))/d
        if abs(u)<2.5 and abs(v)<2.5:
            val=max(val,exp(-u*u-v*v))
    return val

def atlantic():
    # More angular samples facing the sea beyond the takeoff pan. Under land
    # the same unbroken sphere continues to the opposite horizon.
    ang=[radians(-60.+i*125/N_PAN_SECTORS) for i in range(N_PAN_SECTORS)]
    ang.extend(radians(65.+i*235/N_FAR_SECTORS) for i in range(N_FAR_SECTORS))
    n=len(ang)
    verts=[(0,0,0)]
    attrs=[(0.,0.,0.)]
    faces=[]
    cy=base.RUNWAY_L*.5
    for k in range(N_SEA_RINGS):
        # Concentrate vertices where refraction and spray vary over tens
        # of metres. The sea beyond the haze only needs Earth's curvature.
        if k<6:
            r=960.*(k+1)/6
        elif k<44:
            r=960.*(5380./960.)**((k-5)/38)
        else:
            r=5380.*(SEA_RADIUS/5380.)**((k-43)/(N_SEA_RINGS-44))
        z=-r*r/(R+sqrt(R*R-r*r))
        for i,a in enumerate(ang):
            x,y=r*cos(a),r*sin(a)
            verts.append((x,y,z))
            attrs.append(tuple(water_bank(x,y+cy,p) for p in (ROUGH_WATER,LEE_LANES,SPINDRIFT+SOUTH_BANKS)))
            j=1+k*n+i
            h=1+k*n+(i+1)%n
            faces.append((j-n,j,h,h-n) if k else (0,j,h))
    b=Batch()
    b.add(verts,faces,sea_material(),True)
    ob=b.finish('Atlantic',(0,cy,base.SEA_Z))
    vector_attr(ob,'gusts',attrs)
    ob.visible_shadow=False
    ob.visible_diffuse=False

def froth_material():
    # Barely above the water at this angle. The low foot dissolves first,
    # irregular foam survives along short parts of the top edge.
    s=Surface('Breaking tops','#D6DEDA',.71)
    _,salt,lip=s.attr('white water')
    pos=s.coords()
    dist=s.node('CameraData').outputs['View Distance']
    grain=s.noise(s.vec('MULTIPLY',pos,(1.4,2.6,4.8)),1.,2.6)
    bubbles=s.noise(pos,.43,1.9)
    wet=s.map(s.calc('ADD',lip,s.calc('MULTIPLY',bubbles,.73)),.115,.681)
    dot=s.map(grain,.26,.59,.71,1)
    # The backlit lower turn of the wave carries the colour of the sea.
    # Only the fragments tumbling over the upper edge go fully white.
    tip=s.blend(s.map(grain,.28,.59),'#B4C5CF','#F4F4E9')
    s.set('Base Color',s.blend(s.map(lip,.01,.76,.1,1.),'#728CA1',tip))
    s.set('Roughness',s.map(grain,.28,.66,.61,.91))
    mul=lambda a,b:s.calc('MULTIPLY',a,b)
    factor=mul(mul(wet,dot),mul(salt,s.map(dist,1480,6050,1.,0.)))
    wash=s.node('BsdfTransparent')
    m=s.node('MixShader',factor,wash.outputs[0],s.bs.outputs[0])
    s.put(m.outputs[0],s.out.inputs[0])
    return s.mat

def breakers():
    """Low, asymmetrical crests. Two quadrature shapes give every wave a
    different phase without a simulation or a long stack of sampled meshes.
    The moving object supplies travel and both shapes live inside the file.
    """
    rng=Random(SWELL_SEED)
    m=froth_material()
    for group,zone in enumerate(SPINDRIFT+SOUTH_BANKS):
        in_bay=group>=len(SPINDRIFT)
        b=Batch()
        attrs=[]; lift=[]; roll=[]
        def crest(x,y,k):
            theta=WIND+rng.gauss(0,.32)
            ux,uy=cos(theta),-sin(theta)
            vx,vy=-sin(theta),-cos(theta)
            rough=water_bank(x,y,ROUGH_WATER)
            lee=water_bank(x,y,LEE_LANES)
            streak=water_bank(x,y,SOUTH_BANKS if in_bay else SPINDRIFT)
            length=rng.uniform(3.8,13.9)*k*(.91+.32*streak)
            amp=rng.uniform(.53,1.29)*k*(1.+.22*rough+.23*streak-.25*lee)
            if in_bay:
                length=1.+5.*k*rng.random()**.55
                amp=(.42+length*.144)*rng.uniform(.78,1.47)
            phase=rng.uniform(-pi,pi)
            salt=rng.uniform(.66,1.)*(1.-.57*lee)
            slope=rng.uniform(1.1,2.2)
            h=base.SEA_Z-(x*x+(y-.5*base.RUNWAY_L)**2)/(2*R)
            verts=[]
            # The lens looks along the windward edge in the southern bay.
            # Add a torn, lower shoulder there so the foam peels across the
            # surface. In the distance a single ridge is already enough.
            stride=4 if in_bay else 3
            steps=3 if in_bay else 4
            for j in range(steps+1):
                u=j/steps
                q=length*(u-.5)
                cross=length*rng.uniform(-.059,.059)
                z=amp*(sin(pi*u)**.64)*rng.uniform(.52,1.3)
                section=[(-2.84,0.,0.),(0.,1.,0.),(1.67*slope,0.,0.)]
                if in_bay:
                    width=rng.uniform(.51,1.23)
                    section=[(-2.94,0.,0.),(-width,rng.uniform(.72,1.04),-.2),
                             (width,rng.uniform(.42,1.16),.46),(1.89*slope,0.,0.)]
                for side,scale,lag in section:
                    displ=cross+amp*side
                    level=.59*z*scale-.014 if scale else -.09
                    verts.append((x+q*ux+displ*vx,y+q*uy+displ*vy,h+level))
                    lip=rng.uniform(.58,1.19) if scale else 0.
                    attrs.append((phase,salt,lip))
                    alpha=phase+.98*u+lag
                    # The crest makes a small orbit. Its top moves fastest
                    # when breaking and folds over towards the lee.
                    d=.604*z*scale
                    a=d*sin(alpha)
                    c=d*cos(alpha)
                    lift.append((-.92*c*vx,-.92*c*vy,a))
                    roll.append((.92*a*vx,.92*a*vy,c))
            b.add(verts,[(j,j+1,j+stride+1,j+stride) for j in range(steps*stride)
                         if j%stride<stride-1],m,True)
        # Five smaller offshore patches reach into the upper part of S2.
        # Extra tops occur in uneven pairs slightly downwind of the first.
        accepted=0
        trail=[]
        for i in range(100 if in_bay else CRESTS_PER_BANK):
            if i<(16 if in_bay else BREAKS_PER_STREAK):
                x,y,w,d=zone
                a=rng.gauss(0,w*.64)
                t=rng.gauss(0,d*.56)
                x+=cos(WIND)*a+sin(WIND)*t
                y+=cos(WIND)*t-sin(WIND)*a
            elif in_bay:
                angle=radians(rng.uniform(-51,21))
                r=rng.triangular(1260,4330,1810)+420*sin(angle)**2
                x=-113.5+cos(angle)*r
                y=1349.5+sin(angle)*r
            else:
                angle=radians(rng.uniform(17,65))
                r=rng.uniform(1260,5220)
                x=base.FIN_POST[0]+cos(angle)*r
                y=base.FIN_POST[1]+sin(angle)*r
            if rng.random()<.75*water_bank(x,y,LEE_LANES): continue
            crest(x,y,1.)
            if in_bay:
                accepted+=1
                if accepted%3==1:
                    trail.append((x,y))
                if accepted==56:
                    break
            elif rng.random()<.36:
                crest(x+rng.uniform(-11,11),y+rng.uniform(-8,8),rng.uniform(.41,.72))
        for x,y in trail:
            crest(x+rng.uniform(-29,18),y-rng.uniform(3.5,17),rng.uniform(.4,.81))
        ob=b.finish('Wind scud %02d'%group)
        vector_attr(ob,'white water',attrs)
        ob.visible_shadow=ob.visible_glossy=ob.visible_diffuse=False
        speed=WAVE_SPEED*rng.uniform(.83,1.22)
        for f in (-2,284):
            a=-(f-105)*speed/base.FPS
            ob.location=(sin(WIND)*a,cos(WIND)*a,0)
            ob.keyframe_insert('location',frame=f)
        base.master(ob,linear=True)
        ob.shape_key_add(name='Sea level')
        # Keep the key data in its own action. Otherwise Blender can place
        # it in a second slot on the object action that base._slide misses.
        keys=ob.data.shape_keys
        keys.name=ob.name+' • breaking'
        keys.animation_data_create().action=bpy.data.actions.new(keys.name+' action')
        rate=2*pi/(base.FPS*rng.uniform(2.7,4.35))
        for label,delta,fn in (('Lift',lift,cos),('Spill',roll,sin)):
            key=ob.shape_key_add(name=label,from_mix=False)
            key.slider_min=-1.
            key.data.foreach_set('co',[a+bias for p,d in zip(b.v,delta) for a,bias in zip(p,d)])
            for f in range(-12,295,6):
                key.value=fn(f*rate)
                key.keyframe_insert('value',frame=f)
        base.master(keys)


def shore(s):
    width=lerp_table(base.SHORE,s)-L
    kn=min(abs(s-y) for y,_ in base.SHORE)
    return L+width+base.smooth(0,35,kn)*min(width/40,1.)*(
        7.6*sin(.055*s)+2.8*sin(.197*s)+1.73*cos(.53*s)+.8*sin(1.747*s))

def track(i,s):
    road=ROADS[i]
    t=lerp_table(road,s)+.9*sin(.027*s+2*i)+.36*sin(.115*s)
    w=(2.4 if not i else 1.95)+.14*sin(.152*s)
    for j,y,side in PULL_OFFS:
        if i==j:
            widening=2.58*exp(-((s-y)/8.5)**2)
            w+=widening
            t+=side*widening
    return t,w

def wash(t,s):
    d=0.
    for y,k,r in WASHES:
        l=(s-y-k*(t-L)-2.3*sin(.086*t+y)-.93*cos(.271*t-s*.01))/r
        d+=exp(-l*l) if abs(l)<3 else 0
    return d

def at_pad(t,s):
    return max(base.smooth(28.,8.,max(abs(t-TX)-W/2,abs(s-SY)-D/2)),
               base.smooth(27.,9.,max(abs(t-421.)-22.,abs(s-2366.)-17.)))

def grade(t,s):
    inland=t-L
    a=shore(s)-L
    x=inland/max(1.,a)
    wr=wash(t,s)
    h=.31*sin(.081*t+.036*s)+.29*sin(.033*t-.05*s)+.16*cos(.25*s+.138*t)+.12*sin(.384*t-.357*s)
    h*=.51*base.smooth(2,50,inland)
    # The sand shelf tips down gently to the easterly scarp. Backfill levels
    # it again toward the apron. Keep the sightline just under the fin script.
    slope=mix(*SHELF_SLOPE,base.smooth(1410,1720,s))
    h-=slope*max(t-193.,0.)*base.smooth(2160,1990,s)*base.smooth(1120,1300,s)
    h+=.084*sin(.811*t+.675*s)*sin(.317*t)*base.smooth(0,30,inland)
    h-=wr*base.smooth(8,106,inland)*.78
    h+=.13*base.smooth(.46,.7,x)
    # Occasional ribs of exposed scoria on the shelf. Preserve the exact
    # t=L level and a small drop at the outer lip of the hardstand.
    ledge=sin(.193*t-.076*s+1.7*sin(.110*s+.03*t))+.48*sin(.51*t+.369*s)
    h+=(.15*max(0.,ledge-.46)+.067*sin(s*1.31+t*.43))*base.smooth(.09,.46,x)
    fill=at_pad(t,s)
    # The scarp is broken at its upper lip, smoother inland.
    ridge=base.smooth(.46,.66,x)
    h+=ridge*(.131*sin(t*.51+s*.99)*sin(s*1.16-.19*t)+.105*cos(.44*t+s*.831))
    h=mix(h,-.012,fill)
    lip=mix(.12,.68+.06*sin(.031*s),base.smooth(44.,117.,a))
    beach=base.smooth(lip,1.,x)
    return mix(Z+h,base.SEA_Z,beach*(1.-fill))

def car_spot():
    i,s,side=CAR_AT
    return track(i,s)[0]+side*1.36,s

def tyre_impressions(s,v,gravel,ash):
    # The tyres have run off the hard track through loose, pale sand. Keep
    # shallow ruts on the actual slope. They curl back into the service road.
    x,y=car_spot()
    r=s.node('VectorRotate',v,label='Approach to second turnout')
    r.rotation_type='Z_AXIS'
    r.inputs['Center'].default_value=(x,y,0.)
    r.inputs['Angle'].default_value=-CAR_YAW
    u,w,_=s.node('SeparateXYZ',r.outputs[0]).outputs
    add=lambda p,q:s.calc('ADD',p,q)
    mul=lambda p,q:s.calc('MULTIPLY',p,q)
    d=add(w,-y)
    ab=s.calc('ABSOLUTE',d)
    turn=s.map(d,1.28,13.,0.,4.6)
    shift=add(add(u,-x),s.map(ash,.32,.69,-.065,.064))
    cross=s.calc('ABSOLUTE',add(shift,mul(-1.,turn)))
    driving=s.calc('ABSOLUTE',add(cross,-CAR_HALF_TRACK))
    tread=s.map(driving,.32,.078)
    churn=s.map(driving,.87,.21)
    at_vehicle=s.map(ab,3.23,.93)
    approach=mul(s.map(d,-1.87,-1.15),s.map(d,11.89,6.8))
    stripes=mul(mul(approach,tread),s.map(ash,.31,.72,.23,.71))
    patch=mul(mul(at_vehicle,churn),s.map(ash,.32,.62,.42,.69))
    gravel=s.blend(patch,gravel,'#745F47')
    # Repeated stops compact the track. The tyres have churned through
    # the light surface sand here, with a torn edge on the apron side.
    bed=mul(s.map(ab,2.18,1.28),s.map(cross,1.48,.77))
    gravel=s.blend(mul(bed,s.map(ash,.31,.71,.26,.77)),gravel,'#5D493A')
    return s.blend(stripes,gravel,'#554539')

def sand_material():
    s=Surface('Volcanic sand • service tracks','#BC996D')
    v=s.coords()
    dr1,dr2,runoff=s.attr('ruts')
    x,station,z=s.node('SeparateXYZ',v).outputs
    mul=lambda a,b:s.calc('MULTIPLY',a,b)
    add=lambda a,b:s.calc('ADD',a,b)
    # Wind drifts, broken stone pushing through, pale washed sand. Irregular
    # ribs alternate with nearly bare patches of buff under the fast pan.
    dune=s.noise(s.vec('MULTIPLY',v,(.087,.033,.116)),1.,4.7,.57)
    seam=s.noise(s.vec('MULTIPLY',v,(.77,.112,.68)),1.,3.3,.59)
    ash=s.noise(v,.57,3.2,.68)
    stone=s.noise(v,3.7,2.6,.59)
    reef=s.map(add(mul(dune,.55),mul(seam,.45)),.51,.69,.0,.66)
    fines=s.blend(s.map(dune,.27,.7),'#9C825F','#CFB58F')
    chips=s.blend(s.map(ash,.33,.64),'#53453F','#8C7B68')
    sand=s.blend(reef,fines,chips)
    # Stony hardpan and wind-thinned streaks, visible where the shelf tips.
    crust=s.map(add(mul(seam,.68),mul(ash,.32)),.525,.622)
    thin=s.map(z,-.2,-3.,.11,.65)
    sand=s.blend(mul(thin,crust),sand,chips)
    tide=s.map(z,-20.,-24.5)
    sand=s.blend(tide,sand,'#574F4C')
    gullies=mul(s.map(runoff,.05,.87),s.map(ash,.27,.67,.24,.91))
    sand=s.blend(gullies,sand,chips)
    sand=s.blend(s.map(stone,.29,.69,.01,.27),sand,'#BBA085')
    # Continuous tracks. Tyre furrows run inside a ragged, scraped shoulder.
    masks=[]; tracks=[]
    for i,d in enumerate((dr1,dr2)):
        lo,hi=ROADS[i][0][0],ROADS[i][-1][0]
        edge=s.calc('ABSOLUTE',add(d,s.map(seam,.31,.67,-.11,.17)))
        width=add(edge,s.map(ash,.31,.7,-.13,.19))
        fade=mul(s.map(station,lo-1.,lo+4.),s.map(station,hi+2.,hi-4.))
        masks.append(mul(fade,s.map(width,1.17,.74)))
        furrow=s.calc('ABSOLUTE',add(edge,-.38))
        tracks.append(mul(fade,s.map(furrow,.165,.036)))
    road=s.calc('MAXIMUM',*masks)
    color=s.blend(s.map(stone,.31,.71),'#BC9E7C','#DAC09C')
    worn=s.map(seam,.29,.67,.33,.92)
    gravel=s.blend(worn,fines,color)
    # Worn landward margin, less pale than the windward drifts.
    furrow=mul(s.calc('MAXIMUM',*tracks),s.map(ash,.28,.67,.17,.46))
    gravel=s.blend(furrow,gravel,'#725941')
    gravel=tyre_impressions(s,v,gravel,ash)
    apron=s.map(x,L+7.,L+48.,.86,0.)
    mottle=s.map(add(mul(ash,.52),mul(seam,.48)),.33,.63)
    warm=s.blend(mottle,'#634732','#D3AC81')
    warm=s.blend(s.map(stone,.35,.71,0.,.28),warm,'#776351')
    # Grey hardpan showing through at the cut edge of the verge. Broken
    # streaks run inland, across the broad bands of drifted sand.
    gravelbed=s.noise(s.vec('MULTIPLY',v,(.46,.17,1.)),1.,3.1,.63)
    core=add(mul(gravelbed,.72),mul(ash,.28))
    gravel_mask=s.map(core,.534,.63,0.,.78)
    mineral=s.blend(s.map(stone,.33,.66),'#453834','#A39986')
    warm=s.blend(gravel_mask,warm,mineral)
    sand=s.blend(apron,sand,warm)
    road.node.label='Two graded tracks and pull-offs'
    sand.node.label='Wind-scoured verge'
    gravel.node.label='Utility tyre impressions'
    s.set('Base Color',s.blend(road,sand,gravel))
    s.set('Roughness',s.map(seam,.32,.7,.93,.67))
    bump=s.node('Bump',.81,.05)
    s.put(add(mul(ash,1.37),mul(stone,.53)),bump.inputs['Height'])
    s.set('Normal',bump.outputs[0])
    return s.mat

def plateau():
    # Irregular survey grid concentrated behind the fin. Keep the west seam
    # level and let the last partial strip at the north taper to one point.
    rng=Random(SAND_SEED)
    rows=set(s for s,_ in base.SHORE)
    s=base.FIELD_START
    while s<base.FIELD_END-4:
        rows.add(s)
        s+=rng.uniform(1.91,3.67) if 1190<s<2210 else rng.uniform(10.,18.)
    rows.update((SY-D/2,SY+D/2,SY-D/2-6,SY+D/2+6))
    for _,y,_ in PULL_OFFS:
        rows.update((y-5.,y,y+5.))
    vertices=[]; faces=[]; attrs=[]
    n=N_SHORE_STRIPS
    for y in sorted(rows):
        start=len(vertices)
        if y==base.FIELD_END:
            vertices.append((L,y,Z))
            attrs.append((6,6,0))
            for j in range(n): faces.append((start-n-1+j,start-n+j,start))
            continue
        for j in range(n+1):
            u=(j+(rng.uniform(-.26,.26) if 0<j<n else 0.))/n
            t=mix(L,shore(y),u)
            z=grade(t,y)
            vertices.append((t,y,z))
            d=[]
            for i,road in enumerate(ROADS):
                x,w=track(i,y)
                d.append((t-x)/w)
            attrs.append((*d,wash(t,y)))
            if start and j<n:
                a=start+j
                faces.append((a-n-1,a-n,a+1,a))
    # Short tucked return below the waterline, never flatten the land join.
    # Add after collecting the surface points, so ray tests see the top only.
    b=Batch()
    sand=sand_material()
    b.add(vertices,faces,sand,True)
    for j in range(n,len(vertices)-1,n+1):
        a=vertices[j]
        c=vertices[min(j+n+1,len(vertices)-1)]
        b.quad([a,(a[0],a[1],base.SEA_Z-1.2),(c[0],c[1],base.SEA_Z-1.2),c],sand)
        attrs.extend([(20.,20.,0.)]*4)
    # A short return just inside the southern boundary covers a possible
    # difference between the ridge builder's survey and this shore section.
    for j in range(n):
        a,c=vertices[j:j+2]
        b.quad([a,(a[0],a[1]+.12,base.SEA_Z-1.2),
                (c[0],c[1]+.12,base.SEA_Z-1.2),c],sand)
        attrs.extend([(20.,20.,0.)]*4)
    ob=b.finish('Dune shelf')
    vector_attr(ob,'ruts',attrs)
    # Query the exact field mesh under tyres, plants and loose stones.
    ground=BVHTree.FromPolygons(vertices,faces)
    def elevation(t,s):
        hit=ground.ray_cast((t,s,20.),(0,0,-1),80.)[0]
        return hit.z if hit is not None else grade(t,s)
    return elevation

def off_track(t,s,margin):
    if t<L+margin or t>shore(s)-margin or at_pad(t,s)>.03: return False
    if math.hypot(t-base.CLIMB_POST[0],s-base.CLIMB_POST[1])<3.2+margin: return False
    for i,road in enumerate(ROADS):
        if road[0][0]-margin<s<road[-1][0]+margin:
            x,w=track(i,s)
            if abs(t-x)<w+margin: return False
    return True

def scoria(b,rng,t,s,z,r,ang,color,large):
    # Narrow, tipped, faceted blocks proud of a buried basalt seam.
    n=rng.randint(5,7) if large else 5
    a=cos(ang); d=sin(ang)
    depth=r*rng.uniform(.27,.82)
    shear=rng.uniform(-.29,.29)
    pitch=rng.uniform(-.13,.18)
    # Embed the larger blocks deeper in the sand. At this low angle a
    # full-height, near-vertical seam reads as a dark wall behind the tail.
    h=rng.uniform(.21,.63)*r*(.71 if large else 1.)
    verts=[]
    for j in range(n):
        u=2*pi*(j+rng.uniform(-.23,.23))/n
        q=rng.uniform(.68,1.14)
        x,y=cos(u)*q*r,sin(u)*q*depth
        verts.append((t+x*a-y*d,s+x*d+y*a,z-.51*r))
        f=rng.uniform(.20,.68) if large else rng.uniform(.43,.92)
        xx,yy=x*f+r*shear,y*f
        rise=h*rng.uniform(.54,1.18)+pitch*x
        verts.append((t+xx*a-yy*d,s+xx*d+yy*a,z+rise))
    sides=[(j,(j+2)%(2*n),(j+3)%(2*n),j+1) for j in range(0,2*n,2)]
    b.add(verts,sides+[tuple(range(1,2*n,2))],color)

def outcrops(elevation):
    rng=Random(ROCK_SEED)
    dark=[paint('Scoria '+str(i),v) for i,v in enumerate(('#564B45','#71645A','#897668','#67594E','#473E3B'))]
    light=[paint('Salt crust '+str(i),v) for i,v in enumerate(('#A88D71','#BB9E7A','#867260'))]
    for i,(x,y,w,d) in enumerate(ROCKS):
        b=Batch()
        for j in range(ROCK_COUNT):
            r=.27+rng.random()**2*(2.03 if j<36 else .66)
            t=x+rng.gauss(0,w*.51)
            s=y+.25*(t-x)+rng.gauss(0,d*.37)
            if off_track(t,s,r):
                scoria(b,rng,t,s,elevation(t,s),r,.38+rng.gauss(0,.3),rng.choice(dark),True)
        b.finish('Basalt %d'%i)
    # Small patches of abrasion at the top of the shelf. Most of this is
    # below the line of sight. Let only a few chips roughen the skyline.
    b=Batch()
    for y in STONE_BEDS:
        x=mix(L,shore(y),.64+.06*sin(.031*y))
        ma=light if rng.random()<.7 else light+dark
        for j in range(rng.randint(14,39)):
            s=y+rng.gauss(0,10.)
            t=x+rng.gauss(0,5.)
            r=.104+rng.random()**2*.73
            if off_track(t,s,r) and elevation(t,s)>-4.7:
                scoria(b,rng,t,s,elevation(t,s),r,.53+rng.gauss(0,.58),rng.choice(ma),False)
    for i,y,sgn in PULL_OFFS:
        for j in range(24):
            s=y+rng.gauss(0,9.)
            x,w=track(i,s)
            r=rng.uniform(.14,.5)
            t=x+sgn*(w+r+rng.uniform(.33,2.88))
            if off_track(t,s,r):
                scoria(b,rng,t,s,elevation(t,s),r,rng.uniform(-pi,pi),rng.choice(light+dark),False)
    for x,y,extent in CREST_FANS:
        for j in range(rng.randint(16,35)):
            s=y+rng.gauss(0,extent*.6)
            t=x+rng.gauss(0,2.72)+.15*(s-y)
            radius=rng.uniform(.26,1.04)
            if t>TX+W/2+2 or off_track(t,s,radius):
                z=elevation(t,s)
                if z> -4.75:
                    scoria(b,rng,t,s,z-.044,radius,rng.gauss(1.31,.44),
                           rng.choice(light*3+dark[1:3]),False)
    # A low berm of hardpan displaced along the scraped edge near the car.
    # Several finer chips sit just outside the tread marks.
    t0,s0=car_spot()
    for j in range(TURNOUT_CHIPS):
        if j<21:
            x,y=-rng.uniform(.98,1.31),rng.uniform(-2.1,1.9)
            radius=rng.uniform(.049,.162)
        else:
            x,y=-rng.uniform(1.74,2.61),rng.gauss(-1.18,1.71)
            radius=rng.uniform(.067,.272)
        t=t0+x*cos(CAR_YAW)-y*sin(CAR_YAW)
        s=s0+y*cos(CAR_YAW)+x*sin(CAR_YAW)
        z=elevation(t,s)
        scoria(b,rng,t,s,z-.013,radius,rng.uniform(-pi,pi),rng.choice(light+dark[1:4]),False)
    b.finish('Gravel bars')

def spray(b,rng,x,y,z,h,pigment,tips,large):
    """Wind-leaning saltbush. Low dark heart, broken crowns and dry twigs."""
    for k in range(rng.randint(3,6) if large else 2):
        d=2*pi*rng.random()
        offset=rng.random()*.68
        tx=x+h*cos(d)*offset
        ty=y+h*(sin(d)*offset-.36)
        height=h*(1.-.52*offset)*rng.uniform(.55,1.12)
        r=h*rng.uniform(.39,.79)
        n=rng.randint(6,9)
        v=[(x+.35*(tx-x),y+.35*(ty-y),z-.11-.16*h),(tx-.07*h,ty-.25*h,z+height)]
        for j in range(n):
            a=2*pi*(j+rng.uniform(-.26,.26))/n
            span=r*rng.uniform(.58,1.)
            v.append((tx+cos(a)*span,ty+sin(a)*span,z+height*rng.uniform(.25,.88)))
        b.add(v,[(1,j+2,(j+1)%n+2) for j in range(n)]+[(0,(j+1)%n+2,j+2) for j in range(n)],rng.choice(pigment))
    if large:
        for j in range(rng.randint(8,19)):
            a=rng.uniform(-pi,pi)
            scale=h*rng.uniform(.37,1.1)
            dx,dy=h*rng.uniform(.05,1.)*cos(a)-.098*h,h*rng.uniform(.05,1.)*sin(a)-.31*h
            ox,oy=h*rng.uniform(.021,.093),h*rng.uniform(.026,.135)
            b.quad(((x+dx*.28-ox,y+dy*.35-oy,z+.13*h),(x+dx*.32+ox,y+dy*.39+oy,z+.19*h),
                    (x+dx,y+dy,z+scale)),rng.choice(tips))

def wind_in_brush(ob,verts,dz,i):
    ob.shape_key_add(name='Rooted')
    key=ob.shape_key_add(name='Gust',from_mix=False)
    key.slider_min=-1.
    key.data.foreach_set('co',[k for (x,y,z),d in zip(verts,dz)
                               for k in (x-.16*d,y-.99*d,z-.31*d)])
    for f in range(-6,291,5):
        phase=i*1.839
        key.value=.65*sin(.153*f+phase)+.28*sin(.361*f-phase)+.07*sin(.481*f)
        key.keyframe_insert('value',frame=f)
    ob.data.shape_keys.name=ob.name+' • wind'
    ob.data.shape_keys.animation_data.action.name=ob.name+' • wind action'
    base.master(ob.data.shape_keys)

def leaves(name,tint):
    """Break the small silhouettes into ochre shoots, open at the tips.
    Use a rest coordinate so the gaps move with the branches in gusts.
    """
    s=Surface(name,tint)
    rest=s.node('Attribute')
    rest.attribute_name=P+'stems'
    q=rest.outputs['Vector']
    # A blade leaning toward 210 degrees, split by vertical branch gaps.
    z=s.node('SeparateXYZ',q).outputs[2]
    lean=s.node('CombineXYZ',s.calc('MULTIPLY',z,.15),s.calc('MULTIPLY',z,.74),0.).outputs[0]
    axis=s.vec('ADD',q,lean)
    sprays=s.noise(s.vec('MULTIPLY',axis,(7.8,7.45,2.6)),1.,2.2,.63)
    density=s.map(sprays,.416,.56,.01,1.)
    bleach=s.map(sprays,.52,.36,.01,.54)
    s.set('Base Color',s.blend(bleach,tint,'#B6A271'))
    s.set('Roughness',s.map(sprays,.31,.65,.68,.91))
    s.set('Alpha',density)
    return s.mat

def scrub(elevation):
    rng=Random(SCRUB_SEED)
    brush=[leaves('Salt bush '+str(i),v) for i,v in enumerate(
           ('#685438','#71664D','#92774E','#55462D','#9E8963','#696846','#544B39','#8B8051'))]
    tips=[paint('Dry tufts '+str(i),v) for i,v in enumerate(('#B39261','#BDAB7D','#9B7946'))]
    for i,(x,y,w,d) in enumerate(BUSHES):
        b=Batch(); dz=[]
        for j in range(BRUSH_PER_PATCH[i]):
            large=j<BRUSH_PER_PATCH[i]*.46
            t=x+rng.gauss(0,w*(.65 if large else 1.1))
            s=y+rng.gauss(0,d*(.70 if large else 1.55))
            h=(.27+rng.random()**1.3*.83) if large else rng.uniform(.088,.34)
            if not off_track(t,s,max(1.38*h,.47)): continue
            z=elevation(t,s)
            if z< -4.55: continue
            first=len(b.v)
            spray(b,rng,t,s,z,h,rng.sample(brush,3) if large else tips+brush,tips+brush,large)
            scale=rng.uniform(.046,.084)
            dz.extend(max(0.,p[2]-z)**1.73*scale for p in b.v[first:])
        ob=b.finish('Tabaiba %02d'%i)
        vector_attr(ob,'stems',b.v)
        wind_in_brush(ob,b.v,dz,i)


# Low nebkhas along the exposed caliche lip. Field t/s, height, two radii,
# shear along the crest and number of tufts still trapping the sand.
DRIFTS = ((274,917,1.62,10,16,-.34,0),
          (257,973,2.34,13,14,.57,0),
          (268,1001,1.53,12,8,-.23,5),
          (249,1074,2.32,14,22,.25,0),
          (262,1139,1.53,9,12,-.27,0),
          (241,1175,2.13,17,18,.13,3),
          (258,1241,1.51,7,21,-.14,0),
          (229,1313,1.91,15,10,.61,4),
          (236,1389,1.69,14,16,-.36,7),
          (224,1414,1.53,9,15,.18,0),
          (232,1480,1.71,13,27,-.66,0),
          (263,1554,1.55,9,16,.23,3),
          (261,1592,1.57,10,9,-.48,0),
          (303,1668,1.59,13,16,-.28,0),
          (341,1747,1.56,11,14,.28,4),
          (351,1809,1.51,18,21,.32,0),
          (339,1871,1.68,11,18,-.41,0),
          (364,1946,2.34,13,10,.21,6))

def sand_caps(elevation):
    """Slip faces, salt crust and a few crowns of dry scrub on the skyline."""
    rng=Random(SAND_SEED+691)
    s=Surface('Sheltered sand','#C7A579',.87)
    u=s.coords()
    height,scour,dry=s.attr('sand lift')
    seam=s.noise(s.vec('MULTIPLY',u,(.62,.19,.51)),1.,3.7)
    gravel=s.noise(u,.84,3.3,.65)
    stain=s.calc('ADD',seam,s.calc('MULTIPLY',scour,.19))
    salt=s.blend(dry,'#CFB38B','#E5CEAB')
    foot=s.blend(s.map(stain,.46,.76),'#B59571','#52403A')
    grit=s.blend(s.map(gravel,.31,.54),'#786350',salt)
    body=s.blend(s.map(height,.21,.9,.12,.95),foot,grit)
    s.set('Base Color',s.blend(s.map(stain,.58,.73,0.,.66),body,'#796B58'))
    s.set('Roughness',s.map(gravel,.27,.66,.72,.96))
    b=Batch()
    attrs=[]
    crowns=[]
    # Skirts sink into the unmodified shelf. The dune has a steep face
    # towards the SW and a long train of sand upwind.
    for i,(x,y,h,rx,ry,skew,tufts) in enumerate(DRIFTS):
        n=11
        angles=[2*pi*(k+rng.uniform(-.27,.27))/n for k in range(n)]
        rad=[rng.uniform(.78,1.21) for _ in range(n)]
        bias=rng.uniform(.09,.38)
        peak=elevation(x,y)+h
        bleach=rng.uniform(.3,1)
        rows=[(x,y,peak)]
        attrs.append((1.,.06,bleach))
        faces=[]
        for j,(r,ht) in enumerate(((.26,.83),(.51,.55),(.83,.23),(1.13,0))):
            for k,a in enumerate(angles):
                v=r*rad[k]*rng.uniform(.93,1.07)
                dy=ry*v*(sin(a)+bias)
                dx=rx*v*(cos(a)+skew*sin(a)+.11)
                t=x+dx
                w=y+dy
                # Do not accentuate minor bumps already on the ground.
                de=elevation(t,w)
                # Eroded steps with a flatter shoulder on the windward
                # side. The ridge can be split into two or three summits.
                cut=sin(a*3.0-1.73*i)*cos(a*.5+1.04*i)
                face=cos(a-skew)*sin(a+1.71*i)
                rough=ht+rng.uniform(-.13,.091)+.23*cut+.15*face
                z=mix(de,peak-h,1.-r)+h*rough
                if j==3: z=de-.54
                rows.append((t,w,z))
                attrs.append((max(0.,rough),rng.random()**2,bleach))
                idx=1+j*n+k
                nxt=1+j*n+(k+1)%n
                faces.append((0,idx,nxt) if not j else (idx-n,idx,nxt,nxt-n))
        b.add(rows,faces,s.mat,True)
        if tufts:
            crowns.append((i,x,y,tufts,rx,ry))
    ob=b.finish('Coppice dunes')
    vector_attr(ob,'sand lift',attrs)
    dunes=BVHTree.FromPolygons(b.v,b.f)
    brush=[leaves('Crest brush %d'%i,c) for i,c in enumerate(
        ('#6D5E43','#514034','#9B835E','#8E7852','#7B745A','#635442'))]
    straw=[paint('Crest straw %d'%i,c) for i,c in enumerate(
        ('#B6A477','#A68859','#AB945F','#A79071'))]
    for i,x,y,count,rx,ry in crowns:
        b=Batch()
        gust=[]
        for j in range(count):
            t=x+rx*rng.uniform(-.28,.28)
            w=y+ry*rng.gauss(-.069,.224)
            contact=dunes.ray_cast((t,w,12.),(0,0,-1))[0]
            if contact is None: continue
            z=max(contact.z,elevation(t,w))
            start=len(b.v)
            h=rng.uniform(.34,.99) if j else rng.uniform(.91,1.35)
            # Three ragged clumps with a dark core and dry upper ends.
            # Each leans into the lee pocket of the next, leaving gaps
            # within a crown even in silhouette.
            rot=rng.uniform(-pi,pi)
            for k in range(3):
                angle=rot+k*2*pi/3.
                dx=h*.35*cos(angle)
                dy=h*(.38*sin(angle)-.31)
                ht=h*rng.uniform(.35,.82)
                verts=[]
                for q in range(5):
                    theta=(q+rng.uniform(-.24,.24))*2*pi/5.
                    r=h*rng.uniform(.21,.51)
                    u,v=cos(theta)*r,sin(theta)*r
                    verts.append((t+dx*.42+u*.8,w+dy*.19+v*.74,z-.17*h))
                    verts.append((t+dx+u,w+dy+v,z+ht*rng.uniform(.5,1.22)))
                faces=[(a,(a+2)%10,(a+3)%10,a+1) for a in range(0,10,2)]
                b.add(verts,faces,rng.choice(brush),True)
                b.quad(verts[1::2],rng.choice(brush[2:]+straw))
            for k in range(8):
                theta=2*pi*(k+rng.random())/8.
                scale=rng.uniform(.56,1.17)*h
                dx,dy=.86*h*cos(theta),.89*h*sin(theta)-.63*h
                span=h*rng.uniform(.055,.16)
                left=(t+.48*dx-span,w+.38*dy,z+scale*.58)
                right=(t+.48*dx+span,w+.38*dy+.05*h,z+scale*.62)
                b.quad(((t+.1*dx-span,w+.13*dy,z-.08*h),
                        (t+.1*dx+span,w+.15*dy,z-.081*h),right,left),rng.choice(brush))
                b.quad((left,right,(t+dx-.1*h,w+dy-.27*h,z+scale)),rng.choice(straw+brush[2:]))
            pulse=rng.uniform(.046,.11)
            gust.extend(max(0.,pt[2]-z)**1.6*pulse for pt in b.v[start:])
        ob=b.finish('Salt grass %02d'%i)
        vector_attr(ob,'stems',b.v)
        wind_in_brush(ob,b.v,gust,22+i)

    def crest_height(t,w):
        z=elevation(t,w)
        hit=dunes.ray_cast((t,w,12.),(0,0,-1))[0]
        return max(z,hit.z) if hit is not None else z
    return crest_height

def branched_tuft(b,rng,t,s,z,h,wood,straw):
    """Fountain of bent grass and split seed heads on the S4 foreground.
    Creased blades open out from a short dark core. No solid hulls.
    """
    for j in range(rng.randint(13,19)):
        a=rng.uniform(-pi,pi)
        r=rng.uniform(.16,1.05)
        dx,dy=r*cos(a),r*sin(a)
        ht=h*rng.uniform(.53,1.42)
        ox=t+.22*dx*h
        oy=s+.22*dy*h
        lean=rng.uniform(-.13,.16)
        def axis(u):
            return Vector((ox+ht*(dx*.74*u+lean*u*u),
                           oy+ht*(dy*.82*u-.39*u*u),
                           z-.038+ht*(u*1.31-.57*u*u*r)))
        n=Vector((sin(a+.6),-cos(a+.6),.042))
        edge=Vector((cos(a),sin(a),0))
        verts=[]
        radius=ht*rng.uniform(.036,.12)
        for u in (0.,.34,.71):
            p=axis(u)
            rw=(1.05-.76*u)*radius
            verts.extend([p-rw*n,p+.5*rw*edge,p+rw*n])
        verts.append(axis(1.08))
        b.add(verts[:9],[(0,1,4,3),(1,2,5,4),(3,4,7,6),(4,5,8,7)],rng.choice(wood))
        b.add(verts[6:],[(0,1,3),(1,2,3)],rng.choice(straw))
        # Fine side shoots, more than one age on each stalk.
        for k in range(rng.randint(3,5)):
            a1=rng.uniform(.32,.84)
            q=(1 if k%2 else -1)
            p=axis(a1)
            side=Vector((q*rng.uniform(.16,.44),-rng.uniform(.11,.54),rng.uniform(.19,.57)))
            b.quad([p+radius*.44*n,p-radius*.48*n,p+side*ht],rng.choice(straw+wood[:2]))

def stubble(elevation):
    """S4 opens across the mown inland edge of the shelf. Keep patches low
    under the aircraft and stop them well short of the service track.
    """
    rng=Random(FORE_SEED)
    grass=[paint('Oat straw '+str(i),v) for i,v in enumerate(
        ('#927049','#8C7344','#C49358','#CCAB72','#CFB084','#886443','#B29460'))]
    stalk=[paint('Dry heart '+str(i),v) for i,v in enumerate(('#614736','#73583B','#716344','#896D4F'))]
    stone=[paint('Gravel '+str(i),v) for i,v in enumerate(('#78695F','#665145','#584236','#A5917A'))]
    b=Batch()
    travel=[]
    gravel=Batch()
    for x,y,rx,ry,count,height in SWATHS:
        for j in range(count):
            u,v=rng.gauss(0,.62),rng.gauss(0,.73)
            t=x+rx*u
            s=y+ry*v+u*rx*.48
            if not off_track(t,s,.57): continue
            z=elevation(t,s)
            if rng.random()<.48:
                r=rng.uniform(.062,.271)
                scoria(gravel,rng,t+.13,s-.08,z-.047,r,rng.uniform(-.4,1.3),rng.choice(stone),False)
            h=height*rng.uniform(.40,1.14)*max(.44,1.-(u*u+v*v)*.24)
            # A low woody core breaking into wind-bent fans of split straw.
            for k in range(rng.randint(7,12)):
                phi=rng.random()*2*pi
                r=rng.uniform(.05,1.)
                l=h*rng.uniform(.65,1.19)
                ox,oy=l*r*cos(phi),l*r*sin(phi)
                a=rng.uniform(.10,.25)*l
                dx=a*cos(phi+.68);dy=a*sin(phi+.68)
                px=t+ox*.25;py=s+oy*.25
                mid=(px+ox*.42-l*.061,py+oy*.36-l*.24,z+l*.47)
                tip=(t+ox-l*.17,s+oy-l*rng.uniform(.52,1.38),z+l*(1.-.43*r))
                left=(mid[0]-dx*.7,mid[1]-dy*.7,mid[2])
                right=(mid[0]+dx*.7,mid[1]+dy*.7,mid[2])
                b.quad(((px-dx,py-dy,z-.039),(px+dx,py+dy,z-.039),right,left),rng.choice(stalk+grass[:1]))
                b.quad((left,right,tip),rng.choice(grass))
                travel.extend((0.,0.,.037*l,.037*l,.037*l,.037*l,.25*l))
    # Darker, connected hearts in the stubble. Size and spacing register
    # as the verge slips away under the wheels at the start of the climb.
    for x,y,count,scale in HEARTS:
        for j in range(count):
            t=x+rng.gauss(0,.44)
            s=y+rng.gauss(0,.65)
            h=scale*rng.uniform(.62,1.16)
            z=elevation(t,s)
            start=len(b.v)
            branched_tuft(b,rng,t,s,z,h,stalk,grass)
            travel.extend(.16*max(0.,p[2]-z)**1.32 for p in b.v[start:])
    ob=b.finish('Sheared grass')
    wind_in_brush(ob,b.v,travel,11)
    gravel.finish('Wind-scoured margin')

def hardstand():
    # Older pours, joint tar and ground-in marks share the top surface.
    # Even at a grazing angle there are no floating marks above the apron.
    b=Batch()
    p=Surface('Apron • cast bays','#B3A993')
    v=p.coords()
    xy=p.node('SeparateXYZ',v).outputs
    mul=lambda a,b:p.calc('MULTIPLY',a,b)
    add=lambda a,b:p.calc('ADD',a,b)
    sub=lambda a,b:p.calc('SUBTRACT',a,b)
    vals=p.vec('MULTIPLY',v,(.125,1/6.4,.11))
    grid=p.vec('FLOOR',vals)
    tile=p.node('TexWhiteNoise',grid).outputs[0]
    # Expansion gaps repeat, but weathering and tyre arcs extend across them.
    a=p.calc('PINGPONG',xy[0],4.)
    c=p.calc('PINGPONG',xy[1],3.2)
    joint=p.map(p.calc('MINIMUM',a,c),.012,.054,1.,0.)
    aggregate=p.noise(v,1.8,3.7,.63)
    fines=p.noise(v,.117,4.3,.59)
    tint=p.map(add(mul(fines,.74),mul(tile,.26)),.13,.78)
    pav=p.blend(tint,'#928673','#BBAF99')
    pav=p.blend(p.map(aggregate,.29,.64,.03,.21),pav,'#79756E')
    rubber=0.
    for x,y,r,lo,hi in TYRE_ARCS:
        u,vv=sub(xy[0],x),sub(xy[1],y)
        phase=p.calc('ARCTAN2',vv,u)
        mask=mul(p.map(phase,lo-.16,lo+.28),p.map(phase,hi+.21,hi-.15))
        radial=p.calc('SQRT',add(mul(u,u),mul(vv,vv)))
        width=p.calc('ABSOLUTE',sub(radial,r))
        mark=p.map(width,.28,.07)
        rubber=add(rubber,mul(mask,mark))
    wear=mul(rubber,p.map(fines,.31,.61,.08,.59))
    pav=p.blend(wear,pav,'#554B43')
    p.set('Base Color',p.blend(mul(joint,.48),pav,'#484137'))
    p.set('Roughness',p.map(aggregate,.29,.7,.59,.83))
    bump=p.node('Bump',.72,.021)
    p.put(sub(aggregate,joint),bump.inputs['Height'])
    p.set('Normal',bump.outputs[0])
    b.box((TX,SY,PAD-.16),(W,D,.32),p.mat)
    b.finish('Military hardstand')

def weathered(label,base_color,second,axis='Y',rough=.75,metal=0.):
    """Salt dragged down by rain. Wash varies by bay, never on world axes."""
    s=Surface(label,base_color,rough,metal)
    p=s.coords()
    v=s.vec('MULTIPLY',p,((1.45,.64,.115) if axis=='Y' else (.69,1.45,.115)))
    a=s.noise(v,.68,3.)
    b=s.noise(p,.143,2.)
    streak=s.calc('ADD',s.calc('MULTIPLY',a,.62),s.calc('MULTIPLY',b,.38))
    c=s.blend(s.map(streak,.32,.71),base_color,second)
    foot=.24 if label.startswith(('Door','Renewed')) else .45
    low=s.map(s.node('SeparateXYZ',p).outputs[2],.04,1.36,foot,0.)
    s.set('Base Color',s.blend(low,c,'#574C42'))
    s.set('Roughness',s.map(streak,.36,.72,rough+.12,rough-.13))
    return s.mat

def roofing(label,colour):
    s=Surface(label,colour,.61,.18)
    p=s.coords()
    y=s.node('SeparateXYZ',p).outputs[1]
    seam=s.calc('SINE',s.calc('MULTIPLY',y,2*pi/.217))
    wear=s.noise(s.vec('MULTIPLY',p,(.35,2.18,.56)),.31,3.3)
    s.set('Base Color',s.blend(s.map(wear,.27,.69,.04,.48),colour,'#827868'))
    s.set('Roughness',s.map(wear,.3,.74,.45,.76))
    b=s.node('Bump',.68,.016)
    s.put(seam,b.inputs['Height'])
    s.set('Normal',b.outputs[0])
    return s.mat

def canopy(i,b,w,d,h,eave,m):
    """Segmental steel roof on the end hangar. Workshops have gentler pitches."""
    hw=w/2
    rad=(hw*hw+(h-eave)**2)/(2*(h-eave))
    def top(x):
        if i==0: return h-rad+sqrt(rad*rad-x*x)
        if i in (3,4): return h-(h-eave)*(.5+x/w)
        return h-abs(x/hw)*(h-eave)
    div=36 if i==0 else 4
    layers=12 if i in (0,1) else 6
    starts=[-hw-.34+(w+.68)*k/div for k in range(div+1)]
    sections=[-d/2-.56+(d+.96)*k/layers for k in range(layers+1)]
    for a,c in zip(starts,starts[1:]):
        za,zc=top(a),top(c)
        for j,(y,v) in enumerate(zip(sections,sections[1:])):
            mat=m['repair'] if (i,j) in REPAIRS else m['tin']
            b.quad(((a,y,za),(c,y,zc),(c,v,zc),(a,v,za)),mat)
        for side,y in ((-1,sections[0]),(1,sections[-1])):
            fr=-d/2+.12 if side<0 else d/2-.21
            # Sculpted fascia and backed, inset gable.
            b.quad(((a,y,za-.19),(c,y,zc-.19),(c,y,zc),(a,y,za))[::(-side)],m['rail'])
            b.quad(((a,y,za-.19),(c,y,zc-.19),(c,fr,zc-.19),(a,fr,za-.19))[::side],m['lintel'])
            b.quad(((a,fr,eave-.52),(c,fr,eave-.52),(c,fr,zc-.19),(a,fr,za-.19))[::(-side)],m['cream'])
    for j in range(layers+1):
        y=sections[j]
        for a,c in zip(starts,starts[1:]):
            b.quad(((a,y-.048,top(a)+.026),(c,y-.048,top(c)+.026),
                    (c,y+.048,top(c)+.026),(a,y+.048,top(a)+.026)),m['batten'])
    for side in (-1,1):
        x=side*(hw+.28)
        z=top(x)
        b.box((x,0,z-.125),(.26,d+1.,.255),m['rail'])
        for y in (-d*.46,d*.08,d*.46):
            b.tube((x,y,.04),(x,y,z-.19),.096,m['batten'],7)
            b.tube((x,y,.27),(x+side*.32,y,.045),.105,m['rail'],7)
    return top

def clerestory(b,w,d,eave,top,m):
    # In the taxi picture, dark vents nested between pale piers, a wider
    # centre opening and a continuous band across the spring of the arch.
    front=-d/2
    for j in (-2,-1,0,1,2):
        x=j*w/7
        a=w/7*.29
        bottom=eave+.29
        top_z=min(top(x-a),top(x+a))-.56
        z=.5*(bottom+top_z)
        h=top_z-bottom
        b.box((x,front+.05,z),(2*a+.28,.22,h+.19),m['lintel'])
        b.box((x,front-.062,z),(2*a,.09,h),m['glass'] if j in (-2,0,1) else m['vent'])
        for k in (-1,0,1):
            b.box((x+k*a*.5,front-.14,z),(.084,.095,h+.22),m['batten'])
        n=6 if j in (2,-1) else 2
        for k in range(n):
            b.box((x,front-.17,bottom+(k+1)*h/(n+1)),(a*2+.13,.2,.108),m['rail'])
        b.box((x,front-.17,bottom-.056),(a*2+.46,.51,.2),m['stone'])
    for j in range(1,7):
        x=(j/7-.5)*w
        h=top(x)-eave-.11
        b.box((x,front+.03,eave+h*.5-.15),(.33,.29,h+.16),m['rail'])
    b.box((0,front-.23,eave-.21),(w+.24,.59,.44),m['rail'])

def doors(i,b,w,d,eave,n,m):
    """Shallow pockets behind different banks of rolling panels, some ajar."""
    front=-d*.5
    pitch=w/n
    gap=(.24,3.9,5.4,1.6,2.75)[i]
    leaf=eave-.51
    # Leave an actual recessed bay in each shed. Several stay almost shut.
    b.box((0,front+3.9,leaf*.5),(w-.74,.28,leaf),m['bay'])
    b.box((0,front+1.9,leaf+.03),(w-.26,3.86,.23),m['lintel'])
    split=(4,1,2,2,4)[i]
    for j in range(n):
        x=(j+.5)*pitch-w/2
        y=front+(.48 if j%2 else .31)
        if j==split:
            x+=gap
            y=front+.81
        paint=m['replacement'] if (i,j) in NEW_DOORS else m['leaf'+str((i+j)%3)]
        b.box((x,y,leaf*.5),(pitch-.11,.21,leaf-.08),paint)
        for sign in (-1,1):
            b.box((x+sign*(pitch*.5-.081),y-.11,leaf*.5),(.118,.12,leaf),m['rail'])
        b.box((x,y-.17,leaf*.48),(pitch-.11,.146,.212),m['rail'])
        # A low zinc shoe and two replaceable covers over the rollers.
        # Leave the gap under each leaf and wear the bottom of the panel.
        renew=(i,j) in NEW_DOORS
        b.box((x,y-.156,.132),(pitch-.18,.103,.138),
              m['stone'] if renew else m['shoe'])
        for sign in (-1,1):
            track=x+sign*(.5*pitch-.58)
            b.box((track,y-.217,.205),(.56,.057,.241),m['batten'])
            b.box((track,y-.236,.331),(.62,.092,.043),m['rail'])
        for q in (-1,0,1):
            b.box((x+q*pitch*.26,y-.136,leaf*.5),(.054,.065,leaf-.12),m['batten'])
        if j in (0,n-1):
            xx=x-.29*pitch
            b.box((xx,y-.22,1.19),(1.24,.112,2.38),m['wicket'])
            b.box((xx,y-.28,1.71),(.84,.066,.55),m['glass'])
            b.box((xx+.38,y-.32,1.07),(.18,.065,.081),m['stone'])
            b.box((xx,y-.309,.23),(1.2,.063,.37),m['shoe'])
            b.box((xx,y-.32,2.422),(1.36,.29,.11),m['stone'])
            for zz in (.37,1.17,2.11):
                b.box((xx-.612,y-.292,zz),(.078,.082,.162),m['rail'])
        # Stops and keepers at stile edges.
        b.box((x+.5*pitch-.38,y-.21,1.22),(.13,.13,.52),m['lintel'])
    b.box((0,front+.25,eave-.42),(w+.35,.8,.23),m['steel'])
    b.box((0,front+.07,eave-.32),(w+.63,1.15,.082),m['stone'])
    for sign in (-1,1):
        b.box((sign*(w*.5-.25),front+1.98,leaf*.5),(.5,4.18,leaf+.35),m['stone'])
        if i==0:
            # Bent metal rain leader at the corner of the curved roof.
            x=sign*(w*.5-.23)
            for a,c,r in (((x,front-.34,eave-.22),(x,front-.27,eave-.71),.087),
                          ((x,front-.27,eave-.71),(x,front-.27,.25),.081),
                          ((x,front-.27,.25),(x,front-.54,.078),.094)):
                b.tube(a,c,r,m['batten'],8)
            for z in (.61,2.81,5.4):
                b.box((x,front-.23,z),(.265,.315,.093),m['lintel'])

def flank(i,b,w,d,eave,m,rng):
    # Service windows and one salt-bleached replacement panel on each building.
    n=max(5,int(d/6.2))
    dy=(d-5.3)/n
    for side in (-1,1):
        x=side*w*.5
        for j in range(n):
            y=-d*.5+4.0+dy*(j+.5)
            b.box((x,y-.5*dy,eave*.48),(.44,.38,eave-.17),m['stone'])
            if side==(-1 if i%2==0 else 1) and j==(i+1)%n:
                b.box((x,y,eave*.47),(.145,dy-.31,eave*.87),m['bleach'])
            if j%5==i%5:
                b.box((x+side*.074,y,1.36),(.146,1.58,2.72),m['wicket'])
                b.box((x+side*.49,y,2.96),(1.08,2.54,.138),m['rail'])
                continue
            z=eave*.714
            b.box((x+side*.07,y,z),(.16,dy*.76,.97),m['glass'] if rng.random()>.28 else m['vent'])
            b.box((x+side*.21,y,z-.55),(.42,dy*.79,.14),m['batten'])
            for k in (-1,0,1):
                b.box((x+side*.169,y+k*dy*.19,z),(.12,.116,1.),m['stone'])
        b.box((x,1,.32),(.19,d-2.17,.65),m['plinth'])

def service_bay(i,b,w,d,m):
    """Dark loading pockets between sheds, each behind a narrow projecting roof."""
    u,span,depth,height=RETURNS[i]
    x=-.5*w
    y=d*u
    z=height
    b.box((x-.5*depth,y,.046),(depth+.3,span,.14),m['plinth'])
    b.box((x-.5*depth,y,z),(depth+.67,span+.41,.16),m['tin'])
    b.box((x-depth-.25,y,z-.12),(.134,span+.45,.23),m['rail'])
    b.box((x-.24,y,z*.49),(.264,span-.28,z-.18),m['bay'])
    for sign in (-1,1):
        b.box((x-depth,y+sign*(span*.5-.23),z*.5),(.174,.197,z),m['steel'])
        b.box((x-.48*depth,y+sign*(span*.5-.09),z*.48),(.96*depth,.18,z*.96),m['wall'])
    # Partly stacked wall leaves. The gap is deep enough to stay in shade.
    block=span*(.34+.09*(i%3))
    b.box((x-depth+.22,y+(-1)**i*(span-block)*.5,z*.46),(.123,block,z*.92),m['leaf1'])

def hangars():
    m=dict(cream=weathered('Chalk plaster','#BFBCA9','#E5E0CA'),
           wall=weathered('Limewash','#998972','#D5C9AA','X'),
           bleach=weathered('Salt bloom','#C8BCA3','#EBE5D7','X'),
           stone=paint('Cast concrete','#BEB29F'), plinth=paint('Watercourse','#756756'),
           lintel=paint('Old umber concrete','#736457'),
           tin=roofing('Oxidised roofing','#AFA99D'),
           repair=roofing('Replacement corrugation','#CBCAC1'),
           batten=paint('Spelter','#979283',.61,.27),
           rail=paint('Old dark frames','#898986',.62,.14),
           shoe=paint('Sliding door kick plates','#A69885',.71,.11),
           bay=paint('Service bay interior','#35383C'),
           steel=paint('Iron track','#665F57',.64,.29),
           glass=paint('Dusty lights','#5E6D74',.39,.21),
           vent=paint('Shuttered vents','#525657'),
           wicket=paint('Wicket','#868678'),
           replacement=weathered('Renewed leaf','#D6CEBE','#E5E2D8'))
    for j,(a,c) in enumerate((('#BBB8AD','#CEC8B8'),('#C1C4B9','#D9D5C8'),('#ACA999','#CAC1AA'))):
        m['leaf'+str(j)]=weathered('Door %d'%j,a,c,rough=.72,metal=.07)
    rng=Random(SHOP_SEED)
    for i,(t,s,w,d,h) in enumerate(MIL):
        b=Batch()
        eave=h*(.50,.817,.885,.89,.91)[i]
        b.box((0,2,eave*.5-.25),(w,d-4,eave+.19),m['wall'])
        top=canopy(i,b,w,d,h,eave,m)
        doors(i,b,w,d,eave,BAY_COUNT[i],m)
        if i==0:
            clerestory(b,w,d,eave,top,m)
        flank(i,b,w,d,eave,m,rng)
        service_bay(i,b,w,d,m)
        b.finish('Arch hangar' if not i else 'Workshop %d'%i,(t,s,PAD))


def apron_edge(elevation):
    """Only the southern corner of the military stand just enters the pan.
    A low service shed, three fuel drums and the slack boundary wires put
    scale into the drop between the sandy shoulder and the apron.
    """
    rng=Random(SHOP_SEED+719)
    tin=weathered('Salt bleached zinc','#D4D2CA','#E5E3DD','X',.34,.79)
    trim=paint('Drip course','#B0AAA0',.47,.29)
    roof=roofing('Shed corrugation','#A19281')
    joist=paint('Lintel ends','#7E7364')
    door=weathered('Door in sea air','#8C9A90','#B7C1B3',rough=.55,metal=.34)
    vent=paint('Grille shadow','#686C69',.54,.32)
    iron=paint('Sun bleached gate','#82796F',.72,.19)
    jamb=paint('Frame in plaster','#938C7B')
    rust=paint('Wire and ties','#756862',.81,.21)
    x=TX+.5*W-15.
    y=SY-.5*D+6.8
    b=Batch()
    # Sheet ends follow the fall, set in behind a low concrete toe.
    b.add([(1.+dx,dy,2.62+.093*dy if k else -.027)
           for k in (0,1) for dx,dy in ((-3.04,-1.685),(3.04,-1.685),(3.04,1.685),(-3.04,1.685))],
          [(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4)],tin)
    b.box((1.,0,.122),(6.16,3.43,.245),trim)
    b.box((1.,0,2.36),(6.15,3.42,.14),joist)
    # A shallow one-way fall to a rusted gutter.
    b.add([(dx,dy,2.605+.093*dy+dz) for dz in (0,.12) for dx,dy in
           ((-2.38,-2.2),(4.29,-2.2),(4.29,1.91),(-2.38,1.91))],
          [(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4)],roof)
    b.tube((-2.41,-2.21,2.43),(4.33,-2.21,2.41),.061,rust,6)
    b.tube((4.17,-2.21,2.41),(4.17,-2.21,.18),.054,rust,6)
    for dx in (-2.,-.3,1.99,3.97):
        b.box((dx,-1.93,2.457),(.132,.63,.142),joist)
    b.box((-1.03,-1.715,1.09),(1.23,.075,2.18),jamb)
    b.box((-1.03,-1.761,1.05),(1.06,.038,2.1),door)
    for c,side in [((.85,-1.7,1.87),False),((-2.055,-.41,1.87),True),((2.97,-1.7,1.87),False)]:
        width=1.51 if side else 1.17
        b.box(c,(.058,width,.57) if side else (width,.058,.57),vent)
        for k in range(3):
            xc=c[0]-(.036 if side else 0)
            yc=c[1]-(0 if side else .036)
            b.box((xc,yc,1.74+.137*k),(.09,width,.045) if side else (width,.09,.045),iron)
    barrel=[paint('Drum %d'%i,p,.46,.47) for i,p in enumerate(
        ('#817462','#75625B','#797C79'))]
    for i,(dx,dy) in enumerate(((-3.,.21),(-3.64,.42),(-3.73,-.28))):
        b.tube((dx,dy,0),(dx,dy,.909),.292,barrel[i],9)
        b.tube((dx,dy,.897),(dx,dy,.937),.31,iron,9)
    b.finish('Stores at the southern gate',(x,y,PAD),-.147)
    # Ordinary driven posts. Two wires sag between the ties. A slack bay
    # at the turn where the last upright has been pulled out of true.
    wood=paint('Posts in blown sand','#806E58')
    b=Batch()
    last=None
    heights=(.87,1.36)
    for i in range(21):
        t=x-31.+3.02*i+rng.uniform(-.09,.09)
        w=y-10.7+rng.uniform(-.16,.16)+max(i-15,0)*1.35
        z=elevation(t,w)
        a=(t,w,z-.27)
        lean=.35 if i==15 else rng.uniform(-.041,.046)
        tip=(t+lean,w+rng.uniform(-.035,.035),z+rng.uniform(1.44,1.59))
        b.tube(a,tip,rng.uniform(.053,.082),rng.choice([iron,wood,iron]),5,.052)
        ends=[Vector((t+lean*ht/1.53,w,z+ht)) for ht in heights]
        if last is not None:
            for u,v in zip(last,ends):
                low=(u+v)*.5
                low.z-=rng.uniform(.086,.159)+(.25 if i==16 else 0.)
                # Flat iron straps strung between the posts, edge on to the sky.
                dz=Vector((0.,0.,.019))
                b.quad((u-dz,low-dz,low+dz,u+dz),rust)
                b.quad((low-dz,v-dz,v+dz,low+dz),rust)
        last=ends
    b.finish('Stand boundary')

def masts():
    steel=paint('Nickel mast','#737574',.58,.22)
    ivory=paint('Weather-beaten antenna','#B6AD99',.63,.13)
    foot=paint('Pedestal','#978C7C')
    for i,(t,s,h) in enumerate(MASTS):
        b=Batch()
        if i==1:
            # The second pole is fixed to the pitched workshop roof.
            tx,_,w,_,rh=MIL[1]
            bottom=rh*(1.-.183*2*abs(t-tx)/w)
            b.box((0,0,bottom+.047),(.98,.94,.23),steel)
            b.tube((0,0,bottom+.10),(0,0,bottom+.54),.29,foot,10,.174)
            for k in (-1,1):
                b.tube((0,0,bottom+1.42),(0,k*.84,bottom-.012),.046,steel,6)
        else:
            bottom=.30
            b.box((0,0,.17),(.79,.76,.45),foot)
        b.tube((0,0,bottom),(0,0,h-.8),.136,steel,8,.075)
        b.tube((0,0,h-1.19),(0,0,h),.063,ivory,8,.041)
        b.tube((0,0,h-2.08),(0,0,h-1.94),.105,ivory,8)
        if i==0:
            b.box((0,0,h-.61),(1.89,.112,.107),steel)
            for sign in (-1,1):
                b.tube((.81*sign,0,h-.77),(.81*sign,0,h-.28),.045,ivory,7)
        elif i==1:
            # Offset pair of crossed dipoles visible behind the arched roof.
            for j,yaw in enumerate((.25,1.82)):
                b.box((0,0,h-.41-.51*j),(1.74,.082,.087),steel,yaw)
            b.tube((0,0,h-.25),(0,0,h+.53),.035,steel,6)
        elif i==2:
            b.tube((0,0,h-1.25),(.81,0,h-.45),.058,ivory,6)
            b.tube((.81,0,h-.87),(.81,0,h+.56),.059,steel,7)
        else:
            b.box((0,.19,h-.43),(.084,2.44,.096),steel)
            for j in range(6):
                b.box((0,.41*j-.91,h-.39),(1.4-.12*j,.051,.044),ivory)
        b.finish('Aerial %d'%i,(t,s,PAD),.19*i)

def tanks():
    shell=weathered('Tank shells','#988C79','#BAB3A3',rough=.71,metal=.12)
    rim=paint('Tank rims','#7A7269',.71,.12)
    cap=paint('Tank top','#B4AA9C',.68,.21)
    for i,(t,s,r,h) in enumerate(TANKS):
        b=Batch()
        b.tube((0,0,-.93),(0,0,.21),r+.39,rim,28)
        b.tube((0,0,.17),(0,0,h),r,shell,28)
        for step in (.28,h*.49,h-.11):
            b.tube((0,0,step),(0,0,step+.094),r+.041,rim,28)
        b.tube((0,0,h-.046),(0,0,h+.81),r+.135,cap,28,.74)
        b.tube((0,0,h+.78),(0,0,h+1.),.79,rim,14)
        b.tube((0,-r-.25,.23),(0,-r-.25,h+.55),.112,rim)
        b.tube((0,-r-.25,h+.55),(0,-r+.56,h+.55),.114,rim)
        b.tube((0,-r+.56,h+.56),(0,-r+.56,h+.008),.112,rim)
        b.tube((0,.67*r,h+.22),(0,.67*r,h+.76),.127,cap)
        b.tube((0,.67*r,h+.74),(0,.67*r,h+.93),.292,rim,10,.167)
        b.finish('Tank %d'%i,(t,s,Z-.012),.44*i)

def spindle(b,m,stations,n=12):
    """Elliptical sections normal to the transport's longitudinal axis."""
    v=[]
    for x,y,z,w,h in stations:
        v.extend((x,y+w*cos(2*pi*j/n),z+h*sin(2*pi*j/n)) for j in range(n))
    faces=[]
    for i in range(0,len(v)-n,n):
        for j in range(n):
            a=i+j
            k=i+(j+1)%n
            faces.append((a,k,k+n,a+n))
    b.add(v,faces,m,True)
    b.quad(v[:n][::-1],m)
    b.quad(v[-n:],m)

def lifting_surface(b,sections,m):
    v=[]
    for y,x,z,chord,gauge in sections:
        v.extend((x+f*chord,y,z+h*gauge) for f,h in
                 ((0,0),(.19,.32),(.56,.54),(.82,.52),(.97,.26),(1.,0),(.91,-.38),(.52,-.45),(.2,-.23)))
    n=len(v)//len(sections)
    f=[]
    for i in range(0,len(v)-n,n):
        for j in range(n):
            a=i+j
            k=i+(j+1)%n
            f.append((a,k,k+n,a+n))
    b.add(v,f,m,True)
    b.quad(v[:n][::-1],m)
    b.quad(v[-n:],m)

def transport():
    """Period unmarked aluminium twin on the east apron. Nose up on the
    two main legs, broad three-blade propellers stopped out of phase."""
    b=Batch()
    skin=paint('Silver dope','#ADAFAC',.51,.32)
    upper=paint('Ivory crown','#D2CFC2',.44,.14)
    dark=paint('Nacelle band','#716F6A',.51,.34)
    glass=paint('Cockpit glass','#364148',.33,.25)
    black=paint('Propeller blades','#2C3031',.51,.12)
    hub=paint('Spinners','#ACAFAF',.4,.54)
    tip=paint('Blade tips','#B8A068')
    tyre=paint('Parked rubber','#322E2D')
    def z(x): return 2.54+.155*x
    spindle(b,skin,[(x,0.,z(x)+o,r,r*h) for x,r,h,o in (
        (-9.30,.065,1,.32),(-8.65,.32,.87,.15),(-7.4,.55,.94,.0),
        (-4.94,.92,.96,0.),(-3.10,1.13,1.04,0.),(-1.7,1.223,1.07,0.),
        (5.4,1.23,1.06,0.),(6.38,1.16,1.08,0.),(7.12,1.045,1.08,-.06),
        (7.81,.89,.84,-.26),(8.55,.76,.77,-.37),(9.05,.53,.74,-.4),
        (9.32,.10,.65,-.39))],16)
    # Fuselage glazing and low-set, tapered wings with rising outer panels.
    for sign in (-1,1):
        for j in range(9):
            x=5.31-j*.883
            b.box((x,sign*1.194,z(x)+.18),(.486,.095,.466),glass)
        b.quad([(6.21,1.26*sign,z(6.21)+.15),(7.89,1.01*sign,z(7.89)+.14),
                (7.36,.876*sign,z(7.36)+.65),(6.14,1.09*sign,z(6.14)+.74)],glass)
        b.quad([(7.89,1.01*sign,z(7.89)+.14),(8.03,.041*sign,z(8.03)+.19),
                (7.51,.052*sign,z(7.51)+.83),(7.36,.876*sign,z(7.36)+.65)],glass)
        b.tube((7.2,1.066*sign,z(7.2)+.11),(7.05,.971*sign,z(7.05)+.75),.046,upper,6)
        def wing(rows,material):
            lifting_surface(b,[(sign*y,x,h,c,k) for y,x,h,c,k in rows][::sign],material)
        wing(((.79,-2.81,1.74,5.13,.542),(4.10,-2.66,1.77,4.93,.51),
              (8.2,-2.43,2.23,3.78,.34),(12.9,-2.25,2.72,2.18,.19),
              (13.98,-2.12,2.86,1.57,.115),(14.25,-1.69,2.90,.65,.06)),skin)
        wing(((0.,-9.2,1.57,3.21,.31),(3.68,-8.9,1.83,1.96,.15),
              (5.07,-8.34,1.94,.95,.06)),upper)
        y=sign*4.18
        spindle(b,dark,[(x,y,h,r,r*1.05) for x,h,r in
                         ((-.85,1.63,.31),(.92,1.91,.63),(2.0,2.14,.744),
                          (3.15,2.34,.842),(3.75,2.41,.842),(3.83,2.43,.766))],14)
        b.tube((3.81,y,2.43),(3.89,y,2.45),.73,black,14)
        b.tube((3.865,y,2.45),(4.24,y,2.51),.238,hub,12,.14)
        for j in range(3):
            a=2*pi*j/3+.71*sign
            def prop(r,w):
                return (4.09-.154*r*sin(a),y+r*cos(a)-w*sin(a),2.49+r*sin(a)+w*cos(a))
            b.quad([prop(.13,-.056),prop(1.17,-.124),prop(1.72,-.046),prop(1.72,.075),
                    prop(1.1,.13),prop(.13,.056)],black)
            b.quad([prop(1.72,-.046),prop(1.85,-.01),prop(1.85,.046),prop(1.72,.075)],tip)
        b.tube((1.72,y-.212,.508),(1.72,y+.212,.508),.519,tyre,16)
        for k in (-1,1):
            b.tube((1.72,y+k*.19,.508),(1.72,y+k*.27,.508),.233,dark,10)
            b.tube((1.72,y+k*.249,.508),(1.81,y+k*.275,1.635),.073,hub,7)
            b.tube((1.72,y+k*.25,.55),(.57,y+k*.16,1.47),.044,dark,6)
    # Rounded rudder, a separate little wheel beneath the keel.
    edge=((-9.45,1.27),(-9.80,2.65),(-9.42,4.79),(-9.02,5.16),(-8.21,5.18),
          (-7.52,4.85),(-6.34,3.43),(-5.27,2.47),(-5.26,1.87))
    n=len(edge)
    b.add([(x,k*.135,h) for k in (-1,1) for x,h in edge],
          [tuple(reversed(range(n))),tuple(range(n,n*2))]+
          [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],upper)
    b.tube((-7.82,-.125,.221),(-7.82,.125,.221),.234,tyre,12)
    b.tube((-7.82,0,.23),(-7.39,0,1.08),.089,dark,8)
    b.finish('Twin prop transport',(*TRANSPORT,PAD),radians(-23.))

def utility(elevation):
    # A parked, short-wheelbase utility on the second sandy pull-off.
    # Local -Y points back toward 03. Match the ground at all four tyres.
    t,s=car_spot()
    yaw=CAR_YAW
    axle,track_half=.5*CAR_AXLE,CAR_HALF_TRACK
    def under(x,y):
        return elevation(t+x*cos(yaw)-y*sin(yaw),s+x*sin(yaw)+y*cos(yaw))
    feet=[(a*track_half,b*axle) for a in (-1,1) for b in (-1,1)]
    z=.25*sum(under(*p) for p in feet)
    roll=.25*sum((under(x,y)-z)/x for x,y in feet)
    pitch=.25*sum((under(x,y)-z)/y for x,y in feet)
    b=Batch()
    olive=paint('Service green','#5B6151',.51,.11)
    cowl=paint('Faded top','#747867',.51,.17)
    cover=paint('Dusty canvas sun sheet','#A59B82',.79)
    # The oblique front catches the dusty sky. The side lights turn
    # slightly inwards under the roof and are shaded by its overhang.
    pane=paint('Auto glass','#85959C',.145,.55)
    side_pane=paint('Side glass in shade','#728793',.168,.47)
    seal=paint('Windscreen rubber','#343835',.55)
    bright=paint('Alloy cap','#A0A8A7',.34,.51)
    tread=paint('Dry rubber','#312D2C')
    sole=paint('Tyre sidewalls','#282829')
    dusty=paint('Caked rim','#716A59',.6,.08)
    bumper=paint('Steel step','#52504E',.47,.27)
    rear=paint('Oxide reflex','#622F2A',.47)
    # At speed the gap under a completely bare chassis reads as daylight
    # through the tyres. Carry the ladder frame on a pair of live axles.
    b.box((0,-.025,.505),(1.36,3.38,.29),tread)
    for sign in (-1,1):
        b.box((sign*.464,-.045,.352),(.126,3.32,.174),bumper)
        b.tube((-.695,sign*axle,.375),(.695,sign*axle,.375),.066,seal,7)
        b.tube((-.16,sign*axle,.36),(.15,sign*axle,.36),.159,seal,9)
        b.box((sign*.694,axle+.421,.384),(.322,.037,.46),tread)
    b.box((-.251,.038,.336),(.56,1.16,.213),olive)
    b.tube((.279,-.863,.29),(.279,1.024,.29),.061,bumper,7)
    b.tube((.279,.03,.29),(.279,.81,.29),.106,dusty,8)
    b.box((0,.595,.86),(1.62,2.36,.58),olive)
    b.box((0,-1.115,.824),(1.60,1.1,.48),olive)
    b.box((0,-1.12,1.087),(1.26,1.12,.18),cowl)
    b.add([(dx,dy,height) for half,front,height in ((.711,-.593,1.127),(.665,-.403,1.72))
           for dx,dy in ((-half,front),(half,front),(half,1.744),(-half,1.744))],
          [(3,2,1,0),(4,5,6,7),(1,2,6,5),(2,3,7,6),(3,0,4,7)],side_pane)
    b.box((0,.69,1.758),(1.61,2.23,.119),cowl)
    b.box((0,.69,1.816),(1.57,2.19,.076),cover)
    b.box((0,.69,1.854),(1.396,2.08,.045),cover)
    for sign in (-1,1):
        b.box((.762*sign,.69,1.783),(.06,2.204,.141),cover)
    b.box((0,.68,1.711),(1.66,2.29,.048),bright)
    b.box((0,-1.764,.5),(1.893,.198,.16),bumper)
    b.box((0,1.808,.53),(1.815,.19,.12),bumper)
    b.box((0,-1.68,.833),(.843,.073,.395),tread)
    for j in range(6):
        b.box((0,-1.725,.676+.058*j),(.863,.025,.018),bumper)
    # Raked flat windshield with a narrow central mullion.
    b.quad([(-.711,-.593,1.127),(.711,-.593,1.127),(.665,-.403,1.72),(-.665,-.403,1.72)],pane)
    b.tube((0,-.596,1.121),(0,-.409,1.723),.022,seal,6)
    b.box((0,-.591,1.155),(1.462,.056,.069),olive)
    b.box((0,-.433,1.683),(1.504,.05,.045),bright)
    for a in (-1,1):
        b.box((a*.798,.62,.994),(.077,2.32,.073),cowl)
        b.box((a*.826,-.092,.46),(.181,.967,.062),bumper)
        b.box((a*.801,.675,1.712),(.066,2.23,.033),bright)
        b.tube((a*.72,-.597,1.12),(a*.675,-.4,1.72),.058,olive,6)
        b.tube((a*.586,-1.765,.882),(a*.586,-1.6,.882),.117,bright,14)
        for y in (.402,.99,1.681):
            b.tube((a*.719,y,1.12),(a*.675,y,1.731),.063,olive,6)
        b.box((a*.68,1.77,.905),(.146,.086,.24),rear)
        b.box((a*.871,-.459,1.329),(.281,.04,.043),bumper)
        b.box((a*.981,-.467,1.396),(.13,.06,.158),bumper)
        b.box((a*.81,.259,1.029),(.091,.175,.034),bright)
        for y in (-axle,axle):
            b.box((a*.68,y,.838),(.343,.97,.207),olive)
            b.box((a*.681,y,.954),(.378,1.025,.053),cowl)
    b.tube((0,1.762,1.14),(0,1.992,1.14),.37,tread,18)
    b.tube((0,1.981,1.14),(0,2.018,1.14),.197,dusty,14)
    for x,y in feet:
        # A little squat in the loose material at the edge of the road.
        wz=under(x,y)-z-x*roll-y*pitch+.365
        for r,inner,outer,m in ((.41,.82,1.2,tread),(.379,1.19,1.222,sole),
                                (.222,1.218,1.245,dusty),(.103,1.241,1.27,bumper)):
            b.tube((x*inner,y,wz),(x*outer,y,wz),r,m,18)
    ob=b.finish('Stopped utility',(t,s,z),yaw)
    ob.rotation_euler.x=math.atan(pitch)
    ob.rotation_euler.y=-math.atan(roll)

def layout_materials(collection):
    """Keep the editable ramps and textures upstream of their consumers."""
    for mat in {m for ob in collection.objects for m in ob.data.materials}:
        graph=mat.node_tree
        if len(graph.nodes)<3:
            continue
        rank={}
        def visit(node,k):
            if rank.get(node,-1)>=k:
                return
            rank[node]=k
            for pin in node.inputs:
                for link in pin.links:
                    visit(link.from_node,k+1)
        visit(graph.nodes.get('Material Output'),0)
        bottom={}
        for node,k in rank.items():
            node.location=(370-316*k,bottom.get(k,240))
            step=900 if node.type=='BSDF_PRINCIPLED' else 510 if node.type in (
                'TEX_NOISE','TEX_COORD','VECTOR_ROTATE','VECT_MATH','TEX_WHITE_NOISE') else 365
            bottom[k]=node.location.y-step
            if node.label:
                node.width=max(node.width,238)

def build():
    collection=bpy.data.collections.new('COAST')
    bpy.context.scene.collection.children.link(collection)
    atlantic()
    breakers()
    elevation=plateau()
    crest=sand_caps(elevation)
    outcrops(crest)
    scrub(crest)
    stubble(elevation)
    hardstand()
    hangars()
    apron_edge(elevation)
    transport()
    masts()
    tanks()
    utility(elevation)
    layout_materials(collection)
