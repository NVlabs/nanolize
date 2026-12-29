"""001 • fixed low nose at Fort-Lamy.

All stations from the straight tip in shared aircraft axes. _nose() maps
the moving skin, _side() the fixed cheek. Gear.N carries fittings above
the wiper, Axle.N the parts that follow the steering spindle.

The shared loft, lettering design, socket, gear pivots, spindle and
wheels stay in place. Each replacement queues only its own original
renderer in REPLACE. Link rotation, steering hose flex and crew shadows
use the same continuous landing clock as the gear.
The glass and pocket dimensions and the hose runs are reconstructed
from the supplied exterior views and drawings.
"""
import math
from math import pi, tau, sin, cos, sqrt, radians
import random

import bpy
from mathutils import Vector as V, Matrix
import shared
import base


SEED = 730630
SIDES = ((-1, 'P'), (1, 'S'))
N_PROBES = 1
N_GLASS_PER_SIDE = 3
N_WIPERS = N_STRAKES = N_DOORS = N_YOKES = len(SIDES)
N_SERVICE = N_PITOTS = N_COUPLINGS = N_DRAINS = len(SIDES)
LATCH_WEAR = ((11.573,.134,.070,.0045), (11.598,.117,.049,.0037),
              (11.587,.099,.093,.003))
N_SCARS = len(LATCH_WEAR)
N_WORN_CORNERS = 3
N_PIVOT_COVERS = 2*len(SIDES)
N_SCRAPER_SCREWS = 6
COLLAR_SCREW_Z = (.569,.681)
REVEAL_DEPTH = (.058,.063)
N_TURN = 24
N_PIPE = 10
SHIELD_HALF_STEPS = 52
SHIELD_BOW_STEPS = 32
SHIELD_STEPS = 64
DOOR_X, DOOR_Z, DOOR_W, DOOR_H, DOOR_R = 11.50,.234,.95,1.80,.169
HINGE_HEIGHTS = (.687,-.28)
ROOT = base.CHEEK
PIVOT = V((ROOT, 0, -1.30))
DROP = Matrix.Rotation(radians(-base.DROOP), 3, 'Y')
X, Y, Z = V((1.,0.,0.)), V((0.,1.,0.)), V((0.,0.,1.))
ORIGIN = V((0.,0.,0.))
M = {}
REPLACE = set()


# ---------- Surface recipes. Object coordinates are in real metres.
def _tone(key, base_key, low, high, scale, rough, metal=None, coat=None):
    mat = M[key] = shared.finish(base_key, 'NOSE_'+key)
    nt = mat.node_tree
    bs = nt.nodes.get('Principled BSDF')
    if metal is not None:
        bs.inputs['Metallic'].default_value = metal
    if coat is not None:
        bs.inputs['Coat Weight'].default_value = coat
    # Keep the palette, replace the original uniform finish variation.
    for n in list(nt.nodes):
        if n.type not in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL'):
            nt.nodes.remove(n)
    co = nt.nodes.new('ShaderNodeTexCoord')
    co.location = (-1000,70)
    tex = nt.nodes.new('ShaderNodeTexNoise')
    tex.location = (-795,70)
    tex.inputs['Scale'].default_value = scale
    tex.inputs['Detail'].default_value = 3.6
    tex.inputs['Roughness'].default_value = .63
    nt.links.new(co.outputs['Object'], tex.inputs['Vector'])
    col = nt.nodes.new('ShaderNodeValToRGB')
    col.location = (-505,70)
    for e,c,t in zip(col.color_ramp.elements, (low,high), (.28,.72)):
        e.color = shared._linear('#'+c)
        e.position = t
    mat.diffuse_color = shared._linear('#'+high)
    span = nt.nodes.new('ShaderNodeMapRange')
    span.location = (-460,-230)
    span.inputs[1].default_value = .28
    span.inputs[2].default_value = .72
    span.inputs[3].default_value, span.inputs[4].default_value = rough
    nt.links.new(tex.outputs[0], col.inputs[0])
    nt.links.new(tex.outputs[0], span.inputs[0])
    nt.links.new(col.outputs[0], bs.inputs['Base Color'])
    nt.links.new(span.outputs[0], bs.inputs['Roughness'])
    return mat


def _finishes():
    M.clear()
    for key in ('white','alloy','seam','gasket','chrome','steel','ink','rubber','dark'):
        M[key] = shared.finish(key, 'NOSE_Finish')
    _tone('filler','white','C8C6BA','E8E5D9',6,(.45,.30),.04,.29)
    _tone('touchup','white','D6D4C8','E9E9E1',7,(.38,.26),.043,.47)
    _tone('oldSeal','gasket','1D1D1F','8C7763',5.6,(.38,.68),.065)
    _tone('lip','alloy','888880','D4D7D4',10,(.46,.22),.78)
    _tone('stain','seam','807667','C3B9AF',21,(.56,.44),.08)
    _tone('dull','steel','59545A','938E84',16,(.55,.33),.78)
    _tone('cadmium','alloy','7E7464','BFB194',8,(.40,.23),.8)
    _tone('oil','dark','251F1B','514640',8,(.24,.43),.56)
    _tone('heated_probe','steel','39373A','67696F',11,(.42,.26),.81)
    _tone('old_cap','steel','554E48','888579',13,(.62,.44),.64)
    _tone('brushed','steel','595F64','878787',11,(.39,.26),.70)
    _tone('yoke','alloy','AEAEA6','D5D6D1',5,(.34,.22),.73)
    _tone('casting','alloy','95948B','CBCBC4',7,(.48,.31),.67)
    _tone('liner','alloy','66554A','BBA888',4.2,(.69,.43),.37)
    _tone('line','rubber','1F2123','403735',11,(.42,.64),.08)
    _tone('grease','dark','191818','493A2F',12,(.36,.21),.29)
    _tone('renewed','alloy','B5BEC2','E0E1DF',8,(.32,.18),.56,.23)
    _tone('ochre','alloy','7B6552','C2B299',9,(.62,.44),.32)
    _tone('sand_cast','alloy','887665','D4CEBF',8.3,(.58,.39),.44)


# ---------- Mesh batches. Group by use and by moving parent.
def _basis(axis):
    d = V(axis).normalized()
    a = (Y if abs(d.y)<.78 else Z)
    u = d.cross(a).normalized()
    return u, d.cross(u)


class Batch:
    def __init__(self, name, parent=None):
        self.name = 'NOSE_'+name
        self.parent = base.part() if parent is None else parent
        self.v, self.f, self.slots, self.ids, self.smooth = [], [], {}, [], []

    def add(self, vv):
        k = len(self.v)
        self.v.extend(vv)
        return k

    def face(self, ff, m, smooth=True):
        self.f.append(tuple(ff))
        self.ids.append(self.slots.setdefault(m,len(self.slots)))
        self.smooth.append(smooth)

    def join(self, a, b, n, m, closed=True, flip=False, smooth=True):
        for i in range(n if closed else n-1):
            j = (i+1)%n
            self.face((a+i, a+j, b+j, b+i)[::-1 if flip else 1],m,smooth)

    def grid(self, fn, nu, nv, mat, flip=False, smooth=True):
        last = None
        for j in range(nv+1):
            new = self.add(fn(i/nu,j/nv) for i in range(nu+1))
            if j:
                self.join(last,new,nu+1,mat,False,flip,smooth)
            last = new

    def lathe(self, a, axis, profile, mat, n=N_TURN, caps=True, angle=0.):
        """Profile tuples (distance, radius, optional finish for preceding band)."""
        a, d = V(a), V(axis).normalized()
        p, q = _basis(d)
        ring = [p*cos(angle+tau*i/n)+q*sin(angle+tau*i/n) for i in range(n)]
        for j,row in enumerate(profile):
            c = a+d*row[0]
            k = self.add(c+b*row[1] for b in ring)
            if j:
                self.join(k-n,k,n,row[2] if len(row)>2 else mat,smooth=n>8)
            elif caps:
                self.face(range(k+n-1,k-1,-1),mat,False)
        if caps:
            self.face(range(k,k+n),row[2] if len(row)>2 else mat,False)

    def rod(self, a, b, r, mat, r2=None, n=16, bevel=0., angle=0.):
        d = V(b)-V(a)
        h, r2 = d.length, r if r2 is None else r2
        if bevel:
            w = min(r*.47,r2*.47,h*.4,bevel)
            profile = ((0,r-w),(w,r),(h-w,r2),(h,r2-w))
        else:
            profile = ((0,r),(h,r2))
        self.lathe(a,d,profile,mat,n,angle=angle)

    def rail(self, points, r, mat, n=N_PIPE, loop=False):
        """Parallel-transport pipe, optionally a continuous run of sealant."""
        pts = [V(p) for p in points]
        start = len(self.v)
        for i,p in enumerate(pts):
            d = (pts[(i+1)%len(pts)] if loop else pts[min(i+1,len(pts)-1)]) - (
                pts[i-1] if loop else pts[max(0,i-1)])
            d.normalize()
            if i==0:
                a,b = _basis(d)
            else:
                b = d.cross(a).normalized()
                a = b.cross(d)
            k = self.add(p+(a*cos(tau*j/n)+b*sin(tau*j/n))*r for j in range(n))
            if i:
                self.join(k-n,k,n,mat)
        if loop:
            self.join(k,start,n,mat)
        else:
            self.face(range(start+n-1,start-1,-1),mat,False)
            self.face(range(k,k+n),mat,False)

    def sheet(self, pts, thickness, mat, edge=None):
        pts = list(map(V,pts))
        d = V(thickness)
        if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(d)<0:
            pts.reverse()
        k = self.add(pts)
        j = self.add(p+d for p in pts)
        self.join(k,j,len(pts),edge or mat,smooth=False)
        self.face(range(j-1,k-1,-1),mat,False)
        self.face(range(j,j+len(pts)),mat,False)

    def finish(self, angle=44):
        if not self.f:
            return
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.f)
        for key in self.slots:
            mesh.materials.append(M[key])
        mesh.polygons.foreach_set('material_index',self.ids)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        mesh.update()
        mesh.set_sharp_from_angle(angle=radians(angle))
        ob = bpy.data.objects.new(self.name,mesh)
        COLL.objects.link(ob)
        ob.parent = self.parent
        return ob


def _spline(pts, sub=4):
    q = list(map(V,pts))
    out = []
    for i in range(len(q)-1):
        a,b,c,d = q[max(i-1,0)],q[i],q[i+1],q[min(i+2,len(q)-1)]
        for j in range(sub):
            t = j/sub
            out.append(b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)-a+d))))
    return out+[q[-1]]


def _polar(x,t,d=0.):
    w,low,high = shared._hermite(shared._LOW,x)
    return V((x,(w+d)*sin(t),(low+high)/2+((high-low)/2+d)*cos(t)))


def _side(x,z,s,d=0.):
    w,low,high = shared._hermite(shared._LOW,x)
    t = (2*z-low-high)/(high-low)
    return V((x,s*(w*sqrt(max(0,1-t*t))+d),z))


def _drooped(p):
    return PIVOT + DROP @ (V(p)-PIVOT)


def _nose(x,t,d=0.):
    return _drooped(_polar(x,t,d))


def _rounded(x,z,w,h,r,step=.035,n=4):
    """Uniform samples along the straight sides as well as around the corners."""
    path = shared._perimeter(x,z,w,h,r,n)
    out = []
    for i,(a,b) in enumerate(path):
        u,v = path[(i+1)%len(path)]
        count = max(1,math.ceil(math.hypot(u-a,v-b)/step))
        out.extend((a+(u-a)*j/count,b+(v-b)*j/count) for j in range(count))
    return out


def _plate(g, fn, x,z,w,h,r,mat,edge, lip=.005, height=.0035):
    """Curved, backed flush access cover with a separate perimeter seal."""
    loop = _rounded(x,z,w,h,r)
    count = len(loop)
    center = g.add([fn(x,z,height)])
    steps = max(2,round(max(w,h)/.080))
    flip = (V(fn(x+.002,z,height))-V(fn(x,z,height))).cross(
              V(fn(x,z+.002,height))-V(fn(x,z,height))).dot(
              V(fn(x,z,height))-V(fn(x,z,0))) < 0
    for j in range(1,steps+1):
        k = g.add(fn(x+(a-x)*j/steps,z+(b-z)*j/steps,height) for a,b in loop)
        if j==1:
            for i in range(count):
                g.face((center,k+i,k+(i+1)%count)[::-1 if flip else 1],mat)
        else:
            g.join(k-count,k,count,mat,flip=not flip)
    q = g.add(fn(a,b,-.006) for a,b in loop)
    g.join(k,q,count,edge,flip=not flip)
    if lip:
        g.rail([fn(a,b,height-.001) for a,b in loop],lip,edge,8,True)


def _replace(parent,*stems):
    """Only suppress named shared renderers once all replacements exist."""
    for ob in parent.children:
        if not ob.name.startswith(base.PREFIX+'.'):
            continue
        tag = ob.name.removeprefix(base.PREFIX+'.')
        if tag[-3:].isdigit() and tag[-4:-3]=='.':
            tag = tag[:-4]
        if tag in stems and ob.type in ('MESH','CURVE'):
            REPLACE.add(ob)

# ---------- Instrument boom and the moving joint
def probe():
    g = Batch('Probe')
    # Datum at the bore, not the faired cap. Shoulder kisses the white tip.
    d = DROP @ X
    start = V(base.PROBE_TIP)
    g.lathe(start,d,[
        (0,.006),(.008,.007,'lip'),(.039,.0076,'heated_probe'),
        (.305,.011,'heated_probe'),(.342,.0115,'brushed'),(.350,.0118,'dull'),
        (.351,.0148,'dull'),(.369,.0153,'brushed'),(.376,.014,'chrome'),
        (.412,.014,'steel'),(.415,.018,'steel'),(.438,.018,'cadmium'),
        (.446,.013,'steel'),(.588,.014,'brushed'),(.811,.016,'dull'),
        (.874,.0166,'lip'),
        (.881,.0185,'oil'),(.914,.0186,'brushed'),(.918,.020,'dull'),
        (.936,.020,'dull'),(.943,.024,'steel'),(.974,.027,'dull'),
        (.98,.031,'oil'),(1.010,.032,'brushed'),(1.037,.034,'lip'),
        (1.073,.035,'dull'),(1.095,.036,'dull')], 'alloy',24)
    g.rod(start-.0003*d,start+.004*d,.004,'dark',n=12)
    for s,key in SIDES:
        span = (DROP @ Z)*s
        c = start+d*.423
        # Small swept vanes on the common shaft; a full length probe in all poses.
        g.rod(c,c+.078*span-.016*d,.0065,'steel',.0036,10)
        g.sheet([c-.012*d+.014*span-Y*.002,c-.019*d+.078*span-Y*.002,
                 c+.007*d+.072*span-Y*.002,c+.036*d+.018*span-Y*.002],
                 Y*.004,'brushed','lip')
        g.rod(c,c+Y*s*.032,.010,'dull',.005,12)
    g.finish()
    _replace(base.part(),'Probe','Probe.vane')


