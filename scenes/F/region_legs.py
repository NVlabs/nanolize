"""F / Eagle in orbit. Fixed, extended LM-5 landing gear.

The gear and primary frames, pad joints, strut datums and the hardware names
come from shared.eagle. Local -Y points outboard in each of the four frames.
In primary space +Z points up the tube, Z=0 is the trunnion. No dynamics.

Coordinates in metres. Gear indexes the factory frames. Part.store replaces
mesh data in place, preserving names and parenting. Jacket covers the main
struts, sleeve() the braces. For the S4 frame edges start with primary(),
compression() and secondary(). Front equipment is in ladder() and porch().
The only map is shared.kapton's foil displacement from the LEGS allocation.
"""
from collections import defaultdict
from math import sin, cos, pi, tau, radians, exp, sqrt
from random import Random
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Vector as V
import base
import shared


SEED = 50611
LEGS = base.LEGS
SIDES = (-1, 1)
HINGE = V(base.HINGE)
KNEE_X, KNEE_Y, KNEE_Z = 2.239 / 2, -2.996, 1.19
YOKE = .305                  # distance up from the pad as a fraction of length
BANDS = 10                   # retaining bands on each primary
SLEEVES = 4                  # pieces per primary including the piston boot
# Stations measured along the uncompressed primary, lowest first.
# Tape is concentrated at the neck, pickups and changes of film stock.
TIE_CENTERS = (
    (1.069,1.245,1.513,1.792,1.953,2.211,2.456,2.637),
    (1.053,1.314,1.498,1.763,1.916,2.234,2.425,2.612),
    (1.062,1.283,1.462,1.628,1.917,2.143,2.468,2.643),
    (1.041,1.201,1.466,1.687,1.990,2.156,2.346,2.616),
)
TIE_WIDTHS = (
    (36,29,49,24,33,39,25,43),
    (32,48,24,38,41,22,33,30),
    (47,22,32,37,55,31,40,26),
    (35,23,51,28,22,39,30,48),
)
SHROUD_CLIPS = (4,11,19,26)  # skin rows, four positions on each folded edge
RUNG_N, PITCH, RAIL = 9, .229, .508 / 2
STANDOFFS = (1,4,7)           # zero-based rung indices
FLAG_CASE = 1.20
STRAPS = ((-.501,.023),(.074,.042),(.527,.031))  # height about case centre, tail
RIB_N = 35
X, Y, Z = base.X, base.Y, base.Z
O = V((0, 0, 0))


def finishes():
    """Use the factory's film stocks and brushed alloy throughout."""
    def stock(name):
        return bpy.data.materials['LEGS_' + name]
    k = base.kit('LEGS')
    return SimpleNamespace(
        silver=stock('Skin 2024'), bright=stock('Machined lip'), dark=stock('Jet alloy'),
        carbon=stock('Pyromark'), gold=stock('Kapton thin'), amber=stock('Kapton 2mil'),
        copper=stock('Kapton 5mil'), nickel=stock('Nickel blanket'),
        black=stock('Black blanket'), tape=stock('Tape'),
        casting=k.mat('Tumbled aluminium','AAACA6',.71,.375,noise=69,bump=.00023),
        steel=k.mat('Pin steel','777973',.88,.235,noise=38,bump=.000071),
        seal=k.mat('Recessed seal','212023',.28,.455),
        varnish=k.mat('Inspection lacquer','CD552B',.17,.325),
        strap=k.mat('Anodised strip','D8D6CA',.65,.274,noise=32,bump=.000075),
    )


class Stock:
    """Index the inherited pieces by parent and factory name, including linked parts."""
    def __init__(self):
        self.parts = defaultdict(list)
        for ob in base.collection('LEGS').objects:
            if 'factory' not in ob:
                continue
            key = ob['factory'].split('.')[1]
            self.parts[ob.parent, key].append(ob)
        for parts in self.parts.values():
            parts.sort(key=lambda ob: ob.name)

    def __call__(self, parent, kind, index=0):
        return self.parts[parent, kind][index]


class Gear:
    def __init__(self, i, stock, mat):
        self.i = i
        self.label = LEGS[i]
        self.frame = base.obj('LEGS_' + self.label + ' gear')
        self.leg = base.obj('LEGS_' + self.label + ' primary')
        self.ball = self.frame.matrix_basis.inverted() @ V(base.PADS[i])
        self.L = (HINGE - self.ball).length
        self.joint = Z * ((YOKE - 1) * self.L)
        self.stock, self.m = stock, mat
        self.rng = Random(SEED + i * 137)

    def knee(self, s):
        return V((s * KNEE_X, KNEE_Y, KNEE_Z))


class Part:
    """One mesh for one type of hardware. All dimensions in parent metres."""
    def __init__(self):
        self.v, self.f, self.ids, self.smooth = [], [], [], []
        self.mats = {}

    def face(self, f, mat, smooth=False):
        self.f.append(f)
        self.ids.append(self.mats.setdefault(mat, len(self.mats)))
        self.smooth.append(smooth)

    def loft(self, rows, mat, caps=True, smooth=True, loop=False, crease=False):
        n, start = len(rows[0]), len(self.v)
        self.v.extend(p for row in rows for p in row)
        for j in range(len(rows) if loop else len(rows)-1):
            off = start + j*n
            next_row = start + ((j+1)%len(rows))*n
            for i in range(n):
                k = (i+1)%n
                q = (off+i,off+k,next_row+k,next_row+i)
                m = mat(i,j) if callable(mat) else mat
                if crease:
                    # Split each panel along its shorter free diagonal.
                    a,b,c,d = (self.v[v] for v in q)
                    if (b-d).length_squared < (a-c).length_squared:
                        q = q[1:] + q[:1]
                    self.face(q[:3],m,smooth)
                    self.face((q[0],q[2],q[3]),m,smooth)
                else:
                    self.face(q,m,smooth)
        if caps and not loop:
            last = start + (len(rows)-1)*n
            self.face(tuple(reversed(range(start,start+n))), mat(0,0) if callable(mat) else mat)
            self.face(tuple(range(last,last+n)), mat(0,len(rows)-2) if callable(mat) else mat)

    def sheet(self, front, back, mat, edge_mat=None, *, bonded=False):
        """Closed thin sheet. On a folded quad the front and back must
        break on the same diagonal, especially at a narrow raised seam.
        A fully buried adhesive face can stay a quad.
        """
        edge_mat = edge_mat or mat
        start = len(self.v)
        n,h = len(front[0]),len(front)
        offset = n*h
        self.v.extend(pt for grid in (front,back) for row in grid for pt in row)
        for j in range(h-1):
            for i in range(n-1):
                a = start+j*n+i
                q = (a,a+1,a+1+n,a+n)
                u,v,r,s = (self.v[k] for k in q)
                panel = q[1:]+q[:1] if (v-s).length_squared < (u-r).length_squared else q
                for tri in (panel[:3],(panel[0],panel[2],panel[3])):
                    self.face(tri,mat,True)
                    if not bonded:
                        self.face(tuple(k+offset for k in reversed(tri)),mat,True)
                if bonded:
                    self.face(tuple(k+offset for k in reversed(panel)),mat,True)
                for k,edge in enumerate((j==0,i==n-2,j==h-2,i==0)):
                    if edge:
                        b,c = q[k],q[(k+1)%4]
                        self.face((c,b,b+offset,c+offset),edge_mat)

    def turn(self, origin, axis, profile, mat, n=24, phase=0):
        """Surface of revolution around axis. Profile is (distance, radius)."""
        d = V(axis).normalized()
        u = d.orthogonal().normalized()
        v = d.cross(u)
        ring = [u*cos(phase+tau*i/n) + v*sin(phase+tau*i/n) for i in range(n)]
        rows = [[V(origin)+d*h+q*r for q in ring] for h,r in profile]
        self.loft(rows, mat, smooth=n>8)

    def rod(self, a, b, r, mat, n=16, bevel=0, phase=0):
        d = V(b)-V(a)
        h = d.length
        w = min(bevel,h*.45,r*.6)
        profile = [(0,r-w),(w,r),(h-w,r),(h,r-w)] if w else [(0,r),(h,r)]
        self.turn(a,d,profile,mat,n,phase)

    def sweep(self, path, r, mat, n=10):
        path = list(map(V,path))
        u = (path[1]-path[0]).orthogonal().normalized()
        rows = []
        for j,p in enumerate(path):
            a = (p-path[max(0,j-1)]).normalized()
            b = (path[min(j+1,len(path)-1)]-p).normalized()
            d = (a+b).normalized()
            v = d.cross(u).normalized()
            u = v.cross(d)
            rows.append([p+r*(u*cos(tau*i/n)+v*sin(tau*i/n)) for i in range(n)])
        self.loft(rows,mat)

    def store(self, name, parent, ob=None, sharp=36, facet=0):
        """Re-skin a supplied piece in place, or add a small detail assembly."""
        name = 'LEGS_' + name
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', self.ids)
        me.polygons.foreach_set('use_smooth', self.smooth)
        me.update()
        if sharp:
            me.set_sharp_from_angle(angle=radians(sharp))
        if facet:
            # Partial flat shading gives a pressed edge without a geodesic look.
            ns = [c.vector.copy() for c in me.corner_normals]
            for poly in me.polygons:
                if poly.use_smooth:
                    a = poly.normal
                    for index in poly.loop_indices:
                        ns[index] = ns[index].lerp(a,facet).normalized()
            me.normals_split_custom_set(ns)
        if ob is None:
            ob = bpy.data.objects.new(name, me)
            base.collection('LEGS').objects.link(ob)
            ob.parent = parent
        else:
            assert ob.parent == parent and ob.type == 'MESH'
            old = ob.data
            ob.modifiers.clear()
            ob.data = me
            ob.matrix_basis = Matrix.Identity(4)
            if old.users == 0:
                bpy.data.meshes.remove(old)
        return ob


def pin(p, center, out, r, m, phase, mark=False):
    """Shouldered washer, lock nut, visible pin end and lacquer across the flats."""
    p.turn(center,out,[(-.09*r,.92*r),(0,r),(.14*r,r),(.19*r,.94*r)],m.steel,24)
    p.rod(center+out*(.185*r),center+out*(.265*r),.82*r,m.bright,20)
    p.rod(center+out*(.25*r),center+out*(.57*r),.675*r,m.casting,6,.055*r,phase)
    p.rod(center+out*(.56*r),center+out*(.68*r),.35*r,m.steel,16,.04*r)
    p.rod(center+out*(.68*r),center+out*(.685*r),.135*r,m.seal,8)
    if mark:
        u = out.orthogonal().normalized()
        v = (u*cos(phase)+out.cross(u)*sin(phase))*r
        a = center+out*(.573*r)
        p.sweep([a+v*.33,a+v*.59,a+v*.62-out*.3*r,a+v*.78-out*.3*r],.061*r,m.varnish,6)


# ---- Bonded insulation ----------------------------------------------------

def pulled_film(source, name, stretch, rough, depth, metal=None, tint=None):
    """Retain shared.kapton and the supplied acg_foil002, changing the pull.
    Wrinkles on a tube elongate axially. A transverse one forms at each tie.
    """
    f = source.copy()
    f.name = 'LEGS_' + name
    nt = f.node_tree
    pick = lambda kind: next(n for n in nt.nodes if n.type == kind)
    tc = pick('TEX_COORD')
    vec = tc.outputs['Object']
    outputs = [l.to_socket for l in vec.links]
    scale = nt.nodes.new('ShaderNodeVectorMath')
    scale.operation = 'MULTIPLY'
    scale.inputs[1].default_value = stretch
    scale.location = (-982, -222)
    nt.links.new(vec,scale.inputs[0])
    for socket in outputs:
        nt.links.new(scale.outputs[0],socket)
    width = pick('MAP_RANGE')
    width.inputs[3].default_value = max(.04,rough-.155)
    width.inputs[4].default_value = rough+.155
    shader = pick('BSDF_PRINCIPLED')
    f.roughness = rough
    if metal is not None:
        f.metallic = metal
        shader.inputs['Metallic'].default_value = metal
    if tint:
        f.diffuse_color = shared._rgba(tint)
        shader.inputs['Base Color'].default_value = f.diffuse_color
    for node in nt.nodes:
        if node.type == 'BUMP':
            src = node.inputs['Height'].links[0].from_node.type
            node.inputs['Distance'].default_value = depth*{
                'TEX_NOISE':.054, 'TEX_VORONOI':.186, 'TEX_IMAGE':1.}[src]
    return f


