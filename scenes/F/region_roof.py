"""LM-5 upper skin, arch, sights, gimbals, reflectors and antennae.

All measurements in metres in the inherited BASE_Ascent frame unless parented
to an existing local pivot. The negative-Y edge looks out over the brow.
Build after shared.eagle has been allocated by base.py. Keep the native ROOF
object names for shot targeting. New details use base.kit and the same parents.

LOOK 09 and 10 inform the sheet, target and recessed glazing. LOOK 14 to 17
inform dish profiles and aerial silhouettes. Trim and brackets are reconstructed.
Nothing runs on frame change. base.setup_shot keys the factory radar mount.
"""
from math import sin, cos, pi, tau, exp, radians
import random
import bpy
from mathutils import Vector as V
import base, shared

SEED = 112006
SIDES = (-1, 1)
X, Y, Z = base.X, base.Y, base.Z
O = V((0,0,0))

# S1 sees the minus-X rail and hood, particularly ARCH stations 0 through 2.
# Maintain 550 mm of clearance to the mating hardware, even at the turnbacks.
FLANGES = (-.725, -.575, .725, .575)
HEADS_PER_RUN = 16
SEAM_DIVISIONS = 304
LAP_GRID = ((162,58),(202,85),(30,146),(25,130))
PITCH = 2.231/HEADS_PER_RUN
FIRST_SEAT = -1.211+PITCH/2
DRAW_STRENGTH = 1.
# Two marks in the oblique plane, three more on the shield, under the near ties.
WITNESSES = {(0,3), (1,4)}
REPLACEMENTS = {(0,3)}
PINCHES = ((-.575,-.583,-.29), (-.725,-.864,.48))
SEAM_ENDS = (.31,-.44,.27,0)
RAIL_TIES = 5
LAPS = ((-.764, .551, .764, 1.051), (-.764, -1.21, .764, -.551),
        (-.764, -.555, -.551, .555), (.551, -.555, .764, .555))
ARCH = ((.315,-.516,6.162), (.315,-1.043,6.186), (.295,-1.25,6.11),
        (.309,-1.596,5.994), (.247,-1.884,5.869), (.186,-2.045,5.768))
PRESSES = ((-.5,-.748,.76,.159,.015,.0032), (-.636,-.914,-.64,.108,.018,-.0034),
           (-.656,-.478,.92,.185,.014,.0036))

# Dish values ordered RR, steerable S-band. Move with the named factory mounts.
# The supports, cable returns and thermal tile tray all stay in the ascent frame.
YOKE_X, TRIPOD_X = .153, .236
FACE_OFFSET = (.036, .032)
RADII = (shared.LM_RR_D/2, shared.LM_SBAND_D/2)
RIB_COUNTS = (9, 6)
FEED_LEGS = 3
ELBOW_BANDS = 7
CAGE_WIRES = 8
FACTORY_WIRES = 6


# Local mesh helpers and captive fittings

def native(label, i=0):
    return base.obj('ROOF_'+label+('.%03d'%i if i else ''))


class Parts:
    """Batch rigid neighbours. Coordinates here are local to the chosen parent."""
    def __init__(self):
        self.v, self.f, self.m, self.ids, self.shade = [], [], [], [], []

    def face(self, face, m, smooth=False):
        if m not in self.m:
            self.m.append(m)
        self.f.append(face)
        self.ids.append(self.m.index(m))
        self.shade.append(smooth)

    def loft(self, rows, m, closed=False, caps=False, smooth=True, flip=False):
        n, start = len(rows[0]), len(self.v)
        self.v.extend(pt for row in rows for pt in row)
        for j in range(len(rows)-1):
            b = start+j*n
            for i in range(n if closed else n-1):
                u, v = b+i, b+(i+1)%n
                face = (u,v,v+n,u+n)
                self.face(face[::-1] if flip else face, m, smooth)
        if caps:
            bot = tuple(reversed(range(start,start+n)))
            top_ring = tuple(range(len(self.v)-n,len(self.v)))
            self.face(bot[::-1] if flip else bot, m)
            self.face(top_ring[::-1] if flip else top_ring, m)

    def turn(self, c, axis, profile, m, n=16, *, caps=True, smooth=True, phase=0):
        c, a = V(c), V(axis).normalized()
        u = a.orthogonal().normalized()
        v = a.cross(u)
        unit = [u*cos(tau*i/n+phase)+v*sin(tau*i/n+phase) for i in range(n)]
        self.loft([[c+a*z+d*r for d in unit] for r,z in profile], m, True, caps, smooth)

    def rod(self, p, q, r, m, n=12, end=None):
        d = V(q)-V(p)
        self.turn(p, d, [(r,0),(end or r,d.length)],m,n,smooth=n>8)

    def tube(self, path, r, m, n=10):
        rows, last = [], None
        for j, p in enumerate(path):
            a = (V(path[min(j+1,len(path)-1)])-V(path[max(j-1,0)])).normalized()
            u = a.orthogonal().normalized() if last is None else (last-a*last.dot(a)).normalized()
            last, v = u, a.cross(u)
            rows.append([V(p)+r*(u*cos(tau*i/n)+v*sin(tau*i/n)) for i in range(n)])
        self.loft(rows,m,True,True)

    def finish(self, k, name, parent, *, ob=None, split=38, bevel=0):
        """Use ob only for a rigid factory mesh, never a keyed pivot.
        Its replacement geometry must already be expressed in the parent frame.
        """
        m = k._geo(name,self.v,self.f,None,False)
        for mat in self.m:
            m.materials.append(mat)
        m.polygons.foreach_set('material_index',self.ids)
        m.polygons.foreach_set('use_smooth',self.shade)
        if split:
            m.set_sharp_from_angle(angle=radians(split))
        if ob is None:
            ob = k._obj(name,m,O,O,parent)
        else:
            # Refine a factory mesh in place, maintaining the named object and pivot.
            previous = ob.data
            ob.data = m
            ob.modifiers.clear()
            ob.rotation_mode='XYZ'
            ob.location=ob.rotation_euler=O
            ob.scale=(1,1,1)
            if not previous.users:
                bpy.data.meshes.remove(previous)
        return k._bevel(ob,bevel)


def box(b,p,u,v,w,m):
    """Rectangular solid. u,v,w are half-extents, in a right-handed frame."""
    loop = [p-u-v,p+u-v,p+u+v,p-u+v]
    b.loft([[pt-w for pt in loop],[pt+w for pt in loop]],m,True,True,False)


def replace_rod(k,ob,p,q,r,mat,n=16,end=None):
    b = Parts()
    b.rod(p,q,r,mat,n,end)
    return b.finish(k,ob.name[5:],ob.parent,ob=ob)


def barrel(k,ob,profile,mat,n=24):
    b = Parts()
    b.turn(O,Z,profile,mat,n)
    return b.finish(k,ob.name[5:],ob.parent,ob=ob)


def flex(points, steps=5):
    """Cubic free segments between restrained fittings. No simulated slack."""
    out = []
    P = [V(p) for p in points]
    for i in range(len(P)-1):
        a,b,c,d = P[max(i-1,0)],P[i],P[i+1],P[min(i+2,len(P)-1)]
        for j in range(steps):
            t = j/steps
            out.append(b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*b-3*c+d-a))))
    return out + [P[-1]]


def stud(b, p, n, m, r=.007, phase=0, new=False, black=False, full=True):
    """Washer, low raised head, dark recess. Flat on the sheet, in its normal frame."""
    n = V(n).normalized()
    p = V(p)
    metal = m['bright'] if new else m['graphite' if black else 'nut']
    b.turn(p,n,[(r*1.46,-.0017),(r*1.46,.00055),(r*1.31,.0011)],
           m['graphite' if black else 'alloy'],16)
    b.turn(p,n,[(r,.00085),(r,.0026),(.91*r,.0033),(.66*r,.0040)],
           metal,16)
    if full:
        b.turn(p,n,[(.32*r,.00395),(.31*r,.00416)],m['recess'],6,phase=phase)


def lock_head(b,pos,axis,m,angle,bright=False):
    """Swaged washer, raised head and bevel into a real hexagonal recess."""
    p,n=V(pos),V(axis).normalized()
    u=n.orthogonal().normalized()
    v=n.cross(u)
    phase=angle%tau
    N=24
    unit=[u*cos(phase+tau*j/N)+v*sin(phase+tau*j/N) for j in range(N)]
    # Radius of the hex socket along each sampling direction.
    hexes=[cos(pi/6)/cos((j%4-2)*pi/12) for j in range(N)]
    rows=[]
    for r,h,fac in [(.00792,-.0022,0),(.00825,.00003,0),(.00816,.00033,0),
                   (.00741,.00060,0),(.00642,.00061,0),(.00627,.00078,0),
                   (.00625,.00197,0),(.00574,.00242,0),(.00479,.00291,0),
                   (.00411,.00306,0),(.00282,.00306,.3),(.00235,.00304,1),
                   (.00206,.00276,1),(.00203,.00137,1),(.00186,.00118,1)]:
        rows.append([p+d*(r*(1+fac*(f-1)))+n*h for f,d in zip(hexes,unit)])
    start=len(b.f)
    b.loft(rows,m['spare' if bright else 'nut'],True,True)
    for mtl,j0,j1 in [('graphite',0,4),('alloy',11,12),('recess',12,14)]:
        if m[mtl] not in b.m:
            b.m.append(m[mtl])
        for i in range(start+N*j0,start+N*j1):
            b.ids[i]=b.m.index(m[mtl])
            if j0>=11:
                b.shade[i]=False
    b.ids[-1]=b.m.index(m['recess'])


def punch(b,pos,axis,m,angle,scale,washer,spare=False,seal=None):
    """A shallow cruciform recess with tapered walls, set into a drawn head.
    Follow the slot corners with the same topology all the way round the seat.
    """
    p,n=V(pos),V(axis).normalized()
    u=(Y-Y.dot(n)*n).normalized()
    v=n.cross(u)
    ux=cos(angle)*u+sin(angle)*v
    vy=n.cross(ux)
    pattern=((3.22,0),(3.18,.53),(3.06,.86),(1.66,.91),(1.15,1.15),
             (.91,1.66),(.86,3.06),(.53,3.18))
    radii=[]
    for i in range(4):
        radii.extend(.001*(ux*x+vy*y) for x,y in pattern)
        ux,vy=vy,-ux
    dims=[(d.normalized(),d) for d in radii]
    # Heights in mm. Outside of the Belleville washer turns back on the seat.
    bands=[(7.83,-1.31,0),(8.22,-.42,0),(8.34,.23,0),(8.18,.53,0),(7.5,.70,0),
           (6.19,.78,0),(6.01,.88,0),(6.12,1.28,0),(6.12,1.96,0),
           (5.9,2.38,0),(5.46,2.77,0),(4.48,3.08,0),(3.96,3.19,0),
           (.36,3.28,1),(0,3.11,1),(0,2.62,.89),(0,1.09,.50),(0,.92,.38)]
    rows=[[p+scale*(r*.001*unit+k*d)+.001*h*n for unit,d in dims] for r,h,k in bands]
    start=len(b.f)
    b.loft(rows,m['spare' if spare else 'nut'],True,True)
    # Keep one shoulder glint on the screw, one on its backing washer.
    for j,k,label in [(0,1,'graphite'),(1,5,washer),(5,7,'graphite'),
                      (9,10,'machined'),(13,14,'machined'),(14,15,'graphite'),(15,17,'recess')]:
        if m[label] not in b.m:
            b.m.append(m[label])
        for i in range(start+j*32,start+k*32):
            b.ids[i]=b.m.index(m[label])
            if j>=13:
                b.shade[i]=False
    b.ids[-1]=b.m.index(m['recess'])
    if seal is not None:
        # A dab across the head and washer, applied after the head is torqued.
        stroke=[]
        for j,(r,h,w) in enumerate([(7.92,.56,.24),(7.48,.70,.91),(6.13,.78,1.02),
                    (6.10,1.92,1.12),(5.8,2.47,1.29),(5.38,2.82,1.4),(4.5,3.10,1.25),
                    (3.90,3.21,.86),(3.54,3.26,.21)]):
            ang=seal+sin(j*1.347)*.023
            d=cos(ang)*u+sin(ang)*v
            out=n
            if j in (2,3,4):
                out=(d+.51*n).normalized()
            stroke.append([p+.001*(scale*r*d+h*n+w*mult*n.cross(d)+depth*out)
                           for mult,depth in ((-1,-.19),(-.71,.13),(.16,.22),(.82,.09),(1,-.15))])
        b.loft(stroke,m['lock'])


