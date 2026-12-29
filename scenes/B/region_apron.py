"""Gando civil apron. Distances in base.field() axes, a metre to a unit.
The front of each building faces +t. Local +X on the transports is forward.
All detail lives on the field. No handlers, supplementary lights or external maps.
"""
import random
from math import cos, sin, pi, radians, hypot, sqrt
import bpy
from mathutils import Vector
import base as B
import shared

SEED = 730630
PREFIX = "APRON_"
SLAB_REPAIRS = 7
OLD_BAYS = 4
TURN_RADIUS = 24.
# Small (t,s) offsets from PARKED, then yaw in degrees from +t.
PARKING = ((8.,9.,68.), (-2.7,1.5,92.), (.6,1.7,111.))
# The first stair sits at the rear hatch in transport coordinates. The other
# was pushed aside on the concrete before departure.
STAIRS = ((-4.384,2.158,-86.5),(-316,2289,113))
VAN = (-315,2111,72)
TUG = (-266,2188,99)
DOLLY_COUNT = 2
TREE_GROUPS = ((-389,1368,11),(-433,1682,7),(-444,1936,8))
STAINED_PIPES = (0,1,4)
RUSTED_RAILS = (0,1,3)
PATCHED_ROOFS = (0,1,2,4)
NEW_ROOFS = (0,3,7)
SAND_ROUTES = (0,1)
PART_OPEN = (0,5)

# The older terminal and the new, taller domestic block are kept separate.
# A plain masonry fascia occupies the original letter board above the entrance.
WINDOW_REPAIRS=((0,1),(1,4),(2,3),(2,8),(4,5))
HALL_BAYS=(10,11,12,6,7,12)
HALL_COATS=('stucco','ivory','whitewash','paint','ivory','sand')

# Datum for each industrial unit is the centre of its slab. Front wall runs along s.
# Door schedule = [bay centre, clear opening, head, number of leaves].
# The release corridor looks through units 2 & 3. Avoid a dark slot under the tyres.
DOORS = (
    ((-19,18,4.45,5),(1,17,4.79,4),(25.5,21,5.12,6)),
    ((7.14,18,3.11,6),),
    ((-17.62,27,6.6,6),(12.63,22.34,5.1,5)),
    ((2,45,8.24,10),),
    ((-22,17,4.47,4),(2,13.5,4.3,4),(13.6,6.3,4.3,2)),
    ((2,27,5.6,6),),
    ((-5,11,3.6,4),),
    ((-14,17,4.1,4),(10,16,4.1,4)),
)
SHELLS = ('whitewash','whitewash','mineral','oldlime','paint','curtain','sand','lime')
ROOF_RISE = (1.44,.75,1.66,2.08,.93,.7,.65,.79)
# Glazing groups on south ends, protected by concrete mullions.
END_LIGHTS = (4,3,4,3,5,2,2,3)
OPEN_REPAIR = 1

# Repair work is concentrated at the south end, away from the main door.
# The upper panels stay pale where 001's nose wheel crosses.
FASCIA_BAYS = (
    ((-38.8,-31.3,'paint'),(-31.3,-17.65,'ivory'),(-17.65,-4.17,'whitewash'),
     (-4.17,9.34,'primed'),(9.34,31.52,'whitewash'),(31.52,38.3,'ivory')),
    ((-19.6,-13.1,'sand'),(-13.1,-4.0,'ivory'),(-4.,6.1,'whitewash'),
     (6.1,15.9,'ivory'),(15.9,19.7,'paint')))


# Irregular shelves of gravel and buff broom, mostly along the undisturbed edge.
# Leave a bare length between groups. The runway verge has its own finer planting.
SHELVES = (
    (-123,1540,37,6, .22),(-129,1647,29,3,.125),(-123,1704,34,5,.26),
    (-131,1757,18,4,.09),(-125,1790,12,3,.18),(-119,1843,23,3,.11),
    (-129,1895,15,5,.18),(-124,2101,38,4,.17),(-131,2183,31,5,.08),
    (-209,1452,52,12,.32),(-270,1545,83,19,.44),(-248,1646,66,11,.355),
    (-278,1774,49,12,.27),(-209,1749,37,7,.18),(-188,1832,39,7,.14),
    (-302,1746,41,6,.24),(-362,1587,47,8,.21),(-391,1664,49,14,.46),
    (-411,1921,36,6,.19),(-427,1961,36,8,.21),
    (-432,2169,17,8,.18),(-434,2198,12,6,.15),(-418,2346,36,8,.23))
SHELF_STEPS = 12
TUFT_CLUMPS = 6

BRANCHES = 8
BROOMS = 3
BLADE_FANS = 11
CROWN_FORKS = 4
UNDERSTOREY = (0, 4, 9)

# Cleared after each build. Materials themselves live on the meshes.
M = {}


def material(name, colour, rough=.76, metal=0):
    mat = bpy.data.materials.new(PREFIX+name)
    mat.use_nodes=True
    mat.diffuse_color=shared._linear(colour)
    p=mat.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value=mat.diffuse_color
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    M[name]=mat
    return mat


def palette():
    for k,v in {
        'scoria':'#AC8969','taxi':'#BAAE99','slab':'#A2998D',
        'track':'#988067','lane':'#827973','old':'#C6B7A3','patch':'#877D72',
        'yellow':'#DBB762','lime':'#CDBEA4','ash':'#AEA598','sand':'#BDAA92',
        'ivory':'#D6C9AE','whitewash':'#D5CFC3','curtain':'#ACAFA7',
        'porch':'#625956','soot':'#443D39','seal':'#6F6761',
        'iron':'#817975','clay':'#8D644B','dribble':'#A69279',
        'bark':'#67513F','leaf':'#5B5E44','lightleaf':'#777659','shade':'#454934',
        'tyre':'#343030','tender':'#B1C4A9','tow':'#D3BE8E','dullred':'#9C6756'
    }.items():material(k,v)
    material('nickel','#ABA8A0',.43,.52)
    material('old_sheet','#8C8880',.65,.32)
    material('alloy','#B9B9B4',.41,.55)
    material('zinc','#ADB0AC',.57,.38)
    material('glass','#46545B',.32,.15)
    material('dustglass','#696E6C',.42,.13)
    material('reflection','#818889',.38,.10)

    material('butter','#CEBE9D',.81)
    material('paint','#C0BAAA',.65,.09)
    material('primed','#BABBB0',.58,.1)
    material('stucco','#E3D9C3',.79)
    material('warmfoil','#C4BBA8',.57,.27)
    material('frosted','#959F9F',.51)
    material('greenblind','#89917E',.55)
    material('rind','#AD896E',.83)
    material('basecourse','#9B8D7C',.87)
    material('conduit','#898681',.56,.41)
    material('shaded','#6C7579',.56,.04)
    material('ochre','#B79361',.68)
    material('slag','#695143',.86)
    material('new_galv','#949694',.57,.41)
    material('roof','#AD9D87',.78,.12)
    material('ironwash','#95725B',.69,.22)
    material('felt','#817C75',.89)
    material('dustleaf','#706A4F',.86)
    material('dry_leaf','#868060',.88)
    material('flint','#4B4744',.52,.21)
    material('bluegrey','#697880',.5,.24)
    material('canvas','#BCB7A7',.67)
    material('sunsilver','#B1B1AC',.48,.55)
    material('satin','#A7AAA9',.47,.54)
    material('tarnish','#878880',.57,.53)
    material('noseglass','#373D41',.25,.2)
    material('blown','#9D9A8B',.5,.29)
    material('ceramic','#C6C2B4',.57,.2)
    material('prop','#504D46',.53,.25)
    material('finpatch','#BC9C83',.58,.14)
    material('blackout','#403E3C',.76)
    weather(M['sunsilver'],(.6,.85,1.3),.165)
    weather(M['canvas'],(.39,.75,.94),.19)
    # The leaf outline is cut only at the rim. The woody centres stay solid.
    # Positions before wind deformation keep holes and highlights fixed to twigs.
    material('inner_leaf','#666648',.77)
    for m in ('shade','leaf','lightleaf','dry_leaf','dustleaf','inner_leaf'):
        mat=M[m]
        t=mat.node_tree
        p=t.nodes['Principled BSDF']
        n,link=t.nodes.new,t.links.new
        co=n('ShaderNodeAttribute')
        co.attribute_name=PREFIX+'twig'
        a=n('ShaderNodeTexNoise')
        link(co.outputs['Vector'],a.inputs[0])
        a.inputs['Scale'].default_value=5.47
        a.inputs['Detail'].default_value=2.73
        a.inputs['Roughness'].default_value=.72
        ramp=n('ShaderNodeValToRGB')
        u,v=ramp.color_ramp.elements
        u.position=.375
        v.position=.641
        u.color=tuple(c*.37 for c in mat.diffuse_color[:3])+(1.,)
        v.color=tuple(c*1.48 for c in mat.diffuse_color[:3])+(1.,)
        link(a.outputs['Fac'],ramp.inputs[0])
        link(ramp.outputs[0],p.inputs['Base Color'])
        if m not in ('shade','leaf'):
            # The stem end is dense. At the exposed tips only tufts of
            # needles remain. Cut with a threshold to limit transparent paths.
            rim=n('ShaderNodeAttribute')
            rim.attribute_name=PREFIX+'tip'
            density=n('ShaderNodeMapRange')
            density.inputs[3].default_value=.412
            density.inputs[4].default_value=.588
            link(rim.outputs['Fac'],density.inputs[0])
            mask=n('ShaderNodeMath')
            mask.operation='GREATER_THAN'
            link(a.outputs[0],mask.inputs[0])
            link(density.outputs[0],mask.inputs[1])
            link(mask.outputs[0],p.inputs['Alpha'])
    material('apronwear','#908984',.84)
    material('sweep','#9F9386',.8)
    material('roadbed','#938572',.9)
    material('old_tar','#756960',.9)
    material('towpath','#AC9F8A',.84)
    material('drift','#BA986B',.91)
    material('stone','#9C8063',.89)
    material('oat','#A48A63',.81)
    material('grass','#B49B74',.83)
    material('grasslight','#CAB590',.82)
    material('stem','#856D53',.84)
    material('sage','#777359',.76)
    for key,scale,spread in (
            ('scoria',(.053,.039,.18),.351),('slab',(.064,.069,.21),.226),
            ('taxi',(.164,.047,.22),.263),('lane',(.3,.094,.3),.313),
            ('yellow',(2.7,3.74,1.),.463),('patch',(.31,.64,.32),.46),
            ('track',(.43,.51,.51),.46),('apronwear',(.33,.48,.5),.48),
            ('sweep',(.46,.91,.3),.34),('roadbed',(.27,.33,.3),.44),
            ('towpath',(.4,.16,.25),.46),('drift',(.35,.24,.12),.6)):
        weather(M[key],scale,spread)
    expansion_joints(M['taxi'],6.)
    expansion_joints(M['slab'],6.2)

    # Chalk blooms in patches over render. Water from the roof leaves tall trails.
    for key in ('whitewash','ivory','lime','sand','stucco','butter','paint',
                'primed','warmfoil','curtain','ash','old_sheet','roof','basecourse'):
        weather(M[key],(.312,.246,.083),.277,wall=True)
    weather(M['clay'],(2.6,4.3,2.6),.62)
    weather(M['dribble'],(1.47,5.1,.48),.44,wall=True)


def expansion_joints(mat,gap):
    """Saw cuts, and different batches of cement either side of them."""
    t=mat.node_tree
    n,link=t.nodes.new,t.links.new
    dest=t.nodes['Principled BSDF'].inputs['Base Color']
    source=dest.links[0].from_socket
    tc=n('ShaderNodeTexCoord')
    uv=n('ShaderNodeVectorMath')
    uv.operation='MULTIPLY'
    link(tc.outputs['Object'],uv.inputs[0])
    uv.inputs[1].default_value=(1/gap,1/gap,0)
    fract=n('ShaderNodeVectorMath')
    fract.operation='FRACTION'
    link(uv.outputs[0],fract.inputs[0])
    sub=n('ShaderNodeVectorMath')
    sub.operation='SUBTRACT'
    link(fract.outputs[0],sub.inputs[0])
    sub.inputs[1].default_value=(.5,.5,0)
    ab=n('ShaderNodeVectorMath')
    ab.operation='ABSOLUTE'
    link(sub.outputs[0],ab.inputs[0])
    xy=n('ShaderNodeSeparateXYZ')
    link(ab.outputs[0],xy.inputs[0])
    d=n('ShaderNodeMath')
    d.operation='MAXIMUM'
    for j in (0,1):link(xy.outputs[j],d.inputs[j])
    seam=n('ShaderNodeMapRange')
    link(d.outputs[0],seam.inputs[0])
    seam.inputs[1].default_value=.493
    seam.inputs[2].default_value=.499
    seam.inputs[3].default_value=1.
    seam.inputs[4].default_value=.465
    indices=n('ShaderNodeVectorMath')
    indices.operation='FLOOR'
    link(uv.outputs[0],indices.inputs[0])
    batch=n('ShaderNodeTexWhiteNoise')
    link(indices.outputs[0],batch.inputs[0])
    shift=n('ShaderNodeMapRange')
    link(batch.outputs[0],shift.inputs[0])
    shift.inputs[3].default_value=.856
    shift.inputs[4].default_value=1.105
    coeff=n('ShaderNodeMath')
    coeff.operation='MULTIPLY'
    link(shift.outputs[0],coeff.inputs[0])
    link(seam.outputs[0],coeff.inputs[1])
    scale=n('ShaderNodeVectorMath')
    scale.operation='SCALE'
    link(source,scale.inputs[0])
    link(coeff.outputs[0],scale.inputs['Scale'])
    link(scale.outputs[0],dest)


def weather(mat,scale,spread,wall=False):
    """Linear colour and roughness drift in mesh metres. No world-space sampling."""
    t=mat.node_tree
    n,link=t.nodes.new,t.links.new
    p=t.nodes['Principled BSDF']
    co=n('ShaderNodeTexCoord')
    v=n('ShaderNodeVectorMath')
    v.operation='MULTIPLY'
    link(co.outputs['Object'],v.inputs[0])
    v.inputs[1].default_value=scale
    noise=n('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=1.
    noise.inputs['Detail'].default_value=4.
    noise.inputs['Roughness'].default_value=.58
    link(v.outputs[0],noise.inputs[0])
    ramp=n('ShaderNodeValToRGB')
    a,b=ramp.color_ramp.elements
    a.position=.28
    b.position=.72
    a.color=tuple(c*(1-spread*k) for c,k in zip(mat.diffuse_color,(.81,1.,1.14,0)))
    b.color=tuple(c*(1+spread*k) for c,k in zip(mat.diffuse_color,(.64,.7,.77,0)))
    link(noise.outputs[0],ramp.inputs[0])
    color=ramp.outputs[0]
    if wall:
        z=n('ShaderNodeSeparateXYZ')
        link(co.outputs['Object'],z.inputs[0])
        band=n('ShaderNodeMath')
        band.operation='SUBTRACT'
        link(z.outputs[2],band.inputs[0])
        link(noise.outputs[0],band.inputs[1])
        fade=n('ShaderNodeMapRange')
        link(band.outputs[0],fade.inputs[0])
        fade.inputs[1].default_value=-.45
        fade.inputs[2].default_value=1.31
        fade.inputs[3].default_value=.71
        fade.inputs[4].default_value=0.
        mix=n('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        link(fade.outputs[0],mix.inputs[0])
        link(color,mix.inputs[1])
        mix.inputs[2].default_value=(.37,.31,.23,1)
        color=mix.outputs[0]
    link(color,p.inputs['Base Color'])
    rough=n('ShaderNodeMapRange')
    link(noise.outputs[0],rough.inputs[0])
    rough.inputs[1].default_value=.3
    rough.inputs[2].default_value=.7
    rough.inputs[3].default_value=min(.99,p.inputs['Roughness'].default_value+.09)
    rough.inputs[4].default_value=p.inputs['Roughness'].default_value-.085
    link(rough.outputs[0],p.inputs['Roughness'])

class Parts:
    """Batch fittings by asset. Store flat and smooth surfaces on the same mesh."""
    def __init__(self):
        self.v,self.f,self.i,self.s=[],[],[],[]
        self.m={}
    def part(self,v,faces,m,smooth=False):
        n=len(self.v)
        self.v.extend(v)
        for j,face in enumerate(faces):
            self.f.append(tuple(n+k for k in face))
            key=m if isinstance(m,str) else m[j]
            self.i.append(self.m.setdefault(key,len(self.m)))
            self.s.append(smooth)
    def face(self,pts,m):
        self.part(pts,[range(len(pts))],m)
    def box(self,x,y,z,w,d,h,m):
        self.part([(x+a*w/2,y+b*d/2,z+c*h/2) for c in (-1,1)
                   for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))],
                  ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)),m)
    def rings(self,sections,m,cap=True,smooth=False):
        n=len(sections[0])
        faces=[]
        for j in range(len(sections)-1):
            for k in range(n):
                a=j*n+k
                b=j*n+(k+1)%n
                faces.append((a,b,b+n,a+n))
        if cap:
            faces.extend((range(n-1,-1,-1),range((len(sections)-1)*n,len(sections)*n)))
        self.part([p for section in sections for p in section],faces,m,smooth)
    def rod(self,a,b,r,m,n=8,r2=None):
        a,b=Vector(a),Vector(b)
        axis=(b-a).normalized()
        u=axis.orthogonal().normalized()
        v=axis.cross(u)
        rays=[u*cos(i*2*pi/n)+v*sin(i*2*pi/n) for i in range(n)]
        self.rings([[tuple(a+r*d) for d in rays],[tuple(b+(r if r2 is None else r2)*d) for d in rays]],m)
    def panel(self,x,y,w,d,z,m):
        self.face([(x+a*w/2,y+b*d/2,z) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))],m)
    def strip(self,pts,w,z,m):
        rows=[]
        for j,(x,y) in enumerate(pts):
            p,q=pts[max(0,j-1)],pts[min(j+1,len(pts)-1)]
            a,b=q[0]-p[0],q[1]-p[1]
            sc=w*.5/hypot(a,b)
            h=z(x,y) if callable(z) else z
            rows.extend(((x+b*sc,y-a*sc,h),(x-b*sc,y+a*sc,h)))
        self.part(rows,[(i,i+2,i+3,i+1) for i in range(0,len(rows)-2,2)],m)
    def finish(self,label,pos=(0,0,0),angle=0):
        name=PREFIX+label
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.v,[],self.f)
        for k in self.m:me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.i)
        me.polygons.foreach_set('use_smooth',self.s)
        me.update()
        ob=bpy.data.objects.new(name,me)
        bpy.data.collections['APRON'].objects.link(ob)
        ob.parent=B.field()
        ob.location=pos
        ob.rotation_euler.z=radians(angle)
        return ob


