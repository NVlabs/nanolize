"""TERN | Keel group, assembled by build() below.

All dimensions are in metres. The local X coordinate is ship X. Mesh.finish
adds base.Y0 after it sets the local mesh origin. The only exception is the
linked plate set in corner_locks(), placed directly on its mounting faces.

Bays have zero-based numbers increasing toward the bow. Bay 02 starts at
ST[2] and goes up to ST[3]. Most of S2 looks at bays 01 through 05 from
positive Y. Each truss segment has two cross frames, its diagonals and two
split collars. Stations, removable cassettes and utilities remain separate.
The bypass loops, test lead and shutters use shape keys and ordinary
object transforms on the shared S2 clock.
All edge work is mesh geometry. No material depends on a camera.
"""
from math import sin, cos, pi, sqrt, exp, atan2
from random import Random
from itertools import product
import bpy
from mathutils import Vector as V
import base
import craft

SEED = 61037
A, B, Y, W, H = base.SPINE_A, base.SPINE_B, base.Y0, base.SPINE_W/2, base.TOP
ST, L, TAIL = base.STATIONS, base.PITCH, base.STERN
N_BAYS = len(ST)-1
C, D = W-.325, H-.32
SIGNS = (-1,1)
CORNERS = tuple(product(SIGNS,repeat=2))
DIRECTIONS = ((1,0),(0,1),(-1,0),(0,-1))  # port, dorsal, starboard, ventral
X, P, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
SUBDIVISIONS = (1/3, 2/3)
TRACK = .93
CART_X = B-6.7
# bay, x from its aft cut, length, centre height, height, depth of hot edge
CASSETTES = ((1,.83,5.2,.13,2.48,1.79), (3,5.66,7.08,.0,2.85,1.77),
             (5,8.66,4.1,-.27,2.15,1.61), (7,7.51,4.67,.22,2.28,1.7),
             (10,.79,6.0,.0,2.85,1.77), (15,5.65,7.16,.3,2.22,1.75))
BARE = (1,5)  # forward panel removed for access
REPAIRS = ((2,0),(4,1),(12,0))
SPARE_CAP = (2,10)
LOOPS = (1,2,3,4,5,10,14)
GRIP_BAYS = (0,1,2,3,4,5,6,7,10,13,14,15)
RUBBED = (1,3,6,8,20)
N_MAINS = 4
POD_SIDES, JET_AXES = SIGNS, CORNERS
BLUED = (0,3)

# Removable insulation, power tray and engine layout.
SKINS = {1:(.493,),3:(.267,.703,1.),5:(.419,),7:(.61,1.),10:(.322,.584,1.),15:(.59,.81,1.)}
PUCKER = {(1,0):(1,-1),(3,1):(-1,1),(3,2):(1,-1),(10,0):(-1,-1)}
SURFACES = {1:('quartz',),3:('silvercloth','quartz','ash'),5:('old',),
            7:('old','flax'),10:('foil','flax','linen'),15:('silvercloth','old','flax')}
STRAP_POSITION = {1:.119,3:.78,5:.41,10:.51}
MANIFOLDS = ((1,-1,.06,1.32),(3,-1,-.17,1.65),(4,1,.33,.82),
             (5,-1,-.13,.76),(6,1,-.04,1.16),(7,1,-.22,.91),
             (10,-1,.02,1.08),(14,-1,.04,.76))
CROSS_FEEDS = ((2,-1,1),(3,1,-1),(4,1,1),(5,-1,-1),(6,1,1),(9,1,-1),(11,1,1))
CHORD_WRAPS = ((0,7.68,11.5,1,'silvercloth'),(1,6.44,8.82,-1,'ash'),
               (2,1.67,4.18,-1,'silvercloth'),(3,1.19,3.61,1,'foil'),
               (3,3.67,5.887,1,'silvercloth'),(4,6.13,8.757,-1,'flax'),
               (5,2.946,7.616,1,'silvercloth'),(7,5.074,8.72,1,'silvercloth'),
               (10,2.924,5.226,-1,'old'),(13,7.24,10.527,1,'foil'))
JUMPERS = ((0,1,1),(1,-1,-1),(2,-1,1),(3,-1,-1),(4,1,-1),(5,-1,1),(13,1,-1))
GUARDS = ((0,3.693,11.79),(1,4.127,10.103),(2,1.304,6.421),(2,6.861,9.464),
          (3,6.477,12.73),(4,.831,5.661),(4,8.621,11.874),(5,3.87,9.41),
          (7,1.795,10.392),(9,3.134,10.307),(12,4.21,12.261),(13,1.336,10.08),(14,4.246,10.756))
DEFLECTORS = ((1,2.14,1,2.26),(2,5.83,-1,2.83),(3,1.19,-1,2.056),
              (4,7.179,1,1.413),(5,5.129,-1,3.411),(10,2.148,1,1.982))
ENGINE_PCD = 6.088
SWIVEL = 6.58
SUPPORT = 8.425
POD_X = 8.75

PAL = {}
COL = None


def materials():
    def stock(id,col,metal,rough,scale=0):
        m = bpy.data.materials.new('SPINE_'+id)
        m.use_nodes = True
        p = craft.principled(m)
        p.inputs['Base Color'].default_value = m.diffuse_color = (*col,1)
        p.inputs['Metallic'].default_value = metal
        p.inputs['Roughness'].default_value = rough
        if scale:
            craft.vary(m, hue=.012, value=.185, rough=.19, scale=scale, seed=.72)
        PAL[id] = m
    stock('anodise',(.36,.375,.395),.58,.41,1.4)
    stock('silicon',(.52,.51,.475),.33,.39,1.1)
    stock('nickel',(.43,.445,.452),.8,.29,2.)
    stock('casting',(.225,.25,.27),.61,.46,1.9)
    stock('new',(.104,.133,.155),.55,.33,2.)
    stock('stainless',(.517,.511,.491),.84,.158,2.)
    stock('keel',(.07,.078,.086),.52,.48,1.)
    stock('graphite',(.024,.029,.036),.23,.62)
    stock('flax',(.345,.338,.311),.38,.49,1.65)
    stock('silvercloth',(.294,.319,.331),.61,.43,2.2)
    stock('quartz',(.241,.235,.226),.49,.43,1.8)
    stock('ash',(.222,.233,.243),.56,.37,1.46)
    stock('warm',(.284,.241,.193),.62,.42,1.87)
    stock('spare',(.18,.216,.245),.63,.36,1.51)
    stock('dull',(.239,.257,.277),.61,.39,1.2)
    stock('glazed',(.329,.301,.257),.69,.32,1.42)
    stock('ceramic',(.394,.394,.355),.34,.42,1.2)
    stock('webbing',(.098,.084,.068),.24,.56,2.2)
    stock('sateen',(.176,.194,.203),.69,.32,1.3)
    stock('linen',(.584,.556,.493),.13,.62,2.)
    stock('old',(.38,.333,.27),.21,.59,1.1)
    stock('foil',(.364,.332,.376),.79,.38,1.75)
    stock('tourniquet',(.416,.203,.049),.72,.33)
    stock('gold',(.62,.365,.095),.42,.38)
    stock('hose',(.121,.117,.108),.22,.53)
    stock('blue',(.062,.102,.147),.24,.51)
    stock('carbon',(.063,.054,.05),.51,.54,1.6)
    stock('burnish',(.154,.175,.289),.73,.28,2.)

    for name in ('flax','linen','old','silvercloth','foil','quartz','ash','sateen'):
        fine_folds(PAL[name],name in ('silvercloth','foil','sateen','ash'))
    for name in ('anodise','silicon','casting','new','nickel','keel','carbon','spare','warm','dull','glazed'):
        mill_finish(PAL[name],name in ('anodise','silicon','dull','spare','warm'))


def fine_folds(m,foil):
    # The film and the protective fabric cover have different memory. Use a
    # shallow, broken crease field on the foil, lower relief on the textile.
    nt = m.node_tree
    N,L = nt.nodes,nt.links
    tc = N.new('ShaderNodeTexCoord')
    tex = N.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = 3.23 if foil else 4.08
    tex.inputs['Detail'].default_value = 2.6
    tex.inputs['Distortion'].default_value = .29
    tex.inputs['Roughness'].default_value = .61
    L.new(tc.outputs['Object'],tex.inputs['Vector'])
    crinkle = N.new('ShaderNodeMath')
    crinkle.operation = 'PINGPONG'
    crinkle.inputs[1].default_value = .168
    L.new(tex.outputs['Fac'],crinkle.inputs[0])
    bump = N.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .71 if foil else .58
    bump.inputs['Distance'].default_value = .229 if foil else .149
    L.new(crinkle.outputs[0],bump.inputs['Height'])
    L.new(bump.outputs[0],craft.principled(m).inputs['Normal'])


def mill_finish(m,rolled):
    # Longitudinal polishing under the anodisation. Individual islands represent
    # separate alloy batches. Avoid scene-wide masks and direction-of-gravity effects.
    nt = m.node_tree
    N,L = nt.nodes,nt.links
    p = craft.principled(m)
    pos = N.new('ShaderNodeTexCoord')
    scale = N.new('ShaderNodeVectorMath')
    scale.operation = 'MULTIPLY'
    scale.inputs[1].default_value = (.25,5.4,6.7) if rolled else (1.9,2.56,2.25)
    L.new(pos.outputs['Object'],scale.inputs[0])
    tex = N.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = 2.7
    tex.inputs['Detail'].default_value = 3.3
    L.new(scale.outputs[0],tex.inputs[0])
    geo = N.new('ShaderNodeNewGeometry')
    fac = N.new('ShaderNodeMath')
    fac.operation = 'MULTIPLY_ADD'
    L.new(geo.outputs['Random Per Island'],fac.inputs[0])
    fac.inputs[1].default_value = .224
    L.new(tex.outputs['Fac'],fac.inputs[2])
    mod = N.new('ShaderNodeMath')
    mod.operation = 'ADD'
    mod.inputs[1].default_value = .374
    L.new(fac.outputs[0],mod.inputs[0])
    out = N.new('ShaderNodeMixRGB')
    out.blend_type = 'MULTIPLY'
    out.inputs[0].default_value = .785
    L.new(p.inputs['Base Color'].links[0].from_socket,out.inputs[1])
    L.new(mod.outputs[0],out.inputs[2])
    if rolled:
        # Alloy discolours at the ends of extrusions under the slide-in collars.
        # The exposed belt has a broken edge left by the removed joining jig.
        def op(code,a,b,c=None):
            node = N.new('ShaderNodeMath')
            node.operation = code
            for j,x in enumerate((a,b,c)):
                if x is None: continue
                if isinstance(x,(int,float)): node.inputs[j].default_value=x
                else: L.new(x,node.inputs[j])
            return node.outputs[0]
        split = N.new('ShaderNodeSeparateXYZ')
        L.new(geo.outputs['Position'],split.inputs[0])
        x = op('SUBTRACT',split.outputs['X'],A)
        dx = op('PINGPONG',x,base.PITCH/2)
        width = op('MULTIPLY_ADD',tex.outputs['Fac'],.56,.53)
        mask = op('MULTIPLY_ADD',op('SUBTRACT',width,dx),4.1,.3)
        mask.node.use_clamp = True
        dark = N.new('ShaderNodeMixRGB')
        dark.blend_type = 'MULTIPLY'
        L.new(mask,dark.inputs[0])
        L.new(out.outputs[0],dark.inputs[1])
        dark.inputs[2].default_value = (.428,.398,.346,1)
        out = dark
    L.new(out.outputs[0],p.inputs['Base Color'])

# One bevel template. For each of eight corners, one vertex rests in each
# adjoining face. Positive winding is precomputed once, including the short chamfers.

def _box_template():
    cs = tuple(product(SIGNS,repeat=3))
    pts = []
    for s in cs:
        for j in range(3):
            pts.append((s,tuple(float(j!=k)*s[k] for k in range(3))))
    def id(c,j):
        return 3*cs.index(tuple(c))+j
    faces = []
    def face(indices):
        p,q,r = [V(pts[i][0])-.1*V(pts[i][1]) for i in indices[:3]]
        faces.append(indices if ((q-p).cross(r-q)).dot(p)>0 else indices[::-1])
    for j in range(3):
        for a in SIGNS:
            c = [c for c in cs if c[j]==a]
            face([id(c[k],j) for k in (0,1,3,2)])
        for a,b in CORNERS:
            k = (j+1)%3
            c,d = [c for c in cs if c[j]==a and c[k]==b]
            face([id(c,j),id(d,j),id(d,k),id(c,k)])
    for c in cs:
        face([id(c,j) for j in range(3)])
    return pts, faces, cs