def pickups():
    # The forward pitots, the stub aft of each one and the two marks below
    # the port pickup can be seen in the Toulouse group photograph.
    g = Batch('Static_and_total_pressure')
    for s,key in SIDES:
        foot = _nose(3.41,s*1.402,-.004)
        normal = DROP @ V((-.175,s,.19)).normalized()
        g.lathe(foot,normal,[(0,.043),(.012,.042),(.018,.034,'lip'),
                           (.023,.021,'dull'),(.064,.014,'dull')],'filler',18)
        tip = foot+.063*normal
        g.lathe(tip,-(DROP @ X),[(-.033,.008),(-.011,.018),(.036,.014,'steel'),
                             (.054,.012,'cadmium'),(.181,.008,'alloy')],'dull',16)
        # Short, swept incidence flag on a little shaft.
        pad = _nose(4.716,s*1.482,-.005)
        axis = DROP @ V((-.137,s,.099)).normalized()
        g.lathe(pad,axis,[(0,.038),(.011,.033),(.014,.022,'seam'),
                       (.017,.016,'dull'),(.059,.013,'brushed')],'filler',16)
        a = pad+axis*.055
        x,z = DROP @ X,DROP @ Z
        g.sheet([a+x*u+z*v-axis*.005 for u,v in
                 ((-.016,.015),(.114,.010),(.122,-.015),(-.008,-.011))],
                 axis*.010,'brushed','lip')
        # The pressure opening on the folded-down visor and two flush ports.
        for u,t,r in ((4.809,.635,.018),(3.203,1.68,.014),(3.60,1.739,.011)):
            p = _nose(u,t*s,-.002)
            normal = DROP @ V((-.15,s*sin(t),cos(t))).normalized()
            g.rod(p,p+.009*normal,r*1.43,'lip',r*1.16,n=16)
            g.rod(p+.008*normal,p+.010*normal,r*.647,'dark',n=12)
    g.finish()
    _replace(base.part(),'PressureTap')


def chin():
    # Fine dark ticks on the bottom contour in both Gando and Chad stills.
    g = Batch('Chin_drains')
    for p,n,h in ((_nose(3.82,pi,-.008),-(DROP @ Z),.100),
                  (_polar(8.813,pi,-.009),-Z,.072)):
        g.lathe(p,n,[(0,.039),(.017,.035),(.024,.022,'lip'),(.036,.018,'brushed'),
                    (h-.009,.014,'dull'),(h,.015,'brushed')],'filler',16)
    g.finish()


def radome():
    """The dielectric cap follows the same stations as the loft.
    The older rain-resistant coating has lost its gloss. A narrow
    buff seal surrounds the original recessed joint at the base.
    """
    m = _tone('dielectric','white','D4CFBB','EBE8D8',2.35,(.52,.32),.016,.26)
    t = m.node_tree
    b = t.nodes.get('Principled BSDF')
    co = next(n for n in t.nodes if n.type=='TEX_COORD')
    # Broad, soft differences in the state of the clear coat left by wiping.
    tex = t.nodes.new('ShaderNodeTexNoise')
    tex.location = (-799,-389)
    tex.inputs['Scale'].default_value=5.2
    tex.inputs['Detail'].default_value=3.4
    t.links.new(co.outputs['Object'],tex.inputs[0])
    gloss = t.nodes.new('ShaderNodeMapRange')
    gloss.location = (-445,-548)
    gloss.inputs[1].default_value,gloss.inputs[2].default_value=.26,.72
    gloss.inputs[3].default_value,gloss.inputs[4].default_value=.327,.169
    t.links.new(tex.outputs[0],gloss.inputs[0])
    t.links.new(gloss.outputs[0],b.inputs['Coat Roughness'])
    g = Batch('Dielectric_cap')
    n = 120
    _tone('butyl','gasket','948670','D2CDBC',4.7,(.63,.44),.027)
    _tone('primer','white','837564','B5A68D',19,(.64,.5),.031,.07)
    for j in range(27):
        x = .050+(2.137-.050)*j/26
        d = .0016 if j>0 else .0004
        k = g.add(_nose(x,tau*i/n,d) for i in range(n))
        if j:
            g.join(k-n,k,n,'dielectric',flip=True)
    for x,d,finish in ((2.141,.0024,'dielectric'),(2.144,.0011,'filler'),
                       (2.157,.0013,'butyl'),(2.162,.0002,'stain')):
        k = g.add(_nose(x,tau*i/n,d+.00027*cos(tau*9*i/n+x)) for i in range(n))
        g.join(k-n,k,n,finish,flip=True)
    g.finish()
    # Compressed seal around the heated instrument boss. Its rear edge
    # is a little ragged where the coating is abraded on the upper flank.
    g = Batch('Probe_bedding')
    for x,h,mat in ((.043,.0005,'dull'),(.068,.0036,'heated_probe'),
                    (.077,.0041,'lip'),(.095,.0026,'butyl'),(.108,.0020,'primer')):
        def collar(a):
            wear = (.005*sin(6*a)+.0025*sin(13*a)) if x>.090 else 0
            return _nose(x+wear,a,h)
        k = g.add(collar(tau*i/42) for i in range(42))
        if k:
            g.join(k-42,k,42,mat,flip=True)
    g.finish()
    # Tiny nicks in the coating. Impact starts on the exposed leading
    # face and feathers out in the direction of the local flow.
    g = Batch('Rain_erosion')
    rng = random.Random(SEED+89)
    for x,a,w,h in ((.123,-.67,.038,.014),(.135,-1.27,.043,.019),
                    (.193,-1.39,.034,.012),(.217,-.49,.019,.011),
                    (.267,-1.51,.024,.011)):
        r = shared._hermite(shared._LOW,x)[0]
        p = g.add([_nose(x,a,.0028)])
        k = g.add(_nose(x+.5*w*cos(tau*i/10)*rng.uniform(.78,1.23),
                        a+.5*h/r*sin(tau*i/10)*rng.uniform(.7,1.4),.003)
                  for i in range(10))
        for i in range(10):
            g.face((p,k+i,k+(i+1)%10),'filler' if i<3 else 'primer')
    ob = g.finish()
    ob.visible_shadow = False


def shield():
    """Formed white shield nested flush in the lowered nose. This is the
    metal portion forward of the stowed upper windows. Its two edges roll
    into the tracks defined in shared._loft. The crown ports stay exposed.
    """
    paint = _tone('shield','white','D1D2CA','EDEEE8',1.36,(.386,.21),.082,.76)
    nt = paint.node_tree
    b = nt.nodes.get('Principled BSDF')
    polish = nt.nodes.new('ShaderNodeMapRange')
    polish.location = (-209,-338)
    polish.inputs[1].default_value,polish.inputs[2].default_value = .28,.72
    polish.inputs[3].default_value,polish.inputs[4].default_value = .463,.177
    nt.links.new(next(n for n in nt.nodes if n.type=='TEX_NOISE').outputs[0],polish.inputs[0])
    nt.links.new(polish.outputs[0],b.inputs['Coat Roughness'])
    _tone('track','alloy','837C70','C6C4B8',6.2,(.46,.34),.32)
    _tone('scoured_rail','alloy','9E9A90','D2D3C8',4.9,(.52,.24),.40)
    g = Batch('Nested_shield')
    # Round leading edge, then two almost parallel runs back to the sill.
    stations = [(2.16+.38*(i/SHIELD_BOW_STEPS)**2,
                 .015+1.048*sin(.5*pi*i/SHIELD_BOW_STEPS))
                for i in range(1,SHIELD_BOW_STEPS+1)]
    stations += [(2.54+(ROOT-2.54)*i/SHIELD_STEPS,1.063+.077*i/SHIELD_STEPS)
                 for i in range(1,SHIELD_STEPS+1)]
    width = 2*SHIELD_HALF_STEPS+1
    for j,(x,limit) in enumerate(stations):
        r = shared._hermite(shared._LOW,x)[0]
        def seat(i):
            a = (i/SHIELD_HALF_STEPS-1)*limit
            # A return rolled into the long sides, very slightly hollow
            # where the skin meets its supporting rails.
            edge = (limit-abs(a))*r
            h = (.0039 + .0012*math.exp(-((edge-.037)/.033)**2)
                 -.0011*math.exp(-((edge-.124)/.084)**2)
                 +.00103*sin(x*6+a*.8)*cos(a*5.1))
            # Restrained spring in the stressed sheet between supports
            # and a shallow flat where the flange is riveted to its guide.
            rib = (.5+.5*sin(6.8*x-.2))**3
            h += .00091*rib*cos(a*4.1)
            h -= .0011*math.exp(-((edge-.093)/.028)**2)
            # The folded leading lip tips briefly into high sunlight.
            bow = .38*(math.asin(min(1,max(0,abs(a)-.015)/1.048))*2/pi)**2
            inset = x-2.16-bow
            h *= .28+.72*base.smooth(edge/.026)*base.smooth(inset/.023)
            h += (.0068*math.exp(-((inset-.024)/.064)**2)*base.smooth(edge/.026)
                  *base.smooth((inset-.003)/.020))
            return _nose(x,a,h)
        k = g.add(seat(i) for i in range(width))
        if j:
            g.join(k-width,k,width,'shield',False,flip=True)
    # The channel has a dull floor and a few lengths of burnished lip.
    track = [_nose(x,-a,.0016) for x,a in reversed(stations)]
    track.append(_nose(2.16,0,.0016))
    track.extend(_nose(x,a,.0016) for x,a in stations)
    g.rail(track,.0041,'track',8)
    for s,key in SIDES:
        for x0,x1 in ((2.58,3.62),(3.66,4.03),(4.12,5.474)):
            def lip(x):
                return _nose(x,s*(1.063+.077*(x-2.54)/2.96-.008),.0021)
            g.rail([lip(x0+(x1-x0)*j/19) for j in range(20)],.0025,'scoured_rail',7)
    g.finish()
    _replace(base.part(),'Visor.track')


def joint():
    g = Batch('Sliding_sill')
    # Narrow oblique belt between the rolled shoulder and the fixed hoop.
    def slide(t,u,h=0.):
        return _nose(ROOT,t,h).lerp(_polar(ROOT+.002,t,h),u)
    # Keep the actual break at the pivot dark. The front and rear faces
    # meet at the keel, so the visible strip of packing feathers out there.
    g.rail([_nose(ROOT-.001,tau*j/180,.002) for j in range(180)],
           .0068,'oldSeal',9,True)
    for s,key in SIDES:
        for u,r,mat in ((.044,.004,'track'),(.075,.004,'lip'),(.965,.003,'seam')):
            g.rail([slide(s*2.30*j/64,u,.003) for j in range(65)],r,mat,8)
        g.grid(lambda u,v:slide(s*v*2.30,.065+.89*u,.0023), 6,58,'touchup',s<0)
        # The slider has a weathered channel and a turned metal return.
        # Carry the slots down to meet the outboard end of the actual rail.
        g.grid(lambda u,v:slide(s*v*1.143,.854+.032*u,.0058), 2,42,'track',s<0)
        g.rail([slide(s*1.143*j/42,.845,.006) for j in range(43)],.004,'lip',8)
        g.rail([slide(s*1.143,.04+.852*j/12,.006) for j in range(13)],
               .004,'brushed',8)
        for i in range(2):
            p = slide(s*(1.174+i*.055),.68,.002)
            d = V((-.15,.93*s,.36)).normalized()
            g.rod(p-.005*d,p+.012*d,.014,'dull' if i else 'lip',n=12)
        # Side shoe and heel, concealed lower hinge at the keel.
        a = _side(5.916,-.880,s,.0)
        n = V((-.093,.77*s,-.63)).normalized()
        g.lathe(a-.014*n,n,[(0,.091),(.022,.088),(.026,.073,'stain'),
                (.029,.068,'seam'),(.030,.061,'lip'),(.029,.056,'brushed'),
                (.031,.039,'dull'),(.033,.026,'dull')],'filler',24)
        p = slide(s*2.235,.932,.003)
        tail = [(p.x,p.z),(5.574,-.924),(5.673,-.94),(6.14,-.925),
                (6.202,-.943),(6.27,-1.061)]
        # Bring the fairing back to the fixed hoop. Its lower fold is
        # nearly flush, with the upper line held darker under the shoe.
        g.rail([_side(x,z,s,.003) for x,z in _spline(tail)],.0054,'seam',8)
        turned = [tail[-1],(6.349,-1.153),(6.334,-1.205),(6.249,-1.226),
                  (5.724,-1.228),(5.592,-1.210),(5.517,-1.18)]
        g.rail([_side(x,z,s,.0016) for x,z in _spline(turned)],.0039,'stain',7)
        for x in (5.649,6.172):
            p = _side(x,-1.097,s,-.003)
            g.rod(p,p+.014*n,.010,'lip',n=10)
        g.rail([_side(5.606+.616*j/18,-.97-.023*sin(pi*j/18),s,.003)
                for j in range(19)],.007,'stain',8)
        g.rail([_side(5.627+.529*j/15,-.984-.023*sin(pi*j/15),s,.005)
                for j in range(16)],.005,'lip',8)
        # The lower sliding return sweeps back from the hinge and fades
        # flush with the skin rather than ending in a blunt block.
        for j in range(20):
            u = j/19
            extent = .055*(1-u)**1.4+.004
            z = -.942-.041*u
            shape = ((.020,-.008),(.009,extent*.75),(.002,extent),
                     (-.005,extent),(-.034,-.006))
            k = g.add(_side(5.535+.682*u,z+h,s,w) for h,w in shape)
            if j:
                for idx,finish in enumerate(('filler','white','lip','stain','white')):
                    a0,b0 = k+idx,k+(idx+1)%5
                    g.face((a0-5,b0-5,b0,a0)[::-s],finish)
            else:
                g.face(list(range(k,k+5))[::s],'filler',False)
        g.face(list(range(k,k+5))[::-s],'filler',False)
        for x in (5.665,6.134):
            c = _side(x,-.887,s,-.003)
            g.rod(c,c+.018*n,.014,'brushed',n=12)
    g.finish()
    # Only substitute the two circumferential beads at the hinge.
    for ob in base.part().children:
        if ob.type=='CURVE' and ob.name.startswith(base.PREFIX+'.Frame'):
            p = ob.data.splines[0].points[0].co.xyz
            if min((p-_nose(ROOT-.003,0)).length,(p-_polar(ROOT+.012,0)).length)<.002:
                REPLACE.add(ob)