def rail_mark(b,p,n,m,angle,length,radius):
    """An interrupted arc where a wider washer used to bear on the strip."""
    u=(Y-n.y*n).normalized()
    v=n.cross(u)
    rows=[]
    for i in range(27):
        t=i/26
        a=angle+t*length
        d=cos(a)*u+sin(a)*v
        w=(.00077+.00016*cos(i*1.44))*sin(pi*t)**.55+.00005
        row=[]
        for l,h in ((1,-.00018),(.81,.00011),(.02,.00013),(-.86,.00008),(-1,-.00012)):
            q=p+d*(radius+l*w)
            q.x=-channel_side(q.y)
            row.append(q+h*n)
        rows.append(row)
    b.loft(rows,m['machined'],flip=True)


def crescent(b, p, seat, m, rad, theta, length):
    """Pressure witness, locally burnished on the surface of the folded strip."""
    from mathutils.bvhtree import BVHTree
    tree=BVHTree.FromPolygons(seat.v,seat.f)
    rows=[]
    for j in range(25):
        t = j/24
        w = .00004+.00083*(sin(pi*t)**.72)
        ang = theta+length*t
        d = cos(ang)*X+sin(ang)*Y
        line=[]
        for mult,h in [(1,-.00019),(.62,.00011),(-.73,.00008),(-1,-.00021)]:
            q=p+d*(rad+mult*w)
            hit=tree.ray_cast(q+.016*Z,-Z,.03)[0]
            if hit is not None:
                line.append(hit+h*Z)
        if len(line)==4:
            rows.append(line)
    if len(rows)>=2:
        b.loft(rows,m,flip=True)



# Coatings and tool marks

def palette(k):
    return dict(
        deck=k.mat('Anodized 5056', 'D0CEB5',.49,.416, noise=19,bump=.00024),
        cover=k.mat('Anodized 5056 spare', 'BDBFA9',.54,.446,noise=28,bump=.0002),
        black=k.mat('Hood enamel', '2D2A2A',.29,.38,noise=21,bump=.00021),
        graphite=k.mat('Turned edge', '464442',.48,.428,noise=42,bump=.0001),
        recess=k.mat('Gasket', shared.CARBON,.08,.63,noise=76),
        tape=k.mat('Flange tape', 'ACA993',.62,.374,noise=43,bump=.00015),
        alloy=k.mat('Pressed strip', 'A8AAA3',.76,.344,noise=54,bump=.000085),
        dural=k.mat('Dural', shared.DURAL,.76,.31, noise=22,bump=.00013),
        pale=k.mat('Passivated alloy', 'CDCABA',.59,.36, noise=27,bump=.00018),
        bright=k.mat('Tool radius', 'DEDDD6',.91,.238, noise=37),
        end=k.mat('Ceramic', shared.PORCELAIN,.13,.29),
        copper=k.mat('Return tape', 'A4653F',.78,.35,noise=20,bump=.00014),
        wire=k.mat('Harness', '343232',.2,.395,noise=65,bump=.00011),
        nut=k.mat('Head', '868680',.68,.365,noise=83))


def rubbed(k,mat,set_name,file_name,scale,mean,slope,albedo,depth):
    """CC0 roughness data on a formed sheet, in metre coordinates that move with it."""
    tree=mat.node_tree
    new,connect=tree.nodes.new,tree.links.new
    p=tree.nodes['Principled BSDF']
    st=next(n for n in tree.nodes if n.type=='TEX_COORD')
    tex=shared._detail_map(mat,k.prefix,set_name,file_name,st.outputs['Object'],
                           scale,(-1040,-390),box=True)
    zero=new('ShaderNodeMath')
    zero.location=(-780,-505)
    zero.operation='SUBTRACT'
    connect(tex,zero.inputs[0])
    zero.inputs[1].default_value=mean
    r=new('ShaderNodeMath')
    r.operation='MULTIPLY_ADD'
    r.location=(-228,-60)
    connect(zero.outputs[0],r.inputs[0])
    r.inputs[1].default_value=slope
    rough=p.inputs['Roughness']
    connect(rough.links[0].from_socket,r.inputs[2])
    r.use_clamp=True
    connect(r.outputs[0],rough)
    col=new('ShaderNodeVectorMath')
    col.operation='MULTIPLY_ADD'
    col.location=(-263,275)
    connect(zero.outputs[0],col.inputs[0])
    color=mat.diffuse_color[:3]
    col.inputs[1].default_value=tuple(u*albedo for u in color)
    col.inputs[2].default_value=color
    connect(col.outputs[0],p.inputs['Base Color'])
    if depth:
        b=new('ShaderNodeBump')
        b.location=(-189,-491)
        b.inputs['Strength'].default_value=.56
        b.inputs['Distance'].default_value=depth
        connect(tex,b.inputs['Height'])
        normal=p.inputs['Normal']
        if normal.links:
            connect(normal.links[0].from_socket,b.inputs['Normal'])
        connect(b.outputs['Normal'],normal)


def surface(k,m):
    m['bead']=k.mat('Ivory feedthrough','D7D1C1',.41,.269,noise=88)
    m['antenna']=k.mat('Aerial mounting tube','64635F',.62,.431)
    m['hoop']=k.mat('Drawn hoop stock','8D8C88',.71,.412)
    m['strand']=k.mat('Tinned antenna wire','A09F9B',.635,.49)
    m['ball']=k.mat('Bright whip terminal','BEBAA4',.72,.286,noise=91)
    m['cadmium']=k.mat('Passivated washer','998872',.70,.367,noise=162,bump=.00006)
    m['machined']=k.mat('Machined recess','A6A5A0',.77,.286,noise=186,bump=.000042)
    m['spare']=k.mat('Replacement head','C1C2BD',.74,.30,noise=125,bump=.000046)
    m['lock']=k.mat('Sealing varnish','A74D2A',.21,.315,noise=71)
    m['hood']=k.mat('Blackened sheet','454142',.42,.323, noise=24,bump=.00039)
    m['skirt']=k.mat('Dark anodized cheek','58585A',.41,.338,noise=19,bump=.00032)
    m['skirt'].node_tree.nodes['Principled BSDF'].inputs['Coat Weight'].default_value=.21
    for label,scale,rough,color,depth in [
            ('deck',1.11,.61,.51,.00041),('cover',1.25,.54,.44,.00032),
            ('hood',.714,.43,.23,.00016),('alloy',.803,.88,.64,.00021)]:
        rubbed(k,m[label],'acg_metal007','rough.jpg',scale,.159,rough,color,depth)
    for label,scale,rough,color,depth in [
            ('skirt',.495,.78,.51,.00025),('tape',.81,.76,.42,.00031)]:
        rubbed(k,m[label],'acg_surfaceimperfections003','opacity.jpg',scale,.136,rough,color,depth)


def rolled_stock(k,m):
    """The cut captures the two rolled rails at grazing incidence. Align the polish along them."""
    mat=m['alloy'].copy()
    mat.name=k._name('Matted edge stock')
    tree=mat.node_tree
    new,connect=tree.nodes.new,tree.links.new
    p=tree.nodes['Principled BSDF']
    p.inputs['Anisotropic'].default_value=.62
    p.inputs['Metallic'].default_value=.78
    tg=new('ShaderNodeVectorTransform')
    tg.vector_type='VECTOR'
    tg.convert_from='OBJECT'
    tg.convert_to='WORLD'
    tg.inputs['Vector'].default_value=Y
    tg.location=(-245,-1060)
    connect(tg.outputs[0],p.inputs['Tangent'])
    coord=next(n for n in tree.nodes if n.type=='TEX_COORD')
    tex=shared._detail_map(mat,k.prefix,'acg_metal009','rough.jpg',coord.outputs['Object'],
                           .387,(-1210,-1060),box=True)
    # Small brightness shift from the brushed grain only at the shoulder of the reflection.
    zero=new('ShaderNodeMath')
    zero.operation='SUBTRACT'
    zero.location=(-915,-1060)
    connect(tex,zero.inputs[0])
    zero.inputs[1].default_value=.443
    f=new('ShaderNodeMath')
    f.operation='MULTIPLY_ADD'
    f.location=(-701,-1060)
    connect(zero.outputs[0],f.inputs[0])
    f.inputs[1].default_value=.71
    connect(p.inputs['Roughness'].links[0].from_socket,f.inputs[2])
    connect(f.outputs[0],p.inputs['Roughness'])
    # A faint colour change follows the grain too. The finish on the flat
    # stock was brushed lengthwise before the angle was rolled.
    col=p.inputs['Base Color']
    mod=new('ShaderNodeVectorMath')
    mod.operation='MULTIPLY_ADD'
    mod.location=(-465,-1330)
    connect(zero.outputs[0],mod.inputs[0])
    mod.inputs[1].default_value=(.285,.302,.27)
    connect(col.links[0].from_socket,mod.inputs[2])
    connect(mod.outputs[0],col)
    m['channel']=mat
    # The outside return of the alloy angle was scuffed before assembly.
    worn=mat.copy()
    worn.name=k._name('Satin shoulder')
    shader=worn.node_tree.nodes['Principled BSDF']
    shader.inputs['Anisotropic'].default_value=.32
    shader.inputs['Metallic'].default_value=.62
    add=worn.node_tree.nodes.new('ShaderNodeMath')
    add.operation='ADD'
    add.location=(-215,-1270)
    add.inputs[1].default_value=.135
    rough=shader.inputs['Roughness']
    worn.node_tree.links.new(rough.links[0].from_socket,add.inputs[0])
    worn.node_tree.links.new(add.outputs[0],rough)
    m['satin']=worn



# Anodized sheets and folded longitudinal joints

def gauss(x):
    return exp(-x*x) if abs(x)<3.5 else 0.


def takeup(x,y):
    """Lateral take-up from clamping thin alloy. A low slack ridge fans away
    from each anchor and fades before crossing the neighbouring flange.
    """
    ax = abs(x)
    if ax<.29:
        return 0
    i = round((y-FIRST_SEAT)/PITCH)
    dy = y-FIRST_SEAT-i*PITCH
    h = 0.
    for j,cx in enumerate((.575,.725)):
        dx=ax-cx
        if abs(dx)>.285 or (x>0 and j==0 and i<2):
            continue
        a = 5.264*i+4.62*j+(2.6 if x>0 else 0.)
        slope=.51*sin(a)+.13*cos(a*5.42)
        half=.012+.21*abs(dx)
        p=(dy-slope*dx)/half
        # Round the seat. Ease the metal on the bias just outside its footprint.
        bite = gauss(dx/.026)*gauss(dy/.024)
        reach = .109 if j==0 and dx<0 else .073
        end = gauss(dx/reach)*cos(pi*dy/PITCH)**2
        peak=(1-.8*gauss(dx/.024))*(.0035+.00235*cos(a*1.87))
        h += peak*end*(gauss(p)-.52*gauss((p-1.18)/1.12))-.00124*bite
    return DRAW_STRENGTH*h


def top(x,y):
    """The exposed Al sheet floats above a rigid deck at 6.04. Tuck at ties."""
    z = 6.0518+.00165*sin(12*x+6*y)+.0014*cos(14*y-11*x)+.00076*sin(38*x+19*y)
    for cx,cy,ang,L,w,depth in PRESSES:
        u, v = (x-cx)*cos(ang)+(y-cy)*sin(ang), (y-cy)*cos(ang)-(x-cx)*sin(ang)
        z += depth*gauss(u/L)*(gauss(v/w)-.39*gauss((v-w*1.7)/(1.5*w)))
    # Two hand pinches across an edge and the corner at the forward window.
    for cx,cy,sl in PINCHES:
        d = y-cy-sl*(x-cx)
        z += .0039*gauss((x-cx)/.075)*(gauss(d/.014)-.69*gauss((d-.022)/.019))
    z += .008*gauss((x-.658)/.045)*gauss((y+1.217)/.043)
    tie = gauss((abs(x)-.575)/.032)+gauss((abs(x)-.725)/.022)
    z += takeup(x,y)
    z -= tie*(.00165+.001*cos((y-FIRST_SEAT)*tau/PITCH))
    return z