def patch(r,pts,m,reverse=False):
    r.face(pts[::-1] if reverse else pts,m)

# The shallow t/s grade is continuous from RIDGE to VERGE, underneath the paving.
def field_z(t):
    return B.INLAND_Z+(B.SHOULDER_Z-B.INLAND_Z)*max(0,(t-B.TAXI_T)/(B.APRON_EDGE-B.TAXI_T))


def bezier(p0,p1,p2,p3,n):
    return [tuple(a*(1-t)**3+3*b*t*(1-t)**2+3*c*t*t*(1-t)+d*t**3
                  for a,b,c,d in zip(p0,p1,p2,p3)) for t in [j/n for j in range(n+1)]]


# Airfield paving and dry shoulders


def ground():
    r=Parts()
    for l,h in ((B.INLAND,B.TAXI_T),(B.TAXI_T,B.APRON_EDGE)):
        r.face([(l,B.FIELD_START,field_z(l)),(h,B.FIELD_START,field_z(h)),
                (h,B.FIELD_END,field_z(h)),(l,B.FIELD_END,field_z(l))],'scoria')
    r.finish('Alluvium')
    r=Parts()
    t,z=B.TAXI_T,B.TAXI_Z
    r.panel(t,B.RUNWAY_L/2,B.TAXI_W,B.RUNWAY_L,z,'taxi')
    r.panel(t,B.RUNWAY_L/2,.18,B.RUNWAY_L-64,z+.001,'yellow')
    for k in (-1,1):
        a=t+k*B.TAXI_W/2
        # Broken seal at the shoulder. This is tucked below all the exits.
        for j in range(2):
            u,v=a+j*2.7*k,a+(j+1)*2.7*k
            upper=(z if j==0 else field_z(u)+.004)
            lower=field_z(v)+(.004 if j==0 else -.012)
            patch(r,[(u,0,upper),(v,0,lower),(v,B.RUNWAY_L,lower),(u,B.RUNWAY_L,upper)],
                  'roadbed' if j else 'old_tar',k<0)
        # Rubber scuffed on both sides of the main longitudinal joint.
        r.panel(t+k*3.47,B.RUNWAY_L/2,.93,B.RUNWAY_L-61,z+.00058,'towpath')
    r.finish('Parallel')
    for i,(s,k) in enumerate(B.LINKS):link(i,s,k)
    for i,pad in enumerate(B.PADS):padwork(i,*pad)
    spurs()
    lanes()
    infield()


def spurs():
    r=Parts()
    for s in B.SPURS:
        x,y,w,d=min(B.PADS,key=lambda q:abs(q[1]-s))
        a,b=x+w/2,B.TAXI_T-B.TAXI_W/2
        def pair(t):
            x=a+(b-a)*t
            span=B.LINK_W*.5+6*(1-sqrt(max(0,1-(2*t-1)**2)))
            z=B.PAD_Z+(B.TAXI_Z-B.PAD_Z)*t
            return [(x,s+f*span,z) for f in (-1,1)]
        for j in range(18):
            l,h=pair(j/18),pair((j+1)/18)
            r.face([l[0],h[0],h[1],l[1]],'taxi')
        r.face([(a,s-.097,B.PAD_Z+.001),(b,s-.097,B.TAXI_Z+.001),
                (b,s+.097,B.TAXI_Z+.001),(a,s+.097,B.PAD_Z+.001)],'yellow')
    r.finish('Pad.spurs')


def lanes():
    r=Parts()
    routes=([(-452,670),(-451,1060),(-431,1240),(-430,1390),(-455,1750),
             (-461,1940),(-461,2180),(-453,2350),(-408,2600)],
            [(-290,1380),(-316,1590),(-328,1720),(-330,1860),(-355,1900)])
    for j,pts in enumerate(routes):
        z=-.027+.001*j
        r.strip(pts,5.4+j*.4,z,'lane')
        for k in (-1,1):r.strip([(x+k*.94,y) for x,y in pts],.402,z+.0006,'old_tar')
    for i in SAND_ROUTES:
        x,y,w,d,h=B.SHEDS[i]
        for k in (-.88,.88):
            pts=bezier((x+w/2,y+k),(x+w/2+10,y+k),(x+w/2+26,y+k+8*(2*i-1)),
                       ((-327,-335)[i],y+(2*i-1)*32+k),26)
            r.strip(pts,.46,-.031,'track')
    for i,(t,s,w,d,h) in enumerate(B.SHEDS):
        # Narrow apron returns between the edge of the concrete and each gate.
        x=t+w/2
        reach=B.PADS[1][0]-B.PADS[1][2]*.5-x if 2<=i<=4 else (13 if i==0 else 9.8)
        r.panel(x+reach*.5,s,reach+.34,d+2.03,B.PAD_Z-.005,'slab')
        r.panel(x+reach-.34,s,.384,d+1.78,B.PAD_Z-.004,'roadbed')
        for j,(c,width,height,n) in enumerate(DOORS[i]):
            for k in (-1,1):
                pts=[(x+u*reach,s+c+k*1.27+.21*j*u*u) for u in (0,.3,.5,.8,1)]
                r.strip(pts,.63,B.PAD_Z-.003,'apronwear')
    r.finish('Service.lanes')


def link(i,s,k):
    """Slant exit with constant width normal to its path, eased into both edges."""
    r=Parts()
    a,b=B.TAXI_T+B.TAXI_W/2,-B.EDGE
    slope=(s-k)/(b-B.TAXI_T)
    w=B.LINK_W*.5*hypot(1,slope)
    def grade(x,y):return max(B.TAXI_Z,B.TAXI_Z*(b-x)/(b-a))
    def pair(t):
        x=a+(b-a)*t
        mid=s+slope*(x-b)
        dx=min(x-a,b-x)
        dr=max(0,1-dx/18)
        flare=16*(1-sqrt(max(0,1-dr**2)))
        return [(x,mid+u*(w+flare),grade(x,mid)) for u in (-1,1)]
    n=72
    for j in range(n):
        # Tighten tessellation where curves meet a paved shoulder.
        l,h=[pair(.5-.5*cos(pi*u/n)) for u in (j,j+1)]
        r.face([l[0],h[0],h[1],l[1]],'taxi')
        for edge,sign in enumerate((-1,1)):
            u,v=l[edge],h[edge]
            def foot(p):
                # Down under the neighbour rather than a second coplanar grade.
                return (p[0],p[1]+sign*.63,p[2]-.084)
            patch(r,[u,foot(u),foot(v),v],'roadbed',sign==1)
    dy=1 if s>k or i==4 else -1
    p=(B.TAXI_T,k-dy*TURN_RADIUS)
    q=(B.TAXI_T,k)
    t=(B.TAXI_T+TURN_RADIUS,k+TURN_RADIUS*slope)
    pts=[tuple((1-u)**2*x+2*u*(1-u)*y+u*u*z for x,y,z in zip(p,q,t)) for u in [j/22 for j in range(23)]]
    pts.extend(((b-6,s-slope*6),(b-.26,s-slope*.26)))
    r.strip(pts,.212,lambda x,y:grade(x,y)+.0013,'yellow')
    # Paired faint rubbed arcs ending before the shoulder.
    for u in (-1,1):
        apts=[]
        for j,(x,y) in enumerate(pts[:-1]):
            dx=pts[j+1][0]-x
            dy=pts[j+1][1]-y
            sc=3.22*u/hypot(dx,dy)
            apts.append((x+dy*sc,y-dx*sc))
        r.strip(apts,1.29,lambda x,y:grade(x,y)+.00072,'towpath')
    r.finish('Turn.%02d'%i)


def padwork(i,x,y,w,d):
    r=Parts()
    z=B.PAD_Z
    r.panel(0,0,w,d,z,'slab')
    rng=random.Random(SEED+i)
    for a in (-1,1):
        r.panel((w*.5-.26)*a,0,.48,d-.03,z+.00044,'roadbed')
        r.panel(0,(d*.5-.23)*a,w-1.08,.44,z+.00044,'roadbed')
        for j in (0,1):
            lateral=w*.5-14.37
            r.panel((lateral+j*1.67)*a,0,.44,d-16,z+.0005,'apronwear')
    for j in range(i,SLAB_REPAIRS,2):
        a=rng.randrange(-8,11)*6.2+rng.uniform(2.55,3.37)
        b=rng.randrange(-32,33)*6.2+rng.uniform(2.83,3.28)
        r.panel(a,b,rng.uniform(5.6,6.35),6.09,z+.001,'patch')
        r.panel(a-3.103,b,.121,6.43,z+.0012,'old_tar')
    for j in range(i,OLD_BAYS,2):
        r.strip([(41,-130+80*j),(3,-130+80*j),(3,-92+80*j),(41,-92+80*j)],.42,z+.00168,'old')
    for s in B.SPURS:
        if abs(s-y)>d*.5:continue
        for k in (-1,1):
            a=w*.5
            p=s-y+k*2.81
            turn=1 if p<0 else -1
            pts=bezier((a,p),(a-27,p),(a-46+k*2,p+3*turn),(a-51+k*2,p+45*turn),22)
            r.strip(pts,.99,z+.0019,'apronwear')
    if i:
        def spill(x0,y0,a,b,angle):
            # Wind drags the stain back past the prop circle. Each oil patch
            # bleeds into a much larger, dull rim of old cement.
            for k in range(2):
                loop=[]
                for j in range(15):
                    phi=j*(2*pi/15.)
                    f=rng.uniform(.73,1.174)*(1. if not k else .535)
                    u=a*cos(phi)*f
                    v=b*sin(phi)*f
                    loop.append((x0+u*cos(angle)-v*sin(angle),y0+v*cos(angle)+u*sin(angle),z+.00274+k*.0004))
                r.face(loop,'patch' if not k else 'serviceoil')
        for (xx,yy),(dx,dy,angle) in zip(B.PARKED[:3],PARKING):
            a,b=xx+dx-x,yy+dy-y
            for sign in (-1,1):
                # Tail-in manoeuvring and oily smears under each radial.
                u=radians(angle)
                t=a+cos(u)*3.44-sign*sin(u)*HUB_Y
                s=b+sin(u)*3.44+sign*cos(u)*HUB_Y
                pts=bezier((t,s),(t+9*cos(u),s+9*sin(u)),(t+23,s+20),(t+31,s+24),18)
                r.strip(pts,.64,z+.0021,'sweep')
                spill(t-.63*cos(u),s-.63*sin(u),rng.uniform(2.91,4.37),rng.uniform(1.1,2.2),u)
                spill(t+1.82*cos(u),s+2.11*sin(u),.47,.67,u)
        for xx,yy in ((-393,1998),(-385,2082),(-258,2188),(-313,2294)):
            spill(xx-x,yy-y,3.26,1.78,.91)
    r.finish('Stands.%02d'%i,(x,y,0))


def undisturbed(t,s):
    if not (B.INLAND+1.3<t<B.APRON_EDGE-1.17):return False
    if abs(t-B.TAXI_T) < B.TAXI_W*.5+5.2:return False
    if t>B.TAXI_T:
        for a,b in B.LINKS:
            mid=b+(a-b)*(t-B.TAXI_T)/(-B.EDGE-B.TAXI_T)
            if abs(s-mid)<B.LINK_W*.861+6:return False
    if any(abs(t-a)<.5*w+1 and abs(s-b)<.5*d+1 for a,b,w,d in B.PADS):return False
    if any(abs(t-a)<.5*w+4 and abs(s-b)<.5*d+2 for a,b,w,d,h in B.SHEDS):return False
    return True


def tussock(r,t,s,z,h,rng):
    # Asymmetric, dry: taller branches run toward falling station numbers.
    palette=rng.choice((('grass','grasslight','oat'),('oat','stem','grass'),('sage','stem','oat')))
    for i in range(TUFT_CLUMPS):
        a=rng.random()*pi*2
        width=rng.uniform(.34,.81)*h
        u=t+cos(a)*width
        v=s+sin(a)*width
        height=h*rng.uniform(.48,1.23)
        dx=height*rng.uniform(-.51,.36)
        dy=height*rng.uniform(-1.08,-.27)
        foot=((u-width*.414,v+width*.19,z-.026),(u+width*.47,v-width*.09,z-.035))
        top=((u+dx-width*.26,v+dy-width*.52,z+height*.74),
             (u+dx+width*.35,v+dy-width*.02,z+height),
             (u+dx+width*.49,v+dy+width*.47,z+height*.61))
        r.part([*foot,*top],[(0,1,3),(1,4,3),(0,3,2),(2,3,4)],
               [palette[1],palette[2],palette[0],rng.choice(palette)])
        r.face([(u,v,z),(u+dx,v+dy*1.76,z+height*1.16),
                (u+dx+width*.25,v+dy*.52,z+height*.72)],rng.choice(palette))


def infield():
    r=Parts()
    for i,(x,y,length,width,h) in enumerate(SHELVES):
        rng=random.Random(SEED*2+i)
        def shelf(f):
            t=x+.14*width*sin(f*10+i*.92)+.069*width*sin(f*23+2*i)
            s=y+f*length
            w=max(.01,1-f*f)*width
            crest=h*(1-f*f)*(.72+.119*sin(9*f-i)+.153*cos(21*f+i))
            if B.release_view(t,s):crest=min(crest,.033)
            return t,s,crest,w
        last=None
        for j in range(SHELF_STEPS+1):
            u=j*2/SHELF_STEPS-1
            t,s,crest,w=shelf(u)
            row=[]
            for off,amt in ((-1,0),(-.54,.37),(0,1),(.53,.57),(1,0)):
                a=t+off*w*rng.uniform(.79,1.12)
                row.append((a,s,field_z(a)+crest*amt*rng.uniform(.7,1.24)-(.043 if amt==0 else .002)))
            if last:
                for k in range(4):
                    mat='drift' if j==SHELF_STEPS else rng.choice(('scoria','stone','scoria','drift'))
                    r.face([last[k],last[k+1],row[k+1],row[k]],mat)
            last=row
        # Small patches on the shoulder of each retrieval track. Most of
        # the paved perimeter stays bare, particularly along the release sightline.
        for j in range(rng.randint(1,3)):
            anchor=rng.uniform(-.76,.74)
            height=rng.uniform(.26,.72)*(.77 if x>=-150 else 1)
            for b in range(rng.randrange(3,10)):
                f=max(-.96,min(.96,anchor+rng.gauss(0,.095)))
                t,s,crest,w=shelf(f)
                t+=rng.gauss(0,.23*w)
                if not undisturbed(t,s):continue
                z=field_z(t)
                high=height*(.89**b)*rng.uniform(.63,1.16)
                if B.release_view(t,s):
                    if b>3:continue
                    high=.05
                tussock(r,t,s,z,high+crest*.34,rng)
    r.v=[(t,s,min(z,.064) if B.release_view(t,s) else z) for t,s,z in r.v]
    r.finish('Trade.wind.broom')


# Civil terminal and tower


def threshold(r,A,coat):
    r.box(A-1.31,0,3.68,.26,14.88,7.36,'porch')
    r.box(A+.97,0,8.16,4.39,18.05,1.67,coat)
    r.box(A+3.164,0,8.11,.21,15.47,1.27,'ivory')
    r.box(A+.9,0,7.41,4.44,15.5,.29,'ash')
    for k in (-1,1):
        r.box(A+1.11,k*8.01,3.673,4.08,2.036,7.35,coat)
        r.box(A+2.822,k*7.669,.413,.697,1.34,.823,'ash')
        r.box(A-.347,k*2.41,3.696,1.02,.302,7.4,'paint')
        r.box(A+.36,k*5.19,3.661,.48,.46,7.33,'butter')
        for j in range(3):
            r.box(A+3.476-j*.34,k*7.46,.122+j*.193,.34,.82,.293,'slab')
    for j in (-1,0,1):
        u=j*4.821
        panes(r,A-1.18,u,5.29,4.481,3.441,4,SEED+42+j)
        r.box(A-1.02,u,1.743,.17,3.322,3.212,'glass')
        for s in (-1,0,1):r.box(A-.912,u+s*1.651,1.709,.137,.091,3.2,'nickel')
        r.box(A-.912,u,1.277,.16,3.41,.096,'nickel')
    for j in range(3):
        r.box(A+1.09-j*.32,0,.014+j*.062,5.06,13.97,.11,'slab')