def strakes():
    """Thin edge catching the sky, rolled seam and a sheltered lower flange."""
    rng = random.Random(SEED+7)
    _tone('strake_root','white','8E8170','CDC9BB',5,(.52,.38),.13,.23)
    _tone('strake_edge','white','C6C4B9','EAEAE2',5,(.32,.17),.12,.52)
    for s,key in SIDES:
        g = Batch('Strake_'+key)
        def point(u,v,h=0):
            x = 5.89 + 2.032*u
            z = -.343+.014*(x-6)-.014*u**3
            span = .237*(1-(1-u)**3.52)
            y = _side(x,z,s).y + s*(-.031+(.037+span)*v)
            shoulder = (.20+.80*base.smooth(u/.39))*(1-.42*base.smooth((u-.84)/.16))
            return V((x,y,z+.006*v+.006*sin(u*pi)+shoulder*h))
        sections = ((0,.068),(.18,.042),(.43,.026),(.965,.012),
                    (1,.005),(1,-.010),(.974,-.016),(.59,-.028),
                    (.26,-.045),(.166,-.07),(.14,-.087),(0,-.104))
        n = len(sections)
        for i in range(41):
            u = i/40
            k = g.add(point(u,v,h) for v,h in sections)
            if i:
                for j in range(n):
                    a,b = k+j,k+(j+1)%n
                    if j<2:
                        m = 'white'
                    elif j<4 or (j==4 and i>14):
                        m = 'strake_edge'
                    elif j<=5:
                        m = 'lip' if i<15 and rng.random()>.24 else 'filler'
                    else:
                        m = ('white','white','strake_root','strake_root','filler','white')[j-6]
                    g.face((a-n,b-n,b,a)[::-s],m)
            else:
                g.face(list(range(n))[::s],'filler',False)
        g.face(list(range(k,k+n))[::-s],'filler',False)
        g.rail([point(.102+.884*i/32,.182,-.066) for i in range(33)],.007,'oldSeal',8)
        for u0,u1 in ((.243,.381),(.392,.59),(.64,.87),(.911,.969)):
            g.rail([point(u0+(u1-u0)*j/8,.157,-.082) for j in range(9)],.006,'lip',7)
        # Polished through in a few separate runs.
        for u0,width in ((.10,.139),(.252,.047),(.41,.176),(.735,.06)):
            u = u0+rng.uniform(-.02,.02)
            g.rail([point(u+width*i/7,1.001,.002+.0015*sin(i)) for i in range(8)],
                   .0053,'lip' if u<.40 else 'filler',8)
        g.finish()
    _replace(base.part(),'Strake')


# ---------- Door and small marks on the cheek
def _pocket(g,s,x,z,w,h,metal):
    """A flush oval release, measured on the curved skin. Use developed
    lengths here. The projection shortens the long edge of each fitting."""
    def fn(u,v,d=.0):
        r,low,high = shared._hermite(shared._LOW,x+u)
        t = math.acos((2*z-low-high)/(high-low))
        length = math.hypot(r*cos(t),.5*(high-low)*sin(t))
        return _polar(x+u,s*(t-v/length),d)
    # Fine turned flange, dull vertical wall and recessed floor. Keep a
    # constant number of points even as the radius decreases into the well.
    for i,(offset,d,m) in enumerate((
            (.028,-.001,'white'),(.019,.002,'touchup'),(.010,.003,'filler'),
            (.005,.006,'stain'),(.001,.008,'lip'),(-.006,.008,metal),
            (-.011,.003,'oil'),(-.018,.002,metal))):
        loop = shared._perimeter(0,0,w+2*offset,h+2*offset,h*.48+offset,7)
        k = g.add(fn(u,v,d) for u,v in loop)
        n = len(loop)
        if i:
            g.join(k-n,k,n,m,flip=s>0)
    # Two half-round ends and a flat between them.
    g.face(range(k,k+n)[::-s],metal,False)
    return fn


def _belly_access():
    """Under the sill in the Chad still, one short plug, one long
    grey release and the darker adjacent pair. Retain the two aft tabs."""
    g = Batch('Lower_access')
    _tone('flush','alloy','777471','A7A18F',10,(.51,.33),.54)
    _tone('scoured','alloy','9F9E94','C7C7BE',17,(.59,.30),.62)
    for s,key in SIDES:
        fn = _pocket(g,s,7.63,-.823,.191,.115,'flush')
        axis = (fn(0,0,.02)-fn(0,0)).normalized()
        a = fn(-.006,0)
        g.lathe(a,axis,[(0,.054),(.005,.053),(.008,.046,'dull'),
                (.009,.041,'brushed'),(.008,.028,'oil'),(.010,.020,'flush')],
                'brushed',20)
        g.rod(fn(-.038,-.003,.010),fn(.032,.004,.010),.006,'lip',n=10)
        for u in (-.067,.065):
            g.rod(fn(u,0),fn(u,0,.009),.009,'lip',n=10)

        fn = _pocket(g,s,9.565,-.937,.419,.105,'scoured')
        # The wide release is scuffed to bare alloy along its leading half.
        _plate(g,fn,-.036,.004,.225,.046,.021,'dull','brushed',.004,.007)
        g.rod(fn(-.115,-.001,.013),fn(.062,.001,.013),
              .012,'lip',.008,n=12,bevel=.003)
        g.rod(fn(.13,.004,.002),fn(.13,.004,.010),.018,'dull',n=12)
        for x,z,w,h,m in ((10.70,-.863,.312,.120,'flush'),
                          (11.47,-.972,.284,.110,'flush')):
            fn = _pocket(g,s,x,z,w,h,m)
            g.rod(fn(.092,.002,.003),fn(.092,.002,.012),.014,'oil',n=10)
            if x<11.:
                g.rail([fn(-.094+.149*j/12,-.022+.004*sin(j*.41),.007)
                        for j in range(13)],.008,'scoured',7)
                g.rod(fn(-.095,0,.003),fn(-.095,0,.012),.011,'dull',n=8)
    g.finish()
    # Replace the four forward surrounds and the first two tabs by station.
    # The last two handles and the latch on the tail stay shared.
    for ob in base.part().children:
        if ob.name.startswith(base.PREFIX+'.Latch'):
            station = ob.data.splines[0].points[0].co.x if ob.type=='CURVE' else ob.location.x
            if 7.42<station<9.82 or (ob.type=='CURVE' and 10.55<station<11.67):
                REPLACE.add(ob)


def panels():
    g = Batch('Check_plates')
    _tone('drain_wash','white','B2A997','E2E1D5',15,(.57,.32),.065,.24)
    _tone('repaired','white','C9C5B9','E5E2D7',4.6,(.48,.32),.046,.34)
    for s,key in SIDES:
        def fn(x,z,h):
            return _side(x,z,s,h)
        _plate(g,fn,8.58,-.568,.455,.255,.057,
               'repaired' if s<0 else 'white','stain',.0045,.003)
        for x in (8.409,8.75):
            a = fn(x,-.59,.002)
            g.rod(a,a+.008*Y*s,.015,'seam',n=12)
        # Feather the stain right out of the drain, narrower at the aft end.
        a = fn(8.63,-.682,.004)
        g.rod(a,a+.024*Y*s-.015*Z,.020,'dull',.014,12)
        g.rod(a+.021*Y*s-.012*Z,a+.027*Y*s-.017*Z,.008,'dark',n=10)
        length = .529 if s<0 else .398
        for i,mat in enumerate(('filler','drain_wash','stain')):
            def mark(u,v):
                q = (1-.26*i)*u
                x = 8.626+length*q
                w = (.046,.025,.014)[i]*(1-.97*u)
                drop = .052*(1-math.exp(-8*q))+.035*q
                return fn(x,-.697-drop+.0027*sin(14*q)+w*(v-.5),.0016+.0007*i)
            g.grid(mark,18,2,mat,s>0)
    g.finish()
    _belly_access()


def _deposit_finish():
    """A trace of brown dust in the slipstream. Strength is a point
    attribute, feathered to the same enamel at either edge of a run.
    Opaque even at zero deposit, so no stacks of alpha or shadow cards.
    """
    paint = _tone('wash','white','594C40','A89981',14.,(.60,.43),.055,.56)
    nt = paint.node_tree
    b = nt.nodes.get('Principled BSDF')
    attr = nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name = 'NOSE_Deposit'
    attr.location = (-720,497)
    for index,(slot,clean) in enumerate((('Base Color',shared._linear(shared.ENAMEL)),
                                         ('Roughness',(.276,)*4))):
        socket = b.inputs[slot]
        weathered = socket.links[0].from_socket
        blend = nt.nodes.new('ShaderNodeMixRGB')
        blend.location = (-195,260-350*index)
        blend.inputs[1].default_value = clean
        nt.links.new(attr.outputs['Fac'],blend.inputs[0])
        nt.links.new(weathered,blend.inputs[2])
        nt.links.new(blend.outputs[0],socket)
    coat = nt.nodes.new('ShaderNodeMath')
    coat.operation = 'MULTIPLY_ADD'
    coat.location = (-192,-395)
    coat.inputs[1].default_value,coat.inputs[2].default_value = -.51,.56
    nt.links.new(attr.outputs['Fac'],coat.inputs[0])
    nt.links.new(coat.outputs[0],b.inputs['Coat Weight'])


def rain_tracks():
    """Old water under ports, hinge and door. A short downstroke, then
    an uneven tail along the local skin. Restrict these to the visible side.
    """
    _deposit_finish()
    g = Batch('Wash_under_fittings')
    deposits = []
    rng = random.Random(SEED+83)

    def run(x0,q0,length,drop,width,strength,cap=False,offset=.0012):
        phase = rng.uniform(0,tau)
        speed = rng.uniform(7,19)
        fall = rng.uniform(.38,.85)
        cols = (-1.,-.57,-.25,0.,.16,.48,1.)
        for j in range(13):
            u = (j/12)**1.38
            x = x0+u*length
            y = drop*(fall*(1.-math.exp(-13*u))+(1.-fall)*u)
            broad = (.66+.34*math.sin(pi*(.13+u))+.155*sin(phase+u*speed))
            span = width*broad*(1-.63*u)
            step = rng.uniform(.81,1.13)
            radius = shared._hermite(shared._LOW,x)[0]
            points = []
            for i,c in enumerate(cols):
                z = span*(c+.061*sin(phase+u*speed*1.32)) - y
                if cap:
                    p = _nose(x,-q0+z/radius,offset)
                else:
                    p = _port(x,q0+z,offset)
                points.append(p)
                feather = (.0,.22,.74,1.,.88,.35,.0)[i]
                weight = base.smooth(u/.044)*(1.-u)**.92
                amount = 1.83*strength*feather*weight*step*rng.uniform(.87,1.17)
                deposits.append(min(.46,amount))
            k = g.add(points)
            if j:
                g.join(k-len(cols),k,len(cols),'wash',False,flip=True)
    # Movable skin. Local meridian in radians, not height above the runway.
    for mark in ((2.55,1.088,.517,.041,.036,.17),
                 (3.386,1.411,.783,.055,.049,.24),
                 (3.214,1.696,.336,.035,.018,.20),
                 (3.602,1.750,.464,.067,.024,.18),
                 (3.976,1.135,.463,.012,.023,.15),
                 (4.711,1.509,.585,.037,.051,.25),
                 (4.787,1.527,.296,.068,.018,.20)):
        run(*mark,cap=True)
    run(4.801,.65,.43,.052,.032,.145,True,.0056)
    # The old guide shoes, the exposed wiper boss and the lip of the
    # opening side light catch the residue of repeated washing.
    for mark in ((5.923,-.874,.574,.043,.041,.28),
                 (6.108,-.915,.392,.064,.034,.25),
                 (5.787,.044,.421,.083,.051,.22),
                 (6.402,.141,.649,.108,.043,.19),
                 (7.030,.162,.428,.077,.037,.21),
                 (7.762,.186,.311,.054,.032,.16),
                 (6.088,-.404,.611,.087,.081,.19),
                 (7.800,-.417,.375,.028,.047,.26),
                 (7.632,-.852,.539,.057,.065,.25),
                 (8.617,-.696,.720,.111,.059,.27),
                 (8.745,-.672,.344,.108,.027,.17),
                 (9.521,-.978,.547,.041,.044,.22),
                 (10.765,-.896,.416,.083,.036,.26),
                 (11.474,-1.006,.705,.086,.066,.22),
                 (11.166,-.672,.426,.040,.027,.244),
                 (11.465,-.670,.501,.091,.042,.17),
                 (11.854,-.645,.263,.058,.035,.22)):
        run(*mark)
    ob = g.finish()
    att = ob.data.attributes.new('NOSE_Deposit','FLOAT','POINT')
    att.data.foreach_set('value',deposits)
    ob.visible_shadow = False


def painted_title():
    """Use the original artwork on the cheek as flush paint. Keep the
    shared mesh, slant, size, station and ink on both sides.
    """
    for src in base.part().children:
        if not src.name.startswith(base.PREFIX+'.Concorde') or src.type!='MESH':
            continue
        s = -1 if src.data.vertices[0].co.y<0 else 1
        ob = bpy.data.objects.new('NOSE_Name_'+('P' if s<0 else 'S'),src.data)
        COLL.objects.link(ob)
        ob.parent = base.part()
        ob.location.y = -.006*s
        ob.visible_shadow = False
        REPLACE.add(src)