def seam_x(j,y):
    return FLANGES[j]+.00087*sin(y*(12+j)+j*1.71)+.00052*cos(y*29-1.9*j)


def panel(k,a,m,j):
    x0,y0,x1,y1 = LAPS[j]
    nx,ny = LAP_GRID[j]
    b = Parts()
    rows = []
    # The side pieces tuck under the transverse ones.
    for l in range(ny+1):
        row = []
        y = y0+(y1-y0)*l/ny
        for i in range(nx+1):
            x = x0+(x1-x0)*i/nx
            tuck = .0027*gauss((abs(y)-.555)/.009) if j>1 else 0.
            row.append(V((x,y,top(x,y)-tuck)))
        rows.append(row)
    b.loft(rows,m['cover' if j==2 else 'deck'])
    # Fold under the four edges. The last return covers the shoulder break.
    for side,path in enumerate((rows[0],[r[-1] for r in rows],rows[-1][::-1],[r[0] for r in rows[::-1]])):
        d = [Y,-X,-Y,X][side]
        rim = []
        for p in path:
            deep = .022 if (abs(p.x)>.763 and side in (1,3)) else .0135
            rim.append([p, p-.00065*d-.00055*Z, p-.0008*d-.00145*Z,
                        p-.00045*d-.004*Z, p+.001*d-deep*Z])
        b.loft(rim,m['tape'])
    if j==1:
        # At grazing incidence the cross lap shows its rolled hem, drawn tight
        # under both lengthwise binding strips. The outer end turns down over
        # the eave, the inner end fades under the hood.
        lips=[]
        for i in range(115):
            x=-.7635+.461*i/114
            compress=max(gauss((x-c)/w) for c,w in ((-.725,.024),(-.575,.026)))
            zoff=-.00175*compress-.009*gauss((x+.7635)/.0032)-.006*gauss((x+.3025)/.017)
            line=[]
            for d,h in [(-.0074,-.00071),(-.0069,.00033),(-.0061,.00058),
                         (-.0034,.00052),(-.0014,.00087),(-.00051,.00102),
                         (.00027,.00086),(.00075,.00031),(.00085,-.00051),
                         (.00051,-.00174),(-.00047,-.00235)]:
                y=y1+d+.00041*sin(x*97)+.00018*cos(x*210)
                draw=.00039*gauss((x+.498+1.23*d)/.009)-.0002*gauss((x+.61+d)/.016)
                line.append((x,y,top(x,y)+h+zoff+draw))
            lips.append(line)
        b.loft(lips,m['tape'],flip=True)
    b.finish(k,'Drawn plate %d'%j,a,ob=native('Roof lap',j))


def roof_seam(k,a,m,j):
    """Offset snipped ends on the folded longitudinal binders, bedded heads."""
    rng = random.Random(SEED+35*j)
    outer = j%2==0
    width = .0122 if outer else .0147
    profile = [(-1,-.0015),(-1,.001),(-.94,.00171),(-.88,.00194),
               (.40,.0018),(.53,.0021),(.69,.00315),(.88,.00323),
               (.98,.0028),(1,.0022),(1,-.0014)]
    slant = SEAM_ENDS[j]
    rail, heads = Parts(), Parts()
    ya,yb = (-1.193+rng.uniform(-.006,.008),1.037)
    if j==3: # overhead port has its own frame
        ya=-.887
    rows = []
    count = SEAM_DIVISIONS
    for i in range(count+1):
        t = i/count
        line = []
        for u,h in profile:
            y = ya+t*(yb-ya)+width*u*slant*(1-t)
            x = seam_x(j,y)+width*u
            z = top(x,y)+h+.00029*sin(35*y+u*1.37+j)
            line.append((x,y,z))
        rows.append(line)
    rail.loft(rows,m['tape' if outer else 'alloy'])
    # Small overlaps near the corner. Trim the projecting flange off square
    # at different angles, leaving the leading hem pulled in at one fixing.
    if j<2:
        mid=FIRST_SEAT+(3+j)*PITCH
        overlap=[]
        extents=((-.027,.042,.38,-.205),(-.036,.055,-.23,.35))
        lo,hi,start,end=extents[j]
        for i in range(22):
            t=i/21
            edge_drop=(-.00152 if i in (0,21) else .00063)
            line=[]
            for u,h in profile:
                y=mid+lo+(hi-lo)*t+width*u*((1-t)*start+t*end)
                x=seam_x(j,y)+width*u*1.025
                lift=.0007*gauss((t-.13)/.09)*(.7+u)*.54
                z=top(x,y)+h+.00029*sin(35*y+u*1.37+j)
                line.append((x,y,z+edge_drop+lift))
            overlap.append(line)
        rail.loft(overlap,m['pale' if outer else 'channel'])
    rail.finish(k,'Folded flange %d'%j,a,ob=native('Roof seam',j))
    for i in range(HEADS_PER_RUN):
        y = FIRST_SEAT+i*PITCH+rng.uniform(-.003,.003)
        if y<ya:
            continue
        x = seam_x(j,y)+rng.uniform(-.00075,.00035)
        p=V((x,y,top(x,y)+.0023+(.00073 if j<2 and i==3+j else 0.)))
        n = V((top(x-.007,y)-top(x+.007,y),top(x,y-.007)-top(x,y+.007),.014)).normalized()
        size,ang=rng.uniform(.0062,.0069),rng.random()*pi
        if j<2 and i in (3,4,5):
            punch(heads,p,n,m,ang,size/.0062,'alloy' if j==1 else 'cadmium',
                  spare=(j,i) in REPLACEMENTS)
        else:
            stud(heads,p,n,m,size,ang,full=(j<2 and i<8))
        if (j,i) in WITNESSES:
            crescent(heads,p,rail,m['bright'],.0107,2.46 if j else 2.25,2.06)
    heads.finish(k,'Seat and heads %d'%j,a,ob=native('Roof flange',j))


def tunnel_corner(k,a,m):
    """Slip a cut gore under the two square sheets at the tunnel. Roll the
    inner margin under, clear of the 550 mm keep-out and the dark hood.
    """
    from math import acos
    b=Parts()
    def point(t,u):
        # t advances along the curved edge, u runs from there under the sheets.
        if t<=1:
            ang=.18+t*(pi/4-.18)
            end=V((.555,.102+.453*t,0))
        else:
            ang=pi/4+(t-1)*(acos(.334/.557)-pi/4)
            end=V((.555-.221*(t-1),.555,0))
        x,y,_=(V((cos(ang),sin(ang),0))*.557).lerp(end,u)
        z=6.0468+.00084*cos(t*7+u*6)+.00057*sin(13*t-2*u)
        z-=.00157*gauss((u-1)/.144)
        # Uneven three-way pull at the bend. Let the press fade in the field.
        z+=.00154*gauss((t-.92+.21*u)/.057)*gauss((u-.54)/.56)
        z-=.001*gauss((t-1.41-.29*u)/.10)*gauss((u-.58)/.43)
        return V((-x,-y,z))
    along=[j/32 for j in range(33)]+[1+j/18 for j in range(1,19)]
    field=[[point(t,i/17) for i in range(18)] for t in along]
    b.loft(field,m['cover'])
    rows=[]
    for t in along:
        p=point(t,0)
        v=V((p.x,p.y,0)).normalized()
        # Contact the shell below the folded sheet and keep the outer bevel.
        rows.append([p+.012*v-.0017*Z,p+.011*v+.00041*Z,p+.010*v+.00092*Z,
                    p+.006*v+.00138*Z,p+.002*v+.00166*Z,p+.00058*v+.00138*Z,
                    p-.00039*v+.00041*Z,p-.0006*v-.001*Z,p+.001*v-.0091*Z])
    b.loft(rows,m['tape'],flip=True)
    p=field[-1]
    b.loft([p,[q+.00065*X-.00074*Z for q in p],[q+.00077*X-.009*Z for q in p]],m['tape'])
    for t,u in [(.536,.34),(1.26,.35)]:
        q=point(t,u)
        stud(b,q,Z,m,.0046,phase=t*5)
    b.finish(k,'Tunnel spandrel',a)


def roof(k,a,m):
    for j in range(len(LAPS)):
        panel(k,a,m,j)
    for j in range(len(FLANGES)):
        roof_seam(k,a,m,j)



# Segmented black hood, folded channels and ties

def ledge(j,t):
    return V(ARCH[j]).lerp(V(ARCH[j+1]),t)


def cowl(s,j,t,u):
    """Shallow barrel over the hatch with the inboard end cut for the ring."""
    x,y,z = ledge(j,t)
    if j==0:
        y -= .052*(1-t)*(1-u**4)**2
    bow = .0305*(1-u*u)
    spring = .0017*sin(t*pi)*sin(u*(11+j)+t*4.51+s)
    press = -.0019*gauss((u-.78+.27*t)/.058)*sin(t*pi)
    z += bow+(spring+press)*u
    if j==0:
        # In grazing light the sheet draws at two oblique angles to the splice.
        # Leave the optical silhouette smooth. Deflections die at the hem.
        h = -.0022*gauss((t-.342-.128*u)/.026)*gauss((u-.66)/.41)
        h += .00163*gauss((t-.376-.113*u)/.036)*gauss((u-.57)/.43)
        h -= .00143*gauss((t-.812+.211*u)/.028)*gauss((u-.85)/.6)
        h += .0013*gauss((u-.834+.21*t)/.055)*gauss((t-.33)/.29)
        z += h*sin(pi*u)**.65 if 0<=u<=1 else 0.
    return V((s*x*u,y,z))


def skirt(s,j,t,h):
    """The lip turns down over the cabin shell, t along rail, h down from edge."""
    x,y,z = ledge(j,t)
    low = (6.043,6.043,5.998,5.849,5.726,5.646)
    height = z-(low[j]*(1-t)+low[j+1]*t)
    spring = .0024*sin(7*t+j+.8*h)+.0019*sin(17*t-h*5+s)+.00079*sin(36*t+h*3.2)
    buckle = .0038*gauss((t-.24+.164*h)/.031)*gauss((h-.52)/.34)
    d = .0029 + sin(h*pi)*(.0032+sin(pi*t)*(spring-buckle))
    d += .001*sin(32*t-j)*sin(t*pi)*h
    d += .0014*gauss((h-.20)/.046)-.0009*gauss((h-.281)/.055)
    if s<0 and j==0:
        # Dimples in the sheet fan out from a cinched edge. Opposite rolls
        # of a single pinch pick up the cold return and the black of space.
        pull=0.
        for origin,slope,width,depth in ((.095,.116,.024,-.0016),
                (.33,-.181,.018,.0015),(.309,.224,.023,-.0016),
                (.526,.077,.029,.002),(.697,-.152,.014,-.0012)):
            r=(t-origin-slope*(h-.164))/(width*(.68+1.31*h))
            pull+=depth*(gauss(r)-.61*gauss((r-.98)/.83))
        d+=pull*gauss((h-.36)/.328)*sin(pi*h)*.80
        d+=.00105*gauss((t-.43)/.188)*gauss((h-.805+.5*(t-.43))/.071)
    return V((s*(x+d),y,z-height*h))