def hall(i,x,y,w,d,h):
    rng=random.Random(SEED+24*i)
    A,L=w*.5,d*.5-.012
    r=Parts()
    coat=HALL_COATS[i]
    r.box(-1.88,0,h/2,w-3.76,d-.024,h,coat)
    r.box(A-2.66,0,h*.5,2.24,d-.024,h,coat)
    r.box(0,0,h-.147,w+.48,d+.21,.256,'paint')
    r.box(-.31,0,h-.051,w-1.08,d-1.06,.126,'felt')
    r.box(A-1.001,0,h-.41,2.21,d-.027,.801,coat)
    r.box(A-1.03,0,.371,2.01,d-.024,.743,'basecourse')
    for k in (-1,1):
        r.box(A-1.13,k*(L-1.026),h*.5,2.27,2.044,h,coat)
        r.box(A+.071,k*(L-1.99),h*.437,.24,.35,h*.869,'paint')
        downpipe(r,A,k*(L-.73),h,False,119*i)
    if i==0:threshold(r,A,coat)
    # Waiting room, punched upper storeys and the deeper covered arcade.
    n=HALL_BAYS[i]
    pitch=(2*L-4.)/n
    for j in range(n):
        c=(j-(n-1)*.5)*pitch
        if i==0 and abs(c)<9.09:continue
        deep=(i in (0,2,4))
        if deep:
            r.box(A-.274,c-pitch/2,h*.432,.72,.331,h*.861,coat)
            r.box(A-.809,c,h*.465,2.181,pitch+.007,.492,'whitewash')
            panes(r,A-1.54,c,h*.658,pitch-.212,h*.271,4,SEED+i+j)
            panes(r,A-1.54,c,h*.269,pitch-.547,h*.316,3,SEED+78*j)
            if i==2 and j in (0,1,8,9,10):
                r.box(A-.51,c,h*.55,1.234,pitch,.81,'butter')
        else:
            w0=pitch*.72
            r.box(A-.82,c,h/2,1.58,pitch,h-.238,coat)
            if j%4==0:
                r.box(A+.019,c,1.806,.11,w0,3.47,'old_sheet')
                for k in (-1,1):r.box(A+.104,c+k*w0*.45,1.83,.081,.14,3.46,'iron')
                r.box(A+.53,c,3.71,1.24,w0+.74,.147,'ash')
            else:panes(r,A-.022,c,1.958,w0,1.699,3,j*11+i)
            if i!=3:panes(r,A-.022,c,h-.161*h-.432,pitch-.816,h*.176,3,j*7+i)
        if (i,j) in WINDOW_REPAIRS:
            # Smoked replacements in otherwise weather-opaque groups.
            u=A-1.38 if deep else A+.112
            r.box(u,c,h*.648 if deep else h*.82-.26,.086,pitch*.459,h*.181,'glass')
    if i in (0,2,4):
        r.box(A-.514,0,h*.449,2.62,d-.23,.153,'paint')
        r.box(A+.794,0,h*.455,.103,d-.23,.194,'ivory')
        for v in (-1,1):r.box(A+.242,v*(L-2.36),h*.48,.804,.311,h*.912,coat)
    if i in (1,3,5):
        # The older service rooms have exposed utility feeds.
        r.rod((A+.282,-L+.51,3.77),(A+.282,L-.51,3.77),.07,'zinc',6)
        r.box(A+.196,L-3.41,.937,.641,.852,1.879,'ash')
    if i in (0,4,5):
        f=rng.uniform(-.43,.47)*A
        s=rng.uniform(-.56,.61)*L
        r.box(f,s,h+.494,3.31,7.26,1.102,'paint')
        r.box(f,s,h+1.072,3.54,7.64,.076,'ash')
        for z in (h+.431,h+.62,h+.81):r.box(f+1.71,s,z,.17,6.41,.084,'old_sheet')
    if i in (1,4,5):
        for j in range(4):
            panes(r,(j-1.5)*.415*A,-L,h*.627,A*.272,h*.213,3,321*j,side=True)
    r.finish('Hall.%02d'%i,(x,y,B.INLAND_Z))


def watch():
    x,y,w,d,h=B.TOWER
    X,Y,W,D,H=B.CAB
    r=Parts()
    r.box(0,0,h/2,w,d,h,'whitewash')
    r.box(0,0,h-.168,w+.32,d+.31,.311,'stucco')
    # Four narrow slots above two as seen from the apron. The lowest band
    # is partly masked by the terminal roof, as in the June photograph.
    for z,n,dz in ((9.48,4,1.45),(13.08,2,2.383),(17.39,4,2.47)):
        for k in range(n):
            u=(k-(n-1)*.5)*1.299
            panes(r,w/2,u,z,.83,dz,1,64*k+int(z))
        for k in (-1,1):
            panes(r,k*.729,-d/2,z,.793,dz,1,int(z)+k,side=True)
            r.box(-w*.5,k*.773,z,.129,1.045,dz,'dustglass')
            r.box(k*.694,d/2,z,.875,.11,dz,'glass')
    r.rod((-w/2-.136,-d/2+.319,.62),(-w/2-.136,-d/2+.319,h),.119,'ash')
    r.finish('Tower.shaft',(x,y,B.INLAND_Z))
    r=Parts()
    def chamfer(u,v,t,z):
        return [(u-t,-v,z),(u,-v+t,z),(u,v-t,z),(u-t,v,z),
                (-u+t,v,z),(-u,v-t,z),(-u,-v+t,z),(-u+t,-v,z)]
    a=chamfer(w/2+.15,d/2+.15,.976,0)
    b=chamfer(W/2,D/2,1.341,H-.159)
    r.rings([a,b],['glass','glass','shaded','glass','dustglass','glass','glass','glass','iron','nickel'])
    for j in range(8):
        p,q=Vector(a[j]),Vector(a[(j+1)%8])
        m,n=Vector(b[j]),Vector(b[(j+1)%8])
        count=(1,7,1,6)[j%4]
        for i in range(count):
            r.rod(p.lerp(q,i/count),m.lerp(n,i/count),.075,'nickel',6)
        r.rod(p.lerp(m,.123),q.lerp(n,.123),.082,'zinc',6)
        r.rod(p.lerp(m,.854),q.lerp(n,.854),.065,'iron',6)
    r.rings([chamfer(W/2+.356,D/2+.324,1.38,z) for z in (H-.23,H+.15)],'stucco')
    r.rings([chamfer(W/2+.209,D/2+.211,1.35,H+.127),chamfer(1.12,1.21,.18,H+.59)],'paint')
    r.rod((0,0,H+.331),(0,0,H+.907),.683,'ash',10)
    r.rod((0,0,H+.835),(0,0,27.96-h),.102,'nickel',8,.037)
    for j in (-1,1):
        r.rod((0,0,27.16-h),(0,j*2.206,H+.497),.018,'iron',5)
    r.finish('Tower.flared.cab',(X,Y,h+B.INLAND_Z))


def terminal():
    for i,p in enumerate(B.TERMINAL):hall(i,*p)
    watch()


# Workshop bays and common windows


def panes(r,x,y,z,length,height,n,seed,mild=False,side=False):
    """A multi-light window that faces the runway, or -s on an end wall."""
    rng=random.Random(seed)
    def slab(a,b,c,w,d,h,mat):
        if side:r.box(x+b,y-a,z+c,d,w,h,mat)
        else:r.box(x+a,y+b,z+c,w,d,h,mat)
    p=length/n
    t=.085 if p>1 else .054
    slab(.022,0,0,.065,length+.14,height+.13,'ash' if mild else 'seal')
    colours=('frosted','primed','reflection','frosted') if mild else ('glass','dustglass','shaded','dustglass')
    fav=rng.choice(colours)
    for j in range(n):
        a=(j-(n-1)*.5)*p
        key=fav if rng.random()<.53 else rng.choice(colours)
        slab(.068,a,.005,.056,p-t,height-.075,key)
        if rng.random()<.16:
            slab(.108,a,height*.32,.03,p-t,height*.26,'paint' if mild else 'greenblind')
    slab(.097,0,-height/2-.055,.26,length+.31,.103,'lime')
    if height>1.05:slab(.111,0,height*.164,.118,length+.07,.068,'ash')
    slab(.08,0,height*.5+.05,.28,length+.34,.084,'paint')


# Re-sheeting was done a bay at a time. The warmer panels are steel with old
# oxide primer showing through, the blue-green ones are the later replacements.
# Keep the upper walls behind the trucks in the same narrow range of values.
RECLAD = {
    (0,0): ('zincwash','zincwash','warmfoil','ash','primed'),
    (0,1): ('warmfoil','ash','drysteel','drysteel'),
    (0,2): ('canvas','canvas','paint','primed','primed','drysteel'),
    (2,0): ('warmfoil','warmfoil','straw','scoured','scoured','primed'),
    (2,1): ('zincwash','zincwash','silt','seafoam','seafoam'),
    (3,0): ('pearl','pearl','scoured','primed','primed','drysteel','drysteel',
            'whitewash','whitewash','pearl'),
    (4,0): ('silt','drysteel','warmfoil','warmfoil'),
    (4,1): ('primed','primed','scoured','seafoam'),
}


def shed_coats():
    for key, colour, metal in (
        ('zincwash','#9DA5A1',.18), ('silt','#ADA18B',.16),
        ('seafoam','#A7B5AE',.14), ('drysteel','#B8B6AA',.19),
        ('pearl','#CED0C4',.08), ('straw','#CDB393',.13),
        ('scoured','#B39D89',.17), ('mineral','#C0B598',0.),
        ('peeling','#90705B',.17), ('oldlime','#C9C7B7',0.)):
        mat=material(key,colour,.72 if not metal else .62,metal)
        # Wind-borne dust sticks to the paint below the leaking header.
        # Heavy, warmer splash-up where the bottom rail meets the slab.
        weather(mat,(.312,.197,.129) if not metal else (.28,.327,.105),
                .35 if not metal else .494,wall=True)
    material('maststeel','#4D5150',.73,.34)
    material('dope','#D4D3C9',.45,.27)
    material('oxidised','#858882',.58,.45)
    weather(material('serviceoil','#726758',.72),(.448,.194,.152),.52)
    material('rails','#625349',.65,.36)
    weather(material('rustred','#94544A',.56,.16),(.73,1.2,1.4),.353)
    weather(material('yellowoxide','#C09B67',.61,.17),(.47,1.05,.84),.286)


def roof_service(r,i,A,L,e,h):
    """Ridge vents, patched caps and exhaust cowls. Keep the tall ones well
    away from the two-wheel silhouettes across the first workshop."""
    def extractor(x,y,z,height,w=1.35):
        top=z+height
        r.box(x,y,z+height*.5-.36,w,w, height+.72,'old_sheet')
        r.box(x,y,top-.167,w+.11,w+.09,.34,'dustglass')
        r.box(x+.038,y,top+.048,w+.38,w+.43,.118,'zinc')
        for d in (-1,1):r.box(x+w*.5+.07,y+d*w*.441,top-.173,.083,.086,.387,'ash')
    if i==2:
        # The northern workshop has northlights. A continuous ventilating
        # lantern sits over the spine, with a bank of repaired end lights.
        x,y=-2.4,L*.46
        z=h-.34
        dx,dy=33.2,10.58
        r.box(x,y,z+.546,dx,dy,1.714,'mineral')
        r.box(x+dx*.5+.023,y,z+.834,.093,dy-.39,.771,'dustglass')
        r.box(x,y+dy*.5+.02,z+.837,dx-.48,.093,.782,'glass')
        for j in range(7):
            u=y+(j-3)*1.411
            r.box(x+dx*.5+.101,u,z+.84,.105,1.31,.677,
                  ('reflection','frosted','shaded','shaded','ash','reflection','dustglass')[j])
        for j in range(14):
            r.box(x+(j-6.5)*2.453,y+dy*.5+.082,z+.884,.088,.098,.964,'paint')
        r.box(x,y,z+1.422,dx+.7,dy+.75,.166,'old_sheet')
        r.box(x-3.31,y,z+1.522,8.6,dy+.769,.067,'zinc')
        # Paired vents on the other pitch alongside the old short monitor.
        extractor(9,-25.5,h-.79,1.33,1.29)
        extractor(13,-25.5,h-.79,1.04,1.13)
    elif i==3:
        # Group the cowlings over the machines in one half of the wide
        # workshop. The middle cap was salvaged from a smaller extractor.
        # A common curb and toe board on the roof pitch tie the
        # exhausts into the existing duct below the sheet steel.
        r.box(8.28,-8.806,h-.104,2.526,9.32,1.778,'ironwash')
        r.box(8.28,-8.806,h+.791,2.707,9.46,.187,'zinc')
        for j,(x,p,high) in enumerate(((8.3,-11.87,2.62),(8.3,-8.54,2.27),
                                       (8.3,-5.73,2.57),(3.6,-5.73,2.84))):
            base_z=h-.155-abs(p)*(h-e-.13)/L
            z=base_z+high
            r.box(x,p,base_z+.04,2.27,2.23,.729,'old_sheet')
            r.rod((x,p,base_z+.21),(x,p,z-.68),.748,'scoured' if j==1 else 'old_sheet',10)
            r.rod((x,p,z-.79),(x,p,z-.22),.905,'rails',10)
            r.rod((x,p,z-.342),(x,p,z+.1),.943 if j==1 else 1.202,'zinc',10,.487)
        # The north return of the compressor duct clears the parapet.
        y=20.62
        z=h-(h-e)*y/L
        r.box(.31,y,z+.352,22.43,2.18,1.44,'paint')
        r.box(.34,y,z+1.07,22.74,2.352,.162,'new_galv')
        extractor(8.,y,z,2.25,1.67)
        extractor(-6.7,y,z,1.89,1.74)
        for yr in (-22,-19.85,-14.4):
            # Dissimilar capped flues behind the south rake.
            x=-A*.57
            z=h-(h-e)*abs(yr)/L
            f=1.89+(yr+22)*.106
            r.rod((x,yr,z-.48),(x,yr,z+f),.282,'conduit',8)
            r.rod((x,yr,z+f-.31),(x,yr,z+f+.07),.318,'rails',8)
            r.rod((x,yr,z+f),(x,yr,z+f+.16),.51,'zinc',8,.224)
    elif i==4:
        extractor(4.,-16.9,h-.54,1.38,2.11)
        # A low bank of shed lights under a tarred rain hood.
        r.box(-3.,17.,h+.042,14.,7.27,.913,'paint')
        r.box(4.06,17.,h+.26,.135,6.93,.387,'shaded')
        r.box(-2.74,17.,h+.539,14.9,7.88,.137,'felt')
    elif i==1:
        extractor(1.7,-12.1,e+.4,.993,1.25)
    elif i==5:
        extractor(-7.,8.,e+.41,1.23,1.61)


def leaf_repairs(r,i,j,k,x,y,width,height):
    # Cut rusty metal off above the bottom channel. The fix seldom reaches
    # the same height on two leaves. Vary both feedstock and exposure.
    jobs={(0,1,3):(.931,'silt'),(0,0,0):(1.32,'paint'),(0,0,1):(1.48,'drysteel'),
          (2,0,0):(1.77,'silt'),(2,0,1):(1.63,'silt'),(2,0,2):(1.56,'ash'),
          (2,1,3):(1.22,'pearl'),(2,1,4):(1.2,'pearl'),
          (3,0,5):(1.41,'ash'),(3,0,6):(1.38,'silt'),
          (3,0,7):(1.14,'silt'),(4,1,2):(1.66,'paint')}
    job=jobs.get((i,j,k))
    if job:
        b,coat=job
        r.box(x+.119,y,(.4+b)*.5,.036,width-.217,b-.4,coat)
        r.box(x+.151,y,b,.062,width-.184,.061,'zinc')
    # On this single wide bay the high glazing was overpainted in places.
    if i==3 and k in (0,1,2,6,7,8,9):
        r.box(x+.103,y,height*.747,.097,width-.31,.912,'ash')
        for v in (-.241,.241):
            r.box(x+.154,y+width*v,height*.744,.046,width*.44,.753,
                  'paint' if k==7 else ('frosted' if k==0 else 'reflection'))
        r.box(x+.173,y,height*.689,.226,width-.224,.077,'warmfoil')
    if i==0 and j==1:
        # Opaque side lights with one blind drawn. Limit contrast under 001.
        for v in (-.211,0,.211):
            r.box(x+.126,y+v*width,height*.716,.046,width*.191,.651,
                  'primed' if k==2 else 'frosted')
        r.box(x+.139,y,height*.647,.155,width*.718,.055,'canvas')
    if (i,j,k) in ((0,2,4),(3,0,8)):
        # A wicket cut into one leaf. A steel sill protects the wheel
        # channel and the salt blooms across the lower edge of the patch.
        a=y+width*.13
        r.box(x+.14,a,1.46,.108,1.394,2.62,'old_sheet')
        r.box(x+.203,a,1.443,.045,1.203,2.451,'zincwash' if i else 'silt')
        r.box(x+.229,a,2.072,.034,.846,.601,'reflection' if not i else 'dustglass')
        r.box(x+.26,a,2.075,.041,.046,.603,'paint')
        r.box(x+.229,a,.436,.111,1.241,.493,'scoured')
        for h in (.173,.721,2.767):
            r.box(x+.231,a,h,.115,1.416,.064,'ash')
        r.box(x+.265,a-.501,1.233,.097,.224,.064,'seal')
        for h in (.577,1.921,2.477):
            r.box(x+.269,a+.617,h,.096,.119,.219,'iron')
        overspill(r,x+.291,a,.651,1.24,.56,SEED+19+i)


def overspill(r,x,y,top,width,depth,seed,pale=False):
    """Silt from a gutter overflow. Feather the edge with several narrower
    trails and terminate under the eaves or at the apron rather than tiling."""
    rng=random.Random(seed)
    for j in range(17):
        m=rng.uniform(-.89,.89)
        c=y+m*width*.5
        w=width*rng.uniform(.04,.179)
        t=top-rng.uniform(.006,.191)
        z=max(.02,t-depth*(1-abs(m)*.67)*rng.uniform(.38,1.1))
        b=x+.0018*j
        r.face([(b,c-w*.26,z+.223),(b,c+w*.44,z),(b,c+w*.657,t-.146),
                (b,c+w*.34,t),(b,c-w*.42,t-.023)],
               rng.choice(('scoured','silt','mineral','straw') if pale else ('scoured','silt','peeling','mineral')))


def storm_repairs(r,i,A,L,e):
    if i in (2,4):
        # A valley gutter for the paired pitches. Old box downcomer
        # and a mended length of render where they meet.
        y=-L*.08
        if i==4:
            r.box(A+.245,y-1.83,e-.121,.495,4.01,.283,'zinc')
            y-=3.56
        r.box(A+.089,y,e*.49,.245,1.548,e*.98,'mineral')
        overspill(r,A+.213,y,e-.22,2.42,5.4,SEED+i)
        r.box(A+.4,y,e-.31,.69,.787,.63,'ironwash')
        r.box(A+.36,y,e*.473,.224,.281,e*.916,'old_sheet')
        for h in (.47,e*.74,e-.773):
            r.box(A+.261,y,h,.491,.397,.123,'zinc')
        r.rod((A+.371,y,.42),(A+.763,y,.211),.155,'ironwash')
    if i==3:
        # A failed end stop on the canopy leaves a rusty triangle.
        overspill(r,A+.01,-22.42,e-.178,2.21,5.14,SEED+91)
        overspill(r,A+.01,25.03,e-.095,1.78,4.85,SEED+16)
    elif i==0:
        # Expansion joint next to the valley drain. A failed coping
        # streaks the upper wall immediately below its metal channel.
        for y,phase,depth in ((11.36,32,3.06),(-8.81,34,2.61)):
            overspill(r,A+.071,y,e+.036,.69,depth,SEED+phase,pale=True)
            r.box(A+.082,y,e-.095,.185,.941,.206,'ironwash')
            r.box(A+.084,y,e-1.994,.146,.13,3.79,'warmfoil')
        overspill(r,A+.069,39.41,e+.041,1.41,6.3,SEED+38,pale=True)