def _port(x,z,h):
    return _side(x,z,-1,h)


def service_marks():
    """Flush details on the part of the port side seen in S3. Measure
    pitch on the developed skin so the runs turn away round the barrel.
    Only the painted head is proud of the loft, not a line of raised studs.
    """
    rng = random.Random(SEED+99)
    g = Batch('Painted_heads')
    _tone('head','white','BAB8AF','DEDDD6',5.6,(.43,.25),.14,.37)
    _tone('faded','ink','724945','AD7366',13,(.47,.33),.09,.14)
    _tone('grey_print','ink','616263','96948B',17,(.46,.32),.055,.12)

    def head(patch,x,z,h=.0017):
        r = rng.uniform(.0049,.0067)
        k = g.add(patch(x+r*cos(tau*i/7),z+r*sin(tau*i/7),h) for i in range(7))
        surface = rng.choices(('head','touchup','stain','lip'),(61,25,11,3))[0]
        g.face(range(k,k+7),surface,False)
    # Leave the clean fields alone. Only the exposed frames and the
    # doublers around the mobile sill and the port door catch the light.
    for station,ranges in ((5.458,((1.17,2.27),)),(5.552,((1.27,2.24),)),
                            (8.052,((.47,1.78),(1.99,2.60))),
                            (10.918,((.57,.92),(1.23,2.67))),
                            (12.413,((.51,.98),(1.87,2.61)))):
        r = shared._hermite(shared._LOW,station)[0]
        fn = _nose if station<ROOT else _polar
        def hoop(x,z,h):
            return fn(x,z/r,h)
        for a,b in ranges:
            for j in range(round(r*(b-a)/.025)):
                head(hoop,station+rng.uniform(-.0009,.0009),-a*r-.025*j)
    for a,b in ((6.296,7.395),(8.064,9.23),(9.84,10.42)):
        for j in range(round((b-a)/.025)):
            x = a+j*.025
            head(_port,x,-.804-.012*(x-8.02)+rng.uniform(-.001,.001))
    for x in (11.083,11.918):
        for j in range(53):
            head(_port,x,-.431+.025*j,.0046)
    g.finish().visible_shadow = False

    # Split strokes of a maintenance stencil are only a few pixels at
    # this angle. Keep the ink rubbed away and the surrounding paint bare.
    g = Batch('Service_marks')
    def print_mark(patch,x,z,w,style,h,colour):
        if style=='arrow':
            rects = ((-.4,-.095,.75,.19),(.154,-.242,.125,.485),
                     (.279,-.16,.089,.32),(.368,-.079,.083,.158))
        elif style=='stop':
            rects = ((-.45,-.084,.90,.168),(-.097,-.251,.194,.502))
        else:
            rects = []
            for y in (-.152,.058):
                a = -.5
                for b in (.18,.34,.215):
                    rects.append((a,y,b*rng.uniform(.73,1.18),.112))
                    a += b+.094
        for a,b,dx,dz in rects:
            g.grid(lambda u,v:patch(x+w*(a+dx*u),z+w*(b+dz*v),h),2,1,colour)
    def along(x,t,w,style,colour):
        r = shared._hermite(shared._LOW,x)[0]
        print_mark(lambda a,b,h:_nose(a,-t+b/r,h),x,0,w,style,.0023,colour)
    along(3.531,1.383,.092,'type','grey_print')
    along(4.605,1.469,.048,'stop','faded')
    along(5.395,1.605,.082,'arrow','faded')
    along(5.338,1.665,.093,'type','grey_print')
    for x,z,w,style,h,ink in (
            (5.708,-.795,.062,'stop',.002,'faded'),
            (6.061,-.829,.090,'type',.002,'grey_print'),
            (7.506,-.719,.068,'arrow',.002,'grey_print'),
            (7.626,-.72,.097,'type',.002,'grey_print'),
            (8.552,-.49,.089,'type',.005,'grey_print'),
            (8.694,-.49,.052,'stop',.005,'faded'),
            (9.44,-.83,.085,'type',.002,'grey_print'),
            (10.631,-.746,.093,'type',.002,'grey_print'),
            (11.429,.358,.085,'type',.0051,'grey_print'),
            (11.562,.351,.068,'arrow',.0051,'faded'),
            (11.497,-.567,.097,'type',.0051,'grey_print'),
            (11.445,-.871,.076,'stop',.002,'grey_print')):
        print_mark(_port,x,z,w,style,h,ink)
    g.finish().visible_shadow = False


def _door_skin():
    """The port hatch is rolled to the same barrel as the surrounding
    cheek. A narrow compression seal sits between two turned sheet edges.
    """
    g = Batch('Entry')
    _tone('hatch','white','D8DAD4','E7E9E5',2.9,(.395,.268),.043,.48)
    _tone('packing','gasket','202027','434142',7.5,(.574,.335),.065)
    def path(d,h):
        pts = shared._perimeter(DOOR_X,DOOR_Z,DOOR_W+2*d,DOOR_H+2*d,DOOR_R+d,8)
        for j,(x,z) in enumerate(pts):
            a,b = pts[(j+1)%len(pts)]
            count = 1 if j%9!=8 else (16 if j%18==8 else 58)
            for k in range(count):
                yield _port(x+(a-x)*k/count,z+(b-z)*k/count,h)
    for j,(d,h,m) in enumerate(((.033,-.003,'white'),(.03,.002,'white'),
               (.026,.005,'touchup'),(.023,.004,'stain'),(.021,.002,'brushed'),
               (.015,.0035,'oldSeal'),(-.011,.003,'packing'),(-.016,.002,'oldSeal'),
               (-.019,.006,'lip'),(-.025,.006,'touchup'),(-.028,.004,'hatch'),
               (-.030,-.001,'hatch'))):
        k = g.add(path(d,h))
        if j:
            g.join(prev,k,k-prev,m)
        prev=k
    h = DOOR_H*.5-.026
    w = DOOR_W*.5-.026
    r = DOOR_R-.026
    def paint(u,v):
        a = h*sin(pi*(v-.5))
        b = max(0,abs(a)-(h-r))
        x = (2*u-1)*(w-r+sqrt(max(0,r*r-b*b)))
        return _port(DOOR_X+x,DOOR_Z+a,.0017+.001*sin(pi*u)*sin(pi*v))
    g.grid(paint,20,106,'hatch')
    g.finish(32)
    # Keep both coloured safety placards and the fine starboard seam.
    for ob in base.part().children:
        if ob.type=='CURVE' and ob.name.startswith(base.PREFIX+'.Entry'):
            if ob.data.splines[0].points[0].co.y<0:
                REPLACE.add(ob)


def door():
    _door_skin()
    g = Batch('Entry_furniture')
    at = _port
    _plate(g,at,11.514,.217,.288,.128,.059,'brushed','lip',.007,.006)
    _plate(g,at,11.526,.215,.249,.099,.043,'oldSeal','oil',.003,.009)
    axle = at(11.45,.226,.006)
    n = V((-.031,-1,.21)).normalized()
    g.lathe(axle,n,[(0,.059),(.008,.054,'lip'),(.010,.048,'dull'),
                    (.012,.040,'oil'),(.017,.038,'casting')],'filler')
    g.rod(axle+.015*n,axle+.023*n,.014,'dull',n=6)
    # Recessed handle with one polished edge and the slot in shadow below.
    g.sheet([at(x,z,.017) for x,z in ((11.449,.238),(11.588,.22),
             (11.628,.204),(11.615,.181),(11.449,.204))],.012*n,'alloy','dull')
    g.rod(at(11.47,.237,.028),at(11.605,.214,.029),.006,'lip',n=12)
    _replace(base.part(),'Entry.handle','Entry.boss')
    for id_,(x,z,w,r) in enumerate(LATCH_WEAR):
        # Broader scoured crescent behind the three thin scratches.
        def scuff(a,b):
            tip = sin(a*pi)**.8
            return at(x+w*(1.31*a-.26),z+.024*a*a+.009*(b-.42)*tip,.0044)
        g.grid(scuff,6,1,'white' if id_==1 else 'filler')
        g.rail([at(x+w*i/9,z+.027*(i/9)**1.45+.002*sin(i*.8),.0052)
                for i in range(10)],r*1.38,'stain' if id_!=2 else 'lip',6)
    # Fine horizontal breaks in the two red instruction plates, just at
    # the limit of resolution. Retain the shared painted tabs below these.
    for x,widths in ((11.29,(.147,.196,.121)),(11.71,(.128,.162,.174))):
        for z,w in zip((.561,.533,.51),widths):
            g.grid(lambda u,v:at(x+w*(u-.5),z+.006*v,.0063),4,1,'filler')
    for z in HINGE_HEIGHTS:
        _plate(g,at,11.03,z,.071,.105,.021,'filler','seam',.004,.009)
        g.rod(at(11.037,z-.052,.016),at(11.037,z+.052,.016),.012,'lip',bevel=.003)
    # The lower edge gets rubbed as the stairs are brought up.
    for a,b in ((11.189,11.345),(11.427,11.661),(11.68,11.781)):
        g.rail([at(a+(b-a)*k/12,-.64+.002*sin(k*.88),.006)
                for k in range(13)],.004,'brushed',7)
    g.finish()


# ---------- Nose gear. All measurements local to the existing gear pivots.
def _boss(g,center,d,r,length,coat='casting'):
    a = V(center)
    u = V(d).normalized()
    g.lathe(a,u,[(0,r*.9),(.1*length,r),(.76*length,r),
                 (.89*length,r*.92,'lip'),(.91*length,r*.79,'oil'),
                 (length,r*.75,'brushed')],coat,18)


def _wrench_marks(g,foot,axis,clock):
    """Cap nut with three knocked-back corners and a dull face."""
    d = V(axis).normalized()
    a,b = _basis(d)
    rays = [a*cos(clock+i*tau/6)+b*sin(clock+i*tau/6) for i in range(6)]
    ring = []
    for i,p in enumerate(rays):
        gap = (.121,.162,.043,.023,.143,.035)[i]
        ring.extend([p.lerp(rays[i-1],gap),p.lerp(rays[(i+1)%6],gap)])
    for j,(h,r) in enumerate(((0,.041),(.004,.044),(.023,.044),(.028,.038))):
        k = g.add(foot+d*h+r*p for p in ring)
        if j:
            for i in range(12):
                m = 'renewed' if i in (0,2,8) else ('brushed' if j!=2 else 'dull')
                g.face((k-12+i,k-12+(i+1)%12,k+(i+1)%12,k+i),m,False)
    g.face(range(k,k+12),'dull',False)


def post():
    n = base.part('Gear.N')
    g = Batch('Steering_head',n)
    # Housings over the fixed leg. Leave the shared load-bearing core and
    # bright telescoping shaft in place. Broad catches only on the cut lands.
    g.lathe(ORIGIN,-Z,[
        (1.383,.091),(1.394,.112),(1.465,.117),(1.501,.129,'lip'),
        (1.520,.128),(1.559,.146),(1.67,.141),(1.688,.137,'dull'),
        (1.705,.127),(1.727,.127,'brushed'),(1.757,.122,'steel'),
        (1.768,.109,'cadmium'),(1.787,.103),(1.815,.092)],'casting',32)
    g.lathe(ORIGIN,-Z,[
        (2.341,.090),(2.366,.109),(2.426,.112),(2.467,.144),
        (2.48,.153,'brushed'),(2.497,.154,'lip'),(2.501,.142,'oil'),
        (2.525,.143),(2.550,.157),(2.622,.157),(2.650,.150),
        (2.668,.154,'steel'),(2.686,.151,'brushed'),(2.69,.128,'oil'),
        (2.71,.127,'dull'),(2.741,.121,'oil'),(2.756,.126,'steel'),
        (2.794,.123,'brushed'),(2.808,.123,'dull'),(2.823,.115,'lip'),
        (2.834,.101,'oldSeal'),(2.838,.078,'oil')],'casting',32)
    _boss(g,(-.081,0,-2.565),-X,.076,.102)
    g.lathe((-.177,0,-2.565),-X,[(0,.061),(.008,.062),(.011,.051,'oil')],
            'grease',20)
    _wrench_marks(g,V((-.184,0,-2.565)),-X,.307)
    # The underside of the steering head carries a split scraper. Its
    # rolled steel return catches the strip, the lip stays on the post.
    g.lathe(ORIGIN,-Z,[(2.797,.119),(2.802,.127),(2.813,.129,'dull'),
            (2.819,.127,'lip'),(2.825,.113,'steel'),(2.827,.105,'oil'),
            (2.838,.102,'line'),(2.851,.089,'oil'),(2.853,.079,'oil')],
            'brushed',32,caps=False)
    for j in range(N_SCRAPER_SCREWS):
        t = j*tau/N_SCRAPER_SCREWS+.266
        a = V((.109*cos(t),.109*sin(t),-2.818))
        g.rod(a,a-.019*Z,.014,'dull' if j!=3 else 'cadmium',n=6,bevel=.003)
    for s,key in SIDES:
        v = Y*s
        # Rack and pinion housing with exposed flats, split land, cap,
        # oil meniscus. One newer cap facing the port side.
        centre = V((0,0,-2.61))
        cover = 'renewed' if s<0 else 'old_cap'
        shoulder = 'lip' if s<0 else 'dull'
        g.lathe(centre,v,[(.058,.096),(.126,.103),(.16,.099),(.165,.095,'lip'),
                         (.171,.092,'dull'),(.198,.092),(.245,.095),
                         (.252,.104,'brushed'),(.264,.105,'brushed'),
                         (.270,.094,'oil'),(.278,.096,shoulder),
                         (.296,.096,cover),(.303,.088,'brushed'),
                         (.307,.076,'oil'),(.314,.067,cover)],cover,24)
        g.rod(centre+.31*v,centre+.337*v,.055,
              'renewed' if s<0 else 'dull',n=8,angle=.21*s,bevel=.008)
        if s<0:
            g.lathe(centre,v,[(.298,.083),(.303,.087),(.308,.087,'chrome'),
                              (.312,.078,'lip')],'alloy',24,caps=False)
        else:
            # Accretion on the lower half of the older bearing cap.
            g.rail([centre+v*.245+.095*V((sin(a*.15),0,-cos(a*.15)))
                    for a in range(-8,10)],.006,'oil',7)
        for j in range(4):
            a = .68+j*pi*.5
            end = centre+.29*v+.080*V((sin(a),0,cos(a)))
            g.rod(end,end+.025*v,.012,'dull',n=6,angle=a+.14)
        # Brackets on either side of the drag stay's knuckle.
        c = V((.61,s*.103,-1.075))
        _boss(g,c,v,.093,.05,'brushed')
        if s<0:
            _wrench_marks(g,c+.042*v,v,.092)
        else:
            g.rod(c+.043*v,c+.07*v,.044,'dull',n=6,angle=.30,bevel=.004)
        g.rod((.107,s*.069,-2.47),(.107,s*.069,-2.767),.044,'casting',.037,
              bevel=.009)
    g.finish()
    _replace(n,'Steer.boss','Steer.nut')