def hood_sheet(k,a,m,s,j,idx):
    crown, side = Parts(), Parts()
    nu,nv = ((28,75),(24,26),(15,25),(14,19),(12,13))[j]
    if j==0:
        nu,nv = (37,109) if s<0 else (32,83)
    rows = [[cowl(s,j,l/nv,i/nu) for i in range(nu+1)] for l in range(nv+1)]
    crown.loft(rows,m['hood' if j!=3 else 'graphite'],flip=s>0)
    # Close exposed arc with a folded, dark end panel. Side flanges catch light.
    if j in (0,4):
        edge = rows[0] if j==0 else rows[-1]
        low = skirt(s,j,0 if j==0 else 1,1).z
        inset = -Y if j==0 else Y
        crown.loft([edge,[p+inset*.00065-Z*.0016 for p in edge],
                    [V((p.x,p.y,low)) for p in edge]],m['graphite'],flip=s<0 if j==0 else s>0)
    crown.finish(k,'Crown %d'%idx,a,ob=native('Glare shield',idx))
    nh = (33 if s<0 else 23) if j==0 else 12
    down = [[skirt(s,j,l/nv,i/nh) for i in range(nh+1)] for l in range(nv+1)]
    side.loft(down,m['skirt' if j!=1 else 'graphite'],flip=s>0)
    # Turn under the exposed edges.
    side.loft([[r[-1],r[-1]-s*.0012*X-.0015*Z,r[-1]-s*.009*X-.0003*Z]
               for r in down],m['alloy'],flip=s>0)
    side.finish(k,'Joggle %d'%idx,a,ob=native('Glare shield lip',idx))


# Distance from shoulder to first fixing varies after turning under the short end.
TIE_T=(.093, .325, .512, .701, .893)
TIE_DROP=(.01508,.0161,.01497,.01652,.0157)


def rail_dent(t):
    return gauss((t-min(TIE_T,key=lambda x:abs(t-x)))/.026)


def channel_side(y):
    """Outer surface along the vertical leg of the formed angle."""
    t=(y-ARCH[0][1])/(ARCH[1][1]-ARCH[0][1])
    return .315+.01169+.00065*sin(39*y-.2)+.00032*cos(122*y-1)-.000315*rail_dent(t)


def face_screw(heads,i,m):
    t=TIE_T[i]
    p=ledge(0,t)
    p.x=-channel_side(p.y)
    p.z-=TIE_DROP[i]
    slope=(channel_side(p.y+.005)-channel_side(p.y-.005))/.010
    n=V((-1,-slope+(.008,-.009,.005,.011,0)[i],(.011,-.013,-.016,.004,0)[i])).normalized()
    if i==1: # Bright replacement in an older, larger seat
        lock_head(heads,p,n,m,.42,bright=True)
    else:
        punch(heads,p,n,m,(.526,-.2,1.47,2.85,.09)[i],(1.04,1,.94,.978,1)[i],
              'cadmium' if i in (0,3) else 'graphite',seal=.16 if i==0 else None)
    if i<3:
        rail_mark(heads,p,n,m,(-1.47,1.93,-.1)[i],(1.78,1.56,1.58)[i],(.0096,.0101,.00946)[i])


def pressed_rail(k,a,m,s):
    """Folded angle channel, over the existing rail with its original five ties per bay."""
    rail = native('Glare shield rail',int(s>0))
    rail.data.bevel_depth=.0099
    rail.data.materials[0]=m['graphite']
    wraps, nicks, heads = Parts(), Parts(), Parts()
    profile = [(-.022,.003),(-.022,.0072),(-.020,.0088),(-.013,.0099),(-.009,.0119),
               (.006,.0121),(.0091,.0116),(.0111,.0108),(.01232,.0095),(.0129,.0078),
               (.013,.006),(.013,.0009),(.013,-.004),(.01284,-.00578),(.0118,-.009),
               (.01165,-.0213),(.01158,-.02355),(.01136,-.02424),(.0105,-.02492),
               (.009,-.025),(.004,-.025)]
    rows, trim = [], []
    for j in range(len(ARCH)-1):
        count = (146 if s<0 else 90,32,25,20,14)[j]
        for i in range(0 if j==0 else 1,count+1):
            t = i/count
            x,y,z = ledge(j,t)
            u = .00065*sin(39*y+.2*s)+.00032*cos(122*y+s)
            tie = .00105*(rail_dent(t) if j==0 and s<0 else gauss((((RAIL_TIES*t)%1)-.5)/.108))
            x += u-.3*tie
            z += .00044*cos(y*69+s)-tie
            # Small gathered lip, flattened against the channel at each tie.
            # Follow the roll with the finishing strip so that its edge never floats.
            crease=0.
            toe=0.
            if j==0 and s<0:
                crease=.00026*sin(y*161+1.737)+.00018*cos(47*y)
                crease+=.00034*gauss((t-.247)/.016)-.0005*gauss((t-.576)/.015)
                toe=.00028*cos(y*73-2)+.00016*sin(274*y)-.0006*gauss((t-.329)/.016)
            rows.append([(s*(x+dx+crease*gauss((dz+.001)/.006)),y,
                          z+dz+toe*gauss((dz+.024)/.004)) for dx,dz in profile])
            trim.append([(s*(x+dx+crease*gauss((dz+.001)/.006)),y,z+dz) for dx,dz in
                         ((.01282,-.0035),(.01338,-.0033),(.01339,-.00059),(.01282,-.0004))])
        for i in range(RAIL_TIES):
            t = (i+.5)/RAIL_TIES
            p = ledge(j,t)
            p.x *= s
            # Folded tabs, one small washer on the skirt.
            if j==0 and s<0:
                face_screw(heads,i,m)
            elif j==0:
                offset = .00065*sin(39*p.y+.2*s)+.00032*cos(122*p.y+s)-.000315
                lock_head(heads,p+s*(.01165+offset)*X-.0157*Z,s*X,m,i*1.768+j+.16*s)
            else:
                stud(heads,p+s*.0113*X-.016*Z,s*X,m,.00455,i*1.76+j,black=True,full=(j<2))
        if j!=4:
            # A seam turns over the half barrel. Roll the margin slightly under.
            last = []
            for u in range(41):
                row = []
                for d,h in [(-.009,-.0006),(-.008,.0018),(-.006,.0021),
                            (.006,.0018),(.007,.001),(.007,-.0008)]:
                    l = j if d<0 else j+1
                    y0,y1 = ARCH[l][1],ARCH[l+1][1]
                    t = (1 if d<0 else 0)+d/(y0-y1)
                    row.append(cowl(s,l,t,.967*u/40)+Z*h)
                last.append(row)
            wraps.loft(last,m['graphite'],flip=s<0)
    start=len(wraps.f)
    wraps.loft(rows,m['channel'],flip=s>0)
    wraps.m.append(m['satin'])
    for i in range(start,len(wraps.f)):
        edge=(i-start)%(len(profile)-1)
        if edge in (3,4,5,6,7,8,9,16,17,18):
            wraps.ids[i]=len(wraps.m)-1
    wraps.loft(trim,m['dural'],flip=s<0)
    # Foil clips folded over the side at the main pressed joints.
    for j in range(4):
        lines=[]
        for i in range(16):
            h=.094+i*.84/15
            line = []
            for d,r in [(-.012,-.0012),(-.012,.0008),(-.011,.0017),(-.006,.0025),
                        (.005,.0024),(.011,.0016),(.012,.0008),(.012,-.001)]:
                l = j if d<0 else j+1
                t = (1 if d<0 else 0)+d/(ARCH[l][1]-ARCH[l+1][1])
                line.append(skirt(s,l,t,h)+X*(r*s))
            lines.append(line)
        nicks.loft(lines,m['graphite'],flip=s<0)
        for h in (.36,.74):
            stud(heads,skirt(s,j,1,h)+X*(s*.0024),s*X,m,.00555,h+j,black=True,full=j<2)
    label = ' port' if s>0 else ' starboard'
    wraps.finish(k,'Rolled rail'+label,a)
    nicks.finish(k,'Crown joint'+label,a)
    heads.finish(k,'Shield ties'+label,a)


def hood(k,a,m):
    # Pull the inner box out of the skirt and the tunnel foot.
    o = native('Upper hatch shield')
    o.location = (0,-.793,6.093)
    o.scale = (.895,.736,.924)
    for i,s in enumerate(SIDES):
        for j in range(len(ARCH)-1):
            hood_sheet(k,a,m,s,j,(len(ARCH)-1)*i+j)
        pressed_rail(k,a,m,s)


def hood_end(k,a,m,s):
    """Close the rail and tuck the shield back on itself at the collar."""
    b=Parts()
    p=ledge(0,0)
    p.x*=s
    # End cap is a rounded, pressed channel wrapped onto the vertical return.
    def sec(y,extra):
        # A return bend follows the asymmetry of the section it fits over.
        # Stack the bend thicknesses to keep the roll inside the cap.
        z = -.046*y+.00026*cos((p.y+y)*69+s)
        x = .00065*sin(39*(p.y+y)+.2*s)+.00032*cos(122*(p.y+y)+s)
        return [p+V(((x+dx+u*extra)*s,y,z+dz+v*extra)) for dx,dz,u,v in [
            (-.016,.0102,-.18,.8),(-.021,.009,-.68,.67),(-.022,.007,-1.,.1),
            (-.022,.0028,-1.,0),(-.020,-.008,-.8,-.3),(.001,-.0244,-.2,-.8),
            (.004,-.025,0,-1),(.0106,-.025,.58,-1),(.0118,-.024,1,-.45),
            (.012,-.018,1.,0),(.0124,-.009,1.,0),(.01355,-.003,1.,0),
            (.01355,.006,1.,0),(.0126,.0093,.9,.46),(.0101,.0112,.56,.84),
            (.006,.0122,0,1),(-.009,.0121,-.23,1),(-.012,.0114,-.47,.87)]]
    # Turned-in margin and shallow crimp over the free end of the channel.
    sections=[(-.0192,-.0004),(-.0193,.00034),(-.019,.00142),
              (-.01827,.00189),(-.0171,.0019),(-.01664,.00174),
              (-.01605,.00121),(-.01566,.00114),(-.01498,.00147),
              (-.0142,.00157),(-.011,.00143),(-.0096,.00126),
              (-.0078,.00132),(-.006,.00147),(-.0035,.00157),
              (-.002,.00158),(.0007,.00131),(.0016,.0006),
              (.002,-.0006),(.00225,-.0021)]
    rows=[]
    for dist,h in sections:
        row=sec(dist,h)
        for j,v in enumerate(row):
            # One corner draws in a little more than the other.
            f=gauss((dist+.0096)/.0058)
            v.y+=.00051*f*sin(j*.75+s)
            v.x-=s*.00028*f*gauss((j-10)/2.55)
        rows.append(row)
    b.loft(rows,m['satin'],True,True,flip=s>0)
    b.m.append(m['graphite'])
    for i in range(len(rows[0])*6,len(rows[0])*7):
        b.ids[i]=b.m.index(m['graphite'])
    rows=[]
    for l in range(18):
        h=l/17
        row=[]
        for t,r in [(-.013,-.026),(-.010,-.009),(-.004,.001),(.002,.0034),
                    (.012,.0039),(.053,.0034),(.060,.0021),(.061,-.0008)]:
            u=t*(.86+.20*h)
            z=skirt(s,0,max(0,u),.112+.873*h)
            row.append(z+V((r*s,max(0,-u)*.029,0)))
        rows.append(row)
    b.loft(rows,m['graphite'],flip=s<0)
    for i,h in enumerate((.373,.736)):
        pos=skirt(s,0,.031,h)+s*X*.0036
        lock_head(b,pos,s*X,m,.26+i*1.07)
    b.finish(k,'Crown end cap',a)


def flashing_xy(t):
    return .3207+.00075*sin(t*36)+.00031*cos(t*45),-.535-t*.494


def flashing_foot(s,t):
    x,y=flashing_xy(t)
    x=s*(x+.0165)
    return V((x,y,top(x,y)+.00265))


def splice_foot(s,h):
    return skirt(s,0,.181-.0105*h,h)+s*.002*X


