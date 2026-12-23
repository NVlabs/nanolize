"""The sealed third floor | MOCR-2 | the survey is in base.py, all dimensions in m.

+Y faces the screens. Carpet tops are the four chair datums. Wall services
never leave the outboard margin. The room ends at the gallery glass plane.

Layout: constants and finishes, batched mesh builder, carpet and steps,
partitions and service fittings, acoustic grid, then the seven practicals.
Most of the roof is seen only by reflection from the gallery camera. The
off-centre wall light and dark windows matter more than the ceiling lamps.
"""
import math
import random

import bpy
from mathutils import Vector
import base as B
import shared

SEED = 19690720
W = B.HALF_W
FRONT, BACK = B.FRONT_Y, B.GLASS_Y
TIERS, ROOFS = B.TIERS, B.CEILINGS
SIDES = (-1, 1)
# Bright groups are named for look.py. Each tuple contains label, X, strip
# overhead, offset below the ceiling, target, source size, watts and spread.
STRIP_POWERS = (80., 122., 110., 147.)
GROUPS = (('Pool',-3.88,2,.372,'CAP_M',(3.60,1.40),110.,46),
          ('Vest',1.08,3,.211,'FLIGHT',(1.83,.52),32.,32),
          ('Trench',4.27,1,.225,'GUIDO',(2.75,.51),27.,38))
TEMP_K = 4100.
STRIP_FILTER = (.720,.961,1.349)
GROUP_FILTER = (.720,.991,1.451)

# Ceiling inlaid hardware. Indices are zero-based across then back.

TILE_WIDTH = .6096
STRIP_X = tuple(i*5*TILE_WIDTH for i in range(-3,4))
RETURN_X = tuple(i*TILE_WIDTH for i in (-13,-5,3,11))
PILOT_X = (-7*TILE_WIDTH,-3*TILE_WIDTH)
TROFFER_LENGTH,TROFFER_DEPTH = 2.622,.3048
N_LOUVRES = 6
GRID_HALF_COUNT = math.ceil(W/TILE_WIDTH - .5)
DEAD = (1, 12, 18, 26)
REGLAZED = (3, 13, 15)
STAINED = (0, 3, 4, 10, 11, 14)

SPRINKLERS = ((0,3.78,-1.47),(1,-3.8,-2.48),(2,3.55,-6.11),(3,.1,-9.58))
JETS = ((0,-4.15,-1.27),(0,1.48,-1.27),(2,-7.45,-6.25),
        (2,7.40,-6.25),(4,-6.08,-16.22),(4,6.14,-16.22))
OFF_SEAMS = ((1,1,7),(1,2,29),(4,3,21))

# Partitions and side services
N_END_PANELS = 16
N_TROUGH_BAYS = 12
N_PORT = 5
PORT_START, PORT_PITCH = -3.35, 1.525
PORT_END = PORT_START - N_PORT * PORT_PITCH
PORT_SILL, PORT_TOP = .94, 2.48
# A few degrees more rearward tilt on the west bank keep the spill from
# the tables in the top of the glass. Both banks use the same rough opening.
PORT_RAKE = {-1:(.202,.214,.242,.229,.216), 1:(.139,.145,.156,.172,.173)}
PORT_D = -.022
FILES = {(-1,0):(.23,2), (-1,1):(.12,4), (1,0):(.23,3)}
PIERS = {-1:4, 1:3}
PIER_CODES = {-1:'F14', 1:'H14'}
WASH = {-1:(1,3,5,7,9),1:(1,3,6,8,10)}
UNPOWERED = {-1:(2,4),1:(4,7)}
DOORS = (-1.37, -15.53)
FIRE_Y = -2.79
REPLACED = { -1:{1,4,9,15}, 1:{2,7,12} }
BLANKS = {-1:(-3.78,-6.84,-8.98), 1:(-5.24,-8.61)}
CORNICE = 3.902
HEAD = 5.327
DOOR_WIDTH, DOOR_HEIGHT = 1.16, 2.154
FIRE_WIDTH, FIRE_LOW, FIRE_HIGH = .476,.241,1.228
CAB_Y, CAB_W = -13.557,1.028
CAB_LOW, CAB_HIGH = B.FLOOR[-1]+.168,B.FLOOR[-1]+1.93
PORT_W = PORT_PITCH*N_PORT
PORT_C = (PORT_END+PORT_START)*.5

# Loop pile over the access floor. A run is six two-foot panels across.
NAP_SIZE = (3264,1536)
CARPET = 'dirty_carpet'

TRACKS = ('BOOSTER','GUIDO','CAP_L','EECOM','FLIGHT','FAO')
FLOOR_LANES = (-4.99,-8.53,-11.88,-15.42)
TURNOUT = {'CAP_L':(.54,.86), 'SURGEON':(-.64,.79), 'CONTROL':(.59,.82),
           'PROCED':(.47,.94), 'FAO':(-.43,.97), 'DIR':(-.53,1.07)}
# Old water marks and pin burns, grouped where staff stand out of the way.
DROPS = ((-10.09,-4.91,.087),(-9.95,-4.96,.023),(-9.97,-4.87,.017),
         (-10.46,-7.91,.111),(-10.68,-7.88,.038),(10.83,-6.654,.028),
         (10.67,-6.865,.046),(10.85,-7.12,.021),(9.53,-2.82,.088),
         (9.59,-2.98,.028),(4.21,-13.74,.051),(-4.16,-8.382,.037))
REPAIRS = {1:-5.8,3:3.942}
ROLL_VALUE = (.00,.024,-.018,.01,-.02,.028,-.024)
N_HEEL_MARKS = (2,5)

def _object(name, data, point=(0.,0.,0.)):
    ob = bpy.data.objects.new('ROOM_'+name, data)
    _room.objects.link(ob)
    ob.location = point
    return ob

def _material(name, color, rough=.54, metal=0., glow=0.):
    m = bpy.data.materials.new('ROOM_'+('EMIT_' if glow else '')+name)
    m.diffuse_color = shared._rgba(color)
    m["swatch"] = color
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if glow:
        p.inputs['Emission Color'].default_value = m.diffuse_color
        p.inputs['Emission Strength'].default_value = glow
        m.cycles.emission_sampling = 'NONE'
    M[name] = m
    return m

def node(m,kind,x,y,label=''):
    n = m.node_tree.nodes.new('ShaderNode'+kind)
    n.location = (x,y)
    if label:
        n.label = label
    return n

def plug(m,out,inp):
    m.node_tree.links.new(out,inp)

def remap(m,src,limits,values,x,y):
    n = node(m,'MapRange',x,y)
    for i,val in enumerate((*limits,*values),1):
        n.inputs[i].default_value = val
    plug(m,src,n.inputs[0])
    return n.outputs[0]

def grain(m,src,stretch,x,y,label):
    q = node(m,'VectorMath',x,y,label)
    q.operation = 'MULTIPLY'
    q.inputs[1].default_value = stretch
    plug(m,src,q.inputs[0])
    n = node(m,'TexNoise',x+185,y)
    n.inputs['Scale'].default_value = 1.
    n.inputs['Detail'].default_value = 2.7
    n.inputs['Roughness'].default_value = .57
    plug(m,q.outputs[0],n.inputs['Vector'])
    return n.outputs['Fac']

def scale_color(m,tone,v,x=-360,y=310):
    n = node(m,'VectorMath',x,y)
    n.operation = 'SCALE'
    if isinstance(tone,str):
        n.inputs[0].default_value = shared._rgba(tone)[:3]
    else:
        plug(m,tone,n.inputs[0])
    plug(m,v,n.inputs['Scale'])
    return n.outputs[0]

def texture(name,stretch=(5.,5.,5.),value=.11,batch=.055,rough=.085,relief=0.):
    """Vary by installed panel and separately by use. Coordinates in metres."""
    m = M[name]
    p = m.node_tree.nodes.get('Principled BSDF')
    g = node(m,'NewGeometry',-1330,240)
    n = grain(m,g.outputs['Position'],stretch,-1120,180,'Surface')
    v = remap(m,n,(.22,.78),(1.-value,1.+value),-680,190)
    c = scale_color(m,'#'+m['swatch'],v,-467,224)
    if batch:
        r = remap(m,g.outputs['Random Per Island'],(0.,1.),(1.-batch,1.+batch),-740,470)
        c = scale_color(m,c,r,-242,340)
    plug(m,c,p.inputs['Base Color'])
    a = p.inputs['Roughness'].default_value
    plug(m,remap(m,n,(.23,.77),(min(.995,a+rough),max(.006,a-rough)),-451,-6),p.inputs['Roughness'])
    if relief:
        b = node(m,'Bump',-277,-245)
        b.inputs['Strength'].default_value = .48
        b.inputs['Distance'].default_value = relief
        plug(m,n,b.inputs['Height'])
        plug(m,b.outputs[0],p.inputs['Normal'])

def window_light(m):
    """Thin clear plate. Approximate the two near-parallel interfaces for
    shadow paths only, so the unlit sill behind can receive bounced light."""
    tree = m.node_tree
    p = tree.nodes.get('Principled BSDF')
    # A little dust adheres to the putty and the foot of each light.
    # Wiping leaves long soft arcs in the return, never a painted image.
    pos = tree.nodes['Geometry'].outputs['Position']
    axes = node(m,'SeparateXYZ',-1100,-410)
    plug(m,pos,axes.inputs[0])
    dist = node(m,'Math',-906,-670)
    dist.operation = 'SUBTRACT'
    dist.inputs[0].default_value = PORT_START
    plug(m,axes.outputs[1],dist.inputs[1])
    edge = node(m,'Math',-712,-663)
    edge.operation = 'PINGPONG'
    edge.inputs[1].default_value = PORT_PITCH*.5
    plug(m,dist.outputs[0],edge.inputs[0])
    bottom = node(m,'Math',-878,-398)
    bottom.operation = 'SUBTRACT'
    bottom.inputs[1].default_value = PORT_SILL+.158
    plug(m,axes.outputs[2],bottom.inputs[0])
    nearest = node(m,'Math',-494,-542)
    nearest.operation = 'MINIMUM'
    plug(m,edge.outputs[0],nearest.inputs[0])
    plug(m,bottom.outputs[0],nearest.inputs[1])
    marks = grain(m,pos,(2.,7.,23.),-1140,-890,'Chamois')
    factor = remap(m,marks,(.21,.81),(.24,1.),-603,-948)
    haze = node(m,'Math',-116,-636)
    haze.operation='MULTIPLY'
    plug(m,remap(m,nearest.outputs[0],(.046,.172),(1.,.12),-301,-674),haze.inputs[0])
    plug(m,factor,haze.inputs[1])
    plug(m,remap(m,haze.outputs[0],(0.,1.),(.976,.907),120,-446),p.inputs['Transmission Weight'])
    rough = p.inputs['Roughness']
    old = rough.links[0].from_socket
    c = node(m,'Math',-158,-35)
    c.operation = 'MULTIPLY_ADD'
    plug(m,haze.outputs[0],c.inputs[0])
    c.inputs[1].default_value=.082
    plug(m,old,c.inputs[2])
    plug(m,c.outputs[0],rough)
    p.inputs['IOR'].default_value = 1.517
    clear = node(m,'BsdfTransparent',258,172)
    clear.inputs[0].default_value = (.865,.91,.905,1.)
    path = node(m,'LightPath',220,565)
    mix = node(m,'MixShader',495,302)
    plug(m,path.outputs['Is Shadow Ray'],mix.inputs[0])
    plug(m,p.outputs[0],mix.inputs[1])
    plug(m,clear.outputs[0],mix.inputs[2])
    surface = tree.nodes.get('Material Output')
    surface.location = 710,288
    plug(m,mix.outputs[0],surface.inputs['Surface'])