BVERT,BFACE,SIMPLE = _box_template()
CUBE = [tuple(i//3 for i in f) for f in BFACE if len(f)==4 and len(set(i//3 for i in f))==4]


def axes(t,ref=None):
    t = V(t).normalized()
    if ref is None:
        ref = Z if abs(t.z)<.94 else P
    v = t.cross(ref).normalized()
    return t,v.cross(t),v

class Mesh:
    """Batch pieces rigidly attached to one assembly, by material."""
    def __init__(self):
        self.p,self.f,self.shader,self.smooth = [],[],[],[]
    def face(self,verts,m,smooth=False):
        self.f.append(verts)
        self.shader.append(m)
        self.smooth.append(smooth)
    def box(self,c,size,m,b=0,ax=None):
        off = len(self.p)
        w,h,d = (s*.5 for s in size)
        if b:
            b = min(w*.91,h*.91,d*.91,b)
            points = ((i*w-a*b,j*h-u*b,k*d-v*b) for (i,j,k),(a,u,v) in BVERT)
        else:
            points = ((i*w,j*h,k*d) for i,j,k in SIMPLE)
        if ax:
            a,u,v = ax
            c = V(c)
            self.p.extend(c+a*i+u*j+v*k for i,j,k in points)
        else:
            x,y,z = c
            self.p.extend((x+i,y+j,z+k) for i,j,k in points)
        for f in (BFACE if b else CUBE):
            self.face(tuple(off+k for k in f),m)
    def beam(self,a,b,h,d,m,edge=0,ref=None):
        a,b = V(a),V(b)
        self.box((a+b)*.5,((b-a).length,h,d),m,edge,axes(b-a,ref))
    def join(self,off,n,m,smooth):
        for k in range(n):
            a,b = off+k,off+(k+1)%n
            self.face((a,b,b+n,a+n),m,smooth)
    def profile(self,c,axis,stations,n,m,caps=True,smooth=True,phase=0):
        """Signed axial distances, radius, optional finish on interval from previous ring."""
        t,u,v = axes(axis)
        c = V(c)
        radial = [u*cos(phase+i*2*pi/n)+v*sin(phase+i*2*pi/n) for i in range(n)]
        ix = len(self.p)
        for k,(d,r,*other) in enumerate(stations):
            p = c+t*d
            self.p.extend(p+q*r for q in radial)
            if k:
                self.join(ix+(k-1)*n,n,other[0] if other else m,smooth)
        if caps:
            self.face(tuple(reversed(range(ix,ix+n))),m)
            self.face(tuple(range(len(self.p)-n,len(self.p))),m)
    def pin(self,a,b,r,m,n=8,r1=None,smooth=True):
        a,b = V(a),V(b)
        self.profile(a,b-a,((0,r),((b-a).length,r if r1 is None else r1)),n,m,smooth=smooth)
    def hose(self,points,r,m,n=7,steps=3):
        # An interpolating spline swept with a transported cross section
        pp = list(map(V,points))
        ctrl = [2*pp[0]-pp[1],*pp,2*pp[-1]-pp[-2]]
        path = []
        for i in range(1,len(pp)):
            a,b,c,d = ctrl[i-1:i+3]
            for j in range(steps):
                u = j/steps
                path.append(b+.5*u*(c-a+u*(2*a-5*b+4*c-d+u*(3*(b-c)+d-a))))
        path.append(pp[-1])
        u = None
        for i,p in enumerate(path):
            t,u,v = axes(path[min(i+1,len(path)-1)]-path[max(i-1,0)],u)
            self.p.extend(p+r*(u*cos(k*2*pi/n)+v*sin(k*2*pi/n)) for k in range(n))
            if i:
                self.join(len(self.p)-2*n,n,m,True)
    def finish(self,name,origin=(0,0,0)):
        name = 'SPINE_'+name
        me = bpy.data.meshes.new(name)
        o = bpy.data.objects.new(name,me)
        COL.objects.link(o)
        o.location = V(origin)+P*Y
        me.from_pydata([V(p)-V(origin) for p in self.p],[],self.f)
        slots = dict.fromkeys(self.shader)
        for i,k in enumerate(slots):
            me.materials.append(PAL[k])
            slots[k] = i
        me.polygons.foreach_set('material_index',[slots[k] for k in self.shader])
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        return o


def chords():
    for i,(s,t) in enumerate(CORNERS):
        g = Mesh()
        for j,x in enumerate(ST[:-1]):
            cx,y,z = x+L/2,s*C,t*D
            finish = 'anodise'
            if s>0:
                finish = {(1,1):'warm',(2,-1):'spare',(3,1):'dull',(4,1):'spare',
                          (5,-1):'warm',(7,1):'dull',(12,-1):'spare',(14,1):'warm'}.get((j,t),'anodise')
            elif t>0 and j in (2,4,5,12):
                finish = 'dull'
            g.box((cx,y,z),(L-.17,.355,.316),finish,.025)
            # Recess in the extrusion, keeper lips, flash of polished alloy.
            g.box((cx,y+s*.176,z-t*.092),(L-.48,.041,.056),'nickel',.008)
            g.box((cx,y+s*.176,z+t*.012),(L-1.25,.007,.036),'keel')
            if s>0:
                g.box((cx,y+s*.181,z+t*.104),(L-.84,.032,.038),'silicon')
            if t>0:
                g.box((cx,y-s*.099,z+.169),(L-.96,.045,.039),'nickel')
        g.finish('longeron_%d'%i,((A+B)/2,s*C,t*D))


def perimeter(g,x,main):
    for s in SIGNS:
        thin = 'new' if s<0 else 'anodise'
        if s>0 and x in (ST[1]+9.,ST[3]+9.,ST[4]+4.5,ST[7]+9.,ST[13]+9.):
            thin = 'spare' if x>ST[4] else 'glazed'
        g.box((x,s*C,0),(.51 if main else .141,.368 if main else .162,2*D),
              'casting' if main else thin,.017)
        g.box((x,0,s*(D if s>0 else D-.22)),(.51 if main else .156,2*C,.32 if main else .17),
              'casting' if main else 'anodise',.017)
        if not main:
            # The return flange is on the inside, inboard of the braces.
            g.box((x,s*(C-.088),0),(.246,.05,2*D),'new' if s<0 else 'casting')
            if s>0:
                for t in SIGNS:
                    g.box((x,s*(C+.03),1.65*t),(.24,.18,.258),'keel',.012)
                    g.box((x,s*(C+.1),1.65*t),(.12,.08,.224),'anodise')
        else:
            for d in SIGNS:
                g.box((x+.224*d,s*(C+.04),0),(.071,.42,3.5),'anodise')
                g.box((x+.224*d,0,s*(D if s>0 else D-.22)),(.071,4.21,.405),'anodise')


def gusset(g,x,d,t,m):
    """Relieved cheek forging, outer contour returns through a bored eye."""
    # x is the centre of station. Holes sit toward the loaded corner.
    outline = [(.034,-.141),(.512,-.141),(.963,-.141),(1.023,-.075),
               (.99,.109),(.565,.512),(.227,.855),(.034,.855)]
    p = X*x+P*(W-.144)+Z*t*D
    u,v = X*d,-Z*t
    cp = p+.36*u+.218*v
    # Two rings, one lying on each face. Winding for +Y, then reverse if mirrored.
    off = len(g.p)
    for side in (0,.059):
        for j,(a,b) in enumerate(outline):
            q = p+u*a+v*b
            g.p.extend((q+P*side,cp+P*side+(q-cp).normalized()*.128))
    for j in range(8):
        a,b = off+2*j,off+2*((j+1)%8)
        for ids in ((a,a+1,b+1,b),(a+16,b+16,b+17,a+17),(a,b,b+16,a+16),(a+1,a+17,b+17,b+1)):
            g.face(ids if d*t>0 else ids[::-1],m)
    if ST[1]<=x<=ST[6]:
        # Dark recessed bush under the pin head. Shoulder flush with the pad.
        g.pin(cp-.067*P,cp+.045*P,.119,'keel',12)
        g.pin(cp+.042*P,cp+.087*P,.077,'glazed',6,smooth=False)
        g.beam(p+.306*u+.663*v+.061*P,p+.757*u+.224*v+.061*P,.029,.052,'spare',.006,P)
    for q in (p+.77*u+.028*v,p+.139*u+.63*v):
        g.pin(q-.029*P,q+.107*P,.061,'nickel',6,smooth=False)


def face_plate(g,i,cx,s,t):
    """The outermost plane is left true for any mounted equipment."""
    depth = W if s else H
    n = P*s+Z*t
    k = X.cross(n)
    ax = (X,n,k)
    c = X*cx+n*depth
    g.box(c-n*.249,(.72,.381,1.81 if t>=0 else 1.5),'keel',.032,ax)
    occupied = ST[i] in (*base.TANK_X,base.RING[0]) or (
        t>0 and ST[i]==base.ARRAY_FOOT[0]) or (s>0 and ST[i] in (base.SHIELD_FOOT[0],base.REEL_ROOT[0]))
    if occupied:
        g.box(c-n*.081,(.863,.102,1.434),'casting',.023,ax)
        g.box(c-n*.022,(.88,.044,1.503),'anodise',.012,ax)
        return
    g.box(c-n*.12,(.863,.122,1.434),'casting',.023,ax)
    g.box(c-n*.061,(.681,.031,1.164),'graphite',0,ax)
    for a,b in CORNERS:
        p = c+.352*a*X+.611*b*k
        g.pin(p-.075*n,p-.006*n,.058,'nickel',6,smooth=False)
    if s>0 or t>0:
        if i in (2,4,13) and s:
            # Surveyed dot on an enameled disk. Only on alignment stations.
            q = c+k*(.19 if i==4 else -.175)
            g.pin(q-.066*n,q-.022*n,.31,'graphite',20)
            g.pin(q-.028*n,q-.006*n,.248,'ceramic' if i==2 else 'flax',20)
            g.pin(q-.009*n,q,.089,'graphite',14)
            side = -1 if i==4 else 1
            g.box(c+side*.362*k-n*.034,(.513,.05,.232),'anodise',.01,ax)
            for u in (-.171,.117):
                p = c+side*.362*k+u*X
                g.box(p-n*.011,(.072,.019,.097),'keel',0,ax)
        elif i in (1,5,12,15):
            for j in (-1,1):
                p = c+j*.245*k
                g.box(p-.045*n,(.583,.057,.442),'silvercloth',.015,ax)
                g.box(p-.017*n,(.408,.022,.325),'anodise' if j==1 else 'casting',0,ax)
                for b in (-.116,.116):
                    g.box(p-.009*n+X*b,(.059,.015,.144),'graphite',0,ax)
        elif i in (3,10):
            # Dark local isolator with five slanted metal shutters.
            for j in range(5):
                p = c+(j-2)*.146*k
                g.beam(p-.272*X-.043*n,p+.272*X-.043*n,.025,.144,'nickel',0,n*.933+k*.36)
            for d in (-1,1):
                g.box(c-.027*n+k*d*.441,(.541,.05,.08),'old',0,ax)
        else:
            q = c-k*.135
            g.pin(q-.058*n,q-.025*n,.274,'anodise',12)
            g.pin(q-.032*n,q-.007*n,.198,'graphite',12)
            g.box(c+k*.37-n*.034,(.568,.056,.246),'old' if i%4 else 'silicon',.007,ax)
        for a in SIGNS:
            g.box(c+k*(-.491)+X*a*.253-n*.029,(.059,.047,.139),'tourniquet',0,ax)


def stations():
    for i,x in enumerate(ST):
        # The two end bulkheads return into the bay.
        cx = max(A+.47,min(B-.47,x))
        g = Mesh()
        perimeter(g,cx,True)
        for s,t in CORNERS:
            g.box((cx,C*s,D*t),(.845,.562,.527),'casting',.042)
            g.box((cx,C*s,t*(D+.24)),(.452,.52,.103),'keel',.019)
        for s,t in DIRECTIONS:
            face_plate(g,i,cx,s,t)
        for d in SIGNS:
            if i==0 and d==-1 or i==N_BAYS and d==1:
                continue
            # Concentrate the large gussets along the active load path.
            for t in SIGNS:
                if t*d==(-1)**i or i in (4,6,8,9,11,14):
                    gusset(g,cx,d,t,'anodise' if t<0 else 'casting')
        if i==N_BAYS:
            g.box((B-.144,0,0),(.288,4.59,4.16),'casting',.032)
        g.finish('node_%02d'%i,(cx,0,0))


def brace(g,x,i,j):
    s,t = DIRECTIONS[j]
    v = P*s+Z*t
    w = X.cross(v)
    k = (-1)**i
    h = W-.31 if not s else H-.32
    centre = (C+.116 if s else (D+.046 if t>0 else D-.344))*v
    a = X*(x+.51)+centre+w*(k*h)
    b = X*(x+L-.51)+centre-w*(k*h)
    direct = (b-a).normalized()
    ax = axes(direct,v)
    steel = 'new' if (i,j) in REPAIRS else ('silicon' if j==0 else 'anodise' if j==1 else 'casting')
    if j==0 and i in (5,6):
        steel = 'anodise'
    steel = {(1,0):'anodise',(3,0):'dull',(4,0):'glazed',(1,1):'warm',(3,1):'spare',(5,1):'dull',
             (7,0):'glazed',(12,1):'dull',(14,0):'warm'}.get((i,j),steel)
    g.beam(a,b,.157,.215,steel,.021,v)
    if j==0 and i in (1,2,3,4,5,7):
        tie_protection(g,i,a,b,ax)
    if j==0:
        # Channel return, narrow highlight at grazing angles.
        g.beam(a+v*.075-ax[2]*.059,b+v*.075-ax[2]*.059,.02,.039,'casting',0,v)
    for p,q in ((a,b),(b,a)):
        u = (q-p).normalized()
        c = p+u*.632
        g.beam(p,c,.216,.273,'casting',.018,v)
        if j in (0,1):
            g.box(c,(.115,.251,.295),'nickel',.01,ax)
            c = p+.366*u
            g.pin(c+.075*v,c+.15*v,.083,'keel',10)
            g.pin(c+.131*v,c+.16*v,.047,'nickel',6,smooth=False)
    if j==0:
        for f in SUBDIVISIONS:
            p = (x+L*f)*X + centre + ((1-2*f)*L/(L-1.02)*h*k)*w
            g.box(p,(.204,.197,.26),'anodise',.009,ax)
            g.pin(p+.091*v,p+.124*v,.051,'keel',8)


# Reusable pads on the braces, primarily where an EVA route crosses the web.
# The long face gets tucked foil and a pressed seam. The two metal bands
# compress it against the extrusion. Never break the mounting datum.
PADS = {1:((.222,1.134,'sateen'),),2:((.798,1.957,'silvercloth'),),
        3:((.204,1.292,'sateen'),(.904,.612,'ash')),
        4:((.423,1.814,'foil'),),5:((.73,.918,'quartz'),),7:((.257,1.29,'sateen'),)}


def tie_protection(g,i,a,b,ax):
    r = Random(SEED+i*61)
    u,v,w = ax
    for t,l,m in PADS[i]:
        p = a.lerp(b,t)
        sections = max(8,round(l/.079))
        profile = ((.087,-.13),(.108,-.114),(.117,-.064),(.122,.028),(.121,.051),(.105,.061),
                   (.117,.083),(.106,.127),(.084,.14),(-.082,.137),(-.094,.109),(-.092,-.113),(-.067,-.138))
        n=len(profile)
        for k in range(sections+1):
            x = (k/sections-.5)*l
            squeeze = exp(-min(k,sections-k)*.92)
            for j,(y,z) in enumerate(profile):
                pinch = cos(1.12*k+.86*j)*.017+.013*sin(k*1.55-j*.49)
                pinch += r.uniform(-.009,.009)
                g.p.append(p+u*(x+r.uniform(-.012,.012))+v*(y+(pinch-.015*squeeze if y>0 else 0))+w*(z+r.uniform(-.009,.009)))
            if k:
                left=len(g.p)-2*n
                for j in range(n):
                    q,t0 = left+j,left+(j+1)%n
                    g.face((q,t0,t0+n,q+n),'glazed' if j==4 else m,True)
        for d in SIGNS:
            q = p+d*u*(l*.5-.038)
            g.box(q,(.101,.271,.316),'keel' if d<0 else 'casting',.017,ax)
            g.box(q+.002*v,(.049,.277,.321),'nickel' if i!=4 else 'tourniquet',0,ax)
            g.box(q+.144*v,(.126,.049,.109),'glazed',.009,ax)
    # Heel splices with a handled pin and a narrow ring of bare metal.
    for d in SIGNS:
        q = (a if d==1 else b)+u*d*.864
        g.box(q,(.109,.193,.249),'keel',.008,ax)
        g.box(q+u*.104*d,(.055,.17,.231),'nickel',.007,ax)
        g.pin(q+.081*v,q+.132*v,.051,'glazed',6,smooth=False)


def bay(i,x):
    g = Mesh()
    for f in SUBDIVISIONS:
        perimeter(g,x+L*f,False)
    for j in range(len(DIRECTIONS)):
        brace(g,x,i,j)
    for end in (x+.65,x+L-.65):
        for s,t in CORNERS:
            g.box((end,s*C,t*D),(.226,.455,.428),'nickel',.018)
            if s>0:
                g.box((end,s*C,t*D),(.082,.463,.446),'keel')
    if i in (1,2,3,4,5,7,10,12,14):
        # Dark jig pads, a polished weld line and inspection marks beside
        # the load pins. A few of the top-side cutouts have been re-clamped.
        for d,t in CORNERS:
            end = x+(L-.804 if d<0 else .804)
            q = V((end,C,t*D))
            g.box(q,(.092,.385,.377),'carbon',.012)
            g.box(q+X*d*.064,(.039,.376,.355),'nickel')
            if i in (2,3,5,7) or t==d:
                p=q+P*.18+X*d*.218-Z*t*.091
                g.box(p,(.402,.062,.102),'spare')
                for s in SIGNS:
                    r=p+.133*s*X+.029*P
                    g.pin(r,r+.045*P,.041,'nickel',6,smooth=False)
    g.finish('span_%02d'%i,(x+L*.5,0,0))


def landing_pads():
    for key,(x,y,z) in [('life',base.LIFE_ROOT),('payout',base.REEL_ROOT)]:
        s = 1 if y>Y else -1
        g = Mesh()
        if key=='life':
            g.box((x,s*C,0),(.55,.31,D*2),'casting',.032)
            g.box((x,s*(W-.105),0),(1.49,.21,1.42),'keel',.024)
        else:
            for d in SIGNS:
                g.box((x+d*.669,s*(W-.137),0),(.425,.274,1.44),'anodise',.03)
            g.box((x,s*(W-.18),0),(1.714,.21,1.11),'keel',.016)
        g.finish('foot_'+key,(x,y-Y,z))


def rails():
    """Continuous two-track transporter way recessed between the lower flanges."""
    for s in SIGNS:
        g = Mesh()
        for j,x in enumerate(ST[:-1]):
            for h,w,depth,m in [(1.868,.179,.081,'casting'),(1.977,.082,.154,'keel'),(2.083,.193,.078,'nickel')]:
                g.box((x+L/2,s*TRACK,-h),(L-.018,w,depth),m,.011)
            # Running face of hardened strip, sliding keeper and expansion joint.
            g.box((x+L/2,s*TRACK,-2.123),(L-.099,.107,.012),'casting')
            for h in (x+.213,x+L/3,x+2*L/3,x+L-.213):
                g.box((h,s*TRACK,-1.82),(.229,.296,.126),'casting')
            g.box((x+L-.18,s*TRACK,-1.974),(.293,.107,.12),'anodise')
            if j in (1,3,5,8,10,14,15):
                c = V((x+L-1.818,s*TRACK,-1.894))
                g.box(c+P*s*.127,(.449,.175,.191),'new',.017)
                g.box(c+P*s*.212,(.176,.047,.121),'old')
                g.box(c+P*s*.243,(.065,.021,.08),'graphite')
        g.finish('rail_%s'%('port' if s>0 else 'starboard'),((A+B)/2,s*TRACK,-2))
    cart()


def cart():
    g = Mesh()
    # Parallel bogies, a traversing crosshead and a low turntable. It is the work
    # deck which stays slewed at the stop, all four pairs of rollers stay engaged.
    for s in SIGNS:
        c = V((CART_X,s*TRACK,-1.983))
        for side in SIGNS:
            g.box(c+P*side*.176,(2.025,.099,.296),'casting',.016)
            for a in SIGNS:
                q = c+.817*a*X+.179*side*P
                p = q-.077*P*side
                g.pin(p-P*.04,p+P*.04,.074,'nickel',12)
                g.pin(q-.104*P*side,q+.089*P*side,.043,'keel',8)
                g.pin(q+.078*P*side,q+.101*P*side,.028,'anodise',6,smooth=False)
                g.box(q-.125*X*a,(.098,.142,.201),'old')
        g.box(c-Z*.149,(1.618,.429,.027),'keel')
        g.box(c+1.144*X,(.242,.52,.277),'gold' if s<0 else 'casting',.026)
        g.box(c+1.011*X,(.092,.429,.211),'graphite',.012)
        g.box(c+1.239*X,(.373,.224,.216),'nickel',.029)
        g.box(c+1.355*X,(.098,.275,.256),'graphite',.014)
    p = V((CART_X,0,-2.126))
    g.box(p+.051*Z,(.72,1.62,.102),'keel',.022)
    g.pin(p-.027*Z,p+.014*Z,.38,'nickel',24)
    g.finish('cart_runner',p)
    g = Mesh()
    a = .176
    u = X*cos(a)+P*sin(a)
    v = P*cos(a)-X*sin(a)
    ax = (u,v,Z)
    p.z = -2.17
    g.box(p,(2.23,2.357,.042),'casting',.018,ax)
    for s in SIGNS:
        g.box(p+u*1.104*s,(.167,2.381,.077),'old',.018,ax)
        g.box(p+v*1.163*s,(2.365,.061,.071),'nickel',.013,ax)
        # Folding hand rail in its transit detent.
        g.hose([p + v*(s*1.064)+u*du-Z*dz for du,dz in
                [(-.93,.01),(-.869,.037),(-.604,.041),(.731,.041),(.825,.038),(.869,.012)]],.022,'gold',7,3)
        for x in (-.891,.871):
            g.box(p+v*s*1.063+u*x-Z*.029,(.092,.138,.071),'keel',.011,ax)
    for j in range(8):
        q = p+v*(j-3.5)*.23-Z*.022
        g.box(q,(1.965,.191,.033),'anodise' if j!=4 else 'new',.011,ax)
        for sx in SIGNS:
            for x in (.479,.799):
                g.box(q+u*x*sx-.017*Z,(.153,.084,.012),'keel',0,ax)
    # Pair of folded boot loops, binding and a tether hardpoint.
    for s in SIGNS:
        q = p+s*v*.262-.041*Z-u*.197
        g.box(q,(.432,.227,.034),'keel',.01,ax)
        g.box(q+.112*u,(.067,.273,.052),'gold',.009,ax)
    q = p+.96*u-.92*v-.04*Z
    g.pin(q,q-.028*Z,.101,'nickel',14)
    g.pin(q-.022*Z,q-.036*Z,.062,'keel',14)
    g.finish('cart_deck',p)


def service_lines():
    # The port pair carries coolant out and back, with tracing.
    # The starboard pair is the independent electrical trunk.
    rng = Random(SEED+723)
    for s,t in CORNERS:
        g = Mesh()
        y,z = s*(C-.29),t*(D-.214)
        name = ('thermal_' if s>0 else 'power_')+('supply' if t>0 else 'return')
        g.pin((A,y,z),(B,y,z),.099,'nickel' if s>0 else 'hose',10)
        for j,x in enumerate(ST[:-1]):
            r = .042 if s>0 else .058
            dy = -.071*s
            dz = -.157*t if s>0 else -.201*t
            # Electrical trunk seen through openings has a second insulated bus,
            # the thermal trunk has a slack sensor loom held at the bulkheads.
            if s<0:
                g.pin((x+.015,y+dy,z+dz),(x+L-.015,y+dy,z+dz),r,'old' if t>0 else 'casting',8)
            else:
                g.hose([(x+f*L,y+dy+e,z+dz+q*t) for f,e,q in [
                    (.002,0,0),(.16,-.026,rng.uniform(-.081,-.02)),
                    (1/3,0,0),(.55,.017,rng.uniform(.012,.03)),
                    (2/3,0,0),(.78,.011,-.062),(.998,0,0)]],r,'blue' if t>0 else 'hose',6,2)
            # Removable insulation at the loaded ends. Deep sleeve on one line only.
            if j in (1,3,4,7,10,15) or (s<0 and t>0 and j in (2,5)):
                a = x+rng.uniform(.39,1.17)
                b = a+rng.uniform(1.313,3.8)
                g.pin((a,y,z),(b,y,z),.136,'foil' if t<0 else 'old',9)
                for u in (a,b-.069):
                    g.pin((u,y,z),(u+.069,y,z),.149,'tourniquet' if j%2 else 'keel')
            # Insulated saddles on the intermediate frames.
            for f in SUBDIVISIONS:
                c = V((x+f*L,y,z))
                g.box(c+P*.079*s-Z*.052*t,(.098,.354,.382),'casting')
                g.box(c-P*.125*s-Z*.059*t,(.071,.053,.423),'old' if s<0 else 'keel')
            if s>0:
                c = V((x+L-.64,y,z))
                g.pin(c,c+.186*X,.135,'keel')
                g.pin(c-.075*X,c+.009*X,.148,'anodise')
        for x in ST:
            x = min(B-.242,max(A+.242,x))
            g.box((x,y,z-.09*t),(.417,.38,.477),'keel',.026)
            g.box((x,y-s*.172,z-.09*t),(.283,.111,.343),'casting')
            if s<0 and t>0:
                g.box((x,y+.217,z-.131),(.19,.122,.371),'silicon')
        g.finish(name,((A+B)/2,y,z))
    for i in SPARE_CAP:
        capped_branch(i)


def capped_branch(i):
    g = Mesh()
    x = ST[i]+(1.77 if i==2 else 8.23)
    c = V((x,C-.29,D-.214))
    g.profile(c,-Z,[(0,.113),(.28,.128),(.33,.084),(.79,.084),
               (.86,.197,'nickel'),(.98,.197,'tourniquet'),(1.005,.15,'keel')],12,'casting',smooth=False)
    g.pin(c-.995*Z,c-1.035*Z,.141,'graphite',12)
    # A captive cover and its fine retainer.
    g.hose([c+v*X-u*Z for u,v in [(.32,0),(.34,.172),(.661,.245),(.99,.233),(1.008,.118)]],.014,'nickel',5)
    g.box(c-.113*Z,(.276,.27,.37),'keel',.018)
    g.finish('blind_flange_%02d'%i,c)


def grips():
    """EVA rails with two stand-offs. 78 mm glove gap to outer chord face."""
    rng = Random(SEED+17)
    for j,i in enumerate(GRIP_BAYS):
        g = Mesh()
        for k,x in enumerate((ST[i]+2.53, ST[i]+L-2.24)):
            n = j*2+k
            span = rng.choice((.634,.711,.814,.957,1.135))
            t = 1 if n in (0,3,4,7,14,18,23) else -1
            x += rng.uniform(-.318,.246)
            y = C+.28
            # The worn grips stand just off the rail, against open space.
            z = t*(D-.256) if n in RUBBED else t*D
            for s in SIGNS:
                c = V((x+s*span/2,y,z))
                if n in RUBBED:
                    g.box(c-P*.112+t*.091*Z,(.156,.112,.305),'spare',.019)
                    g.pin(c-P*.081+t*.176*Z,c-P*.038+t*.176*Z,.052,'glazed',6)
                g.box(c-P*.095,(.132,.044,.118),'casting',.009)
                g.pin(c-P*.098,c,.048,'nickel',6,.029)
                g.box(c,(.113,.072,.071),'gold',.012)
                g.pin(c+.025*P,c+.041*P,.021,'keel',6,smooth=False)
            # Worn-through colour at the favourite hand positions.
            a = V((x-span/2,y,z))
            marks = [(.0,.023),(.103,.022),(.13,.018)]
            if n in RUBBED:
                mid = span*rng.uniform(.39,.63)
                marks.extend([(mid-.095,.019),(mid+.075,.019,'nickel'),(mid+.109,.019)])
            marks.extend([(span-.13,.018),(span-.104,.022),(span,.023)])
            if n in RUBBED:
                marks=[(d,r*1.32,*m) for d,r,*m in marks]
            g.profile(a,X,marks,8,'gold')
        g.finish('eva_%02d'%i,(ST[i]+L/2,C,-D))

# The blanket is a sewn envelope over a shallow frame. Its tension field
# converges at snaps and at the pinched corners. No wind or gravity term.


def seam_axis(width,count):
    # More sections near the selvedge. The outer strip folds back to the core.
    e = .047
    return [0,.018]+[e+(width-e*2)*j/count for j in range(count+1)]+[width-.018,width]


def skin(g,x,y,z,w,h,i,part):
    seed = SEED+113*i+part
    rng = Random(seed)
    hot = i in (1,3,5)
    step = .055 if hot else .125
    uu = seam_axis(w,round(w/step))
    vv = seam_axis(h,round(h/step))
    finish = SURFACES[i][part]
    pinch = PUCKER.get((i,part))
    a = rng.random()*2*pi
    d = rng.uniform(-.007,.009)
    corners = [(s,t,rng.uniform(-1,1), (s,t)==pinch) for s,t in CORNERS]
    # Pull lines extend from a few loaded fasteners. The double pleat has a
    # lit crest and a tight return. Separate from the finer foil crumple.
    pleats = []
    if hot:
        tr = Random(seed+5217)
        for j in range(6 if pinch else 4):
            s,t = (pinch if pinch and j<2 else tr.choice(CORNERS))
            offset = .16 if pinch and j<2 else tr.uniform(.08,.61)
            slope = (.42 if j==0 else 1.11) if j<2 else tr.uniform(.25,1.24)
            pleats.append((s,t,offset,slope,tr.uniform(.089,.158),tr.uniform(.96,1.82)))
    def point(u,v):
        fu,fv = u/w,v/h
        du,dv = min(u,w-u),min(v,h-v)
        e = min(du,dv)
        x0 = x+u+.012*cos(v*6+a)*exp(-du*7)
        z0 = z+v+.009*sin(7*u+a)*exp(-dv*10)
        # Gentle pressure against the frame and fine memory of earlier folds.
        rise = .041*sin(pi*fu)*sin(pi*fv)
        rise += .019*sin(6*u+2*v+a)*sin(v*7+a)+.009*sin(21*v+u*7+a)
        rise += .015*cos(13*u-6*v+a+1.64*sin(4*v+a))
        rise += (.021*cos(8*u+3*v+a)*exp(-dv*2.5)+.023*cos(10*v+5*u+a)*exp(-du*3))
        for s,t,b,p in corners:
            xu, zv = u if s<0 else w-u, v if t<0 else h-v
            r = sqrt(xu*xu+zv*zv)
            if r>1.82: continue
            q = atan2(xu+.03,zv+.04)
            ripple = sin(q*12+b*6+1.25*r) + .52*sin(24*q+7*r+a)
            rise += (.090 if p else .049)*exp(-r*1.224)*ripple
            if p:
                rise += .102*exp(-r*3.76)-.081*exp(-((r-.29)*7)**2)
                rise += .024*exp(-((xu*.47-zv)*14)**2)*sin(5*r+b)
                x0 -= s*.065*exp(-r*4)
                z0 -= t*.073*exp(-r*3.4)
        # Wrinkles radiate from a hem clamp where the outer cut of fabric
        # had to take up a little surplus length. Keep the opposite field quiet.
        if hot:
            for s,t,edge,slope,amp,reach in pleats:
                xu,zv = u if s<0 else w-u, v if t<0 else h-v
                r = xu/reach
                if r>1.62: continue
                crease = (zv-edge-xu*slope-.055*sin(4*xu+a+edge))/(.043+.051*r)
                if abs(crease)>4.5: continue
                rise += amp*exp(-r*r*1.62)*(exp(-(crease-.47)**2)-.73*exp(-(crease+1.18)**2))
            xu = w-u if part%2 else u
            zv = v-h*(.28+.042*cos(i))
            slope = .39+.154*sin(1.2*i+part)
            crease = zv-slope*xu-.038*sin(5*xu+a)
            rise += .069*exp(-(.9*xu)**2)*exp(-((crease-.053)*11)**2)
            rise -= .047*exp(-.89*xu)*exp(-((crease+.051)*17)**2)
            rise += .036*exp(-.66*xu)*sin(19*atan2(zv,xu+.121)+a)*exp(-zv*zv*.49)
        # Hand-set hem, tucked in at the snap positions.
        if hot:
            # A tensioned blanket bridges the service slot. Two oblique creases
            # end at the claw of the lower catch. The light grazes the return.
            xx = u-w*(.187 if (part+i)%2 else .793)
            zz = v-h*(.61 if part==1 else .23)
            if part%2: zz=-zz
            m = zz-(.62+.23*sin(a))*xx-.047*cos(7*xx+1.1*a)
            fold = exp(-((xx-.064)/.53)**2)
            rise += fold*(.119*exp(-((m-.051)*13)**2)-.126*exp(-((m+.041)*19)**2))
            rise += .048*sin(16*atan2(zz,xx+.062)+a)*exp(-(xx*xx+zz*zz)*4.2)
        rise += .014*exp(-((e-.041)*40)**2) - .057*exp(-e*21)
        rise -= .041*(exp(-dv*9)*(cos(pi*(fu-.09)*4)**10)+exp(-du*9)*(cos(pi*(fv-.2)*3)**8))
        # The cover cannot cross its hard backing or touch the diagonal.
        if hot:
            rise = .236*rise/sqrt(.236**2+rise**2) if rise>0 else .161*rise/sqrt(.161**2+rise**2)
        return V((x0,y+rise+d,z0))
    off = len(g.p)
    nu,nv = len(uu),len(vv)
    def ix(a,b): return off+a*nv+b
    for a1,u in enumerate(uu):
        for b1,v in enumerate(vv):
            g.p.append(point(u,v))
            if a1 and b1:
                k = ix(a1,b1)
                trim = a1 in (1,nu-1) or b1 in (1,nv-1)
                # Tight pleats turn a sharp edge. Broad fields remain smooth.
                crisp = hot and (abs(g.p[k].y-g.p[k-nv].y)>.076 or abs(g.p[k].y-g.p[k-1].y)>.077)
                g.face((k-nv-1,k-nv,k,k-1),'old' if trim else finish,not crisp)
    # The return edges are real. The back of the pad beds into the frame.
    ring = ([ix(0,b) for b in range(nv-1)]+[ix(a1,nv-1) for a1 in range(nu-1)]+
            [ix(nu-1,b) for b in range(nv-1,0,-1)]+[ix(a1,0) for a1 in range(nu-1,0,-1)])
    off2 = len(g.p)
    for k in ring:
        p = g.p[k].copy()
        p.y = y-.206
        g.p.append(p)
    for j,k in enumerate(ring):
        g.face((k,ring[j-1],off2+(j-1)%len(ring),off2+j),'foil',True)
    # Fastening tabs, two rows and an occasional pieced-in repair.
    for d1 in SIGNS:
        for j in range(max(2,round(w/.86))):
            f = (j+.5)/max(2,round(w/.86))
            p = point(w*f,.038 if d1<0 else h-.038)
            g.box(p,(rng.uniform(.093,.165),.066,.098),'casting' if j%3 else 'nickel')
            g.pin(p+.019*P,p+.049*P,.031,'graphite',6)
    if part==0 or i==3 and part==1:
        u,v = w*rng.uniform(.57,.87),h*rng.uniform(.65,.8)
        p = point(u,v)
        ax = axes(point(u+.061,v)-point(u-.061,v),P)
        g.box(p+P*.017,(.267,.023,.114),'old' if finish!='old' else 'linen',0,ax)
        g.box(p+P*.031,(.18,.011,.022),'casting',0,ax)
    # Independent webbing loop fastened around the blanket panel.
    f = STRAP_POSITION.get(i,None)
    if f is not None and part==0:
        u = w*f
        left = len(g.p)
        for j,v in enumerate(vv):
            skew = .049*(v/h-.5)
            for side in SIGNS:
                p = point(u+skew+side*.055,v)
                p.y += .029
                g.p.append(p)
            if j:
                b = left+2*j
                g.face((b-2,b,b+1,b-1),'tourniquet',True)
        p = point(u,h*.327)
        g.box(p+P*.03,(.184,.106,.173),'nickel',.017)
        g.box(p+P*.082,(.112,.041,.09),'graphite')
        for v in (0,h):
            p = point(u,v)
            g.box(p-.033*P,(.127,.205,.059),'old')

    # Folded seam tape. Panel 01 retains the paler adhesive
    # rectangle from an earlier, larger patch. Everything follows the same skin.
    if hot:
        for j in range(2 if part!=0 else 3):
            f = rng.uniform(.22,.891)
            x0 = w*rng.uniform(.182,.705)
            z0 = h*f
            l0 = rng.uniform(.144,.291) if j!=2 else .56
            slope = rng.uniform(-.248,.18)
            width = .031 if j!=2 else .057
            ns = max(4,round(l0/.051))
            b = len(g.p)
            for u0 in range(ns+1):
                offset = l0*(u0/ns-.5)
                for t in SIGNS:
                    q = point(x0+offset,z0+offset*slope+width*t)
                    g.p.append(q+P*(.009+.005*cos(2.43*u0)))
                if u0:
                    k = b+2*u0
                    g.face((k-2,k-1,k+1,k),'old' if j else 'silvercloth')
        transfer_grips(g,x,y,z,w,h,i,part)
        # Quilted inspection flaps and repair overpatches. Flexible woven edge
        # binding follows the same stressed cover, with slightly skewed closures.
        for (bay,index,fu,fv,ww,hh,slope,m) in ACCESS:
            if (i,part)==(bay,index):
                cover_flap(g,point,w*fu,h*fv,ww,hh,slope,m)
        # Folded perimeter seam, sparse dark locking tabs and the two ground tails.
        for t in SIGNS:
            u = .062 if t<0 else w-.062
            g.hose([point(u,v)+P*.016 for v in vv[1:-1]],.015,'flax' if part else 'old',5,1)
            for j in range(2):
                v = h*(.235+.479*j)+rng.uniform(-.069,.062)
                q = point(u,v)
                g.box(q,(.133,.068,.103),'silvercloth',.006)
                g.box(q+P*.035,(.073,.026,.05),'graphite')
                g.pin(q+.036*P,q+.057*P,.017,'nickel',6)
            if part==0:
                q = point(u,h*.42)
                g.hose([q+P*.011,q+X*t*.07+P*.053-Z*.049,
                        q+X*t*.102+P*.021-Z*.187,q+X*t*.051-P*.141-Z*.211],
                       .016,'tourniquet',6,3)


# Inspection cuts avoid the diagonal and the longitudinal rail of each pack.
ACCESS = ((3,2,.52,.511,.78,.51,-.17,'sateen'),
          (3,1,.40,.314,1.04,.69,.059,'silvercloth'),
          (3,0,.34,.727,.49,.54,-.055,'webbing'),
          (5,0,.59,.706,.64,.46,.148,'sateen'),
          (1,0,.69,.352,.81,.56,-.13,'sateen'),
          (1,0,.38,.759,.63,.69,.036,'ash'))


def cover_flap(g,point,u0,v0,w,h,slope,finish):
    # The upper edge is caught in the hem. The outer binding stands proud
    # where the bottom of the flap pulls away from the pack.
    def corner(x,z):
        q = point(u0+x-slope*z,v0+z+slope*x)
        rise = .029+.036*(.5-z/h)+.012*cos(14*x+u0)*sin(8*z)
        return q+P*rise
    def grid(d):
        n = round(d/.068)
        return [-d*.5-.045]+[d*(i/n-.5) for i in range(n+1)]+[d*.5+.045]
    xx,zz = grid(w), grid(h)
    start = len(g.p)
    a,b = len(xx)-1,len(zz)-1
    for i,x in enumerate(xx):
        for j,z in enumerate(zz):
            p = corner(x,z)
            if i in (0,a) or j in (0,b): p -= P*.018
            k = len(g.p)
            g.p.append(p)
            if i and j:
                shade = 'webbing' if i in (1,a) or j in (1,b) else finish
                g.face((k-b-2,k-b-1,k,k-1),shade,True)
    ring = ([start+j for j in range(b)]+[start+i*(b+1)+b for i in range(a)]+
            [start+a*(b+1)+j for j in range(b,0,-1)]+[start+i*(b+1) for i in range(a,0,-1)])
    base0 = len(g.p)
    for k in ring: g.p.append(g.p[k]-P*.124)
    for j,k in enumerate(ring):
        g.face((k,ring[j-1],base0+(j-1)%len(ring),base0+j),'keel')
    for sign in SIGNS:
        q = corner(w*.317*sign,h*.46)
        g.box(q,(.106,.067,.169),'casting',.012)
        g.pin(q+.024*P,q+.051*P,.031,'nickel',6)
    q = corner(-w*.223,-h*.481)
    g.box(q,(.157,.104,.216),'tourniquet' if finish=='sateen' else 'keel',.016)
    g.box(q+P*.05-Z*.031,(.104,.022,.055),'anodise')
    # Registration ticket, stencilled bars.
    q = corner(.147*w,.13*h)
    ax = axes(corner(.29*w,.13*h)-q,P)
    g.box(q,(.222,.061,.108),'flax' if finish=='webbing' else 'casting',.004,ax)
    g.box(q+ax[1]*.032,(.142,.013,.04),'keel',0,ax)


def open_cabinet(g,i,x,y,z,w,h):
    """Pale contact blocks flank a recessed valve pack in the two unskinned bays."""
    rng = Random(SEED+i*7)
    # origin at aft-lower rim
    p = V((x,y,z))
    g.box(p+V((w*.5,-.259,h*.5)),(w-.052,.219,h-.097),'keel',.036)
    for u in (.041,w-.041):
        g.box(p+V((u,-.055,h/2)),(.081,.254,h-.068),'anodise',.016)
    for v in (.11,h-.13):
        g.box(p+V((w*.5,-.081,v)),(w-.07,.202,.127),'casting',.015)
    # Three visual scales. Tracing, a solenoid bank and the larger drum.
    for j in range(3):
        q = p+V((w*.19,-.011,h*.314+.271*j))
        g.box(q,(w*.236,.274,.233),'nickel' if j!=2 else 'old',.024)
        g.box(q+.134*P,(w*.192,.045,.118),'graphite')
        for u in (-.097,.097):
            g.pin(q+u*X+.13*P,q+u*X+.195*P,.048,'tourniquet',8)
    q = p+V((w*.78,.04,h*.292))
    g.box(q+V((0,-.167,.35)),(.556,.131,1.012),'casting',.033)
    g.profile(q,Z,[(-.136,.093),(-.091,.158),(.036,.191),(.073,.204,'tourniquet'),
                (.631,.195),(.67,.208,'keel'),(.747,.176),(.797,.076),(.866,.076,'tourniquet')],16,'nickel')
    g.hose([q+V(v) for v in [(0,0,.831),(-.017,-.03,1.04),(-.192,-.053,1.156),(-.38,-.052,1.16),
                              (-.496,-.051,.963),(-.49,-.217,.847)]],.042,'anodise',7,3)
    for j in range(6):
        # Interrupt each loom inside a connector. Curvature is retained in vacuum.
        v = h*.678+.085*j
        a = .073*j
        ctr = w*(.39+.031*j)
        pts = [(0,-.011,v),(.2,.004,v),(.426,.041,v-.064),
               (ctr-.091,.075,v-.228), (ctr,.079,h*.489-.12*a),
               (ctr-.024,.049,h*.288),(.88*ctr,.024,.385),(.881*ctr,-.179,.327)]
        g.hose([p+V(b) for b in pts],rng.uniform(.025,.038),
               ('old','hose','tourniquet','linen','blue','hose')[j],6,4)
    for j in range(3):
        a = j*.097
        pts = [(.12,0,.412-a),(.13,.15,.376-a),(.327,.176,.31-a),(.751,.138,.32-a),
               (1.4,.145,.288-a),(w*.894,.09,.42-a),(w*.92,-.108,.47-a)]
        g.hose([p+V(b) for b in pts],.031,'nickel' if j!=1 else 'hose',6)
    for u in (.39,.78):
        g.box(p+V((u*w,.142,.226)),(.072,.124,.292),'casting')
    g.box(p+V((w*.367,.006,.349)),(w*.563,.236,.131),'new',.016)


def cassettes():
    for i,start,l,z,h,y in CASSETTES:
        x = ST[i]+start
        g = Mesh()
        g.box((x+l*.5,y-1.291,z),(l,2.184,h-.103),'keel',.088)
        # A narrow gap between the cold electronics box and the cover.
        for t in SIGNS:
            g.box((x+l*.5,y-.241,z+t*(h*.5-.048)),(l,.186,.125),'casting',.015)
            g.box((x+l*.5,y-1.39,z+t*(h*.5-.024)),(l-.11,1.996,.127),'foil',.031)
        # Isolators land on the two longerons via stub frames.
        for u in (.144,l-.144):
            for t in SIGNS:
                p = V((x+u,y-.441,z+t*(h/2-.137)))
                end = V((x+u,C,t*D))
                g.beam(p,end,.123,.133,'casting',.016)
                g.box(p,(.226,.601,.276),'anodise',.013)
                q = V((x+u,y-2.225,z+t*(h/2-.112)))
                g.beam(q,(x+u,-C,t*D),.101,.129,'casting',.016)
        for k in range(6):
            g.box((x-.012,y-1.273,z+(k-2.5)*.177),(.051,1.18,.098),'casting')
        g.finish('cradle_%02d'%i,(x+l*.5,0,z))
        g = Mesh()
        u = 0.
        for part,f in enumerate(SKINS[i]):
            end = l*f
            skin(g,x+u+.029,y,z-h*.5+.033,end-u-.058,h-.066,i,part)
            u = end
        if i in BARE:
            open_cabinet(g,i,x+u,y-.084,z-h*.5,l-u,h)
        g.finish('cassette_%02d'%i,(x+l*.5,y,z))

# Locked-in bends of seven service loops in free fall. Each plugs back into its
# own manifold. Offsets are station-relative, chosen to miss the diagonal flange.
ROUTES = {
    1:(1,[(.27,.68),(.53,.67),(.96,.53),(1.13,.095),(1.18,-.15),(.97,-.521),(.297,-.41)]),
    2:(1,[(.29,.41),(.59,.4),(.89,.28),(1.25,.395),(1.394,.246),(1.35,-.128),
          (1.29,-.36),(.981,-.873),(.62,-.931),(.265,-.79)]),
    3:(1,[(.27,.84),(.64,.813),(.95,.58),(1.447,.23),(1.662,-.175),(1.476,-.51),
          (1.122,-.644),(.77,-.526),(.45,-.45),(.27,-.47)]),
    4:(-1,[(.26,.47),(.53,.49),(.8,.357),(.838,-.03),(.725,-.197),(.32,-.24)]),
    5:(1,[(.27,.93),(.52,.92),(.86,.749),(.89,.282),(.61,.07),(.27,.08)]),
    10:(-1,[(.29,.733),(.54,.732),(.86,.564),(1.2,-.04),(1.08,-.46),(.739,-.62),(.29,-.53)]),
    14:(1,[(.37,.41),(.85,.396),(1.106,.12),(1.211,-.43),(1.014,-.713),(.37,-.733)])
}
FLEX_KEYS = ((-200,0.),(-22,.02),(8,.05),(61,.91),(83,1.),(131,.24),(188,.07),(550,.07))


def flex_link(o,i):
    # The pressurised bypass takes up a few cm as the radiator bank trims.
    o.shape_key_add(name='Rest')
    sk = o.shape_key_add(name='Pressure')
    keys = o.data.shape_keys
    keys.name = 'SPINE_loop_%02d'%i
    for pt in sk.data:
        u = max(0.,min(1.,pt.co.x-.44))
        pt.co += V((.092 if i==2 else .138,.017,-.09 if i==2 else .117))*u*u*(3-2*u)
    for f,a in FLEX_KEYS:
        sk.value = a
        sk.keyframe_insert(data_path='value',frame=f+(-12 if i==2 else 7))
    keys.animation_data.action.name = 'SPINE_bypass_%02d'%i
    base.sync(keys,'S2')


def harnesses():
    rng = Random(SEED+41)
    for i in LOOPS:
        d,path = ROUTES[i]
        g = Mesh()
        term = Mesh()
        x = ST[i]
        hot = i in (2,3,5)
        cy = (2.024 if hot else 2.079)
        if i==14: cy=1.94
        for k in range(3 if i in (1,3) else 2):
            r = .057 if k==0 else .039 if k==1 else .023
            finish = ('old' if hot else 'hose') if k==0 else 'casting' if k==1 else 'tourniquet'
            pts = []
            for j,(a,b) in enumerate(path):
                t = j/(len(path)-1)
                s = sin(t*pi)
                z = b+(2*t-1)*.129*k
                y = cy + s*(rng.uniform(-.041,.042)+.045*cos(6*t+i)) - .036*k
                pts.append(V((x+d*(a-.134*k*s),y,z)))
            if i in (2,3):
                # Spacing of braided sensor leads opens out in the slack loop.
                for j in range(2,len(pts)-2):
                    pts[j].z += (.068 if k==0 else .031)*sin(j*1.2)
                    pts[j].x -= .057*k*sin(pi*j/(len(pts)-1))
                    pts[j].z += k*(1-2*j/(len(pts)-1))*(-.101)
                    pts[j].y += .068*cos(j*.96+i)
            g.hose(pts,r,finish,8 if k==0 else 6,4)
            if i in (2,3) and k==0:
                for j in (2,5,7):
                    q=pts[j]
                    u=(pts[j+1]-pts[j-1]).normalized()
                    g.pin(q-.069*u,q+.069*u,r+.009,'webbing' if j!=5 else 'tourniquet',9)
                    g.pin(q-.061*u,q-.029*u,r+.011,'glazed',9)
            for p in (pts[0],pts[-1]):
                term.pin(p-X*d*.091,p+X*d*.125,r+.031,'nickel',8)
                term.pin(p+X*d*.094,p+X*d*.165,r+.024,'tourniquet' if k==0 else 'keel')
                if k==0:
                    term.box(p-.043*X*d,(.21,.269,.46),'casting',.023)
        if i in (1,2,3,4,10):
            # A short band across the two jackets, skewed under installation load.
            a,b = path[1]
            g.box((x+d*(a-.037),cy-.02,b-.077),(.058,.238,.302 if i in (1,3) else .24),
                  'tourniquet' if i in (1,2,10) else 'graphite',.015)
        p = (x,cy,0)
        term.finish('plug_%02d'%i,p)
        o = g.finish('loom_%02d'%i,p)
        if i in (2,3):
            flex_link(o,i)

# Off the datum faces, clustered replacement units and pressure lines step down
# inside the truss. The radiator occupies the entire space outside these rails.


def split_jacket(g,p,q,r,finish,seed,n=10):
    """Uneven rolled foil jacket on a straight pipe. Crushed at both clamps."""
    rng = Random(seed)
    t,u,v = axes(q-p)
    count = round((q-p).length/.096)+2
    for j in range(count+1):
        f = j/count
        e = min(f,1-f)
        c = p.lerp(q,f)
        if j==0 or j==count:
            c -= t*(.01 if j==0 else -.01)
        for k in range(n):
            a = 2*pi*k/n
            d = 1+rng.uniform(-.044,.044)+.089*sin(3*a+j*1.11+seed)*sin(.83*j)
            d -= .17*exp(-e*22)
            g.p.append(c+r*d*(u*cos(a)+v*sin(a))+t*rng.uniform(-.012,.012))
        if j:
            g.join(len(g.p)-2*n,n,finish,True)
    for c in (p,q):
        g.pin(c-.049*t,c+.049*t,r*.99,'keel',n)
        g.pin(c-.026*t,c+.026*t,r*1.01,'nickel',n)


def manifold(i,d,z,w):
    """Quick-release valve assemblies and strain relief behind the station post."""
    g = Mesh()
    x = ST[i]
    h = 1.11 if i in (1,3,6) else .747
    p = V((x+d*(.276+w*.5),1.365,z))
    # Make the hot unit thin, the shielded one deeper. Follow the same hole pattern.
    y = 1.673 if i in (1,6,7) else 1.484 if i==10 else 1.584
    c = V((p.x,y,z))
    for t in SIGNS:
        g.box(p+Z*t*(h/2-.11)+P*.041-X*.15*d,(w+.223,.419,.165),'keel',.028)
        g.beam(c+Z*t*(h/2-.16), V((x,C-.21,z+t*.466)),.116,.117,'anodise',.018)
    g.box(c-P*.206,(w-.062,.421,h-.088),'casting',.083)
    for j in SIGNS:
        g.box(c+Z*j*(h/2-.063),(w+.09,.211,.097),'nickel',.014)
        g.box(c+X*j*(w/2-.033),(.119,.087,h-.13),'new',.011)
    # Leave shadow pockets between the socket rows.
    g.box(c,(w-.204,.085,h-.249),'keel',.024)
    q = c+X*d*w*.142
    if i in (3,5,10):
        g.box(q+P*.086,(w*.432,.159,h*.707),'silvercloth',.033)
        g.box(q+P*.166,(w*.351,.048,h*.556),'flax',.018)
        for j in (-1,1):
            for k in (-1,1):
                a = q+P*.168+X*j*w*.157+Z*k*h*.23
                g.pin(a,a+.043*P,.038,'graphite',6,smooth=False)
        g.box(q+P*.19+Z*.076,(w*.193,.018,.141),'old')
        g.box(q+P*.201+Z*.076,(w*.113,.009,.051),'casting')
    else:
        for j in SIGNS:
            a = q+P*.1+X*.118*j
            g.profile(a,Z,[(-h*.364,.051),(-h*.293,.095),(-h*.207,.109,'tourniquet'),
                (h*.222,.107),(h*.26,.116,'graphite'),(h*.321,.091),(h*.362,.052)],12,'anodise')
            g.box(a+Z*.081,(.217,.258,.053),'casting',.009)
    for j in range(3):
        a = c-X*d*w*.237+P*.027+Z*(j-1)*.159
        g.pin(a,a+P*.096,.077,'nickel',8)
        g.pin(a+P*.087,a+P*.118,.049,'graphite',8)
        if j!=1 or i%2:
            pts = [(0,.113,0),(-.02,.221,.007),(-.16,.266,.012),(-.263,.272,.06),
                   (-.32,.259,.082),(-w*.343,.202,.113)]
            g.hose([a+V((u*d,v,b)) for u,v,b in pts],.027,'old' if j%2 else 'blue',6)
            g.pin(a-X*d*w*.343+V((0,.202,.113)),V((x,C, a.z+.113)),.046,'casting')
    # Two curved elbows above the bank. Connect an insulated riser to the paired line.
    for j in range(2 if i in (1,3,4,6) else 1):
        a = c+X*d*(w*.204-.25*j)
        z0 = z+h/2
        z1 = D-.214
        def pp(u,v,z): return V((a.x+d*u,a.y+v,z))
        pts = [pp(0,.043,z0-.142),pp(.061,.055,z0+.116),pp(.21,.057,z0+.201),
               pp(.47,.041,z0+.222+.03*j),pp(.644,.028,z0+.311),
               pp(.687,.032,z0+.438),pp(.687,.126,z1)]
        if j:
            pts = [a+(b-a)*V((.92,.43,1))-.08*P for b in pts]
        g.hose(pts,.064 if j else .078,'old' if j else 'anodise',8,4)
        g.pin(pts[0],pts[0]+Z*.231,.109,'keel',10)
        g.pin(pts[0]+Z*.201,pts[0]+Z*.286,.103,'tourniquet',10)
        g.pin(pts[-1],V((pts[-1].x,C-.29,z1)),.103,'casting')
    q = V((x+d*(w+.539),1.748,z-.027))
    # Small spun accumulator. On the busy nodes only.
    if i in (1,3,6,10):
        g.box(q-P*.059,(.607,.21,.471),'new',.032)
        g.profile(q,Z,[(-.51,.055),(-.469,.115),(-.39,.174),(-.3,.202),(.317,.202),
                    (.385,.176),(.46,.1),(.47,.072),(.533,.072,'tourniquet')],16,'nickel')
        for h0 in (-.207,.207):
            g.box(q+Z*h0,(.439,.448,.044),'casting',.014)
        q0 = q+Z*.4
        g.hose([q0+V((u*d,v,b)) for u,v,b in [(0,0,.078),(.015,0,.283),(.163,0,.361),
              (.36,-.01,.29),(.398,-.024,-.13),(.306,-.023,-.42),(-.31,-.083,-.58)]],
              .036,'hose' if i==1 else 'old',7,4)
    g.finish('header_%02d'%i,p)


def feed_riser(i,d,t):
    g = Mesh()
    x = ST[i]
    z = t*(D-.234)
    p = V((x+d*.136,C-.39,z))
    length = (1.704,2.69,1.88,3.931,2.294,2.5,1.46)[i%7]
    # Parallel jackets are separated from the long through-pipes.
    a,b = p+X*(.25*d)-Z*t*.37,p+X*d*length-Z*t*.37
    a.y = b.y = 1.244
    split_jacket(g,a,b,.152,'silvercloth' if i%3 else 'flax',SEED+i)
    g.pin(a,b,.118,'casting')
    # Return stub and U bend, cable clamps and foil lacing.
    for c,end,sgn in ((a,p,-1),(b,p+X*d*(length+.401),1)):
        g.hose([c,c+X*d*.184*sgn,(c+end)*.5+X*d*.19*sgn,end],.091,'anodise',9,4)
        g.pin(end-X*.109,end+X*.109,.174,'keel')
    if t<0:
        g.box(a+X*d*.241-Z*.108,(.212,.513,.086),'nickel')
    for f in (.24,.78):
        q = a.lerp(b,f)
        g.box(q+P*.122,(.11,.631,.322),'casting',.022)
        g.beam(q,q+P*.573+Z*t*.347,.097,.082,'nickel',.01)
    g.finish('riser_%02d'%i,p)

# Port bolt plates are linked castings, with two locking arrangements. At each
# docking flange the bare metal of the pins sits a little below the mounting datum.

def corner_lock(alternate):
    g = Mesh()
    g.box((0,0,0),(.679,.023,.416),'keel',.009)
    g.box((0,.009,0),(.614,.025,.362),'new' if alternate else 'anodise',.012)
    for d in SIGNS:
        for t in SIGNS:
            q = V((.225*d,.019,t*.106))
            g.pin(q,q+P*.008,.057,'graphite',10)
            g.pin(q+P*.006,q+P*.019,.041,'nickel',6,smooth=False)
            if t==d:
                g.box(q+P*.019,(.042,.003,.014),'keel')
    if alternate:
        g.box((0,.024,0),(.118,.03,.298),'casting',.012)
        for t in SIGNS:
            g.box((0,.036,.084*t),(.089,.011,.053),'graphite')
    else:
        g.pin((0,.017,0),(0,.027,0),.12,'casting',12)
        g.pin((0,.024,0),(0,.034,0),.095,'graphite',12)
        g.pin((0,.029,0),(0,.042,0),.071,'nickel',6,smooth=False)
    return g


def corner_locks():
    variants = {}
    rng = Random(SEED+940)
    for i,x in enumerate(ST):
        cx = max(A+.47,min(B-.47,x))
        for t in SIGNS:
            key = int((i+t)%4==0 or (i==4 and t<0))
            tag = 'lock_%02d_%s'%(i,'high' if t>0 else 'low')
            if key not in variants:
                ob = corner_lock(key).finish(tag)
                variants[key] = ob.data
            else:
                ob = bpy.data.objects.new('SPINE_'+tag,variants[key])
                COL.objects.link(ob)
            ob.location = (cx,Y+C+.28,t*D)
            ob.rotation_euler.y = rng.uniform(-.009,.012)


def fairing(g,a,b,z,material,seed):
    """A thin flush jacket returns around the side of a box chord.
    Its tiny facets, strap indentations and clipped hem terminate at a rib."""
    rng = Random(seed)
    u = C+.194
    t = 1 if z>0 else -1
    profile = [(-.175,-.195),(-.047,-.202),(.026,-.188),(.058,-.147),
               (.057,-.061),(.066,.042),(.059,.142),(.023,.185),
               (-.031,.199),(-.144,.184)]
    n = len(profile)
    count = round((b-a)/.09)
    phase = rng.uniform(.012,2*pi)
    for j in range(count+1):
        f = j/count
        x = a+(b-a)*f
        roll = exp(-min(f,1-f)*16)
        for k,(dy,dz) in enumerate(profile):
            pos = x+rng.uniform(-.018,.018)+.014*sin(k*.66+phase)
            shift = sin(1.04*j+.47*k+phase)*(.014+.01*roll)+rng.uniform(-.008,.008)
            g.p.append((pos,u+dy+shift-.022*roll,z+dz+rng.uniform(-.013,.013)))
        if j:
            ix = len(g.p)-2*n
            for k in range(n-1):
                q = ix+k
                m = material if k not in (0,8) else 'foil'
                g.face((q,q+1,q+1+n,q+n),m,True)
    for x in (a+.035,b-.044):
        g.box((x,C+.048,z),(.113,.492,.444),'casting',.023)
        g.box((x,C+.292,z),(.058,.016,.364),'silvercloth')
    x = a+(b-a)*rng.uniform(.28,.63)
    g.box((x,C+.067,z),(.088,.452,.437),'tourniquet' if seed%3==0 else 'keel',.009)
    g.box((x,C+.295,z-t*.102),(.129,.026,.069),'anodise',.007)


def flashings():
    for j,(i,a,b,t,m) in enumerate(CHORD_WRAPS):
        g = Mesh()
        x = ST[i]
        fairing(g,x+a,x+b,D*t,m,SEED+239*j)
        g.finish('sleeve_%02d'%j,(x+(a+b)/2,C,D*t))

# Runs cross to the rack at the close nodes and disappear into a recessed
# receiver at the far frame. The middle opening of each bay is kept free.

def jumpers():
    rng = Random(SEED+1971)
    for i,d,t in JUMPERS:
        g = Mesh()
        x = ST[i]+(L if d<0 else .47 if i==0 else 0.)
        mat = ('old','blue','hose','nickel') if t>0 else ('silvercloth','casting','hose','tourniquet')
        def pt(u,y,z):
            if i==0: u -= .47*min(1.,max(0.,(u-1.3)/2.7))
            return V((x+d*u,y,t*z))
        a = pt(.406,1.955,.966)
        g.box(a,(.475,.473,.473),'keel',.054)
        g.box(a+P*.218,(.439,.072,.346),'casting',.024)
        g.box(a+P*.242,(.321,.051,.218),'anodise')
        for j in SIGNS:
            g.pin(a+X*j*.081+P*.251,a+X*j*.081+P*.296,.049,'graphite',8)
        count = 2 if i in (0,3,5) else 4
        for k in range(count):
            z = 1.087-.094*k
            y = (2.039 if i==3 else 1.958)+.033*k
            y1 = 1.88+.083*k
            r = .045 if k==0 else .028 if k!=2 else .037
            jx = rng.uniform(-.155,.141)
            pts = [(.584,y,z),(.839,y+.017,z-.009),(1.177+jx*.21,y+.031,z+.047),
                   (1.537+jx,y1,z+.214), (1.948,y1,1.446-.044*k),
                   (2.457,y1-.021,1.46-.044*k),
                   (3.157+jx,y1+rng.uniform(-.06,.054),1.462-.044*k+rng.uniform(-.054,.08)),
                   (3.79,y1,1.457-.043*k),(4.119,1.944,1.37-.097*k),(4.443,2.092,1.292-.102*k)]
            g.hose([pt(*v) for v in pts],r,mat[k],7,3)
            g.pin(pt(.582,y,z),pt(.759,y,z),r+.024,'nickel',8)
            g.pin(pt(.738,y,z),pt(.815,y,z),r+.014,'keel',7)
        for u in (2.282,3.828):
            q = pt(u,1.984,1.417)
            g.box(q,(.072,.371,.265),'casting')
            g.box(q+P*.173,(.097,.063,.209),'gold' if i==3 else 'keel')
            if i in (1,2,4,5):
                # Rolled over the exposed bundle, with a bright lock screw.
                g.box(q+P*.136,(.077,.353,.332),'spare' if i!=4 else 'webbing',.014)
                c=q+P*.306+Z*.068*t
                g.pin(c,c+P*.034,.047,'glazed',6,smooth=False)
                g.box(q+P*.211+Z*t*.26,(.109,.128,.292),'casting',.009)
            g.beam(q,pt(u,2.104,1.854),.068,.079,'casting')
        q = pt(4.441,2.006,1.146)
        g.box(q,(.327,.271,.606),'new',.023)
        g.box(q+P*.171,(.259,.118,.483),'nickel',.019)
        g.box(q+P*.231,(.159,.023,.296),'casting')
        for j in SIGNS:
            g.box(q+P*.227+Z*j*.177,(.161,.029,.043),'graphite')
        g.finish('tap_%02d'%i,pt(2.,2.,1.13))


def doubling_plates():
    """Small cleats, chafing strips and scribed latches, concentrated at joints."""
    rng = Random(SEED+99)
    for i in (0,1,2,3,4,5,7,9,10,11,13,14,15):
        g = Mesh()
        x = ST[i]
        for f in SUBDIVISIONS:
            for t in SIGNS:
                p = V((x+L*f,C+.091,t*1.735))
                g.box(p,(.197,.094,.146),'casting')
                g.pin(p+.041*P,p+.103*P,.047,'nickel',6,smooth=False)
                if t<0 or i%3==0:
                    q = p+Z*t*.197
                    g.box(q,(.265,.26,.354),'new',.013)
                    g.box(q+P*.125,(.183,.032,.237),'anodise')
                    g.box(q+P*.139,(.065,.014,.145),'keel')
        for j,d in enumerate(SIGNS):
            t = (-1)**(i+j)
            c = V((x+(L-.684 if d>0 else .684),C+.228,D*t))
            # Individual clamp overcentre catch and break-off pin.
            g.box(c,(.171,.052,.235),'casting',.009)
            g.box(c+P*.031,(.096,.036,.201),'nickel')
            g.pin(c+.03*P,c+.072*P,.044,'keel',8)
            q = c-d*X*.559-P*.022
            g.box(q,(.46,.035,.169),'old' if i%3 else 'new',.01)
            g.box(q+P*.017,(.357,.021,.108),'keel' if i%3 else 'old')
            for a in range(4):
                u = q+X*(a*.069-.108)+P*.031
                g.box(u,(.02+rng.random()*.024,.013,.075),'casting' if i%3==0 else 'anodise')
        g.finish('strakes_%02d'%i,(x+L*.5,C,0))

# The guide on the starboard power tray receives a thin folded guard, only
# where it crosses an equipment mount. Motive for a little reflected sky in
# the deep side of the truss. Keep the central openings clear.


def tray_guards():
    for j,(i,lo,hi) in enumerate(GUARDS):
        g = Mesh()
        x = ST[i]
        # Stand-offs turn in under the harness. Occasional recoiling tails
        # stand proud of the rail. Clear the equipment at the other end.
        anchor = (lo+.16,hi-.16)
        for u in anchor:
            a = V((x+u,-C,1.941))
            b = V((x+u,-1.53,1.25))
            g.beam(a,b,.096,.107,'casting',.012)
            g.box(b,(.157,.175,.179),'new')
            g.box(a,(.234,.413,.406),'casting',.016)
        a = V((x+lo,-1.552,1.247))
        b = V((x+hi,-1.552,1.247))
        # Return lip and intermittent pearl-grey woven cuff over the cooler side.
        g.beam(a,b,.097,.061,'nickel',.012,P)
        for k in range(3):
            length = (hi-lo)/3
            u = a+X*((k+.5)*length)
            forward = .27+.125*int((k+j)%5==1)
            normal = P*cos(forward)+Z*sin(forward)
            v = X.cross(normal)
            m = ('foil','new','silvercloth','casting','anodise','casting')[(j+k)%6]
            g.box(u+v*.155,(length-.029,.07,.339),m,.014,(X,normal,v))
            g.box(u+v*.296,(length-.041,.087,.04),'new',.009,(X,normal,v))
            if k==j%3:
                q = u+v*.108+X*length*.189
                g.box(q,(.106,.111,.291),'keel',.008,(X,normal,v))
                g.box(q+normal*.049,(.067,.023,.205),'old',0,(X,normal,v))
        # Partial rerouting where a bus has been replaced through the rear.
        if i in (0,2,4,7,13) and j!=3:
            u = min(hi-lo,3.5)
            for k in range(2):
                pts = [a+V((f*u,.012+.05*k,z-.059*k)) for f,z in (
                       (.07,.086),(.091,-.054),(.137,-.177),(.22,-.206),
                       (.511,-.158),(.822,-.191),(.884,-.158),(.926,.091))]
                g.hose(pts,.034 if k==0 else .024,'hose' if k==0 else 'old',6,4)
            for f in (.072,.922):
                g.box(a+X*u*f+P*.032,(.141,.155,.199),'anodise',.021)
        g.finish('tray_guard_%02d'%j,(a+b)*.5)

# Small spun shields over the radiator return hoses and the feed at the
# science mast. They see the actual sky in reflection from changing angles.

def deflectors():
    for i,offset,t,length in DEFLECTORS:
        g = Mesh()
        x = ST[i]+offset
        a = V((x,1.827,t*1.678))
        rng = Random(SEED+97*i)
        b = a+X*length
        count = int(length*10)+3
        # Formed foil backed by a folded lip. Some of the plates use a duller
        # later treatment, where glare was picked up by the alignment camera.
        r = .208
        f = [.315,.266,.155,.124,.097,.013,-.07,-.28,-.515,-.715,-.939,-1.06,-1.216,-1.452,-1.762,-1.93]
        n = len(f)
        for k in range(count+1):
            h = k/count
            for j,angle in enumerate(f):
                # Order from low to high on the port side.
                q = angle*t
                dent = rng.uniform(-.003,.003)+.009*cos(j*.04+21*h+1.4*sin(8*h+i))
                p = a.lerp(b,h)+(r+dent)*(P*cos(q)+Z*sin(q))
                g.p.append(p)
            if k>0:
                off = len(g.p)-2*n
                for j in range(n-1):
                    k0 = off+j
                    m = 'stainless' if i in (1,3,5) else 'nickel'
                    ids = (k0,k0+n,k0+n+1,k0+1)
                    g.face(ids if t>0 else ids[::-1],m,True)
        for c in (a,b):
            g.box(c+P*.023,(.148,.356,.341),'casting',.024)
            g.box(c+P*.174,(.147,.106,.405),'new',.012)
            g.pin(c+P*.202,c+P*.236,.046,'nickel',6,smooth=False)
        g.finish('line_shield_%02d'%i,a.lerp(b,.5))


def shutter_bank():
    """A local cold plate on the return line, shielded by bimetal shutters.

    Five folded leaves progressively uncover the black emitting surface. Their
    separate pins stay on the same centreline as the two bearing blocks.
    """
    g = Mesh()
    c = V((ST[2]+3.172,1.79,-.652))
    width = 1.774
    pitch = .222
    half = width*.5
    # The bridge sits above the thermal line. A knee ties into the next post.
    for j in SIGNS:
        a = c+X*j*.681-Z*.457-P*.211
        b = V((a.x,C-.038,-D))
        g.beam(a,b,.152,.111,'casting',.014)
        g.box(b,(.28,.305,.115),'glazed',.01)
        g.beam(a,a+V((j*.272,-.022,-.631)),.091,.075,'spare',.012)
        g.beam(a+V((j*.272,-.022,-.631)),b,.098,.11,'spare',.01)
    q = c+X*(half-.12)-P*.26
    for t in (-.36,.368):
        g.beam(q+Z*t,V((ST[2]+4.5,C-.157,q.z+t)),.128,.116,'glazed',.014)
    # Honeycomb heat sink and black surface.
    g.box(c-P*.246,(width+.226,.227,1.218),'spare',.054)
    g.box(c-P*.156,(width+.145,.067,1.185),'graphite',.027)
    for t in SIGNS:
        g.box(c+Z*.603*t-P*.076,(width+.289,.256,.093),'casting',.011)
        g.box(c+Z*.603*t+P*.049,(width+.312,.033,.041),'nickel')
        p = c+X*t*(half+.065)-P*.033
        g.box(p,(.126,.274,1.145),'dull' if t>0 else 'keel',.021)
        for j in range(-2,3):
            a = p+Z*j*pitch+P*.033
            g.pin(a-X*.08,a+X*.085,.048,'glazed',8)
            g.pin(a+.087*P,a+.125*P,.036,'keel',6,smooth=False)
    # Staggered dual inlet. An olive on each union locks the line in place.
    for j in range(2):
        a = c+X*(.28+.197*j)+Z*.558
        p = a-P*(.129+.078*j)
        g.hose([p,p+Z*.229,p+Z*(.369+.183*j)-X*.15,p+Z*(.412+.156*j)-X*.41,
                p+Z*(.379+.212*j)-X*.736,p+Z*(.424+.228*j)-X*1.215,
                p+Z*(.554+.162*j)-X*1.37,p+Z*.86-X*1.419,
                V((p.x-1.419,C-.29,D-.214))],.048,'dull' if j else 'ash',7,3)
        g.pin(p,p+Z*.168,.081,'keel')
        g.pin(p+Z*.156,p+Z*.216,.088,'tourniquet' if j else 'nickel')
        b = V((p.x-1.419,C-.29,D-.214))
        g.pin(b,b-.265*Z,.093,'casting')
    # Control capsule, cap, coupling, clipped safety pigtail.
    p=c-X*(half+.247)-P*.016-Z*.129
    g.box(p-P*.141,(.301,.278,.525),'keel',.032)
    g.profile(p,Z,[(-.487,.059),(-.443,.106),(-.34,.128),(.283,.128,'quartz'),
                (.316,.129,'glazed'),(.373,.095),(.404,.064),(.478,.064,'tourniquet')],12,'nickel')
    for f in (-.251,.167):
        g.box(p+Z*f,(.338,.294,.064),'casting',.014)
        g.box(p+Z*f+P*.141,(.192,.033,.064),'anodise')
    g.hose([p+.447*Z,p+.62*Z-P*.02,p+.878*Z+X*.154,p+.909*Z+X*.59,
            p+.869*Z+X*.91-P*.049,p+.71*Z+X*.86-P*.089],.029,'blue',6)
    p = c+X*.508-Z*.612+P*.069
    g.box(p,(.428,.053,.127),'flax',.011)
    g.box(p+.027*P-X*.14,(.066,.017,.112),'tourniquet')
    for j in range(3):
        g.box(p+.03*P+X*(.051*j+.037),(.022,.013,.075),'keel')
    g.finish('return_plate',c)
    for j in range(5):
        p = c+(j-2)*pitch*Z
        g = Mesh()
        g.box(p,(width-.062,.027,.203),'silvercloth' if j==3 else 'dull',.009)
        g.box(p+.006*P+Z*.092,(width-.078,.042,.023),'glazed',.005)
        g.box(p-.008*P-Z*.092,(width-.072,.038,.018),'keel')
        for t in SIGNS:
            q = p+X*t*(half-.081)
            g.box(q,(.059,.039,.187),'casting',.007)
            g.pin(q+X*t*.042,q+X*t*.103,.028,'keel')
        leaf=g.finish('thermal_leaf_%d'%j,p)
        # The order of opening follows the pressure uptake at node 02.
        for f,angle in ((-100,.08),(4,.122),(29,.207),(74,1.159),(101,1.312),(146,1.021),(192,.618),(351,.31)):
            leaf.rotation_euler.x = -angle*(1+.012*(j-2))+.009*sin(j*3.56)
            leaf.keyframe_insert(data_path='rotation_euler',index=0,frame=f+3*j)
        leaf.animation_data.action.name = 'SPINE_leaf_trim_%d'%j
        base.sync(leaf,'S2')


def deck_harness():
    """Three conductors on the dorsal inboard flange of the starboard chord.
    Feed the mast, the pump and the two shunt units. The slack on the lead
    between each clip stays below the outer profile of the split collar.
    """
    r = Random(SEED+318)
    for i in (1,2,3,4,5):
        x = ST[i]
        g = Mesh()
        stops = [.546]
        while L-.553-stops[-1]>1.51:
            stops.append(stops[-1]+r.uniform(.912,1.436))
        stops.append(L-.553)
        for k in range(3):
            y = -C+.036+(k-1)*.09
            pts = []
            for j,u in enumerate(stops):
                if j:
                    prev = stops[j-1]
                    arch = r.uniform(.009,.057)
                    pts.append((x+prev+.457*(u-prev),y+r.uniform(-.027,.023),2.142+arch))
                pts.append((x+u,y,2.142))
            g.hose(pts,.032 if k==0 else .026,('hose','casting','quartz')[k],6,2)
        for j,u in enumerate(stops):
            p = V((x+u,-C+.036,2.131))
            if j==0 or j==len(stops)-1:
                g.box(p-.038*Z,(.331,.376,.249),'spare',.026)
                g.box(p-.043*Z,(.118,.388,.257),'keel')
                continue
            g.box(p-Z*.041,(.114,.276,.079),'new')
            g.box(p,(.071,.33,.133),'glazed' if j%4 else 'tourniquet')
            g.box(p+P*.158,(.123,.061,.157),'nickel')
        g.finish('upper_trace_%02d'%i,(x+L/2,-C,2.148))


# The starboard wire way is partially covered across the bus connectors.
# Leave the diagonal in the middle of each opening clearly visible.
COWLS = ((1,8.85,11.48,.77,'quartz'),(2,1.20,3.209,.44,'sateen'),
         (2,9.81,12.382,1.04,'silvercloth'),(3,1.321,4.305,.93,'quartz'),
         (3,4.664,5.417,.75,'ash'),(5,6.67,9.49,.832,'sateen'))


def shunt_covers():
    r = Random(SEED+66)
    for j,(i,start,end,h,m) in enumerate(COWLS):
        g=Mesh()
        # Centre is on the inside of the rail. A rolled lip catches a broken
        # return of sky, far below the brightness of the loaded port beams.
        c = V((ST[i]+(start+end)/2,-C+.51,2.026))
        w = end-start
        steps = round(w/.112)
        slope = .47+.071*cos(j*1.97)
        u = P*sin(slope)-Z*cos(slope)
        n = X.cross(u)
        profile = [(-.073,-.102),(-.065,.015),(.047,.062),(.183,.091),(.313,.097),
                   (.67,.061),(.925,.047),(1.,.004),(.984,-.113)]
        k = len(profile)
        for a in range(steps+1):
            f = a/steps
            p = c+X*w*(f-.5)
            for b,(s,t) in enumerate(profile):
                inset = .053*exp(-min(f,1-f)*21)
                q = p+u*h*s+n*(t-inset+.022*sin(b*.95+a*.68)+r.uniform(-.019,.019))
                g.p.append(q)
            if a:
                ix = len(g.p)-k*2
                for b in range(k-1):
                    e = ix+b
                    g.face((e,e+k,e+k+1,e+1),m if b in (2,3,4,5,6) else 'spare',True)
        for sign in SIGNS:
            p=c+X*sign*(w/2-.069)
            q=p+u*h
            g.beam(p-.509*P,p,.115,.098,'casting',.008)
            g.beam(p,q,.126,.115,'keel',.009,n)
            g.beam(p+.041*n,q+.034*n,.087,.072,'glazed',.008,n)
            g.box(p-P*.247-Z*.064,(.213,.451,.17),'new',.013)
            g.box(q,(.184,.175,.178),'casting',.011)
            g.pin(q+.094*n,q+.139*n,.043,'nickel',6)
        a=c+u*h-.038*n
        g.beam(a-.5*w*X,a+.5*w*X,.086,.095,'dull',.011,n)
        # Skewed binding strap, clamp cleat and folded end.
        p=c+X*r.uniform(-.22,.19)*w+.072*n
        q=p+h*u+X*r.uniform(-.097,.115)-.05*n
        g.beam(p,q,.09,.084,'webbing' if j%3 else 'warm',.011,n)
        g.box(q,(.184,.157,.142),'glazed',.012)
        g.finish('cable_apron_%02d'%j,c)


def switchbacks():
    """Cable loops break out to the isolator behind the port frame.
    A separate half round return makes room for the accumulator access.
    """
    # The cables part under the bottom bracket for the filter.
    for i in (3,5):
        x = ST[i]
        g = Mesh()
        q = V((x-.427,1.844,-1.114))
        g.box(q,(.659,.392,.492),'spare',.029)
        g.box(q+P*.187,(.531,.055,.322),'graphite',.009)
        for j in range(3):
            p = q+P*.21+X*(j-1)*.139
            g.pin(p,p+.08*P,.049,'nickel',8)
            g.pin(p+P*.056,p+.122*P,.042,'tourniquet' if j==0 else 'keel',8)
        if i==3:
            pts=[(-.741,1.813,-1.02),(-1.131,1.868,-1.108),(-1.578,1.919,-1.208),
                 (-2.274,1.804,-1.14),(-2.688,1.696,-.937),(-2.723,1.647,-.652),
                 (-2.555,1.685,-.503),(-2.179,1.711,-.413)]
        else:
            pts=[(-.741,1.813,-1.075),(-1.002,1.841,-1.123),(-1.525,1.898,-1.034),
                 (-1.907,1.791,-.807),(-1.874,1.751,-.504),(-1.564,1.627,-.429),
                 (-1.241,1.599,-.353),(-.989,1.593,-.324)]
        for j,m in enumerate(('glazed','hose','blue','old') if i==3 else ('old','hose','casting')):
            route = [V((x+u-.073*j*sin(pi*k/7),y+.054*j*sin(pi*k/7),z+.083*j*cos(pi*k/7)))
                     for k,(u,y,z) in enumerate(pts)]
            g.hose(route,.033 if j else .05,m,6,3)
            p = route[0]
            g.pin(p-.133*X,p+.077*X,.056,'casting',8)
            p = route[-1]
            g.pin(p-.135*X,p+.082*X,.049,'warm',8)
        for k in (2,5):
            u,y,z=pts[k]
            p = V((x+u,y,z))
            if k==2:
                g.box(p+Z*.066+P*.046,(.083,.231,.287),'keel')
                g.box(p+P*.156+Z*.082,(.122,.055,.143),'glazed')
            else:
                g.box(p-X*.083+P*.051,(.324,.228,.082),'tourniquet' if i==3 else 'casting')
        p=V(pts[-1])+X*x
        g.box(p-.089*Z,(.165,.17,.333),'casting',.019)
        if i==5:
            g.beam(p,p+X*.219+Z*.187,.156,.125,'keel')
        else:
            g.beam(p,p-X*.032+Z*.247,.156,.129,'keel')
        g.finish('isolator_tail_%02d'%i,q)


def transfer_grips(g,x,y,z,w,h,i,part):
    """Short suit grips over the covers. Feet land on the cassette frame,
    leaving a glove space above the sewn envelope on the service side."""
    routes = {(3,2):(.47,.227,1.063,.172),
              (3,1):(.231,.843,.866,-.176),
              (1,0):(.41,.538,1.042,.221),
              (5,0):(.571,.285,.711,-.197)}
    if (i,part) not in routes:
        return
    a,b,l,theta=routes[i,part]
    u=X*cos(theta)+Z*sin(theta)
    v=u.cross(P)
    ax=(u,P,v)
    p=V((x+w*a,y+.337,z+h*b))
    for t in SIGNS:
        c=p+u*t*l*.5
        g.box(c-P*.294,(.227,.211,.203),'webbing',.025,ax)
        g.box(c-P*.175,(.204,.041,.169),'spare',.013,ax)
        g.pin(c-P*.163,c-P*.042,.066,'glazed',8,.034)
        g.box(c-P*.021,(.142,.115,.107),'casting',.016,ax)
        g.pin(c+P*.026,c+P*.052,.032,'nickel',6)
    g.profile(p,u,[(-l*.5,.033),(-l*.414,.039),(-l*.376,.032,'tourniquet'),
              (-l*.081,.031),(.097*l,.032,'glazed'),(.386*l,.032),(.399*l,.034,'spare'),
              (.5*l,.033)],8,'gold' if i!=5 else 'glazed')


def pump_hood():
    """A folded radiation cover over the top of the pump. Two widths of
    quilted foil, with a raised overlap and a clipped safety return at one end.
    """
    g = Mesh()
    x=ST[3]
    r=Random(SEED+146)
    # Both end frames tie into the upper brace.
    for u in (-3.34,-1.51):
        y=2.19*(1+2*(u+.51)/(L-1.02))
        p=V((x+u,y,1.952))
        g.beam(p,p-P*y,.111,.116,'casting',.012)
        g.box(p,(.224,.246,.203),'new',.021)
        g.box(p-P*y+Z*.067,(.163,.181,.309),'spare',.019)
        g.beam(p+V((0,.067-y,.161)),p+V((0,.814-y,-.181)),.107,.116,'glazed',.013)
    for j,(a,b,m) in enumerate(((-3.832,-2.244,'silvercloth'),(-2.228,-1.284,'flax'))):
        steps=round((b-a)/.085)
        prof=[(-.777,1.951),(-.691,2.14),(-.568,2.187),(-.339,2.163),
              (-.188,2.196),(.015,2.15),(.134,2.113),(.167,2.148),
              (.211,2.139),(.342,2.083),(.487,1.985),(.702,1.919),(.858,1.752),(.822,1.646)]
        n=len(prof)
        for k in range(steps+1):
            t=k/steps
            u=a+t*(b-a)
            for idx,(y,z) in enumerate(prof):
                offset=.022*cos(idx*.86+.9*k)+r.uniform(-.018,.016)
                g.p.append((x+u+r.uniform(-.004,.004),y+offset*.53,z+offset))
            if k:
                off=len(g.p)-2*n
                for idx in range(n-1):
                    o=off+idx
                    g.face((o,o+n,o+n+1,o+1),'spare' if idx in (0,6,7,12) else m,True)
        for u in (a+.043,b-.043):
            for (ay,az),(by,bz) in zip(prof[::2],prof[2::2]):
                g.beam((x+u,ay,az),(x+u,by,bz),.097,.068,'carbon',0,X)
        p=V((x+(a+b)*.5,.828,1.737))
        g.box(p,(b-a-.016,.106,.102),'casting',.012)
        g.box(p+X*.19,(.18,.163,.208),'spare',.015)
        g.pin(p+X*.19+P*.056,p+X*.19+P*.125,.042,'nickel',6)
    p=V((x-3.31,.814,1.763))
    g.hose([p,p+Z*.007-X*.41,p-Z*.101-X*.61,p-Z*.287-X*.533,
            p-Z*.363-X*.114,p-Z*.332+X*.175,p-Z*.142+X*.297,p+X*.351],.031,'old',7)
    g.box(p+X*.347,(.113,.211,.127),'tourniquet')
    g.finish('pump_hood',(x-2.524,0,1.91))


def test_lead():
    """Capped pressure transducer lead on a swivelling backshell. The end
    stays attached to the loom. Its small recoil lags the adjacent loop."""
    c = V((ST[3]+3.643,2.051,1.32))
    g=Mesh()
    g.box(c+Z*.257-P*.061,(.421,.459,.467),'spare',.039)
    g.box(c+Z*.196+P*.161,(.338,.059,.176),'casting',.014)
    for t in SIGNS:
        a = c+Z*.202+P*.181+X*.097*t
        g.pin(a,a+.067*P,.044,'nickel',6,smooth=False)
    g.pin(c-.061*P,c+.066*P,.114,'glazed',12)
    g.pin(c+.059*P,c+.129*P,.084,'carbon',10)
    g.pin(c+.121*P,c+.153*P,.062,'nickel',6,smooth=False)
    g.finish('sense_pivot',c)
    g=Mesh()
    route = [c+V(a) for a in ((0.,0.,0.),(.037,0.,-.337),(.17,-.025,-.578),
              (.26,-.031,-.929),(.171,.024,-1.279),(-.086,.071,-1.406),
              (-.509,.113,-1.336),(-.771,.089,-1.098),(-.721,.044,-.704))]
    g.hose(route,.036,'quartz',8,4)
    u=(route[1]-route[0]).normalized()
    g.profile(c,u,[(.061,.082),(.227,.081),(.339,.06,'glazed'),(.377,.054,'tourniquet')],10,'webbing')
    d=(route[-1]-route[-2]).normalized()
    q=route[-1]
    g.profile(q,d,[(-.144,.042),(-.093,.07),(-.037,.07,'tourniquet'),(.101,.075),
                (.11,.096,'keel'),(.175,.096,'glazed'),(.198,.075,'keel'),(.208,.067,'webbing')],10,'spare')
    # Short cord on the captive dust cap.
    g.hose([q+v*d+X*t+P*.017 for v,t in [(-.11,.023),(-.103,.134),(.012,.189),
                     (.167,.15),(.174,.065)]],.014,'old',5,3)
    for j in (3,6):
        a=route[j]
        u=(route[j+1]-route[j-1]).normalized()
        g.pin(a-.061*u,a+.061*u,.044,'glazed' if j==3 else 'keel')
    lead = g.finish('sense_lead',c)
    for f,a in ((-96,-.204),(-9,-.139),(38,-.084),(109,.211),(167,.049),(258,-.104),(374,-.02)):
        lead.rotation_euler.y=a
        lead.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
    lead.animation_data.action.name='SPINE_sense_recoil'
    base.sync(lead,'S2')
    # Leave the ferrules stiff. The centre of the cable bends a little
    # farther inboard while the tip is still coasting outboard.
    lead.shape_key_add(name='Rest')
    key=lead.shape_key_add(name='Relaxation')
    keys=lead.data.shape_keys
    keys.name='SPINE_sense_bend'
    for v in key.data:
        weight=max(0.,min(1.,(-v.co.z-.38)/.8))*max(0.,min(1.,(v.co.x+.84)/.62))
        v.co+=V((.047,-.138,.021))*weight*weight*(3-2*weight)
    for f,v in ((-70,.18),(16,.09),(78,.91),(133,.38),(197,.17),(385,.14)):
        key.value=v
        key.keyframe_insert(data_path='value',frame=f)
    keys.animation_data.action.name='SPINE_sense_drift'
    base.sync(keys,'S2')


def joint_tickets():
    # Service index strips past the inspection shoulders. A thin backing
    # plate holds the old stamped stock, occasionally with a fresh overlabel.
    # Only the bar pattern resolves here.
    g=Mesh()
    rng=Random(SEED+719)
    for i,t,u in ((1,1,7.41),(1,-1,5.69),(2,1,5.84),(2,-1,8.22),
                  (2,1,10.33),(3,-1,6.259),(3,1,7.752),(4,1,3.578),
                  (4,-1,3.713),(5,-1,5.994),(5,1,9.69),(7,1,3.686)):
        p=V((ST[i]+u,C+.207,t*D))
        theta=rng.uniform(-.08,.074)
        a=X*cos(theta)+Z*sin(theta)
        b=a.cross(P)
        ax=(a,P,b)
        w=rng.uniform(.42,.739)
        new=(i,t) in ((2,1),(4,-1),(5,1))
        g.box(p,(w,.082,.198),'keel' if new else 'spare',.017,ax)
        g.box(p+P*.041,(w-.043,.026,.157),'flax' if new else 'casting',0,ax)
        g.box(p+P*.058+a*(w*.5-.09),(.114,.014,.138),'tourniquet' if t>0 else 'webbing',0,ax)
        for j in range(4):
            q=p+P*.056+a*(-w*.424+.043+j*.063)
            g.box(q,(rng.uniform(.018,.053),.014,.074),'graphite' if new else 'silvercloth',0,ax)
    g.finish('inspection_stock',(ST[3],C,0))


def local_services():
    joint_tickets()
    test_lead()
    pump_hood()
    deck_harness()
    shunt_covers()
    switchbacks()
    shutter_bank()
    tray_guards()
    deflectors()
    corner_locks()
    flashings()
    jumpers()
    doubling_plates()
    for i,d,z,w in MANIFOLDS:
        manifold(i,d,z,w)
    for i,d,t in CROSS_FEEDS:
        feed_riser(i,d,t)

# Cold drive. Distances start at the common exit plane and increase towards the
# truss. The hollow bells and the four attitude nozzles on each pod all have
# their own inner wall and throat. Keep apertures unlit in every view.


def radial(a):
    return P*cos(a)+Z*sin(a)


def main_bell(i,origin):
    g = Mesh()
    tint = 'burnish' if i in BLUED else 'casting'
    # One turning, starting high inside the combustion chamber, following
    # the nozzle to its lip and returning over the cooling jacket.
    shape = [(7.34,.638),(6.094,.642,'graphite'),(5.49,.377,'graphite'),
        (5.331,.364),(5.118,.449),(4.47,.796),(3.65,1.13),(2.57,1.438),
        (1.304,1.681),(.22,1.806),(.018,1.82),(0,1.836,tint),
        (.023,1.878,tint),(.128,1.883,tint),(.153,1.862,tint),
        (.266,1.858,'carbon'),(1.333,1.73),(2.605,1.503),
        (3.683,1.217),(4.532,.906),(5.11,.592,'keel'),
        (5.298,.555,'keel'),(5.529,.609,'keel'),(6.141,.952,'casting'),
        (6.792,1.013,'casting'),(7.254,1.136,'keel'),(8.289,1.36,'keel')]
    g.profile(origin,X,shape,48,'carbon')
    # Weld beads, expansion flange, two interrupted bands and dark thermal straps.
    for dx,r,slope,w,m in ((.34,1.85,-.12,.076,tint),(1.41,1.72,-.18,.072,'keel'),
            (2.611,1.51,-.24,.108,'casting'),(3.94,1.126,-.37,.09,'keel'),
            (4.928,.699,-.54,.127,'casting'),(5.312,.572,.05,.224,'nickel')):
        g.profile(origin,X,[(dx-.03,r-.022),(dx,r+.041),(dx+w,r+.045+w*slope),
                            (dx+w+.029,r-.039+w*slope)],32,m,False)
    for j in range(8):
        a = (j+.13)*pi/4+i*pi/2
        u = radial(a)
        v = X.cross(u)
        p = origin+X*SWIVEL+u*.987
        g.box(p,(.881,.124,.148),'casting',.026,(X,u,v))
        q = p-u*.013+X*.36
        g.pin(q,q+u*.132,.075,'keel',6,smooth=False)
        # Four thrust links terminate below the spherical seat.
        if j%2:
            g.pin(p,p+u*.49+X*1.682,.1,'casting')
            g.pin(p+u*.214+X*.739,p+u*.473+X*1.601,.164,'new')
        else:
            # Coolant returns to the collector at the throat.
            p = origin+u*.581+X*5.28
            g.hose([p+X*dx+u*r+v*dz for dx,r,dz in [(0,0,0),(.17,.212,0),(.37,.422,.132),
                      (.58,.507,.304),(1.308,.63,.38),(1.994,.611,.434)]],.048,'nickel',6,3)
    g.profile(origin,X,[(6.921,1.077),(7.26,1.279),(7.805,1.338),(7.853,1.481,'casting'),
                (8.224,1.481,'keel'),(8.324,1.402)],24,'new',smooth=False)
    g.finish('bell_%02d'%i,origin)


def thrust_frame():
    g = Mesh()
    q = X*TAIL
    g.profile(q,X,[(7.53,1.114),(7.75,1.336),(8.7,1.531),(11.73,1.58),
                   (12.371,1.834),(A-TAIL-.88,2.14)],16,'keel',smooth=False)
    # Rear cap of the square spine, and a load ring in deep shadow behind the four bells.
    for d,w,h,m in ((.06,4.68,4.212,'keel'),(.28,5.114,4.669,'casting'),(.661,5.43,4.967,'keel')):
        g.box((A-d,0,0),(.302 if d>.1 else .12,w,h),m,.036)
    g.profile(q,X,[(7.835,4.628),(7.924,4.717),(8.783,4.717,'new'),(8.882,4.537),
                  (9.153,3.879),(9.225,1.512)],16,'keel',smooth=False,phase=pi/16)
    for dx in (7.916,8.711):
        g.profile(q,X,[(dx-.056,4.612),(dx,4.805),(dx+.074,4.805),(dx+.118,4.578)],
                  16,'casting',False,False,phase=pi/16)
    # Four paired thrust posts line up directly behind the main longerons.
    for i in range(N_MAINS):
        u = radial((i+.5)*pi/2)
        v = X.cross(u)
        a = q+SUPPORT*X+u*ENGINE_PCD*.5
        b = X*(A-.492)+V((0,C*(1 if u.y>0 else -1),D*(1 if u.z>0 else -1)))
        g.pin(a,b,.364,'new',10)
        g.pin(b-X*1.176,b,.454,'casting',12)
        for d in SIGNS:
            c = q+X*8.684+4.1*radial((i+.5+d*.364)*pi/2)
            g.beam(c,b,.342,.451,'casting',.043,u)
            g.beam(c,c.lerp(b,.157),.43,.574,'keel',.033,u)
            g.pin(c+X*.411,c+X*.411+u*.331,.125,'casting',8)
        # External feed pipe diverging into the distribution block.
        g.hose([a+X*dx+u*r+v*t for dx,r,t in [(.19,.116,.65),(.756,.259,.679),
             (1.33,.259,.699),(2.077,-.176,.698),(2.559,-.27,.675),(4.81,-.352,.54)]],.132,'keel',9,3)
        # Thick radial joint at each of the two pod roots.
        f = radial(i*pi/2)
        c = q+X*8.412+f*4.297
        g.box(c,(1.251,.861,1.727),'keel',.133,(X,f,X.cross(f)))
        g.box(c+X*.351+f*.46,(.37,.22,1.42),'casting',.06,(X,f,X.cross(f)))
    for s in SIGNS:
        # Racked equipment visible between the stays.
        p = X*(A-3.132)+Z*s*1.829
        g.box(p,(2.876,1.755,1.002),'keel',.121)
        for j in range(6):
            g.box(p+X*.425*(j-2.5)+Z*s*.462,(.218,1.652,.143),'new',.034)
    g.finish('thrust_frame',q+X*SUPPORT)


def jet_pod(s):
    g = Mesh()
    n = P*s
    p = X*(TAIL+POD_X)+n*4.817
    g.box(p,(1.771,1.136,1.611),'keel',.193)
    g.box(p-n*.41,(2.058,.413,1.81),'casting',.094)
    g.box(p+n*.497,(1.456,.184,1.316),'new',.057)
    for k in SIGNS:
        q = p+X*k*.376+n*.621
        g.box(q,(.539,.163,1.102),'casting',.041)
        for j in SIGNS:
            g.box(q+Z*.302*j+n*.077,(.302,.044,.316),'keel',.02)
    for d,t in JET_AXES:
        # Forward-facing jets are canted well clear of the long truss.
        a = V((d,.54*s,t)).normalized()
        q = p+X*.502*d+Z*.46*t+n*.112
        g.pin(q-a*.184,q+a*.424,.341,'casting',10,.216)
        g.pin(q+a*.38,q+a*.596,.21,'nickel',10,.142)
        g.profile(q,a,[(.452,.18),(.628,.182,'casting'),(.68,.161),(.941,.264),
                     (1.301,.33,'casting'),(1.38,.317,'nickel'),(1.351,.294,'nickel'),
                     (1.164,.266),(.752,.153),(.614,.085),(.466,.122)],18,'carbon')
    g.finish('trim_pod_%s'%('port' if s>0 else 'starboard'),p)


def stern():
    thrust_frame()
    for i in range(N_MAINS):
        n = radial((i+.5)*2*pi/N_MAINS)
        main_bell(i,TAIL*X+.5*ENGINE_PCD*n)
    for s in POD_SIDES:
        jet_pod(s)


def build():
    global COL
    COL = bpy.data.collections.new('SPINE')
    bpy.context.scene.collection.children.link(COL)
    materials()
    chords()
    stations()
    landing_pads()
    for i,x in enumerate(ST[:-1]):
        bay(i,x)
    rails()
    service_lines()
    grips()
    cassettes()
    harnesses()
    local_services()
    stern()