def sleeve_finishes(m):
    m.boot = pulled_film(m.gold,'Piston film',(.95,.95,.29),.166,.0128,.96,'EEC46E')
    m.shadow = pulled_film(m.amber,'Aft piston film',(.95,.95,.35),.183,.012,.867,'E6B061')
    m.boot_lap = pulled_film(m.copper,'Aft heat overlap',(.88,.88,.29),.221,.008,.86,'C47742')
    m.boot_back = pulled_film(m.copper,'Piston heat face',(.93,.93,.31),.177,.011,.883,'B75B39')
    m.inside = pulled_film(m.copper,'Radiant shield',(.76,.76,.327),.169,.009,.892,'B0613C')
    m.shell = pulled_film(m.nickel,'Crush tube film',(1.19,1.19,.49),.172,.015,.947,'D4D1CB')
    m.doubled = pulled_film(m.copper,'Two layers',(.67,.67,.27),.197,.008,.922,'994B37')
    m.primed = pulled_film(m.amber,'Single overlap',(.83,.83,.39),.21,.010,.873,'D8854A')
    m.clad = pulled_film(m.nickel,'Dressed aluminium',(.97,.97,.38),.227,.011,.883,'CCC7BC')
    m.bright_fold = pulled_film(m.gold,'Fold highlight',(.66,.66,.206),.201,.006,.889,'EECA86')
    m.cuff = pulled_film(m.nickel,'Gathered silver',(1.,1.,.85),.196,.016,.899)
    k = base.kit('LEGS')
    m.beam = pulled_film(m.copper,'Beam blanket',(.76,.70,.66),.187,.010,.913,'AF593C')
    m.cross = pulled_film(m.amber,'Truss film',(.58,1.24,1.13),.165,.017,.952,'D69351')
    m.cross_tip = pulled_film(m.gold,'Truss end',(.61,1.19,1.13),.178,.015,.959,'DFAF63')
    m.under = pulled_film(m.copper,'Truss return',(.32,1.18,1.12),.176,.010,.91,'A65A36')
    m.spar = pulled_film(m.copper,'Diagonal skin',(1.09,.58,.41),.178,.0112,.94,'A34B31')
    m.orange = pulled_film(m.copper,'Diagonal lap',(.95,.62,.51),.201,.0127,.902,'C46A42')
    m.apron = pulled_film(m.black,'Outrigger wrap',(.82,.82,.92),.54,.0058,.103,'29292F')
    m.cover = k.mat('Stainless shield','98988E',.932,.264,noise=42,bump=.000108)
    m.rail = k.mat('Drawn side rail','929698',.895,.313,noise=78,bump=.000066)
    m.tread = k.mat('Extruded treads','A7AAA8',.948,.269,noise=86,bump=.000046)
    m.crown = k.mat('Polished crown','C1C1BB',.94,.226,noise=78,bump=.000058)
    m.fillet = k.mat('Welded return','676665',.862,.328,noise=87,bump=.00018)
    m.bracket = k.mat('Saddle extrusion','8A8782',.75,.325,noise=71,bump=.000085)
    m.shade = k.mat('Secondary shroud','353741',.19,.391,noise=26,bump=.00098)
    m.welt = k.mat('Rolled Pyromark edge','675F58',.47,.327,noise=37,bump=.00015)
    m.return_edge = k.mat('Pressed shroud seam','BBB7AE',.69,.31,noise=55,bump=.000068)
    m.cool = k.mat('Secondary return','303036',.221,.442,noise=30,bump=.00083)
    m.bind = k.mat('Blued clamp','827D76',.59,.30,noise=42,bump=.00019)
    m.loom = k.mat('Braid sleeve','817761',.43,.408,noise=115,bump=.00026)
    m.lock = k.mat('Cadmium lock','C8BB96',.66,.292,noise=70,bump=.00012)
    m.ferrule = k.mat('Piston wiper','C4C4B7',.68,.265,noise=58,bump=.00009)
    for coat in (m.shade,m.cool):
        # Poise between cool black and a satin grazing reflection. A broad
        # brushed patch at a time, as on the folded shields in LOOK 20.
        nt = coat.node_tree
        shader = next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
        pos = next(n for n in nt.nodes if n.type=='TEX_COORD')
        grain = nt.nodes.new('ShaderNodeTexNoise')
        grain.location = (-715,-480)
        grain.inputs['Scale'].default_value = 12.
        grain.inputs['Detail'].default_value = 2.
        nt.links.new(pos.outputs['Object'],grain.inputs['Vector'])
        tones = nt.nodes.new('ShaderNodeValToRGB')
        tones.location = (-408,-478)
        for e,k1,x in zip(tones.color_ramp.elements,(.57,1.57),(.22,.78)):
            e.position = x
            e.color = tuple(c*k1 for c in coat.diffuse_color[:3])+(1.,)
        nt.links.new(grain.outputs[0],tones.inputs[0])
        nt.links.new(tones.outputs[0],shader.inputs['Base Color'])
    m.link = pulled_film(m.nickel,'Link foil',(.46,.46,1.19),.186,.014,.921)
    m.lap = k.mat('Folded amber lap','9E5026',.79,.246,noise=64,bump=.00017)
    m.last = k.mat('Double thickness','683423',.71,.285,noise=38,bump=.00039)
    m.smoke = k.mat('Black return','382E2B',.52,.374,noise=40,bump=.00037)
    m.glue = k.mat('Burnished tape','E1AD5D',.75,.235,noise=88,bump=.00031)


def ramp(keys, s):
    for a,b in zip(keys,keys[1:]):
        if s <= b[0]:
            return a[1] + (b[1]-a[1])*(s-a[0])/(b[0]-a[0])
    return keys[-1][1]


def lift(p, height):
    return p+V((p.x,p.y,0)).normalized()*height