def metal_roof(r,i,w,d,h,eaves,wall):
    # Two building campaigns. The south pitch of the paired shed starts lower.
    x=w/2
    div=(0,.46,1) if i in (0,2,4) else (0,1)
    for k,(a,b) in enumerate(zip(div,div[1:])):
        y0,y1=d*(a-.5),d*(b-.5)
        ridge=h-.155-(.35 if k==0 and len(div)>2 else 0)
        ym=y0+(y1-y0)*(.52 if i in (0,1,4) else .5)
        e=eaves-.025
        r.rings([[(f,y0,e),(f,y1,e),(f,ym,ridge)] for f in (-x,x)],wall)
        # Seen in profile from CLIMB_POST, the rolled flashing is much thinner
        # than the cast shadow below. Short outboard lips let the wall stay light.
        for side,(ya,yb,za,zb) in enumerate(((y0,ym,e+.02,ridge),(ym,y1,ridge,e+.02))):
            m=(zb-za)/(yb-ya)
            def sheet(x0,x1,s0,s1,th,lift,mat):
                def level(y):return za+m*(y-ya)+lift
                r.rings([[(f,s0,level(s0)),(f,s1,level(s1)),
                          (f,s1,level(s1)+th),(f,s0,level(s0)+th)] for f in (x0,x1)],mat)
            if ya==-d/2:ya0=ya-.46
            else:ya0=ya
            if yb==d/2:yb1=yb+.46
            else:yb1=yb
            lip=.26 if i==1 else (.12 if i==0 else (.33 if i in (2,3) else .66))
            sheet(-x-.41,x+lip,ya0,yb1,.147,0,'roof')
            rim='ironwash' if i==1 or (i==2 and k==0) else ('felt' if i==4 else 'zinc')
            sheet(x+lip-.04,x+lip+.055,ya0,yb1,.212,-.06,rim)
            if i in PATCHED_ROOFS and k==0 and side==0:
                # The replacement flashing wraps the visible rake and caps
                # the sheet patch, its new material catching the high sun.
                sheet(x-.41,x+lip+.077,ym-5.45,ym-1.17,.337,-.109,'drysteel')
            if i in NEW_ROOFS and k==0 and side==1:
                sheet(-x-.2,x+lip-.07,ya+.14,yb-.02,.025,.149,'felt')
            if i in PATCHED_ROOFS and k==0 and side==0:
                sheet(x-7,x-.32,ym-5.22,ym-1.4,.04,.144,'new_galv')
            # Translucent panels repaired at the seams.
            if i in (0,1,2,3) and side==0:
                for j in range(4):
                    f=-x*.76+j*w*.201
                    sheet(f,f+1.14,ym-5,ym-2.13,.024,.15,'primed')
        r.box(0,ym,ridge+.124,w+.94,.39,.059,'zinc')
        if i in (0,2,3) and k==0:
            # The short end of a screened roof monitor.
            pitch=(ridge-e)/(ym-y0)
            z=ridge-2.55*pitch
            xx=-.26*w
            r.box(xx,ym-2,z+.09,w*.29,2,.41,'ash')
            r.box(xx,ym-2,z+.32,w*.3,2.33,.12,'old_sheet')
            r.box(xx,ym-3.015,z+.16,w*.28,.04,.19,'seal')


def flaking_rail(r,x,y,length,z,seed):
    rng=random.Random(seed)
    r.box(x,y,z,.225,length,.251,'ironwash')
    for j in range(round(length*.56)):
        a=rng.uniform(-length*.48,length*.48)
        r.box(x+.12,y+a,z+rng.uniform(-.07,.07),.028,rng.uniform(.19,.92),rng.uniform(.04,.11),rng.choice(('clay','warmfoil','rind')))
    for s in (-1,1):
        r.box(x-.08,y+s*(length*.5-.14),z*.5,.21,.21,z,'clay')
        for h in (.42,1.23,z-.22):r.box(x+.031,y+s*(length*.5-.14),h,.048,.23,.086,'iron')