def opal_edge(m):
    """Less of the tube passes through the prismatic guard at a grazing
    angle. Small differences in output between fittings on the same run."""
    p = m.node_tree.nodes['Principled BSDF']
    # Leave strength free for the lighting pass.
    g = node(m,'NewGeometry',-1070,420)
    a = node(m,'LayerWeight',-1070,170)
    a.inputs['Blend'].default_value = .28
    transmission = remap(m,a.outputs['Fresnel'],(.05,.65),(1.06,.30),-850,140)
    power = remap(m,g.outputs['Random Per Island'],(0.,1.),(.78,1.21),-850,415)
    product = node(m,'Math',-590,270)
    product.operation = 'MULTIPLY'
    plug(m,transmission,product.inputs[0])
    plug(m,power,product.inputs[1])
    # A little tube-end blackening shows through the rolled edge. Use the
    # actual four-foot fittings, not a world-space stripe across the room.
    y = node(m,'SeparateXYZ',-1320,-150)
    plug(m,g.outputs['Position'],y.inputs[0])
    dist = node(m,'Math',-1120,-150)
    dist.operation='SUBTRACT'
    dist.inputs[0].default_value=FRONT
    plug(m,y.outputs[1],dist.inputs[1])
    phase = node(m,'Math',-920,-150)
    phase.operation = 'PINGPONG'
    phase.inputs[1].default_value = .5*(FRONT-BACK)/N_TROUGH_BAYS
    plug(m,dist.outputs[0],phase.inputs[0])
    sock = remap(m,phase.outputs[0],(.18,.43),(.42,1.04),-709,-121)
    roll = node(m,'Math',-386,43)
    roll.operation = 'MULTIPLY'
    plug(m,product.outputs[0],roll.inputs[0])
    plug(m,sock,roll.inputs[1])
    plug(m,scale_color(m,m['swatch'],roll.outputs[0],-202,323),p.inputs['Emission Color'])

def ballast(m):
    """One old side fitting sags twice early in S2. No pulse on the hold.
    Key only its local phosphor and diffuser, never the banks over the crew."""
    tree=m.node_tree
    k=tree.nodes['Principled BSDF'].inputs['Emission Strength']
    initial=k.default_value
    for f,gain in ((1,1.),(9,.994),(12,.871),(16,.986),(21,1.),
                   (24,.902),(25,.882),(31,.995),(38,1.)):
        k.default_value=initial*gain
        k.keyframe_insert(data_path='default_value',frame=B.at_second(B.seconds(f,'S2')))
    tree.animation_data.action.name=m.name+'_Ballast'

def low_scuffs(name):
    """Dulling below the wainscot and occasional marks along the trolley path."""
    m = M[name]
    p = m.node_tree.nodes['Principled BSDF']
    g = m.node_tree.nodes.get('Geometry')
    pos = g.outputs['Position']
    height = node(m,'SeparateXYZ',-1040,-221)
    plug(m,pos,height.inputs[0])
    fade = remap(m,height.outputs[2],(.28,1.12),(1.,0.),-816,-241)
    drag = grain(m,pos,(6.,4.5,29.),-1245,-520,'Shoe rub')
    low = remap(m,drag,(.25,.63),(.461,.012),-736,-485)
    mix = node(m,'Math',-552,-248)
    mix.operation='MULTIPLY'
    plug(m,fade,mix.inputs[0])
    plug(m,low,mix.inputs[1])
    v = node(m,'Math',-267,580)
    v.operation='SUBTRACT'
    v.inputs[0].default_value=1.
    plug(m,mix.outputs[0],v.inputs[1])
    sock=p.inputs['Base Color']
    col=sock.links[0].from_socket
    plug(m,scale_color(m,col,v.outputs[0],-40,481),sock)

def push_marks(name):
    """An accumulation of prints above and below the turned lever.
    Long, diffuse smears across the casing. A few inches near the grip
    have been polished through repeated use."""
    m=M[name]
    p=m.node_tree.nodes['Principled BSDF']
    pos=m.node_tree.nodes['Geometry'].outputs['Position']
    at=(W if name=='EastDoor' else -W,
        DOORS[0]+(.353 if name=='EastDoor' else -.359),1.116)
    d=node(m,'VectorMath',-1431,-845,'Latch')
    d.operation='SUBTRACT'
    plug(m,pos,d.inputs[0])
    d.inputs[1].default_value=at
    v=node(m,'VectorMath',-1230,-834)
    v.operation='MULTIPLY'
    plug(m,d.outputs[0],v.inputs[0])
    v.inputs[1].default_value=(1.,5.7,2.78)
    radius=node(m,'VectorMath',-1025,-804)
    radius.operation='LENGTH'
    plug(m,v.outputs[0],radius.inputs[0])
    wear=remap(m,radius.outputs['Value'],(.19,1.27),(1.,0.),-825,-830)
    mark=grain(m,pos,(3.,14.,6.),-1350,-1163,'Hand wear')
    stain=node(m,'Math',-564,-1088)
    stain.operation='MULTIPLY'
    plug(m,wear,stain.inputs[0])
    plug(m,remap(m,mark,(.26,.74),(.35,1.),-873,-1173),stain.inputs[1])
    base=p.inputs['Base Color']
    pigment=base.links[0].from_socket
    plug(m,scale_color(m,pigment,remap(m,stain.outputs[0],(0.,1.),(1.,.39),-295,-823),133,329),base)
    r=p.inputs['Roughness']
    polish=node(m,'Math',-37,-536)
    polish.operation='MULTIPLY_ADD'
    plug(m,stain.outputs[0],polish.inputs[0])
    polish.inputs[1].default_value=-.265
    plug(m,r.links[0].from_socket,polish.inputs[2])
    plug(m,polish.outputs[0],r)

def _finishes():
    _material('Loom', B.TILE, .90)
    _material('Seal', shared.CARBON, .74)
    _material('Void', '0F1012', .85)
    _material('Cove', '393733', .65)
    _material('Board', '96968F', .68)
    _material('Limestone', 'ADADA2', .73)
    _material('Pear', '999D94', .53)
    _material('Frame', '888B87', .405, .54)
    _material('Dural', shared.DURAL, .32, .82)
    _material('Pewter', '5F6260', .495, .76)
    _material('Lacquer', 'A4A89D', .47, .18)
    _material('Door', '858882', .54)
    _material('WestDoor', '868B87', .51)
    _material('EastDoor', 'ABA99F', .49)
    _material('Kick', 'C3C2B8', .43, .38)
    _material('BrassKick', 'BAA67F', .44, .34)
    _material('Shoe', '424039', .62, .085)
    _material('Flange', '87877D', .54, .62)
    _material('Plenum', '504D49', .80)
    _material('Hood', '716F67', .61)
    _material('Putty', '948E7C', .69)
    _material('Shade', '555852', .92)
    _material('Acoustic', '9C988E', .81)
    _material('Grille', '696B67', .45, .42)
    _material('Old', '625548', .68, .28)
    _material('SmokeTrim', '847764', .46, .36)
    _material('Filler', 'C5C4B1', .65)
    _material('Repaint', '7D806F', .61)
    _material('Glass', 'D3E3DE', .011)
    lens=_material('Coated', '1F2535', .039, .23)
    lens.node_tree.nodes['Principled BSDF'].inputs['IOR'].default_value=1.71
    _material('Pivot', 'B5B5A9', .332, .34)
    texture('Pivot',(22.,15.,6.),value=.23,batch=.092,rough=.135)
    _material('Casting', '7C807A', .36, .30)
    _material('Shell', '535B58', .33, .48)
    _material('Tank', '912E21', .31, .22)
    _material('Valve', 'A99569', .31, .78)
    _material('Manila', 'CAB683', .83)
    _material('Sticker', 'B7BCAB', .6)
    _material('Tube','DFE0D6',.32,glow=.28)
    _material('Porcelain',shared.PORCELAIN,.45)
    _material('EnamelInk','343333',.57)
    _material('Cloud','C7CABE',.68)
    _material('Pearl', 'E6E6DA', .53, glow=.155)
    _material('Opal', 'CFC4A7', .56, glow=.112)
    _material('Trough', 'E0DED5', .48, glow=.163)
    _material('Recess', 'DEE6DA', .61, glow=1.66)
    _material('Grating','2F3434',.51,.23)
    _material('Ivory', 'DEC598', .54, glow=.133)
    _material('OldCell', 'E0CCA5', .57, glow=.78)
    _material('WestGlass','DBBD8C',.56,glow=.112)
    _material('WestCell','E5CDA7',.60,glow=.755)
    _material('Ceramic', 'D7EBE7', .48, glow=.250)
    _material('Sleeve', 'DFDCCB', .53, glow=.183)
    _material('NewCell', 'D7E6E0', .6, glow=2.42)
    _material('Pilot', '991B25', .34, glow=.094)
    for code in ('Board','Limestone'):
        texture(code,(12.,10.,5.),value=.095,batch=.107,rough=.153,relief=.00081)
    for code in ('Pear','Door','Lacquer','Plenum'):
        texture(code,(30.,24.,15.),value=.082,batch=.056,rough=.12,relief=.00054)
    for code in ('Frame','Pewter','Grille','Cove','Dural','Shoe'):
        texture(code,(18.,10.,29.),value=.14,batch=.09,rough=.12)
    texture('Acoustic',(17.,14.,4.),value=.075,batch=.044,rough=.08)
    for code in ('Kick','BrassKick'):
        texture(code,(22.,6.,57.),value=.49,batch=.06,rough=.227,relief=.0011)
    for code in ('EastDoor','WestDoor'):
        texture(code,(7.,13.,6.),value=.135,batch=0.,rough=.15,relief=.0009)
        low_scuffs(code)
        push_marks(code)
    texture('SmokeTrim',(15.,9.,24.),value=.34,batch=.20,rough=.2)
    texture('Flange',(7.,16.,21.),value=.64,batch=.17,rough=.29,relief=.0012)
    texture('Hood',(10.,9.,2.1),value=.159,batch=.161,rough=.17,relief=.0015)
    texture('Glass',(.61,1.54,.81),value=.04,batch=.028,rough=.009,relief=.0022)
    window_light(M['Glass'])
    for code in ('Ceramic','Trough','Ivory','WestGlass','Sleeve'):
        opal_edge(M[code])
    for code in ('WestGlass','WestCell'):
        ballast(M[code])
    texture('Casting',(16.,29.,27.),value=.093,batch=.08,rough=.102,relief=.00034)
    for code in ('Board','Limestone','Door'):
        low_scuffs(code)
    texture('Old',(36.,42.,7.),value=.38,batch=.12,rough=.17)

