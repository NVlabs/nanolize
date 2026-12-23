"""The crew-right window at the last six metres.

Both window roots and all four optical surfaces are shared. Work in vehicle
metres throughout. The flight keys carry the assembly. One clipped cord
end has a slight vibration in J time.
For S1 the useful adjustments live in grip_finish(), fence() and seal().
The LMP grip itself and all four pane objects keep their CAB_Core names.
No shot settings, runtime callbacks or external textures.
"""
from math import pi, tau, sin, cos, exp, sqrt, atan2, radians
from random import Random

import bpy
from mathutils import Vector as V, Matrix
import base as B
import shared as S


SEED = 11072069
LAMP_DIAMETER = .190
LAMP_WATTS = .780
LAMP_RGB = (1., .545, .235)          # reference 3200 K practical
LOUVRE_CELLS = 9
# Eight of the shared fasteners per side receive slotted heads. Indices
# in each row follow the actual 12 fasteners per side of the triangle.
HEADS = ((0, 1), (0, 6), (0, 10), (1, 2), (1, 4), (1, 8), (2, 3), (2, 9))
OFFSETS = {1: .00032, 6: -.00038, 12: .00035}
CHIPS = (3, 16, 17)  # One covered and two exposed, below the corner socket
KEEPER = (1, .610)
CDR_CLIPS = ((0, .407), KEEPER, (2, .626))
# The other two clips on the LMP side hold the vertical glare fence.
BINDINGS = ((.5379,.05998), (.6113,.07285))
LMP_TIES = ((1, .5963), (2, .384))
CDR_TIES = ((1, .214), (2, .417))
WIPES = ((0, .32), (1, .69))
COIL_TURNS = 28
GRIP_ARC = 94
GRIP_ROWS = 184
# Positions measured along LM_BAR, widths are in metres.
POLISH = ((.428, .0044), (.499, .0032), (.61, .0073))
RUB = .555
GRIP_FIRST, GRIP_LAST = .17, .85
X, Z = V((1, 0, 0)), V((0, 0, 1))


class Kit(S._Kit):
    def __init__(self):
        super().__init__('PORT')
        self.collection = bpy.data.collections.new(self.prefix)
        bpy.context.scene.collection.children.link(self.collection)
        self.rand = Random(SEED)
        self.cabin = B.ob(B.CABIN)

    def _name(self, name):
        return self.prefix + '_' + name


def frame(x, z):
    z = z.normalized()
    y = z.cross(x).normalized()
    return Matrix((y.cross(z), y, z)).transposed().to_quaternion()


def materials(k):
    k.metal = k.mat('Dural', S.DURAL, .84, .36, noise=470, bump=.000014)
    k.conductor = k.mat('Silvered bus',S.DURAL,.93,.29,noise=815,bump=.000012)
    k.oxide = k.mat('Satin conversion coat', '85877D', .57, .43,
                    noise=218., bump=.000014)
    k.dark = k.mat('Black anodize', '272826', .58, .46, noise=240, bump=.000018)
    k.steel = k.mat('Driver', 'A7A9A8', .88, .35, noise=670., bump=.000039)
    k.rubber = k.mat('Pressure seal', '202020', .04, .52,
                     noise=820., bump=.000047)
    k.felt = k.mat('Ray trap velvet', S.CARBON, 0, .84, noise=1420, bump=.00021)
    p = k.felt.node_tree.nodes['Principled BSDF']
    p.inputs['Sheen Weight'].default_value = .32
    p.inputs['Sheen Tint'].default_value = S._rgba('595655')
    k.ivory = k.mat('Ivory recess', 'B7AD98', .12, .62, noise=326, bump=.00014)
    k.tie = k.mat('Glass braid', 'B5AE94', .06, .73, noise=770, bump=.00007)


def stock(k, label, low, high, metal, rough, size, tooth, limits=(.18,.81)):
    """Bare and converted areas of one finish. Object space keeps the small
    variations fixed on the parts when the ship changes attitude."""
    m = k.mat(label,low,metal,rough,noise=size,bump=tooth)
    tree = m.node_tree
    p = tree.nodes.get('Principled BSDF')
    grain = next(n for n in tree.nodes if n.type=='TEX_NOISE')
    # Keep the micro-finish within one reflection regime. Fine noise in
    # roughness across the .3 boundary can leave dark spots after denoising.
    roll = next(n for n in tree.nodes if n.type=='MAP_RANGE')
    roll.inputs[3].default_value=rough-.057
    roll.inputs[4].default_value=rough+.057
    grain.inputs['Detail'].default_value=2.6
    grain.inputs['Roughness'].default_value=.57
    swatch = tree.nodes.new('ShaderNodeValToRGB')
    swatch.location=(-425,425)
    for el,col,pos in zip(swatch.color_ramp.elements,(low,high),limits):
        el.position=pos
        el.color=S._rgba(col)
    tree.links.new(grain.outputs['Fac'],swatch.inputs[0])
    tree.links.new(swatch.outputs[0],p.inputs['Base Color'])
    return m


def edge_materials(k):
    k.satin = stock(k,'Stamped aluminium','989E9E','CED4D1',.37,.417,726,.000029)
    k.scar = stock(k,'Rolled edges','888F88','C9D0CD',.52,.358,770,.000022)
    k.crown = stock(k,'Nickel plate','B5BCBC','E3E5E3',.86,.361,1390,.000018)
    k.lip = stock(k,'Slot bright cut','CDD2D1','E5E9E5',.88,.235,990,.000012)
    k.lacquer = k.mat('Torque seal','AF482B',.08,.50,noise=1730,bump=.000045)
    k.web = stock(k,'Cut pile','1D1D20','494741',0.,.84,1860,.00014)
    velvet=k.web.node_tree.nodes['Principled BSDF']
    velvet.inputs['Sheen Weight'].default_value=.43
    velvet.inputs['Sheen Tint'].default_value=S._rgba('989893')
    k.welt = stock(k,'Piping','353935','696B66',.06,.54,1430,.000058)
    k.thread = stock(k,'Binding thread','ADB4B1','E1E5DC',.015,.56,1220,.00007)
    k.fillet = stock(k,'Gunmetal silicone','3A3D41','58595B',.075,.365,1380,.000015)
    k.spring = stock(k,'Brushed spring','A0A7A5','DBDDD8',.69,.361,925,.000021)
    # Stretch the rolling marks along the formed strip.
    tree=k.spring.node_tree
    grain=next(n for n in tree.nodes if n.type=='TEX_NOISE')
    inp=grain.inputs['Vector']
    n=tree.nodes.new('ShaderNodeVectorMath')
    n.location=(-878,296)
    n.operation='DOT_PRODUCT'
    axis=V(B.LM_WINDOW[2])-V(B.LM_WINDOW[1])
    axis.x=-axis.x
    n.inputs[1].default_value=axis.normalized()
    tree.links.new(inp.links[0].from_socket,n.inputs[0])
    v=tree.nodes.new('ShaderNodeVectorMath')
    v.location=(-653,344)
    v.operation='MULTIPLY_ADD'
    v.inputs[1].default_value=(.35,.35,.35)
    tree.links.new(inp.links[0].from_socket,v.inputs[0])
    tree.links.new(n.outputs['Value'],v.inputs[2])
    tree.links.new(v.outputs['Vector'],inp)
    k.silver = stock(k,'Tinned heater lead','B5BAB7','E5E6E0',.72,.37,1160,.000016)
    k.lacing = stock(k,'Glass tape','CAC2AC','ECE9E1',.13,.437,1650,.000079)
    # The insulated strands retain a fine nap. The sill bead still has a
    # glossy skin, in contrast to the much drier gasket beside it.
    for mat,weight in ((k.lacing,.81),(k.thread,.64),(k.welt,.28)):
        p=mat.node_tree.nodes['Principled BSDF']
        p.inputs['Sheen Weight'].default_value=weight
        p.inputs['Sheen Tint'].default_value=S._rgba('E5DFD0')
        p.inputs['Sheen Roughness'].default_value=.53
    for mat,weight,rough in ((k.fillet,.44,.21),(k.silver,.26,.221),
                             (k.scar,.26,.236),(k.spring,.32,.17),
                             (k.crown,.34,.15)):
        p=mat.node_tree.nodes['Principled BSDF']
        p.inputs['Coat Weight'].default_value=weight
        p.inputs['Coat Roughness'].default_value=rough