def flashing(k,a,m,s):
    """Black flashing along the base of the shield, over the flange of the pale sheet."""
    rows=[]
    strip=Parts()
    count=91
    widths=[(-.002,.023),(.0007,.022),(.0013,.020),(.00168,.012),(.0025,.008),
            (.005,.004),(.008,.0031),(.025,.0024),(.027,.0017),(.027,-.0017)]
    for j in range(count+1):
        t=j/count
        x,y=flashing_xy(t)
        length=1-.15*gauss(t/.06)-.175*gauss((t-1)/.05)
        row=[]
        for off,h in widths:
            px=(x+off*length)*s
            py=y+(.003*(1-t) if off>.005 else 0)
            z=top(px,py)+h
            row.append(V((px,py,z)))
        rows.append(row)
    strip.loft(rows,m['graphite'],flip=s>0)
    for p,sgn in ((rows[0],1),(rows[-1],-1)):
        strip.loft([p,[pt+.0006*sgn*Y-.0003*Z for pt in p],
                    [pt+.0006*sgn*Y-.0027*Z for pt in p]],m['nut'],flip=s*sgn<0)
    for j,t in enumerate([.075,.394,.676,.916]):
        p=flashing_foot(s,t)
        if s<0 and j==1:
            punch(strip,p+.001*Z,Z,m,.39,.72,'graphite')
        else:
            stud(strip,p,Z,m,.005,.73*j,black=True)
    # A lap at the foot, locally pressed quite flat. One edge unwinds into the dark paint.
    for t in (.064,.911):
        clip=[]
        x,y=flashing_xy(t)
        for l in range(9):
            v=(l/8-.5)*.037
            r=[]
            for dx,h in [(0,.023),(.00291,.022),(.0035,.013),(.0042,.0086),
                         (.007,.0051),(.01,.0035),(.021,.0031),(.022,.0021),(.022,.0007)]:
                px,py = s*(x+dx),y+v+.24*dx
                r.append(V((px,py,top(px,py)+h)))
            clip.append(r)
        strip.loft(clip,m['nut'],flip=s<0)
        if s<0 and t<.1:
            p=[r[1] for r in clip]
            lip=[]
            for i,q in enumerate(p):
                depth=.00156+.00042*sin(i*1.16)+.00015*cos(i*3.)
                lip.append([q+.00025*X-.00065*Z,q-.00033*X-.00032*Z,q-.00056*X+.00026*Z,
                            q-.00057*X+depth*Z,q+.00013*X+(depth+.00039)*Z,
                            q+.00098*X+(depth-.00005)*Z,q+.00286*X+Z*.0006])
            strip.loft(lip,m['alloy'],flip=True)
    strip.finish(k,'Hood flashing',a)


def keeper(k,a,m,s):
    """A shallow scarf over the short end lap, rolls over the edge of the cover."""
    # Drawn over the hood curvature, not a stripe laid on a plane.
    b=Parts()
    rows=[]
    for i in range(42):
        u=i/41
        t=.181+.022*(u-1)+.002*sin(i*.34)
        row=[]
        for dt,h in [(-.019,-.0003),(-.019,.0015),(-.018,.0022),
                     (.006,.0021),(.010,.0014),(.016,.00123),(.016,-.00042)]:
            row.append(cowl(s,0,t+dt,u*.972)+h*Z)
        rows.append(row)
    b.loft(rows,m['graphite'],flip=s<0)
    rows=[]
    for i in range(19):
        h=.132+.81*i/18
        t=.181-.0105*h
        row=[]
        for dt,r in [(-.020,-.0002),(-.019,.0017),(-.017,.00213),(.006,.002),
                     (.010,.00155),(.017,.00138),(.017,-.0003)]:
            row.append(skirt(s,0,t+dt,h)+r*s*X)
        rows.append(row)
    b.loft(rows,m['graphite'],flip=s<0)
    for i,h in enumerate([.355,.638]):
        q=splice_foot(s,h)
        if s<0 and i==1:
            punch(b,q-.00108*X,-X,m,1.18,.72,'cadmium')
        else:
            stud(b,q,s*X,m,.0043,1.03*i,black=True)
    for u in (.17,.52,.865):
        p=cowl(s,0,.181+.022*(u-1)+.002*sin(41*u*.34),u*.972)
        n=V((s*u*.19,.048,1)).normalized()
        if s<0:
            # Narrow formed washer turned out of the dark splice stock.
            b.turn(p,n,[(.00735,.0009),(.0077,.00215),(.00751,.00281),(.006,.00329)],
                   m['nut'],18)
        stud(b,p+.00227*Z,n,m,.0048,2.73*u,black=True)
    b.finish(k,'Shield splice',a)


def braid_grain(ob,start,path,lead):
    """Set out the two diagonals of a wire braid on the flattened tube.
    Advance by distance, not knot index. The mapping rides with the flex.
    """
    mesh=ob.data
    uv=mesh.uv_layers.new(name='ROOF_Lay')
    along=[0.]
    for p,q in zip(path,path[1:]):
        along.append(along[-1]+(q-p).length/.00252)
    # Circumference of the flattened section, eight courses around it.
    arc=[0.]
    for j in range(16):
        p=mesh.vertices[start+j].co
        q=mesh.vertices[start+(j+1)%16].co
        arc.append(arc[-1]+(q-p).length)
    for face in mesh.polygons:
        if mesh.materials[face.material_index]!=lead or len(face.vertices)!=4:
            continue
        for idx in face.loop_indices:
            t,j=divmod(mesh.loops[idx].vertex_index-start,16)
            if j==0 and (face.vertices[0]-start)%16==15:
                j=16
            uv.data[idx].uv=(along[t]*tau,8*arc[j]*tau/arc[-1])
    tree=lead.node_tree
    new,link=tree.nodes.new,tree.links.new
    st=new('ShaderNodeUVMap')
    st.uv_map=uv.name
    st.location=(-1180,-500)
    split=new('ShaderNodeSeparateXYZ')
    split.location=(-960,-500)
    link(st.outputs[0],split.inputs[0])
    def math_node(op,x,y,a,b=None):
        n=new('ShaderNodeMath')
        n.operation=op
        n.location=(x,y)
        link(a,n.inputs[0])
        if b is not None:
            link(b,n.inputs[1])
        return n.outputs[0]
    a,b=split.outputs[0],split.outputs[1]
    up=math_node('SINE',-564,-497,math_node('ADD',-773,-497,a,b))
    down=math_node('SINE',-564,-720,math_node('SUBTRACT',-773,-720,a,b))
    ridge=math_node('MAXIMUM',-378,-575,up,down)
    p=tree.nodes['Principled BSDF']
    mod=new('ShaderNodeVectorMath')
    mod.location=(-181,-660)
    mod.operation='MULTIPLY_ADD'
    link(ridge,mod.inputs[0])
    mod.inputs[1].default_value=(.084,.083,.078)
    mod.inputs[2].default_value=(.219,.211,.191)
    link(mod.outputs[0],p.inputs['Base Color'])
    raised=new('ShaderNodeBump')
    raised.location=(-148,-400)
    raised.inputs['Distance'].default_value=.000089
    raised.inputs['Strength'].default_value=.53
    link(ridge,raised.inputs['Height'])
    link(p.inputs['Normal'].links[0].from_socket,raised.inputs['Normal'])
    link(raised.outputs[0],p.inputs['Normal'])


def bond(k,a,m):
    """Short braided bond between the flashing and the far end of the splice.
    Trapped under the two existing screws. Leave a little relief for expansion.
    """
    b=Parts()
    lead=k.mat('Tinned braid','918C81',.73,.381,noise=307,bump=.00018)
    sleeve=k.mat('Amber sleeve','995425',.39,.343,noise=97,bump=.00006)
    ends=[]
    for first,p,u,n in [(True,splice_foot(-1,.638),-Y,-X),
                        (False,flashing_foot(-1,.394),Y,Z)]:
        v=n.cross(u)
        # Stamped lug. Rounded end and small fillet leading into the swage.
        outline=[(.012,-.0043),(.012,.0043),(.006,.00486)]
        for i in range(17):
            ang=radians(55+250*i/16)
            outline.append((.0086*cos(ang),.0086*sin(ang)))
        outline.append((.006,-.00486))
        rows=[[p+u*(x*r)+v*(y*r)+h*n for x,y in outline] for h,r in
               [(-.0007,.96),(.00013,1),(.00087,1),(.00131,.95)]]
        b.loft(rows,m['nut' if first else 'cadmium'],True,True)
        root=p+.012*u+.00275*n
        crimp=[]
        for dist,w,h in [(-.00385,.0041,.0027),(-.0009,.00495,.0032),
                   (.001,.0049,.00324),(.004,.00474,.0027),(.009,.00474,.00276),
                   (.0118,.00498,.00312),(.0132,.00495,.00306),(.0142,.0037,.00238)]:
            crimp.append([root+dist*u+w*cos(i*tau/12)*v+h*sin(i*tau/12)*n for i in range(12)])
        b.loft(crimp,m['nut'],True,True)
        for dist in ((.0033,.0084) if first else (.005,.0089)):
            b.loft([[root+u*(dist+d)+v*.00482*r*cos(i*tau/12)+n*.00291*r*sin(i*tau/12)
                    for i in range(12)] for d,r in ((-.001,.97),(-.00048,1.025),(.0004,1.025),(.001,.97))],
                   m['machined'],True)
        ends.append(root+.0135*u)
    p,q=ends
    guide=[p,p-.008*Y-.0009*X+.0004*Z,p-.018*Y-.0061*X+.0045*Z,
           p-.031*Y-.014*X+.0049*Z,q+.026*Y-.007*X+.017*Z,
           q+.012*Y-.0023*X+.004*Z,q+.0055*Y+.00069*Z,q]
    path=flex(guide,18)
    rows=[]
    for i,c in enumerate(path):
        t=i/(len(path)-1)
        d=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        # The flat braid turns a quarter turn between the two terminals.
        phi=.5*pi*t*t*(3-2*t)
        axis=-X*cos(phi)+Z*sin(phi)
        v=axis.cross(d).normalized()
        n=d.cross(v)
        def loop(width,thick,relief):
            result=[]
            for j in range(16):
                ang=tau*j/16
                bias=sin(3*ang+i*1.95)+cos(4*ang-i*1.17)
                result.append(c+(1+relief*bias)*(width*cos(ang)*v+thick*sin(ang)*n))
            return result
        rows.append(loop(.00398,.00118,.041))
        if i==16: tag=[]
        if 16<=i<=26:
            r=1-.19*((i-21)/5)**8
            tag.append(loop(.00473*r,.00182*r,.024))
    start=len(b.v)
    b.loft(rows,lead,True,True)
    b.loft(tag,sleeve,True,True)
    ob=b.finish(k,'Shield bond',a,split=64)
    braid_grain(ob,start,path,lead)
    spring(ob,start,path)


def spring(ob,start,path):
    """Small impulse in +Z relative to the roof, dissipated in the braid.
    The first few mm next to each ferrule are immobile. The colour sleeve
    rides with the braid. No ambient flutter.
    """
    mesh=ob.data
    delta=mesh.attributes.new('ROOF_Braid travel','FLOAT_VECTOR','POINT')
    for index in range(start,len(mesh.vertices)):
        i=(index-start)//16
        if i>=len(path):
            i=16+i-len(path)
        t=i/(len(path)-1)
        f=sin(pi*max(0.,min(1.,(t-.073)/.859)))**2
        axis=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        turn=axis.cross(mesh.vertices[index].co-path[i])
        delta.data[index].vector=f*(.00186*Z-.00057*X+turn*.11)

    # Local frame numbers restart at the cuts. Only enable the kick within
    # the first half metre of separation. CSM is the common assembly origin,
    # in the local coordinates of this sheet, one MATE height away at contact.
    nt=bpy.data.node_groups.new('ROOF_Restrained braid','GeometryNodeTree')
    for direction in ('INPUT','OUTPUT'):
        nt.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    link=nt.links.new
    def node(kind,x,y):
        n=nt.nodes.new(kind)
        n.location=x,y
        return n
    source=node('NodeGroupInput',-340,450)
    out=node('NodeGroupOutput',580,450)
    other=node('GeometryNodeObjectInfo',-660,246)
    other.transform_space='RELATIVE'
    other.inputs['Object'].default_value=base.obj(base.CSM)
    length=node('ShaderNodeVectorMath',-407,251)
    length.operation='LENGTH'
    link(other.outputs['Location'],length.inputs[0])
    close=node('FunctionNodeCompare',-162,273)
    close.data_type='FLOAT'
    close.operation='LESS_THAN'
    close.inputs[1].default_value=base.MATE[2]+.5
    link(length.outputs['Value'],close.inputs[0])
    attr=node('GeometryNodeInputNamedAttribute',-383,-69)
    attr.data_type='FLOAT_VECTOR'
    attr.inputs['Name'].default_value=delta.name
    impulse=node('ShaderNodeValue',-384,-247)
    impulse.label='ROOF_Release'
    key=impulse.outputs[0]
    multiply=node('ShaderNodeVectorMath',-73,-63)
    multiply.operation='SCALE'
    link(attr.outputs['Attribute'],multiply.inputs[0])
    link(key,multiply.inputs['Scale'])
    offset=node('GeometryNodeSetPosition',243,302)
    link(source.outputs['Geometry'],offset.inputs['Geometry'])
    link(close.outputs[0],offset.inputs['Selection'])
    link(multiply.outputs[0],offset.inputs['Offset'])
    link(offset.outputs['Geometry'],out.inputs['Geometry'])
    ob.modifiers.new('ROOF_Release','NODES').node_group=nt
    for step,value in [(-2,0.),(0,0.),(1.31,1.),(3.98,-.61),(6.56,.34),
                       (9.16,-.17),(11.99,.074),(14.51,-.032),(17.3,0.)]:
        key.default_value=value
        key.keyframe_insert('default_value',frame=base.RELEASE+step)
    action=nt.animation_data.action
    action.name='ROOF_Restrained braid'
    for curve in action.fcurves:
        for knot in curve.keyframe_points:
            knot.interpolation='BEZIER'
            knot.handle_left_type='AUTO_CLAMPED'
            knot.handle_right_type='AUTO_CLAMPED'