def sliding_doors(r,i,j,x,y,length,height,n,q):
    # Each leaf travels in one of two channels. Open leaves collect to one side.
    p=length/n
    rust=i in RUSTED_RAILS and j==0
    open_bay=i==OPEN_REPAIR
    rng=random.Random(SEED+99*i+j)
    if i in (0,5):
        keys=('ash','curtain','paint','primed')
    elif q:
        keys=('whitewash','warmfoil','paint','ivory','primed')
    else:keys=('primed','ash','sand','curtain','paint')
    face=rng.choice(keys)
    if i==0:face=('curtain','ash','paint')[j]
    if i==2:face=('primed','paint')[j]
    if i==3:face='whitewash'
    for k in range(n):
        stack=k
        if open_bay:stack=0 if k<n//2 else n-1
        a=y+(stack-(n-1)/2)*p
        if i in PART_OPEN and j==0 and k==2:a+=(.91 if i==0 else .69)*p
        # One stack rolled south at the small workshop. The older doors
        # in the paired building stop short of the replacement infill.
        if i==4 and j==0 and k in (1,2):a-=.83*p
        if i==2 and j==0 and k==4:a+=.84*p
        u=x-.31-.197*(k%2)
        if open_bay:u=x-.22-(k%(n//2))*.22
        if i in PART_OPEN and j==0 and k==2:u=x-.746
        if i==2 and j==0 and k==4:u=x-.746
        mat=face if rng.random()<.69 else rng.choice(keys)
        if (i,j) in RECLAD: mat=RECLAD[i,j][k]
        r.box(u,a,height/2,.158,p-.047,height-.053,mat)
        leaf_repairs(r,i,j,k,u,a,p,height)
        for sign in (-1,1):r.box(u+.091,a+sign*(p/2-.078),height/2,.071,.124,height-.03,'paint' if q else 'ash')
        r.box(u+.068,a,.221,.067,p-.158,.39,'ash' if q else 'basecourse')
        for t in range(1,5):
            r.box(u+.075,a+(t/5-.5)*p,height/2,.054,.051,height-.54,mat)
        if i in (1,2,4,5) and not (i==4 and j==2) and not (i==2 and j==1):
            panes(r,u+.083,a,height*.736,p*.79,min(.64,height*.14),3,SEED+37*k+i,mild=q)
        if i in (0,5):
            r.box(u+.089,a,height*.54,.081,p-.15,.094,'paint' if q else 'ash')
        if k in (0,n//2):
            r.box(u+.115,a-p*.36,1.16,.093,.067,.43,'iron')
            r.box(u+.095,a-p*.29,1.64,.034,.207,.18,'ochre')
    if i==2 and j==0:
        # A canvas screen in the entrance catches daylight behind the gap.
        r.box(x-2.1,y+1.46*p,height*.49,.092,p*1.76,height*.98,'paint')
        for a in (1.07,1.41,1.88):
            r.box(x-1.99,y+a*p,height*.48,.141,.144,height*.95,'iron')
        r.box(x-.54,y+1.26*p,1.08,.62,2.34,2.16,'drysteel')
    if i==4 and j==0:
        r.box(x-9,y+.71*p,height*.5,.23,15.,height,'ash')
        r.box(x-2.36,y+1.57*p,1.03,3.61,5.92,2.06,'seafoam')
    if rust:flaking_rail(r,x+.083,y,length+.59,height+.143,SEED+i)
    else:r.box(x+.07,y,height+.126,.26,length+.37,.225,'ash')
    # Galvanised rain cover over the guide rail.
    r.box(x+.12,y,height+.264,.55,length+.66,.108,'zinc')
    if i in (0,4) and j==0:
        # A narrow weather strip on the southern bay keeps its cast shadow
        # above the far main tyre in the early S4 pan.
        reach=.905 if i==0 else 1.8
        r.box(x+(reach-.13)*.5,y,height+.45,reach+.13,length+1,.136,'old_sheet')
        r.box(x+reach,y,height+.44,.113,length+1.08,.205,'ash')
        for a in (-.46,-.14,.14,.46):
            r.rod((x,y+a*length,height+1.13),(x+reach-.08,y+a*length,height+.46),.047,'iron',6)


def downpipe(r,x,y,h,stained,seed):
    if stained:
        rng=random.Random(seed)
        for j in range(14):
            a=y+rng.uniform(-.75,.75)
            w=rng.uniform(.082,.32)
            z=h*rng.uniform(.32,1)
            b=rng.uniform(.51,1.9)
            r.face([(x+.008+j*.002,a-w*b,.04),(x+.008+j*.002,a+w*b,.04),
                    (x+.008+j*.002,a+w*.25,z),(x+.008+j*.002,a-w*.32,z*.95)],'dribble')
    r.rod((x+.168,y,.3),(x+.168,y,h-.6),.102,'zinc')
    r.rod((x+.168,y,h-.62),(x+.47,y,h-.22),.105,'zinc')
    r.box(x+.41,y,h-.115,.42,.4,.31,'ash')
    r.rod((x+.15,y,.37),(x+.53,y,.125),.109,'iron')
    for z in (.53,h*.43,h-.87):r.box(x+.1,y,z,.39,.27,.083,'iron')


def sidewall(r,i,A,L,h,wall,q):
    # Camera sees south walls obliquely and their narrow ground shadow.
    n=END_LIGHTS[i]
    for s in (-1,1):
        r.box(0,s*(L-.185),h*.5,2*A,.37,h,wall)
        r.box(0,s*L,.296,2*A+.16,.18,.59,'basecourse')
        r.box(0,s*(L+.28),h-.16,2*A+1,.46,.25,'paint')
        for k in range(n*2+1):
            u=(k/n-1)*(A-.27)
            r.box(u,s*(L+.035),h*.49,.29,.28,h*.98,'whitewash' if q else 'lime')
            if k in (1,n*2-1):r.rod((u,s*(L+.266),.145),(u,s*(L+.266),h-.11),.108,'ash')
    for k in range(n):
        a=(k*2+1-n)*A/n
        if (k+i)%4==0:continue
        panes(r,a,-L,h*(.76 if i!=4 else .67),A/n*1.39,.93,4,205*k+i,mild=q,side=True)
    if i in (2,3,4):
        # Supply door and a narrow roof which silhouettes the shaded end.
        u=A*.38
        r.box(u,-L-.2,1.44,2.64,.14,2.91,'paint')
        r.box(u,-L-.68,3.14,3.41,1.49,.135,'zinc')
        r.box(u,-L-.31,.18,2.76,.44,.355,'ash')
        for f in (-1.,1.):r.rod((u+1.45*f,-L,2.5),(u+1.45*f,-L-1.13,3.1),.055,'iron',6)


def repair(r,A,L):
    # Open through the first and second structural bays with small deep shadows.
    # This opening is well left of the release view.
    for j in range(3):
        u=A-3.7-j*8
        r.box(u,0,6,.31,2*L-.65,.3,'iron')
        for k in (-1,1):
            r.box(u,k*16,2.92,.29,.27,5.87,'ironwash')
            r.rod((u,k*16,4.53),(u,k*13,5.99),.098,'ironwash')
    # A narrow personnel door open to the service lane admits a trace of daylight.
    r.box(A-21,-1.59,3.3,.27,15.86,6.62,'ash')
    r.box(A-21,13.12,3.3,.27,9.46,6.62,'ash')
    r.box(A-21,7.365,4.54,.27,2.05,4.14,'ash')
    r.box(A-20.83,7.37,2.44,.14,2.31,.132,'iron')
    r.box(A-20.95,7.86,1.24,.118,.091,2.48,'greenblind')
    for k in (0,1,2,3):
        r.box(A-14,k*2-5,1.28,1.15,1.98,2.57,('ash','greenblind','old_sheet','lime')[k])
    r.box(A-6,10,1.02,1.16,3.63,.36,'iron')
    for k in (-1,1):r.box(A-6,10+k*1.44,.42,1.05,.31,.84,'seal')
    for j in range(3):r.rod((A-4,11.8-j*.59,0),(A-4,11.8-j*.59,1.05),.283,('dullred','ash','iron')[j],10)
    # Sunlight in the mouth of the workshop on stored replacement louvres.
    r.box(A-3.22,11.27,1.39,.53,3.32,2.78,'primed')
    for j in range(7):r.box(A-2.94,11.27,.927+j*.244,.228,3.04,.122,'ash')
    r.box(A-2.06,2.34,.887,2.91,2.61,1.774,'basecourse')
    for j in range(3):r.box(A-.55,1.34+j,1.02,.128,.07,1.41,'rind')
    # A pale, boxed-in mezzanine over the apron opening, and a louvred bay
    # at its outer end. The shop itself is open down to the floor.
    r.box(A+.044,7.14,5.31,.146,17.98,3.48,'ivory')
    r.box(A+.084,7.14,3.48,.158,18.34,.19,'paint')
    for j in range(4):r.box(A-3.44,-L-.075,3.11+.192*j,3.73,.196,.131,'ash')
    # The office roof has a flush stucco parapet. Its shadow is only a
    # hairline below the wheels on the approach to the open bay in S4.
    r.box(A+1.34,-14.35,1.608,2.84,9.8,3.216,'whitewash')
    panes(r,A+2.76,-14.57,1.47,6.74,1.155,5,SEED+12)
    r.box(A+1.343,-14.35,3.232,2.941,9.952,.174,'whitewash')
    r.box(A+1.343,-14.35,3.324,2.433,9.49,.066,'felt')


def tank_yard(r,A,L):
    """Service tanks inside a low bund, pump house on the inland side."""
    x,y=A-25,-L
    r.box(x-3.18,y-5.38,.001,18.16,10.38,.091,'slab')
    r.box(x-8.79,y-5.28,1.705,5.17,10.72,3.41,'whitewash')
    r.box(x-8.773,y-5.36,3.449,5.68,11.1,.164,'zinc')
    r.box(x-6.186,y-5.31,.244,.176,10.66,.44,'ash')
    r.box(x-6.116,y-9.548,1.289,.182,1.47,2.514,'primed')
    r.box(x-6.008,y-9.008,1.086,.079,.078,.43,'iron')
    r.box(x-6.077,y-9.55,2.617,.57,1.81,.093,'zinc')
    for j in range(5):
        r.box(x-6.183,y-6.18,1.96+.132*j,.208,1.681,.073,'ash')
    # Block returns with capped posts sit above the concrete sill.
    r.box(x+4.9,y-4.39,.962,.284,8.23,1.924,'stucco')
    r.box(x+4.9,y-4.39,1.944,.431,8.32,.082,'paint')
    r.box(x-.685,y-8.44,.612,11.08,.217,1.186,'whitewash')
    r.box(x-.686,y-8.44,1.249,11.08,.342,.108,'paint')
    r.box(x-.683,y-.36,.611,11.13,.268,1.19,'whitewash')
    for s in (1.14,4.44,8.29):
        r.box(x+4.94,y-s,.99,.385,.34,1.98,'whitewash')
        r.box(x+4.94,y-s,2.013,.446,.409,.095,'ash')
    for x0,y0,radius in ((x+1,y-3.3,2.09),(x-3,y-3.7,1.64)):
        r.rod((x0,y0,.04),(x0,y0,3.21),radius,'primed',24)
        r.rod((x0,y0,3.205),(x0,y0,3.48),radius,'zinc',24,.33)
        r.rod((x0,y0,3.48),(x0,y0,3.582),.36,'ash',12)
        for zz in (.31,1.68,3.08):
            r.rod((x0,y0,zz),(x0,y0,zz+.071),radius+.065,'ash',24)
        r.rod((x0,y0-radius+.031,2.61),(x0,y-5.82,2.61),.105,'nickel')
        r.rod((x0,y-5.82,.762),(x0,y-5.82,2.67),.103,'ash')
        r.rod((x0,y-5.82,1.41),(x0,y-5.82,1.76),.184,'ironwash')
    r.rod((x-6.34,y-5.82,.75),(x+1.104,y-5.82,.75),.132,'nickel')
    for v in (-8.71,-8.18):
        for u in (2.69,3.34):
            r.rod((x+u,y+v,.042),(x+u,y+v,1.91),.034,'iron',5)
        for j in range(4):
            z=.245+j*.266
            r.rod((x+2.69,y+v,z),(x+3.34,y+v,z),.028,'nickel',5)
    for u in (2.69,3.34):
        r.rod((x+u,y-8.71,1.91),(x+u,y-8.18,1.91),.034,'iron',5)


def service_yards(r,i,L):
    """Pale screen walls around the service yards on the stand boundary.
    A low wall catches direct sun below the shaded south end of each shed.
    Work from the back edge of the concrete, leaving the shed doors clear.
    """
    t=B.SHEDS[i][0]
    edge=B.PADS[1][0]-.5*B.PADS[1][2]-t
    # Stations from the south gable. The gap behind each gate faces the workshop.
    if i==2:
        runs=((-35,-26.4,1.63,2.04),(-26.4,-13.7,1.99,1.89),(-13.7,-8.9,2.11,1.73))
    else:
        runs=((-34.1,-27,2.21,1.97),(-27,-13.4,2.44,2.38),(-13.4,-1,2.03,2.19))
    for j,(a,b,d,h) in enumerate(runs):
        x=edge-d
        y=-L+(a+b)*.5
        l=b-a
        coat=('ivory','whitewash','lime')[j]
        spans=((-l*.5,-1.99),(3.27,l*.5)) if j==1 else ((-l*.5,l*.5),)
        for lo,hi in spans:
            v=y+(hi+lo)*.5
            length=hi-lo
            r.box(x,v,h/2-.017,.21,length,h+.034,coat)
            r.box(x,v,h+.044,.282,length+.045,.093,'primed')
            r.box(x+.103,v,.143,.038,length,.286,'basecourse')
            n=max(1,round(length/3.3))
            for k in range(n+1):
                r.box(x+.103,v+(k/n-.5)*(length-.22),h*.51,.181,.235,h*1.02,'paint')
        if j==1:
            # A galvanised sliding gate with a bottom rail and an old infill leaf.
            r.box(x+.24,y+.64,h*.51,.12,5.58,h*.965,'primed')
            r.box(x+.33,y+2.58,h*.51,.09,1.51,h*.965,'paint')
            for k in range(3):r.box(x+.403,y-2.1+k*2.72,h*.51,.095,.086,h*.96,'ash')
            r.box(x+.312,y+.64,.22,.084,5.58,.153,'ash')
        if j!=1:
            # On the southern approach the corner splays back for towing.
            v=y+(l-.21)*(.5 if j else -.5)
            a=v if j else v-5.65
            for z,thick,w,mat in ((0,h,.192,coat),(h,.089,.255,'primed')):
                r.rings([[(u,b-w/2,z),(u,b+w/2,z),(u,b+w/2,z+thick),(u,b-w/2,z+thick)]
                         for u,b in ((x-5.1,a),(x,v))],mat)
    # Only the upper lip of the tank and its shutoff valve clear the wall.
    ox,oy=edge-5.38,-L+runs[1][0]+2.59
    r.rod((ox,oy,-.027),(ox,oy,2.58),1.51,'paint',16)
    r.rod((ox,oy,2.55),(ox,oy,2.84),1.53,'zinc',16,.43)
    r.rod((ox,oy,2.83),(ox,oy,3.07),.22,'iron',8)
    r.rod((ox,oy,2.31),(ox,oy,2.412),1.55,'ash',16)


def exterior_plant(r,i,A,L,e,q):
    """Structures added while the shops were in use, laid out from the end walls."""
    if i==2:
        # Enclosed lean-to at the south corner, for stores / dispatch. Softens
        # the dark end return under the wheel gap as seen in the last S3 frames.
        r.box(A-6.23,-L-4.18,2.41,13.33,8.5,4.82,'whitewash')
        r.box(A-6.34,-L-4.29,4.87,14.06,8.68,.18,'old_sheet')
        r.box(A-6.1,-L-4.22,.3,13.18,8.47,.6,'ash')
        panes(r,A+.435,-L-4.25,2.72,5.78,1.36,5,SEED+451,True)
        panes(r,A-6.51,-L-8.45,2.72,4.16,1.39,4,SEED+452,True,True)
        # Wrapped conduit with a tee to the buried service.
        for zz in (1.23,1.59):
            r.rod((A-12.95,-L-8.67,zz),(A-.38,-L-8.67,zz),.093,'zinc')
            r.rod((A-12.95,-L-8.67,zz),(A-12.95,-L-.02,zz),.093,'zinc')
        r.box(A-.71,-L-8.66,1.56,1.41,.49,2.96,'paint')
        r.box(A-16,-L-2.26,1.24,3.47,3.53,2.48,'paint')
        for j in range(7):
            r.box(A-16,-L-4.04,1.34+j*.134,3.13,.117,.081,'zinc')
        tank_yard(r,A,L)
        # Louvered sun shade over the dispatch end of the small door.
        # Four trusses support five rolled steel slats including one replacement.
        for j in range(5):
            x=A+.24+j*.342
            r.box(x,16.36,5.722-j*.029,.174,16.19,.058,
                  'paint' if j!=3 else 'zinc')
        r.box(A+1.743,16.36,5.504,.09,16.31,.172,'silt')
        for y in (8.36,13.66,18.99,24.38):
            r.rod((A,y,7.48),(A+1.732,y,5.48),.044,'conduit',6)
            r.rod((A,y,5.64),(A+1.749,y,5.493),.061,'ash',6)
        # A short band of faded boarding on only the smaller door.
        r.box(A-.064,12.87,7.32,.212,25.22,.235,'warmfoil')
        for j in (0,1,2):
            panes(r,A,6.57+j*5.25,6.38,4.83,.73,3,SEED+j,True)
    if i==3:
        # A post-war compressor closet joins the south wall. Its bright return
        # keeps a dark strip of shadow out of the slit below the main wheels.
        r.box(A-3.21,-L-2.73,2.786,8.66,5.62,5.572,'whitewash')
        r.box(A-3.2,-L-2.83,5.61,9.16,5.84,.177,'zinc')
        r.box(A+1.132,-L-2.88,.334,.092,5.41,.674,'ash')
        r.box(A+1.143,-L-2.95,1.809,.091,2.87,3.368,'paint')
        r.box(A+1.203,-L-2.95,1.791,.083,.093,3.27,'ash')
        for j in range(5):r.box(A+1.171,-L-2.95,3.916+.145*j,.185,3.25,.073,'primed')
        r.rod((A+1.21,-L-5.23,.215),(A+1.21,-L-5.23,5.44),.095,'ash')
        # Awning drops to the right of the main hangar. Wash-down station below.
        r.box(A+1.49,L-4.08,3.57,3.32,7.8,.162,'primed')
        r.box(A+3.11,L-4.06,3.54,.135,7.93,.27,'ash')
        for j in (-.93,-7.24):
            r.rod((A+2.95,L+j,0),(A+2.95,L+j,3.47),.098,'ash')
            r.rod((A+2.95,L+j,2.7),(A+2.23,L+j,3.47),.047,'zinc',6)
        r.box(A+.75,L-4.17,.93,.92,2.35,1.86,'greenblind')
        r.box(A+.84,L-4.17,1.9,1.12,2.58,.095,'nickel')
        # Two quiet translucent panels break up the wall beneath the clerestory.
        panes(r,A,-L+5.72,5.6,5.07,1.33,4,SEED+65,True)
        r.box(A+.013,-L+5.72,3.89,.203,7.26,.16,'whitewash')
    if i==5:
        # Only the last part of the pan sees this south return. The slim
        # stores office and its header tank break up the deep shaded wall.
        r.box(4.23,-L-3.41,.004,17.51,6.97,.084,'slab')
        r.box(6.912,-L-2.66,1.49,10.52,5.341,2.98,'whitewash')
        r.box(6.914,-L-2.79,3.088,11.13,5.87,.218,'new_galv')
        r.box(6.91,-L-5.36,.306,10.64,.16,.612,'basecourse')
        panes(r,4.777,-L-5.35,1.788,4.68,1.07,4,735,side=True)
        panes(r,12.18,-L-2.42,1.87,3.33,.99,3,91)
        r.box(9.031,-L-5.39,1.152,.964,.14,2.304,'greenblind')
        r.box(9.034,-L-5.72,2.459,1.922,.93,.143,'paint')
        r.rod((-1.79,-L-3.832,.005),(-1.79,-L-3.832,3.747),1.687,'ash',16)
        r.rod((-1.79,-L-3.832,3.74),(-1.79,-L-3.832,4.11),1.747,'zinc',16,.614)
        for z in (.282,2.467,3.721):
            r.rod((-1.79,-L-3.832,z),(-1.79,-L-3.832,z+.097),1.74,'seal',16)
        r.rod((-.141,-L-3.832,1.15),(1.965,-L-3.832,1.15),.127,'conduit',7)
    if i in (0,1,4):
        # A low extension enclosing the side doors. Shadow inside the last bay.
        l,h,a=((11,3.46,8.81) if i==0 else ((5.76,2.89,2.92) if i==1 else (8.86,4.36,7.6)))
        r.box(A-a,-L-l*.5+.036,h*.5,2*a-1.57,l,h,'paint' if i==4 else 'sand')
        if i==1:
            r.box(A-a,-L-l*.5,h+.041,2*a-1.42,l+.15,.142,'sand')
        else:
            r.box(A-a,-L-l*.5,h+.097,2*a-.64,l+.74,.214,'roof')
            r.box(A-.572,-L-l*.5,h+.065,.157,l+.77,.29,'ash')
        r.box(A-.722,-L-l*.5,.283,.179,l,.57,'basecourse')
        panes(r,A-.78,-L-l*.59,h*(.49 if i==1 else .59),l*.527,h*.36,4,SEED+72+i,mild=q)
        if i!=1:
            panes(r,A-a,-L-l+.031,h*.59,a*1.24,h*.34,7,SEED+i,mild=q,side=True)
        r.box(A-.643,-L-l*.16,1.17,.19,1.27,2.34,'ash' if q else 'greenblind')
        r.box(A-.536,-L-l*.16,2.42,.61,1.69,.106,'primed')
        r.box(A-.36,-L-l*.16,.13,.97,1.87,.26,'basecourse')
    if i in (0,1,3):
        # Narrow roof vents on the west pitch. Three different installation dates.
        for j in range((2,1,0,3)[i]):
            a=-A*.65+j*2.11
            b=-L*.7
            r.rod((a,b,e-.2),(a,b,e+1.34),.31,'ash',10)
            r.rod((a,b,e+1.21),(a,b,e+1.44),.311,'seal',10)
            r.rod((a,b,e+1.44),(a,b,e+1.55),.47,'zinc',10,.25)
    if i==0:
        # Small masonry block changes the length of the dark shadow on the left.
        r.box(A+1.1,-34.66,1.64,2.36,10.31,3.28,'whitewash')
        panes(r,A+2.281,-34.53,1.95,6.9,1.08,7,SEED+81)
        r.box(A+1.36,-34.65,3.31,2.99,11.1,.185,'paint')
        # An internal safety screen catches spill through the partly open door.
        aperture=DOORS[i][0][2]-.01
        r.box(A-2.68,-19,.5*aperture,.19,7.95,aperture,'curtain')
        # The boxes of spare cladding catch the sun in the bottom of
        # the doorway at the end of S3. Keep the dark reveal up high.
        # The larger stillage spans the opening under the far wheel.
        # A second, lower one remains visible obliquely from the south.
        for x,y,dy,dh,coat in ((A-1.22,-19.18,4.45,3.39,'silt'),
                              (A-1.37,-22.47,1.89,2.04,'ash'),
                              (A-1.41,-16.07,1.62,2.23,'silt')):
            r.box(x,y,dh*.5,.77,dy,dh,coat)
            r.box(x+.33,y,dh,.309,dy+.05,.098,'paint')
    # Surface services outside the work areas. Omit clutter behind the main gear.
    if i in (0,1,4,5):
        a=A+.192
        s=L-2.52
        r.box(a,s,1.3,.53,.59,1.08,'paint')
        r.rod((a+.23,s,.29),(a+.23,s,1.31),.066,'conduit',6)
        r.rod((a,s,1.83),(a,s,e-.62),.066,'iron',6)
        for j in range(3):
            r.box(a+.21,s,1.52-.09*j,.161,.47,.04,'ash')
        if i in (1,4):
            for j in range(2):
                r.rod((A+1.12+j*.83,s,.02),(A+1.12+j*.83,s,.88),.284,'old_sheet' if j else 'ochre',10)
                r.rod((A+1.12+j*.83,s,.82),(A+1.12+j*.83,s,.9),.303,'iron',10)


def shop_front(r,i,A,e):
    # Separate courses of chalk render. Light cement between the downpipes.
    for k,(a,b,coat) in enumerate(FASCIA_BAYS[i]):
        z0=5.75 if not i else 4.06
        z1=e-.24
        r.box(A+.005,(a+b)*.5,(z0+z1)*.5,.054,b-a-.027,z1-z0,coat)
        if not i and k in (0,1,5):
            r.box(A+.017,(a+b)*.5,z0-.065,.083,b-a,.147,'paint')
        if k and k%2:
            r.box(A+.044,a,(z0+z1)*.5,.11,.216,z1-z0+.18,'lime')
    if not i:
        # Daylight high in the end bays only. Mid span stays clear of the wheel.
        for c,width in ((-32.57,10.22),(-21.53,8.87)):
            n=round(width/1.5)
            # Flush diffusers avoid a long cast shadow on the nose gear.
            for k in range(n):
                r.box(A+.036,c+width*((k+.5)/n-.5),e-1.17,.023,width/n-.14,.73,
                      'primed' if k in (1,4) else 'frosted')
        # Raised ventilating monitor. Split cowl and softer galvanised brow.
        x,y=-A*.45,-22.41
        r.box(x,y,10.45,6.3,10.03,1.47,'warmfoil')
        r.box(x+3.17,y,10.954,.12,9.72,.398,'dustglass')
        for k in range(7):r.box(x+3.248,y-4.74+k*1.58,10.96,.099,.129,.419,'primed')
        r.box(x,y,11.231,6.66,10.48,.172,'new_galv')
        # Small replacement sheets on one lower leaf, an old cream kick strip.
        for k in range(6):
            u=A-.31-.197*(k%2)+.112
            c=16.75+k*3.5
            if 1<=k<=3:
                r.box(u,c,1.09,.036,3.22,1.15,'basecourse' if k==1 else 'warmfoil')
            r.box(u+.016,c,.582,.046,3.31,.143,'ironwash')
    else:
        # A row of translucent blocks set flush with the sun-bleached render.
        for j in range(6):
            r.box(A+.033,-18.42+1.24*j,e-.82,.015,1.14,.537,'primed' if j==1 else 'frosted')
        for y in (-19.3,-9.16):
            r.box(A+.121,y,4.77,.155,.315,4.76,'lime')
        # Exposed part of the roller at the head of the open doorway, just
        # clearing the jib. Its battered pelmet catches the overhead sun.
        r.box(A+.221,7.14,3.19,.48,12.36,.672,'ivory')
        for z in (2.88,3.445):
            r.box(A+.452,7.14,z,.054,12.32,.041,'primed')
        # Folding screens left just inside. The last slat turns into the light.
        for j in range(3):
            r.box(A-.77-.23*j,3.3+j*1.4,1.076,.189,1.31,2.15,
                  ('primed','paint','sand')[j])
        r.box(A-.49,2.59,1.245,.114,.101,2.484,'zinc')
        r.box(A-.52,2.59,2.457,.122,1.55,.11,'ash')
        # A low towable compressor left out near the office after maintenance.
        x,y=A+5.84,-12.3
        r.box(x,y,.58,1.54,3.37,.234,'seal')
        r.box(x,y,.977,1.485,2.94,.646,'dullred')
        r.box(x,y,1.316,1.47,3.016,.068,'ironwash')
        r.box(x,y-.22,1.422,1.26,2.1,.183,'dullred')
        r.box(x+.743,y+.659,1,.02,.94,.38,'iron')
        for k in range(4):
            r.box(x+.772,y+.657,.872+.093*k,.051,.971,.034,'ash')
        for k in (-1,1):
            for j in (-1,1):
                u,v=x+.742*k,y+1.124*j
                r.rod((u-.133,v,.357),(u+.133,v,.357),.37,'tyre',16)
                r.rod((u-.151,v,.357),(u+.151,v,.357),.184,'ash',12)
            r.rod((x+.52*k,y+1.59,.577),(x,y+3.44,.33),.075,'iron',6)
        r.rod((x,y+3.389,.34),(x,y+3.6,.34),.129,'zinc',6)


def hangar(i,x,y,w,d,h):
    r=Parts()
    q=B.release_view(x,y)
    A,L=w/2,d/2
    wall=SHELLS[i]
    e=h-ROOF_RISE[i]
    if i==OPEN_REPAIR:
        r.box(-A+.204,(-L+.37+4.22)/2,e/2,.408,L-.37+4.22,e,wall)
        r.box(-A+.204,(L-.37+8.66)/2,e/2,.408,L-.37-8.66,e,wall)
        r.box(-A+.204,6.44,(e+3)/2,.408,4.44,e-3,wall)
    else:
        r.box(-A+.204,0,e/2,.408,d-.742,e,wall)
    r.box(0,0,-.025,w+.2,d+.2,.085,'slab')
    sidewall(r,i,A,L,e,wall,q)
    metal_roof(r,i,w,d,h,e,wall)
    roof_service(r,i,A,L,e,h)
    last=-L+.37
    def reveal(a,b):
        mid=(a+b)/2
        r.box(A-.43,mid,e/2,.86,b-a,e,wall)
        r.box(A-.05,mid,.246,.158,b-a,.492,'basecourse')
        if b-a>4 and i not in (1,7):
            light=1.18 if not q else .86
            panes(r,A,mid,2.27,min(7,(b-a)*.57),light,round((b-a)*.49),SEED+i+int(b),mild=q)
        if b-a>7 and i!=0:
            k=a+.92
            r.box(A+.036,k,1.24,.09,1.08,2.48,'paint' if q else 'greenblind')
            r.box(A+.11,k,2.53,.4,1.36,.11,'ash')
    for j,(c,width,height,n) in enumerate(DOORS[i]):
        left=c-width/2
        reveal(last,left)
        r.box(A-.43,c,(height+e)*.5,.86,width,e-height,wall)
        sliding_doors(r,i,j,A,c,width,height,n,q)
        last=c+width/2
    reveal(last,L-.37)
    # Different scales above and below the lintel. Avoid strip windows behind
    # the nose wheel. On the big pale upper wall only plaster, relief and sun.
    if i==0:
        for y0,y1,z in ((-L,-4.12,4.81),(-4.12,L,5.12)):
            for k in range(1,7):
                a=y0+(y1-y0)*k/7
                r.box(A+.036,a,(z+e)*.5,.084,.14,e-z-.63,'ivory')
        # Vent the ends, so no dark louvre shadow runs behind the nose tyre.
        for side in (-1,1):
            for a in range(6):
                r.box(side*(A-.27)*.625,side*(L+.053),6.4+a*.175,4.46,.166,.102,'ash')
        r.box(A+.9,-34.52,3.51,1.96,11,.135,'paint')
    if i in (3,4,6):
        for j in range(5):
            s=(j-2)*d/6.
            if (j==1 and i==4) or (i==3 and j in (0,2,3)):continue
            panes(r,A,s,e-.745,d*.141,.566,5,SEED+j+10*i,mild=q)
    if i==OPEN_REPAIR:repair(r,A,L)
    if i in (0,1):shop_front(r,i,A,e)
    # Rain heads, salt streaks, switch cabinets beside one external man-door.
    for j,s in enumerate((-L+.71,L-.77)):
        downpipe(r,A,s,e,i in STAINED_PIPES and j==(i%2),SEED+i)
    r.box(A+.171,L-1.83,1.038,.45,.77,1.125,'iron' if not q else 'ash')
    r.rod((A+.112,L-1.86,1.48),(A+.112,L-1.86,e-.31),.069,'conduit',6)
    r.box(A+.12,L-1.93,3.44,.52,.86,.19,'nickel')
    if i in (1,4,6):
        # A thin whip less than a metre over the coping.
        r.rod((A+.131,-L+1.01,2.87),(A+.131,-L+1.01,h+.87),.047,'conduit',6,.025)
    exterior_plant(r,i,A,L,e,q)
    storm_repairs(r,i,A,L,e)
    if i in (2,4):service_yards(r,i,L)
    r.finish('Shed.%02d'%i,(x,y,-.033))


def lighting_poles():
    """Unlit, wide double yokes, maintenance steps facing away from aircraft."""
    rng=random.Random(SEED+176)
    previous=None
    for i,(x,y,h) in enumerate(B.MASTS):
        if previous and previous[0]==h:
            ob=previous[1].copy()
            bpy.data.collections["APRON"].objects.link(ob)
            ob.name=PREFIX+'Day.flood.%02d'%i
            ob.location=(x,y,B.PAD_Z)
            ob.rotation_euler.z=radians(rng.uniform(-9,11))
            continue
        r=Parts()
        r.box(0,0,.224,1.19,1.19,.496,'basecourse')
        r.rod((0,0,.414),(0,0,.71),.446,'iron',12)
        # Dark steel and the service ladder must register together through
        # a 70 pixel pan. The cage runs up the unlit north face of the tube.
        r.rod((0,0,.676),(0,0,h-1.067),.291,'maststeel',12,.202)
        z1=h-1.6
        z0=1.87
        for u in (-.237,.237):
            r.box(u,.519,(z0+z1)*.5,.063,.092,z1-z0,'maststeel')
        for k in range(46):
            r.box(0,.518,z0+.214+.299*k,.467,.04,.036,'rails')
        for k in range(8):
            r.box(0,.339,z0+k*1.926,.52,.413,.072,'maststeel')
        hoop=[(-.239,.52),(-.352,.776),(-.319,1.025),(-.182,1.214),
              (.03,1.257),(.263,1.153),(.361,.84),(.242,.52)]
        for k in range(8):
            z=3.433+k*1.724
            for a,b in zip(hoop,hoop[1:]):
                # Thin folded steel bands on the fall guard.
                r.face([(*a,z),(*b,z),(*b,z+.071),(*a,z+.071)],'rails')
        for k in (1,3,5,6):
            r.box(*hoop[k],(3.417+z1)*.5,.029,.049,z1-3.417,'maststeel')
        # Separate conduit to the panel under the maintenance platform.
        r.rod((0,-.281,1.27),(0,-.243,z1),.048,'rails',6)
        r.box(0,0,1.415,.586,.62,1.066,'zinc')
        r.box(.321,0,1.418,.061,.417,.666,'ash')
        for j in range(6):
            z=2.3+j*2.47
            r.rod((0,0,z),(0,0,z+.116),.325-.016*j,'iron',10)
        for k in (-1,1):
            r.rod((0,0,h-2.14),(0,k*1.138,h-1.595),.065,'iron',7)
        r.box(0,0,h-1.593,1.026,2.73,.168,'iron')
        for z in (h-1.21,h-.452):r.box(-.207,0,z,.201,2.542,.136,'zinc')
        for y0 in (-1.221,0,1.221):r.box(-.206,y0,h-.895,.145,.161,1.48,'zinc')
        for j in (-1,0,1):
            u=j*.839
            for k in range(2):
                z=h-.397-.747*k
                # Pitched reflector casings and milky safety glasses. No emission.
                r.rings([[ (a,u+t*b,z+c+w*t2) for t,t2 in ((-1,-1),(1,-1),(1,1),(-1,1)) ]
                         for a,b,c,w in ((-.28,.191,.103,.137),(.191,.341,-.013,.273),
                                        (.39,.369,-.071,.316))],'iron')
                r.box(.405,u,z-.067,.083,.686,.555,'primed')
                r.box(.349,u,z+.246,.358,.757,.056,'ash')
        ob=r.finish('Day.flood.%02d'%i,(x,y,B.PAD_Z),rng.uniform(-9,11))
        previous=h,ob

# Three parked, radial-engined transports. The centreline climbs .171 m per m
# on the ground. Stations run from the tailpost to the blunt end of the nose.
# x, body half breadth, keel, crown. All heights already include the tail-low sit.
HULL = ((-9.83,.083,1.18,1.39),(-9.29,.29,1.04,1.68),(-8.46,.43,.962,1.933),
        (-7.18,.575,.955,2.36),(-6.2,.698,.98,2.65),(-4.93,.85,1.035,3.08),
        (-3.42,1.023,1.16,3.49),(-1.8,1.16,1.29,3.851),(-.57,1.218,1.451,4.079),
        (1.8,1.226,1.82,4.477),(4.2,1.208,2.228,4.879),(5.27,1.161,2.42,5.047),
        (5.92,1.125,2.54,5.125),(6.4,1.081,2.65,5.15),(6.79,1.017,2.741,5.079),
        (7.23,.932,2.843,4.776),(7.64,.835,2.961,4.51),(8.17,.721,3.10,4.469),
        (8.91,.539,3.337,4.36),(9.34,.363,3.536,4.254),(9.57,.172,3.731,4.08),
        (9.635,.046,3.855,3.966))
PROP_HUB = 5.37
HUB_Y = 2.924
WING = ((0,-1.42,3.45,2.031,.75),(1.19,-1.33,3.48,2.052,.72),
        (2.66,-1.23,3.46,2.082,.67),(3.68,-1.2,3.46,2.107,.61),
        (5.71,-1.33,2.94,2.286,.538),(8.85,-1.54,2.06,2.559,.401),
        (12.45,-1.77,1.03,2.87,.311),(13.78,-1.829,.579,2.977,.242),
        (14.169,-1.702,.304,3.01,.206),(14.38,-1.483,.03,3.029,.157),
        (14.47,-1.107,-.423,3.036,.103),(14.49,-.85,-.669,3.04,.04))
STABILIZER = ((0,-9.43,-6.54,2.99,.36),(1.36,-9.46,-6.81,2.99,.32),
              (3.96,-9.522,-7.39,2.99,.23),(4.87,-9.405,-7.61,2.99,.21),
              (5.35,-9.2,-7.9,2.99,.17),(5.51,-8.84,-8.26,2.99,.117),
              (5.53,-8.62,-8.51,2.99,.038))
RUDDER = ((1.256,-9.85,-7.81,.163),(1.623,-10.,-5.963,.192),
          (2.23,-10.04,-4.68,.19),(2.63,-10.06,-5.64,.199),
          (2.976,-10.07,-6.87,.207),(3.37,-10.082,-7.38,.197),
          (4.256,-10.019,-7.864,.179),(4.61,-9.865,-8.017,.169),
          (4.953,-9.588,-8.243,.126),(5.109,-9.257,-8.412,.094),
          (5.156,-9.03,-8.63,.062))


def hull_point(u,a,sign=1,off=0):
    for r,b in zip(HULL,HULL[1:]):
        if u<=b[0]:break
    p=(u-r[0])/(b[0]-r[0])
    w,lo,hi=[r[i]*(1-p)+b[i]*p for i in (1,2,3)]
    return u,sign*(w+off)*cos(a),.5*(lo+hi)+(.5*(hi-lo)+off)*sin(a)


def body_panel(r,x0,x1,a,b,k,offset,mat):
    # Conform paint and windows to the tube in narrow strips.
    xs=[x0]+[u for u,_,_,_ in HULL if x0<u<x1]+[x1]
    for u,v in zip(xs,xs[1:]):
        patch(r,[hull_point(t,ang,k,offset) for t,ang in ((u,a),(u,b),(v,b),(v,a))],mat,k<0)


def windscreen(r,i,k):
    # Parameterise each facet of the wraparound screen in length and azimuth.
    # The frame is the strip of exposed alloy between two neighbouring lights.
    lights=(
        ((5.88,.259),(5.955,.76),(6.41,.818),(6.616,.258)),
        ((6.67,.26),(6.46,.819),(6.845,1.127),(7.426,.49)),
        ((7.475,.546),(6.89,1.175),(6.826,1.547),(7.683,1.547)))
    n=5
    for ix,corners in enumerate(lights):
        verts=[]
        faces=[]
        for row in range(n+1):
            b=row/n
            for col in range(n+1):
                a=col/n
                u,t=(p*(1-a)*(1-b)+q*(1-a)*b+s*a*b+w*a*(1-b)
                     for p,q,s,w in zip(*corners))
                verts.append(hull_point(u,t,k,.024))
                if row and col:
                    j=len(verts)-1
                    face=(j-n-2,j-1,j,j-n-1)
                    faces.append(face if k>0 else face[::-1])
        r.part(verts,faces,'noseglass' if ix!=1 or i!=2 else 'glass',True)


def airliner_body(r,i):
    n=28
    rings=[[hull_point(u,2*pi*j/n) for j in range(n)] for u,*_ in HULL]
    basecoat=('sunsilver','satin','sunsilver')[i]
    mat=[]
    for h in range(len(rings)-1):
        for j in range(n):
            colour=basecoat
            if 2<=j<12 and i==1:colour='paint'
            if i==2:
                # Last transport is seen from the tail. Its top skin is
                # sun-faded silver dope above darker alloy flank panels.
                if 1<=j<=12:colour='dope'
                if 15<=j<=26:colour='oxidised'
                if h==17:colour='tarnish'
            if h==8 and j>19:colour='satin'
            mat.append(colour)
    r.rings(rings,mat,False,True)
    r.face(rings[0][::-1],'tarnish')
    r.face(rings[-1],basecoat)
    # Narrow, faded cheat lines. A few shades drawn.
    for k in (-1,1):
        if i!=2:
            body_panel(r,-6.2,7.83,-.05,.032,k,.012,'bluegrey' if i==0 else 'ironwash')
            body_panel(r,-6.2,7.65,.067,.101,k,.012,'bluegrey' if i==0 else 'rind')
        for j in range(8):
            u=-2.81+1.044*j
            a=.113 if j>0 else .154
            b=.511 if j>0 else .586
            body_panel(r,u-.272,u+.25,a,b,k,.036,'zinc')
            body_panel(r,u-.226,u+.201,a+.047,b-.032,k,.05,
                       'dustglass' if (j+i*5)%7==0 else 'noseglass')
        windscreen(r,i,k)
        # Outlines and window of a forward service door on the right,
        # a broad side hatch with small trim steps to port.
        x0,x1=(-5.23,-3.32) if k>0 else (4.88,5.76)
        for x in (x0,x1):
            for a in (-.64,-.34,-.04,.26):
                body_panel(r,x-.014,x+.014,a,a+.30,k,.027,'tarnish')
        for a in (-.64,.56):body_panel(r,x0,x1,a,a+.038,k,.027,'tarnish')
        body_panel(r,x1-.6,x1-.196,.11,.467,k,.041,'dustglass')
    r.rod((-8.87,0,5.132),(-8.87,0,5.345),.027,'tarnish',5)
    r.rod((3.89,0,4.78),(3.73,0,5.375),.056,'satin',6,.041)
    wire=[(-8.87+12.61*u,0,5.316+.003*u-.184*u*(1-u)) for u in (0,.2,.4,.6,.8,1)]
    for a,b in zip(wire,wire[1:]):r.rod(a,b,.008,'iron',4)
    r.rod((5.93,0,5.075),(5.75,0,5.285),.142,'blown',8,.089)


def flying_surface(r,profile,k,tail=False):
    # A rounded leading edge and a very fine trailing edge. Dihedral is in
    # the span table, static ground pitch is added here to both planes.
    contour=((0,0),(.028,.215),(.077,.379),(.22,.514),(.34,.538),
             (.64,.361),(.8,.223),(.98,.041),(1,0),(.82,-.119),
             (.6,-.25),(.29,-.454),(.16,-.399),(.07,-.313),(.018,-.15))
    rings=[]
    m=[]
    for j,(y,rear,front,z,thick) in enumerate(profile):
        ring=[]
        for f,dz in contour:
            u=front+f*(rear-front)
            ring.append((u,k*y,z+.171*u+thick*dz))
        rings.append(ring[::-1] if k>0 else ring)
        if j>0:
            order=['flint','flint','sunsilver','alloy','sunsilver','sunsilver',
                   'canvas' if tail else ('satin' if y<7 else 'blown'),'blown',
                   'satin','satin','satin','satin','satin','satin','flint']
            if not tail and y<3.7:order[:2]=['sunsilver','sunsilver']
            m+=order[-2::-1]+order[-1:] if k>0 else order
    r.rings(rings,m,False,True)
    r.face(rings[-1],'nickel')


def vertical_tail(r,i):
    contour=((0.,0),(.09,.78),(.305,1),(.55,.83),(.61,.73),(.633,.72),(.94,.181),
             (1,0),(.94,-.181),(.633,-.72),(.61,-.73),(.55,-.83),(.305,-1),(.09,-.78))
    rings=[]
    ms=[]
    for j,(z,back,front,radius) in enumerate(RUDDER):
        # Hold the hinge near the tailpost, independent of the dorsal fillet.
        hinge=max(.535,1-.79/(front-back))
        def chord(f):
            return hinge*f/.62 if f<.62 else 1-(1-f)*(1-hinge)/.38
        rings.append([(front+chord(f)*(back-front),p*radius,z) for f,p in contour])
        if not j:continue
        for a in range(len(contour)):
            color=('sunsilver','ceramic','dope')[i]
            if 5<=a<=8:color='canvas'
            if a in (4,9):color='tarnish'
            if i==2 and j>4 and 4<=a<=9:color='finpatch'
            if j in (7,8) and i==0:color='bluegrey' if j==7 else 'paint'
            ms.append(color)
    r.rings(rings,ms,False,True)
    r.face(rings[-1],'paint')


def radial(r,i,k):
    y=k*HUB_Y
    axis=lambda x:2.326+.171*x
    n=20
    cowl=((-1.34,.147),(-.97,.406),(.738,.661),(1.673,.759),(3.213,.802),
          (3.336,.826),(3.39,.798),(3.535,.812),(4.914,.796),(5.03,.751),(5.06,.618))
    mats=[]
    for j,cap in enumerate(('tarnish','satin','sunsilver','sunsilver','tarnish','flint',
                            'tarnish','sunsilver','zinc','satin')):
        if i==2 and j in (1,2,3,7):
            mats.extend(['dope' if 0<=a<9 else 'oxidised' for a in range(n)])
        else:mats.extend([cap]*n)
    circles=[[(x,y+radius*cos(t),axis(x)+radius*sin(t)) for t in (2*pi*a/n for a in range(n))]
             for x,radius in cowl]
    r.rings(circles,mats,False,True)
    r.face(circles[0][::-1],'tarnish')
    r.face(circles[-1],'blackout')
    r.rod((4.95,y,axis(4.95)),(5.43,y,axis(5.43)),.246,'iron',12,.184)
    r.rod((5.412,y,axis(5.412)),(5.71,y,axis(5.71)),.235,'nickel',12,.075)
    r.rod((3.97,y,axis(3.97)+.731),(4.9,y,axis(4.9)+.766),.175,'satin',9,.118)
    r.rod((4.91,y,axis(4.91)+.771),(4.94,y,axis(4.94)+.771),.093,'blackout',9)
    r.rod((3.561,y+.39*k,axis(3.56)-.476),(2.9,y+.838*k,axis(2.9)-.658),.138,'flint',9)
    # Three broad blades per stopped propeller. Clock the six hubs independently.
    for j in range(3):
        a=(.36+1.17*i+k*.52)+j*2*pi/3
        def v(d,p,h):
            return (PROP_HUB-.157*d*cos(a)+.31*p+h,y+d*sin(a)+p*cos(a),axis(PROP_HUB)+.988*d*cos(a)-p*sin(a))
        cross=[]
        for d,w in ((.144,.04),(.296,.091),(.777,.121),(1.289,.114),(1.632,.089),(1.742,.058),(1.756,.012)):
            cross.append([v(d,rho*w,h) for rho,h in ((-1,-.018),(-1,.018),(1,.018),(1,-.018))])
        r.rings(cross,['prop']*16+['ochre']*8+['prop','ochre'])


def tyre(r,x,y,z,width,radius,hub=True):
    # Profile across the tyre with a slight flat at ground level.
    n=24 if radius>.30 else 16
    rings=[]
    for u,v in ((-.509,.526),(-.49,.77),(-.35,.941),(-.158,1),(.18,1),(.35,.94),(.49,.761),(.509,.526)):
        rings.append([(x+v*radius*sin(t),y+width*u,max(-.003,z+v*radius*cos(t))) for t in (j*2*pi/n for j in range(n))])
    r.rings(rings,'tyre',False,True)
    if hub:
        wheel_hub(r,x,y,z,width,radius,n)


def wheel_hub(r,x,y,z,width,radius,n):
    r.rod((x,y-width*.516,z),(x,y+width*.516,z),radius*.553,'tarnish',n)
    r.rod((x,y-width*.566,z),(x,y+width*.566,z),radius*.315,'satin',n)
    r.rod((x,y-width*.612,z),(x,y+width*.612,z),radius*.153,'flint',n)


def transport(i,x,y,angle):
    r=Parts()
    airliner_body(r,i)
    vertical_tail(r,i)
    for k in (-1,1):
        flying_surface(r,WING,k)
        flying_surface(r,STABILIZER,k,True)
        radial(r,i,k)
        v=k*HUB_Y
        for a in (-.261,.261):
            r.rod((3.37,v+a,.546),(2.73,v+a,2.167),.081,'tarnish',7)
            r.rod((3.074,v+a,1.29),(1.08,v+a,2.025),.065,'iron',7)
            r.rod((3.238,v+a,.87),(3.01,v+a,1.6),.092,'nickel',8)
        tyre(r,3.37,v,.548,.41,.568)
    r.rod((-8.69,0,.238),(-8.024,0,1.087),.086,'iron')
    tyre(r,-8.68,0,.235,.182,.243)
    r.finish('Twin.%02d'%i,(x,y,B.PAD_Z),angle)


# Apron equipment


def steps(i,x,y,angle):
    """A lowered flight at the first transport and a spare by the far stand."""
    r=Parts()
    height=(1.52,2.61)[i]
    count=(7,12)[i]
    dx=.295
    nose=-1.83
    top=nose+(count-1)*dx
    for a in (-1.16,.97):
        r.rod((a,-.84,.244),(a,.84,.244),.066,'iron',7)
        for k in (-1,1):tyre(r,a,.75*k,.236,.177,.245)
    r.box(.094,0,.427,2.814,1.383,.195,'old_sheet')
    r.box(1.362,0,.59,.311,1.581,.165,'ironwash')
    r.box(-1.284,0,.414,.14,1.54,.178,'ochre')
    for j in range(count):
        z=(j+1)*height/count
        a=nose+j*dx
        r.box(a,0,z-.053,dx+.045,1.36,.106,'ash')
        r.box(a-.174,0,z-.04,.03,1.36,.074,'whitewash')
    r.box(top+.6,0,height-.081,1.01,1.38,.162,'paint')
    for k in (-1,1):
        b=k*.673
        r.rod((nose,b,.204),(top+.083,b,height-.13),.115,'whitewash',6)
        r.rod((top+.813,b*.77,.54),(top+.813,b*.77,height-.14),.07,'iron',6)
        r.rod((-.71,b*.77,.57),(top+.82,b*.77,height-.19),.06,'zinc',6)
        r.rod((1.36,b*.77,.59),(top+.126,b*.77,height-.13),.075,'zinc',6)
        # Half-depth skin on the starboard stringer, light tubular rail above it.
        def edge(a,b,c,d):
            r0=(nose,k*.706,height/count)
            r1=(top,k*.706,height)
            return [(r0[0],r0[1],r0[2]+a),(r1[0],r1[1],r1[2]+b),
                    (r1[0],r1[1],r1[2]+c),(r0[0],r0[1],r0[2]+d)]
        if k<0 or i==1:
            patch(r,edge(-.058,-.058,.37,.37),'whitewash',k>0)
            patch(r,edge(-.16,-.16,-.058,-.058),'dullred',k>0)
        for z in (.51,1.01):
            r.rod((nose-.061,b,z+height/count),(top,b,z+height),.038,'nickel')
            r.rod((top,b,z+height),(top+1.05,b,z+height),.038,'nickel')
        for j in (0,count//2,count-1):
            a=nose+dx*j
            z=(j+1)*height/count
            r.rod((a,b,z-.07),(a,b,z+1.03),.034,'old_sheet',6)
        r.rod((top+1.014,b,height-.02),(top+1.014,b,height+1.019),.034,'old_sheet',6)
        r.rod((-1.617,b,.34),(-1.264,b,.426),.043,'iron',6)
        for a in (1.33,-1.603):
            r.rod((a,b,.042),(a,b,.713 if a>0 else .399),.044,'ash',6)
            r.box(a,b,.036,.22,.19,.072,'seal')
    r.finish('Airstair.%02d'%i,(x,y,B.PAD_Z),angle)


def rounded_ring(x,y,z,w,d,t):
    a,b=.5*w,.5*d
    return [(x+u*(a-t+t*cos(j*pi/6)),y+v*(b-t+t*sin(j*pi/6)),z)
            for u,v in ((1,1),(-1,1),(-1,-1),(1,-1))
            for j in (range(4) if u*v>0 else range(3,-1,-1))]


def pressed_sill(r):
    # Cut two arches out of the folded bottom edge. Keep the round corners
    # and the continuous upper body, then fold the skirts in around each tyre.
    sections=((.469,4.26,1.71,.25),(.596,4.31,1.77,.24),(1.05,4.38,1.82,.23))
    rings=[rounded_ring(0,0,z,w,d,h) for z,w,d,h in sections]
    for j in range(2):
        low,high=rings[j:j+2]
        for a in range(len(low)):
            if a in (3,11):continue
            b=(a+1)%len(low)
            r.face((low[a],low[b],high[b],high[a]),'tender')
    r.rings((rings[-1],rounded_ring(-.01,0,1.19,4.36,1.815,.22)),'tender',False)
    for k in (-1,1):
        def edges(z):
            j=0 if z<.596 else 1
            lo,hi=sections[j],sections[j+1]
            f=(z-lo[0])/(hi[0]-lo[0])
            _,width,depth,t=[p+(q-p)*f for p,q in zip(lo,hi)]
            u=width/2-t
            v=sqrt(max(0,.42**2-(z-.321)**2))
            return [(a,k*depth*.5,z) for a in (-u,-1.32-v,-1.32+v,1.33-v,1.33+v,u)]
        stations=[edges(z) for z in (.469,.534,.596,.641,.679,.707,.726,.737,.7408)]
        for a in (0,2,4):
            p,q=stations[0][a:a+2]
            patch(r,[p,q,(q[0],k*.644,q[2]),(p[0],k*.644,p[2])],'seal',k<0)
        for lo,hi in zip(stations,stations[1:]):
            for a in (0,2,4):
                patch(r,[lo[a],hi[a],hi[a+1],lo[a+1]],'tender',k<0)
        end=stations[-1]
        top=edges(1.05)
        patch(r,[end[0],top[0],top[-1],end[-1]],'tender',k<0)
        for a in (1,3):
            rim=[row[a] for row in stations]+[row[a+1] for row in stations[::-1]]
            for p,q in zip(rim,rim[1:]):
                patch(r,[p,q,(q[0],k*.644,q[2]),(p[0],k*.644,p[2])],'seal',k<0)
                r.rod(p,q,.019,'tender',6)


def ground_wheel(r,x,y,radius,width=0.26):
    """Parked, with a continuous shoulder and compressed footprint."""
    z=radius*.944
    rings=[]
    for f,k in ((-.51,.627),(-.477,.877),(-.31,1),(.334,1),(.508,.878),(.51,.628)):
        rings.append([(x+radius*k*sin(t),y+f*width,max(-.004,z+radius*k*cos(t)))
                      for t in (pi*j/7 for j in range(14))])
    r.rings(rings,'tyre',False,True)
    r.rod((x,y-.533*width,z),(x,y+.533*width,z),radius*.656,'iron',12)
    r.rod((x,y-.602*width,z),(x,y+.602*width,z),radius*.349,'rails',10)


def bowser():
    """Short-wheelbase ramp tender parked obliquely by the pump house."""
    r=Parts()
    for x in (-2.284,2.694):
        for k in (-1,1):
            ground_wheel(r,x,k*.956,.544,.305)
            # Pressed arches and rubber flaps.
            hoop=[]
            for j in range(9):
                a=.29+j*(pi-.58)/8
                hoop.append([(x+v*cos(a),k*w,.513+v*sin(a))
                             for w,v in ((.771,.59),(.771,.672),(1.178,.672),(1.178,.59))])
            r.rings(hoop,'rails' if x<0 else 'rustred')
            r.box(x-.61,k*.999,.464,.06,.346,.569,'blackout')
        r.rod((x,-.917,.512),(x,.917,.512),.098,'maststeel',7)
    r.box(.064,0,.858,7.773,1.35,.278,'rails')
    r.box(-1.145,0,1.187,5.452,1.976,.188,'iron')
    r.box(-3.77,0,.663,.301,2.389,.175,'paint')
    # Rounded elliptical shell and the worn band below the top walk.
    n=24
    def ellipse(x,s):
        return [(x,1.156*s*cos(t),2.108+.906*s*sin(t)) for t in (2*pi*j/n for j in range(n))]
    sections=[(-3.812,.6),(-3.739,.818),(-3.567,.972),(-3.294,1),
              (1.041,1),(1.257,.948),(1.391,.766),(1.45,.432)]
    r.rings([ellipse(*a) for a in sections],'drysteel',True,True)
    for x in (-2.884,-1.168,.699):
        r.rings([ellipse(x+d,1.012) for d in (-.064,.064)],'conduit',False,True)
    for x in (-2.168,.282):
        r.rod((x,0,2.97),(x,0,3.18),.309,'old_sheet',10)
        r.rod((x,0,3.144),(x,0,3.22),.381,'zinc',10)
    for k in (-1,1):
        for a,b in ((-.16,.061),(.116,.161)):
            patch(r,[(x,k*1.182*cos(v),2.108+.928*sin(v)) for x,v in
                     ((-3.286,a),(-3.286,b),(1.069,b),(1.069,a))],
                  'rustred' if a<0 else 'ironwash',k<0)
        # Battered pump locker and a small footboard.
        r.box(-.146,k*.883,.753,2.492,.479,.781,'rustred')
        r.box(-.127,k*1.142,.771,2.245,.087,.573,'scoured')
        r.box(.654,k*1.19,.775,.506,.064,.452,'rails')
        r.box(-.174,k*1.154,.377,2.546,.257,.101,'nickel')
        r.box(-.439,k*.463,2.963,4.683,.252,.114,'zinc')
        r.box(-3.922,k*.266,1.866,.065,.055,2.404,'nickel')
        r.box(-3.873,k*.83,.897,.079,.267,.171,'dullred')
    for i in range(8):r.box(-3.915,0,.758+i*.317,.051,.577,.044,'nickel')
    # Stepped pressed-metal cab, divided glass, louvres below and a sun visor.
    for blocks,m in (
        (((2.74,1.06,2.32,2.194,.267),(2.829,1.376,2.444,2.307,.246),
          (2.798,2.067,2.327,2.332,.218)),'rustred'),
        (((2.787,2.064,2.301,2.298,.237),(2.699,2.737,2.102,2.245,.244)),'noseglass'),
        (((2.693,2.711,2.194,2.368,.29),(2.685,2.829,2.181,2.293,.302),
          (2.7,2.946,1.851,1.967,.314)),'drysteel')):
        r.rings([rounded_ring(x,0,z,w,d,a) for x,z,w,d,a in blocks],m)
    r.rod((3.947,0,2.041),(3.756,0,2.779),.044,'primed',6)
    r.box(3.767,0,2.753,.401,2.014,.089,'zinc')
    for k in (-1,1):
        r.rod((3.797,k*1.072,2.005),(3.606,k*1.058,2.747),.071,'rustred',6)
        r.rod((2.171,k*1.147,2.018),(2.094,k*1.126,2.755),.055,'pearl',6)
        r.rod((1.786,k*1.068,2.031),(1.814,k*1.05,2.77),.081,'rustred',6)
        r.rod((3.747,k*1.085,2.623),(3.669,k*1.421,2.541),.024,'iron',5)
        r.box(3.659,k*1.423,2.396,.112,.149,.303,'nickel')
        r.box(2.006,k*1.176,1.905,.195,.059,.05,'nickel')
        r.box(1.875,k*.985,.848,.544,.386,.365,'rustred')
        r.box(1.873,k*1.079,.617,.618,.412,.115,'ash')
        r.rod((3.935,k*.836,1.412),(4.051,k*.836,1.412),.163,'nickel',10)
        r.rod((4.047,k*.836,1.412),(4.084,k*.836,1.412),.129,'ceramic',10)
    r.box(4.066,0,.817,.263,2.341,.25,'paint')
    r.box(4.001,0,1.518,.107,1.251,.654,'blackout')
    for j in range(5):r.box(4.061,0,1.277+j*.124,.049,1.266,.042,'old_sheet')
    r.finish('Pump.tender',(-386.3,2081.6,B.PAD_Z),42.7)


def cart(i,x,y,angle):
    """Towable ground power sets. Repaint on one, heat-grey enamel on the other."""
    r=Parts()
    coat=('yellowoxide','seafoam')[i]
    for a in (-1.141,.94):
        for k in (-1,1):ground_wheel(r,a,k*.737,.316,.171)
        r.rod((a,-.722,.3),(a,.722,.3),.072,'maststeel',6)
    r.box(-.07,0,.593,3.371,1.41,.294,'rails')
    r.box(-.09,0,1.106,3.213,1.627,.952,coat)
    r.box(-.07,0,1.607,3.283,1.696,.113,'drysteel')
    r.box(-.926,0,1.72,1.178,1.261,.161,'old_sheet')
    r.box(-1.704,0,1.114,.058,1.26,.688,'dustglass')
    for k in (-1,1):
        r.box(.577,k*.825,1.13,1.452,.064,.684,'dustglass')
        for j in range(5):
            r.box(.577,k*.862,.862+j*.132,1.454,.054,.066,'old_sheet')
        r.box(-.918,k*.842,1.146,1.063,.081,.706,coat)
        r.box(-1.198,k*.885,1.377,.227,.044,.049,'iron')
        r.rod((1.329,.577*k,.513),(3.12,0,.263),.068,'iron',6)
    r.rod((3.028,0,.264),(3.275,0,.254),.095,'nickel',6)
    # Dusty finger of exhaust with a mushroom cap, carried behind the grille.
    r.rod((-.91,.43,1.729),(-.91,.43,2.173),.082,'seal',8)
    r.rod((-.91,.43,2.174),(-.91,.43,2.219),.147,'maststeel',8,.063)
    r.finish('Ground.power.%02d'%i,(x,y,B.PAD_Z if i else B.PAD_Z-.005),angle)


def van():
    r=Parts()
    wheels=[]
    # Flat-fronted service van with corner radii pressed into the light steel.
    for x in (-1.32,1.33):
        r.rod((x,-.72,.309),(x,.72,.309),.088,'iron')
        for k in (-1,1):
            # The tyre's contact flat stays at the pavement. Spin the
            # steel disc, its five vents and the valve with the axle.
            y=.763*k
            tyre(r,x,y,.321,.204,.336,hub=False)
            w=Parts()
            wheel_hub(w,0,0,0,.204,.336,24)
            for j in range(5):
                a=j*2*pi/5
                u,v=.137*sin(a),.137*cos(a)
                w.rod((u,k*.098,v),(u,k*.109,v),.023,'seal',7)
            w.rod((0,k*.102,-.160),(0,k*.136,-.160),.008,'iron',5)
            disc=w.finish('Van.rim.%02d'%len(wheels),(x,y,.321))
            wheels.append(disc)
    r.box(0,0,.48,3.93,1.31,.318,'soot')
    pressed_sill(r)
    for section,col in (
        (((-.01,1.18,4.36,1.815,.22),(-.11,1.839,4.13,1.712,.196)),'tender'),
        (((-.109,1.81,4.13,1.71,.185),(-.107,1.877,4.21,1.774,.22),
          (-.109,1.965,4.144,1.706,.235),(-.122,2.071,3.921,1.43,.276)),'ceramic')):
        r.rings([rounded_ring(a,0,z,w,d,h) for a,z,w,d,h in section],col)
    # Seal around split windscreen, door glasses and one fewer window on the van's left.
    r.rings([rounded_ring(0,0,1.139,4.391,1.827,.25),rounded_ring(0,0,1.188,4.393,1.83,.25)],'ash')
    for k in (-1,1):
        def glass(a,b,u,v,mat):
            patch(r,
                  [(a,.925*k,1.237),(u,.871*k,1.796),(v,.871*k,1.796),(b,.925*k,1.237)],mat,k<0)
        glass(.613,1.943,.613,1.719,'noseglass')
        glass(-.553,.532,-.553,.532,'shaded')
        if k<0:glass(-1.78,-.65,-1.78,-.65,'dustglass')
        else:
            r.box(-1.206,k*.905,1.538,1.012,.043,.46,'paint')
        r.rod((1.54,.938*k,1.2),(1.38,.886*k,1.81),.031,'nickel',6)
        r.rod((1.692,.872*k,1.25),(1.766,1.092*k,1.434),.018,'iron',5)
        r.box(1.76,k*1.102,1.484,.096,.111,.21,'iron')
        r.box(0,k*.913,1.084,3.883,.042,.052,'nickel')
        for u in (-.54,.61):
            r.box(u,k*.914,.826,.027,.038,.431,'ash')
            r.box(u+.137,k*.932,1.013,.162,.061,.044,'iron')
        patch(r,[(2.165,.024*k,1.243),(2.165,.748*k,1.243),
                 (1.988,.696*k,1.797),(1.988,.028*k,1.797)],'glass',k<0)
        r.box(-2.186,k*.381,1.506,.078,.654,.427,'dustglass')
        r.rod((2.115,.623*k,.865),(2.206,.623*k,.865),.146,'nickel',12)
        r.rod((2.207,.623*k,.865),(2.224,.623*k,.865),.113,'primed',12)
        r.box(-2.175,k*.701,.921,.074,.11,.207,'dullred')
        r.box(2.119*k,0,.529,.227,1.884,.139,'nickel')
        for j in range(4):r.box(-1.845,k*.899,.76+j*.065,.274,.051,.039,'ash')
    r.box(2.18,0,.831,.111,.818,.218,'seal')
    for j in range(3):r.box(2.242,0,.758+j*.073,.024,.822,.031,'nickel')
    r.box(2.247,0,.559,.067,.439,.154,'ash')
    ob=r.finish('Pistachio',(*VAN[:2],B.PAD_Z),VAN[2])
    for disc in wheels:
        disc.parent=ob
    # Cross the stand short of the aircraft at about 14 km/h and bear
    # toward the north. At B245 the van passes its surveyed position.
    # Keep the tyres on the slab and the wheelbase tangent to the path.
    heading=radians(VAN[2])
    for f in range(-4,289,2):
        t=(f-245)/24.
        path=3.89*t-.063*t*t
        radius=106.
        angle=heading+path/radius
        ob.location.x=VAN[0]+radius*(sin(angle)-sin(heading))
        ob.location.y=VAN[1]-radius*(cos(angle)-cos(heading))
        ob.rotation_euler.z=angle
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('rotation_euler',index=2,frame=f)
        for j,disc in enumerate(wheels):
            # Shorter path on the inside. A small difference in the
            # starting angles keeps all four valve stems independent.
            travel=path*(1.-disc.location.y/radius)
            disc.rotation_euler.y=travel/.326+j*2.431
            disc.keyframe_insert('rotation_euler',index=1,frame=f)
    B.master(ob,linear=True)
    for disc in wheels:
        B.master(disc,linear=True)


def tow_train():
    r=Parts()
    # Ballasted tug with a low open driver's position on the left.
    for a,sz in ((-.913,.425),(.864,.318)):
        for k in (-1,1):tyre(r,a,.705*k,sz-.018,.225,sz)
        r.rod((a,-.719,sz),(a,.719,sz),.14,'iron',8)
    r.box(.026,0,.484,2.93,1.354,.34,'seal')
    r.box(1.427,0,.646,.277,1.734,.444,'ochre')
    r.box(-1.368,0,.669,.266,1.654,.531,'iron')
    r.box(.817,0,.982,1.192,1.357,.796,'tow')
    r.box(.822,0,1.395,1.206,1.461,.104,'paint')
    r.box(1.43,0,1.093,.05,.73,.376,'flint')
    for j in range(5):r.box(1.465,0,.96+.069*j,.045,.769,.03,'ash')
    r.box(-.848,.13,.77,.817,.66,.173,'blackout')
    r.box(-1.118,.13,1.005,.18,.654,.591,'tyre')
    r.rod((.33,.178,.914),(-.103,.178,1.331),.051,'iron',6)
    r.rod((-.113,.178,1.31),(-.148,.178,1.36),.218,'flint',9)
    r.box(-.683,0,1.965,1.64,1.688,.108,'primed')
    for k in (-1,1):
        r.box(-.932,k*.711,.956,.976,.406,.165,'tow')
        r.box(.867,k*.711,.739,1.049,.406,.175,'tow')
        r.rod((1.37,k*.562,1.239),(1.514,k*.562,1.239),.106,'nickel',10)
        r.box(-1.28,k*.739,1.426,.093,.088,.98,'iron')
        r.rod((.264,.711*k,1.364),(.085,.711*k,1.916),.052,'old_sheet',6)
    r.face([(.27,-.67,1.425),(.27,.67,1.425),(.076,.67,1.941),(.076,-.67,1.941)],'dustglass')
    r.rod((.248,-.68,1.358),(.246,-.69,1.926),.054,'iron',7)
    for i in range(DOLLY_COUNT):
        x=-3.85-3.74*i
        for a in (x-.885,x+.881):
            for k in (-1,1):tyre(r,a,k*.678,.219,.156,.226)
            r.rod((a,-.688,.223),(a,.688,.223),.067,'iron',6)
        r.box(x,0,.572,2.637,1.664,.264,'iron')
        r.box(x,0,.733,2.628,1.652,.089,'basecourse')
        for k in (-1,1):
            r.rod((x+1.156,k*.518,.444),(x+2.542,0,.444),.047,'ash',6)
            r.box(x,k*.817,.865,2.64,.057,.187,'ash')
            r.box(x+1.226*k,0,1.112,.114,1.656,.75,'greenblind' if i==0 else 'paint')
        if i==0:
            # Baggage behind the headboard and one strapped, battered case.
            for j in range(4):
                r.box(x-.816+j*.54,0,.979,.532,1.21,.403,('dullred','seal','basecourse','bluegrey')[j])
            r.box(x-.383,0,1.302,.546,1.04,.252,'slag')
            for y in (-.329,.329):r.box(x-.383,y,1.311,.565,.035,.265,'rind')
    r.finish('Tow.train',(*TUG[:2],B.PAD_Z),TUG[2])


def stock_pallet(r,x,y,z,w,d,load,coat,yaw):
    """Timber deck, two skids. Some crates are left empty on the deck."""
    start=len(r.v)
    for j in (-.37,.37):r.box(0,j*d,z+.063,w-.02,.126,.132,'slag')
    for j in range(5):
        r.box((j-2)*w/5,0,z+.157,w*.177,d,.078,'basecourse' if j==1 else 'peeling')
    if load:
        r.box(.011,-.015,z+.19+load*.5,w-.072,d-.091,load,coat)
        for v in (-.35,.297):
            r.box(.02,v*d,z+.205+load*.5,w-.029,.073,load+.034,'seal')
        for t in (.23,.19+load):
            r.box(.019,0,z+t,w-.032,d-.026,.067,'basecourse')
    a=radians(yaw)
    r.v[start:]=[(x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),zz)
                 for u,v,zz in r.v[start:]]


def barrel(r,x,y,z,coat,flat=False):
    if flat:
        # Sideways on the timber stops.
        def point(s):return (x+.857*s,y-.515*s,z+.326)
        r.box(x,y,z+.036,.81,.541,.073,'slag')
    else:
        def point(s):return (x,y,z+.456+s)
    r.rod(point(-.459),point(.459),.301,coat,12)
    for s in (-.428,-.146,.178,.427):
        r.rod(point(s-.018),point(s+.018),.314,'seal' if s<0 else 'old_sheet',12)
    r.rod(point(.455),point(.468),.278,'ash',12)


def covered_load(x,y,z):
    """An old canvas tied over spares beside the third door. Only the sewn
    edge is free. Two keyed shapes carry a gust toward decreasing station."""
    r=Parts()
    r.box(.0,0,.934,1.52,3.47,1.56,'drysteel')
    for v in (-1.17,-.03,1.31):
        r.box(0,v,.094,1.62,.178,.194,'peeling')
    for v in (-1.512,-.341,.315,1.51):
        r.box(.006,v,.932,1.582,.096,1.644,'iron')
    r.finish('Spares', (x,y,z), -7.)
    r=Parts()
    n=32
    for j in range(n+1):
        t=j/n
        v=(t-.5)*3.85
        sag=(.5-.5*cos(pi*6*t))**.6
        pleat=sin(2*pi*(6*t+.082*sin(19*t))+.192)+.33*sin(49*t)
        tether=.04+.96*sag
        r.v.extend(((-.824,v,1.347-.102*pleat),(-.811,v,1.78+.035*pleat),
                    (-.187,v,1.847+.077*pleat),(.664,v,1.8+.044*pleat),
                    (.869+.076*pleat,v,1.69+.03*pleat),
                    (.89+tether*(.224+.12*pleat),v-.031*tether,1.314-.061*pleat),
                    (.843+tether*(.478+.166*pleat),v-.247*tether,.838+.326*sag-.052*pleat)))
    # Sweep the tied sheet south to north, with a more weathered doubled hem.
    for j in range(n):
        for k in range(6):
            a=j*7+k
            r.f.append((a,a+1,a+8,a+7))
            r.i.append(1 if k==5 else 0)
            r.s.append(True)
    r.m={'tarpaulin':0,'edging':1}
    ob=r.finish('Spare.sheet',(x,y,z),-7.)
    ob.shape_key_add(name=PREFIX+'Rest')
    data=ob.data.shape_keys
    data.name=PREFIX+'Hems'
    for k in (0,1):
        key=ob.shape_key_add(name=PREFIX+'Fold.%d'%k,from_mix=False)
        key.slider_min=-1.
        for index,p in enumerate(key.data):
            j,v=divmod(index,7)
            if v<5:continue
            a=j/n
            amount=(.41 if v==5 else 1.)*(.5-.5*cos(pi*6*a))
            wave=sin(a*10.51+k*pi*.5)
            p.co.x+=.191*amount*wave
            p.co.y-=.095*amount*cos(a*10.51+k*pi*.5)
            p.co.z+=.197*amount*wave
        for f in range(-5,288,2):
            t=f/24
            phi=12.98*t+.194*sin(6*t)-k*pi*.5
            key.value=sin(phi)*(.73+.22*cos(t*2.89+.8))
            key.keyframe_insert('value',frame=f)
    B.master(data)


def stores():
    # The service road and the bay centres remain clear. Stock sits between
    # openings and in the lee of the dispatch office. No runway-side activity.
    weather(material('tarpaulin','#858675',.89),(.407,1.81,.711),.318)
    weather(material('edging','#797E6D',.85),(.52,1.39,.882),.292)
    covered_load(-349.18,1767.11,B.PAD_Z-.005)
    r=Parts()
    barrel(r,.12,0,0,'ironwash')
    barrel(r,-.33,.65,0,'bluegrey')
    barrel(r,.31,.94,0,'primed')
    stock_pallet(r,1.04,2.3,0,1.3,1.26,.48,'scoured',19)
    r.finish('Delivery',(-348.91,1763.62,B.PAD_Z-.005),-14.)
    r=Parts()
    # A short stack at dispatch, empty skids at all angles, one drum down.
    stock_pallet(r,0,0,0,2.22,2.4,1.24,'drysteel',7)
    stock_pallet(r,-.191,-.173,1.462,1.43,1.961,.832,'warmfoil',2)
    stock_pallet(r,1.,-2.563,0,1.57,1.51,.82,'new_galv',-11)
    stock_pallet(r,-.74,2.914,0,1.81,2.69,1.414,'old_sheet',-6)
    for j in range(4):
        stock_pallet(r,1.62+.065*j,2.53,j*.194,1.46,2.07,0,'ash',15-3*j)
    barrel(r,.98,4.255,0,'rustred')
    barrel(r,1.61,4.66,0,'paint')
    barrel(r,1.94,5.661,0,'silt',True)
    r.finish('Dispatch',(-395.8,1999.25,B.PAD_Z),13.)
    r=Parts()
    stock_pallet(r,0,0,0,1.9,2.46,1.16,'paint',-3)
    stock_pallet(r,.29,2.66,0,1.59,2.09,1.39,'greenblind',5)
    stock_pallet(r,.032,2.72,1.61,.79,1.489,.617,'primed',2)
    barrel(r,.26,-1.89,0,'yellowoxide')
    barrel(r,-.47,-2.211,0,'greenblind')
    # Low fork pockets, stays and the asymmetric A-frame of a parked stand.
    r.box(-.104,-5.14,.17,1.68,2.41,.237,'dustglass')
    for x in (-.81,.61):
        for y in (-6.16,-4.19):
            r.rod((x,y,.238),(x,-5.14,1.92),.074,'ochre',6)
        r.box(x,-5.14,1.96,.154,2.24,.178,'iron')
    r.box(-.089,-5.13,2.083,1.63,2.332,.114,'paint')
    r.finish('Tool.stand',(-230.4,2181.7,B.PAD_Z),23.4)


def service():
    dx,dy,angle=PARKING[0]
    x,y=B.PARKED[0]
    u,v,turn=STAIRS[0]
    a=radians(angle)
    steps(0,x+dx+u*cos(a)-v*sin(a),y+dy+u*sin(a)+v*cos(a),angle+turn)
    steps(1,*STAIRS[1])
    van()
    tow_train()
    bowser()
    stores()
    cart(0,-347.23,1793.98,-115.)
    cart(1,-398.79,2147.3,-68.6)

# Woody shelter belts behind the buildings. In the survey photograph the bare
# stems lean a little, and it is the tops that are torn sharply to the southwest.
def sprays(r,centre,size,rng,light):
    x,y,z=centre
    a,b,c=(size*rng.uniform(*p) for p in ((.59,.92),(.86,1.12),(.87,1.12)))
    def point(t,s,scale):
        d=scale*rng.uniform(.77,1.11)
        return (x+cos(t)*a*d-.12*s*c,y+sin(t)*b*d-.48*s*c,z+s*c)
    # Inner crown. The twigs at its contour are sparser and more wind-combed.
    core=[point(t*pi/3,rng.uniform(-.29,.36),.633) for t in range(6)]
    core.extend([point(0,-.581,.04),point(0,.695,.03)])
    r.part(core,[(j,6,(j+1)%6) for j in range(6)]+[(j,(j+1)%6,7) for j in range(6)],
           rng.choice(('leaf','shade','leaf')),True)
    for j in range(BLADE_FANS):
        angle=2*pi*j/BLADE_FANS+rng.uniform(-.19,.13)
        step=rng.uniform(-.91,.34)
        p=point(angle,step,.452)
        q=point(angle+.77,step-.096,.522)
        mid=point(angle,step+rng.uniform(.61,1.11),1.07)
        tail=point(angle+.57,step+rng.uniform(.59,.87),1.12)
        r.tips.update((len(r.v)+2,len(r.v)+3))
        # Preserve the bent spray as a single quad, triangulated at render.
        r.part([p,q,tail,mid],[(0,1,2,3)],rng.choice((light,'dustleaf','dry_leaf','dustleaf')),True)


def tree(r,x,y,h,rng):
    spread=rng.uniform(.21,.346)
    lean=rng.uniform(.33,.49)
    light=rng.choice(('lightleaf','dustleaf','inner_leaf','dry_leaf'))
    def centre(f):return Vector((x-.058*h*f*f,y-lean*h*f*f,h*f))
    pts=[centre(f) for f in (0,.19,.43,.67,.92)]
    pts[0].z=-.055
    for j,(p,q) in enumerate(zip(pts,pts[1:])):
        r.rod(p,q,h*(.03-.0067*j),'bark',7,h*(.0243-.007*j))
    tip_rng=random.Random(SEED+round(8133*h))
    for j in range(CROWN_FORKS):
        # Sprays off the last bit of the leader. The bent stems stick out
        # slightly on the upwind side. The growing tips sweep back.
        f=tip_rng.uniform(.76,.92)
        a=j*2.435+f
        b=h*tip_rng.uniform(.054,.094)
        v=pts[-1]+Vector((.76*b*cos(a),b*(sin(a)-.93),b*(.43+.47*cos(a))))
        r.rod(centre(f),v,h*.0056,'bark',5,.014)
        sprays(r,v,b,tip_rng,light)
    for j in range(BRANCHES):
        f=.33+.52*j/(BRANCHES-1)+rng.uniform(-.062,.07)
        p=centre(f*.68)
        da=2.4*j+rng.uniform(-.29,.29)
        w=h*spread*(1.10-f*.68)
        q=centre(f)+Vector((w*cos(da),w*sin(da),0))
        r.rod(p,q,h*.011,'bark',5,h*.005)
        for k in range(BROOMS):
            t=da+(k-1)*1.45
            b=h*rng.uniform(.092,.176)
            v=q+Vector((b*cos(t)*.6,b*(sin(t)*.56-.52),b*rng.uniform(.05,.83)))
            r.rod(q,v,.041,'bark',5,.016)
            sprays(r,v,b*rng.uniform(.81,1.16),rng,light)


def wind_keys(ob,i,span=7.):
    # Two modes a quarter cycle apart set the bend moving downwind.
    # 2.89 rad/s / .284 rad per m = 10.18 m/s. No movement at the roots.
    attr=ob.data.attributes.new(PREFIX+'twig','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',[c for p in ob.data.vertices for c in p.co])
    ob.shape_key_add(name=PREFIX+'In wind')
    data=ob.data.shape_keys
    data.name=PREFIX+'Tops.%02d'%i
    for j in range(2):
        key=ob.shape_key_add(name=PREFIX+'Boughs.%d'%j,from_mix=False)
        key.slider_min=-1
        for p in key.data:
            x,y,z=p.co
            phase=.284*y+.046*x+.18*z+.42*i+pi*.5*j
            sway=(max(0,z)/span)**1.8
            p.co=(x-.104*sway*sin(phase-.64),
                  y-.338*sway*sin(phase),z-.144*sway*sin(phase-.4))
        for f in range(-5,288,4):
            t=f/24
            phi=t*2.89+.223*sin(5.1*t+i)+i*.67-j*pi*.5
            key.value=sin(phi)*(.694+.224*cos(1.24*t-i))
            key.keyframe_insert('value',frame=f)
    B.master(data)


def saltbush():
    """A few uncut shrubs at the edge of the sand, behind the main verge.
    Leave the paved stands, taxi turns and long release sightline open."""
    groups=((-271.3,1707.7,.49,3),(-283.6,1781.6,.76,4),
            (-126.7,1951.4,.96,5),(-122.4,2104.8,.77,3))
    for group,(t,s,h,count) in enumerate(groups):
        r=Parts()
        r.tips=set()
        rng=random.Random(SEED+8101+group)
        for j in range(count):
            height=h*(1,.91,.577,.456,.709)[j]
            a=rng.uniform(-.69,.78)
            b=(0.,-1.31,1.83,-2.47,5.19)[j]+rng.uniform(-.45,.43)
            if not undisturbed(t+a,s+b) or B.release_view(t+a,s+b):continue
            for k in range(7):
                w=2.4*k+rng.uniform(-.48,.23)
                spread=rng.uniform(.303,.856)*height
                x=a+spread*cos(w)
                y=b+(sin(w)-.44)*spread
                z=rng.uniform(.31,.639)*height
                if k==0:
                    x,y,z=a,b,.83*height
                r.rod((a,b,-.031),(x,y,z),.032,'bark',5,.018)
                size=rng.uniform(.31,.518)*height
                sprays(r,(x,y,z),size,rng,'dry_leaf' if rng.random()<.65 else 'inner_leaf')
        r.v=[(a,b,max(-.105,z)) for a,b,z in r.v]
        ob=r.finish('Saltbush.%02d'%group,(t,s,field_z(t)))
        attr=ob.data.attributes.new(PREFIX+'tip','FLOAT','POINT')
        attr.data.foreach_set('value',[float(j in r.tips) for j in range(len(r.v))])
        wind_keys(ob,group+3,2.37)


def trees():
    for i,(x,y,count) in enumerate(TREE_GROUPS):
        r=Parts()
        r.tips=set()
        rng=random.Random(SEED+8+231*i)
        for j in range(count):
            a=rng.uniform(-4.2,4.2)
            b=rng.gauss(0,6.87)
            h=rng.uniform(3.46,8.93)*(1.,.535,.83)[i]
            tree(r,a,b,h,rng)
        for j in range(count*2):
            sprays(r,(rng.uniform(-5,6),rng.gauss(0,8.2),rng.uniform(.10,.23)),
                   rng.uniform(.43,.8),rng,'dustleaf')
        # Low growth in the lee of selected trunks. The two distant breaks
        # face the lens broadside and need mass at the base in a fast pan.
        shrubs=random.Random(SEED+992+i)
        for j in range(UNDERSTOREY[i]):
            u=shrubs.uniform(-2.9,3.7)
            v=shrubs.gauss(-1.2,5.3)
            b=shrubs.uniform(.93,1.95)
            for k in range(6):
                a=2.4*k
                centre=(u+b*.73*cos(a),v+b*(sin(a)-.47),b*shrubs.uniform(.29,.81))
                sprays(r,centre,b*shrubs.uniform(.71,1.12),shrubs,'dry_leaf')
        # Only the root collar and the very bottom of low brush sink into grade.
        r.v=[(a,b,max(-.14,c)) for a,b,c in r.v]
        ob=r.finish('Windbreak.%02d'%i,(x,y,B.INLAND_Z))
        attr=ob.data.attributes.new(PREFIX+'tip','FLOAT','POINT')
        attr.data.foreach_set('value',[float(j in r.tips) for j in range(len(r.v))])
        wind_keys(ob,i)


def build():
    """Replace PROXY_APRON on the existing animated field."""
    col=bpy.data.collections.new("APRON")
    bpy.context.scene.collection.children.link(col)
    M.clear()
    palette()
    shed_coats()
    ground()
    terminal()
    for i,p in enumerate(B.SHEDS):hangar(i,*p)
    lighting_poles()
    for i,((x,y),(a,b,angle)) in enumerate(zip(B.PARKED[:3],PARKING)):
        transport(i,x+a,y+b,angle)
    service()
    trees()
    saltbush()
    M.clear()