def yokes():
    """Paired Messier buttresses splaying into the sides of the well, the
    short V and two narrower hydraulic jacks forward of the leg."""
    leg = base.part('Gear.N')
    for s,key in SIDES:
        g = Batch('Buttress_'+key,leg)
        outward = s*Y
        root = V((.011,s*.107,-1.606))
        arm = V((.006,s*.374,-.338))
        d = arm-root
        h = d.length
        g.lathe(root,d,[(0,.077),(.071,.089),(.105,.089),
                         (.122,.081,'brushed'),(.131,.073,'lip'),(.22,.066),
                         (.71,.062),(h-.21,.067),(h-.151,.075,'lip'),
                         (h-.073,.076),(h-.044,.088,'brushed'),(h,.088)],
                'yoke',22)
        _boss(g,root-.043*X,-X,.072,.081)
        # Dark witness of grease squeezed past the bush on the exposed
        # forward pin faces. The retained washer is bright at its crown.
        g.lathe(root-.113*X,-X,[(0,.061),(.012,.062),(.016,.047,'oil'),
                               (.017,.043,'lip')],'grease',16,caps=False)
        g.rod(root-.104*X,root-.141*X,.039,'dull',n=6,bevel=.006,angle=.267*s)
        _boss(g,arm-.038*X,-X,.077,.064,'brushed')
        # Upper fork has flattened sides round a rib, tapering into the post.
        fork = V((-.018,s*.021,-.742))
        near = root.lerp(arm,.91)
        g.rod(fork,near,.043,'yoke',.047,18,bevel=.004)
        a = fork.lerp(near,.81)
        g.rod(a,near,.062,'casting',.059,n=16,bevel=.004)
        _boss(g,fork-.03*X,-X,.061,.068)
        g.rod(fork-.092*X,fork-.114*X,.033,'cadmium',n=6,bevel=.005)
        # The exposed section of each jack points at the pin in the lower
        # socket. Leave daylight between it and the outer brace.
        heel = V((-.113,.121*s,-1.48))
        head = V((-.256,.375*s,-.392))
        run = head-heel
        g.lathe(heel,run,
                [(0,.038),(.072,.038),(.095,.031,'steel'),
                 (.101,.025,'cadmium'),(.417,.025,'chrome'),
                 (.421,.039,'oldSeal'),(.439,.042,'brushed'),(.458,.040,'lip'),
                 (.469,.032),(.93,.032),(1.017,.048),(1.10,.049,'brushed')],
                 'casting',18)
        _boss(g,heel+.029*outward,outward,.065,.066,'casting')
        g.rod(heel+.087*outward,heel+.112*outward,.031,'steel',n=6,bevel=.003)
        # Grease tube on the sheltered side of each ram.
        g.rail(_spline([head-.055*Z,head-.048*X-.127*Z,heel+run*.53-.048*X,
                        heel+run*.458-.055*X,heel+run*.445-.019*X]),.009,'cadmium',8)
        g.finish()
    _replace(leg,'Nose.yoke','Nose.V','Nose.ram')


def drag_stay():
    g = Batch('Drag_stay',base.part('Gear.N'))
    heel = V((.05,0,-2.51))
    knuckle = V((.61,0,-1.075))
    anchor = V((.883,0,-.318))
    g.lathe(heel,knuckle-heel,[(.026,.044),(.095,.078),(.183,.078),
            (.222,.063),(.304,.053,'brushed'),(.369,.054,'steel'),
            (.403,.048,'lip'),(1.207,.047,'casting'),(1.229,.053,'lip'),
            (1.324,.054,'brushed'),(1.358,.069),(1.401,.069),
            (1.462,.052)],'casting',20)
    g.lathe(knuckle,anchor-knuckle,[(.026,.067),(.115,.080),(.15,.081),
            (.177,.076,'dull'),(.185,.079,'lip'),(.61,.073),(.68,.082,'brushed')],
            'casting',20)
    for s,key in SIDES:
        g.rod(heel.lerp(knuckle,.875)+.029*s*Y,knuckle+.068*s*Y,
              .039,'brushed',.046,n=14,bevel=.005)
        p = V((.655,s*.046,-.79))
        q = V((.504,s*.041,-1.25))
        g.rod(p,q,.021,'dull',n=12,bevel=.003)
        g.rod(p.lerp(q,.067),p.lerp(q,.428),.033,'alloy',n=14,bevel=.004)
    g.finish()


def _flexible_feed(leg,s,key,p,guide,valve):
    """Short impulse on the free length of each steering hose. Roll its
    bow about the chord between clamps, leaving the swages and bend into
    the rack fixed. The second pose keeps the same length of hose.
    """
    g = Batch('Steering_hose_'+key,leg)
    first = p-.026*Z
    chord = guide-first
    out = (s*Y-.45*X)
    out = (out-chord*chord.dot(out)/chord.length_squared).normalized()
    swing = chord.normalized().cross(out)
    def path(angle):
        bow = (.040 if s>0 else .033)*(out*cos(angle)+swing*sin(angle))
        span = [first+chord*(i/16)+bow*sin(pi*i/16)**2 for i in range(17)]
        elbow = _spline([guide,(-.081,s*.150,-2.338),
                       (-.043,s*(.210+.009*s),-2.379),valve+.113*Z])
        return span+elbow[1:]
    g.rail(path(-.24*s),.016,'line')
    ob = g.finish()
    ob.shape_key_add(name='NOSE_Clipped')
    ob.data.shape_keys.name = ob.name+'_spring'
    flex = ob.shape_key_add(name='NOSE_Thrown')
    flex.slider_min = -.50
    pose = Batch('Sample',leg)
    pose.rail(path(-1.21*s),.016,'line')
    for dst,co in zip(flex.data,pose.v):
        dst.co = co
    for t,value in ((-.5,0.),(.0,0.),(1.9,1.),(4.35,-.353),(6.7,.176),
                    (8.9,-.088),(10.9,.036),(12.8,0.)):
        flex.value = value
        flex.keyframe_insert(data_path='value',frame=base.NOSE_TOUCH+t*(1. if s>0 else .90))
    keys = ob.data.shape_keys
    keys.animation_data.action.name = ob.name+'_contact'
    for fc in keys.animation_data.action.fcurves:
        for pt in fc.keyframe_points:
            pt.interpolation = 'BEZIER'
            pt.handle_left_type = pt.handle_right_type = 'AUTO_CLAMPED'
    base.sync(keys)


def feed_lines():
    leg = base.part('Gear.N')
    g = Batch('Steering_feeds',leg)
    # Fixed pipe, swage, swept hose about the lower forging into the rack.
    # Two different lengths of replaceable braid. The feeds have their own
    # easy radius at the couplings and intermediate support on the barrel.
    for s,key in SIDES:
        p = V((-.080,s*.091,-1.797))
        guide = V((-.062,s*.104,-2.255))
        valve = V((-.022,s*.219,-2.558))
        g.rail(_spline([(-.093,s*.122,-.42),(-.083,s*.111,-.57),
                   (-.096,s*.061,-.79),(-.094,s*.063,-1.152),
                   (-.115,s*.058,-1.385),(-.153,s*.041,-1.612),
                   (-.144,s*.082,-1.718),p]),.012,'brushed',9)
        g.rod(p+.031*Z,p-.039*Z,.026,'cadmium',n=6,angle=s*.24,bevel=.004)
        _flexible_feed(leg,s,key,p,guide,valve)
        g.lathe(valve,Z,[(.005,.028),(.034,.032),(.055,.031,'lip'),
                (.076,.028,'brushed'),(.102,.026,'lip'),(.119,.027,'steel'),
                (.131,.023,'dull'),(.139,.019,'rubber')],'brushed',16)
        g.rod(valve+.050*Z,valve+.092*Z,.034,'cadmium' if s>0 else 'brushed',
              n=6,angle=s*.11,bevel=.004)
        g.rod(guide-.018*Z,guide+.014*Z,.031,'casting',n=14,bevel=.004)
        g.rod(guide+.02*X,guide-.041*X,.018,'brushed',n=6,angle=.31)
        # Slim return, clipped to the side of the crown.
        g.rail(_spline([(.038,s*.092,-.41),(.061,s*.079,-1.1),
                 (.064,s*.131,-1.651),(.044,s*.11,-1.805),(.054,s*.094,-2.194),
                 (.071,s*.113,-2.357),(.088,s*.130,-2.569)]),.010,'dull',8)
    for z in (-1.937,-2.254):
        g.lathe((0,0,z),-Z,[(-.014,.093),(-.012,.102),(.011,.102),(.013,.095)],
                'lip',22)
    g.finish()
    _replace(leg,'Nose.line')


def _plating(g):
    """A thin layer over the existing 79 mm radius shaft. The length of
    wiped metal follows the axle. Nothing in the material uses world Z."""
    mat = _tone('shaft','chrome','7A8492','F2F2EC',1,(.154,.055),.965)
    tree = mat.node_tree
    # Long parallel polish tracks, broken up inside the wipe.
    co = next(n for n in tree.nodes if n.type=='TEX_COORD')
    tex = next(n for n in tree.nodes if n.type=='TEX_NOISE')
    stretch = tree.nodes.new('ShaderNodeVectorMath')
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(18.,18.,.97)
    co.location=(-1220,70)
    stretch.location=(-1000,70)
    tree.links.new(co.outputs['Object'],stretch.inputs[0])
    tree.links.new(stretch.outputs[0],tex.inputs['Vector'])
    # Remains of a darker film beyond the travel of the scraper.
    height = tree.nodes.new('ShaderNodeSeparateXYZ')
    height.location=(-977,-259)
    tree.links.new(co.outputs['Object'],height.inputs[0])
    wipe = tree.nodes.new('ShaderNodeValToRGB')
    wipe.location=(-700,-451)
    ramp = wipe.color_ramp
    for i,(z,t) in enumerate(((.841,.14),(.866,.21),(.883,.89),(.906,1.),
                              (.96,1.),(.978,.61),(.99,.88),(.997,1.0))):
        elem = ramp.elements[i] if i<2 else ramp.elements.new(z)
        elem.position=z
        elem.color=(t,t,t,1.)
    tree.links.new(height.outputs[2],wipe.inputs[0])
    bs = tree.nodes.get('Principled BSDF')
    tint = bs.inputs['Base Color'].links[0].from_socket
    mix = tree.nodes.new('ShaderNodeMixRGB')
    mix.location=(-180,300)
    mix.inputs[1].default_value=shared._linear('#41372F')
    tree.links.new(wipe.outputs[0],mix.inputs[0])
    tree.links.new(tint,mix.inputs[2])
    tree.links.new(mix.outputs[0],bs.inputs['Base Color'])
    g.lathe(ORIGIN,Z,[(.836,.080),(.849,.081,'oil'),(.856,.080,'dull'),
            (.866,.0806,'oil'),(.877,.0805,'shaft'),(.884,.080,'shaft'),
            (1.164,.080),
            (1.179,.080,'dull'),(1.202,.080,'oil')],'shaft',48,caps=False)


def spindle():
    # The shaft itself, its transform constraint and both wheels stay shared.
    g = Batch('Spindle_cuffs',base.part('Axle.N'))
    _plating(g)
    g.lathe(ORIGIN,Z,[(.415,.086),(.45,.093,'ochre'),(.466,.094,'lip'),(.475,.087,'steel'),
         (.495,.09,'brushed'),(.514,.103,'ochre'),(.542,.107,'ochre'),(.550,.102,'lip'),
         (.706,.103,'sand_cast'),(.722,.111,'brushed'),(.747,.111),(.757,.105,'grease'),
         (.772,.108,'alloy'),(.795,.110,'dull'),(.803,.108,'brushed'),
         (.821,.107,'oil'),(.833,.095,'cadmium'),(.84,.079,'brushed')],
         'casting',26)
    for s,key in SIDES:
        g.rod((-.044,s*.079,.58),(-.042,s*.079,.73),.017,'dull',n=10)
    # Tide of baked oil and runway dust just above the tyre shoulders.
    for z,a0,a1,r in ((.514,-1.36,.28,.101),(.549,-.44,1.76,.101),
                       (.746,-1.64,.94,.106),(.816,-1.06,.42,.106)):
        g.rail([V((-r*cos(a),r*sin(a),z+.0021*sin(a*7)*cos(a*3)))
                for a in (a0+(a1-a0)*i/16 for i in range(17))],.0068,'oil',7)
    # A split collar around the lower bush and its two through screws.
    radial = V((-.68,-.733,0))
    tangent = Z.cross(radial)
    for h in COLLAR_SCREW_Z:
        p = .097*radial+h*Z
        g.lathe(p,tangent,[(-.038,.014),(-.027,.019,'lip'),(.025,.018),
                     (.034,.015,'brushed')],'brushed' if h<.60 else 'dull',14)
        g.rod(p-.042*tangent,p+.043*tangent,.012,'cadmium',n=6,angle=.15)
    g.rail([.103*radial+z*Z for z in (.551,.57,.62,.70)],.004,'oil',8)
    g.finish()


# The shared torque links have a single pose. Use their wheel-side
# take-off and the same unloaded knee. The other end keys to the fixed collar.
LOWER_PIN = V((.055,0,.18))                 # Axle.N
UPPER_PIN = V((.113,0,-2.78))              # Gear.N
FREE_KNEE = V((.31,0,.57))                 # Axle.N
NOSE_RAMP = -3.82
LOWER_LENGTH = (FREE_KNEE-LOWER_PIN).length
UPPER_LENGTH = (FREE_KNEE+Z*(NOSE_RAMP-base.TRAVEL)-UPPER_PIN).length