def corner_lap(k,a,m):
    """Turn dark thermal sheet over the short end between the two straps.
    Expose the foil return in a clipped hem, with a pair of narrow tape ends.
    """
    b=Parts()
    cover=k.mat('Graphite film','464246',.49,.309,noise=76,bump=.00018)
    tape=k.mat('Splice tabs','955D30',.71,.307,noise=92,bump=.00012)
    def at(u,v):
        # u along the shield, v towards the flashing on the pale deck.
        t=.0483+u*.1195+.0042*v
        h=.278+v*.505+.0181*u-.0085*sin(7.6*u)
        p=skirt(-1,0,t,h)
        crease=gauss((u-.392-.527*v)/.104)-.57*gauss((u-.514-.516*v)/.118)
        crease+=.79*gauss((v-.76+.33*u)/.071)*u
        w=.00074+.00027*sin(9*v+6*u)*sin(17*u+v)
        w+=sin(pi*u)**2*(.00086+.00108*crease+.00321*gauss((u-.26)/.277)*gauss(v/.265))
        return p-w*X
    rows=[[at(i/22,l/26) for l in range(27)] for i in range(23)]
    b.loft(rows,cover)
    hem=[]
    for i,row in enumerate(rows):
        p=row[0]
        roll=.00049+.00012*sin(i*1.25)
        hem.append([p-.0014*Z+.00019*X,p-.001*Z-.00031*X,p-roll*X,
                    p+.00031*Z-.00017*X,p+.00042*Z+.00037*X,
                    p+.00013*Z+.0018*X,p-.0011*Z+.0022*X])
    b.loft(hem,m['cadmium'],flip=True)
    b.loft([[row[-1],row[-1]+.00021*X-.00035*Z,row[-1]+.00151*X-.00048*Z] for row in rows],m['graphite'])
    for off,w,u0 in ((.238,.155,.043),(.711,.186,.55)):
        tab=[]
        for i in range(9):
            u=u0+i*w/8
            line=[]
            for j in range(18):
                v=off+(.041 if u0<.5 else -.028)*i/8+.327*j/17
                pt=at(u,min(1.,v))
                if v>1:
                    pt+=X*(v-1)*.0048-Z*(v-1)*.055
                lift=.00048+.00016*sin(17*u+21*v)+.00014*cos(35*u-18*v)
                lift+=.00076*gauss((v-.115*u-off-.126)/.039)*sin(pi*i/8)
                if i in (0,8) or j in (0,17):
                    lift=-.00029
                line.append(pt-lift*X)
            tab.append(line)
        b.loft(tab,tape)
    b.finish(k,'Splice underlay',a)


def crown_fold(k,a,m):
    """Flatten the seam down the middle, trapped under the broad cross laps."""
    b=Parts()
    def joint(t,x):
        dx=x+.0018*sin(8*t)+.0008*cos(33*t+.44)
        return cowl(-1 if dx<0 else 1,0,t,abs(dx)/ARCH[0][0])
    rows=[]
    # The lap width varies a little at the inboard cut.
    for i in range(107):
        row=[]
        for x,h in [(.0104,-.0018),(.0104,.0003),(.0096,.00092),(.0051,.0013),
                    (-.0059,.00122),(-.0087,.00182),(-.01,.00193),(-.0113,.00147),
                    (-.0118,.00064),(-.0116,-.0012)]:
            t=.00145+.994*i/106+(.18*x+.0005*sin(196*x))*(1-i/106)
            f=1-.88*gauss((t-.16)/.033)-gauss(t/.018)-gauss((t-1)/.018)
            row.append(joint(t,x)+Z*(h*f-.00037*(1-f)))
        rows.append(row)
    b.loft(rows,m['graphite'])
    # Five blackened rivets with a drawn seat. The exposed outer shoulder
    # of the seat catches the return at an oblique angle.
    for t,dx,r in [(.076,-.00041,.00605),(.259,.00042,.0063),(.472,-.00006,.00597),
                   (.695,-.00028,.00623),(.919,.00049,.00615)]:
        q=joint(t,dx)+.00135*Z
        axis=(joint(t+.001,dx)-joint(t-.001,dx)).cross(X).normalized()
        start=len(b.f)
        b.turn(q,axis,[(r,-.00198),(r*1.03,-.00008),(r,.00026),(.939*r,.00049),
                       (.863*r,.00059),(.71*r,.00056),(.66*r,.00071),
                       (.661*r,.00181),(.632*r,.00244),(.552*r,.00302),
                       (.451*r,.00337),(.317*r,.00356),(.204*r,.00361),
                       (.154*r,.00349),(.144*r,.00314),(.123*r,.00207)],m['graphite'],20)
        for key,first,last in [('cadmium',1,4),('nut',8,10),('recess',13,15)]:
            if m[key] not in b.m:
                b.m.append(m[key])
            for i in range(start+20*first,start+20*last):
                b.ids[i]=b.m.index(m[key])
        b.ids[-1]=b.m.index(m['recess'])
    b.finish(k,'Crown lap',a)


def trim(k,a,m):
    for s in SIDES:
        hood_end(k,a,m,s)
        flashing(k,a,m,s)
        keeper(k,a,m,s)



# Overhead window and docking sight

def oblong(cx,cy,z,w,h,r,n=9):
    """Turned corner of the glazed opening, counterclockwise from the top right."""
    outline=[]
    for j,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for i in range(n+1):
            a=.5*pi*(j+i/n)
            outline.append((cx+sx*(w/2-r)+r*cos(a),cy+sy*(h/2-r)+r*sin(a),z))
    return outline


def overhead(k,a,m):
    """Dished outer seat, bonded edge, recessed UV pane and the factory cross."""
    window=native('Overhead glass')
    frame=native('Overhead frame')
    x,y,_=window.location
    glass=window.data.materials[0]
    fillet=frame.data.materials[0]
    bed,ring=Parts(),Parts()

    def loops(profile):
        return [oblong(x,y,z,w,h,r) for z,w,h,r in profile]
    # Continue down to the sloping canopy beneath the forward end.
    bed.loft(loops([(5.961,.177,.393,.018),(6.033,.209,.436,.021),
            (6.052,.214,.439,.024),(6.059,.207,.434,.021)]),m['graphite'],True,True)
    bed.loft(loops([(6.036,.204,.429,.022),(6.046,.220,.442,.024),
            (6.055,.224,.445,.024),(6.058,.22,.44,.022),
            (6.06,.206,.426,.020)]),m['tape'],True)
    bed.finish(k,'Navigation port seat',a)
    ring.loft(loops([(6.057,.205,.429,.019),(6.060,.205,.427,.020),
            (6.063,.200,.422,.021),(6.065,.192,.414,.018)]),fillet,True)
    ring.loft(loops([(6.062,.193,.415,.019),(6.069,.192,.414,.020),
            (6.089,.188,.406,.021),(6.098,.184,.401,.021),(6.103,.181,.398,.021),
            (6.104,.178,.395,.021),(6.104,.152,.37,.026),
            (6.103,.149,.367,.027),(6.099,.144,.362,.028)]),m['black'],True)
    ring.loft(loops([(6.099,.144,.362,.028),(6.099,.141,.359,.028),
            (6.098,.138,.356,.027),(6.095,.134,.350,.027),(6.093,.131,.347,.027),
            (6.077,.130,.346,.027)]),m['copper'],True)
    ring.loft(loops([(6.081,.133,.349,.026),(6.095,.132,.347,.027),
            (6.095,.125,.341,.027),(6.094,.121,.337,.026),
            (6.089,.119,.335,.026)]),m['recess'],True)
    ring.loft(loops([(6.097,.186,.404,.021),(6.100,.184,.402,.021),
            (6.101,.182,.400,.021)]),m['nut'],True)
    for s in SIDES:
        for dy in [-.165,-.083,-.005,.089,.168]:
            stud(ring,V((x+.082*s,y+dy,6.1038)),Z,m,.0037,dy*48,black=True)
        for dx in [-.041,.041]:
            stud(ring,V((x+dx,y+.191*s,6.1038)),Z,m,.0036,dx*90,black=True)
    ring.finish(k,'Port lips',a,ob=frame)
    uv=Parts()
    uv.loft(loops([(6.075,.122,.337,.027),(6.091,.122,.338,.027),
                   (6.092,.119,.335,.026)]),glass,True,True,False)
    uv.finish(k,'Overhead visor',a,ob=window)
    p=glass.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value=shared._rgba('191E34')
    p.inputs['Metallic'].default_value=.41
    p.inputs['Roughness'].default_value=.105
    p.inputs['Coat Weight'].default_value=.87
    p.inputs['Coat Roughness'].default_value=.058
    p.inputs['Coat Tint'].default_value=(.71,.83,1.,1.)
    for j in range(2):
        sight=native('Docking sight',j)
        sight.data.materials[0]=m['nut']
        sight.location.z=6.0936
        sight.scale=(.995,.58,.33) if j==0 else (.58,1.049,.33)
    # Narrow loose tail of the flange cover, still trapped at the port end.
    lift=Parts()
    rows=[]
    for j in range(17):
        t = j/16
        line=[]
        for i in range(6):
            u=i/5
            px=.639+.049*t+.003*u*t
            py=-1.170-.034*u-.004*t
            z=top(px,py)+.0012+.006*(1-t)**2+.0057*t**4*u
            line.append(V((px,py,z)))
        rows.append(line)
    lift.loft(rows,m['tape'])
    lift.loft([[p,p-.0004*Z,p-.002*X-.001*Z] for p in rows[-1]],m['pale'])
    lift.finish(k,'Tucked foil tail',a)


def sight(k,m):
    """Stay entirely below the existing target markings."""
    target = native('Docking target')
    tie = Parts()
    # The factory trusses originate just below the disc. Capture all four.
    n = V((.582,0,.49)).normalized()
    foot = V((.764,0,6.052))-V(base.TARGET)
    for s in SIDES:
        for h in SIDES:
            p=V((h*.175,s*.175,-.013))
            q=V((-.284,s*.396,-.59) if h>0 else (-.319,s*.177,-.461))
            shaft = (q-p).normalized()
            root = p+shaft*((foot-p).dot(n)/shaft.dot(n))
            tie.turn(root,n,[(.042,-.023),(.043,.002),(.039,.008),(.028,.012)],m['nut'])
            tie.turn(root,-shaft,[(.023,.005),(.024,.037),(.019,.047)],m['graphite'])
            for side in SIDES:
                stud(tie,root+Y*(side*.033)+n*.007,n,m,.004,root.x,full=False)
            tie.turn(p,Z,[(.018,-.018),(.020,-.011),(.020,.008)],m['nut'])
            tie.turn(p,shaft,[(.0185,.005),(.020,.036),(.017,.043)],m['alloy'])
        box(tie,V((0,s*.175,-.012)),.177*X,.008*Y,.0075*Z,m['nut'])
        box(tie,V((s*.175,0,-.010)),.005*X,.177*Y,.005*Z,m['graphite'])
    tie.turn(O,Z,[(.038,-.018),(.050,-.012),(.050,-.004)],m['nut'],24)
    tie.turn(O,Z,[(.014,-.024),(.018,-.017)],m['alloy'],6)
    tie.turn(O,Z,[(.259,-.005),(.260,-.010),(.267,-.010),
             (.269,-.008),(.269,-.0051)],m['dural'],80,caps=False)
    tie.finish(k,'Sight carriage',target)
    for j in range(5):
        k._bevel(native('Dock target',j),.001)