class Window:
    """Datum is the outer pane. n is inwards. u walks the rim from top
    inboard corner down towards the console, then out, then up and back.
    Get the radiused contour directly from the insert, including its corners.
    """
    def __init__(self, right):
        self.right = right
        self.side = 'LMP' if right else 'CDR'
        self.root = B.ob(B.PANE if right else B.CABIN.rsplit('.', 1)[0]+'.CDR.Left')
        self.stem = self.root.name.rsplit('.', 1)[0]+'.'
        s = -1 if right else 1
        self.corners = [V((s*x, y, z)) for x, y, z in B.LM_WINDOW]
        a,b,c = self.corners
        self.mid = (a+b+c)/3
        self.eye = V(B.RIGHT_EYE if right else B.LM_EYE)
        self.n = (b-a).cross(c-a).normalized()
        if (self.eye-a).dot(self.n)<0:
            self.n.negate()
        self.rim = [v.co.copy() for v in self.ob('Pane1').data.vertices]

    def ob(self, suffix):
        return B.ob(self.stem+suffix)

    def uv(self, j, u, size=1., depth=0.):
        start,end = self.corners[j], self.corners[(j+1)%3]
        return self.mid+(start.lerp(end, u)-self.mid)*size+self.n*depth

    def align(self, j):
        return frame(self.corners[(j+1)%3]-self.corners[j], self.n)


def liner(k, p, q):
    """Stamp a shallow lamp bay into the owned head liner. Preserve the
    outside vertices and the existing corner radii. Without the recess the
    flat ceiling covers the upper third of the tilted lamp."""
    obj = B.ob(B.CABIN.rsplit('.',1)[0]+'.Head liner')
    old = obj.data
    verts = [v.co.copy() for v in old.vertices]
    faces = [tuple(f.vertices) for f in old.polygons]
    floor = min(verts,key=lambda v:v.z).z
    bottom = next(f for f in faces if all(abs(verts[v].z-floor)<.0001 for v in f))
    faces.remove(bottom)
    x = p.x-obj.location.x
    y = p.y-obj.location.y-.028
    height = .105
    cur = list(bottom)
    for rise,sx,sy in ((0,.143,.124),(height,.143,.124)):
        nxt=[]
        for i in bottom:
            v = verts[i]
            nxt.append(len(verts))
            verts.append(V((x+(sx if v.x>0 else -sx),y+(sy if v.y>0 else -sy),floor+rise)))
        for i,u in enumerate(cur):
            faces.append((u,cur[(i+1)%len(cur)],nxt[(i+1)%len(cur)],nxt[i]))
        cur = nxt
    faces.append(tuple(cur))
    obj.data = k._geo('Recessed liner',verts,faces,old.materials[0],False)
    a = p + q @ V((0.,0.,.039))
    b = V((a.x,a.y,obj.location.z+floor+height+.003))
    k.rod('Lamp swivel',a,b,.015,k.oxide,k.cabin,24)
    k.cyl('Joint plate',b-Z*.005,.034,.008,k.ivory,k.cabin,n=24,bevel=.0018)


def reading_light(k):
    """Louvres between the lamp and the two ports pass the panel key.
    The blades converge slightly to keep the footprint inside the frames.
    The only source is the area lamp itself, at the shared insert anchor.
    """
    p = V(B.READ_LIGHT)
    q = frame(X, p-V(B.READ_TARGET))
    liner(k,p,q)
    name = 'LAMP_Reading'
    d = bpy.data.lights.new(k._name(name), 'AREA')
    d.shape, d.size = 'DISK', LAMP_DIAMETER
    d.energy, d.color = LAMP_WATTS, LAMP_RGB
    d.spread = radians(172.)
    k._obj(name, d, p, q, k.cabin)
    hood = k.empty('Liner recess', p, q, k.cabin)
    k.cyl('Reading well', (0,0,.024), .104, .044, k.ivory, hood, n=40, bevel=.004)
    k.cyl('Reflector back', (0,0,.0017), .097, .002, k.oxide, hood, n=40)
    # The two cheeks brace the sheet-metal louvres.
    r = LAMP_DIAMETER/2 + .001
    h = .0522
    for i in range(LOUVRE_CELLS+1):
        x = r*(2*i/LOUVRE_CELLS-1)
        twist = .070 + 1.37*x
        k.box('Cutoff vane', (x-h*twist/2, 0, -h/2),
              (.00065 if 0<i<LOUVRE_CELLS else .002, .195, h*sqrt(1+twist**2)+.002),
              k.oxide, hood, (0,atan2(twist,1.),0))
    for y in (-.099,.099):
        k.box('Snoot', (0,y,-.025), (.2,.0034,.057), k.dark, hood, bevel=.00065)


def section(w, j, dx, dz):
    """Points on the radiused outline. Draw the inboard return a little
    further over the silvered edge beneath the glare fence."""
    # Each LM_WINDOW corner contributes ten points from shared.lm_window.
    # The straight lower edge connects the last point of B to the first
    # of C (indices 19 and 20). Follow the two inboard radii here.
    extra = min(1.,j/9.,max(0.,(19-j)/9.))
    if not w.right and dx<0:
        dx *= .81    # clear the end of the CDR lower cross ruler
    x = dx + min(0.,dx)*.102*extra
    return w.mid+(w.rim[j]-w.mid)*(1+x/185)+w.n*(dz*.001)