def _axle_z(F):
    e = base.nose_extension(F)
    return NOSE_RAMP-e-shared.NOSE_SQUASH*(1.-e/base.TRAVEL)


def _knee(F):
    """Two fixed lengths. Return the aft solution, in the post's coordinates."""
    lower = LOWER_PIN + _axle_z(F)*Z
    d = UPPER_PIN-lower
    h = d.length
    u = d.normalized()
    a = (LOWER_LENGTH**2-UPPER_LENGTH**2+h*h)/(2*h)
    b = sqrt(max(0,LOWER_LENGTH**2-a*a))
    return lower+a*u+b*Y.cross(u)


def _fork(g,y,outer,length,a,b,coat):
    """Cast fork with a relieved web and a pair of radiused flanges.
    The bearing lands are full thickness. Ease down into the web."""
    sections = ((0,.77*a,.0),(.055,1.03*a,.0),(.102,1.04*a,.0),
                (.153,.93*a,.4),(.186,.86*a,1.),(.278,.77*a,1.),
                (.54,.70*a,1.),(.712,.76*b,1.),(.793,.86*b,1.),
                (.851,.94*b,.62),(.888,b,.0),(.942,b,.0),(1,.78*b,.0))
    for i,(t,w,r) in enumerate(sections):
        v = y+t*(outer-y)
        h = length*t
        f = .015 if abs(y)>.05 else .012
        section = [(-w,-.58*f),(-w+.006,-f),(-w*.70,-f),
                   (-w*.54,-f*(1-.55*r)),(w*.54,-f*(1-.55*r)),
                   (w*.70,-f),(w-.006,-f),(w,-.58*f)]
        profile = section+[(-x,-d) for x,d in section]
        k = g.add(V((x,v+dy,h)) for x,dy in profile)
        if i:
            for j in range(16):
                mat = coat
                if r and j%8 in (2,3,4):
                    mat = 'brushed' if j%8==3 else 'dull'
                if j%8 in (0,6):
                    mat = 'lip'
                m = (j+1)%16
                g.face((k-16+j,k-16+m,k+m,k+j),mat)
        else:
            g.face(range(k+15,k-1,-1),coat,False)
    g.face(range(k,k+16),coat,False)


def _key_link(ob,upper):
    # Sample the landing clock, including the last little rebound. The
    # supporting leg and axle constraints are still the shared animation.
    for F in range(base.NOSE_TOUCH-1,base.OFFSET['S3']+217):
        pivot = UPPER_PIN if upper else LOWER_PIN+_axle_z(F)*Z
        d = _knee(F)-pivot
        ob.rotation_euler.y = math.atan2(d.x,d.z)
        ob.keyframe_insert(data_path='rotation_euler',index=1,frame=F)
    action = ob.animation_data.action
    action.name = ob.name+'_stroke'
    for fc in action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    base.sync(ob)


def torque_links():
    axle = base.part('Axle.N')
    post = base.part('Gear.N')
    lo = Batch('Lower_torque_link',axle)
    hi = Batch('Upper_torque_link',post)
    for s,key in SIDES:
        _fork(lo,s*.035,s*.033,LOWER_LENGTH,.049,.041,'brushed')
        _fork(hi,s*.076,s*.064,UPPER_LENGTH,.062,.048,'yoke')
        # Both pairs of forks turn about the same wrist.
        hi.lathe(UPPER_LENGTH*Z,s*Y,[(.048,.048),(.055,.054),(.079,.054),
                 (.084,.049,'lip'),(.086,.046,'oil'),(.089,.038,'brushed')],
                 'casting',20)
        hi.lathe(ORIGIN,s*Y,[(.054,.050),(.064,.064),(.085,.064),
                 (.094,.056,'lip'),(.103,.055,'dull'),(.108,.040,'oil')],
                 'casting',20)
        hi.rod(s*.104*Y,s*.130*Y,.035,'brushed',n=6,angle=s*.3,bevel=.005)
        # The rail meets the lug in a broad shoe at each end.
        hi.rod((.042,s*.073,.064),(.041,s*.073,.104),.023,'casting',
               .017,n=12,bevel=.004)
        hi.rod((.039,s*.064,UPPER_LENGTH-.10),(.037,s*.064,UPPER_LENGTH-.035),
               .015,'yoke',.021,n=12,bevel=.004)
    lo.rod((0,-.054,0),(0,.054,0),.052,'casting',n=18,bevel=.005)
    hi.rod((0,-.115,0),(0,.115,0),.032,'steel',n=16,bevel=.005)
    wrist = LOWER_LENGTH*Z
    lo.rod(wrist-.094*Y,wrist+.094*Y,.042,'dull',n=18,bevel=.004)
    for s,key in SIDES:
        lo.lathe(wrist,s*Y,[(.021,.044),(.028,.049),(.041,.049),
                 (.045,.044,'lip'),(.047,.042,'grease')],'brushed',16)
        lo.lathe(wrist,s*Y,[(.087,.039),(.091,.044),(.096,.043,'grease'),
                 (.099,.038,'oil')],'grease',16)
        lo.rod(wrist+s*.092*Y,wrist+s*.122*Y,.034,
               'cadmium' if s<0 else 'ochre',n=6,angle=.11*s,bevel=.005)
    for g,p,upper in ((lo,LOWER_PIN,False),(hi,UPPER_PIN,True)):
        o = g.finish(39)
        o.location = p
        _key_link(o,upper)
    _replace(axle,'Torque.link')
    for ob in axle.children:
        if ob.name.startswith(base.PREFIX+'.Crosspin') and abs(ob.location.x-FREE_KNEE.x)<1.e-4:
            REPLACE.add(ob)


def well():
    """Return on the door aperture against the shared dark socket. The
    forward doors have closed again ahead of the short hanging leaves.
    """
    g = Batch('Bow_well')
    start,end = base.NOSE_X-.38,base.NOSE_X+.89
    radius = base.DIAMETER/2
    def at(x,q,h):
        return _polar(x,pi-q/radius,h)
    for s,key in SIDES:
        rim = _rounded((13.844+start-.02)*.5,s*.236,
                       start-.02-13.844,.462,.052,.080)
        g.rail([at(x,q,.002) for x,q in rim],.0058,'seam',8,True)
        for x in (14.28,15.90,17.18):
            u = at(x,s*.444,.001)
            v = at(x+.118,s*.444,.001)
            g.rod(u,v,.013,'filler',n=12,bevel=.004)
        for j,t in enumerate((.009,.033,.042)):
            path = [at(start+(end-start)*i/22,s*(.435+t),.003) for i in range(23)]
            g.rail(path,(.016,.009,.006)[j],('oldSeal','lip','stain')[j],8)
        for x in (start+.07,end-.08):
            p = at(x,s*.469,.003)
            g.rod(p+.004*Z,p-.014*Z,.021,'dull',n=12)
    for j,x in enumerate((start,end)):
        g.rail([at(x,-.455+.91*i/24,.003) for i in range(25)],.014,'oldSeal',8)
        g.rail([at(x+(.022 if j else -.022),-.452+.904*i/24,.002)
                for i in range(25)],.011,'lip',8)
    g.finish()
    _replace(base.part(),'NoseDoor')


def _leaf_coating(leaf):
    """Keep the shared dimensions, pivot, fasteners and rolled corners.
    The port outer face catches a dusting of grit along its lower edge.
    """
    panel = next(o for o in leaf.children if o.name.startswith(base.PREFIX+'.Nose.panel'))
    foil = panel.copy()
    foil.name = 'NOSE_Leaf_outer_P'
    foil.data = panel.data.copy()
    foil.data.name = foil.name
    COLL.objects.link(foil)
    coat = _tone('door_paint','white','796149','BFAE91',9,(.54,.3),.08,.29)
    tree = coat.node_tree
    tex = next(n for n in tree.nodes if n.type=='TEX_NOISE')
    bs = tree.nodes.get('Principled BSDF')
    xyz = tree.nodes.new('ShaderNodeSeparateXYZ')
    xyz.location = (-849,482)
    tree.links.new(next(n for n in tree.nodes if n.type=='TEX_COORD').outputs['Object'],xyz.inputs[0])
    dirt = tree.nodes.new('ShaderNodeMath')
    dirt.operation = 'MULTIPLY_ADD'
    dirt.location = (-621,458)
    tree.links.new(tex.outputs[0],dirt.inputs[0])
    dirt.inputs[1].default_value = .294
    tree.links.new(xyz.outputs[2],dirt.inputs[2])
    ramp = tree.nodes.new('ShaderNodeMapRange')
    ramp.interpolation_type = 'SMOOTHERSTEP'
    ramp.location = (-422,503)
    tree.links.new(dirt.outputs[0],ramp.inputs[0])
    ramp.inputs[1].default_value,ramp.inputs[2].default_value = -.26,.057
    ramp.inputs[3].default_value,ramp.inputs[4].default_value = .71,.064
    mix = tree.nodes.new('ShaderNodeMixRGB')
    mix.location = (-201,266)
    tree.links.new(ramp.outputs[0],mix.inputs[0])
    mix.inputs[1].default_value = shared._linear(shared.ENAMEL)
    tree.links.new(bs.inputs['Base Color'].links[0].from_socket,mix.inputs[2])
    tree.links.new(mix.outputs[0],bs.inputs['Base Color'])
    foil.data.materials[0] = coat
    REPLACE.add(panel)


def gear_leaves():
    # The enamel shell, edge extrusions and hinge pivots stay shared.
    # The inner pressed pan and a rolled rubber strip give the leaves depth.
    for s,key in SIDES:
        leaf = base.part('NoseDoor.'+key)
        if s<0:
            _leaf_coating(leaf)
        g = Batch('Liner_'+key,leaf)
        g.sheet([(x,-s*.024,z) for x,z in ((-.294,-.032),(.281,-.032),
                (.285,-.56),(.233,-.632),(-.281,-.632))],-s*.017*Y,'liner','lip')
        def face(x,z,h):
            return V((x,-s*(.041+h),z))
        for z,h in ((-.182,.176),(-.454,.23)):
            path = [face(x,w,.003) for x,w in _rounded(.0,z,.394,h,.056,.056)]
            g.rail(path,.014,'casting',8,True)
        for x in (-.251,.249):
            c = V((x,s*.031,-.285))
            g.rod(c-Y*.005*s,c+Y*.012*s,.028,'lip',n=16,bevel=.003)
            g.rod(c-Y*.002*s,c+Y*.016*s,.014,'steel',n=8)
            _boss(g,c-Y*.064*s,-Y*s,.039,.038,'brushed')
            # Each steady rod clears the fork and terminates
            # in its own socket, fore and aft of the main trunnion.
            base_pin = c-.116*s*Y
            mount = V((x*1.726,-s*.327,-.072))
            g.rod(base_pin,mount,.012,'alloy',n=12)
            g.rod(base_pin.lerp(mount,.19),base_pin.lerp(mount,.75),
                  .017,'brushed',n=12,bevel=.002)
            g.rod(mount-.042*X,mount+.042*X,.039,'casting',n=14,bevel=.005)
            # Hinge knuckles partially buried in the lip of the aperture.
            a = V((x-.054,-s*.013,-.056))
            g.rod(a,a+.104*X,.047,'casting',n=16,bevel=.003)
            g.rod(a+.023*X,a+.076*X,.049,'dull',n=16,bevel=.003)
            for z in (-.586,-.149):
                p = V((x,s*.024,z))
                g.rod(p,p+.008*s*Y,.012,'seam',n=10)
        g.rail([(-.331,0,-.049),(-.331,0,-.625),(-.324,0,-.654),
                (-.307,0,-.666),(.314,0,-.666)],.012,'dull',8)
        # A rolled hem where grit takes the paint off the short lower lip.
        # Follow the existing bevel round into the sheltered inner face.
        if s<0:
            for a,b,mat in ((-.318,-.238,'lip'),(-.238,-.066,'ochre'),
                            (-.066,.196,'dull'),(.196,.321,'brushed')):
                g.rod((a,s*.020,-.661),(b,s*.020,-.661),.011,mat,n=10,bevel=.003)
            for x in (-.251,.249):
                at = V((x,s*.026,-.285))
                g.lathe(at,s*Y,[(0,.049),(.005,.046,'stain'),(.006,.035,'liner'),
                               (.009,.028,'dull')],'stain',16,caps=False)
                g.rail([at+V((.005,0,-.042)),at+V((.01,-.002,-.070)),
                        at+V((.012,.002,-.12))],.005,'liner',7)
        # A lightly worn return along the leading edge.
        g.rod((-.321,s*.021,-.066),(-.321,s*.021,-.652),.009,'lip',n=10)
        g.finish()
        _replace(leaf,'Nose.liner','Panel.link')


# ---------- Fixed flight deck. Build the mounting fairing up to the flat
# laminates without cutting the shared loft or moving the radome hinge.
PANE_SLOPE = .528
PANE_CANT = .397
GLASS_DEPTH = .012


def _plane(x,y):
    return (.427+PANE_SLOPE*(x-ROOT)-PANE_CANT*y
            -.165*(y-.43)**2-.018*math.exp(-((x-5.84)/.24)**2)
            -.33*max(0.,y-.44)**2)


def _deck_fairing(s,key):
    g = Batch('Screen_bedding_'+key)
    def cap(u,v):
        t = 1.258*v
        # At the foremost edge follow the common welded strip into the slider.
        x = ROOT+.002+u*1.36-.13
        if x<ROOT+.002:
            p = _nose(ROOT,t).lerp(_polar(ROOT+.002,t),1+(x-ROOT-.002)/.504)
            x = p.x
        else:
            p = _polar(x,t)
        a = V((0,sin(t),cos(t)))
        # Intersect a ray from this station of the loft with the seat of
        # the laminate. Feather the part away into the compound skin.
        lift = 0.
        for _ in range(4):
            y = p.y+lift*a.y
            slope = PANE_CANT+.33*(y-.43)+.66*max(0.,y-.44)
            lift += (_plane(x,y)-p.z-lift*a.z)/(a.z+slope*a.y)
        # Blend the pressing to the loft by distance round the opening.
        # A single broad radius round the spindle avoids a second ridge
        # in the highlight where the bottom and side returns meet.
        start = 5.516+.338*t-.054*sin(min(1.,t/.938)*pi)
        end = 6.289+.219*t
        rim = .908-.46*(x-5.84)
        distance = math.hypot(max(0.,(start-x)/.237,(x-end)/.255),
                              max(0.,(t-rim)/.321))
        fade = 1-base.smooth(distance)
        lift /= 1+32*max(0.,t-rim+.036)**2
        p += a*((lift+.003)*fade-.003)
        p.y *= s
        return p
    g.grid(cap,63,58,'white',s<0)
    g.finish()