# Crossed VHF elements and caged S-band aerials

def pearl(k,name,i,point,rad,m):
    ob = native(name,i)
    # Use the existing end ball as a close, rounded termination.
    b=Parts()
    b.turn(point,Z,[(rad*cos(v*pi/12),rad*sin(v*pi/12)) for v in range(-5,6)],m,20)
    b.finish(k,name+' ceramic',ob.parent,ob=ob)


def vhf(k,a,m,i,s):
    """Crossed elements with slender folded conductors from the ceramic head."""
    q = V((s*.85,.71,5.844))
    v = V((s*.68,0,.73)).normalized()
    tip = q+.656*v
    boot,h = Parts(),Parts()
    boot.turn(q,v,[(.046,.38),(.049,.386),(.049,.412),(.057,.417),(.057,.424),
                   (.055,.43),(.039,.439),(.039,.467),(.034,.476)],m['graphite'],24)
    boot.turn(q,v,[(.043,.438),(.044,.44),(.044,.46),(.035,.466)],m['alloy'],8,smooth=False)
    boot.turn(q,v,[(.046,.349),(.05,.350),(.051,.363),(.051,.372)],m['copper'])
    boot.turn(tip,v,[(.025,-.080),(.031,-.073),(.031,-.04),(.043,-.03),
                     (.043,-.018),(.036,-.016),(.036,.014),(.022,.025)],m['pale'],20)
    boot.turn(tip,v,[(.037,-.016),(.037,-.010)],m['graphite'])
    replace_rod(k,native('VHF boom',i),q+.42*v,q+.673*v,.027,m['end'],20,.019)
    for l,e in enumerate((Y,V((v.z,0,-v.x)))):
        idx = i*2+l
        cross = Parts()
        for j,sign in enumerate(SIDES):
            d = e*sign
            edge = tip+d*.362
            cross.turn(tip,d,[(.0051,.015),(.0045,.087),(.0036,.194),(.00285,.357)],
                       m['graphite'],12)
            h.turn(tip,d,[(.011,.031),(.011,.037),(.0076,.055),(.0076,.065),
                          (.0057,.073)],m['alloy'])
            h.turn(tip,d,[(.0051,.067),(.0052,.075)],m['recess'])
            h.turn(edge,d,[(.0034,-.034),(.0041,-.029),(.0048,-.017),(.0061,-.014),
                           (.0062,-.007)],m['nut'])
            h.turn(edge,d,[(.0055,-.017),(.0055,-.013)],m['pale'])
            # A short dielectric shoulder stands proud of the crimp.
            h.turn(edge,d,[(.0051,-.022),(.00598,-.021),(.00617,-.0185),(.0059,-.0161)],
                   m['cadmium'])
            h.turn(edge,d,[(.00566,-.0109),(.00775,-.0105),(.00847,-.0085),
                           (.00824,-.0077)],m['graphite'])
            pearl(k,'Aerial tip',idx*2+j,edge,.0118,m['bead'])
            # Curve back to the base and leave the straight, bright-tipped rods exposed.
            h.tube(flex([tip+d*.14,tip+d*.153-v*.047,tip+d*.134-v*.103,
                   tip+d*.084-v*.139,tip+d*.029-v*.164],4),.00198,m['nut'],8)
        cross.finish(k,'Loaded dipole %d'%idx,a,ob=native('VHF crossed rod',idx))
    boot.finish(k,'VHF fittings %d'%i,a)
    h.turn(tip,v,[(.027,-.175),(.033,-.170),(.033,-.153),(.025,-.15)],m['alloy'])
    h.finish(k,'VHF tails %d'%i,a)


def omni(k,a,m,i,s):
    """LOOK 17. The central whip extends through the apex of the wire cone."""
    b = V((s*.68,.93,5.936))
    tip = V((s*1.685,1.241,6.595))
    v = (tip-b).normalized()
    center,hub = tip-.37*v,tip-.102*v
    u = v.orthogonal().normalized()
    w = v.cross(u)
    replace_rod(k,native('Omni stem',i),b,hub,.0096,m['antenna'],16,.0058)
    pearl(k,'Omni tip',i,tip,.0118,m['ball'])
    shaft = Parts()
    shaft.turn(hub,v,[(.006,-.018),(.0105,-.014),(.011,-.002),(.009,.008),
                     (.006,.013),(.004,.019)],m['alloy'])
    shaft.rod(hub,tip,.0035,m['nut'],12,.0027)
    shaft.turn(tip,v,[(.0035,-.030),(.0048,-.027),(.0048,-.020),(.0068,-.016),
                      (.0072,-.012),(.0071,-.008)],m['graphite'])
    shaft.turn(tip,v,[(.00466,-.025),(.0054,-.0245),(.00537,-.021),(.0047,-.0205)],m['cadmium'])
    shaft.turn(tip,v,[(.0071,-.0135),(.0087,-.013),(.0094,-.0105),(.0094,-.008),
                      (.0091,-.0069)],m['alloy'])
    shaft.turn(center,v,[(.007,-.10),(.009,-.097),(.009,-.079),(.008,-.075)],m['nut'])
    shaft.turn(center,v,[(.007,.115),(.0086,.118),(.0086,.125)],m['pale'])
    shaft.turn(b,v,[(.029,.167),(.026,.234),(.021,.267),(.013,.278)],m['black'])
    shaft.turn(b,v,[(.026,.241),(.025,.260)],m['alloy'])
    shaft.finish(k,'Omni head %d'%i,a)
    # Eight taut wires with a slightly sprung, almost polygonal hoop.
    nodes=[]
    for j in range(CAGE_WIRES):
        angle = j*tau/CAGE_WIRES+.217*s
        r = .108+.00095*sin(8.3*j+s)
        nodes.append(center+(u*cos(angle)+w*sin(angle))*r+v*.0011*sin(j*3.1+.24))
    points = []
    for j,p in enumerate(nodes):
        nxt=nodes[(j+1)%len(nodes)]
        points.extend([p,p.lerp(nxt,.11)+.0012*(p-center).normalized(),
                       p.lerp(nxt,.88)+.001*(nxt-center).normalized()])
    cu=native('Omni loop',i).data
    cu.bevel_depth=.00158
    cu.materials[0]=m['hoop']
    sp = cu.splines[0]
    sp.points.add(len(points)-len(sp.points))
    sp.points.foreach_set('co',[val for pt in points for val in (*pt,1.)])
    ties = Parts()
    for j,p in enumerate(nodes):
        q = hub+.0072*(p-center).normalized()
        # Preserve all six original factory wires and extend this cage to eight.
        if j<FACTORY_WIRES:
            replace_rod(k,native('Omni wire',i*FACTORY_WIRES+j),p,q,.00112,m['strand'],8,.00103)
        else:
            ties.rod(p,q,.00112,m['strand'],8,.00103)
        d=(q-p).normalized()
        ties.turn(p,d,[(.0023,-.00085),(.00245,.004),(.0019,.009)],m['cadmium' if j%3==0 else 'alloy'],8)
        ties.turn(q,d,[(.002,-.014),(.0026,-.006),(.0026,0)],m['graphite'],8)
    ties.finish(k,'Cone lashings %d'%i,a)


def aerials(k,a,m):
    for i,s in enumerate(SIDES):
        vhf(k,a,m,i,s)
        omni(k,a,m,i,s)



# Rendezvous radar and steerable S-band reflector

def skin_height(x,y):
    for j in range(len(ARCH)-1):
        if y>=ARCH[j+1][1]:
            break
    t=(y-ARCH[j][1])/(ARCH[j+1][1]-ARCH[j][1])
    return cowl(1 if x>0 else -1,j,t,abs(x)/ledge(j,t).x).z


def socket_at_hood(b,m,q,tip,r):
    """Seat where the tube crosses the changing curvature of the arch."""
    d=(tip-q).normalized()
    c=q.copy()
    for _ in range(12):
        c+=d*(skin_height(c.x,c.y)-c.z)
    n=V((skin_height(c.x-.003,c.y)-skin_height(c.x+.003,c.y),
         skin_height(c.x,c.y-.003)-skin_height(c.x,c.y+.003),.006)).normalized()
    u=Y.cross(n).normalized()
    v=n.cross(u)
    # Tapered flange presses through the skin. Rake stretches the opening along the shaft.
    stretch=min(1.57,1/max(.2,d.dot(n)))
    width = r+.013
    rings=[]
    for w,h in [(width,-.011),(width,.0015),(width-.0018,.0034),
                (width-.0035,.0041),(r+.005,.006),(r-.003,.009)]:
        ring=[]
        for i in range(36):
            p=c+(cos(i*tau/36)*u+stretch*sin(i*tau/36)*v)*w
            p.z=skin_height(p.x,p.y)
            ring.append(p+n*h)
        rings.append(ring)
    b.loft(rings,m['nut'],True,True)
    b.turn(c,d,[(r+.010,-.008),(r+.010,.006),(r+.006,.018),
                (r+.005,.047),(r+.002,.050)],m['black'],24)
    b.turn(c,d,[(r+.0044,.025),(r+.0059,.027),(r+.0059,.036),
                (r+.0048,.038)],m['graphite'],20)
    for s in SIDES:
        center=c+s*u*(r+.0068)
        center.z=skin_height(center.x,center.y)
        stud(b,center+n*.005,n,m,.0037,1.78*s,black=True,full=False)


def fork(k,a,m):
    """Clear the swept bowl at -69 degrees. The two bearings stay on the native X axis."""
    p = V(base.RADAR)
    bearings, joints = Parts(), Parts()
    replace_rod(k,native('Radar hinge'),p-X*.181,p+X*.181,.0205,m['alloy'])
    for i,s in enumerate(SIDES):
        foot = V((s*YOKE_X,-2.023,5.638))
        rear = V((s*TRIPOD_X,-1.349,5.937))
        head = p+V((s*.149,.346,-.029))
        support = p+V((s*.149,.420,-.029))
        pin = p+X*(s*.149)
        replace_rod(k,native('Radar yoke',i),foot,head,.019,m['truss'],20,.021)
        replace_rod(k,native('Radar tripod',i),rear,support,.0225,m['truss'],20,.0185)
        bearings.rod(pin,support,.022,m['graphite'])
        bearings.rod(pin+Y*.077,support+Z*.002,.025,m['black'])
        bearings.turn(pin,s*X,[(.029,-.043),(.032,-.034),(.032,.018),(.031,.022),
                               (.031,.026),(.031,.035),(.024,.042)],m['graphite'],24)
        bearings.turn(pin,s*X,[(.032,.017),(.033,.018),(.033,.021),(.031,.024)],m['nut'])
        bearings.turn(pin,s*X,[(.022,.041),(.022,.045),(.018,.049)],m['black'])
        bearings.turn(pin,s*X,[(.011,.048),(.011,.053)],m['alloy'],6)
        for q,tip,r in [(foot,head,.019),(rear,support,.023)]:
            d = (tip-q).normalized()
            socket_at_hood(joints,m,q,tip,r)
            joints.turn(tip,d,[(.022,-.081),(.031,-.043),(.031,.015),(.023,.034)],m['black'])
            joints.turn(tip,s*X,[(.012,.027),(.012,.037)],m['alloy'],6)
        # Coax socket near the azimuth bracket.
        joints.turn(head,Y,[(.029,-.034),(.030,.030),(.024,.045)],m['black'])
        joints.rod(head,head+Z*.036,.016,m['graphite'])
        joints.rod(pin,pin+X*s*.02+Z*.029,.013,m['graphite'])
    bearings.rod(p+V((-.14,.405,-.022)),p+V((.14,.405,-.022)),.024,m['graphite'])
    bearings.finish(k,'Elevation bearings',a)
    joints.finish(k,'Trunnion shoes',a)