class Parts:
    """Small independent assemblies. Coordinates are real metres even in a batch."""
    def __init__(self,name):
        self.name = name
        self.v, self.f, self.ids, self.mats = [], [], [], []
    def faces(self,mat,verts,patterns):
        i = len(self.v)
        self.v.extend(verts)
        if mat not in self.mats:
            self.mats.append(mat)
        mi = self.mats.index(mat)
        for face in patterns:
            self.f.append(tuple(i+j for j in face))
            self.ids.append(mi)
    def box(self,mat,x,y,z,w,d,h):
        x0,x1 = x-w*.5,x+w*.5
        y0,y1 = y-d*.5,y+d*.5
        z0,z1 = z-h*.5,z+h*.5
        self.faces(mat,[(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),
                        (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)],
                   ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)))
    def turn(self,mat,at,section,n=16,axis='Z'):
        """Lathed section in (offset,radius) pairs, in increasing axial order."""
        x,y,z = at
        ring = [(math.cos(i*math.tau/n),math.sin(i*math.tau/n)) for i in range(n)]
        v = []
        for t,r in section:
            for a,b in ring:
                if axis=='Z':
                    v.append((x+a*r,y+b*r,z+t))
                elif axis=='X':
                    v.append((x+t,y+a*r,z+b*r))
                else:
                    v.append((x+b*r,y+t,z+a*r))
        k = len(v)-n
        faces = [tuple(reversed(range(n))),tuple(range(k,k+n))]
        for j in range(0,k,n):
            for i in range(n):
                a,b = j+i,j+(i+1)%n
                faces.append((a,b,b+n,a+n))
        self.faces(mat,v,faces)
    def cyl(self,mat,x,y,z,r,length,axis='Z',n=12):
        self.turn(mat,(x,y,z),((-length/2,r),(length/2,r)),n,axis)
    def tube(self,mat,points,r=.01,steps=8):
        """Sweep along a line or a curved path in a vertical wall plane."""
        v,f = [],[]
        pts = [Vector(q) for q in points]
        tangent = (pts[1]-pts[0]).normalized()
        u = tangent.orthogonal().normalized()
        for j,p in enumerate(pts):
            t = (pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
            a = t.cross(u).normalized()
            u = a.cross(t).normalized()
            for k in range(steps):
                th = k*math.tau/steps
                v.append(tuple(p+(u*math.cos(th)+a*math.sin(th))*r))
                if j:
                    l = (j-1)*steps
                    i,h = l+k,l+(k+1)%steps
                    f.append((i,h,h+steps,i+steps))
        self.faces(mat,v,f+[tuple(reversed(range(steps))),tuple(range(len(v)-steps,len(v)))])
    def done(self,bevel=0.):
        mesh = bpy.data.meshes.new('ROOM_'+self.name)
        mesh.from_pydata(self.v, [], self.f)
        for mat in self.mats:
            mesh.materials.append(M[mat])
        mesh.polygons.foreach_set('material_index', self.ids)
        mesh.update()
        o = _object(self.name,mesh)
        if bevel:
            b = o.modifiers.new('ROOM_Fillet', 'BEVEL')
            b.width = bevel
            b.segments = 1
            b.harden_normals = True
        return o

# A single non-repeating map for all levels. Bake the traffic rather than
# evaluate dozens of footprints per ray or put a decal above a seat probe.
def pile_sample():
    """Down-filter to a gallery pixel footprint. Use the variations *within*
    each woven row so that neither the dyed bands nor their edges repeat."""
    import numpy as np
    import assets
    image = bpy.data.images.load(assets.path(CARPET,'color'),check_existing=False)
    image.name='ROOM_Fibre_sample'
    src = np.empty(len(image.pixels),np.float32)
    image.pixels.foreach_get(src)
    w,h = image.size
    bpy.data.images.remove(image)
    # The blue channel is a good separator of pile and coloured flecks.
    img = src.reshape((h,w,4))
    l = img[:,:,0]*.23+img[:,:,1]*.27+img[:,:,2]*.50
    a = l.reshape(128,h//128,128,w//128).mean((1,3))
    a /= np.maximum(a.mean(axis=1,keepdims=True),.001)
    mean = sum(np.roll(a,n,0) for n in range(-3,4))/7
    mean = sum(np.roll(mean,n,1) for n in range(-3,4))/7
    high = (a-mean)/np.maximum(.01,mean)
    return np.clip(high/(high.std(axis=1,keepdims=True)+.0001),-2.4,2.4)

def wheel_tracks(x,y,track,rng):
    """Caster scrub around turning centres and intermittently compressed
    strips. A chair rolled to one side inscribes a different fan at its foot."""
    import numpy as np
    for role in TRACKS:
        cx,cy,_ = B.chair(role)
        heading = B.heading(role)
        dx = float(rng.uniform(-.2,.28))+.4*math.sin(heading)
        back = float(rng.uniform(.54,.89))
        if role=='CAP_L':
            dx,back = .21,.80
        i0,i1 = np.searchsorted(x,(cx-1.,cx+1.))
        j0,j1 = np.searchsorted(y,(cy-1.2,cy+.7))
        xx,yy = x[None,i0:i1]-cx,cy-y[j0:j1,None]
        t = np.clip((yy+.21)/(back+.21),0.,1.)
        arc = dx*t-.45*dx*np.sin(np.pi*t)
        dark = .4*np.exp(-((xx-arc)/.445)**2-((yy-.15)/.49)**2)
        for side in (-1,1):
            turns = rng.uniform(-.045,.060)
            for n in range(6):
                a = .20+rng.uniform(-.035,.061)
                smear = rng.uniform(.016,.053)
                u = xx-arc-side*a+np.sin(t*5.+n)*(turns+n*.003)
                u += t*t*rng.uniform(-.073,.088)
                onset = .42*back+rng.uniform(-.09,.09)
                fade = np.clip(1.-((yy-onset)/(.4+rng.uniform(.03,.22)))**4,0.,1.)
                gain = rng.uniform(.13,.25)
                dark += gain*np.exp(-(u/smear)**2)*fade
        for i in range(4):
            d = np.hypot(xx-dx+.045*i, yy-back+.145+.026*i)
            # A wheel swerves when the seat is pushed aside. Limit each
            # groove to part of the turn, with the caster on one side bearing down.
            sector = np.clip(1.-((xx-dx+.16-.074*i)/.15)**2,0.,1.)
            dark += .25*np.exp(-((d-.236-i*.018)/.021)**2)*np.clip((yy-back+.21)*5.,0.,1.)*sector
        # Intermittent grooves in the last few inches before a wheel
        # turns broadside to the pull. The deeper one follows the seat.
        for side in (-1.,1.):
            r = .283 if side>0 else .266
            u = xx-arc-side*r-.062*np.sin(2.4*t+side)
            dark += .52*np.exp(-(u/.016)**2-((yy-(.56+.15*side)*back)/.29)**4)
        track[j0:j1,i0:i1] = np.minimum(1.,dark)
    # At an end position the chair can come sideways into the narrow
    # passage before it swivels. Only parts of these long strokes survive.
    for role,(dx,dy) in TURNOUT.items():
        cx,cy,_ = B.chair(role)
        i0,i1 = np.searchsorted(x,(cx-1.25,cx+1.25))
        j0,j1 = np.searchsorted(y,(cy-1.32,cy+.50))
        xx,yy=x[None,i0:i1]-cx,cy-y[j0:j1,None]
        k=track[j0:j1,i0:i1]
        for i in (-1.,1.):
            t=(yy-.09*i)/dy
            u=xx-i*.215-dx*(.2*t+.8*t*t)
            v=(.1+.9*np.clip(1.-((t-.47)/.63)**4,0.,1.))
            k+=v*(.26*np.exp(-(u/.070)**2)+.47*np.exp(-(u/.019)**2))
            radius=np.hypot(xx-dx,yy-dy)
            mask=np.clip(1.-((yy-dy+i*.18)/.198)**2,0.,1.)
            k+=.41*np.exp(-((radius-.259-.035*i)/.023)**2)*mask
        np.clip(k,0.,1.,out=k)
    # The chairs facing the gaps can roll back almost to the step. A caster
    # turning across the pile leaves a pale lip on one side of its cut.
    for role,dx,length in (('CAP_M',-.30,1.20),('FAO',-.46,1.29)):
        cx,cy,_ = B.chair(role)
        i0,i1 = np.searchsorted(x,(cx-1.,cx+.68))
        j0,j1 = np.searchsorted(y,(cy-1.53,cy+.41))
        u = x[None,i0:i1]-cx
        v = cy-y[j0:j1,None]
        k = track[j0:j1,i0:i1]
        for side in (-1,1):
            t = (v-.048*side)/length
            fade = np.clip((1-t)*8.,0.,1.)*np.clip(2.8*t,0.,1.)
            d = u-.211*side-dx*t*t-.052*np.sin(5*t+side)
            fade *= .81+.15*np.sin(16*t+side)+.075*np.sin(29*t-side)
            k += fade*(.21*np.exp(-(d/.054)**2)+.50*np.exp(-(d/.019)**2)
                       -.16*np.exp(-((d+.036)/.014)**2))
        # Scour from the last swivel, fading out in both directions.
        a = np.hypot(u-dx,v-length+.12)
        k += .53*np.exp(-((a-.279)/.025)**2-((u-dx+.146)/.175)**4)*np.clip((v-length+.2)*9.,0.,1.)
        np.clip(k,-.12,1.,out=k)

def spot_marks(x,y,marks):
    import numpy as np
    for j,(px,py,r) in enumerate(DROPS):
        i0,i1=np.searchsorted(x,(px-.23,px+.23))
        j0,j1=np.searchsorted(y,(py-.21,py+.21))
        u=(x[None,i0:i1]-px)/r
        v=(y[j0:j1,None]-py)/r
        a=np.arctan2(v,u)
        d=np.hypot(.82*u+.32*v,1.12*v)+.12*np.sin(4.*a+j)+.06*np.sin(7.*a)
        # Most of the pigment lifted. The old edge has a darker tide line.
        tide=.157*np.exp(-((d-.85)/.21)**2)+.21*np.exp(-d**4)
        marks[j0:j1,i0:i1]-=tide

def passages(row):
    runs = B.BANKS[row]
    for left,right in zip(runs,runs[1:]):
        yield (left[0]+(len(left[1])-1)*B.BAY+right[0])*.5

def scuffs_at_turns(x,y):
    """Shoes turn on the carpet just before stepping down. A dragged heel
    lays down a dark arc with a small ridge of piled-up fibres beside it."""
    import numpy as np
    r = random.Random(SEED+452)
    marks = np.zeros((len(y),len(x)),np.float32)
    for row,(_,lip,_) in enumerate(TIERS[1:],1):
        for mx in (-9.72,9.72,*passages(row)):
            for j in range(r.randint(*N_HEEL_MARKS)):
                px = mx+r.uniform(-.37,.33)
                py = lip+r.choice((-.1,.61))+r.uniform(-.37,-.14)
                i0,i1 = np.searchsorted(x,(px-.5,px+.5))
                j0,j1 = np.searchsorted(y,(py-.5,py+.5))
                xx,yy = x[None,i0:i1]-px,y[j0:j1,None]-py
                angle = r.uniform(-1.19,1.35)
                co,si = math.cos(angle),math.sin(angle)
                length = r.uniform(.079,.187)
                width = r.uniform(.018,.041)
                u = (co*yy+si*xx)/length
                v = (co*xx-si*yy+r.uniform(-.081,.085)*u*u)/width
                mark = (.9*np.exp(-((v-1.)/.45)**2)-np.exp(-(v/.98)**2))
                marks[j0:j1,i0:i1] += r.uniform(.24,.47)*mark*np.exp(-u**4)
    spot_marks(x,y,marks)
    return marks

def traffic(X,Y,use,streak,amber):
    """Walkways arc around the ends of the equipment banks. Cross passages
    enter the longitudinal paths through the actual gaps in the upper rows."""
    import numpy as np
    wander = Y-.058*np.sin(X*1.26)-.045*np.cos(X*1.93+Y)-.038*use
    lane = np.zeros_like(wander)
    for i,centre in enumerate(FLOOR_LANES):
        lane += np.exp(-((wander-centre)/(.347+i*.023))**2)
    # Egress at each side and shortcuts between the runs.
    drift = .132*np.sin(Y*1.26)+.046*amber
    # Foot traffic rounds the corner from each front threshold. Keep the
    # centre of the lane clear of the flag and the parked carrier.
    bend = np.clip((Y+3.67+.24*np.sign(X))/2.36,0.,1.)
    aisle = abs(X)-9.65+.22*np.sign(X)+drift-.99*bend**2
    crossing = np.exp(-(aisle/(.43+.055*np.sin(Y+3.)))**2)
    crossing *= np.clip(-Y+.05,0.,1.)
    for row in range(1,len(B.BANKS)):
        for midpoint in passages(row):
            dy = Y-B.FACE_Y[row]
            # Two feet of lateral travel join the skewed openings of the
            # last two banks. The front passages fan out into each aisle.
            shift = math.copysign(1.,midpoint)*np.clip((dy+.42)/2.2,0.,1.)**2
            bend = X-midpoint+.58*drift+.625*shift
            gate = np.clip(1.85-abs(dy+.23)*.83,0.,1.)
            crossing += np.exp(-(bend/.424)**2)*gate
    lane = np.maximum(lane,crossing)+.14*np.minimum(lane,crossing)
    for door in DOORS:
        dy = wander-door
        lane += .94*np.exp(-((abs(X)-11.21)/.92)**2-(dy/.40)**2)
    lane *= np.clip(.79+.15*use+.13*streak+.093*amber,.13,1.)
    return np.clip(lane,0.,1.),np.clip(crossing*1.72,0.,1.)

def carpet_map():
    import numpy as np
    w,h = NAP_SIZE
    rng = np.random.default_rng(SEED)
    x = ((np.arange(w,dtype=np.float32)+.5)*(2.*W/w)-W)
    y = ((np.arange(h,dtype=np.float32)+.5)*((FRONT-BACK)/h)+BACK)
    pile = pile_sample()
    track = np.zeros((h,w),np.float32)
    wheel_tracks(x,y,track,rng)
    heels = scuffs_at_turns(x,y)
    texels = np.ones((h,w,4),np.float32)
    # Multiscale fibre lay and scuff fields. Interpolate a small table of
    # random values in each axis. One byte per channel on the farm.
    def field(dx,dy):
        xn,yn = int(2*W/dx)+2,int((FRONT-BACK)/dy)+2
        source = rng.standard_normal((yn,xn),dtype=np.float32)
        u,v = (x+W)/dx,(y-BACK)/dy
        i,j = u.astype(int),v.astype(int)
        u,v = u-i.astype(np.float32),v-j.astype(np.float32)
        buf = source[:,i]*(1.-u)+source[:,i+1]*u
        return (1.-v[:,None])*buf[j,:]+v[:,None]*buf[j+1,:]
    use = field(.21,.12)
    streak = field(.22,.027)
    patches = field(.072,.076)+.83*field(.5,.53)
    nap = field(.022,.036)
    amber = field(.8,1.3)
    # The broad change of lay when feet cross the risers. Grazes at the
    # equipment ends and the step have a different direction to the aisles.
    drag = field(.033,.231)
    cross = field(.32,.48)
    tile = rng.standard_normal((35,44),dtype=np.float32)
    for start in range(0,h,128):
        sl = slice(start,start+128)
        Y,X = y[sl,None],x[None,:]
        lanes,crossing = traffic(X,Y,use[sl],streak[sl],amber[sl])
        wheel = track[sl]*np.clip(.87+.20*patches[sl]+.30*nap[sl],.12,1.)
        # Stagger cuts on the roll in both directions. The two scales keep
        # some knots intact even where the camera grazes across the fabric.
        a = (X*211.+21*amber[sl]+5*use[sl]).astype(int)%128
        b = (Y*224.+31*cross[sl]+4*use[sl]).astype(int)%128
        c = (X*134.+16*cross[sl]+2.8*streak[sl]).astype(int)%128
        d = (Y*137.+21*amber[sl]+6*patches[sl]).astype(int)%128
        pile_detail = pile[b,a]*.69+pile[d,127-c]*.69
        across = np.maximum(crossing,np.clip((abs(X)-8.)*.8,0.,1.))
        border = np.zeros_like(lanes)
        for _,lip,_ in TIERS[1:]:
            dy = lip-Y
            border += np.exp(-((dy-.063)/.158)**2)
        across = np.maximum(across,border)
        brushed = streak[sl]*(1.-across)+drag[sl]*across
        scuff = .030*patches[sl]+.023*use[sl]+(.015+.048*lanes)*brushed
        scuff += heels[sl]*np.clip(1.1+.34*nap[sl]+.26*brushed,.11,1.)
        # Foot traffic leaves isolated dark fibres ground into the pile.
        rub = np.clip(.41*patches[sl]+.31*nap[sl]+.29*brushed-.52,0.,1.)
        scuff -= .142*rub*lanes+.097*border*np.clip(.84+.24*drag[sl],.25,1.)
        # Cut through the backing at removable panels. Most joints disappear
        # into the pile. A panel lifted for cabling goes back a shade darker.
        tx=(X+11.875+.003*cross[sl]+.002*nap[sl])/TILE_WIDTH
        ty=(Y-BACK+.157+.003*use[sl]+.001*nap[sl])/TILE_WIDTH
        lot=tile[ty.astype(int),tx.astype(int)]
        gap=np.minimum(abs(tx-np.round(tx)),abs(ty-np.round(ty)))
        seam=np.exp(-(gap/.015)**2)*np.clip(.534+.34*cross[sl]+.24*brushed,.12,1.)
        dye=np.take(np.array(ROLL_VALUE,dtype=np.float32),np.floor(tx/6).astype(int),mode='clip')
        dye+=.035*lot
        edge = np.clip((abs(X)-11.13)*2.16,0.,1.)**1.75
        # Red = reflected-value modulation, green = crushed pile, blue =
        # fibre relief. Retain extra cross-aisle sheen under oblique light.
        # The pile lightens in the long aisles. Where people turn to step
        # down, it mats and darkens between the banks of seats.
        turn = np.clip(crossing+.75*border,0.,1.)
        wear = .37*lanes-.26*turn-.128*lanes*np.clip(8.8-abs(X),0.,1.)
        texels[sl,:,0] = .384+wear-.545*wheel-.14*edge-.18*seam+scuff+.024*amber[sl]+dye
        texels[sl,:,1] = .140+.48*lanes-.17*wheel+.079*use[sl]+.065*brushed+.038*lot-.132*seam
        texels[sl,:,2] = .48+(.19-.04*lanes)*pile_detail+.071*nap[sl]+.044*brushed-.195*seam
    img = bpy.data.images.new('ROOM_Loop_pile',width=w,height=h,alpha=False,float_buffer=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(texels.clip(0,1).ravel())
    img.update()
    img.pack()
    return img

def carpet_shader():
    m = M['Loom']
    p = m.node_tree.nodes.get('Principled BSDF')
    t = node(m,'TexImage',-1180,300,'Pile • 23.2 m full width')
    t.image = carpet_map()
    t.extension = 'EXTEND'
    n = node(m,'SeparateColor',-890,246)
    plug(m,t.outputs[0],n.inputs[0])
    v = remap(m,n.outputs[0],(0.,1.),(.21,1.78),-690,431)
    c = scale_color(m,B.TILE,v,-480,494)
    grain_val = remap(m,n.outputs[2],(0.,1.),(.25,1.75),-710,-42)
    plug(m,scale_color(m,c,grain_val,-274,406),p.inputs['Base Color'])
    plug(m,remap(m,n.outputs[1],(0.,1.),(.97,.79),-423,169),p.inputs['Roughness'])
    plug(m,remap(m,n.outputs[1],(0.,1.),(.008,.031),-421,-76),p.inputs['Sheen Weight'])
    p.inputs['Sheen Roughness'].default_value = .67
    p.inputs['Sheen Tint'].default_value = shared._rgba('B8B2A5')
    p.inputs['Specular IOR Level'].default_value = .145
    b = node(m,'Bump',-244,-202)
    b.inputs['Strength'].default_value = .68
    b.inputs['Distance'].default_value = .0038
    plug(m,n.outputs[2],b.inputs['Height'])
    plug(m,b.outputs['Normal'],p.inputs['Normal'])

def bullnose(p,x,y,z,width,new):
    """Bent aluminium with a raised rear bead and a slot for the rubber.
    Profile in millimetres, looking along X at the edge of the tier."""
    shape = ((-80,-4),(10,-4),(10,-29),(16,-29),(18,-26),(18,2),
             (16,5),(11,7),(-4,7),(-10,4),(-10,2),(-67,2),
             (-67,3),(-69,4),(-77,4),(-80,2))
    n = len(shape)
    rim = [(x+s*width/2,y+dy*.001,z+dz*.001) for s in SIDES for dy,dz in shape]
    p.faces('Dural' if new else 'Flange',rim,
            [tuple(reversed(range(n))),tuple(range(n,n*2))]+
            [(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)])

def nosing(i,y,z,rise):
    p = Parts('Nosing_%d'%i)
    p.box('Cove',0.,y+.002,z-.5*rise,2*W,.007,rise)
    p.box('Shoe',0.,y+.009,z-.025,2*W,.009,.044)
    p.box('Seal',0.,y+.009,z-rise+.012,2*W,.009,.023)
    stops = [-W,-8.3,-4.85,-1.38,2.07,5.48,8.92,W]
    if i in REPAIRS:
        x = REPAIRS[i]
        stops.extend([x-.27,x+.27])
        stops.sort()
    for a,b in zip(stops,stops[1:]):
        w,x = b-a-.002,(a+b)*.5
        new = w<.58
        bullnose(p,x,y,z,w,new)
        p.box('Shoe' if new else 'Cove',x,y-.0385,z+.004,w-.003,.056,.005)
        for dy in (-.057,-.039,-.021):
            p.box('Seal',x,y+dy,z+.007,w-.004,.005,.0015)
    p.done(.00058)
    # A few rounded patches of rubbed-through finish on the anti-slip
    # compound. Follow the actual breaks between cabinets across each tier.
    p = Parts('TreadWear_%d'%i)
    rng = random.Random(SEED+149*i)
    entry = [-9.72,9.72]
    entry.extend(passages(i))
    for x in entry:
        for j in range(10):
            u = x+(j-3.5)*.113+rng.uniform(-.036,.036)
            length = rng.uniform(.018,.112)
            v = y+rng.uniform(-.059,-.016) if j%3 else y+.003
            depth = rng.uniform(.003,.012)
            mat = ('Frame','Pewter','Shoe','Grille')[j%4] if j%3 else 'Dural'
            border = [(-.50,.1),(-.34,-.92),(.08,-1.),(.5,-.15),(.37,.7),(-.19,1.)]
            p.faces(mat,[(u+a*length,v+b*depth,z+height) for height in (.005,.00793)
                         for a,b in border],
                    [(5,4,3,2,1,0),(6,7,8,9,10,11)]+
                    [(k,(k+1)%6,(k+1)%6+6,k+6) for k in range(6)])
    for a,b in zip(stops,stops[1:]):
        pitch = (b-a-.128)/math.ceil((b-a)/.595)
        x = a+.064
        while x<b:
            p.cyl('Frame' if a in (-4.85,5.48) else 'Pewter',x,y-.039,z+.007,.009,.0022,n=8)
            x += pitch
    p.done()

def floors():
    carpet_shader()
    for i,(y0,y1,z) in enumerate(TIERS):
        p = Parts('Floor_%d'%(i+1))
        p.box('Cove',0.,(y0+y1)*.5,z-.164,W*2+.466,y1-y0,.304)
        p.box('Loom',0.,(y0+y1)*.5,z-.006,W*2,y1-y0,.012)
        o = p.done()
        me = o.data
        uv = me.uv_layers.new(name='ROOM_Continuous')
        for loop in me.loops:
            x,y,_ = me.vertices[loop.vertex_index].co
            uv.data[loop.index].uv = ((x+W)/(W+W),(y-BACK)/(FRONT-BACK))
        if i:
            nosing(i,y1,z,z-TIERS[i-1][2])

# The side walls are demountable partitions, cut around the observation wells,
# fire cabinets, doors and breaker covers. d is distance into the room from W.
class Side(Parts):
    def __init__(self,name,s):
        super().__init__(name+('_West' if s<0 else '_East'))
        self.s = s
    def X(self,d):
        return self.s*(W-d)
    def strip(self,mat,d,y,z,t,w,h):
        self.box(mat,self.X(d),y,z,t,w,h)
    def slab(self,mat,d,a,b,low,high,t):
        if b>a and high>low:
            self.strip(mat,d,(a+b)*.5,(high+low)*.5,t,b-a,high-low)
    def frame(self,mat,d,y,z,t,w,h,b):
        # Welded corners. Reveal sizes are measured outside the frame.
        for q in (-1,1):
            self.strip(mat,d,y+q*(w-b)*.5,z,t,b,h-.0004)
            self.strip(mat,d,y,z+q*(h-b)*.5,t,w-2*b-.0004,b)
    def peg(self,mat,d,y,z,r,t,n=10):
        self.cyl(mat,self.X(d),y,z,r,t,'X',n)

def end_wall():
    # Hold the wall behind the masks, right into the two dark returns.
    p = Parts('End')
    upper = ROOFS[0][2]
    p.box('Cove',0.,FRONT+.131,(upper-.31)*.5,2*W+.48,.196,upper+.31)
    for i in range(N_END_PANELS):
        w = 2*W/N_END_PANELS
        x = -W+(i+.5)*w
        p.box('Board',x,FRONT+.020,upper*.5,w-.012,.040,upper)
    p.box('Cove',0.,FRONT-.013,.064,2*W,.026,.128)
    p.done(.0028)

def partitions(s):
    p = Side('Infill',s)
    p.strip('Void',-.244,(FRONT+BACK)*.5,3.80,.044,FRONT-BACK,8.35)
    p.done()
    p = Side('Partition',s)
    rects = []
    def panel(a,b,lo,hi):
        rects.append((a,b,lo,hi))
    # Openings are cut through the full panel thickness.
    for i,cy in enumerate(DOORS):
        a,b = cy-DOOR_WIDTH*.5,cy+DOOR_WIDTH*.5
        panel(a,b,B.FLOOR[i*3]+DOOR_HEIGHT,CORNICE)
        if not i:
            panel(b,FRONT,-.10,CORNICE)
            panel(FIRE_Y+FIRE_WIDTH*.5,a,-.10,FIRE_HIGH)
            panel(PORT_START,FIRE_Y-FIRE_WIDTH*.5,-.10,FIRE_HIGH)
        else:
            panel(BACK,a,.345,CORNICE)
            panel(b,CAB_Y-CAB_W*.5,.345,CORNICE)
            panel(CAB_Y+CAB_W*.5,TIERS[-1][1],.345,CORNICE)
    for cy,width,sill,lintel,base_z in ((FIRE_Y,FIRE_WIDTH,FIRE_LOW,FIRE_HIGH,0.),
                                         (CAB_Y,CAB_W,CAB_LOW,CAB_HIGH,B.FLOOR[-1])):
        panel(cy-width*.5,cy+width*.5,base_z-.08,sill)
        if cy==FIRE_Y:
            panel(PORT_START,DOORS[0]-DOOR_WIDTH*.5,lintel,CORNICE)
        else:
            panel(cy-width*.5,cy+width*.5,lintel,CORNICE)
    panel(TIERS[-1][1],PORT_END,B.FLOOR[2]-.07,CORNICE)
    for i in range(N_PORT):
        y = PORT_START-i*PORT_PITCH
        panel(y-PORT_PITCH,y,-.06,PORT_SILL)
        panel(y-PORT_PITCH,y,PORT_TOP,CORNICE)
    for i,(a,b,l,h) in enumerate(rects):
        name = 'Limestone' if i in REPLACED[s] else 'Board'
        # A narrow fibre gasket sits behind each steel tongue.
        p.slab('Cove',-.040,b-.013,b+.001,l,h,.033)
        p.slab(name,-.018,a+.005,b-.005,l+.001,h-.001,.036)
    for j,(y0,y1,z) in enumerate(ROOFS):
        n = int(math.ceil((y1-y0)/1.56))
        pitch = (y1-y0)/n
        for i in range(n):
            a = y0+i*pitch
            p.slab('Board',-.018,a+.005,a+pitch-.005,HEAD,z+.022,.036)
        p.strip('Pewter',.011,(y0+y1)*.5,z-.038,.034,y1-y0,.076)
    p.done(.0023)
    # Continuous rubber cove base, broken only for door saddles.
    p = Side('Cove',s)
    for i,(a,b,z) in enumerate(TIERS):
        spans = [(a,b)]
        if i in (0,3):
            y = DOORS[i//3]
            spans = [(a,y-DOOR_WIDTH/2),(y+DOOR_WIDTH/2,b)]
        for lo,hi in spans:
            p.slab('Cove',.008,lo,hi,z-.003,z+.112,.019)
            p.slab('Seal',.018,lo,hi,z,z+.017,.027)
            p.slab('Shoe',.008,lo,hi,z+.111,z+.121,.018)
    p.done(.002)

def sill_files(p,yy,count,seed):
    """Manila folders on the *far* side of the sound glass. The small
    projected area reads mainly as a broken highlight along the bottom."""
    r = random.Random(seed)
    level = PORT_SILL+.064
    for k in range(count):
        first = len(p.v)
        centre = p.X(-.083+r.uniform(-.006,.006))
        u = yy+r.uniform(-.032,.032)
        size = r.uniform(.276,.313)
        turn = r.uniform(-.119,.154)
        thick = r.uniform(.008,.020)
        stock = 'Manila' if k%2 else 'Pear'
        p.box('Cloud',centre,u,level+thick*.5,.178,size,thick)
        p.box(stock,centre,u-.006,level+thick+.001,.189,size+.016,.002)
        p.box(stock,centre,u+size*.5+.012,level+thick+.001,.056,.025,.002)
        p.box('Porcelain',centre+.007,u-.018,level+thick*.35,.181,size-.009,.002)
        if k==count-1:
            # A few loose sheets clipped at one end. The corner beyond
            # the thumbed edge rolls up, catching light through the glass.
            top = level+thick+.002
            for n in range(3):
                for j in range(9):
                    a,b = (j-4.5)/9,(j-3.5)/9
                    def edge(t,side):
                        flex = max(0.,-2*t)**5*(.021+.011*(side+1))
                        return (centre+side*.089+.019*t,
                                u-.017-.017*n+t*.277,.001+.0016*n+flex*(.23+.4*n)+top)
                    p.faces('Sticker' if n==0 else 'Porcelain',
                            [edge(a,-1),edge(a,1),edge(b,1),edge(b,-1)],[(0,1,2,3)])
            p.box('Pewter',centre+.019,u+.083,top+.005,.043,.019,.007)
            p.box('Dural',centre+.019,u+.066,top+.007,.025,.02,.003)
        for j in range(first,len(p.v)):
            x,y,z = p.v[j]
            dx,dy = x-centre,y-u
            p.v[j] = (centre+math.cos(turn)*dx-math.sin(turn)*dy,
                      u+math.sin(turn)*dx+math.cos(turn)*dy,z)
        level += thick+.002

def coffee_cup(p,yy):
    """One heavy café cup left on the far ledge, in the unlit side room."""
    x,z = p.X(-.091),PORT_SILL+.064
    p.turn('Porcelain',(x,yy,z),((0.,.029),(.004,.030),(.009,.036),(.016,.038),
           (.081,.042),(.091,.044),(.094,.042),(.094,.039),
           (.090,.037),(.018,.031),(.013,.026)),20)
    p.tube('Porcelain',[(x+.003,yy+.037,z+.075),(x+.006,yy+.054,z+.077),
                        (x+.008,yy+.066,z+.07),(x+.009,yy+.067,z+.053),
                        (x+.007,yy+.058,z+.038),(x+.004,yy+.036,z+.027)],.007)

def meeting_rail(p,y,z,h,rake):
    """Raked aluminium extrusions. The seal takes up the slight difference
    in the pitch of the glass either side of the common rail."""
    first = len(p.v)
    p.strip('Lacquer',PORT_D,y,z,.058,.052,h-.098)
    p.strip('Dural',PORT_D+.029,y,z,.007,.078,h-.117)
    p.strip('Frame',PORT_D+.035,y,z,.011,.059,h-.120)
    p.strip('Porcelain',PORT_D+.042,y,z,.006,.045,h-.135)
    for q in SIDES:
        p.strip('Grille',PORT_D+.034,y+q*.033,z,.006,.005,h-.126)
        p.peg('Pewter',PORT_D+.046,y,z+q*.588,.006,.004)
    for j in range(first,len(p.v)):
        x,cy,cz = p.v[j]
        p.v[j] = (x+p.s*rake*(cz-z),cy,cz)

def observations(s):
    p = Side('Observation',s)
    y,z = PORT_C,(PORT_TOP+PORT_SILL)*.5
    h = PORT_TOP-PORT_SILL
    p.frame('Seal',-.059,y,z,.307,PORT_W,h,.024)
    p.frame('Frame',-.037,y,z,.129,PORT_W+.048,h+.048,.049)
    p.frame('Dural',.031,y,z,.009,PORT_W+.054,h+.054,.014)
    p.strip('Pewter',.017,y,PORT_SILL+.016,.185,PORT_W+.076,.036)
    p.strip('Dural',.111,y,PORT_SILL+.013,.018,PORT_W+.080,.031)
    p.strip('Lacquer',.039,y,PORT_TOP+.011,.012,PORT_W+.037,.027)
    p.strip('Sticker',.119,y,PORT_SILL+.011,.010,PORT_W+.077,.022)
    p.strip('Pewter',.018,y,PORT_SILL-.011,.022,PORT_W+.093,.022)
    # A dark reveal and desk behind the glass. The head casing has room for
    # the full rake of the glazing, including the pressure strips.
    p.strip('Void',-.217,y,z,.009,PORT_W-.045,h-.047)
    p.strip('Shell',-.080,y,PORT_SILL+.045,.264,PORT_W-.055,.038)
    p.strip('Frame',.078,y,PORT_SILL+.041,.074,PORT_W-.056,.046)
    p.strip('Lacquer',.116,y,PORT_SILL+.057,.008,PORT_W-.06,.016)
    p.strip('Pewter',-.081,y,PORT_TOP-.038,.255,PORT_W-.051,.029)
    rakes = PORT_RAKE[s]
    for i in range(1,N_PORT):
        meeting_rail(p,PORT_START-i*PORT_PITCH,z,h,.5*(rakes[i-1]+rakes[i]))
    p.done(.0018)
    p = Side('Pane',s)
    for i,rake in enumerate(rakes):
        yy = PORT_START-(i+.5)*PORT_PITCH
        w = PORT_PITCH-.048
        # One west light sits on a splayed liner. The sealed wedge
        # breaks the bright return between the two observation bays.
        splay = .124 if (s,i)==(-1,1) else 0.
        if splay:
            start = len(p.v)
            for q in SIDES:
                p.strip('Pewter',PORT_D+.062,yy+q*(w/2-.011),
                        z+.006,.135,.022,h-.114)
                p.strip('Grating',PORT_D+.062,yy,z+.006+q*(h-.135)/2,
                        .135,w-.04,.021)
            for j in range(start,len(p.v)):
                px,py,pz = p.v[j]
                reach = (px-p.X(PORT_D))*(-s)
                ratio = (py-yy)/w+.5
                d = PORT_D+reach*(.08+.92*ratio)-rake*(pz-z)
                p.v[j] = (p.X(d),py,pz)
        first = len(p.v)
        p.frame('Seal',PORT_D,yy,z+.006,.022,w,h-.114,.020)
        p.frame('Dural',PORT_D+.012,yy,z+.006,.010,w-.002,h-.114,.012)
        p.strip('Glass',PORT_D,yy,z+.006,.008,w-.034,h-.145)
        for j in range(first,len(p.v)):
            px,py,pz = p.v[j]
            depth = splay*((py-yy)/w+.5)
            p.v[j] = (px+s*(rake*(pz-z)-depth),py,pz)
        # Snap-on foot rails, their clips and two plated catches.
        toe = .093+.67*(rake-.138)
        first = len(p.v)
        p.strip('Lacquer',toe,yy,PORT_SILL+.079,.048,w-.002,.030)
        p.strip('Frame',.5*(toe+.132),yy,PORT_SILL+.045,toe-.083,w-.002,.035)
        for q in SIDES:
            p.strip('Pewter',toe+.018,yy+q*.605,PORT_SILL+.079,.013,.037,.032)
        if i in (0,3):
            p.strip('Pewter',toe+.001,yy-.54,z-.634,.046,.047,.140)
            p.strip('Dural',toe+.021,yy-.566,z-.579,.022,.081,.031)
            p.peg('Seal',toe+.032,yy-.546,z-.579,.008,.012)
        if splay:
            for j in range(first,len(p.v)):
                px,py,pz = p.v[j]
                p.v[j] = (px-s*splay*((py-yy)/w+.5),py,pz)
            # Folded sill return closes the wedge beneath the foot rail.
            first = len(p.v)
            p.strip('Frame',.152,yy,PORT_SILL+.041,.12,w-.004,.045)
            for j in range(first,len(p.v)):
                px,py,pz = p.v[j]
                d = .095+(W-s*px-.092)*(.47+(py-yy)/w+.5)
                p.v[j] = (p.X(d),py,pz)
        if (s,i) in FILES:
            offset,count = FILES[s,i]
            sill_files(p,yy+offset,count,SEED+11*i+s)
        if s==-1 and i==1:
            coffee_cup(p,yy-.235)
    p.done(.0009)

def door(s,i):
    p = Side('Door%d'%(i+1),s)
    y,z = DOORS[i],B.FLOOR[3*i]
    w,h = DOOR_WIDTH,DOOR_HEIGHT
    lock = (-s if i else s)
    p.strip('Seal',-.128,y,z+h*.5,.145,w+.001,h+.002)
    p.frame('Frame',-.014,y,z+h*.5,.086,w,h,.053)
    p.frame('Pewter',.016,y,z+h*.5,.030,w+.025,h+.023,.021)
    skin = 'Door' if i else ('EastDoor' if s>0 else 'WestDoor')
    p.strip(skin,-.027,y,z+h*.5-.015,.055,w-.127,h-.090)
    # Folded stop of the pressed steel casing. Paint survives on the
    # wider face, the inner edge is polished by the moving door.
    trim = 'Porcelain' if not i else 'Lacquer'
    p.strip(trim,.034,y,z+h-.012,.021,w+.025,.045)
    for q in SIDES:
        p.strip(trim,.034,y+q*(w*.5-.011),z+h*.5-.018,.021,.046,h-.036)
        p.strip('Frame',.022,y+q*(w*.5-.036),z+h*.5-.018,.028,.008,h-.036)
    p.strip('Pewter',.027,y,z+.009,.172,w-.095,.018)
    p.strip('Dural',.093,y,z+.011,.017,w-.109,.018)
    # Plate and knuckle series.
    for dz in (.256,1.045,1.853):
        p.strip('Pewter',.012,y-lock*(w/2-.057),z+dz,.039,.054,.118)
    p.strip('Frame',.046,y-lock*.304,z+h-.122,.094,.313,.083)
    p.strip('Pewter',.077,y-lock*.347,z+h-.069,.080,.047,.035)
    p.strip('Dural',.088,y-lock*.247,z+h-.051,.044,.247,.019)
    if i==0:
        p.strip('Kick' if s>0 else 'BrassKick',.003,y,z+.158,.006,w-.163,.228)
        p.strip('Dural',.006,y,z+.271,.005,w-.166,.008)
    p.done(.0027)
    # The lever has a returned end, an escutcheon and a separate thumb lock.
    p = Side('Lever%d'%(i+1),s)
    a = y+lock*.411
    for dz in (.256,1.045,1.853):
        p.cyl('Dural',p.X(.036),y-lock*(w/2-.057),z+dz,.015,.129)
    p.strip('Lacquer',.004,a,z+1.007,.009,.083,.222)
    p.peg('Dural',.011,a,z+.969,.036,.014,18)
    p.peg('Pewter',.015,a,z+1.071,.021,.014,14)
    p.peg('Dural',.022,a,z+1.071,.017,.006,14)
    p.strip('Seal',.025,a,z+1.071,.003,.005,.022)
    p.tube('Dural',[(p.X(.011),a,z+.969),(p.X(.064),a,z+.969),
                   (p.X(.074),a-.012*lock,z+.969),(p.X(.075),a-.119*lock,z+.963),
                   (p.X(.067),a-.136*lock,z+.963),(p.X(.047),a-.138*lock,z+.966)],.013,12)
    if i==0:
        rng = random.Random(SEED+3*s)
        for q in (-1,1):
            for dz in (.066,.251):
                p.peg('Pewter',.006,y+q*.469,z+dz,.009,.005)
        # Short angled streaks left by the side of a shoe on the kick.
        for k in range(11):
            cy = y+lock*rng.uniform(-.08,.368)
            cz = z+rng.uniform(.087,.203)
            p.tube('Shoe' if k%3 else 'Frame',
                   [(p.X(.0061),cy,cz),(p.X(.0061),cy-rng.uniform(.019,.13),cz+rng.uniform(-.042,.021))],
                   rng.uniform(.0025,.0078),5)
    p.done()

def cabinet(s):
    p = Side('Switchgear',s)
    h,y,z = CAB_HIGH-CAB_LOW,CAB_Y,(CAB_HIGH+CAB_LOW)*.5
    p.strip('Seal',-.068,y,z,.104,CAB_W+.01,h+.006)
    p.frame('Pewter',-.012,y,z,.079,CAB_W+.034,h+.04,.033)
    for q in (-1,1):
        cy = y+q*.241
        p.strip('Door' if s>0 else 'Pear',.004,cy,z,.044,.473,h-.043)
        p.strip('Pewter',.03,cy,z+.618,.011,.138,.056)
        p.strip('Manila',.037,cy,z+.618,.003,.119,.038)
        p.strip('Frame',.033,y+q*.064,z+.09,.021,.036,.102)
        for ez in (.032,.148):
            p.peg('Pewter',.039,y+q*.065,z+ez,.011,.045)
        p.strip('Dural',.055,y+q*.065,z+.09,.019,.021,.143)
        for j in range(6):
            p.strip('Pewter',.029,cy,z-.694+.028*j,.013,.274,.014)
    # Small seal from the locked panel across both doors.
    p.strip('Manila',.029,y,z+.239,.006,.153,.036)
    p.done(.0014)

def extinguisher(s):
    y,z = FIRE_Y,FIRE_LOW
    w,h = FIRE_WIDTH,FIRE_HIGH-FIRE_LOW
    p = Side('FireCabinet',s)
    p.strip('Cove',-.201,y,z+h*.5,.041,w,h)
    p.frame('Pewter',-.075,y,z+h*.5,.218,w+.025,h+.022,.032)
    p.frame('Lacquer',.026,y,z+h*.5,.027,w+.066,h+.065,.033)
    p.strip('Frame',-.113,y,z+.073,.148,.196,.029)
    p.strip('Pewter',-.019,y,z+.084,.244,.202,.015)
    for side in SIDES:
        p.strip('Pewter',-.148,y+side*.083,z+.425,.084,.016,.667)
        p.strip('Cove',-.082,y+side*.052,z+.602,.109,.018,.051)
    p.strip('Dural',.061,y-.223,z+.597,.055,.022,.079)
    p.done(.004)
    p = Side('Extinguisher',s)
    axis = p.X(.018)
    p.turn('Tank',(axis,y,z),((.09,.081),(.102,.093),(.123,.094),(.581,.094),
                              (.602,.091),(.629,.078),(.647,.051),(.65,.022)),20)
    p.cyl('Seal',axis,y,z+.109,.096,.036,n=20)
    p.cyl('Valve',axis,y,z+.686,.031,.084,n=12)
    p.cyl('Pewter',axis,y,z+.662,.039,.029,n=16)
    p.strip('Sticker',.108,y,z+.405,.011,.089,.191)
    p.strip('Tank',.114,y,z+.452,.002,.067,.023)
    p.peg('Dural',.055,y,z+.701,.033,.068,16)
    p.peg('Manila',.09,y,z+.701,.026,.004,16)
    p.strip('Pewter',.014,y+.073,z+.736,.041,.173,.022)
    p.tube('Dural',[(axis,y,z+.74),(axis,y+.028,z+.783),(axis,y+.152,z+.799)],.012)
    p.tube('Seal',[(axis,y-.021,z+.703),(axis,y-.075,z+.716),(axis,y-.125,z+.705),
                   (axis,y-.161,z+.669),(axis,y-.172,z+.586),(axis,y-.161,z+.48),
                   (axis,y-.147,z+.428),(axis,y-.135,z+.355)],.014)
    p.turn('Pewter',(axis,y-.133,z),((.235,.041),(.341,.02),(.383,.017)),12)
    p.tube('Valve',[(axis,y,z+.738),(p.X(.059),y-.06,z+.702),
                    (p.X(.086),y-.065,z+.648)],.003,6)
    p.strip('Manila',.086,y-.065,z+.599,.007,.060,.107)
    p.peg('Valve',.090,y-.065,z+.642,.006,.006)
    # Different shoulders come to the front as each bottle is returned.
    a=.326 if s<0 else -.147
    for i,(px,py,pz) in enumerate(p.v):
        p.v[i]=(axis+math.cos(a)*(px-axis)-math.sin(a)*(py-y),
                y+math.sin(a)*(px-axis)+math.cos(a)*(py-y),pz)
    p.done()

def trunks(s):
    # Two main lengths of surface raceway per wall, fixed to a common
    # building level. The cover shadows its channel, even in the deep corners.
    lo,hi = PORT_END-.65,PORT_START+.14
    seam = PORT_START-PORT_PITCH*2
    for i,(a,b) in enumerate(((lo,seam),(seam,hi))):
        p = Side('Trunk%d'%(i+1),s)
        z = .563
        p.slab('Pewter',.032,a,b,z-.056,z+.056,.067)
        p.slab('Frame',.067,a+.005,b-.005,z-.047,z+.045,.012)
        p.slab('Door',.075,a+.006,b-.006,z-.048,z+.018,.008)
        for j in range(2):
            p.strip('Frame',.041,a+.036+j*(b-a-.072),z,.085,.049,.118)
        for yy in BLANKS[s]:
            if a<yy<b:
                p.strip('Filler',.003,yy,z+.176,.006,.195,.133)
                p.strip('Repaint' if yy< -6 else 'Pear',.008,yy+.012,z+.17,.009,.126,.105)
                for q in (-1,1):
                    p.strip('Cove',.013,yy+.012+q*.046,z+.18,.003,.012,.012)
        for j in (0,1):
            yy = b-.774-j*1.54
            p.strip('Cove',.083,yy,z,.009,.133,.08)
            p.strip('Lacquer',.089,yy,z,.009,.114,.066)
            for q in (-1,1):
                p.strip('Shoe',.096,yy+.025*q,z,.005,.025,.034)
        p.done(.0014)

def diffuser(p,lens,y,drop):
    """Pressed wraparound cover. The sockets darken its ends. Fresnel
    falloff breaks up the edge where it's seen from the gallery."""
    # Make the lenses from true quarter rounds, with two darker end bands.
    profile = ((.310,-.026),(.334,-.026),(.345,-.033),(.349,-.043),
               (.349,-.065),(.346,-.074),(.338,-.081),(.324,-.087),(.310,-.087))
    n = len(profile)
    for a,b,material in ((-.591,-.550,'Lacquer'),(-.550,.550,lens),(.550,.591,'Lacquer')):
        pts = [(p.X(d),y+u,CORNICE+z-drop) for u in (a,b) for d,z in profile]
        faces = [tuple(reversed(range(n))),tuple(range(n,n*2))]
        faces += [(k,(k+1)%n,n+(k+1)%n,n+k) for k in range(n)]
        p.faces(material,pts,[tuple(reversed(f)) for f in faces] if p.s>0 else faces)

def trough(s):
    # Dropped side valance and interrupted 4 ft lenses. Only the rolled lip
    # should be luminous from high in the visitor gallery.
    p = Side('Valance',s)
    span = FRONT-BACK
    p.strip('Seal',.141,(FRONT+BACK)*.5,(HEAD+CORNICE)*.5,.287,span,HEAD-CORNICE)
    count = N_TROUGH_BAYS
    pitch = span/count
    for i in range(count):
        y = FRONT-(i+.5)*pitch
        p.strip('Hood',.300,y,(HEAD+CORNICE)*.5,.041,pitch-.011,HEAD-CORNICE-.028)
    p.strip('Pewter',.319,(FRONT+BACK)*.5,CORNICE+.023,.030,span,.054)
    p.strip('Pewter',.311,(FRONT+BACK)*.5,HEAD-.023,.023,span,.052)
    p.done(.002)
    p = Side('WallWash',s)
    for j,i in enumerate(WASH[s]):
        y = FRONT-(i+.5)*pitch
        # The inside is brighter than the lip seen past the louvre.
        lens,light = ('Trough','Recess') if i!=3 else (('WestGlass','WestCell') if s<0 else ('Ceramic','NewCell'))
        if i==1:
            lens,light = 'Ceramic','NewCell'
        if i==5 and s<0:
            lens,light = 'Sleeve','NewCell'
        if j==4:
            lens,light = 'Ivory','OldCell'
        drop = .006 if i==3 else 0.
        p.strip('Frame',.192,y,CORNICE-.021,.308,1.259,.039)
        p.strip('Pewter',.314,y,CORNICE-.023,.082,1.238,.018)
        diffuser(p,lens,y,drop)
        # The old fittings have a wider ballast cover, the replacements
        # have a continuous prismatic panel right up to the back flange.
        width = {'NewCell':.270, 'OldCell':.157, 'WestCell':.157, 'Recess':.213}[light]
        p.strip(light,.308-width/2,y,CORNICE-.068-drop,width,1.180,.034)
        for q in SIDES:
            p.strip('Pewter',.194,y+q*.609,CORNICE-.061,.313,.036,.071)
            p.strip('Frame',.350,y+q*.497,CORNICE-.054,.012,.017,.064)
        p.strip('Dural',.319,y,CORNICE-.087-drop,.039,1.189,.006)
    p.done(.0023)
    # The viewing angle misses most of the ceiling. Unpowered lamps in
    # the valance catch a little spill between working ones, irregularly.
    p = Side('SpareCell',s)
    for j,i in enumerate(UNPOWERED[s]):
        y = FRONT-(i+.5)*pitch
        p.strip('Grille',.188,y,CORNICE-.017,.292,1.205,.037)
        p.cyl('Cloud',p.X(.246),y,CORNICE-.056,.019,1.101,'Y',12)
        diffuser(p,('Putty','Cloud')[j],y,.004 if j else -.006)
        for q in SIDES:
            p.strip('Pewter',.198,y+.588*q,CORNICE-.055,.320,.026,.077)
            p.strip('Lacquer',.246,y+.552*q,CORNICE-.052,.039,.028,.065)
    p.done(.0019)

def pier_code(s,y):
    """Painted building grid references above the speaker bands. The
    left pier is partly hidden even on the wider end of the gallery move."""
    f = bpy.data.curves.new('ROOM_Grid_'+PIER_CODES[s], 'FONT')
    f.body = PIER_CODES[s]
    f.size = .162
    f.offset = .0024
    f.space_character = 1.09
    f.align_x = 'CENTER'
    f.align_y = 'CENTER'
    f.materials.append(M['EnamelInk'])
    stamp = _object('Grid_'+f.body, f, (s*(W-.5795),y,2.789))
    stamp.rotation_euler = (math.pi/2,0.,-s*math.pi/2)

def service_pier(s):
    # Service pier seen beyond the Trench in the period oblique. Keep a
    # narrow chase behind the pier for the sill and continuous channel.
    y = PORT_START-PIERS[s]*PORT_PITCH
    base = next(z for a,b,z in TIERS if a<y<=b)
    roof = next(z for a,b,z in ROOFS if a<y<=b)
    p = Side('Pier',s)
    w = .459
    pier_code(s,y)
    p.slab('Board',.358,y-w/2,y+w/2,base,roof,.442)
    p.slab('Cove',.358,y-w/2-.005,y+w/2+.005,base,base+.128,.454)
    p.slab('Seal',.362,y-w/2-.008,y+w/2+.008,2.312,2.638,.458)
    p.slab('Pewter',.362,y-w/2-.011,y+w/2+.011,2.626,2.651,.464)
    p.slab('Cove',.358,y-w/2-.007,y+w/2+.007,roof-.066,roof,.450)
    for q in SIDES:
        p.strip('Frame',.564,y+q*(w*.5-.006),1.824,.041,.016,.949)
        p.strip('Frame',.566,y+q*(w*.5-.006),(roof+2.65)/2,.037,.016,roof-2.65)
    p.strip('Shell',.593,y,1.174+base,.15,.488,.298)
    p.frame('Lacquer',.668,y,1.174+base,.018,.485,.294,.013)
    p.strip('Frame',.612,y,1.316+base,.141,.479,.017)
    p.done(.0038)
    p = Side('PierGrille',s)
    cy = 1.174+base
    p.strip('Seal',.669,y,cy,.006,.431,.249)
    for j in range(13):
        first = len(p.v)
        p.strip('Casting',.681,y,cy+.018*(j-6),.023,.415,.004)
        # The sloping faces of the pressed slots catch the small wall wash.
        for k in range(first,len(p.v)):
            x,dy,z = p.v[k]
            p.v[k] = x,dy,z+.44*(s*x-W+.681)
    for q in SIDES:
        p.peg('Frame',.685,y+q*.189,cy-.095,.006,.007)
    p.strip('Lacquer',.694,y+.119,cy+.091,.006,.103,.024)
    p.peg('Pewter',.695,y-.171,cy+.086,.016,.013,16)
    p.peg('Dural',.597,y,2.478,.128,.019,32)
    p.peg('Seal',.601,y,2.478,.117,.022,32)
    for j in range(-7,8):
        length = 2.*math.sqrt(.116**2-(j*.015)**2)
        p.strip('Grille',.616,y,2.478+j*.015,.009,length,.007)
    p.done()

def signal_feed(x,y,top,hinge,center,rot):
    """The signal lead is clipped around the pole, with a service loop
    below the ballast. It enters the swivel connector along its axis."""
    from mathutils.geometry import interpolate_bezier
    p = Parts('SignalFeed')
    tie = Vector((x,y-.040,hinge+.34))
    p.cyl('Frame',x,y,tie.z,.057,.032,n=16)
    p.cyl('Pewter',x,y,tie.z+.020,.042,.012,n=16)
    mount = Vector((x-.05,y-.09,top-.022))
    side = Vector((x+.198,y-.260,hinge-.193))
    end = center+rot@Vector((.245,-.046,-.016))
    axis = rot@Vector((1.,0.,0.))
    path = interpolate_bezier(mount,mount+Vector((-.012,-.041,-.48)),
                              tie+Vector((0.,0.,.30)),tie,10)
    path += interpolate_bezier(tie,tie+Vector((.028,-.108,-.148)),
                                side+Vector((-.055,.014,.235)),side,13)[1:]
    path += interpolate_bezier(side,side+Vector((.067,-.018,-.26)),
                                end+.19*axis,end,18)[1:]
    p.tube('Seal',path,.011,10)
    p.tube('Shell',[end-.006*axis,end+.029*axis],.018,12)
    # Two straps pass around the feed and the pole, with a tab under the
    # screw. The lead has a little slack between these and the union.
    for i in (4,7):
        a=path[i]
        p.cyl('Pivot',x,y,a.z,.033,.022,n=14)
        p.cyl('Frame',a.x,a.y,a.z,.016,.022,n=12)
        p.tube('Pivot',[(x,y-.022,a.z),a],.009,6)
        p.cyl('Dural',a.x,a.y-.015,a.z,.009,.01,'Y',8)
    p.done()

def observer():
    """Fixed housing on its ceiling yoke, just visible against the side
    lighting in the archival oblique. No image source or live feed."""
    from mathutils import Euler
    p = Parts('Pendant')
    x,y = W-.590,PORT_START-.772
    hinge = CORNICE+.078
    top = ROOFS[1][2]
    p.box('Pewter',x,y,top-.024,.29,.264,.054)
    p.box('Seal',x,y,top-.058,.213,.197,.026)
    p.cyl('Pivot',x,y,(hinge+top+.105)*.5,.028,top-hinge-.205,n=20)
    p.cyl('Seal',x,y,top-.077,.077,.067)
    p.cyl('Frame',x,y,hinge+.141,.082,.093)
    p.cyl('Dural',x,y,hinge+.171,.084,.013)
    p.cyl('Grating',x,y,hinge+.198,.048,.058)
    p.cyl('Pivot',x,y,hinge+.224,.051,.014,n=16)
    p.cyl('Dural',x,y,hinge+.083,.084,.027,n=16)
    p.box('Shell',x,y,hinge+.02,.181,.196,.157)
    p.box('Seal',x,y,hinge-.088,.095,.136,.106)
    center = Vector((x,y,hinge-.337))
    yaw = .362
    for s in SIDES:
        first = len(p.v)
        p.box('Pivot',x,y+s*.151,hinge-.195,.071,.031,.389)
        p.box('Grille',x+.012,y+s*.168,hinge-.159,.022,.007,.162)
        p.cyl('Dural',x,y+s*.168,hinge-.024,.019,.024,'Y',8)
        p.cyl('Shell',x,y+s*.149,hinge-.337,.059,.055,'Y')
        p.cyl('Dural',x,y+s*.173,hinge-.337,.035,.019,'Y')
        p.cyl('Pewter',x,y+s*.189,hinge-.337,.022,.016,'Y',6)
        p.box('Frame',x,y+s*.101,hinge,.073,.132,.025)
        pan = Euler((0.,0.,yaw)).to_matrix()
        for j in range(first,len(p.v)):
            p.v[j] = tuple(center+pan@(Vector(p.v[j])-center))
    p.done(.004)
    rot = Euler((0.,-.195,yaw)).to_matrix()
    p = Parts('Recorder')
    p.box('Casting',.041,0.,0.,.300,.245,.222)
    p.box('Shell',-.167,0.,0.,.146,.256,.235)
    p.box('Frame',-.102,0.,0.,.014,.26,.239)
    p.box('Pewter',.196,0.,0.,.025,.25,.228)
    p.box('Seal',-.239,0.,0.,.010,.236,.219)
    for k in range(6):
        p.box('Grating',.063+k*.020,-.122,.028,.011,.008,.108)
    for s in SIDES:
        p.cyl('Grating',0.,s*.13,0.,.067,.028,'Y')
        p.box('Pivot',-.165,s*.129,.064,.089,.004,.026)
        p.box('Grating',-.165,s*.132,.067,.061,.003,.007)
        p.box('Pivot',.042,s*.123,-.084,.233,.006,.009)
        for dz in (-.087,.087):
            p.cyl('Frame',-.245,s*.098,dz,.008,.007,'X')
    p.cyl('Pewter',.223,-.046,-.016,.023,.048,'X')
    p.cyl('Dural',.237,-.046,-.016,.024,.012,'X')
    p.v=[tuple(center+rot@Vector(q)) for q in p.v]
    p.done(.002)
    # Two knurled adjustment rings and a slightly domed coated element.
    p = Parts('Objective')
    p.turn('Seal',(0.,0.,.011),((-.345,.059),(-.332,.063),(-.312,.061),
           (-.307,.052),(-.299,.052),(-.295,.072),(-.243,.072),(-.239,.080)),28,'X')
    p.cyl('Dural',-.292,0.,.011,.073,.011,'X',28)
    p.cyl('Frame',-.257,0.,.011,.074,.014,'X',28)
    p.cyl('Pivot',-.343,0.,.011,.060,.008,'X',28)
    p.cyl('Void',-.347,0.,.011,.053,.005,'X',28)
    for i in range(32):
        a = i*math.tau/32.
        p.cyl('Grating',-.321,.062*math.sin(a),.011+.062*math.cos(a),.003,.016,'X',6)
    p.v=[tuple(center+rot@Vector(q)) for q in p.v]
    p.done()
    p = Parts('ObjectiveGlass')
    p.turn('Coated',(0.,0.,.011),[(-.364+.016*(k/10)**2,.046*(k/10)) for k in range(1,11)],32,'X')
    p.v=[tuple(center+rot@Vector(q)) for q in p.v]
    eye = p.done()
    for face in eye.data.polygons:
        face.use_smooth = len(face.vertices)==4
    signal_feed(x,y,top,hinge,center,rot)

def walls():
    end_wall()
    observer()
    for s in SIDES:
        partitions(s)
        observations(s)
        for i in range(len(DOORS)):
            door(s,i)
        cabinet(s)
        extinguisher(s)
        trunks(s)
        trough(s)
        service_pier(s)

# Ceiling. Service openings are true cut-outs in the suspended grid.
def square(p,mat,x,y,z,w,d,bar,t):
    for s in SIDES:
        p.box(mat,x+s*(w-bar)/2,y,z,bar,d,t)
        p.box(mat,x,y+s*(d-bar)/2,z,w-2*bar-.0004,bar,t)

def cone(p,mat,x,y,z,profile):
    """Folded square-section baffles. Profile travels inward from the skirt."""
    v,f = [],[]
    for i,(r,h) in enumerate(profile):
        v.extend((x+u*r,y+w*r,z+h) for u,w in ((-1,-1),(1,-1),(1,1),(-1,1)))
    for i in range(len(profile)):
        a,b = i*4,(i+1)%len(profile)*4
        for j in range(4):
            k = (j+1)%4
            f.append((a+j,b+j,b+k,a+k))
    p.faces(mat,v,f)

def grille(p,x,y,z,number):
    p.box('Seal',x,y,z+.107,.608,.608,.029)
    edge = 'Old' if number in STAINED else 'Frame'
    cone(p,edge,x,y,z,((.312,-.006),(.242,-.038),(.225,-.038),(.225,-.032),(.312,.002)))
    square(p,'Pewter',x,y,z-.020,.587,.587,.009,.009)
    for j in range(N_LOUVRES):
        r = .207-j*.031
        cone(p,'Grille',x,y,z,((r,-.034),(r-.008,-.034),(r-.032,.019),(r-.025,.020)))
    p.box('Pewter',x,y,z-.017,.060,.060,.033)
    for s in SIDES:
        p.box('Cove',x+s*.095,y,z+.053,.022,.535,.066)

def red_recess(p,x,y,z):
    w = TILE_WIDTH
    p.box('Void',x,y,z+.098,w,w,.018)
    square(p,'Seal',x,y,z+.041,w+.016,w+.016,.043,.098)
    square(p,'Pewter',x,y,z-.004,w+.028,w+.028,.011,.012)
    p.box('Pilot',x,y-.254,z+.012,.502,.019,.022)
    for q in SIDES:
        p.box('Pilot',x+q*.258,y-.062,z+.008,.014,.379,.015)

def troffer(p,x,y,z,n):
    w,d = TROFFER_LENGTH,TROFFER_DEPTH
    p.box('Lacquer',x,y,z+.134,w+.03,d+.016,.022)
    square(p,'Pewter',x,y,z+.063,w+.024,d+.021,.023,.135)
    square(p,'Frame',x,y,z-.006,w+.063,d+.064,.045,.012)
    square(p,'Dural',x,y,z-.011,w+.040,d+.042,.012,.005)
    p.box('Lacquer',x,y,z+.051,.035,d-.025,.114)
    for s in SIDES:
        a = x+s*.638
        dead = n in DEAD and s==(-1 if n%2 else 1)
        bulb = 'Cloud' if dead else 'Tube'
        glass = 'Cloud' if dead else ('Opal' if n in REGLAZED and s==1 else 'Pearl')
        p.cyl(bulb,a,y,z+.074,.019,1.195,'X',12)
        for q in SIDES:
            p.cyl('Frame',a+q*.598,y,z+.074,.020,.021,'X',10)
            p.box('Porcelain',a+q*.608,y,z+.088,.022,.046,.09)
            p.box('Frame',a+q*.468,y-.135,z-.012,.047,.026,.013)
        p.box(glass,a,y,z+.013,1.235,.271,.018)
        for q in SIDES:
            p.box('Frame',a,y+q*.135,z+.005,1.238,.016,.025)

def outlet(p,x,y,z):
    p.turn('Frame',(x,y,z),((-.017,.105),(-.014,.117),(.008,.119)),24)
    p.cyl('Seal',x,y,z-.019,.097,.007,n=24)
    for j in range(3):
        r = .083-j*.026
        p.turn('Grille',(x,y,z),((-.031-j*.003,r-.012),(-.025-j*.003,r),(-.021-j*.003,r)),20)
        p.cyl('Seal',x,y,z-.032-j*.003,r-.013,.005,n=20)
    p.cyl('Dural',x,y,z-.039,.015,.009,n=12)

def sprinkler(p,x,y,z):
    p.turn('Pewter',(x,y,z),((-.036,.026),(-.027,.046),(-.006,.058),(.003,.057)),16)
    p.turn('Dural',(x,y,z),((-.062,.018),(-.058,.030),(-.040,.028),(-.033,.021)),12)
    for q in SIDES:
        p.box('Valve',x+q*.016,y,z-.082,.006,.009,.042)
    p.cyl('Tank',x,y,z-.081,.005,.042,n=8)
    p.cyl('Dural',x,y,z-.104,.024,.007)

def openings(i):
    if not i:
        return []
    y = B.STRIP_Y[i-1]
    apertures = [(x,y,TROFFER_LENGTH,TROFFER_DEPTH) for x in STRIP_X]
    for x in RETURN_X+(PILOT_X if i==1 else ()):
        apertures.append((x,y-.9144,TILE_WIDTH,TILE_WIDTH))
    return apertures

def punch(rects,hole):
    x,y,w,d = hole
    l,r = x-w*.5,x+w*.5
    b,t = y-d*.5,y+d*.5
    for x0,x1,y0,y1 in rects:
        if x0>=r or x1<=l or y0>=t or y1<=b:
            yield x0,x1,y0,y1
        else:
            yield x0,min(l,x1),y0,y1
            yield max(r,x0),x1,y0,y1
            yield max(l,x0),min(r,x1),y0,min(b,y1)
            yield max(l,x0),min(r,x1),max(t,y0),y1

def acoustic(i,lo,hi,z):
    p = Parts('Acoustic_%d'%i)
    cut = openings(i)
    depth = hi-lo
    count = int(round(depth/.94))
    # Soft shadow gaps between the lay-in panels give the grid its spacing.
    for j in range(count):
        a,b = lo+depth*j/count,lo+depth*(j+1)/count
        for k in range(2*GRID_HALF_COUNT+1):
            x = (k-GRID_HALF_COUNT)*TILE_WIDTH
            l,r = max(-W,x-TILE_WIDTH*.5),min(W,x+TILE_WIDTH*.5)
            rects = [(l,r,a,b)]
            for hole in cut:
                rects = [(x0,x1,y0,y1) for x0,x1,y0,y1 in punch(rects,hole)
                         if x1-x0>.015 and y1-y0>.015]
            off = (i,j,k) in OFF_SEAMS
            gap = .014 if off else .0055
            for x0,x1,y0,y1 in rects:
                p.box('Acoustic',(x0+x1)*.5,(y0+y1)*.5,z+(.007 if off else .012),
                      x1-x0-gap,y1-y0-.0055,.024)
    p.done(.0016)
    p = Parts('Roof_%d'%i)
    p.box('Cove',0.,(hi+lo)*.5,z+.225,2*W+.467,depth,.122)
    if not i:
        p.box('Cove',0.,FRONT+.07,z+.117,2*W+.467,.144,.252)
    if i:
        base = ROOFS[i-1][2]
        # Vertical shadow fascia is the only part routinely seen from above
        # the dropped grid. Close all the way up to the back of the lid.
        p.box('Plenum',0.,hi+.031,(z+base+.266)*.5,2*W+.467,.062,z-base+.266)
        p.box('Pewter',0.,hi-.008,base+.014,2*W,.018,.042)
        p.box('Frame',0.,hi-.004,z+.023,2*W,.016,.035)
    p.done()

def overhead():
    for i,(lo,hi,z) in enumerate(ROOFS):
        acoustic(i,lo,hi,z)
        if i:
            y = B.STRIP_Y[i-1]
            p = Parts('Troffers_%d'%i)
            for k,x in enumerate(STRIP_X):
                troffer(p,x,y,z,k+len(STRIP_X)*(i-1))
            p.done()
            p = Parts('Returns_%d'%i)
            for k,x in enumerate(RETURN_X):
                grille(p,x,y-.9144,z,k+len(RETURN_X)*(i-1))
            p.done()
            if i==1:
                p = Parts('RedRecesses')
                for x in PILOT_X:
                    red_recess(p,x,y-.9144,z)
                p.done()
    p = Parts('Escutcheons')
    for i,x,y in SPRINKLERS:
        sprinkler(p,x,y,ROOFS[i][2])
    for i,x,y in JETS:
        outlet(p,x,y,ROOFS[i][2])
    p.done()

def _area(name,point,target,dims,power,spread=180):
    n = 'LAMP_'+name
    lamp = bpy.data.lights.new('ROOM_'+n, 'AREA')
    lamp.energy = power
    lamp.shape = 'RECTANGLE'
    lamp.size,lamp.size_y = dims
    lamp.spread = math.radians(spread)
    # Native 4100 K. The per-channel filter on the lamp matches the
    # lead's camera balance at this temperature. look.py may adjust it.
    lamp.use_temperature = True
    lamp.temperature = TEMP_K
    lamp.color = STRIP_FILTER if spread==180 else GROUP_FILTER
    ob = _object(n, lamp, point)
    ob.rotation_euler = (Vector(target)-Vector(point)).to_track_quat('-Z','Y').to_euler()
    return ob

def practicals():
    """Keep the upper edge of each tilted rectangle clear of its louvre."""
    for i,(y,power) in enumerate(zip(B.STRIP_Y,STRIP_POWERS)):
        z = ROOFS[i+1][2]-.105
        _area('Strip_%d'%(i+1),(0.,y,z),(0.,y-.7,0.),(13.,.69),power)
    for name,x,bank,dz,role,size,watts,angle in GROUPS:
        cx,cy,cz = B.chair(role)
        _area(name,(x,B.STRIP_Y[bank],ROOFS[bank+1][2]-dz),
              (cx,cy-.04,cz+.922),size,watts,angle)

def build():
    global _room,M
    import region_room_service
    _room = bpy.data.collections.new('ROOM')
    bpy.context.scene.collection.children.link(_room)
    M = {}
    _finishes()
    floors()
    walls()
    region_room_service.dress()
    overhead()
    practicals()