def surround(k, w, label, profile, mat, seam=False):
    """Closed section swept round the shared triangular opening. Dimensions
    are offsets from the nominal rim and height into the cabin in mm.
    Extra stations only along the photographed seal, for a slight inward
    set at the clip and compression of the felt beneath it.
    """
    pts = []
    j0, t0 = KEEPER
    start = w.corners[j0]
    axis = w.corners[j0+1]-start
    y = w.n.cross(axis).normalized()
    for j in range(len(w.rim)):
        a = j/len(w.rim)*tau
        b = (j+1)/len(w.rim)*tau
        steps = [0.]
        if w.right and j==19:
            steps += [.02,.31,.45]+[.508+.0038*i for i in range(72)]+[.85,.98]
        for f in steps:
            for dx,dz in profile:
                point = section(w,j,dx,dz)
                if f:
                    point = point.lerp(section(w,j+1,dx,dz),f)
                if seam:
                    phase = a+(b-a)*f
                    point += w.n*(.00023*sin(7*phase+.6)+.00013*sin(19*phase-1.4))
                if w.right and j==19:
                    t = (point-start).dot(axis)/axis.length_squared
                    gap = (t-t0)*axis.length
                    load = exp(-(gap/.0083)**4)
                    shoulder = exp(-((abs(gap)-.013)/.005)**2)
                    spread = exp(-(gap/.076)**4)
                    if seam:
                        point -= y*(load*.00145-shoulder*.00026)
                        point += w.n*(.00032*spread*sin(t*219.+.5))
                    else:
                        # Leave the buried sill seated against the glass.
                        lip = min(1.,max(0.,(-dx-20.)/3.))
                        tuck = .00039*load-.00011*shoulder
                        ripple = .000045*sin(246*t)+.000022*sin(577*t+.83)
                        point -= y*((tuck+spread*ripple)*lip)
                pts.append(point)
    count = len(profile)
    faces = []
    for j in range(len(pts)//count):
        for i in range(count):
            u = j*count+i
            v = j*count+(i+1)%count
            f = (u,(u+count)%len(pts),(v+count)%len(pts),v)
            faces.append(f if w.right else f[::-1])
    return k.mesh(label+'.'+w.side, pts, faces, mat, w.root, smooth=True)


def edge(w,j,t,width,depth):
    # width is measured in the plane from the cut edge towards clear glass.
    a,b = w.corners[j],w.corners[(j+1)%3]
    e = w.n.cross(b-a).normalized()
    if not w.right:
        e.negate()
    return a.lerp(b,t)+e*width+w.n*depth


def lace_bus(k,w,p,q,side):
    """Double glass-cord seizing on either side of the heater spring.
    Tension is taken by the two turns. Only one short clipped end is loose."""
    def loc(x,y,z):
        return p+q@V((x*.001,y*.001,z*.001))
    pitch=.761 if side<0 else .72
    r=.32 if side<0 else .293
    bias=2.13 if side<0 else 2.48
    for j in range(2):
        path=[]
        for i in range(25):
            t=i/24+j
            a=bias+t*tau
            x=pitch*(t-1)+.077*sin(1.8*a-.4)
            rad=1.46 if side<0 else 1.365
            path.append(loc(x,(rad+.025*j)*cos(a),rad*sin(a)))
        k.tube('Heater seizing',path,r*.001,k.lacing,w.root)
    if side<0:
        # Short insulating varnish sleeve under the tied-off end.
        k.rod('Insulating sleeve',loc(-2.20,0.,0.),loc(1.91,0.,0.),.001205,k.rubber,w.root,n=24)
    # The knot on the upper side crosses its own bridge. Its short end
    # tucks back against the dark seat.
    legs=[(.74,-.60,1.17),(.98,-.58,1.39),(.86,-.51,1.75),
          (.38,-.33,1.96),(-.03,-.18,1.99),(-.73,-.33,1.82),
          (-.98,-.54,1.44),(-.74,-.82,1.08),(-.34,-.81,1.13),
          (.03,-.87,1.46),(.16,-.62,1.96),(.03,-.30,2.31),
          (-.19,.03,2.11),(-.52,-.05,1.73)]
    k.tube('Cord lock',[loc(x,y,z) for x,y,z in legs],r*.001,k.lacing,w.root)
    if side>0:
        k.tube('Tucked end',[loc(x,y,z) for x,y,z in
                 ((.16,-.62,1.96),(.84,-.97,1.86),(1.72,-1.2,1.65),
                  (2.71,-1.39,1.20))],r*.001,k.lacing,w.root)
        return
    # Local bend towards the rubber. At 4K the end can flex about four
    # pixels while the bus, pane and both tips of the spring stay locked.
    tail=[(0.,0.,0.),(-.41,.18,.045),(-.96,.19,.09),(-1.61,.108,.274),
          (-2.23,-.14,.56),(-3.56,-.6,1.105),(-4.3,-.8,1.29),
          (-4.92,-.996,1.31),(-5.26,-1.08,1.29)]
    knot=k.empty('Strain at knot',loc(-.68,-.34,1.85),q,w.root)
    loose=k.tube('Frayed tie',[V(p)*.001 for p in tail],.000268,k.lacing,knot,res=2)
    for i,pt in enumerate(loose.data.splines[0].points):
        pt.radius=(1.08,1.,1.,.94,.97,.99,.95,.89,.84)[i]
    for j in (0,1):
        fray=[(-4.97,-.996,1.314),(-5.31,-1.12+j*.21,1.29+j*.14),
              (-5.58-j*.6,-1.17+j*.44,1.24+j*.36),(-5.61-j*.72,-1.2+j*.71,1.21+j*.24)]
        k.tube('Fibre',[V(p)*.001 for p in fray],.000096,k.thread,loose,res=0)
    for j in range(-1,B.CUTOFF+16):
        # Finite response, with a very small irregular engine vibration.
        # The final motion decays after shutoff and is gone before the hold.
        drive=max(0.,min(1.,(B.CUTOFF+13-j)/13))
        drive*=drive*(3-2*drive)
        pulse=sin(.069*j+1.6)**2
        amp=(.019+.023*pulse+.021*exp(-((j-B.PADS)/7.)**2))*drive
        loose.rotation_euler[2]=amp*(sin(1.28*j+.3*sin(.16*j))+.32*sin(2.07*j))
        loose.rotation_euler[1]=amp*(.62*sin(.74*j-.52)+.38*sin(1.24*j+.12))
        for axis in (1,2):
            loose.keyframe_insert('rotation_euler',index=axis,frame=j)
    B.on_J(loose)


def fillet(k,w):
    """Rubber-to-silica meniscus only on the pressure side of the rim.
    A very small squeeze-out under the clip and a second tool pass on the
    right. Carry the rubber underneath to avoid a floating edge."""
    sections=65
    path=[]
    for i in range(sections):
        t=.552+i*.00168
        dx=(t-.610)*643.
        squeeze=.30*exp(-(dx/8.1)**2)+.17*exp(-((dx+16.)/2.4)**2)
        squeeze+=.06*sin(211.*t+1.7)+.046*sin(657.*t)
        profile=((23.45,15.54),(25.22+squeeze,15.54),(25.46+squeeze,15.688),
                 (25.35+squeeze,15.788),(24.92+.66*squeeze,15.948),
                 (24.59,16.36+.33*squeeze),(24.51,16.67),(23.92,16.76))
        path.extend(edge(w,1,t,.001*d,.001*h) for d,h in profile)
    faces=[]
    n=len(profile)
    for i in range(sections-1):
        for j in range(n):
            a=i*n+j
            b=i*n+(j+1)%n
            faces.append((a,b,b+n,a+n))
    faces.extend((tuple(reversed(range(n))),tuple(range(len(path)-n,len(path)))))
    k.mesh('Sealant toe',path,faces,k.fillet,w.root,True)


def outer_seat(k,w):
    """Rolled edge of the retainer on the thermal side. Only about 0.8 mm
    of metal shows through the pressure pane above the silicone fillet.
    The foot of the hem is buried in the existing outer gasket."""
    profile=[(17.7,.18),(20.46,.18),(21.17,.27),(21.43,.52),(21.49,.86),
             (21.4,1.14),(21.07,1.39),(20.55,1.42),(20.56,1.05),
             (18.5,1.05),(18.5,2.62),(17.7,2.62)]
    n=len(profile)
    verts,faces=[],[]
    steps=39
    for i in range(steps):
        t=.544+.126*i/(steps-1)
        # A little waviness between crimps, one compression under the clip.
        set_in=.18*exp(-((t-.61)/.008)**2)+.061*sin(t*187.+.53)+.039*cos(t*422.)
        lead=min(i,steps-1-i)
        inset=max(0.,1.-lead/5.)**2
        for d,h in profile:
            d-=set_in*max(0.,(d-19.)/2.5)+2.37*inset
            verts.append(edge(w,1,t,d*.001,h*.001))
    for i in range(steps-1):
        for j in range(n):
            u=i*n+j
            v=i*n+(j+1)%n
            faces.append((u,v,v+n,u+n))
    faces.extend((tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))))
    hem=k.mesh('Outer glazing hem',verts,faces,k.dark,w.root,True)
    hem.data.materials.append(k.scar)
    for f in hem.data.polygons[:-2]:
        if f.index%n in (3,4):
            f.material_index=1