def drive(k,m,i,d):
    if i==0:
        housing = [(.073,-.142),(.096,-.108),(.098,-.034),(.104,-.017),(.096,d-.017),(.079,d-.002)]
        cap = [(.051,-.175),(.078,-.166),(.078,-.137),(.067,-.125)]
    else:
        housing = [(.051,-.055),(.064,-.045),(.064,-.011),(.078,.003),(.076,d-.003)]
        cap = [(.045,-.090),(.056,-.082),(.056,-.055),(.046,-.047)]
    barrel(k,native('Gimbal',i),housing,m['graphite' if i==0 else 'recess'],36)
    barrel(k,native('Elbow',i),cap,m['black'],24)


def reflector(k,m,i):
    rr = i==0
    root = base.obj(base.DISH) if rr else native('Steerable S-band')
    r,d = RADII[i], FACE_OFFSET[i]
    label = 'Rendezvous' if rr else 'S band'
    # The optical axis is local Z. Front and back have separate finishes.
    face, rim, ribs = Parts(), Parts(), Parts()
    depth = .067
    def height(rad):
        return d+depth*(rad/r)**2
    active = m['radome' if rr else 'black']
    back = m['graphite' if rr else 'recess']
    sections = [(r*j/19,height(r*j/19)) for j in range(2,20)]
    # Traverse from the outside toward the feed for outward facing normals.
    face.turn(O,Z,sections[::-1],active,96,caps=False)
    face.turn(O,Z,[(u,v-.0038) for u,v in sections],back,96,caps=False)
    face.finish(k,label+' reflector',root,ob=native('Reflector',i))
    rim.turn(O,Z,[(r-.008,d+.059),(r-.001,d+.061),(r,d+.062),
                  (r,d+.0675),(r-.0015,d+.069),(r-.005,d+.068),(r-.006,d+.064)],
             m['alloy' if rr else 'graphite'],96,caps=False)
    rim.turn(O,Z,[(r-.002,d+.0676),(r-.0025,d+.0694),(r-.004,d+.0695),(r-.005,d+.067)],
             m['pale' if rr else 'alloy'],96,caps=False)
    rim.finish(k,label+' wired rim',root,ob=native('Rim',i))
    for j in range(RIB_COUNTS[i]):
        ang = tau*j/RIB_COUNTS[i]+pi/2
        e = V((cos(ang),sin(ang),0))
        rows = []
        for l in range(10):
            rad = .085+(r-.092)*l/9
            p = rad*e+(height(rad)-.003)*Z
            w = .0095-.004*l/9
            rows.append([p+w*b*Z.cross(e)+c*Z*w*.68 for b,c in
                         ((-1,0),(-.53,-.83),(.48,-.84),(1,0))])
        ribs.loft(rows,m['graphite'],caps=True)
    ribs.finish(k,label+' rear ribs',root)
    # Connect both drive housings behind their bowls.
    drive(k,m,i,d)
    barrel(k,native('Feed',i),[(.029,d+.112),(.039,d+.135),(.036,d+.189),
            (.041,d+.201),(.041,d+.219),(.034,d+.231)],m['graphite'])
    barrel(k,native('Collector',i),[(.045,d+.106),(.049,d+.107),(.049,d+.123),
           (.042,d+.128)],m['recess'])
    feed = Parts()
    feed.turn(O,Z,[(.061,d-.007),(.062,d+.005),(.058,d+.010),(.035,d+.019)],m['graphite'],28)
    feed.turn(O,Z,[(.028,d+.018),(.023,d+.034),(.018,d+.048)],m['recess'])
    feed.turn(O,Z,[(.039,d+.187),(.041,d+.19),(.041,d+.196)],m['nut'])
    feed.turn(O,Z,[(.021,d+.230),(.020,d+.234)],m['recess'])
    if rr:
        feed.turn(O,Z,[(.097,-.065),(.100,-.063),(.100,-.05)],m['nut'],32)
    for j in range(FEED_LEGS):
        ang=tau*j/FEED_LEGS+pi/2
        ray=V((cos(ang),sin(ang),0))
        p=.85*r*ray+Z*height(.85*r)
        q=.026*ray+Z*(d+.203)
        n=(Z-.382*ray).normalized()
        e=(q-p).normalized()
        replace_rod(k,native('Feed leg',i*FEED_LEGS+j),p,q,.008,m['recess'],12,.006)
        feed.turn(p,n,[(.014,-.002),(.016,.003),(.016,.006),(.012,.013)],m['graphite'])
        feed.turn(p,e,[(.010,.003),(.010,.034),(.008,.037)],m['black'])
        feed.turn(q,e,[(.009,-.035),(.0105,-.026),(.0105,-.007)],m['recess'])
    feed.finish(k,label+' feed sockets',root)


def dishes(k,a,m):
    m['truss']=k.mat('Anodized struts','3D3B38',.54,.295,noise=26,bump=.00009)
    fork(k,a,m)
    m['radome']=k.mat('Radar face','E6E1D3',.11,.49,noise=63,bump=.00004)
    for i in range(len(RADII)):
        reflector(k,m,i)


def tile_tray(k,a,m,c):
    # The small tiled face just inboard of the elbow is visible in LOOK 14.
    b=Parts()
    n = V((.257,-.966,-.048)).normalized()
    h = Z.cross(n).normalized()
    u = h*cos(.312)+n.cross(h)*sin(.312)
    v = n.cross(u)
    p = c+V((.074,-.123,-.045))
    box(b,p,u*.107,v*.077,n*.009,m['graphite'])
    box(b,p+n*.009,u*.104,v*.074,n*.0016,m['nut'])
    box(b,p-.024*n,u*.061,v*.043,n*.022,m['graphite'])
    tiles = [k.mat('Optical tile %d'%i,color,.62,.25+i*.035) for i,color in
             enumerate(('ADBFC3','BCCACC','D1D8D1'))]
    for j in range(3):
        for i in range(4):
            t = p+(j-1)*.047*v+(i-1.5)*.049*u+n*.0125
            box(b,t,u*.023,v*.022,n*.0025,tiles[(j*2+i*i+j*i)%3])
    b.finish(k,'Thermal tile tray',a,bevel=.00082)


def comms(k,a,m):
    # Aft of the steerable reflector. The transverse motor sits on the wrapped mast.
    motor = V(base.SBAND)+V((.132,.071,-.063))
    mast = V((-1.672,-.061,6.056))
    joint = native('Steerable joint')
    replace_rod(k,joint,mast,motor,.068,m['black'],24,.078)
    flange=Parts()
    flange.turn(motor,Y,[(.073,-.088),(.100,-.083),(.109,-.074),
                (.110,.070),(.106,.079),(.079,.085),(.064,.088)],m['graphite'],36)
    flange.finish(k,'Tilt gearbox',a,ob=native('S-band elbow'))
    for j in range(ELBOW_BANDS):
        b=Parts()
        b.turn(motor+Y*(.021*(j-3)),Y,[(.109,-.006),(.114,-.004),(.115,-.003),
               (.115,.003),(.113,.005),(.109,.006)],m['dural' if j!=1 else 'nut'],36,caps=False)
        b.finish(k,'Tilt motor band',a,ob=native('Elbow band',j))
    clips=Parts()
    clips.turn(motor,Y,[(.052,.087),(.052,.093),(.034,.106)],m['black'])
    clips.turn(motor,Y,[(.041,-.098),(.078,-.093),(.079,-.086)],m['alloy'])
    for j,(p,q,r) in enumerate(((V((-.846,-.045,5.763)),mast,.065),
                               (V((-1.087,-.824,5.66)),V((-1.594,-.059,6.03)),.034))):
        n=(q-p).normalized()
        for dist in ([.275,.769] if j==0 else [.125,.84]):
            c=p+dist*n
            clips.turn(c,n,[(r-.002,-.016),(r+.005,-.013),(r+.006,.008),
                          (r+.005,.012),(r,.013)],m['nut'])
            clips.turn(c,n,[(r+.006,-.007),(r+.0069,-.006),
                          (r+.0069,.002)],m['alloy' if j else 'pale'])
    clips.finish(k,'Mast pressure bands',a)
    tile_tray(k,a,m,motor)



# Restrained cables and service loops

def leads(k,a,m):
    """Fixed loom from the roof up the port leg into the back of the stationary yoke."""
    b=Parts()
    p = V((TRIPOD_X,-1.349,5.937))
    h = V(base.RADAR)+V((.149,.420,-.029))
    d = (h-p).normalized()
    u = (X-X.dot(d)*d).normalized()
    v = d.cross(u)
    t0,t1,t2 = .284,.55,.783
    def q(t):
        return p.lerp(h,t)
    line = [q(.066)+.036*u,q(.17)+.037*u,q(t0)+.030*u,
            q(.385)+.033*u+.002*v,q(t1)+.029*u,q(.66)+.033*u+.001*v,
            q(t2)+.028*u,q(.93)+.03*u,q(.993)+.037*u,
            h+.053*u+.027*d,h+.029*u+.051*d,h-.006*u+.044*d,h-.012*u+.02*d]
    b.tube(flex(line),.0065,m['wire'])
    b.turn(q(.163)+.037*u,d,[(.012,-.031),(.015,-.018),(.015,.002),(.011,.007),(.01,.014)],
           m['black'],16)
    for j,t in enumerate((t0,t1,t2)):
        c = q(t)
        r = .025-.003*t
        b.turn(c,d,[(r,-.008), (r+.0025,-.007),(r+.0025,.007),(r,.008)],
               m['nut' if j==1 else 'alloy'])
        b.turn(c+.029*u,d,[(.0095,-.008),(.0097,.007)],m['alloy'])
        box(b,c+.026*u,.006*u,.011*v,.006*d,m['graphite'])
    b.turn(h+.04*d,d,[(.013,-.002),(.013,.004),(.012,.011)],m['nut'])
    b.finish(k,'Fixed RF run',a)


def harness(k, a, m):
    rr = V(base.RADAR)
    sb = V(base.SBAND)
    cables = Parts()
    for s in SIDES:
        points = [rr+V((s*.143,.006,0)),rr+V((s*.19,.032,.018)),
                  rr+V((s*.209,.091,.067 if s>0 else .039)),
                  rr+V((s*.195,.196,.069)),rr+V((s*.157,.25,.042)),
                  rr+V((s*.15,.348,0))]
        path = flex(points)
        cables.tube(path,.008 if s>0 else .0065,m['wire'])
        for j in [0,20,24]:
            cables.turn(path[j],path[j+1]-path[j],[(.011,-.005),(.012,0),(.012,.008)],m['alloy'])
        cables.rod(path[20],rr+V((s*.149,.250,-.016)),.0085,m['graphite'])
        cables.turn(rr+V((s*.149,.25,-.016)),Y,[(.027,-.012),(.028,.004),(.026,.012)],m['nut'])
    path = flex([sb+V((.109,.092,.004)),(-1.795,.021,6.199),(-1.735,.102,6.22),
                 (-1.652,.09,6.147),(-1.575,.011,6.061),(-1.505,-.016,6.036)])
    cables.tube(path,.010,m['wire'])
    for j in [1,20,24]:
        cables.turn(path[j],path[j+1]-path[j],[(.014,-.008),(.014,.008)],m['alloy'])
    cables.rod(path[20],(-1.578,-.05,6.036),.014,m['graphite'])
    cables.finish(k,'Gimbal returns',a)



# Build the ROOF collection

def build():
    """Extend the shared ascent hardware. Called once by out/build.py."""
    k = base.kit('ROOF')
    a = base.obj('BASE_Ascent')
    m = palette(k)
    surface(k,m)
    rolled_stock(k,m)
    roof(k,a,m)
    tunnel_corner(k,a,m)
    hood(k,a,m)
    dishes(k,a,m)
    aerials(k,a,m)
    comms(k,a,m)
    overhead(k,a,m)
    sight(k,m)
    trim(k,a,m)
    bond(k,a,m)
    corner_lap(k,a,m)
    crown_fold(k,a,m)
    leads(k,a,m)
    harness(k,a,m)