def _screen(s,u,v,h=0):
    """u: divider to outer pillar, v: scuttle to brow."""
    x = (1-v)*(5.552+.296*u)+v*(6.269+.129*u)
    y = (1-v)*(.044+.832*u)+v*(.043+.635*u)
    x -= (.055-.044*v)*4*u*(1-u)
    p = V((x,s*y,_plane(x,y)))
    # About a millimetre of crown in the laminate.
    p += _normal(s)*(h+.0018*sin(u*pi)*sin(v*pi))
    return p


def _normal(s):
    return V((-PANE_SLOPE,s*PANE_CANT,1)).normalized()


def _pivot(s):
    return _screen(s,1.016,-.026,.012)


def _glazing_projection(nt,pos,depth=None,y_offset=0):
    """Construct the view ray once in aircraft axes. Intersect the
    opposite side for the windscreen, or a local return for side glass.
    Both effects stay on opaque surfaces as the aircraft changes pitch.
    """
    def node(code,x,y):
        n = nt.nodes.new('ShaderNode'+code)
        n.location = (x,y+y_offset)
        return n
    def calc(op,x,y,*args):
        n = node('Math',x,y)
        n.operation = op
        for i,value in enumerate(args):
            if isinstance(value,bpy.types.NodeSocket):
                nt.links.new(value,n.inputs[i])
            else:
                n.inputs[i].default_value = value
        return n.outputs[0]
    def split(a,x,y):
        n = node('SeparateXYZ',x,y)
        nt.links.new(a,n.inputs[0])
        return n.outputs
    ray = node('VectorTransform',-2940,1870)
    ray.vector_type,ray.convert_from,ray.convert_to = 'VECTOR','WORLD','OBJECT'
    nt.links.new(node('NewGeometry',-3160,1870).outputs['Incoming'],ray.inputs[0])
    dy = split(ray.outputs[0],-2720,1870)[1]
    if depth is None:
        y = split(pos,-2720,1590)[1]
        far_y = calc('MULTIPLY',-2320,1840,calc('SIGN',-2520,1900,dy),-.94)
        distance = calc('DIVIDE',-1920,1810,calc('SUBTRACT',-2120,1810,far_y,y),dy)
    else:
        cosine = calc('ABSOLUTE',-2320,1840,dy)
        distance = calc('DIVIDE',-1920,1810,-depth,calc('MAXIMUM',-2120,1810,cosine,.32))
    shift = node('VectorMath',-1720,1870)
    shift.operation = 'SCALE'
    nt.links.new(ray.outputs[0],shift.inputs[0])
    nt.links.new(distance,shift.inputs['Scale'])
    point = node('VectorMath',-1510,1870)
    point.operation = 'ADD'
    nt.links.new(shift.outputs[0],point.inputs[0])
    nt.links.new(pos,point.inputs[1])
    x,_,z = split(point.outputs[0],-1300,1870)
    return x,z,calc,node


def _far_light(nt, pos, tint):
    """Faint daylight behind the laminate. Project the two side openings
    across the flight deck in aircraft coordinates. The mullion and coaming
    occult that light as the pitch changes. The outer glass stays opaque.
    """
    x,z,calc,node = _glazing_projection(nt,pos)
    # Signed distances to the bounding lines of the interior trim.
    def edge(a,b,c,j):
        h = 2180-245*j
        return calc('MULTIPLY_ADD',-884,h,b,z,calc('MULTIPLY_ADD',-1090,h,x,a,c))
    left,right = edge(1,-.74,-6.26,0),edge(-1,-.91,8.089,1)
    bar = calc('ABSOLUTE',-685,1670,edge(1,-.17,-7.046,2))
    sill,brow = edge(-.068,1,.139,3),edge(.044,-1,.252,4)
    gap = calc('MINIMUM',-478,1970,left,right)
    clear = calc('MINIMUM',-478,1320,sill,brow)
    mid = calc('SUBTRACT',-478,1670,bar,.103)
    # The inside frame rounds into the coaming. Leave a dark return at
    # the back of the far opening under the blue reflection.
    f = calc('SMOOTH_MIN',-48,1780,calc('MINIMUM',-256,1870,gap,mid),clear,.113)
    ramp = node('MapRange',159,1670)
    ramp.interpolation_type = 'SMOOTHERSTEP'
    ramp.inputs[1].default_value,ramp.inputs[2].default_value = -.026,.047
    nt.links.new(f,ramp.inputs[0])
    mix = node('MixRGB',379,861)
    nt.links.new(ramp.outputs[0],mix.inputs[0])
    nt.links.new(tint,mix.inputs[1])
    # Ground at the bottom of the opposite opening, a thin pale horizon
    # and a cooler slope above it. All three slip behind the mullion.
    sky = node('ValToRGB',-6,1090)
    nt.links.new(z,sky.inputs[0])
    _ramp(sky,[(.24,'403E35'),(.304,'665F50'),(.333,'8A9F99'),
               (.362,'829798'),(.503,'536F78')])
    nt.links.new(sky.outputs[0],mix.inputs[2])
    return mix.outputs[0]


def _ramp(node, stops):
    keys = node.color_ramp.elements
    for j,(x,c) in enumerate(stops):
        pt = keys[j] if j<2 else keys.new(x)
        pt.position,pt.color = x,shared._linear('#'+c)


def _coaming(nt, position, s):
    """Top of the deep instrument brow seen through heated glass.
    Evaluate behind the pane so the return can move against the wiper
    without transparent surfaces or additional light paths.
    """
    x,z,calc,node = _glazing_projection(nt,position,.146,950)
    # Rise in the centre over the shared instruments, fall away outboard.
    y = node('SeparateXYZ',-1370,2650)
    nt.links.new(position,y.inputs[0])
    across = calc('MULTIPLY_ADD',-1140,2650,y.outputs[1],s,.146*s)
    shoulder = calc('SMOOTH_MAX',-913,2660,across,.24,.032)
    profile = calc('MULTIPLY_ADD',-721,2660,shoulder,.316,.011)
    intercept = calc('MULTIPLY_ADD',-516,2660,x,-.032,profile)
    level = calc('ADD',-316,2660,z,intercept)
    tint = node('ValToRGB',-99,2660)
    nt.links.new(level,tint.inputs[0])
    _ramp(tint,[(.11,'111916'),(.233,'121A1A'),(.251,'757D6C'),
                (.264,'666B5E'),(.272,'151C1C'),(.356,'162522'),
                (.459,'405356'),(.539,'58625A'),(.551,'6D736F'),
                (.568,'131D1F'),(.74,'0C1318')])
    return tint.outputs[0]


def _deck_occlusion(nt,pos,day,key):
    """Dark interruptions in the light through the opposite apertures.
    Test a ray in airframe space against two seated outlines and the
    earpieces visible in the cabin reference. No facial detail. Their
    movement is behind the coaming and under the exterior reflection.
    """
    column = {}
    def vector(op,x,*inputs):
        n = nt.nodes.new('ShaderNodeVectorMath')
        n.location = (x,column.get(x,8340))
        column[x] = n.location.y-245
        n.operation = op
        for value,socket in zip(inputs,n.inputs):
            if isinstance(value,bpy.types.NodeSocket):
                nt.links.new(value,socket)
            else:
                socket.default_value = value
        return n.outputs[1 if op=='LENGTH' else 0]
    ray = nt.nodes.new('ShaderNodeVectorTransform')
    ray.vector_type,ray.convert_from,ray.convert_to = 'VECTOR','WORLD','OBJECT'
    ray.location = (-3750,8100)
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    geo.location = (-3950,8100)
    nt.links.new(geo.outputs['Incoming'],ray.inputs[0])
    directions = {}
    def intercept(offset,p,r):
        # A scaled sphere. The distance to the sightline is one at its limb.
        if r not in directions:
            d = vector('DIVIDE',-3310,ray.outputs[0],r)
            directions[r] = vector('NORMALIZE',-3110,d)
        h = vector('DIVIDE',-2670,vector('ADD',-2880,offset,p),r)
        return vector('LENGTH',-2250,vector('CROSS_PRODUCT',-2460,directions[r],h))
    outlines = []
    seats = ((6.622,-.39,.453),(6.654,.57,.467))
    for i,centre in enumerate(seats):
        delta = vector('SUBTRACT',-3530,centre,pos)
        head = delta.node.inputs[0]
        # A nod on loading, slightly delayed on the far side. Neither
        # starts a fresh movement in the last bar.
        for t,dx,dy,dz in ((-43,.012,-.009,.004),(-19,-.006,.006,.009),
                           (-2,0,0,0),(3,-.019,.004,-.023),
                           (7,.004,.001,.006),(12,.009,-.003,.001)):
            shift = V((dx,dy,dz)) if i==0 else V((dx*.78,-dy,dz*.68))
            head.default_value = V(centre)+shift
            head.keyframe_insert(data_path='default_value',frame=base.NOSE_TOUCH+t+i)
        for p,r in (((0,0,0),(.111,.089,.125)),
                    ((.019,-.086,-.009),(.05,.034,.062)),
                    ((.018,.086,-.011),(.05,.034,.062)),
                    ((.035,0,-.117),(.087,.074,.086)),
                    ((.073,0,-.244),(.142,.241,.138))):
            outlines.append(intercept(delta,p,r))
    nt.animation_data.action.name = 'NOSE_Deck_'+key+'_settle'
    base.sync(nt)
    distance = outlines.pop()
    for j,shape in enumerate(outlines):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = 'MINIMUM'
        n.location = (-2010+185*j,6080+241*j)
        nt.links.new(distance,n.inputs[0])
        nt.links.new(shape,n.inputs[1])
        distance = n.outputs[0]
    ramp = nt.nodes.new('ShaderNodeMapRange')
    ramp.location = (-240,7930)
    ramp.interpolation_type = 'SMOOTHERSTEP'
    ramp.inputs[1].default_value,ramp.inputs[2].default_value=.76,1.24
    nt.links.new(distance,ramp.inputs[0])
    mix = nt.nodes.new('ShaderNodeMixRGB')
    mix.location = (639,1128)
    nt.links.new(ramp.outputs[0],mix.inputs[0])
    mix.inputs[1].default_value = shared._linear('#131B1C')
    nt.links.new(day,mix.inputs[2])
    return mix.outputs[0]


def _laminate(s,key):
    """A warm, slightly hazy unwiped rim round a broad cold reflected sky.
    Distance is measured from the actual spindle.
    """
    label = 'Triplex_'+key
    mat = M[label] = shared.finish('glass','NOSE_'+label)
    nt = mat.node_tree
    def node(code,xy):
        n = nt.nodes.new('ShaderNode'+code)
        n.location = xy
        return n
    bs = nt.nodes.get('Principled BSDF')
    bs.inputs['Metallic'].default_value=.044
    bs.inputs['Coat Weight'].default_value=.26
    bs.inputs['Coat Tint'].default_value = shared._linear('#B9D6D7')
    bs.inputs['Coat Roughness'].default_value=.038
    bs.inputs['IOR'].default_value=1.48
    co = node('TexCoord',(-1370,260))
    d = node('VectorMath',(-1170,260))
    d.operation = 'DISTANCE'
    nt.links.new(co.outputs['Object'],d.inputs[0])
    d.inputs[1].default_value = _pivot(s)
    rings = node('TexNoise',(-930,-100))
    rings.noise_dimensions = '1D'
    nt.links.new(d.outputs['Value'],rings.inputs['W'])
    rings.inputs['Scale'].default_value = 96.
    rings.inputs['Detail'].default_value = 2.2
    r = node('MapRange',(-665,-120))
    r.inputs[3].default_value = .026
    r.inputs[4].default_value = .079
    nt.links.new(rings.outputs[0],r.inputs[0])
    haze = node('ValToRGB',(-885,295))
    outer = .734 if s<0 else .758
    ends = haze.color_ramp.elements
    stops = [(.07,1.),(.135,.1),(.22,.04),(.55,.02),(outer-.048,.08),
             (outer-.017,.56),(outer,.06),(outer+.016,.83),(.96,1.)]
    for j,(u,v) in enumerate(stops):
        e = ends[j] if j<2 else ends.new(u)
        e.position = u
        e.color = (v,v,v,1.)
    nt.links.new(d.outputs['Value'],haze.inputs[0])
    add = node('Math',(-375,-45))
    add.operation = 'MULTIPLY_ADD'
    add.inputs[1].default_value = .096
    nt.links.new(haze.outputs[0],add.inputs[0])
    nt.links.new(r.outputs[0],add.inputs[2])
    nt.links.new(add.outputs[0],bs.inputs['Roughness'])
    tint = node('MixRGB',(-393,240))
    nt.links.new(_coaming(nt,co.outputs['Object'],s),tint.inputs[1])
    tint.inputs[2].default_value = shared._linear('#3E423E')
    nt.links.new(haze.outputs[0],tint.inputs[0])
    through = _far_light(nt,co.outputs['Object'],tint.outputs[0])
    nt.links.new(_deck_occlusion(nt,co.outputs['Object'],through,key),bs.inputs['Base Color'])
    bs.location=(658,250)
    next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL').location=(992,260)
    return label