def seal(k, w):
    # A seated lip over the existing pressure pane. Leave the conductive
    # film and inter-pane space alone. The shaded groove receives the bus.
    surround(k,w,'Return',
             [(-22.8,15.46),(-11,15.46),(-10,31),(-16,32),
              (-18.6,29),(-20.4,24),(-20.8,21.2),(-21.5,20.8),
              (-21.95,20.3),(-21.92,19.8),(-21.82,18.8),(-22.1,18.45),
              (-23.23,18.35),(-23.88,18.12),(-24.14,17.78),(-24.18,16.84),
              (-24.10,16.4),(-23.8,15.97),(-23.35,15.59)],k.rubber)
    surround(k,w,'Velvet mask',
             [(-12,29),(6,31),(7,56),(3,57),(-7,52),(-17.6,42),
              (-19,39),(-20,34),(-20.65,26),(-20.6,23.4),(-20.15,23.05)],
             k.felt,True)
    # Refine the existing silver wire instead of doubling the conductor.
    wire = w.ob('Wire')
    wire.data = wire.data.copy()
    wire.data.name = k._name(w.side+' Bus')
    wire.data.materials[0] = k.silver if w.right else k.conductor
    wire.data.bevel_depth = .00114
    wire.data.bevel_resolution = 5
    for i,point in enumerate(wire.data.splines[0].points):
        point.co = (*section(w,i,-22.62,19.22),1.)
    for j,t in (LMP_TIES if w.right else CDR_TIES):
        # Lacquered fibre tied directly to the bus, with a hint of pitch.
        a,b = [section(w,u,-22.62,19.22) for u in ((19,20) if j==1 else (29,0))]
        axis = (w.corners[(j+1)%3]-w.corners[j]).normalized()
        p = a.lerp(b,(w.uv(j,t)-a).dot(axis)/(b-a).dot(axis))
        q = w.align(j)
        if j==1 and w.right:
            lace_bus(k,w,p,q,-1)
            lace_bus(k,w,p+axis*.02372,q,1)
            fillet(k,w)
            outer_seat(k,w)
            continue
        # Keep the two tails inside the groove on the frame side.
        turn = pi if w.right else 0.
        v = [p+q@V((.00087*(a-.5), .00133*cos(turn+a*tau), .00124*sin(turn+a*tau)))
             for a in (i/24 for i in range(25))]
        k.tube('Lacing turn',v,.00032,k.tie,w.root)
    for j,t in ((KEEPER,) if w.right else CDR_CLIPS):
        clip(k,w,j,t)


def clip(k,w,j,t):
    """A thin pressed spring. Bend a constant-thickness strip around the
    edge of the bus. A soft bead stiffens the span between the two bends."""
    p = edge(w,j,t,0,0)
    x = (w.corners[(j+1)%3]-w.corners[j]).normalized()
    y = w.n.cross(x)*(1 if w.right else -1)
    lip = (26.9,24.0,23.5)[j]*(1 if w.right else .81)
    path = [(lip-2.6,17.5), (lip-.35,18.6), (lip,19.45), (lip-.34,20.44),
            (lip-1.39,22.2), (lip-1.8,25.), (lip-1.63,30.5), (lip-1.93,34.5),
            (lip-3.82,40.), (9.65,54.), (5.46,57.87), (.74,59.80), (-6.5,60.)]
    # Rounded edges at either side of a 0.63 mm spring strip.
    steps = 4 if w.right else 2
    w0 = 5.21+k.rand.uniform(-.18,.18)
    arc = [(-w0,-.18),(-w0+.1,-.295),(-w0+.26,-.315)]
    arc += [(.85*w0*i/4,-.315) for i in range(-4,5)]
    arc += [(w0-.26,-.315),(w0-.1,-.295),(w0,-.18)]
    arc += [(-l,-d) for l,d in arc]
    if not w.right:
        arc=arc[::2]
    row = len(arc)
    samples = []
    pts = [V(v) for v in [path[0]]+path+[path[-1]]]
    for i in range(len(path)-1):
        a,b,c,d = pts[i:i+4]
        for l in range(steps):
            f = l/steps
            samples.append(b+f*.5*((c-a)+f*((2*a-5*b+4*c-d)+f*(3*(b-c)+d-a))))
    samples.append(pts[-1])
    verts = []
    for i,v in enumerate(samples):
        d,h = v
        u = (samples[min(i+1,len(samples)-1)] - samples[max(0,i-1)]).normalized()
        # The die mark fades into the curl over the heater.
        press = min(1.,max(0.,(h-19.)/9),max(0.,(57.-h)/8))
        for l,r in arc:
            a = r + press*(.56*exp(-((l+.17)/1.68)**2) + .045*sin(.31*h+.39*l))
            if w.right:
                # Spring-back at the loaded corner and the slight wandering
                # ridges made by one stroke of a press.
                a += press*(.093*sin(h*.71+l*.72)+.050*sin(1.62*l+.44*h))
                # The die leaves slight channels flanking the bead.
                a -= press*.201*exp(-((abs(l+.13)-2.25)/.63)**2)
                a += .124*exp(-((l-3.68)/1.35)**2-((h-26.)/3.83)**2)
            verts.append(p+.001*(x*l+y*(d+u.y*a)+w.n*(h-u.x*a)))
    faces = []
    for i in range(len(samples)-1):
        for l in range(row):
            v = i*row+l
            u = i*row+(l+1)%row
            faces.append((v,u,u+row,v+row))
    # Cap each thin strip as a fan to preserve its rounded corners.
    for base,flip in ((0,True), (len(verts)-row,False)):
        center=len(verts)
        verts.append(sum(verts[base:base+row],V())/row)
        for l in range(row):
            f=(center,base+l,base+(l+1)%row)
            faces.append(f[::-1] if flip else f)
    if not w.right:
        faces=[f[::-1] for f in faces]
    strip=k.mesh('Spring keeper',verts,faces,k.spring if w.right else k.steel,w.root,True)
    if w.right:
        strip.data.materials.append(k.lip)
        strip.data.materials.append(k.scar)
        for f in strip.data.polygons[:-2*row]:
            if f.index%row in (0,1,13,14,15,16,28,29):
                f.material_index=1
            elif f.index%row in (4,10,19,25):
                f.material_index=2
    for f in strip.data.polygons[-2*row:]:
        f.use_smooth=False
    q=w.align(j)
    k.cyl('Spring rivet',p+w.n*.06045-y*.001,.0026,.002,
          k.steel,w.root,q,20,.00045)