class Jacket:
    """Continuous cut of foil around a shock strut.

    Rows are placed in physical metres up from the pad. Tape edges are
    constraints of the mesh. They can cross the grain at any angle without
    leaving the crests exposed or standing a few mm clear of the folds.
    """
    N = 64
    def __init__(self, g, layer, radius, step, belts):
        self.g = g
        self.layer = layer
        self.belts = belts
        self.rng = Random(SEED+g.i*1000+layer)
        self.phase = self.rng.uniform(-pi,pi)
        self.radius = radius
        self.inset = (9,4,1,5)[layer]
        if g.i == 2:
            self.inset += (3 if layer==0 else 2)
        if layer==2:
            self.inset += (1,2,0,1)[g.i]
        self.cuts = {a for a,r in radius}
        self.pairs = []
        for s,w in belts:
            a,b = s-.5*w,s+.5*w
            self.cuts.update([a-.006,a,b,b+.006])
            self.pairs.append((a,b))
        # The finishing turns sit at four different biases around the tube.
        # Hold each bias through the entire width of the band, including
        # its two roll-offs. Ease back into the axial grain in the free span.
        self.slants = []
        for j in range(len(belts)):
            k = (j+3*g.i)%8
            slope = (.007,.016,.006,.021,.009,.0045,.014,.011)[k]
            a = self.phase + j*2.4 + (.44 if k==3 else 0)
            slope *= 1. if layer==2 else .49
            self.slants.append((slope*cos(a),slope*sin(a)))
        self.stations = []
        cuts = sorted(self.cuts)
        for a,b in zip(cuts,cuts[1:]):
            self.stations.append(a)
            if (a,b) in self.pairs:
                continue
            n = max(1,round((b-a)/step))
            self.stations.extend(a+(b-a)/n*j for j in range(1,n))
        self.stations.append(cuts[-1])
        self.rows = [self.ring(i,s) for i,s in enumerate(self.stations)]

    def ring(self, j, s):
        lo,hi = self.stations[0],self.stations[-1]
        f = self.phase
        end = min(hi-s,s-lo)
        steps = self.stations
        # Only jog the free rows, never the ends of a bay or the tape lands.
        jitter = 0 if s in self.cuts else min(s-steps[j-1],steps[j+1]-s)*.21
        slack = 1.
        crown = .002 if self.layer==2 else 0.
        pitch = .0025*cos(9*s+f)
        yaw = .002*sin(s*8+f)
        twist = 0.
        for i,(c,width) in enumerate(self.belts):
            d = max(0,abs(s-c)-width*.5)
            grip = exp(-(d/.018)**2)
            slack = min(slack,1.-.73*grip)
            if self.layer==2:
                crown -= (.0036+.0021*cos(i*2.34+f))*exp(-(d/.032)**2)
                crown += .0008*exp(-((d-.043)/.019)**2)
            elif self.layer==0:
                crown -= .0049*exp(-(d/.018)**2)
            angle = f + i*2.395
            influence = exp(-(d/(.059 if self.layer==2 else .043))**2)
            pitch = pitch*(1-influence) + self.slants[i][0]*influence
            yaw = yaw*(1-influence) + self.slants[i][1]*influence
            twist += .134*sin(1.4*angle)*influence
        # Keep both ends registered at the ball and hinge clearances.
        pitch *= min(1.,end/.039)
        yaw *= min(1.,end/.039)
        if self.layer in (0,2):
            twist += .127*sin(f+2.2)*exp(-((hi-s)/.079)**2)
        # Bunch the cloth just upstream of the ferrule. Between cuffs the
        # long hard folds change course slowly. The cut edge stays tucked.
        gather = exp(-((end-.029)/.029)**2)
        t = (s-lo)/(hi-lo)
        amp = (1.06 if self.layer==0 else 1.18)*slack*(1+.55*gather)
        amp *= .55+.45*min(1.,end*80)
        if self.layer==3:
            amp *= .18
        data = []
        if self.layer==2:
            close_belt = min(self.belts,key=lambda bw:abs(bw[0]-s))
        for i in range(self.N):
            a = tau*i/self.N
            ds = jitter*self.rng.uniform(-1.,1.)
            z = s + ds + pitch*cos(a)+yaw*sin(a)+.0019*sin(5*a+4*s+f)
            u = a + .028*sin(4*a+f) + .026*cos(3*a+s*2.1) + twist*.58
            u += self.rng.uniform(-.006,.006)
            h = u+twist+.11*sin(3*a+5*z+f)+.045*sin(8*a+z*2.3)
            long = abs(sin(6*h + .62*cos(3*h+f)+z*1.45))-.635
            blade = abs(sin(11*a+4*z+.98*sin(7*a-4*z+f)))-.636
            flute = sin(2*h+f+z*5)*.00163 + cos(3*a-z*3.4+f)*.0011
            rumple = self.rng.uniform(-.00092,.00092)*(.64+gather)
            dr = amp*(.0062*long+.0028*blade+flute+rumple)
            dr += gather*.0018*sin(6*a+40*z+f)
            # Twist and a short diagonal ridge from a compressed length.
            if self.layer==0:
                ridge = .51 + .046*cos(a+f) + .02*sin(3*a)
                dr += .0039*exp(-((t-ridge)/.032)**2) - .0024*exp(-((t-ridge-.037)/.025)**2)
            if self.layer in (0,2):
                # A few long knife folds form as a gore is pulled taut.
                # At the tape they close up and fan out again. The large
                # planes between them can reflect a clean slice of the Moon.
                phi = u+.54*twist+.124*sin(4*u+4*z+f)+.067*sin(7*u-5*z+f)
                fan = 4*phi+f+z*(1.23 if self.layer==2 else .61)
                valley = abs(sin(fan))
                shoulder = abs(sin(7*phi+f*.65+1.86*z))
                flute = .0054*sin(2*phi+f+4.7*z)+.0034*sin(3*phi-3.6*z+f)
                dr = dr*.585 + amp*(.0104*(valley-.65)+.0045*(shoulder-.635)+flute*.76)
                # Slack at the joint is squeezed into opposing bias creases.
                if self.layer==2:
                    d = abs(z-close_belt[0])-close_belt[1]*.5
                    q = d-.038-.016*cos(3*u+z*8+f)-.012*cos(5*u+z*5)
                    dr += .0047*slack*(exp(-(q/.014)**2)-.63*exp(-((q-.024)/.021)**2))
            rad = ramp(self.radius,s+ds) + dr + crown
            if self.layer==0:
                # Fan the material out from a few stress points. The slack
                # makes short opposing creases beside the two clamped edges.
                edge_space = sin(4*a+f+6*z)
                near = s-self.belts[-1][0]
                for d,hand,amount in ((s-.184,1,.0062),
                                      (near+.041,-1,.0057),
                                      (near-.042,1,.0048),
                                      (s-.677,-1,.0067)):
                    d -= .014*edge_space+.007*cos(9*a+f)
                    fold = exp(-(d/.010)**2)-.6*exp(-((d+.011*hand)/.009)**2)
                    rad += amount*fold*slack*(.69+.31*cos(4*a+d*5+f))
                phi = a+.19*sin(f+z*5.)+.043*cos(a*7+9*z)
                rad += .0031*slack*(abs(sin(13*phi))-.617)
            if self.layer==0 and self.inset<i<self.N//2-self.inset:
                # Narrow return is pulled across the leg. Longer folds gather
                # at the lap, leaving a small window of calmer reflection.
                edge = min(i-self.inset,self.N//2-self.inset-i)
                on_face = min(1.,.34*edge)*slack
                rad += .0034*cos(63*z+3*a+f)*on_face
                # Transverse compression on the little heat-facing panel.
                # Two interrupted folds taper across the long reflection.
                for place,slope in ((.302,.083),(.548,-.112)):
                    x = z-place-slope*cos(a+.5*f)-.009*sin(6*a)
                    crease = exp(-(x/.013)**2)-.5*exp(-((x+.019)/.017)**2)
                    rad += (.005+.002*sin(5*a+f))*on_face*crease
            data.append(V((rad*cos(u),rad*sin(u),z-self.g.L)))
        return data

    def store(self, front, back, lap):
        g,n,m = self.g,self.N,self.g.m
        a,b = self.inset,n//2-self.inset
        p = Part()
        # Back and outer skins are separate cut lengths. Narrower areas
        # of thick, darker film remain under the gathered edges of the laps.
        def material(i,j):
            inside = a<=i<b
            if self.layer not in (0,2):
                return back if inside else front
            h = (self.stations[j]+self.stations[j+1])*.5
            k = sum(c<h for c,w in self.belts)
            if self.layer==0:
                if inside and i==a:
                    return m.lap
                if i in (a-1,b) and k==2:
                    return m.bright_fold
                if k==1 and g.i==2 and inside:
                    return m.primed
                return back if inside else front
            # One length cut from a second roll. The overlap ends against a
            # band rather than changing the entire tube at a straight line.
            bay = (k+g.i*2)%9
            if inside:
                if i==b-2 and bay in (0,1,2,5):
                    return m.lap
                if bay in (1,2,6) and a+1<=i<b-1:
                    return m.doubled
                if bay in (5,8) and i>=a+2:
                    return m.primed
                return back
            if bay in (0,3,7) and (i>=b or i<a-1):
                return m.clad
            return front
        p.loft(self.rows,material)
        p.store(g.label+' blanket '+str(self.layer+1),g.leg,
                g.stock(g.leg,'Thermal sleeve',self.layer),sharp=48,facet=(.59,.45,.53,.22)[self.layer])
        # Narrow doubled hems. Each follows the actual edge of a foil gore.
        for idx,h in ((a,1),(b,-1)):
            outside,inside = [],[]
            for ring in self.rows:
                strip = [ring[idx+j] for j in (-1,0,1)]
                stand = [.0014,.0024,.00085][::h]
                outside.append([lift(v,d) for v,d in zip(strip,stand)])
                inside.append([lift(v,-.0011) for v in strip])
            lap.sheet(outside,inside,m.inside,m.lap,bonded=True)

    def tie(self, index, ob, stock, reverse):
        """Two narrow face returns and a real overlap, following two land rings."""
        a,b = self.pairs[index]
        lo,hi = [self.rows[self.stations.index(z)] for z in (a,b)]
        p = Part()
        n,f = self.N,self.inset
        depth = .00145
        p.loft([[lift(q,d) for q in ring] for ring,d in
                [(lo,-.001),(lo,depth),(hi,depth),(hi,-.001)]],
               lambda i,j: reverse if f<=i<n//2-f else stock,loop=True)
        # Short, slightly biased end where the installer finished the turn.
        start = (self.rng.randrange(n)+index*5)%n
        width = self.rng.choice((4,5,7,8))
        end = [(start+i)%n for i in range(width+1)]
        patch = []
        slant = self.rng.uniform(-.009,.009)
        for r,side in ((lo,-1),(hi,1)):
            patch.append([lift(r[i],depth+.00108+(.0027 if k==width-1 else 0.))+
                          Z*((.0025*side+slant)*k/width) for k,i in enumerate(end)])
        lapmat = (self.g.m.lap,self.g.m.last,self.g.m.glue)[(index+self.g.i)%3]
        p.sheet(patch,[[lift(v,-.00146) for v in row] for row in patch],lapmat,self.g.m.last)
        p.store('Bias cut tie',self.g.leg,ob)


def primary(g):
    """Gold piston boot, sliding neck, silver outer cylinder, trunnion cuff."""
    m,leg,L = g.m,g.leg,g.L
    joint = YOKE*L
    rnd = Random(SEED+g.i*43)
    # The tape at the foot of the leg is distinct from the ten retainers.
    boot_ties = [(.151,.023),(.421+rnd.uniform(-.035,.035),(.023,.026,.031,.021)[g.i])]
    retain = [(.771,.032)]
    retain.extend((s,w*.001) for s,w in zip(TIE_CENTERS[g.i],TIE_WIDTHS[g.i]))
    retain.append((L-.199,.035))
    plans = [
       ([(.113,.073),(.120,.088),(.130,.096),(.21,.106),(.37,.108),
         (.48,.103),(.671,.105),(.720,.101),(.741,.098),(.746,.089)],
        .0115,boot_ties,m.shadow if g.i==2 else m.boot,
        m.boot_lap if g.i==2 else m.boot_back),
       ([(.725,.088),(.735,.096),(.797,.099),(joint-.086,.104),(joint-.069,.098)],
        .012,retain[:1],m.cuff,m.inside),
       ([(joint+.067,.101),(joint+.085,.11),(1.144,.109),(1.42,.105),
         (2.045,.104),(2.52,.103),(L-.319,.102),(L-.267,.095)],
        .03,retain[1:-1],m.shell,m.inside),
       ([(L-.276,.097),(L-.254,.101),(L-.178,.091),(L-.094,.055),(L-.041,.046)],
        .016,retain[-1:],m.silver,m.inside),
    ]
    assert len(plans)==SLEEVES and len(retain)==BANDS
    p = Part()
    for layer,(profile,step,ties,front,back) in enumerate(plans):
        foil = Jacket(g,layer,profile,step,ties)
        foil.store(front,back,p)
        for j in range(len(ties)):
            if layer==0:
                ob = g.stock(leg,'Strut gold line',j)
                foiltape = m.glue
            else:
                i = (0,0,j+1,BANDS-1)[layer]
                ob = g.stock(leg,'Leg tape',BANDS-1-i)
                cut = (i+3*g.i)%10
                foiltape = (m.lap,m.tape,m.glue,m.last,m.lap,
                            m.tape,m.smoke,m.lap,m.glue,m.tape)[cut]
            depth = (j+g.i)%6
            underside = (m.lap,m.last,m.glue,m.lap,m.smoke,m.tape)[depth]
            foil.tie(j,ob,foiltape,underside if layer else m.lap)
    p.store('Staggered shield hems',leg,g.stock(leg,'Amber sleeve'))
    p = Part()
    # The primary leans across the pad. Relieve the inboard shoulder
    # above the lip seal so only the ball engages the turned shank.
    p.turn(-Z*L,Z,[(.063,.045),(.078,.048),(.085,.052),(.092,.063),(.097,.071),
                   (.104,.071),(.106,.069),(.134,.069),(.145,.066)],m.silver,32)
    p.rod(-Z*(L-.097),-Z*(L-.103),.072,m.steel,32)
    p.store('Piston into socket',leg,g.stock(leg,'Pad shaft'))


# ---- Fittings, joints and the lower V ------------------------------------

def extrude(part, origin, u, v, outline, thick, m, bevel=.0013):
    """CCW outline on two perpendicular axes. Form a rolled outer edge."""
    n = u.cross(v).normalized()
    poly = [x*u+y*v for x,y in outline]
    center = sum(poly,O.copy())/len(poly)
    edge = min(.35*thick,bevel)
    rows = [[origin+q+(center-q).normalized()*k+n*d for q in poly]
            for d,k in ((-thick*.5,edge),(-thick*.5+edge,0),
                        (thick*.5-edge,0),(thick*.5,edge))]
    part.loft(rows,m,smooth=False)


def axes(direction, normal=Z):
    """Tube cross section. First axis points towards 'normal'."""
    d = V(direction).normalized()
    b = d.cross(normal).normalized()
    a = b.cross(d)
    return a,b


def sleeve(part, start, end, profile, mat, rng, *, n=24, normal=Z, tension=1.,
           shape=1., wrinkle=1., seam=None, hem_mat=None, pleats=(), gather=None,
           ridges=()):
    """Cut a fitted tubular cover. Profile stations are fractions of the span.
    A superellipse section gives the flat flanks of the outer heat shields.
    """
    d = end-start
    x,y = axes(d,normal)
    ph = rng.uniform(-pi,pi)
    rows = []
    for j,station in enumerate(profile):
        t,rx = station[:2]
        ry = station[-1]
        edge = min(t,1.-t)
        pull = exp(-(edge/.092)**2)
        step = min(t-profile[max(0,j-1)][0],profile[min(j+1,len(profile)-1)][0]-t)
        layer = []
        for i in range(n):
            a = tau*i/n
            r = a+.022*sin(4*a+ph)+.043*sin(3*a+6*t)+.047*pull*wrinkle
            z = t+rng.uniform(-.27,.27)*step
            if pleats:
                r += rng.uniform(-.021,.021)
                z += .006*sin(3*a+ph+6*t)*min(1.,edge*31)
            f = abs(sin(4*r+ph+sin(t*7+2*r)+t*2.9*tension))-.644
            g = abs(sin(7*a-9*t*tension+ph+1.04*sin(11*t+3*r)))-.648
            slack = .083*f+.054*g+.017*cos(3*r+7*t)+rng.uniform(-.019,.017)
            rad = 1. + wrinkle*(.94+pull*.81)*slack
            if pleats:
                for at,tilt,width,orientation,strength in pleats:
                    tc = z-at-tilt*sin(r-orientation)-.009*sin(3*r+orientation)
                    # A broad face pressed into a sharp trough, with a
                    # shallower shoulder facing the trunnion.
                    envelope = .68+.32*cos(r-orientation)
                    distance = tc/width
                    dent = max(0.,1.-abs(distance)*.82)
                    peak = exp(-((distance-.94)/.9)**2)
                    rad += strength*envelope*(peak*.51-dent)
                # A long pinch from the two tape lands down each side.
                rad += .045*(abs(sin(2*r+ph+t*3.7))-.63)
            # Short bias folds on taut spans only. Opposed ridge and
            # valley, lifted most at the downturned seam.
            for loc,tilt,depth in ridges:
                delta = z-loc-tilt*sin(r+ph)-.005*cos(5*r+ph)
                rad += depth*(exp(-(delta/.013)**2)-.56*exp(-((delta+.018)/.02)**2))
            if gather is not None and gather-1 <= j <= gather+2:
                z = t + .0025*cos(a+ph) + .00046*sin(4*a+ph)
                if j in (gather,gather+1):
                    rad = 1.+(rad-1)*.35
            if i==seam:
                rad += .037
            u,v = cos(r),sin(r)
            if shape!=1.:
                u = (1 if u>=0 else -1)*abs(u)**shape
                v = (1 if v>=0 else -1)*abs(v)**shape
            layer.append(start+z*d+(x*(u*rx)+y*(v*ry))*rad)
        rows.append(layer)
    part.loft(rows,mat,crease=bool(pleats))
    if seam is not None and hem_mat:
        face,back = [],[]
        for layer in rows:
            strip = [layer[(seam+i)%n] for i in (-1,0,1)]
            radial = [((q-start)-d*((q-start).dot(d)/d.length_squared)).normalized()
                      for q in strip]
            face.append([q+h*u for q,u,h in zip(strip,radial,(.0015,.0028,.00085))])
            back.append([q-.0013*u for q,u in zip(strip,radial)])
        part.sheet(face,back,hem_mat)
    return rows


def compression(g):
    """Both shock links terminate in lugs between plates on a common barrel."""
    m, leg, h = g.m, g.leg, g.joint
    p = Part()
    p.turn(h,Z,[(-.091,.093),(-.086,.103),(-.076,.108),(.053,.105),
                (.062,.114),(.074,.114),(.085,.106)],m.steel,32)
    p.turn(h,Z,[(-.086,.099),(-.079,.112),(-.066,.112),(-.062,.108)],m.dark,32)
    p.turn(h,Z,[(-.083,.111),(-.081,.116),(-.076,.117),(-.067,.117),(-.064,.114)],
           lambda i,j:(m.dark,m.strap,m.ferrule,m.steel)[j],36)
    # The lower insulation steps under a narrow exposed retaining ring.
    # A second rim stands proud of the upper jacket with its edge rolled.
    p.turn(h,Z,[(.061,.110),(.066,.119),(.072,.120),(.082,.120),(.084,.116),
                (.086,.109)],lambda i,j:(m.steel,m.bright,m.bind,m.lock,m.steel)[j],36)
    sleeve(p,h-Z*.068,h+Z*.077,
           [(0,.106),(.06,.109),(.12,.115),(.23,.118),(.38,.117),(.54,.117),
            (.72,.117),(.86,.119),(.93,.113),(1,.109)],
           lambda i,j: (m.inside if 2<=i<17 and j in (2,3,4,5,6) else m.cuff),
           g.rng,n=36,normal=X,wrinkle=1.5,seam=16,hem_mat=m.lap)
    p.store('Shock cylinder seat',leg,g.stock(leg,'Compression collar'),facet=.26)
    p = Part()
    for s in SIDES:
        pivot,arm,out = link_pivot(g,s)
        # Two milled side plates with room for the arm's eye to enter.
        outline = [(-.063,-.048),(-.008,-.04),(.017,-.038),(.033,-.022),
                   (.04,0),(.033,.022),(.017,.038),(-.008,.04),(-.063,.048)]
        for side in SIDES:
            extrude(p,pivot+out*(.028*side),arm,Z,outline,.015,m.casting)
        p.rod(pivot-out*.043,pivot+out*.044,.019,m.dark,16)
        p.rod(pivot-out*.045,pivot-out*.033,.033,m.dark,18,.003)
        # The pin sits in a machined seat. A narrow rolled shoulder
        # stays light against the dark gasket when the recess is in shade.
        p.turn(pivot,-out,[(.041,.028),(.044,.032),(.048,.032),
                           (.051,.0305),(.052,.028),(.053,.024)],
               lambda i,j:(m.steel,m.ferrule,m.strap,m.casting,m.strap)[j],24)
        p.rod(pivot-out*.056,pivot-out*.052,.022,m.seal,18,.001)
        p.rod(pivot-out*.063,pivot-out*.055,.016,m.lock,6,.0023,phase=.41*s)
        p.rod(pivot-out*.064,pivot-out*.062,.006,m.dark,10)
        if s==(-1 if g.i in (1,3) else 1):
            # One witness stripe over the inboard nut and the exposed lip.
            v = (arm*.44-Z*(1 if g.i==2 else -1)).normalized()
            a = pivot-out*.064
            p.sweep([a+v*.007,a+v*.015,a+v*.017+out*.007,
                     a+v*.024+out*.010,a+v*.029+out*.012],.0028,m.varnish,6)
        # Bonding lug on the fixed cheek. The pin has a dark centre so
        # that its edge can be made out when lit only by the lunar disc.
        for end in SIDES:
            center = pivot-arm*.039-out*.035+Z*(end*.029)
            p.rod(center+out*.003,center-out*.006,.0108,m.steel,10)
            p.rod(center-out*.005,center-out*.011,.0077,m.ferrule,6,.001)
        # Small bent tail of the split pin.
        h0 = pivot-out*.057
        p.sweep([h0-arm*.019-Z*.01,h0-arm*.012,h0+arm*.017,
                 h0+arm*.025+Z*.006,h0+arm*.021+Z*.011,h0+arm*.009+Z*.005],
                 .0023,m.strap,6)
        pin(p,pivot+out*.035,out,.031,m,g.rng.uniform(-1.1,2.2),s==1)
        # Partial locking tab against the nut.
        p.rod(pivot+out*.047-arm*.025,pivot+out*.023-arm*.056,.0047,m.bright,8)
    p.store('Clevis and locked pivot',leg,g.stock(leg,'Yoke'))
    if g.i:
        contact_bridge(g)


def contact_bridge(g):
    '''One protected lead per probe. The foot team brings the cable under
    the boot. It stays under the insulation except where it bridges the
    collar, between the two clevises. Route and catches are reconstructed.
    '''
    p,m = Part(),g.m
    # Trapped in the two turns below the joint. A little allowance over
    # the transition between sleeves, foil patched at both entry points.
    hand = 1 if g.i==1 else -1
    across = (.014,.023,-.018,-.005)[g.i]
    def spot(x,y,z):
        return g.joint + V((x*hand+across,y,z))
    path = [spot(x,y,z) for x,y,z in (
        (.009,.063,-.308),(.005,.112,-.257),(-.003,.123,-.191),
        (.002,.118,-.145),(.006,.119,-.112),(.009,.129,-.077),
        (.012,.143,-.048),(.014,.149,.005),(.005,.148,.043),
        (-.011,.136,.074),(-.018,.121,.111),(-.014,.114,.177),
        (-.005,.064,.222))]
    p.sweep(path,.0065,m.loom,8)
    p.sweep([q+X*.006*hand+Y*.0012 for q in path],.0036,m.dark,6)
    for i in (2,4,9,11):
        pt = path[i]+X*.003*hand
        u = (path[i+1]-path[i-1]).normalized()
        # The two small feet of each saddle sink into the gathered wrap.
        p.turn(pt,u,[(-.011,.009),(-.008,.012),(.009,.012),(.011,.010)],
               m.lock if i%2 else m.ferrule,10)
        p.rod(pt-Y*.033,pt,.009,m.bind,8)
        if i in (2,11):
            p.rod(pt-Y*.028,pt-Y*.007,.017,m.lap,12,.0021)
    # A hand-folded shield traps each entry under the jacket. The
    # free end of the tapered channel rides over both cable jackets.
    for sign in SIDES:
        cut = -.317 if sign<0 else .229
        skin = []
        for step,(depth,width,height) in enumerate((
                (0.,.019,.091),(.016,.034,.106),(.035,.037,.116),
                (.056,.032,.122),(.068,.03,.127),(.076,.027,.129))):
            xx = (.007 if sign<0 else -.015)+.003
            row = []
            for t in (1.,.72,.44,.26,-.045,-.19,-.49,-.81,-1.):
                q = -sign*hand*t
                # Stakes hand the load to the underlying sheet on both
                # sides. The two centre faces are bent up over the lead.
                h = height-(height-.087)*abs(t)**1.31
                h += (.001+.001*step/5)*sin(4.7*step+9*t+g.i)
                row.append(spot(xx+q*width,h,cut-sign*depth+.006*q))
            skin.append(row)
        if sign>0:
            skin = [row[::-1] for row in reversed(skin)]
        # At the open end a narrow doubled hem curls into the darker layer.
        lower = [[pt-Y*.0031 for pt in row] for row in skin]
        p.sheet(skin,lower,m.primed if sign<0 else m.doubled,m.dark)
        k = -2 if sign<0 else 1
        p.sweep(skin[k],.0032,m.lock if sign<0 else m.bind,6)
    p.store(g.label+' contact lead bridge',g.leg)


def link_pivot(g,s):
    arm = V((s*.132,.094,0)).normalized()
    axis = arm.cross(Z)*s
    return g.joint+arm*.145,arm,axis


def link_axis(g,s):
    q,arm,axis = link_pivot(g,s)
    b = g.leg.matrix_basis@q
    a = g.knee(s)
    return a,b,(b-a).normalized(),g.leg.matrix_basis.to_quaternion()@axis


def heat_shield(p,g,front,rear,s,rng):
    """Joined halves of the black cover on each telescoping secondary.

    In LOOK 20 the long return is a visible narrow rebate. Each half has a
    bent lip and pressed corners. Let the bends open slightly between clips.
    The Z-side lip laps over the other on both sides of the link.
    """
    m = g.m
    u = (rear-front).normalized()
    x,y = axes(u)
    # Half-section from top to bottom, in millimetres. Two nested returns
    # at the side joint, the small catches sit above the fold.
    rim = [(63,25),(62,34),(60,37),(41,59),(36,63),(31,65),
           (-3,71),(-6,72.3),(-9,71.8),(-10,67.6),(-10,63.1),
           (-17,62.8),(-18,67.4),(-21,68.5),(-39,63.5),
           (-44,61),(-62,37),(-64,31),(-65,22)]
    # The factory folds alternate. The return overlaps the darker panel
    # by a little more on one of the covers of each pair.
    bias = (-4 if s<0 else 5) + (1,-2,0,2)[g.i]
    rim = [(a+bias,b) if 6<=i<=13 else (a,b) for i,(a,b) in enumerate(rim)]
    rim += [(a,-b) for a,b in reversed(rim)]
    # The seam has a slightly different bias on every installation.
    phase = rng.uniform(-pi,pi)
    spans = [(0,.864),(.005,.921),(.013,.97),(.025,.98),
             (.035,.991)]
    spans.extend((k/22,1.) for k in range(1,22))
    spans.extend([(.965,.99),(.974,.984),(.985,.983),(.99,.967),(1.,.897)])
    rows = []
    snaps = SHROUD_CLIPS
    # Deepest at the four riveted stations. The edges of both formed
    # sheets still align. A broad rake on the free flats shows the pull
    # of a clamp without giving the cover the texture of the foil inside.
    dents = [(t+rng.uniform(-.03,.03),rng.choice((-1.,1.))*rng.uniform(.02,.07),
              rng.uniform(.026,.064),rng.uniform(2.4,5.7)) for t in (.14,.38,.69,.874)]
    for ix,(t,k) in enumerate(spans):
        layer = []
        end = min(t,1.-t)
        swell = sin(3.7*t+phase)*1.45 - (2.6 if ix in snaps else 0.)
        # Keep the lip straight and its depth consistent. Disturb only the
        # long panels, with the worst deviations near the end cuffs.
        r = .039*sin(3*t+phase)+.012*cos(5*t+phase)
        for a,b in rim:
            slip = .92*cos(t*15+a*.026+.047*b+phase)+.47*sin(a*.11+2*t)
            rise = a+.64*cos(t*9+b*.046+phase)+.31*sin(21*t+phase)
            flare = b+(1 if b>0 else -1)*(swell+slip)
            free = min(1.,end*14.) * (.26+.74*min(1.,abs(a+10-bias)/38))
            phi = a*.013+b*.012+phase
            buckle = 1.05*sin(23*t+phi)+.64*sin(52*t-2*phi)
            for at,tilt,width,press in dents:
                w = (t-at-tilt*cos(phi*1.44))/width
                buckle += press*(.52*exp(-((w+.81)/.91)**2)-exp(-(w**2)))
            rise += buckle*free*a/63.
            flare += buckle*free*b/70.
            z = t+.0026*cos(a*.034+.024*b+phase)*min(1.,end*52.)
            layer.append(front.lerp(rear,z) + .001*k*(
                x*(rise*cos(r)-flare*sin(r))+y*(rise*sin(r)+flare*cos(r))))
        rows.append(layer)
    def coating(i,row):
        if row in (0,1,28,29):
            return m.bind
        j = min(i, len(rim)-2-i)
        if j in (9,10,11):
            return m.seal
        if j in (7,8):
            return m.return_edge
        if j in (6,12):
            return m.welt
        if j>=13:
            return m.cool
        return m.shade
    p.loft(rows,coating)
    # A dark, narrow spring band behind one pair of catches. Shift it
    # with the flange it holds. A shallow pressed buckle lies underneath.
    band = 12 if (s<0) != (g.i in (0,2)) else 18
    center = rows[band]
    k = (.44 if s>0 else .33) + (.00,.026,-.02,.018)[g.i]*s
    pair = [[a.lerp(b,k) for a,b in zip(center,rows[band+side])] for side in SIDES]
    # Turn the two cut edges inwards over the cover. The top land stays
    # dark, leaving two narrow ridges to catch the return from the Moon.
    inner = fold_over(pair,u,-.0026)
    lips = fold_over(pair,u,.00135)
    shoulder = [[a.lerp(b,.16) for a,b in zip(row,center)] for row in pair]
    outer = fold_over(shoulder,u,.00325)
    p.loft([inner[0],lips[0],*outer,lips[1],inner[1]],
           lambda i,j: (m.steel,m.strap,m.welt,m.ferrule,m.steel,m.bind)[j],loop=True)
    underside = outer[0][18].lerp(outer[1][19],.5)
    extrude(p,underside,u,y,[(-.017,-.014),(.012,-.014),(.016,-.008),
                         (.016,.009),(.01,.014),(-.017,.014)],.009,m.bind)
    p.rod(underside,underside-x*.008,.0074,m.ferrule,8,.0015)
    # Two end bindings pressed into the lobes, dark across the broad flats,
    # a rolled metallic edge where the exposed piston comes through.
    for i,j in ((2,4),(-5,-3)):
        pair = [rows[i],rows[j]]
        inside = fold_over(pair,u,-.0028)
        outside = fold_over(pair,u,.0027)
        p.loft([inside[0],*outside,inside[1]],
               lambda k,t: (m.ferrule,m.bind,m.return_edge,m.steel)[t],loop=True)
    for ix in snaps:
        for sign in SIDES:
            index = 5 if sign>0 else -6
            pt = rows[ix][index].lerp(rows[ix][index+sign],.65)
            normal = (.14*x+sign*y).normalized()
            p.rod(pt-.005*normal,pt+.002*normal,.0098,m.seal,10,.0014)
            finish = m.strap if sign==s else m.ferrule
            p.rod(pt+.001*normal,pt+.0058*normal,.0069,finish,8,.00165)
            if ix in (snaps[0],snaps[-1]):
                # Short leaf fastens both sides across the folded joint.
                z = rows[ix][index+sign*8] + sign*.002*y
                top = pt+normal*.001
                p.sweep([top,top-x*.013+normal*.002,z,z-x*.003-y*sign*.004],
                        .0046,m.bind,6)
    # Wide stepped rim visible beyond the black halves. A narrow black
    # lip between two metal lands separates the foil from the cover.
    p.turn(rear,u,[(-.006,.046),(.001,.061),(.009,.061),(.012,.057),
                   (.023,.055),(.026,.052),(.028,.047)],
            lambda i,j: (m.seal,m.welt,m.ferrule,m.bind,m.ferrule,m.steel)[j],24)
    p.rod(rear+u*.026,rear+u*.033,.050,m.seal,20)


def secondary(g,j,s):
    """From the folding knuckle to the pin of the shock absorber.
    A folded rectangular Pyromark heat shield covers the inboard end.
    """
    m = g.m
    a,b,u,axis = link_axis(g,s)
    length = (b-a).length
    rng = Random(SEED+g.i*35+6*j)
    p = Part()
    p.rod(b-axis*.019,b+axis*.019,.035,m.steel,20,.0016)
    p.turn(b,-u,[(.015,.022),(.041,.023),(.047,.035),(.071,.036),
                  (.077,.03),(.147,.03)],m.casting,16)
    p.rod(b-u*.065,b-u*.07,.037,m.dark,16)
    p.rod(b-u*.057,b-u*.064,.0375,m.strap,18,.0013)
    p.rod(a+u*.086,b-u*.072,.036,m.steel)
    # Loose bright wrapper under the black shoe. Pinch the two ends into
    # the small rings and leave a flatter reflective strip on the belly.
    span = [(0,.043),(.012,.046),(.05,.047)]
    span += [(.05+i*.034,.048+rng.uniform(-.001,.0015)) for i in range(1,27)]
    span += [(.954,.046),(.978,.042),(1,.037)]
    # One turn of foil tape around the exposed length. The two edges
    # are shared with the pinched cover to follow the crinkles exactly.
    sub = 21+(g.i+2*j)%4
    span[sub] = (span[sub][0],.046)
    span[sub+1] = (span[sub][0]+.026,.0455)
    link = sleeve(p,a+u*(length*.49),b-u*.079,span,m.link,g.rng,n=28,
           wrinkle=1.29,tension=.74,seam=16,hem_mat=m.bright,gather=sub)
    band = link[sub:sub+2]
    inside = fold_over(band,u,-.0009)
    outside = fold_over(band,u,.0016)
    p.loft([inside[0],*outside,inside[1]],
           lambda i,k: (m.glue if (g.i+j)%2 else m.lap) if k==1 else m.steel,loop=True)
    p.turn(b,-u,[(.074,.032),(.078,.041),(.094,.042),(.099,.04)],m.glue,24)
    p.rod(b-u*.089,b-u*.093,.043,m.lap,24)
    p.store(g.label+' shock link',g.frame,g.stock(g.frame,'Secondary brace',j),facet=.37)
    # Vary the amount of overlap on each pair of secondary struts.
    p = Part()
    offset = rng.uniform(-.018,.012)
    front = a+u*(.134+offset)
    rear = b-u*(.387+.018*g.i-.006*s)
    heat_shield(p,g,front,rear,s,rng)
    p.store(g.label+' secondary heat shield',g.frame,g.stock(g.frame,'Brace insulation',j),
            sharp=36,facet=.153)
    p = Part()
    sleeve(p,a+u*.036,front+u*.019,
        [(0,.047),(.14,.052),(.26,.058),(.37,.061),(.56,.057),(.74,.052),(.93,.049),(1,.048)],
        m.cuff,rng,n=20,wrinkle=1.28)
    p.turn(front,-u,[(-.005,.053),(.002,.061),(.014,.061),(.018,.059),
                  (.021,.053)],lambda i,k: (m.steel,m.lap,m.ferrule,m.seal)[k],20)
    p.store('Inboard coupling',g.frame,g.stock(g.frame,'Knee lug',j),facet=.42)


def downlocks(g):
    """Pinned lower truss knuckles. Captive latch against the deployed stop."""
    m = g.m
    pins = Part()
    for j,s in enumerate(SIDES):
        out = X*s
        h = g.knee(s)
        p = Part()
        p.turn(h,out,[(-.099,.021),(-.086,.028),(-.079,.038),(-.062,.04),
                      (.055,.04),(.068,.046),(.077,.046)],m.steel,18)
        p.store('Knuckle shaft',g.frame,g.stock(g.frame,'Knee hinge',j))
        p = Part()
        sleeve(p,h-X*.069,h+X*.067,
               [(0,.053),(.05,.065),(.22,.075),(.39,.083),(.68,.081),
                (.87,.077),(.96,.069),(1,.052)],m.cuff,g.rng,n=22,wrinkle=1.38)
        p.store('Knuckle cover',g.frame,g.stock(g.frame,'Knee collar',j),facet=.42)
        p = Part()
        for k in SIDES:
            extrude(p,h+out*(.061*k),Y,Z,
                [(-.054,-.033),(-.019,-.068),(.033,-.066),(.097,-.015),
                 (.148,.041),(.133,.083),(.072,.088),(-.016,.051),(-.054,.017)],
                .018,m.steel)
        extrude(p,h+out*.076,Y,Z,
                [(.019,.027),(.08,.035),(.133,.073),(.134,.091),
                 (.097,.097),(.068,.067),(.024,.066)],.017,m.casting)
        p.rod(h+out*.068+Y*.114+Z*.075,h+out*.091+Y*.114+Z*.075,.014,m.dark,10)
        p.rod(h+out*.09+Y*.114+Z*.075,h+out*.098+Y*.114+Z*.075,.01,m.bright,6)
        # A folded corner retainer under the knuckle between the two
        # cheeks. Keep a crescent of silver above the dark inner gasket.
        for k in SIDES:
            r = h+X*(k*.046)
            p.turn(r,X*k,[(-.009,.066),(-.006,.076),(.005,.076),(.008,.067)],
                   lambda i,jj: (m.seal,m.bind,m.lock)[jj],16)
        shoe = h+Y*.008-Z*.078
        extrude(p,shoe,X,Y,[(-.068,-.026),(.068,-.026),(.068,.026),
                             (.042,.048),(-.044,.048),(-.068,.024)],.013,m.bind)
        for k in SIDES:
            seat = shoe + X*(k*.047)
            p.rod(seat-Z*.011,seat,.014,m.dark,10)
            p.rod(seat-Z*.018,seat-Z*.01,.010,m.ferrule,6,.0014)
        p.store('Stopped latch',g.frame,g.stock(g.frame,'Fold lock',j))
        pins.rod(h+out*.068,h+out*.074,.05,m.dark,20)
        pin(pins,h+out*.074,out,.033,m,g.rng.uniform(-1,1),mark=s==1)
        pin(pins,HINGE+out*.152,out,.033,m,g.rng.uniform(-1,1))
        # Wire swaged above the pin. Its curved corner can catch a hairlight.
        pins.sweep([h+out*.09+Z*.014,h+out*.092+Z*.035-Y*.012,
                    h+out*.087+Z*.044,h+out*.086+Z*.055+Y*.054,
                    h+out*.094+Z*.075+Y*.116],.0022,m.bright,6)
        secondary(g,j,s)
    pins.store(g.label+' downlock pins',g.frame)


def deck_foot(s):
    return V((.839*s,-base.APOTHEM-.029,base.LM_FLOOR-.02))


def deck_head(s):
    return V((.83*s,-base.APOTHEM+.007,base.DECK-.195))


def folding_mount(g,j,s):
    """Cardinal lower pickup. The joint is seated in the ends of the floor
    beams. Leave only the edge of the spring drum and its end fittings clear.
    """
    m, a, out = g.m, deck_foot(s), s*X
    p = Part()
    p.turn(a,out,[(-.106,.021),(-.093,.028),(-.082,.039),(-.072,.051),
                  (.065,.051),(.068,.062),(.099,.062),(.107,.059)],m.steel,24)
    for side in SIDES:
        extrude(p,a+out*(side*.065),Y,Z,
           [(-.113,-.041),(-.08,-.092),(.011,-.091),(.101,-.05),
            (.113,.108),(.029,.115),(-.068,.07)],.019,m.casting)
    p.rod(a+out*.101,a+out*.108,.045,m.seal,22)
    pin(p,a+out*.107,out,.036,m,g.rng.uniform(-1.3,2.9))
    p.store(g.label+' lower hard point',g.frame,g.stock(g.frame,'Truss pin',j))
    p = Part()
    # A split heat sock ends shy of the cheek and retracting stay.
    sleeve(p,a+Y*.027+Z*.02,a+Z*.136-Y*.048,
           [(0,.081),(.05,.09),(.2,.097),(.38,.093),(.57,.095),(.78,.091),(1,.068)],
           m.copper,g.rng,n=20,wrinkle=1.5,seam=5,hem_mat=m.glue)
    p.store(g.label+' deck socket '+str(j+1),g.frame)


def wrap_patch(p,rows,index,low,high,axis,material,edge,depth=.0026):
    '''A little tape bridge across a gore. Give each edge a bite below
    the face of the film and tip the cut to one side at its free end.
    '''
    rings = rows[index:index+2]
    outer,inner = fold_over(rings,axis,depth),fold_over(rings,axis,-.0018)
    a,b = [],[]
    for n in range(low,high):
        j = n%len(rings[0])
        shift = (n-low)/(high-1-low)
        width = .55+.21*shift
        start = (.06+.11*shift) if low%2 else (.21-.19*shift)
        a.append([outer[0][j].lerp(outer[1][j],f) for f in (start,start+width)])
        b.append([inner[0][j].lerp(inner[1][j],f) for f in (start,start+width)])
    p.sheet(list(zip(*a)),list(zip(*b)),material,edge)


def cross_tube(g):
    m = g.m
    p = Part()
    a,b = (g.knee(s) for s in SIDES)
    # Front and aft see a wider run of deep film. No separation or scorching.
    profile = [(0,.039),(.012,.047),(.026,.048)]
    profile += [(i/55,.041+g.rng.uniform(-.0017,.0022)) for i in range(2,54)]
    profile += [(.974,.047),(.987,.046),(1,.038)]
    broad = g.i in (0,2)
    # Join the two cuts of foil under a short, biased turn of tape. Set up
    # closely spaced rings to show the foil folding under this joint.
    lap = (15,42,17,38)[g.i]
    center = profile[lap][0]
    half = (.0047,.0051,.0056,.0048)[g.i]
    profile[lap:lap+1] = [(center-half-.003,.042),
                          (center-half,.0398),
                          (center+half,.04),
                          (center+half+.003,.0423)]
    def coating(i,j):
        if j in (1,2,55,56):
            return m.cuff
        if 3<=i<=(15 if broad else 12):
            return m.under if j<=lap+1 else (m.doubled if broad else m.beam)
        if j>lap+1:
            return m.beam if broad else m.cross_tip
        return m.cross
    folds = [(.074,.024,.11),(.163,-.037,.12),(.445,.026,.14),
             (.55,-.037,.098),(.827,.031,.14),(.911,-.026,.11)]
    rows = sleeve(p,a+X*.066,b-X*.066,profile,coating,g.rng,
                  n=24,normal=Y,seam=15,hem_mat=m.lap,wrinkle=1.38,tension=.69,
                  gather=lap+1,ridges=folds)
    band = rows[lap+1:lap+3]
    outer = fold_over(band,X,.002)
    inner = fold_over(band,X,-.0009)
    p.loft([inner[0],*outer,inner[1]],lambda i,j: m.glue if i<13 else m.lap,loop=True)
    # Transverse hand-cut strips at the long seam. Follow the local pleat
    # all the way over to the inboard half of the beam.
    for ix,row in enumerate((5+g.i,lap+4,50-g.i)):
        low = (11,12,13)[(ix+g.i)%3]
        wrap_patch(p,rows,row,low,low+(8 if ix==1 else 9),X,
                   (m.tape,m.lap,m.glue)[(ix+g.i)%3],m.steel,.0043)
    for s in SIDES:
        node = g.knee(s)
        p.turn(node,-X*s,[(.032,.035),(.06,.046),(.092,.046),(.106,.044)],m.link,18)
        p.rod(node-s*X*.11,node-s*X*.126,.049,m.glue,20)
    p.store('Tie beam with foil joint',g.frame,g.stock(g.frame,'Cross tube'),sharp=42,facet=.55)


def fold_link(g,j,s):
    """Slender returning drag link, braced to the deployed catch."""
    m = g.m
    a = deck_foot(s)-Z*.068-Y*.046+X*s*.028
    b = g.knee(s)+Y*.065-Z*.011+X*s*.016
    u = (b-a).normalized()
    p = Part()
    p.rod(a,b,.0195,m.steel,14)
    p.rod(a.lerp(b,.15),a.lerp(b,.7),.022,m.dark,14,.0016)
    for off,sign in ((a,1),(b,-1)):
        p.turn(off,u*sign,[(0,.029),(.037,.03),(.053,.027),(.094,.027),(.103,.022)],m.silver,14)
        p.rod(off-X*.026,off+X*.026,.031,m.steel,16,.003)
        p.rod(off+X*s*.026,off+X*s*.031,.016,m.bright,6)
    p.store('Drag link',g.frame,g.stock(g.frame,'Strut link',j))


def folding_truss(g,j,s):
    """Foil-covered hinge beam and its tucked stay."""
    m = g.m
    a = deck_foot(s)+Z*.039
    b = g.knee(s)+Z*.012
    u = (b-a).normalized()
    p = Part()
    p.rod(a-Z*.051,a+u*.135,.044,m.dark)
    p.rod(b-u*.185,b,.042,m.steel)
    profile = [(0,.042),(.014,.052),(.046,.058),(.075,.055)]
    profile += [(k/24,.05+g.rng.uniform(-.001,.001)) for k in range(2,22)]
    profile += [(.918,.058),(.937,.059),(.953,.055),(.982,.05),(1,.041)]
    idx = 6 if j else 17
    edge = 8+((g.i*4+3*j)%12)
    def facing(i,k):
        if k in (0,1,25,26,27):
            return m.cuff
        if i>=11:
            return m.beam if k<edge else m.spar
        return m.amber if k<edge else m.orange
    rows = sleeve(p,a+u*.038,b-u*.042,profile,facing,
           g.rng,n=24,wrinkle=1.24,tension=.82,seam=idx,hem_mat=m.lap,
           ridges=((.113,.045,.14),(.746,-.046,.127),(.892,.039,.16)))
    for k in (edge,22):
        wrap_patch(p,rows,k,idx-4,idx+5,u,m.lap if k==edge else m.glue,m.steel,.0034)
    p.rod(a+u*.119,a+u*.133,.059,m.lap,20)
    p.rod(b-u*.156,b-u*.143,.057,m.glue,20)
    p.store(g.label+' folding stay',g.frame,g.stock(g.frame,'Lower folding truss',j),facet=.36)
    fold_link(g,j,s)
    folding_mount(g,j,s)


def lower_frame(g):
    downlocks(g)
    cross_tube(g)
    for j,s in enumerate(SIDES):
        folding_truss(g,j,s)


# ---- Fixed outriggers -----------------------------------------------------

def trunnion(g):
    """Triangular cap over the upper pickup, backed by two heavy ears."""
    m,h = g.m,HINGE
    p = Part()
    outline = [(-.101,-.031),(-.079,-.069),(-.044,-.073),(.044,-.073),(.079,-.069),
               (.101,-.031),(.103,.022),(.068,.074),(.042,.085),(-.042,.085),
               (-.068,.074),(-.103,.022)]
    extrude(p,h+Y*.006,X,Z,outline,.118,m.casting,.006)
    for s in SIDES:
        extrude(p,h+X*s*.071,Y,Z,[(-.071,-.017),(-.052,-.063),(.058,-.041),
                (.117,.022),(.101,.092),(-.003,.089),(-.07,.047)],.026,m.steel,.0035)
    p.turn(h,-Y,[(.048,.055),(.065,.058),(.071,.056),(.079,.039)],m.strap)
    p.rod(h-Y*.077,h-Y*.087,.035,m.dark,20,.001)
    p.rod(h-Y*.085,h-Y*.091,.026,m.silver,8,.0015)
    p.rod(h-Y*.09,h-Y*.0925,.017,m.steel,22)
    p.rod(h-Y*.092,h-Y*.093,.009,m.seal,6)
    p.store('Trunnion cap',g.frame,g.stock(g.frame,'Landing trunnion'))
    p = Part()
    p.rod(h-X*.154,h+X*.154,.044,m.casting,24,.006)
    p.store('Load pin',g.frame,g.stock(g.frame,'Hinge'))
    for j,s in enumerate(SIDES):
        p = Part()
        p.turn(h,X*s,[(.082,.05),(.095,.058),(.105,.061),(.122,.059),(.131,.047),
                      (.148,.043),(.153,.04)],m.bright,20)
        p.store('Pin shoulder',g.frame,g.stock(g.frame,'Hinge stud',j))
        p = Part()
        a = h+X*s*.069-Y*.051-Z*.032
        p.rod(a,a-Y*.012,.014,m.dark,12)
        p.rod(a-Y*.011,a-Y*.021,.011,m.bright,6,.001)
        p.store('Trunnion keeper',g.frame,g.stock(g.frame,'Cap nut',j))


def diagonal(g,j,s):
    m = g.m
    a = deck_foot(s) + Z*.055
    b = HINGE + X*s*.065 + Y*.036
    u = (b-a).normalized()
    p = Part()
    p.rod(a,b,.042,m.casting,16)
    profile = [(0,.063),(.013,.076),(.029,.079),(.048,.081),(.063,.074)]
    profile += [(k/32,.0695+g.rng.uniform(-.0018,.002)) for k in range(3,30)]
    profile += [(.93,.064),(.947,.065),(.966,.063),(.979,.057),(1,.042)]
    idx = 7 if s<0 else 23
    edge = 12+((g.i*5+j*7)%17)
    def film(i,k):
        if k<3 or k>33:
            return m.doubled
        inside = (i-idx)%30 < 14
        if inside:
            return m.spar if k<edge else m.orange
        return m.beam if k<edge else m.spar
    rows = sleeve(p,a,b,profile,film,g.rng,n=30,wrinkle=.92,tension=.65,
           seam=idx,hem_mat=m.lap,ridges=((.075,.054,.12),(.893,-.067,.13)))
    for k in (5,edge):
        wrap_patch(p,rows,k,idx-3,idx+4,u,m.tape if k==5 else m.lap,m.last,.0033)
    p.rod(a+u*.094,a+u*.108,.079,m.beam,22)
    p.rod(b-u*.049,b-u*.032,.059,m.lap,18)
    p.store(g.label+' diagonal shield',g.frame,g.stock(g.frame,'Diagonal',j),facet=.45)


def fold_over(rows, axis, height):
    out = []
    for row in rows:
        center = sum(row, O.copy())/len(row)
        fold = []
        for p in row:
            a = p-center
            fold.append(p+height*(a-axis*a.dot(axis)).normalized())
        out.append(fold)
    return out


def upper_beam(g,j,s):
    """Paired black blankets gather around the landing trunnion.
    A nearly flat top, soft belly and small pressure dimples along the seams.
    """
    m = g.m
    a = deck_head(s)
    b = HINGE + X*(s*.056) + Y*.018 + Z*.009
    u = (b-a).normalized()
    p = Part()
    stations = [(0,.117,.099),(.022,.144,.121),(.046,.149,.129)]
    h = [(0,.15),(.34,.158),(.83,.127),(.94,.096)]
    w = [(0,.117),(.54,.108),(.92,.081)]
    for k in range(3,44):
        t = k/47
        stations.append((t,ramp(h,t),ramp(w,t)))
    stations.extend([(.93,.105,.1),(.954,.091,.084),(.975,.08,.067),(1,.054,.047)])
    rng = Random(SEED+365+g.i*13+j)
    pleats = [(slot+rng.uniform(-.017,.017),rng.uniform(.075,.14)*(-1)**k,
               rng.uniform(.029,.048),rng.uniform(-pi,pi),rng.uniform(.157,.234))
              for k,slot in enumerate((.144,.343,.55,.721,.869))]
    rows = sleeve(p,a,b,stations,lambda i,k: m.carbon if i in (16,17) else m.apron,
                  g.rng,n=34,shape=.592,wrinkle=.84,tension=1.13,pleats=pleats,
                  seam=(22 if s>0 else 12),hem_mat=m.carbon)
    p.store(g.label+' outboard beam',g.frame,g.stock(g.frame,'Upper outrigger',j),
            sharp=49,facet=.22)
    p = Part()
    # An irregular overlap covers the three-sided pickup joint.
    start = 19 if s>0 else 4
    stop = start+11
    cuff = fold_over(rows[:11],u,.0042)
    backing = fold_over(rows[:11],u,-.0009)
    p.sheet([row[start:stop] for row in cuff],[row[start:stop] for row in backing],m.black)
    p.store('Corner flap',g.frame,g.stock(g.frame,'Heat strip',j),facet=.36)
    p = Part()
    fold = fold_over(rows[9:11],u,.0065)
    backing = fold_over(rows[9:11],u,-.0005)
    p.sheet([row[start-2:stop+2] for row in fold],
            [row[start-2:stop+2] for row in backing],m.lap)
    p.store('Corner restraint',g.frame,g.stock(g.frame,'Anchor',j))
    p = Part()
    # Small isolated foil patches over the fastening heads along the seam.
    run = fold_over(rows,u,.008)
    for k in (5,9,17,26,37):
        pt = run[k][start+2]
        v = (pt-a-u*(pt-a).dot(u)).normalized()
        p.rod(pt-v*.014,pt+v*.002,.0085,m.tape,8)
        p.rod(pt+v*.001,pt+v*.005,.0047,m.bright,6)
    ix = 31 if s>0 else 3
    p.sweep([row[ix] for row in run[1:6]],.007,m.silver,8)
    p.store('Beam attachments',g.frame,g.stock(g.frame,'Attachment',j))
    p = Part()
    sleeve(p,a+Y*.025,a-Y*.151,
           [(0,.116,.105),(.09,.141,.119),(.32,.145,.134),(.61,.148,.118),
            (.76,.143,.117),(.94,.14,.119),(1,.126,.101)],
           lambda i,k: m.apron if k in (1,2,3,4) else m.beam,g.rng,n=22,shape=.66,
           wrinkle=1.4,seam=5,hem_mat=m.lap)
    p.store('Deck end cap',g.frame,g.stock(g.frame,'Outrigger fitting',j),facet=.52)
    p = Part()
    p.rod(a+Z*.109,a+Z*.165,.041,m.dark,16,.002)
    p.rod(a+Z*.164,a+Z*.175,.034,m.silver,6,.0023)
    p.store('Beam head stud',g.frame,g.stock(g.frame,'Outrigger stud',j))


def upper_frame(g):
    trunnion(g)
    for j,s in enumerate(SIDES):
        upper_beam(g,j,s)
        diagonal(g,j,s)


# ---- Front equipment ------------------------------------------------------

def rounded_box(rx,ry,rad,steps=3):
    flat = []
    for i,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for j in range(steps+1):
            u = pi*.5*(i+j/steps)
            flat.append((a*(rx-rad)+rad*cos(u),b*(ry-rad)+rad*sin(u)))
    return flat


def steps():
    """Side view in AS11-44-6581. A dogleg brings the two upper steps
    closer to the tube. Preserve the pitch down both portions of the rail.
    """
    centers = [V((0,-.139,-.337))]
    for i in range(1,RUNG_N):
        dy = -.038 if i<=2 else 0.
        centers.append(centers[-1]+Y*dy-Z*sqrt(PITCH*PITCH-dy*dy))
    return centers


def ladder_rails(g,rungs):
    m = g.m
    for j,s in enumerate(SIDES):
        p = Part()
        lo,hi = rungs[-1],rungs[0]
        kink = rungs[2]
        d = (hi-kink).normalized()
        # A bent extrusion with two narrow flats, broad round shoulders
        # facing out. The edges turn the sky into fine dark lines.
        profile = [(lo-Z*.044,.82),(lo-Z*.041,1),(kink-Z*.055,1),
                   (kink-Z*.02,1),(kink+d*.02,1),(kink+d*.055,1),
                   (hi+d*.026,1),(hi+d*.03,.84)]
        ring = rounded_box(.014,.017,.0125,5)
        p.loft([[pt+Y*y*k+X*(s*RAIL+x*k) for x,y in ring] for pt,k in profile],
               lambda k,t: m.steel if t in (0,6) else m.rail)
        for end,u in ((lo-Z*.044,-Z),(hi+d*.03,d)):
            pt = end+X*s*RAIL
            p.rod(pt-.004*u,pt+.001*u,.0105,m.bind,12,.0008)
            p.rod(pt,pt+.002*u,.0065,m.dark,8)
        p.store('Bent ladder rail',g.leg,g.stock(g.leg,'Ladder rail',j))
        # Small channel behind the rail. The shadow stops short of each end.
        p = Part()
        for a,b in zip([lo-Z*.026,kink],[kink,hi]):
            p.rod(a+X*(s*RAIL)+Y*.016,b+X*(s*RAIL)+Y*.016,.004,m.steel,8)
        p.store('Return flange '+str(j+1),g.leg)


def ladder_rungs(g,rungs):
    m = g.m
    swages = Part()
    rng = Random(SEED+141)
    for i,c in enumerate(rungs):
        p = Part()
        # Pitch and rung centres stay on the jig. The swaged tube ends
        # pull the crown slightly out of plane. No surface wear in flight.
        bow = rng.uniform(-.0013,.0017)
        roll = .013 if i==6 else rng.uniform(-.0045,.0055)
        r = .0128 + rng.uniform(-.00024,.00018)
        def center(x):
            q = x/RAIL
            return c+X*x+Z*(x*roll+bow*q*q)-Y*(.0012*q*q)
        # The central length of the tube is burnished a little brighter.
        # The reflections break where a bracket embraces the tube.
        span = (-.248,-.206,-.108,-.048,0.,.048,.108,.206,.248)
        circle = [Y*cos(tau*j/20)+Z*sin(tau*j/20) for j in range(20)]
        p.loft([[center(x)+u*r for u in circle] for x in span],
               lambda k,j: m.crown if 2<=j<=5 else m.tread)
        for s in SIDES:
            a = center(RAIL*s)
            axis = X*s
            swages.turn(a,axis,[(-.031,.0126),(-.028,.0158),(-.018,.0163),
                 (-.014,.0195),(-.011,.0195),(-.006,.017),(.005,.014)],
                 lambda k,j: (m.fillet,m.bracket,m.strap,m.fillet,m.steel,m.rail)[j],16)
            swages.rod(a+axis*.009,a+axis*.016,.0121,m.fillet,16,.0016)
            swages.rod(a+axis*.016,a+axis*.018,.0064,m.casting,8)
            if i in STANDOFFS:
                pt = center(.082*s)
                swages.rod(pt-axis*.0085,pt+axis*.0085,.0148,m.lock,14,.0013)
        p.store('Step '+str(i+1),g.leg,g.stock(g.leg,'Rung',i))
    swages.store('Ladder swages',g.leg)


def ladder_standoffs(g,rungs):
    """Shallow yokes wrapped in silver foil behind three steps. The
    diagonal trusses stay on the inboard side of the main leg.
    """
    m = g.m
    tabs = Part()
    for j,i in enumerate(STANDOFFS):
        c = rungs[i]
        p = Part()
        for s in SIDES:
            # Side plates pick up real collars around the rung.
            a = c + X*(s*.051)
            b = V((a.x,-.069,a.z-.018))
            p.rod(a,b,.013,m.casting,12)
            p.rod(a-X*.01,a+X*.01,.018,m.steel,16,.001)
        p.rod(c-X*.06,c+X*.06,.017,m.silver,18)
        b = V((0,-.086,c.z-.018))
        # A shallow flare on the underside of each insulating bag, drawn
        # toward an amber hem. Keep both exposed ends of each step clear.
        def bag(i,k):
            if 7<=i<=14 and k in (2,3):
                return m.lap if j!=1 else m.glue
            if k in (7,8) and j!=1 and 8<=i<=14:
                return m.glue if j==0 else m.lap
            if k==9:
                return m.cuff
            return m.shell if j!=2 else m.cuff
        pinch = (.014,.019,.016)[j]
        sleeve(p,b,c-Y*(.023+.0014*j),
               [(0,.044,.057),(.13,.049,.063),(.26,.053,.066),(.36,.051,.072),
                (.54,.043,.071),(.62,.042,.074),(.80,.035,.067),
                (.88,.03,.058),(.95,.023,.049),(.99,pinch,.038),(1,.007,.029)],
               bag,g.rng,wrinkle=1.74,shape=.584,n=22)
        # Short black tabs, cut off at unequal angles in silver folds.
        x = (-.018,.007,-.006)[j]
        tabs.sweep([b+V((x-.005,-.012,.041)),b.lerp(c,.54)+V((x,0,.04)),
                    c+V((x,.006,.029)),c+V((x+.004,-.023,.021)),
                    c+V((x+.005,-.026,.008))],.0063,m.seal,6)
        p.store('Insulated step bracket',g.leg,g.stock(g.leg,'Standoff',j),facet=.42)
    tabs.store('Folded tabs',g.leg,g.stock(g.leg,'Standoff',3))


def plaque_cover(g,rungs):
    """Bowed stainless steel over the still concealed 229 x 194 mm plaque."""
    m = g.m
    center = rungs[5].lerp(rungs[6],.5)
    p = Part()
    # A thin, curved plate behind the removable cover. It cannot be read
    # in flight. Its rolled edges are caught in small saddle brackets.
    def plate_point(i,z,r):
        a = .229/.121*(i/30-.5)
        return V((r*sin(a),-r*cos(a),center.z+z))
    def plate(r):
        return [[plate_point(i,z,r) for i in range(31)] for z in (-.097,.097)]
    p.sheet(plate(.122),plate(.120),m.silver)
    for s in SIDES:
        for k in SIDES:
            anchor = plate_point(15+11*s,.078*k,.121)
            v = V((anchor.x,anchor.y,0)).normalized()
            p.rod(anchor-.027*v,anchor+.001*v,.01,m.dark,10)
            p.rod(anchor,anchor+.006*v,.008,m.casting,8)
    def point(u,w,relief):
        # The edges sweep back to the strut. Small rolled upper and lower lips.
        return V((.16*sin(u),.019-(.17+relief)*cos(u),center.z+w))
    profile = [(-.099,-.004),(-.099,.001),(-.095,.003),(-.091,0),
               (.091,0),(.095,.003),(.099,.001),(.099,-.004)]
    rows = [[point(-.79+1.58*i/24,z,d) for i in range(25)] for z,d in profile]
    inner = [(-.0975,-.004),(-.0975,-.00035),(-.095,.0011),(-.091,-.0018),
             (.091,-.0018),(.095,.0011),(.0975,-.00035),(.0975,-.004)]
    p.sheet(rows,[[point(-.79+1.58*i/24,z,d) for i in range(25)] for z,d in inner],m.cover)
    for s in SIDES:
        p.sweep([pt[0 if s<0 else -1] for pt in rows],.0034,m.steel,8)
        lip = [point(.787*s,-.092,0),point(.787*s,.092,0)]
        side = [v+Y*.014-X*s*.022 for v in lip]
        # A short folded cheek closes the opening behind the side lip.
        q = list(zip(lip,side))
        if s<0:
            q = [row[::-1] for row in q]
        p.sheet(q,[[v-X*s*.002 for v in row] for row in q],m.cover)
        for d in SIDES:
            a = point(.686*s,.086*d,0)
            p.rod(a+Y*.058-X*s*.036,a-Y*.004,.005,m.bright,10)
        bar = center+Z*(s*PITCH*.5)
        for side in SIDES:
            anchor = bar+X*(side*.079)
            p.rod(anchor,point(side*.52,.091*s,-.003),.0075,m.silver,10)
            p.rod(anchor-X*.008,anchor+X*.008,.017,m.strap,16,.001)
    catch = point(.736,.012,0)
    p.sweep([catch-X*.016-Y*.012,catch+X*.019-Y*.011,catch+X*.027-Y*.023-Z*.009],
            .0055,m.glue,8)
    p.store('Unopened plaque',g.leg,g.stock(g.leg,'Plaque cover'))


def flag_case(g):
    """Late stowage, behind the viewer-left rail. A thin folded U channel
    protects a separately insulated bag. Three differently cut strap returns.
    """
    m = g.m
    a = V((-RAIL+.004,-.128,-1.258))
    p = Part()
    # Sheet is .0016 m. Its rounded U opens toward the ladder.
    arc = [(-.038,-.049),(-.038,.016),(-.036,.025),(-.029,.033),
           (-.019,.036),(.021,.036),(.032,.032),(.037,.024),(.038,.014),(.038,-.05)]
    rim = [(.0364,-.05),(.0364,.014),(.0354,.023),(.03,.031),(.02,.0344),
           (-.019,.0344),(-.028,.0314),(-.034,.025),(-.0364,.016),(-.0364,-.049)]
    p.loft([[a+V((x,y,z)) for x,y in reversed(arc+rim)] for z in (-FLAG_CASE/2,FLAG_CASE/2)],
           m.cover)
    for s in SIDES:
        p.rod(a+X*(.037*s)-Y*.048-Z*.598,a+X*(.037*s)-Y*.048+Z*.598,.0026,m.strap,8)
        extrude(p,a+Z*(.592*s),X,Y,rounded_box(.0375,.034,.006),.005,m.steel,.001)
    sleeve(p,a-Z*.594,a+Z*.594,
           [(0,.021,.023),(.013,.032,.028),(.022,.032,.032)]
           +[(i/32,.031,.032) for i in range(1,32)]
           +[(.98,.03,.033),(.995,.031,.027),(1,.024,.021)],
           lambda i,k: m.black if 11<i<17 else m.link,g.rng,n=20,normal=X,
           shape=.71,seam=16,hem_mat=m.lap)
    p.store('Flag kit thermal shield',g.leg,g.stock(g.leg,'Flag kit shield'),facet=.27)
    for j,(z,tail) in enumerate(STRAPS):
        p = Part()
        # Straps are tightened against the channel. End fittings reach the back
        # of the rail without passing through the nearest rung.
        section = rounded_box(.041,.046,.008,2)
        c = a+Z*z-Y*.006
        p.loft([[c+V((x*k,y*k,w+x*(.03-.022*j))) for x,y in section]
                for w,k in ((-.012,.932),(-.012,1),(.012,1),(.012,.932))],m.strap,loop=True)
        # The front band turns around the rail on a shallow saddle. Each
        # fold has its own take-up. Recessed seat bears on the shield.
        rail = V((-RAIL,-.215,c.z))
        saddle = rounded_box(.0215,.022,.015,3)
        w = (.013,.016,.011)[j]
        def band(x,y,scale,dz):
            return rail+V((x*scale,y*scale,dz+x*(.09-.081*j)))
        p.loft([[band(x,y,k,dz) for x,y in saddle] for dz,k in
                ((-w,.62),(-w,.96),(-w+.002,1),(w-.002,1),(w,.96),(w,.62))],
               lambda i,k: m.bind if k==2 else m.steel,loop=True)
        p.rod(c-Y*.04,c-Y*.082,.013,m.bracket,12)
        pt = rail-.021*Y-.004*X
        p.rod(pt+.004*Y,pt-.003*Y,.009,m.fillet,12)
        p.rod(pt-.002*Y,pt-.006*Y,.0067,m.ferrule,6)
        for side in SIDES:
            offset = c+X*side*.04
            end = rail+X*side*.019
            p.sweep([offset,offset-.045*Y,end+.013*Y,end],
                    .0056,m.steel if j!=1 else m.lock,6)
        # Turn back the free end onto the side of the channel.
        tab = c-X*.041
        path = [tab-Y*.017,tab-Y*.014-X*.002+Z*.011,
                tab-Y*.013-X*.0015+Z*tail]
        p.sheet([[v+Y*.009,v-Y*.009] for v in path],
                [[v+Y*.009+X*.003,v-Y*.009+X*.003] for v in path],m.strap,m.dark)
        p.rod(path[-1]+X*.004,path[-1]-X*.003,.006,m.steel,6)
        ob = g.stock(g.leg,'Shield strap',j) if j<2 else None
        p.store('Shield band '+str(j+1),g.leg,ob)


def ladder(g):
    rungs = steps()
    ladder_rails(g,rungs)
    ladder_rungs(g,rungs)
    ladder_standoffs(g,rungs)
    plaque_cover(g,rungs)
    flag_case(g)


# ---- Porch ---------------------------------------------------------------

def round_bends(points,trim=.041,steps=7):
    path = [points[0]]
    for a,c,b in zip(points,points[1:],points[2:]):
        d = min(trim,(a-c).length*.43,(b-c).length*.43)
        p = c+d*(a-c).normalized()
        q = c+d*(b-c).normalized()
        for i in range(steps+1):
            t = i/steps
            path.append(p.lerp(c,t).lerp(c.lerp(q,t),t))
    path.append(points[-1])
    return path


def corrugations(g, deck, loc):
    """Reuse the 35 tread objects and give them one rolled sheet profile."""
    m = g.m
    cross = [(-.0152,-.001),(.0152,-.001),(.0152,.001),(.012,.002),
             (.009,.004),(.006,.010),(.003,.011),(-.003,.011),(-.006,.01),
             (-.009,.004),(-.012,.002),(-.0152,.001)]
    p = Part()
    p.loft([[V((x,y,z)) for y,z in cross] for x in (-.392,.392)],m.silver)
    for i in range(RIB_N):
        ob = g.stock(deck,'Corrugation',i)
        if i==0:
            p.store('Roll formed tread',deck,ob,sharp=51)
            rib = ob.data
        else:
            old = ob.data
            ob.data = rib
            if not old.users:
                bpy.data.meshes.remove(old)
        ob.location = loc+V((0,.529-.031*i,.031))


def handrails(g, deck, loc):
    m = g.m
    for j,s in enumerate(SIDES):
        # The handrails stand well clear of the hatch. Their outer ends are
        # nearly vertical where a descending glove takes the first grip.
        path = round_bends([loc+V((.365*s,y,z)) for y,z in
                           ((-.49,.041),(-.437,.34),(-.124,.34),(.076,.041))],.053)
        ob = g.stock(deck,'Handrail',j)
        cu = ob.data
        cu.bevel_depth = .0133
        cu.bevel_resolution = 2
        sp = cu.splines[0]
        sp.points.add(len(path)-len(sp.points))
        sp.points.foreach_set('co',[v for pt in path for v in (*pt,1.)])
        for index,(start,d) in enumerate(((path[-1],path[-2]),(path[0],path[1]))):
            p = Part()
            u = (d-start).normalized()
            p.turn(start,u,[(-.014,.025),(.002,.024),(.008,.021),
                            (.011,.018),(.032,.018),(.034,.016)],m.steel,16)
            p.rod(start+u*.029,start+u*.036,.0176,m.bright,14)
            # Folded toe plate bolts through side channel rather than sheet.
            extrude(p,start-Z*.005,X,Y,[(-.031,-.036),(.031,-.036),(.031,.036),
                     (-.031,.036)],.008,m.casting)
            for k in SIDES:
                q = start+Y*(.026*k)+X*(.017*s)
                p.rod(q-Z*.002,q+Z*.006,.0063,m.strap,6)
            p.store('Flanged rail feet',deck,g.stock(deck,'Handrail flange',j*2+index))


def underside(g, deck, loc):
    """A dark bonded sheet under the porch with small compressed corners."""
    m = g.m
    rng = Random(SEED+351)
    rows = []
    for j in range(22):
        y = 1.132*(.5-j/21)
        row = []
        for i in range(17):
            x = .806*(i/16-.5)
            d = min(.403-abs(x),.566-abs(y))
            a = min(1,d*21)
            u = x+rng.uniform(-.013,.013)*a
            v = y+rng.uniform(-.012,.012)*a
            z = -.042-a*(.004*abs(sin(17*u+6*v))+.003*abs(sin(33*v-17*u))
                         +rng.uniform(-.0017,.0016))
            row.append(loc+V((u,v,z)))
        rows.append(row)
    p = Part()
    p.sheet(rows,[[V((pt.x,pt.y,loc.z-.03)) for pt in row] for row in rows],m.apron)
    for k in (0,-1):
        p.sweep([row[k] for row in rows],.0047,m.lap,8)
        p.sweep(rows[k],.0042,m.dark,8)
    p.store('Platform backing',deck,g.stock(deck,'Porch base'),facet=.47)


def porch_supports(g, deck, loc):
    m = g.m
    for j,s in enumerate(SIDES):
        p = Part()
        # Two thin forward stays. An aft foot bolts to the top of the
        # descent deck, leaving the ascent stage free to lift clear.
        a = HINGE+V((s*.061,.014,.05))
        b = loc+V((s*.338,-.513,-.047))
        d = (b-a).normalized()
        p.rod(a,b,.0148,m.steel,18)
        for foot,along in ((a,d),(b,-d)):
            p.turn(foot,along,[(0,.023),(.034,.023),(.047,.018),(.076,.018)],
                   m.silver,14)
        p.rod(a-X*.022,a+X*.022,.024,m.dark,12,.002)
        p.rod(b-Y*.036,b+Y*.036,.021,m.silver,12,.001)
        p.rod(b-Y*.042,b-Y*.034,.013,m.steel,6)
        beam = loc+X*(.342*s)
        extrude(p,beam,Y,Z,[(-.539,-.062),(-.48,-.08),(.485,-.057),
                            (.551,-.051),(.55,-.032),(-.54,-.032)],.023,m.dark)
        extrude(p,beam,Y,Z,[(.209,-.063),(.399,-.197),(.55,-.197),
                            (.55,-.042),(.223,-.042)],.031,m.carbon,.004)
        for y in (.419,.514):
            pt = V((s*.342,loc.y+y,base.DECK))
            p.rod(pt-Z*.029,pt+Z*.031,.038,m.lap,16,.002)
        p.store('Forward stay and heel',deck,g.stock(deck,'Porch support',j))


def porch_edges(g, deck, loc):
    m = g.m
    for j,s in enumerate(SIDES):
        p = Part()
        a = loc+V((s*.397,-.57,.035))
        p.rod(a,a+Y*1.14,.012,m.silver,18,.0012)
        extrude(p,loc+X*(.401*s),Y,Z,[(-.566,-.032),(.562,-.032),
                (.562,.035),(-.53,.035),(-.566,.019)],.007,m.dark)
        for y in (.519,.22,-.11,-.468,-.551):
            b = loc+V((.402*s,y,-.009))
            p.rod(b,b+X*(s*.007),.007,m.bright,10)
        p.store('Porch edge extrusion',deck,g.stock(deck,'Porch edge',j))
    p = Part()
    a = loc+V((0,-.57,.033))
    p.rod(a-X*.403,a+X*.403,.0125,m.strap,20,.002)
    face = loc-Y*.571
    extrude(p,face,X,Z,[(-.402,-.028),(.402,-.028),(.402,.025),(-.402,.025)],
            .004,m.carbon)
    for s in SIDES:
        for x in (.163,.317,.382):
            pt = face+X*(x*s)
            p.rod(pt-Y*.007,pt,.0068,m.silver,10)
        # Short formed return at the lip, directly above each support.
        a = face+X*(s*.34)
        p.sweep([a+Y*.041+Z*.023,a-Y*.011+Z*.022,
                 a-Y*.01-Z*.016,a+Y*.038-Z*.036],.0072,m.steel,8)
    p.store('Porch front angle',deck,g.stock(deck,'Porch nosing'))


def porch(g):
    deck = g.frame.parent
    loc = V(base.PORCH)
    panel = g.stock(deck,'Porch')
    panel.location = loc
    corrugations(g,deck,loc)
    handrails(g,deck,loc)
    underside(g,deck,loc)
    porch_supports(g,deck,loc)
    porch_edges(g,deck,loc)


def build():
    """Dress just the deployed LEGS objects from a fresh base.build_base()."""
    stock, m = Stock(), finishes()
    sleeve_finishes(m)
    for i in range(len(LEGS)):
        g = Gear(i,stock,m)
        primary(g)
        compression(g)
        lower_frame(g)
        upper_frame(g)
        if i==0:
            ladder(g)
            porch(g)