def _glazing(g,fn,mat,span,rise,edge_radius):
    """A softly rounded sheet bedded behind the return on a painted pressing.
    Rectangular coordinates are skewed to match each of the six openings.
    """
    def loop(size):
        # Local corner radii in metres, then transformed into the face chart.
        pts = shared._perimeter(.5*span,.5*rise,span+2*size,rise+2*size,
                                edge_radius+size,5)
        # Equal index count around each ring to maintain a mitred border.
        for j,(p,q) in enumerate(pts):
            a,b = pts[(j+1)%len(pts)]
            n = 1 if j%6!=5 else (12 if j%12==5 else 10)
            for k in range(n):
                yield (p+(a-p)*k/n)/span,(q+(b-q)*k/n)/rise
    center = g.add([fn(.5,.5,GLASS_DEPTH)])
    line = list(loop(-.038))
    n = len(line)
    norm = (fn(.51,.5,.01)-fn(.5,.5,.01)).cross(fn(.5,.51,.01)-fn(.5,.5,.01))
    inward = norm.dot(fn(.5,.5,.02)-fn(.5,.5,0))<0
    for j in range(1,7):
        k = g.add(fn(.5+(u-.5)*j/6,.5+(v-.5)*j/6,GLASS_DEPTH) for u,v in line)
        if j==1:
            for i in range(n):
                g.face((center,k+i,k+(i+1)%n)[::-1 if inward else 1],mat)
        else:
            g.join(k-n,k,n,mat,flip=not inward)
    for size,h,colour in (
            (-.028,.012,'glass_edge'),(-.024,.012,'fillet'),
            (-.009,.012,'glass_edge'),(-.003,.013,'ink'),(.005,.011,'ink'),
            (.007,.020,'oldSeal'),(.011,.024,'gasket'),
            (.017,.024,'oldSeal'),(.020,.021,'lip'),(.025,.018,'filler'),
            (.031,.006,'white'),(.039,-.018,'white')):
        k = g.add(fn(u,v,h) for u,v in loop(size))
        g.join(k-n,k,n,colour,flip=not inward)


def _mullion():
    g = Batch('Centre_mullion')
    # Domed white pressing, folded over the inside edges of both rubbers.
    for i in range(25):
        v = i/24
        x = 5.533+.777*v
        w = .034-.006*v
        profile = [(2*u-1,.010+.003*sin(u*pi)) for u in (0,.125,.25,.5,.75,.875,1)]
        profile.extend(((1,-.018),(-1,-.018)))
        k = g.add(V((x,y*w,_plane(x,abs(y*w))+d)) for y,d in profile)
        if i:
            g.join(k-9,k,9,'white',flip=True)
        else:
            g.face(range(9),'filler',False)
    g.face(range(k+8,k-1,-1),'filler',False)
    for x in (5.595,5.814,6.182,6.244):
        p = V((x,0,_plane(x,0)+.010))
        g.rod(p-.004*Z,p+.006*Z,.007,'lip',n=10)
    g.finish()


def _trim_heads():
    g = Batch('Screen_fasteners')
    rng = random.Random(SEED+221)
    for s,key in SIDES:
        d = _normal(s)
        for j in range(9):
            p = _screen(s,.064+j*.107,-.038,.016)
            g.rod(p-.005*d,p+.003*d,.007,'lip' if j%3 else 'seam',n=10)
        for j in range(7):
            p = _screen(s,1.035,.093+j*.135,.015)
            g.rod(p-.006*d,p+.004*d,.007,'seam',n=10)
        for i in (0,1):
            for j in range(7):
                p = _side_light(s,i,.09+j*.136,-.069,.019)
                g.rod(p-.006*s*Y,p+.002*s*Y,.0065,
                      rng.choice(('seam','filler','lip')),n=9)
        # The outboard clamping strip follows the bend in the seat.
        # Leave a break at the parked wiper bearing.
        g.rail([_screen(s,1.034,.065+.873*j/26,.007) for j in range(27)],
               .0048,'stain',8)
        g.rail([_screen(s,.046+.891*j/28,1.041,.007) for j in range(29)],
               .0042,'stain',8)
    g.finish()


def windscreens():
    _tone('fillet','alloy','456364','799089',7,(.224,.17),.45,.52)
    glass_edge = M['glass_edge'] = shared.finish('glass','NOSE_Laminated_edge')
    t = glass_edge.node_tree.nodes.get('Principled BSDF')
    t.inputs['Base Color'].default_value = shared._linear('#101815')
    t.inputs['Coat Weight'].default_value = .14
    t.inputs['Roughness'].default_value = .139
    for s,key in SIDES:
        _deck_fairing(s,key)
        g = Batch('Windscreen_'+key)
        _glazing(g,lambda u,v,h:_screen(s,u,v,h),
                 _laminate(s,key),.84,.737,.039)
        ob = g.finish(36)
        # Keep the bright sky on a broad face. The curved bedding takes
        # up most of the turn from the forehead to the cheek.
        me = ob.data
        pane = g.slots['Triplex_'+key]
        verts = {j for f in me.polygons if f.material_index==pane for j in f.vertices}
        def pane_normal(v):
            if v.index not in verts:
                return v.normal
            # The laminate is flatter than the frame, but a gentle crown
            # breaks the reflection up as it passes under a cloud filament.
            a = abs(v.co.y)-.421
            h = v.co.x-5.957-.203*a
            n = V((-.567+.195*h+.058*a,s*(.367+.052*a),1.))
            return n.normalized().lerp(v.normal,.167).normalized()
        me.normals_split_custom_set_from_vertices([pane_normal(v) for v in me.vertices])
    _mullion()
    side_lights()
    _trim_heads()
    _replace(base.part(),'Windscreen','Windscreen.rim','Windscreen.seal',
             'Windscreen.Trim.Heads','Windscreen.Trim.Slots','Glass.bar')


SIDE_LIGHTS = (
    # lower left, lower right, upper left, upper right, in x and z
    ((6.275,.184),(7.049,.210),(6.573,.575),(7.116,.612)),
    ((7.186,.212),(7.906,.231),(7.241,.617),(7.546,.635)),
)


def _side_light(s,idx,u,v,h=0):
    a,b,c,d = SIDE_LIGHTS[idx]
    def mix(i):
        return (1-v)*(a[i]+u*(b[i]-a[i])) + v*(c[i]+u*(d[i]-c[i]))
    x,z = mix(0),mix(1)
    p = _side(x,z,s)
    # A swept cylindrical face. Maintain the reveal behind the outer frame.
    crown = .012*(2*v-1)**2
    p.y += s*(.86*h+.29*crown)
    return p


def _inner_reveal(tree,pos,idx,tint):
    """Cabin-side return seen behind the opaque side laminate. Look along
    the ray to a second, smaller aperture sunk inside the same jambs."""
    x,z,calc,node = _glazing_projection(tree,pos,REVEAL_DEPTH[idx])
    a,b,c,d = SIDE_LIGHTS[idx]
    def distance(p,r,h):
        dx,dz = r[0]-p[0],r[1]-p[1]
        n = math.hypot(dx,dz)
        interior = calc('MULTIPLY_ADD',-1030,h,x,-dz/n,(dz*p[0]-dx*p[1])/n)
        return calc('MULTIPLY_ADD',-820,h,z,dx/n,interior)
    back = distance(b,d,1670)
    top = distance(d,c,1360)
    bottom = distance(a,b,1050)
    edge = calc('SMOOTH_MIN',-600,1610,top,back,.064)
    border = calc('SMOOTH_MIN',-396,1450,edge,bottom,.064)
    # A narrow warm edge above the well, almost black in its depth.
    k = calc('MULTIPLY_ADD',-184,1450,border,4.9,.308)
    ramp = node('ValToRGB',42,1520)
    for j,(t,col,alpha) in enumerate(((.084,'12181A',1.),(.158,'626B61',1.),
                                     (.266,('BCBBAB','8F978D')[idx],1.),(.339,'6D796C',1.),
                                     (.417,'262824',.85),(.536,'0A1011',1.),
                                     (.652,'141816',0.))):
        keys = ramp.color_ramp.elements
        e = keys[j] if j<2 else keys.new(t)
        e.position = t
        e.color = (*shared._linear('#'+col)[:3],alpha)
    tree.links.new(k,ramp.inputs[0])
    # The deep coaming cuts the light at the lower corner. Only a short
    # part of the metal return catches the high sky.
    light = calc('MULTIPLY_ADD',-238,845,z,2.89,-.407)
    strength = calc('MULTIPLY',76,835,light,ramp.outputs['Alpha'])
    strength.node.use_clamp = True
    mix = node('MixRGB',342,753)
    tree.links.new(strength,mix.inputs[0])
    tree.links.new(tint,mix.inputs[1])
    tree.links.new(ramp.outputs[0],mix.inputs[2])
    return mix.outputs[0]


def _heat_glass(name,i):
    """The outer face stays glossy while the inner tint fades toward
    the coaming. The opening pane has a warmer cast."""
    mat = M[name] = shared.finish('glass','NOSE_'+name)
    tree = mat.node_tree
    b = tree.nodes.get('Principled BSDF')
    b.inputs['Metallic'].default_value = (.155,.086)[i]
    b.inputs['Roughness'].default_value = (.053,.069)[i]
    b.inputs['Coat Weight'].default_value = (.39,.76)[i]
    b.inputs['Coat Roughness'].default_value = .059
    b.inputs['Coat Tint'].default_value = shared._linear(('#C3D4CC','#DFE3D9')[i])
    co = tree.nodes.new('ShaderNodeTexCoord')
    sep = tree.nodes.new('ShaderNodeSeparateXYZ')
    tint = tree.nodes.new('ShaderNodeValToRGB')
    co.location=(-1006,210)
    sep.location=(-777,210)
    tint.location=(-522,210)
    stops = ([ (.211,'071417'),(.27,'0A1617'),(.41,'151D1C'),
                (.45,'283832'),(.506,'7F9496'),(.53,'97A599'),(.547,'1A2021') ] if i else
             [ (.20,'162422'),(.28,'0A1011'),(.306,'36423A'),(.313,'475243'),
               (.325,'0E1A1C'),(.386,'142425'),(.498,'455958'),(.53,'475F61'),(.56,'0F1818') ])
    _ramp(tint,stops)
    tree.links.new(co.outputs['Object'],sep.inputs[0])
    # Inner return under the sloping rear jamb. The lower shelf seen
    # beyond the sliding panel runs back towards the frame in perspective.
    slope = (.063,.445)[i]
    lean = tree.nodes.new('ShaderNodeMath')
    lean.operation='MULTIPLY_ADD'
    lean.location=(-742,-202)
    lean.inputs[1].default_value=slope
    lean.inputs[2].default_value=-slope*(6.72,7.39)[i]
    tree.links.new(sep.outputs[0],lean.inputs[0])
    height = tree.nodes.new('ShaderNodeMath')
    height.operation='ADD'
    height.location=(-529,-202)
    tree.links.new(lean.outputs[0],height.inputs[0])
    tree.links.new(sep.outputs[2],height.inputs[1])
    tree.links.new(height.outputs[0],tint.inputs[0])
    reveal = _inner_reveal(tree,co.outputs['Object'],i,tint.outputs[0])
    tree.links.new(reveal,b.inputs['Base Color'])
    b.location=(597,242)
    next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL').location=(901,242)


def side_lights():
    for i,name in enumerate(('SlidingLight','AftLight')):
        _replace(base.part(),name,name+'.rim',name+'.seal',name+'.Trim.Heads',name+'.Trim.Slots')
        _heat_glass(name,i)
        for s,key in SIDES:
            g = Batch(name+'_'+key)
            def window(u,v,h):
                return _side_light(s,i,u,v,h)
            _glazing(g,window,name,.63,.42,.046 if not i else .049)
            ob = g.finish(40)
            # The laminate does not carry the full barrel reflection.
            me = ob.data
            idx = g.slots[name]
            verts = set(j for f in me.polygons if f.material_index==idx for j in f.vertices)
            def laminated(v):
                if v.index not in verts:
                    return v.normal
                x = v.co.x
                if i:
                    # Small aft light is relatively upright, with a little
                    # more sky caught in the return at its forward edge.
                    flat = V((-.073,s,-.066+.135*(x-7.42)+.39*(v.co.z-.40)))
                    weight = .19
                else:
                    flat = V((-.195,s,.504+.105*(x-6.52)))
                    weight = .355
                return flat.normalized().lerp(v.normal,weight).normalized()
            me.normals_split_custom_set_from_vertices([laminated(v) for v in me.vertices])
            if not i:
                track = Batch('Opening_light_return_'+key)
                track.rail([window(.028+.94*j/20,-.066,.021)
                            for j in range(21)],.0065,'lip',8)
                track.rail([window(.077+.79*j/18,-.081,.015)
                            for j in range(19)],.005,'stain',8)
                track.finish()


def wipers():
    for s,key in SIDES:
        g = Batch('Wiper_'+key)
        d = _normal(s)
        def rest(u,h):
            return _screen(s,u,.081+.004*sin(pi*u),h)
        # Low parked blades, a slim zinc bow and a jointed turn at the spindle.
        g.rail([rest(.118+.772*i/18,.023) for i in range(19)],.011,'rubber',8)
        g.rail([rest(.126+.752*i/18,.033) for i in range(19)],.007,'lip',8)
        for a,b in ((.159,.465),(.541,.848)):
            g.rail([rest(a+(b-a)*i/10,.036+.011*sin(pi*i/10)) for i in range(11)],
                    .007,'brushed',8)
        joint = rest(.506,.053)
        c = _pivot(s)
        g.lathe(c,d,[(-.037,.037),(.018,.037),(.023,.032,'steel'),
                    (.042,.029,'brushed'),(.053,.024,'oldSeal')],'filler',16)
        g.rod(c+.052*d,c+.065*d,.016,'cadmium',n=6)
        g.rail(_spline([c+.042*d,rest(.9,.065),rest(.737,.061),joint]),
               .012,'brushed',8)
        g.rod(joint-.026*d,joint+.016*d,.019,'dull',n=12,bevel=.004)
        g.finish()


def build():
    """Build once on the already keyed aircraft, before shot retiming."""
    global COLL
    COLL = bpy.data.collections.new('NOSE')
    bpy.context.scene.collection.children.link(COLL)
    REPLACE.clear()
    _finishes()
    probe()
    radome()
    shield()
    pickups()
    chin()
    joint()
    strakes()
    panels()
    rain_tracks()
    painted_title()
    door()
    service_marks()
    windscreens()
    wipers()
    post()
    yokes()
    drag_stay()
    feed_lines()
    spindle()
    torque_links()
    well()
    gear_leaves()
    for ob in REPLACE:
        ob.hide_render = True