def folded_edge(k,w,profile):
    """Folded lower return against the inboard jamb. One leg of the
    fold is under the felt. The other closes against the lower catch."""
    def lip(t):
        for (a,b),(c,d) in zip(profile,profile[1:]):
            if a<=t<=c:
                return b+(d-b)*(t-a)/(c-a)
    def point(t,di,hi):
        return edge(w,0,t,lip(t)+.001*di,.001*hi)
    verts,faces=[],[]
    stations=35
    for i in range(stations):
        t=.534+.084*i/(stations-1)
        e=(t-.534)/.084
        form=.39+.61*e**2
        h=68.3-11.9*form
        bend=.085*sin(276*t+.16)+.04*sin(441*t)
        d=-2.8+3.2*form+bend
        path=[(-4.7,68.7),(-4.7,67.9),(-1.55,67.8),
              (d-1.01,h+.42),(d-.72,h-.13),(d-.3,h-.32),
              (d+.32,h-.29),(d+.67,h+.16),(d+.79,h+.63),
              (d+.41,h+.81),(d-.27,h+.43),(-.48,68.5)]
        for di,hi in path:
            verts.append(point(t,di,hi))
    n=len(path)
    for i in range(stations-1):
        for j in range(n):
            a=i*n+j
            b=i*n+(j+1)%n
            faces.append((a,b,b+n,a+n))
    faces.extend((tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))))
    flap=k.mesh('Reinforced underfold',verts,faces,k.welt,w.root,True)
    flap.data.materials.append(k.rubber)
    for f in flap.data.polygons[:-2]:
        if 4<=f.index%n<=8:
            f.material_index=1
    # A slightly wandering lock stitch with the ends buried in the line of
    # piping. The crown of the stitches flattens close to each fastener.
    rnd=Random(SEED+102)
    lay=Random(SEED+103)
    t=.506
    while t<.616:
        stride=rnd.uniform(.00375,.0051)
        if min(abs(t-b) for b,_ in BINDINGS)>.007:
            v=[]
            tug=lay.uniform(.32,.59)
            span=lay.uniform(.72,.89)
            rise=lay.uniform(.74,.91)
            worn=.57<t<.58
            for u in (0.,.18,.40,.64,.86,1.):
                f=t+stride*span*u
                drift = .20*sin(143*f)+.085*cos(309*f+.33)
                v.append(point(f,-4.62+drift+tug*sin(pi*(u-.33)),
                               70.46+rise*sin(pi*u)+.4*drift))
            k.tube('Lock stitch',v,rnd.uniform(.000147,.000187),k.thread,w.root,res=1)
            if worn:
                path=[v[2],v[3]+w.n*.00021,
                      point(f+.0005,-4.36,71.26),point(f+.0011,-4.26,71.12)]
                k.tube('Raised ply',path,.000061,k.thread,w.root,res=0)
        t+=stride


def screw_bezel(k,w,center,q,hero):
    """Turned rim around a blackened captive seat. Its roundover and
    hairline annulus take different reflections from the driver's slot."""
    v,f=[],[]
    path=[(2.48,.221),(2.65,.227),(2.73,.329),(2.83,.327),
          (2.94,.245),(2.971,.098),(2.90,.043),(2.48,.047)]
    n=40 if hero else 24
    m=len(path)
    for i in range(n):
        a=tau*i/n
        for r,z in path:
            v.append(center+q@V((r*cos(a)*.001,r*sin(a)*.001,z*.001)))
    for i in range(n):
        for j in range(m):
            b=i*m+j
            c=i*m+(j+1)%m
            f.append((b,c,(c+m)%len(v),(b+m)%len(v)))
    rim=k.mesh('Coined bezel',v,f,k.scar,w.root,True)
    rim.data.materials.append(k.dark)
    for face in rim.data.polygons:
        if face.index%m in (0,4,5,6,7):
            face.material_index=1


def witness(k,w,p,q):
    # Small trace of inspection lacquer on the rim of the captive head.
    # Broken when the slot was last turned. p is the screw datum.
    def stroke(coords,r):
        k.tube('Lacquer', [p+q@(V(v)*.001) for v in coords],r,k.lacquer,w.root,res=1)
    stroke([(-.49,1.77,.808),(-.54,1.85,.875),(-.535,2.035,.802),
            (-.62,2.095,.714),(-.664,2.14,.552),(-.623,2.16,.426)],.000129)
    stroke([(-.78,2.54,.058),(-.87,2.621,.158),(-.85,2.79,.068),(-.86,2.99,-.184)],.000146)


def fence(k,w):
    """A folded edge on the inboard glare guard below the first socket."""
    # Cut away for the upper socket. Two clips hold the inboard binding.
    # The lower return reaches panel 3.
    j = 0
    profile = [(.258,-.009),(.263,.024),(.276,.032),(.322,.046),(.369,.052),
               (.397,.0535),(.49,.0543),(.54,.0549),(.588,.0555),(.638,.056),
               (.735,.06),(.77,.057),(.811,.046),(.825,-.009)]
    pts = [edge(w,j,t,d,h) for h in (.068,.0704) for t,d in profile]
    n=len(profile)
    ff=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    ff.extend((i,n+i,n+(i+1)%n,(i+1)%n) for i in range(n))
    k.mesh('Glare fence', pts,ff,k.web,w.root,bevel=.00075)
    folded_edge(k,w,profile)
    # Two clips have left a small set in the hollow rolled guard,
    # with a narrower, cooler reflection between their footprints.
    spine = []
    for (t,d),(u,e) in zip(profile[1:-2],profile[2:-1]):
        count = 16 if .47<t<.60 else 1
        for i in range(count):
            a=i/count
            f=t+(u-t)*a
            y=d+(e-d)*a-.0001
            squeeze=sum(exp(-((f-s)/.008)**4) for s,_ in BINDINGS)
            swell=.000062*sin(177.*f+.56)+.000033*cos(387.*f)
            spine.append(edge(w,j,f,y+swell-.00022*squeeze,.0695-.00031*squeeze))
    spine.append(edge(w,j,profile[-2][0],profile[-2][1]-.0001,.0695))
    k.tube('Turned binding',spine,.00158,k.scar,w.root,res=4)
    # Stitch line along the edge, recessed against the conductor.
    bead = []
    for (t,d),(u,e) in zip(profile[1:-2],profile[2:-1]):
        steps = max(2,int((u-t)*192))
        for i in range(steps):
            f = i/steps
            v = t+(u-t)*f
            drift = .00020*sin(143*v)+.000085*cos(309*v+.33)
            bead.append(edge(w,j,v,d+(e-d)*f-.0046+drift,.07045+.4*drift))
    # A small blackened clinch fixes the fuzzy facing between clips.
    # Off-centre punch on the crown leaves a bright crescent beside it.
    q=w.align(0)
    seat=edge(w,0,.5741,.04772,.07044)
    k.cyl('Facing clinch',seat,.00194,.00042,k.dark,w.root,q,32,.00017)
    p=seat+w.n*.000174 + .00016*(q@X)
    k.cyl('Upset rim',p,.00152,.00029,k.scar,w.root,q,32,.00012)
    snap=k.ball('Black snap',p+.0001*w.n,.00142,k.dark,w.root,(1.,.98,.401),18)
    snap.rotation_mode='QUATERNION'
    snap.rotation_quaternion=q
    k.cyl('Centre mark',p+.000648*w.n,.000328,.000069,k.satin,w.root,q,16,.000022)
    k.tube('Felt seam',bead,.00062,k.welt,w.root,res=2)
    for index,(t,reach) in enumerate(BINDINGS,start=2*len(HEADS)):
        q = w.align(0)
        binding_clip(k,w,t,reach,q)
        center = edge(w,0,t,.05325 if t<.56 else .05346,.07191)
        center += (q@X)*(.000152 if t<.56 else -.000286)
        k.cyl('Retainer seat',center,.00296,.00054,k.dark,w.root,q,40,.00014)
        q = q @ Matrix.Rotation(.83 if t<.56 else pi-.42,3,'Z').to_quaternion()
        screw_bezel(k,w,center,q,t<.56)
        shank = center+w.n*.00019
        slot(k,w,shank,q,.00228,chip=index in CHIPS,hero=True,
             bruise=1. if t<.56 else .69)
        if t<.56:
            witness(k,w,shank,q)


def binding_clip(k,w,t,reach,q):
    """Short tapered fingers pressed out of the same stock. Rounded tips
    follow the two stud silhouettes close to the left edge of S1."""
    heel=.00355 if t<.56 else .00421
    toe=.00106 if t<.56 else .00203
    stations = [(.032,heel),(reach-.00524,heel),(reach,toe)]
    if t>.56:
        stations[-1]=reach+.00052,toe
    shape = [(width,d) for d,width in stations]+[(-width,d) for d,width in reversed(stations)]
    if t>.56:
        # Slightly broader lower tab hooks over the folded end.
        shape[1]=(.00469,reach-.00468)
        shape[2]=(.0034,reach+.00052)
    p = edge(w,0,t,0,0)
    vs = [p + q@V((x,y,z)) for z in (.0686,.07192) for x,y in shape]
    n = len(shape)
    fs = [tuple(reversed(range(n))),tuple(range(n,2*n))]
    fs.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
    o = k.mesh('Binding clip',vs,fs,k.satin,w.root,bevel=.00077)
    o.data.materials.append(k.scar)
    mod = o.modifiers[-1]
    mod.material=1
    mod.segments=6
    mod.angle_limit=.26


def slot(k,w,p,q,r,*,chip=False,hero=False,bruise=1.):
    """Actual slot walls. Two half-crowns, radiused into the top plane.
    A slipped driver has bruised one wall on two of the heads."""
    n = 28 if hero else 10
    material = k.crown if hero else k.steel
    k.cyl('Driver seat',p+w.n*r*.054,r*.997,r*.21,k.dark,w.root,q,n=2*n)
    verts,faces = [],[]
    profile = [(1.,.144,.104), (1.,.223,.104), (.975,.290,.104),
               (.936,.334,.105), (.868,.361,.12), (.81,.372,.141)]
    if hero:
        profile += [(.755,.400,.152), (.62,.421,.164),(.495,.431,.164)]
    for sign in (1,-1):
        b=len(verts)
        for rho,z,slot_width in profile:
            cut=atan2(slot_width,sqrt(rho*rho-slot_width*slot_width))
            loop=[(rho*cos(cut+(pi-2*cut)*i/n),rho*sin(cut+(pi-2*cut)*i/n))
                  for i in range(n+1)]
            if chip and sign==1:
                for l,amount in ((.14,0.),(.224,.045),(.309,.108),(.34,.047),(.43,0.)):
                    loop.append((l,slot_width+amount*bruise*max(0.,(z-.25)/.122)))
            for x,y in loop:
                verts.append(p+q@V((x*r*sign,y*r*sign,z*r)))
        size=len(loop)
        for i in range(len(profile)-1):
            for l in range(size):
                u,v=b+i*size+l,b+i*size+(l+1)%size
                faces.append((u,v,v+size,u+size))
        for base,flip in ((b,True),(len(verts)-size,False)):
            center=len(verts)
            # The base slot is straight under the chip. A small fan avoids
            # ill-conditioned triangles under its nearly collinear edge.
            x0 = .309 if size>n+1 else 0.
            # A centre in the narrow land between the notch and crown.
            y0 = .355 if hero and x0 and not flip else .41
            verts.append(p+q@V((x0*r*sign,y0*r*sign,
                                (profile[0 if flip else -1][1])*r)))
            for l in range(size):
                f=(center,base+l,base+(l+1)%size)
                faces.append(f[::-1] if flip else f)
    o=k.mesh('Retainer screw' if hero else 'Captive crown',verts,faces,material,w.root)
    polys=o.data.polygons
    if hero:
        o.data.materials.append(k.lip)
        # Rolled-over wall of the notch, just above the flat cut of the bit.
        # Keep the burr narrow. It catches the same light as the slot bevel.
        if chip:
            edge=[(.179,.168,.411),(.214,.22,.433),(.292,.311,.448),
                  (.321,.321,.436),(.368,.228,.433),(.431,.163,.416)]
            ridge=[p+q@(V((u,.164+(v-.164)*bruise,z))*r) for u,v,z in edge]
            k.tube('Slot burr',ridge,.000074*sqrt(bruise),k.lip,w.root)
    start=0
    for side in (0,1):
        size=n+1+(5 if chip and side==0 else 0)
        for i in range(len(profile)-1):
            for l in range(n):
                polys[start+i*size+l].use_smooth=True
            if hero and (i==3 or i==4):
                for l in range(n,size):
                    polys[start+i*size+l].material_index=1
        start+=(len(profile)+1)*size


def heads(k,w):
    for i,(j,t) in enumerate(HEADS):
        index = i + (0 if w.right else len(HEADS))
        p = w.uv(j,(t+.5)/12,1.123,.067)
        q = w.align(j)
        p += (q@X)*OFFSETS.get(index,0.)
        q = q @ Matrix.Rotation(k.rand.uniform(-pi,pi),3,'Z').to_quaternion()
        k.cyl('Captive washer',p-w.n*.0017,.0071,.0029,k.dark,w.root,q,n=20,bevel=.0004)
        slot(k,w,p-w.n*.0003,q,.00529,chip=index in CHIPS)


def panes(k,w):
    """Two faint edge wipes in the gloss of the *existing* inner pane.
    No changes to glass tint, reflection ratio, loss or the outer pane.
    """
    ob = w.ob('Pane2')
    ob.data = ob.data.copy()
    ob.data.name = k._name(w.side+' Pressure pane')
    mat = ob.data.materials[0].copy()
    mat.name = k._name(w.side+' Clear silica')
    ob.data.materials[0] = mat
    nt = mat.node_tree
    ns = nt.nodes
    link = nt.links.new
    pr = ns.get('Principled BSDF')
    tex = ns.new('ShaderNodeTexCoord')
    tex.location=(-1400,-280)
    rough = None
    wipes=((0,.447),(1,.613)) if w.right else WIPES
    for i,(j,t) in enumerate(wipes):
        p = w.eye+(w.uv(j,t)-w.eye)*S.LM_LPD_PANES[1]
        dist = ns.new('ShaderNodeVectorMath')
        dist.operation = 'DISTANCE'
        dist.location=(-1160,-250-i*260)
        dist.inputs[1].default_value = p
        link(tex.outputs['Object'],dist.inputs[0])
        grad = ns.new('ShaderNodeValToRGB')
        grad.location=(-900,-250-i*260)
        link(dist.outputs['Value'],grad.inputs[0])
        ramp = grad.color_ramp
        ramp.interpolation='EASE'
        ramp.elements[0].color=(0,0,0,1)
        ramp.elements[1].color=(0,0,0,1)
        for r,s in ((.023,0),(.029,.009),(.032,.003),(.035,.011),(.040,0)):
            if w.right:
                s*=2.1
            ramp.elements.new(r+i*.002).color=(s,s,s,1)
        add = ns.new('ShaderNodeMath')
        add.operation = 'ADD'
        add.location=(-582+i*183,-340)
        if rough is None:
            add.inputs[0].default_value = pr.inputs['Roughness'].default_value
        else:
            link(rough,add.inputs[0])
        link(grad.outputs[0],add.inputs[1])
        rough = add.outputs[0]
    link(rough,pr.inputs['Roughness'])


def end_fittings(k,w):
    # The short sockets stand off the plane. End A is by the inboard post,
    # end B is beside the lower frame, close to the outboard corner.
    a,b = map(V,B.LM_BAR)
    for p,other,j in ((a,b,0),(b,a,1)):
        d = (other-p).normalized()
        s = w.corners[j]
        e = w.corners[j+1]-s
        t = (p-s).dot(e)/e.length_squared
        foot = w.uv(j,t,1.087,.056)
        k.box('Shoe',foot,(.056,.038,.017),k.dark,w.root,w.align(j),.0032)
        k.rod('Bar standard',foot,p,.0146,k.oxide,w.root,n=24,r2=.012)
        k.rod('Ferrule',p-d*.009,p+d*.029,.0175,k.dark,w.root,n=32)
        k.rod('Latch ring',p+d*.022,p+d*.026,.0181,k.steel,w.root,n=32)
        k.rod('Latch pivot',p+w.n*.012,p+w.n*.019,.0072,k.metal,w.root,n=16)


def camera_bracket(k,w):
    """High inboard fixture, over the coil. Keep both insert objects and
    bring the lens entirely behind the pressure pane and above the sightline.
    The actual shot camera stays at the specified right-eye location."""
    mount = w.ob('Camera mount')
    optic = w.ob('Objective')
    # Hold the original tilted shoe, extending its standoff off the return.
    mount.location = w.corners[0]+V((-.044,.165,.032))
    mount.data = mount.data.copy()
    mount.data.name = k._name('Inboard block')
    mount.data.materials[0] = k.dark
    k.box('Camera shoe',(0,0,.062),(.078,.076,.009),k.oxide,mount,bevel=.0021)
    k.box('Camera hinge',(-.001,-.012,.086),(.028,.056,.05),k.oxide,mount,bevel=.004)
    k.rod('Clamp pin',(-.029,-.013,.079),(.029,-.013,.079),.007,k.steel,mount,20)
    k.rod('Lock knob',(-.043,-.013,.079),(-.023,-.013,.079),.011,k.dark,mount,20)
    k.box('Top bracket',mount.location+V((0,-.039,.092)),(.094,.109,.023),k.oxide,w.root,bevel=.005)
    a,b,c = w.corners
    f = a+(b-a)*.120+(c-a)*.145+.030*w.n
    axis = (V(B.RIGHT_EYE)-V(B.RIGHT_AIM)).normalized()
    optic.rotation_mode = 'QUATERNION'
    optic.rotation_quaternion = frame(X,axis)
    optic.location = f + axis*.0375
    optic.data = optic.data.copy()
    optic.data.name = k._name('Recessed objective')
    optic.data.materials[0] = k.dark
    k._bevel(optic,.0012)
    k.cyl('Lens collar', (0,0,-.028),.0315,.008,k.rubber,optic,n=36,bevel=.0012)
    k.cyl('Lens foot', (0,0,.024),.033,.025,k.dark,optic,n=32,bevel=.0014)
    k.box('Socket',(-.006,-.012,-.056),(.084,.074,.052),k.dark,mount,bevel=.008)
    cable(k,w,mount)


def cable(k,w,mount):
    """Re-dress the shared red lead in a very shallow sag between two
    clamped ends. The short straight run bends clear of the hinge pin."""
    ob = w.ob('Lead')
    cu = ob.data.copy()
    cu.name = k._name('Recoil lead')
    ob.data = cu
    sp = cu.splines[0]
    a = mount.location + mount.rotation_euler.to_matrix() @ V((-.052,-.002,.011))
    b = w.corners[2]+V((.097,-.008,.144))
    tail = (b-a).normalized()
    u = Z.cross(tail).normalized()
    v = tail.cross(u)
    # Auxiliary strain relief bends at each end are straightened into
    # their ferrules. Constant pitch would collapse turns at the ends.
    extra = COIL_TURNS*14+1-len(sp.points)
    if extra>0:
        sp.points.add(extra)
    for i,pt in enumerate(sp.points):
        t = i/(len(sp.points)-1)
        roll = min(1,t*13,(1-t)*14)
        r = .0116*roll*roll*(3-2*roll)
        # Reduce curvature as the wire leaves the last full turn and
        # enters the ferrule. Pitch is larger at the two ends.
        end = min(t,1-t)
        f = end*end/.176 if end<.088 else end-.044
        turn = f/.912 if t<.5 else 1-f/.912
        ph = tau*COIL_TURNS*turn+.39*sin(tau*turn)
        pos = a.lerp(b,t) + (u*cos(ph)+v*sin(ph))*r
        pos += V((0,.012,-.017))*sin(pi*t)
        pos.y += .008*sin(16*t)*max(0,1-t*6)**2
        pt.co=(*pos,1)
    cu.bevel_depth=.0037
    k.box('Feed terminal',b+.030*tail,(.056,.055,.042),k.dark,w.root,bevel=.005)
    for p,d in ((a,tail),(b,-tail)):
        k.rod('Lead strain relief',p-.006*d,p+.016*d,.0082,k.rubber,w.root,n=16)
        k.rod('Lead clamp',p+.001*d,p+.006*d,.0096,k.oxide,w.root,n=16)


def grip_finish(k, attr):
    """Rolled sleeve. The mould line, two compressed tracks from the camera
    clamp and a broader polished section catch the return from below."""
    mat = k.mat('Grip sleeve', '7C7E7C', .31, .42)
    nt = mat.node_tree
    node = nt.nodes.new
    link = nt.links.new
    p = nt.nodes.get('Principled BSDF')
    p.inputs['IOR'].default_value = 1.51
    p.inputs['Coat Weight'].default_value = .28
    p.inputs['Coat Roughness'].default_value = .24
    tex = node('ShaderNodeTexCoord')
    tex.location=(-1300,90)
    stretch = node('ShaderNodeVectorMath')
    stretch.location=(-1100,190)
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(1.,1.,.245)
    link(tex.outputs['Object'],stretch.inputs[0])
    a = node('ShaderNodeAttribute')
    a.attribute_name = attr.name
    a.location=(-1140,510)

    def grain(name, coord, size, top):
        t = node('ShaderNodeTexNoise')
        t.location=(-850,top)
        t.label=name
        t.inputs['Scale'].default_value=size
        t.inputs['Detail'].default_value=2.65
        t.inputs['Roughness'].default_value=.52
        t.inputs['Distortion'].default_value=.135
        link(coord, t.inputs[0])
        return t.outputs[0]

    streak = grain('Rolling',stretch.outputs[0], 425.,80)
    pores = grain('Cell',tex.outputs['Object'],1380.,-250)
    def relief(src, dist, y, normal=None):
        b = node('ShaderNodeBump')
        b.location=(-540 if normal is None else -270,y)
        b.inputs['Distance'].default_value=dist
        b.inputs['Strength'].default_value=.38
        link(src,b.inputs['Height'])
        if normal is not None:
            link(normal, b.inputs['Normal'])
        return b.outputs[0]
    broad = relief(streak, .000167,-40)
    link(relief(pores, .000061,-210,broad),p.inputs['Normal'])
    link(broad,p.inputs['Coat Normal'])
    def linear(src, scale, offset, where):
        m = node('ShaderNodeMath')
        m.location = where
        m.operation='MULTIPLY_ADD'
        link(src,m.inputs[0])
        m.inputs[1].default_value=scale
        if isinstance(offset,float):
            m.inputs[2].default_value=offset
        else:
            link(offset,m.inputs[2])
        return m.outputs[0]
    flat = linear(streak,.207,.364,(-632,235))
    rough = linear(a.outputs['Fac'],-.147,flat,(-410,165))
    floor = node('ShaderNodeMath')
    floor.location=(-206,112)
    floor.operation='MAXIMUM'
    link(rough, floor.inputs[0])
    floor.inputs[1].default_value=.32
    link(floor.outputs[0],p.inputs['Roughness'])
    grain_tone = linear(streak,.94,-.456,(-680,490))
    tone = linear(a.outputs['Fac'],1.15,grain_tone,(-498,545))
    mix = node('ShaderNodeMixRGB')
    mix.location=(-266,400)
    mix.inputs[1].default_value=S._rgba('7D817F')
    mix.inputs[2].default_value=S._rgba('DADAD3')
    link(tone,mix.inputs[0])
    link(mix.outputs[0],p.inputs['Base Color'])
    return mat


def grip(k,w):
    """Keep the actual target object, transform and 30 mm envelope.
    Local Z is along LM_BAR. A shallow compression interrupts the
    grazing reflection. One rub crosses the outer part of the sleeve.
    """
    ob = w.ob('Grip')
    a,b = map(V,B.LM_BAR)
    length = (b-a).length
    verts, faces, wear = [],[],[]
    n = GRIP_ARC
    # Tangent die lips at either ferrule, denser sampling in the hand span.
    half = length*(GRIP_LAST-GRIP_FIRST)*.5
    cap = [(half-.0028,.015),(half-.00135,.0149),(half-.00051,.01462),
           (half-.00017,.01419),(half,.01357),(half,.01192)]
    rings = [(-z,r) for z,r in reversed(cap)]
    stations = set()
    for i in range(1,GRIP_ROWS):
        f = 2*i/GRIP_ROWS-1
        z = (.53*f+.47*f**3)*(half-.0028)
        if min(abs(z-(c-.51)*length) for c,_ in POLISH[:2])>.00334:
            stations.add(z)
    for c,width in POLISH[:2]:
        stations.update((c-.51)*length+.00034*i for i in range(-9,10))
    # A little extra definition only at the worn edge of the broad band.
    glaze=(POLISH[-1][0]-.51)*length
    stations={z for z in stations if abs(z-glaze)>.0075}
    stations.update(glaze+.00049*i for i in range(-14,15))
    rings.extend((z,.015) for z in sorted(stations))
    rings.extend(cap)
    # More radial sections on the cabin-facing half and at the tangent
    # of the sleeve, smoothly coarser around the hidden side.
    arc = [tau*i/n for i in range(n)]
    arc = [a - .52*sin(a-3.80) for a in arc]
    for i,(z,r0) in enumerate(rings):
        t = .5*(GRIP_FIRST+GRIP_LAST)+z/length
        for j in range(n):
            ph = arc[j]
            dp = ph-3.80
            drift = .0011*sin(3*ph+z*126)+.00034*cos(7*ph-.78)
            roll = sum(exp(-(((t-c)*length+drift)/width)**2) for c,width in POLISH)
            rub = exp(-((t-RUB+.016*sin(2*dp)+.002*sin(9*dp))/.018)**2)*max(0,cos(dp+.29))**10
            press = min(1, 1.08*roll*(.54+.46*cos(dp))+.94*rub)
            # Soft traces of the shoe that was on the bar at inspection.
            # Pressure from the two lips interrupted the parting flash.
            bite = .00067*sin(ph*2+2*t)+.00012*cos(9*ph+4*t)
            line = min(abs((t-c)*length+bite) for c,_ in POLISH[:2])
            weight = max(0,cos(dp-.057))**3
            lips = exp(-(line/.000817)**2)*weight
            edge = exp(-((line-.00126)/.00056)**2)*weight
            r = r0 - .000098*press + .000035*sin(ph*5+z*91)
            # The glove drags across the mould seam onto the last band.
            # Form the end of the rub as a shallow arc with a smoothed lip.
            dragged = (t-.590)*length+.0067*sin(2.4*dp+.57)+.00055*sin(ph*7)
            heel = exp(-(dragged/.00215)**2)*max(0.,cos(dp+.12))**7
            r += .000081*edge - .000166*lips - .000128*heel
            r += .000021*sin(174*z-2*ph)+.000013*sin(712*z+6*ph)
            # Only a short arc carries the pressure of the outside of
            # the hand. Unequal wear on the two margins of the band.
            pull=z-glaze+.0029*sin(1.7*dp+.52)+.00033*cos(8.2*dp)
            cut=exp(-((pull-.00267)/.00086)**2)
            trailing=exp(-((pull-.00425)/.00064)**2)
            arc_weight=exp(-((dp-.21)/.546)**4)
            r -= arc_weight*(.000176*cut-.000082*trailing)
            # Two local creases at the end of the glove drag.
            surface=dp+.05+36.*(t-.555)**2+1.62*(t-.555)
            fold=exp(-(surface/.064)**2)*exp(-((t-.555)/.018)**4)
            fold+=.52*exp(-((surface-.102)/.043)**2)*exp(-((t-.561)/.013)**4)
            r-=.000115*fold
            # A very shallow parting line runs along the underside.
            split = .017*sin(z*48)+.004*sin(z*267+1.3)+.003*cos(543*z)
            ridge = exp(-((dp+split)/.040)**2)*(1-.84*lips)
            r += .000211*ridge*(1.-.69*press+.138*sin(381*z+sin(212*z)))
            wear_here = press*(.87+.09*sin(465*z+3*ph)+.04*sin(1239*z-6*ph))
            wear_here += .64*ridge-.50*lips+.25*edge+.56*heel-.475*fold
            wear_here += arc_weight*(-.57*cut+.36*trailing)
            r += .000013*sin(1437*z+ph*18+.62*sin(ph*19+39*z))
            verts.append((r*cos(ph),r*sin(ph),z))
            wear.append(min(1.,wear_here))
            if i:
                u = (i-1)*n+j
                v = (i-1)*n+(j+1)%n
                faces.append((u,v,v+n,u+n))
    end = len(verts)
    faces.extend([tuple(reversed(range(n))),tuple(range(end-n,end))])
    ob.data = k._geo('Grip sleeve',verts,faces,None,True)
    attr = ob.data.attributes.new('PORT_Pressure','FLOAT','POINT')
    attr.data.foreach_set('value',wear)
    ob.data.materials.append(grip_finish(k,attr))


def build():
    k = Kit()
    materials(k)
    edge_materials(k)
    reading_light(k)
    for right in (True,False):
        w = Window(right)
        seal(k,w)
        heads(k,w)
        panes(k,w)
        if right:
            fence(k,w)
            end_fittings(k,w)
            camera_bracket(k,w)
            grip(k,w)
