"""ASCENT | LM-5 above the stage joint. All dimensions are LM metres.

The shared subtree supplies the assembly and all hard points. The thin outer
metal follows it in separate sheets. Small parts are batched by assembly,
which keeps them editable independently of the thermal skins and the rig.
"""
import bpy
import base
import shared
from collections import defaultdict
from math import sin, cos, exp, pi, tau
from mathutils import Vector
from random import Random

SEED = 19690720
PREFIX = 'ASCENT_LM.'
TRIM = base.CORRECTIONS[:2]
MAST_STEPS = 19
PULSES = (.045,-.031)
NEAR_SOCKET = Vector((-.68,.93,5.936))
NEAR_TIP = Vector((-1.685,1.241,6.595))
N_SECTORS = 8
SHOULDER_SKINS = (7,0,1,4,5)
N_RIBS = 8
JET_N = 36
N_LOUVERS = 27
N_QUADS = len(base.RCS)
HOOD_SPLITS = 12
AFT_PITCH = .525
AFT_BOW = (.023, .017, .001, .027)
AFT_PLEATS = 21
AFT_TOP = ((-1.05,5.15),(-.39,5.59),(.25,5.59),(.76,5.42),(1.05,5.11))
TAB_ROWS = ((.066, .33, .69, .936), (.08, .421, .86),
            (.06, .53, .923), (.08, .32, .672, .91))
SKEW = (1, 3, 6, 9, 12, 15, 17)

X,Y,Z = Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))


class Stage:
    def __init__(self):
        self.k = shared._Kit('ASCENT_Skin')
        self.rng = Random(SEED)
        self.root = base.seed('ASCENT')
        self.body = next(o for o in self.root.children if o.name == PREFIX+'Ascent')
        self.seed = defaultdict(list)
        for o in self.body.children_recursive:
            self.seed[o.name[len(PREFIX):].split('.')[0]].append(o)
        self.retired = set()
        self.nclips = 0
        self.finish_materials()

    def replace(self,*names):
        for name in names:
            self.retired.update(self.seed[name])

    def discard_replaced(self):
        data = {o.data for o in self.retired if o.data is not None}
        bpy.data.batch_remove(ids=tuple(self.retired))
        bpy.data.batch_remove(ids=tuple(d for d in data if not d.users))

    def finish_materials(self):
        k = self.k
        get = lambda name: bpy.data.materials[PREFIX+name]
        self.silver, self.rim = get('Skin 2024'),get('Machined lip')
        self.black, self.nickel = get('Pyromark'),get('Nickel blanket')
        self.tape,self.dark = get('Tape'),get('Jet alloy')
        self.green = [get('Shield 5056')]
        for label,c,m,r in [('Straw','D6D3B2',.34,.442),('Sage','B8C0B0',.47,.394),
                            ('Buff','D9CFB6',.29,.507),('Pale','D3D6CF',.49,.36)]:
            self.green.append(k.mat('5056 '+label,c,m,r,noise=7.6,bump=.00034))
        for m in self.green:
            for node in m.node_tree.nodes:
                if node.type=='BUMP':
                    node.inputs['Strength'].default_value *= .42
        self.tab = k.mat('Punched aluminium','CAD1CC',.54,.345,noise=17,bump=.00019)
        # On the outboard shoulder the bright face is still silver metal.
        # Roll the reflection up into a narrow line at its free edge.
        self.bare = k.mat('Uncoated 2024',shared.DURAL,.955,.204,noise=35,bump=.00015)
        mill_finish(self.bare,.65,.95)
        rough = next(n for n in self.bare.node_tree.nodes if n.type=='MAP_RANGE')
        rough.inputs[3].default_value = .12
        rough.inputs[4].default_value = .288
        self.mast = k.mat('Oxidized spar','73737A',.46,.305,noise=20)
        self.aerial = k.mat('Tinned aerial wire','C2C1B6',.61,.28)
        self.insulator = k.mat('Ceramic cap',shared.PORCELAIN,.11,.297)
        self.seal = k.mat('Lap recess','202126',.21,.58)
        self.smoke = k.mat('Flat black shield','323234',.16,.53,noise=9,bump=.00054)
        self.sleeve = k.mat('Warm Inconel','A39682',.68,.323,noise=21,bump=.00056)
        self.lip = k.mat('Turned cobalt','ADA9A1',.81,.229,noise=32,bump=.00006)
        self.blade = k.mat('Bay vanes','7D7C79',.59,.466,noise=23)
        self.socket = k.mat('Black throat','211D1E',.25,.58)
        self.oxide = k.mat('Dark extension','6C635D',.73,.348,noise=25)
        self.hot = k.mat('Cobalt oxide','857775',.81,.275,noise=18)
        self.tempered = k.mat('Heat tint','918C8F',.73,.295,noise=26)
        self.milled = k.mat('Clean jet edge','D1CCC1',.61,.335,noise=28)
        self.bore = k.mat('Bell lining','D5D0C9',.86,.145,noise=37,bump=.00006)
        self.cobalt = k.mat('Cobalt extension','B6B5B6',.8,.306,noise=29,bump=.00009)
        self.flare = k.mat('Swaged edge','DCD8CE',.83,.193,noise=27)
        self.blued = k.mat('Tempered wall','777383',.73,.32,noise=23)
        self.line = k.mat('Bonded tape','9F6229',.74,.283,noise=14,bump=.00044)
        for i,m in enumerate(self.green):
            mill_finish(m,.56,1.41+i*.107)
        mill_finish(self.silver,.72,.95)
        mill_finish(self.smoke,.64,.84)
        # Keep the photographed crinkles well below the formed ridges. At
        # this range full depth scatters away the long nickel reflections.
        for node in self.nickel.node_tree.nodes:
            if node.type=='BUMP':
                distance = node.inputs['Distance'].default_value
                node.inputs['Strength'].default_value *= .092 if distance>.01 else .16
        # Window glass belongs to WINDOW. The forward acquisition light is off.
        p = get('Tracking light').node_tree.nodes['Principled BSDF']
        p.inputs['Emission Strength'].default_value = 0.


class Group:
    """Local mesh accumulator. For thin open edges use turned strips and hems."""
    def __init__(self,s):
        self.s = s
        self.v,self.f,self.mi,self.sm,self.mats = [],[],[],[],[]

    def push(self,points):
        a = len(self.v)
        self.v.extend(points)
        return a

    def face(self,mat,f,smooth=False):
        if mat not in self.mats:
            self.mats.append(mat)
        self.mi.append(self.mats.index(mat))
        self.sm.append(smooth)
        self.f.append(f)

    def plate(self,mat,vs):
        a = self.push(vs)
        self.face(mat,tuple(range(a,len(self.v))))

    def skin(self,mat,rows,smooth=True,cyclic=False,flip=False):
        n = len(rows[0])
        a = self.push(p for row in rows for p in row)
        for j in range(len(rows)-1):
            for i in range(n if cyclic else n-1):
                u,v = a+i, a+(i+1)%n
                f = (u,v,v+n,u+n)
                self.face(mat,f[::-1] if flip else f,smooth)
            a += n

    def rod(self,mat,a,b,r,n=10,r2=None,caps=True):
        a,b = Vector(a),Vector(b)
        z = (b-a).normalized()
        u = z.orthogonal().normalized()
        v = z.cross(u)
        ring = [u*cos(tau*i/n)+v*sin(tau*i/n) for i in range(n)]
        k = len(self.v)
        if r2 is None: r2 = r
        self.skin(mat,[[a+r*x for x in ring],[b+r2*x for x in ring]],n>7,True)
        if caps:
            self.face(mat,tuple(reversed(range(k,k+n))))
            self.face(mat,tuple(range(k+n,k+n+n)))

    def tube(self,mat,points,r,n=7):
        pts = list(map(Vector,points))
        prev = (pts[1]-pts[0]).orthogonal().normalized()
        rows = []
        for i,p in enumerate(pts):
            axis = (pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)]).normalized()
            v = axis.cross(prev).normalized()
            prev = v.cross(axis)
            rows.append([p+r*(prev*cos(tau*j/n)+v*sin(tau*j/n)) for j in range(n)])
        self.skin(mat,rows,True,True)

    def flush(self,label,parent=None):
        if not self.f: return
        ob = self.s.k.mesh(label,self.v,self.f,None,parent or self.s.body)
        for m in self.mats: ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',self.mi)
        ob.data.polygons.foreach_set('use_smooth',self.sm)
        ob.data.update()
        return ob


def point(a,b,c,d,u,v):
    return a.lerp(b,u).lerp(d.lerp(c,u),v)


def clip(g,p,n,t,width=.043,reach=.038,skew=0.,metal=None):
    """Trapezoid ear turned onto a panel, complete with a recessed fastener."""
    s = g.s
    b = n.cross(t).normalized()
    t = b.cross(n)
    t,b = t*cos(skew)+b*sin(skew), b*cos(skew)-t*sin(skew)
    outline = [(-.38,-.49),(.46,-.49),(1.,-.24),(1.,.24),(.46,.49),(-.38,.49)]
    pts = [p+t*(j*reach)+b*(i*width) for j,i in outline]
    # The punched return flashes briefly in the nearly tangent sunlight.
    inner = [v.lerp(p,.19)+n*.0051 for v in pts]
    g.skin(metal or s.tab, [[v+n*h for v in pts] for h in (-.004,.0015)]+[inner],False,True)
    g.plate(metal or s.tab,inner)
    c = p+t*(reach*.42)+n*.0051
    g.rod(s.dark,c,c+n*.0011,width*.245,8)
    g.rod(s.milled,c+n*.0009,c+n*.0055,width*.174,6,r2=width*.111)


def joint_skins(g, surface, n, flip, size, steps, mat, split):
    """Two leaves meet over a narrow shadowed channel. Form the free edge
    over the clipped one. All coordinates are points on the shaped sheet,
    so the ear and its shadow follow the line of the rise between fixings.
    """
    s = g.s
    axis,k0,k1,other,_,pins = split
    width = size[axis]
    across,length = steps[axis],steps[1-axis]
    def sample(t,q):
        return surface(t,q) if axis else surface(q,t)
    def along(t):
        return k0+(k1-k0)*t
    def edge(t):
        u = along(t)
        gap = .005+.004*sin(pi*t)**2
        return u-gap*.5/width, u+gap*.5/width
    # The nominal pitch varies with the width of each leaf.
    for side,finish in enumerate((mat,other)):
        m = max(6,round(across*(k0 if not side else 1-k0)))
        rows = []
        for i in range(length+1):
            t = i/length
            a,b = edge(t)
            lo,hi = (b,1) if side else (0,a)
            rows.append([sample(t,lo+(hi-lo)*j/m) for j in range(m+1)])
        g.skin(finish,rows,flip=(flip != bool(axis)))
        hem = []
        for row in rows:
            p,q = (row[0],row[1]) if side else (row[-1],row[-2])
            inward = (q-p).normalized()
            if side:
                hem.append([p,p+.0013*inward-.0027*n,p+.002*inward-.009*n])
            else:
                hem.append([p+inward*w+n*d for w,d in ((.013,-.001),(.01,.002),
                            (.006,.004),(.002,.004),(0.,.002),(-.001,-.002),(.001,-.012))])
        g.skin(s.blade if side else s.milled,hem,False)
    bed = []
    for i in range(length+1):
        t = i/length
        a,b = edge(t)
        bed.append([sample(t,a-.008/width)-n*.008,
                    sample(t,b+.008/width)-n*.01])
    g.skin(s.seal,bed)
    rng = Random(SEED+int(1000*k0))
    for i,t in enumerate(pins):
        a,b = edge(t)
        p,q = sample(t,a),sample(t,b+.016/width)
        e = (q-p).normalized()
        h = (sample(t+.01,a)-sample(t-.01,a)).normalized()
        up = h.cross(e).normalized()
        if up.dot(n)<0: up.negate()
        # One wide fixing near a corner. Set each a little out of square.
        w = rng.uniform(.038,.049) if i else .061
        clip(g,p+.0025*up,up,e,w,rng.uniform(.043,.053),rng.uniform(-.16,.16),
             s.tab if i!=1 else s.sleeve)
    # Subtle heads on the backed edge, bare against the anodizing.
    for a,b in zip(pins,pins[1:]):
        count = max(1,round((b-a)*size[1-axis]/.071))
        for j in range(1,count):
            t = a+(b-a)*j/count
            q = sample(t,along(t)-.021/width)
            g.rod(s.blade,q-.003*n,q+.0015*n,.010,8)
            g.rod(s.tab,q+.001*n,q+.005*n,.008,8,.0055)


def draw_sheet(u,v,split,w,h):
    """The sheet draws down to a row of stamped holes. The unsupported
    material between the holes balloons a few millimetres. Each section
    has a different diagonal set left by fitting the shield around the tank.
    """
    axis,k0,k1,_,draw,pins = split
    x,t = (v,u) if axis else (u,v)
    gap = k0+(k1-k0)*t
    offset = (x-gap)*(h if axis else w)
    a = (x-gap)/(1-gap) if x>gap else x/gap
    arch = sin(pi*a)*sin(pi*t)
    lift = arch*(draw+.0021*sin(6*t+4*a+31*k1))
    # Fade the broad set into the raised fold beside the cut.
    dist = min(abs(t-i) for i in pins)*(w if axis else h)
    if x<=gap:
        lift += (.003+.009*min(1,dist/.098)**1.7)*exp(offset/.048)
    else:
        lift -= .0014*exp(-offset/.024)
    buckle = exp(-((offset-.016)/.046)**2-(dist/.053)**2)
    lift -= .005*buckle
    return lift


def shield(s,g,corners,normal,mat,bow=.01,crease=0.,edge=0.,nu=12,nv=12,tabs=(),lap=False,
           pressed=False,split=None,drawdowns=()):
    """Pressed foil, a shallow oil-can bow between detents, one free margin.
    u=0 is the lap edge with the retaining ears. v=1 is allowed to lift.
    """
    a,b,c,d = map(Vector,corners)
    t = (b-a).normalized()
    n = (b-a).cross(d-a).normalized()
    flip = n.dot(normal)<0
    if flip: n.negate()
    rng = s.rng
    phase = rng.uniform(0,tau)
    w = (b-a).length
    h = (d-a).length
    def surface(u,v):
        p = point(a,b,c,d,u,v)
        # Low frequency bow broken up by one diagonal stress riser.
        lift = bow*sin(pi*u)*sin(pi*v)*(.94+.19*sin(5*v-3*u+phase))
        lift += edge*sin(pi*u)**2*v**5
        if pressed:
            # A shallow diagonal fold in the unsupported span. Let it run
            # out before the end of the sheet, with flatter metal either side.
            ridge = .905-.73*u
            lift += crease*max(0,1-abs(v-ridge)*4.1)*max(0,sin(pi*u))**.5
            lift -= .0024*max(0,1-abs(v-.095-u*.26)*7)*max(0,1-2*u)
        else:
            lift += .00145*sin(pi*u)*sin(v*13+phase+5*u)
        if crease and not pressed:
            z = (u-.082-.32*v-.024*sin(v*7+phase))
            lift += crease*exp(-abs(z)*14)*sin(pi*u)*sin(pi*v)
        for j in tabs:
            lift -= .0032*exp(-((u*w-.019)**2+((j-v)*h)**2)/.0013)
        for x,y,depth,r in drawdowns:
            dx,dy = (x-u)*w/r,(y-v)*h/r
            lift -= depth*exp(-dx*dx-dy*dy)
            lift += .23*depth*exp(-abs(.6*dx-dy)*4.-.17*(dx*dx+dy*dy))
        if split:
            lift += draw_sheet(u,v,split,w,h)
        return p+n*lift
    rows = [[surface(i/nu,j/nv) for i in range(nu+1)] for j in range(nv+1)]
    if split:
        joint_skins(g,surface,n,flip,(w,h),(nu,nv),mat,split)
    else:
        g.skin(mat,rows,flip=flip)
    # Folded-back ends leave a readable foil edge and thin shadow gap.
    for row in (rows[-1],rows[0],[r[0] for r in rows],[r[-1] for r in rows]):
        g.skin(s.silver,[row,[p-n*.003 for p in row]],False)
    if lap:
        g.skin(s.milled if a.x<-1.19 else s.silver,
               [[surface(x/w,j/nv)+n*r for x,r in
                 ((-.006,-.006),(-.004,.002),(.001,.005),(.009,.004),(.016,-.001))]
                for j in range(nv+1)],False)
    for j in tabs:
        phi = rng.choice((-.16,.137,-.104)) if s.nclips in SKEW else rng.uniform(-.029,.033)
        clip(g,surface(.006/w,j),n,t,rng.uniform(.033,.049),rng.uniform(.027,.046),phi)
        s.nclips += 1
    return surface


def equipment_bay(s):
    """Four pale covers, the two polygonal top skirts and ribbed lower deck.
    Keep the cable, tan service pad and recessed plug of the shared model.
    """
    s.replace('Aft panel','Bay seam','Aft cap','Fasteners','Cap studs','Louvers','Bay edge')
    g = Group(s)
    for i,bow in enumerate(AFT_BOW):
        x = -1.05 + AFT_PITCH*i
        y = (2.034,2.035,2.034,2.035)[i]
        a = Vector((x+.002,y,3.975))
        b = Vector((x+AFT_PITCH-.002,y+.001,3.975))
        d = Vector((a.x,y+.012,5.094))
        c = Vector((b.x,y+.013,5.094))
        face = shield(s,g,(a,b,c,d),Y,s.green[(3,1,0,2)[i]],bow,
                      .004 if i==0 else 0., (.002,.001,.003,.005)[i],
                      14,21,tabs=TAB_ROWS[i],lap=True)
        for u in (.1,.93):
            clip(g,face(u,.003),Y,Z,.032,.03)
        # Creases in the aft box are seen almost edge-on.
        # Hem the lip back over the edge of the louver cassette.
        fold = []
        for j in range(21):
            u = j/20
            pt = a.lerp(b,u)
            h = .003+(.005+.003*sin(13*u+i))*sin(pi*u)**2
            fold.append([pt+Y*rise+Z*dx for rise,dx in
                        ((-.026,0),(-.016,-.007),(.003,-.004),(h,.007),(.001,.018),(-.004,.02))])
        g.skin(s.blade if i==1 else s.silver,fold)
        if i<3:
            for u in ((.23,.82) if i==0 else (.06,.72)):
                clip(g,face(u,.009)+.003*Y,Y,Z,.052,.043,.125*sin(i+u*7),s.milled)
            bead = [face(.018,v/27) for v in range(28)]
            g.skin(s.blade,[[v+X*t+Y*k for t,k in
                  ((-.006,-.004),(-.005,.006),(.002,.011),(.009,.005),(.011,-.006))]
                  for v in bead])
    # Split on the jog of the aft box. The lap lifts at the lower edge.
    for panel,outline in enumerate(((*AFT_TOP[:2],(.19,5.59)),
                                   ((.192,5.59),*AFT_TOP[2:]))):
        top = [Vector((x,2.046,z)) for x,z in outline]
        cols = []
        for a,b in zip(top,top[1:]):
            count = max(3,int((b.x-a.x)*30))
            cols.extend(a.lerp(b,j/count) for j in range(count))
        cols.append(top[-1])
        low = []
        for p in cols:
            bay = (p.x+1.05)/AFT_PITCH
            opening = (.007 if not panel else .009)*sin(pi*bay)**2
            low.append(Vector((p.x,2.0505+opening,
                               5.085+.004*sin(6*bay+panel))))
        rows = []
        for i in range(11):
            v = i/10
            rows.append([p.lerp(q,v)+Y*(.003*sin(pi*v)*cos(12*q.x)) for p,q in zip(low,cols)])
        g.skin(s.green[2 if not panel else 3],rows,flip=True)
        g.skin(s.dark,[low,[p-Y*.004 for p in low]],False)
        g.skin(s.blade,[cols,[p-Y*.042 for p in cols]],False)
        # Width of a finger over each second folded T-junction.
        tip = min(low,key=lambda q:abs(q.x+(.525 if not panel else -.525)))
        clip(g,tip,Y,-Z,.064,.046,-.016,s.tab)
        for a,b in zip(top,top[1:]):
            v = (b-a).normalized()
            down = Y.cross(v)
            # Turn the edge over the top of the box. Follow both kinks on
            # the tapered end to keep the seam on the surface.
            g.skin(s.tab,[[q+u*down+w*Y for q in (a,b)] for u,w in
                          ((.014,.002),(.001,.003),(-.004,.001),
                           (-.005,-.012),(-.003,-.053),(.003,-.055))])
            for i in range(round((b-a).length/.225)):
                clip(g, a.lerp(b,(i+.5)/round((b-a).length/.225)),Y,down,.044,.036)
        for j in (0,len(cols)-1):
            edge = [r[j] for r in rows]
            g.skin(s.silver,[edge,[p-Y*.026 for p in edge]],False)
    # Three rails dress the high corner breaks above the louvered back.
    for x,z in AFT_TOP[1:-1]:
        start = Vector((x,1.047,z))
        end = Vector((x,2.038,z))
        g.rod(s.silver,start,end,.009,12)
        for y in (.066,.591,.917):
            p = start.lerp(end,y)
            g.rod(s.tab,p,p+.026*Y,.012,8)
    g.flush('Aft shields and retainer lips')
    # Actual folded blades with an exposed edge and a centre strap.
    g = Group(s)
    for j in range(N_LOUVERS):
        y = 1.034 + .036*j
        for a,b in ((-1.05,-.016),(.016,1.05)):
            for z,z1,v,v1,m in ((3.972,3.948,y,y+.012,s.blade),
                                (3.948,3.95,y+.012,y+.016,s.silver)):
                g.plate(m,[(a,v,z),(a,v1,z1),(b,v1,z1),(b,v,z)])
    for x in (-1.04,0,1.04):
        g.skin(s.blade,[[(x+dx,y,z) for dx,z in
                         ((-.022,3.97),(-.017,3.944),(.017,3.944),(.022,3.97))]
                        for y in (1.02,2.042)],False)
        for j in range(4):
            p = Vector((x,1.07+j*.311,3.944))
            g.rod(s.dark,p,p-.004*Z,.008,6)
    g.flush('Folded louver blades')


def aft_fittings(s):
    """Soft service fairing at one outer edge, retained cord at the other.
    The fittings are kept on the two shared centres.
    """
    g = Group(s)
    old = s.seed['Aft pad'][0]
    ctr = old.location.copy()
    s.replace('Harness','Aft pad')
    tan = s.k.mat('Tan pad','C79E69',.14,.405,noise=15,bump=.00023)
    gasket = s.k.mat('Pad rim','BEB493',.24,.49)
    # Offset blister in the aft flight photograph, slightly rotated in plane.
    tangent = (Z-.087*X).normalized()
    cross = Y.cross(tangent)
    def oval(w,t):
        return [ctr+(w*cos(j*tau/32)+.041*(1 if cos(j*tau/32)>=0 else -1))*tangent
                +w*sin(j*tau/32)*cross+t*Y for j in range(32)]
    g.skin(gasket,[oval(.053,-.024),oval(.055,.001),oval(.052,.005),oval(.032,.005)],cyclic=True)
    g.skin(tan,[oval(.039,.005),oval(.037,.014),oval(.029,.025),
                oval(.02,.029),oval(.004,.03)],cyclic=True)
    g.plate(tan,oval(.004,.03))
    for sign in (-1,1):
        for t in (-.048,0,.048):
            p = ctr+tangent*t+.047*sign*cross+.005*Y
            g.rod(s.tab,p,p+.003*Y,.006,6)
    plug = s.seed['Aft connection'][0].location.copy()
    for depth,r,d,mat in ((-.017,.091,.009,s.tab),(-.01,.076,.009,s.dark),
                          (-.002,.066,.009,s.sleeve),(.034,.067,.008,s.rim),
                          (.042,.065,.014,s.dark),(.053,.048,.016,s.sleeve),
                          (.069,.041,.01,s.black),(.08,.04,.008,s.tab),
                          (.09,.035,.012,s.seal),(.101,.031,.009,s.sleeve)):
        g.rod(mat,plug+depth*Y,plug+(depth+d)*Y,r,28)
    for i in range(6):
        a = tau*i/6+.37
        p = plug+.079*(X*cos(a)+Z*sin(a))-.008*Y
        g.rod(s.tab,p,p+.008*Y,.008,6)
    # A wire bight turns back along the unpainted strip. Use one continuous
    # bent centreline and a crimp on the entry to the housing.
    bight = [(-.894,2.166,4.743),(-.873,2.188,4.735),(-.832,2.182,4.674),
             (-.85,2.17,4.607),(-.92,2.164,4.562),(-1.03,2.141,4.588),
             (-1.116,2.097,4.69),(-1.139,2.036,4.804),(-1.07,1.956,4.842)]
    line = spline(bight,5)
    g.tube(s.seal,line,.0115,10)
    for i in (3,7,27,34):
        a,b = line[i],line[i+1]
        k = (b-a).normalized()
        g.rod(s.sleeve if i in (7,27) else s.milled,a,a+.017*k,.0145,10)
    # Short aluminium ferrule as the harness turns back on itself.
    g.tube(s.silver,line[10:16],.0129,10)
    for i in range(3):
        a,b = line[-4-i],line[-5-i]
        g.rod(s.dark,a,b,.017,12)
    # The cable returns through a ferrule on a pad clamping the foil.
    p = line[-4]
    axis = (line[-5]-line[-3]).normalized()
    g.rod(s.sleeve,p+.053*X,p+.009*X,.046,14,.038)
    g.rod(s.seal,p-.021*axis,p+.005*axis,.031,14,.025)
    g.rod(s.tab,p+.004*axis,p+.012*axis,.024,12,.021)
    g.flush('Aft service covers and cable')


def spline(points,n):
    """Catmull-Rom interpolation through hardware attachment points."""
    points = list(map(Vector,points))
    q = [points[0],*points,points[-1]]
    out = []
    for a,b,c,d in zip(q,q[1:],q[2:],q[3:]):
        for i in range(n):
            t = i/n
            out.append(b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a))))
    return out+[q[-1]]


def temper(material,colors):
    """The local z coordinate of a Jet exit is distance down its wall.
    Heat tint runs across the turned lands in a shallow gradient. A different
    amount of run time leaves the oxide front at a different ring on each jet.
    """
    tree = material.node_tree
    p = tree.nodes['Principled BSDF']
    tex = next(n for n in tree.nodes if n.type=='TEX_COORD')
    noise = next(n for n in tree.nodes if n.type=='TEX_NOISE')
    link = tree.links.new
    def node(t, x, y):
        nd = tree.nodes.new('ShaderNode'+t)
        nd.location = (x,y)
        return nd
    co = node('SeparateXYZ',-855,590)
    info = node('ObjectInfo',-1090,451)
    run = node('Math',-653,584)
    local = node('Math',-450,454)
    for nd in (run,local):nd.operation='MULTIPLY_ADD'
    link(tex.outputs['Object'],co.inputs[0])
    link(info.outputs['Random'],run.inputs[0])
    run.inputs[1].default_value = .027
    link(co.outputs['Z'],run.inputs[2])
    link(noise.outputs['Fac'],local.inputs[0])
    local.inputs[1].default_value = .017
    link(run.outputs[0],local.inputs[2])
    ramp = node('ValToRGB',-246,526)
    link(local.outputs[0],ramp.inputs[0])
    grad = ramp.color_ramp
    grad.interpolation = 'EASE'
    grad.elements.remove(grad.elements[1])
    for j,(z,color) in enumerate(zip((.13,.15,.169,.187,.202,.212,.223,.238),colors)):
        e = grad.elements.new(z) if j else grad.elements[0]
        e.position = z
        e.color = shared._rgba(color)
    link(ramp.outputs['Color'],p.inputs['Base Color'])


def jet_extensions(s):
    """Dress each shared exit in its own Jet axes. The .305 m station and
    146 mm diameter remain fixed. Warm cobalt at the throat, eight reinforcing
    ribs, a rolled rim that picks up the Sun, and progressively darker bore.
    """
    temper(s.cobalt,('958783','7F7E90','ACA8A2','C1BDB1',
                     'AB907B','857990','828AA1','C2C0C3'))
    temper(s.tempered,('605551','897465','807381','716974',
                       '656882','4A4F5B','645458','8A898D'))
    profiles = {}
    for o in s.seed['Jet exit']:
        jet = o.parent
        vertical = round(jet.location.normalized().z)
        if vertical in profiles:
            old = o.data
            o.data = profiles[vertical]
            if not old.users: bpy.data.meshes.remove(old)
            continue
        down = vertical==-1
        metal = s.tempered if down else s.cobalt
        rib = s.hot if down else s.lip
        bore = s.socket if down else s.bore
        throat = s.oxide if down else s.hot
        end = base.JET_LIP-jet.location.length
        r = shared.LM_JET_D*.5
        profile = [(.046,.0,s.seal),(.046,.064,s.dark),(.027,.076,s.dark),(.028,.08,throat)]
        for j in range(N_RIBS):
            z = .088+j*.01715
            w = .032+j*.00529
            # A short blue-grey heat tint near the root. The turned outer
            # rim and the lands show bare alloy, including on the deck jets.
            shell = (throat if j<2 else s.blued if j<3 else metal)
            peak = rib if j<4 else (s.lip if down else s.milled)
            profile += [(w,z,shell),
                        (w+.0022,z+.0014,shell),(w+.0026,z+.0033,peak),
                        (w+.0012,z+.0049,shell)]
        # A turned land and a rolled-over mouth. Expose a little of the
        # bore to the lunar return. Keep oxide deep in the cone and on the
        # four extensions looking into the deflectors.
        profile += [(r-.0016,end-.0063,metal),(r-.0003,end-.0053,s.lip),
                    (r,end-.0039,s.milled),(r-.0005,end-.0028,s.flare),
                    (r-.0026,end-.0008,s.flare),(r-.0037,end,s.milled),
                    (r-.0044,end,s.milled),(r-.0051,end-.0011,s.flare),
                    (r-.0058,end-.0032,s.milled),(r-.0069,end-.011,s.hot if down else s.bore),
                    (r-.0106,end-.027,s.oxide if down else s.bore),
                    (r-.0162,end-.047,bore),(r-.023,end-.068,bore),
                    (.034,.111,s.oxide if down else s.hot),(.024,.076,s.socket)]
        g = Group(s)
        radial = [X*cos(tau*i/JET_N)+Y*sin(tau*i/JET_N) for i in range(JET_N)]
        for j,(w,z,m) in enumerate(profile):
            g.push(v*w+z*Z for v in radial)
            if j:
                for i in range(JET_N):
                    k = (j-1)*JET_N+i
                    l = (j-1)*JET_N+(i+1)%JET_N
                    g.face(m,(k,l,l+JET_N,k+JET_N),True)
        m = o.data
        m.clear_geometry()
        m.materials.clear()
        m.from_pydata(g.v,[],g.f)
        for mat in g.mats: m.materials.append(mat)
        m.polygons.foreach_set('material_index',g.mi)
        m.polygons.foreach_set('use_smooth',g.sm)
        m.update()
        # Mix the face and point slopes on each turned ring, maintaining the
        # smooth circumference on the external and internal walls.
        directions = []
        for j in range(1,len(profile)):
            a,b = profile[j-1],profile[j]
            dw,dz = b[0]-a[0],b[1]-a[1]
            directions.append(Vector((dz,-dw)).normalized())
        slopes = [directions[0]]+[(a+b).normalized() for a,b in
                zip(directions,directions[1:])]+[directions[-1]]
        normals = []
        for f in m.polygons:
            j = f.index//JET_N
            for i in f.vertices:
                dr,dz = directions[j].lerp(slopes[i//JET_N],.54).normalized()
                normals.append(radial[i%JET_N]*dr+Z*dz)
        m.normals_split_custom_set(normals)
        profiles[vertical] = m


def struts(s):
    """The endpoint of each lower tubular brace bears on the insulated boom,
    clear of the nozzle bore. Forks and ferrules carry the reaction to the bay.
    """
    s.replace('Low brace','Shield tie')
    g = Group(s)
    for j,(x,y,z) in enumerate(base.RCS):
        sx,sy = (1 if x>0 else -1),(1 if y>0 else -1)
        tip = Vector((x-.204*sx,y-.053*sy,z-.11))
        foot = Vector((sx*1.45,sy*1.459,base.LM_DECK_Z-.004))
        brace(g,foot,tip,.0165,scuff=j<2)
        if sx<0:
            # Two different saddles where the pole meets a thermal hood.
            axis = (tip-foot).normalized()
            p = tip-axis*(.053 if sy<0 else .061)
            cover_gland(g,p,-axis,.068,.059,.81*j,s.line if sy<0 else s.silver)
            q = p-.055*axis
            g.rod(s.blade,q-.066*axis,q+.006*axis,.026,12,.037)
            g.rod(s.tab,q-.062*axis,q-.052*axis,.028,12,.029)
    for sx in (-1,1):
        foot = Vector((sx*1.19,.2,base.LM_DECK_Z-.004))
        tip = Vector((sx*1.75,.015,4.285 if sx<0 else 3.89))
        brace(g,foot,tip,.021)
    g.flush('Shroud stay and quad outriggers')


def brace(g,foot,tip,r,scuff=False):
    s = g.s
    v = (tip-foot).normalized()
    g.rod(s.silver,foot,tip,r,14)
    for p,t in ((foot,v),(tip,-v)):
        g.rod(s.dark,p,p+t*.063,r*1.34,10)
        g.rod(s.sleeve,p+t*.05,p+t*.092,r*1.49,12,r2=r*1.27)
        g.rod(s.rim,p+t*.088,p+t*.099,r*1.315,12)
        if scuff:
            # A pair of bare arcs on the withdrawal edge of the retaining band.
            a = t.orthogonal().normalized()
            b = t.cross(a)
            for j in range(2):
                ang = s.rng.uniform(0,tau)
                strip = []
                for k in range(7):
                    u = ang+.31*k
                    e = a*cos(u)+b*sin(u)
                    strip.append([p+e*(r*1.49)+t*(.052+i*.006+.0015*sin(3*u)) for i in (0,1)])
                g.skin(s.tab,strip)


def apron(s):
    """A turned black Pyromark sheet over the crew-right shell at the deck."""
    s.retired.update(o for o in s.seed['Underbody skirt'] if o.data.vertices[0].co.x<0)
    g = Group(s)
    base_xz = Vector((-1.128,0,3.378))
    rise = Vector((-.144,0,.731))
    n = rise.cross(Y).normalized()
    for j,(y0,y1) in enumerate(((-1.20,-.328),(-.343,.515),(.504,1.058))):
        rows=[]
        for i in range(15):
            v = i/14
            row = []
            for k in range(21):
                u = k/20
                wave = .016*abs(sin(9*u+4*v+j))+.012*abs(sin(13*v-17*u+j))
                w = .012 + (.013 if j==1 else .002) + wave*sin(pi*u)
                w += (.023*sin(8*u-.3)+.016*sin(14*u+2))*v**6*sin(pi*u)
                row.append(base_xz+rise*v+Y*(y0+u*(y1-y0))+n*w)
            rows.append(row)
        g.skin(s.black,rows,flip=True)
        edge = rows[-1]
        g.skin(s.smoke,[edge,[p+n*.002-Z*.016 for p in edge]],False)
        g.skin(s.dark,[edge,[p-n*.072 for p in edge]],False)
        for i in (1,8,19):
            clip(g,rows[14][i],n,-rise.normalized(),.027,.055,.085,s.line)
        for i in (0,-1):
            edge = [r[i] for r in rows]
            g.skin(s.seal,[edge,[p-n*.036 for p in edge]],False)
        if j==0:
            # The corner of the apron folds back at the forward stay.
            free = [r[1] for r in rows]
            g.skin(s.sleeve,[[p+n*d+Y*y for d,y in ((-.003,-.018),(.009,-.009),
                   (.004,0.),(-.001,.004))] for p in free],False)
            for i in (3,8,12):
                clip(g,free[i]+.003*n,n,Y,.039,.061,.17*cos(i),s.line)
            tape_corner(g,rows[10][9],n,Y,.044)
    g.flush('Lapped Pyromark apron')


def tape_corner(g,p,n,t,width=.029):
    b = n.cross(t).normalized()
    rows = []
    for i in range(8):
        u = i/7
        row = []
        for j in range(5):
            v = j/4
            lift = .002 + .024*u**3*v**2
            row.append(p+t*((u-.71)*.098-.017*u**4*v)+b*((v-.5)*width-.011*u**3*v)+n*lift)
        rows.append(row)
    g.skin(g.s.tape,rows)
    g.skin(g.s.line,[rows[-1],[p-.001*n for p in rows[-1]]],False)


def mill_finish(material,variation,scale):
    """Light scuffs from forming, plus slow shifts in gloss. Use object metres,
    so dressing the membranes as groups doesn't re-scale the surface detail.
    """
    tree = material.node_tree
    link = tree.links.new
    p = tree.nodes['Principled BSDF']
    coords = next(n for n in tree.nodes if n.type=='TEX_COORD')
    noise = next(n for n in tree.nodes if n.type=='TEX_NOISE')
    tex = shared._detail_map(material,'ASCENT_Skin','acg_metal007','rough.jpg',
                             coords.outputs['Object'],scale,(-790,-600),True)
    # The photographed map has a dark field around .12. Keep the rubbed
    # highlights, without replacing the base anodizing colour with a photo.
    gain = tree.nodes.new('ShaderNodeMath')
    gain.operation = 'MULTIPLY_ADD'
    gain.location = (-510,-585)
    link(tex,gain.inputs[0])
    gain.inputs[1].default_value = -variation
    gain.inputs[2].default_value = variation*.12
    rough = tree.nodes.new('ShaderNodeMath')
    rough.operation = 'ADD'
    rough.location = (-190,195)
    link(p.inputs['Roughness'].links[0].from_socket,rough.inputs[0])
    link(gain.outputs[0],rough.inputs[1])
    link(rough.outputs[0],p.inputs['Roughness'])
    # Mix scuffs with the slight variation in the rolled surface.
    amount = tree.nodes.new('ShaderNodeMath')
    amount.operation = 'MULTIPLY_ADD'
    amount.location = (-343,452)
    link(noise.outputs['Fac'],amount.inputs[0])
    amount.inputs[1].default_value = .59
    link(tex,amount.inputs[2])
    color = tree.nodes.new('ShaderNodeMixRGB')
    color.location = (-128,417)
    low,high = .918,1.116
    for i,k in ((1,low),(2,high)):
        color.inputs[i].default_value = (*[min(.87,c*k) for c in material.diffuse_color[:3]],1)
    link(amount.outputs[0],color.inputs[0])
    link(color.outputs[0],p.inputs['Base Color'])


def body_sheets(s):
    """Fair the right pressure wall into the two sides of the tank. Replace
    visible bare sections of the core with bent and fastened shield panels.
    """
    g = Group(s)
    def p(y,z,r=.018): return Vector((-1.25+(z-4)*.016-r,y,z))
    for j,(y0,y1,cut) in enumerate(((-1.208,-.43,4.505),(.464,1.061,4.348))):
        a,b = p(y0,4.088),p(y1,4.088)
        c,d = p(y1,cut+(.093 if j else .242)),p(y0,cut)
        e,f = p(y1,5.514),p(y0,5.514)
        side = -X
        lower = shield(s,g,(a,b,c,d),side,s.smoke if j else s.black,
                       .009,.009, .018,18,11,(.154,.71),True)
        joint = ((1,.544,.52,s.green[0],.007,(.063,.348,.87)) if j else
                 (1,.432,.493,s.green[2],-.009,(.054,.279,.66,.929)))
        stud = (.71,.68,.008,.072) if j else (.223,.37,.009,.062)
        up = shield(s,g,(d-.014*X,c-.008*X,e,f),side,s.green[2 if j else 1],
                    .009,-.008,.006,26,34,(.078,.48,.943),True,pressed=True,split=joint,
                    drawdowns=(stud,))
        if j:
            bindings(g,up,((.852,.276,.107,-.02,.034,.08,s.silver),
                           (.74,.895,.081,.05,.03,-.18,s.line)),pressure=True)
        else:
            bindings(g,up,((.05,.061,.142,-.017,.023,-.1,s.line),
                           (.326,.862,-.04,.116,.038,.21,s.silver),
                           (.058,.908,.03,-.105,.036,-.07,s.tape)))
            tape_corner(g,up(.113,.537),side,Y-.18*Z,.037)
            # An exposed turned edge beside the shadowed front return.
            run = [up(.009,i/32) for i in range(33)]
            g.skin(s.milled,[[q+X*x+Y*y for x,y in
                    ((.001,.024),(-.006,.017),(-.007,.008),(-.004,-.004),(.014,-.007))]
                    for q in run])
            for i in (3,12,27,31):
                clip(g,run[i]-.004*X,side,Y,.041,.049,.094*sin(i),s.tab)
        for i in (.075,.713,.91):
            clip(g,up(i,.004),side,Z,.031,.036)
        edge = [up(k/17,0) for k in range(18)]
        g.skin(s.silver,[edge,[v+.018*X+.003*Z for v in edge]],False)
        # Turn over the folded margin at the junction of the front wall.
        v = 1 if j else 0
        edge = [lower(v,i/11) for i in range(12)] + [up(v,i/20) for i in range(21)]
        g.skin(s.tab,[edge,[q+.031*X for q in edge]],False)
        edge = [up(k/17,1) for k in range(18)]
        g.skin(s.silver,[edge,[p+X*.038+Z*.024 for p in edge]],False)
        g.tube(s.tab,edge,.0046)
        # Access stud on the partly exposed upper face.
        o = up(.71 if j else .223,.68 if j else .37)
        if j:
            g.rod(s.silver,o+.008*X,o-.006*X,.034,16,.032)
            g.rod(s.dark,o-.006*X,o-.014*X,.026,16,.022)
            g.rod(s.lip,o-.014*X,o-.02*X,.014,6)
        else:
            g.rod(s.sleeve,o+.009*X,o-.003*X,.023,12,.022)
            g.rod(s.dark,o-.002*X,o-.007*X,.012,10)
            g.rod(s.tab,o-.006*X,o-.011*X,.009,6)
            clip(g,up(.227,.145),side,Z,.035,.043,-.097,s.tab)
            # A bowed gusset at the upper end, carrying the brace socket.
            row = []
            for i in range(22):
                w = i/21
                q = up(.018+.383*w,.991)
                h = .009+.008*sin(pi*w)**2
                row.append([q-X*d+Z*y for d,y in
                         ((-.008,-.03),(.004,-.022),(h,-.009),(h,.012),(-.021,.017))])
            g.skin(s.tab,row)
            for i in (1,13,18):
                clip(g,row[i][2],side,-Z,.044,.04,.16*sin(i),s.blade)
        # Doubler at the corner of the dark return.
        plate = lower(.857 if j else .18,.665)
        clip(g,plate,side,Y if j else -Y,.042,.053,.031,s.line)
    # Slender sloping closeout visible between upper corner and tank.
    a = Vector((-1.241,1.073,4.086))
    b = Vector((-1.218,1.073,5.529))
    c = Vector((-.760,1.073,6.047))
    d = Vector((-.749,1.073,4.027))
    back = shield(s,g,(a,b,c,d),Y,s.green[1],.009,.008,.0,23,13,(.23,.62,.938),True)
    g.skin(s.silver,[(b,c),(b-Y*.044,c-Y*.044)],False)
    g.rod(s.tab,b,c,.0055)
    u = back(.83,.203)
    g.rod(s.tab,u-.013*Y,u+.006*Y,.054,14)
    g.rod(s.blade,u+.006*Y,u+.018*Y,.039,14,.027)
    g.rod(s.seal,u+.018*Y,u+.019*Y,.023,14)
    g.flush('Pressure wall closeouts')


def cover_gland(g, p, axis, radius, length, phase, film):
    """Crushed foil around a penetration. Leave a few pads pinched hard
    under a retaining ring. The last section returns into the opening.
    """
    s = g.s
    axis = axis.normalized()
    a = axis.orthogonal().normalized()
    b = axis.cross(a)
    radial = [a*cos(j*tau/30)+b*sin(j*tau/30) for j in range(30)]
    rows = []
    for k,(r,v) in enumerate(((1.,-.76),(1.,.04),(.89,.27),(.71,.45),
                               (.61,.73),(.54,.98),(.49,.96))):
        row = []
        for j,d in enumerate(radial):
            z = j*tau/30
            pull = sin(3*z+phase)+.58*cos(7*z+phase+k*.29)
            ripple = .098*sin(9*z+.67*k+phase)-.067*cos(11*z+.14*k)
            taper = (1.-k/7)
            row.append(p+radius*d*(r+taper*(ripple-.067*pull))+
                       length*axis*(v+taper*(.26*pull-.54*ripple)))
        rows.append(row)
    g.skin(film,rows[:3],cyclic=True)
    g.skin(s.nickel,rows[2:],cyclic=True)
    q = p+.85*length*axis
    g.rod(s.seal,q-axis*.01,q+axis*.008,.56*radius,18,.53*radius)
    g.rod(s.lip,q+axis*.008,q+axis*.014,.54*radius,18,.45*radius)
    # The continuous cuff is held at the edge by two short turned tongues.
    for j in (2,17):
        start = rows[2][j]
        side = axis.cross(radial[j])
        strip = [[start+radius*(u*radial[j]+t*side)+v*length*axis
                 for t in (-.174,.174)] for u,v in ((-.17,.32),(.04,.13),(.33,.0),(.405,-.42))]
        g.skin(s.tape if j==2 else s.tab,strip,False)


def bindings(g,face,details,pressure=False):
    """Torn ends of small pieces of foil tape bracketing the fixing lines.
    'face' is the actual curved panel. No corners hanging in free space.
    """
    s = g.s
    for u,v,du,dv,width,skew,metal in details:
        p = face(u,v)
        a = face(u+du,v+dv)-p
        n = (face(u+.003,v)-p).cross(face(u,v+.003)-p).normalized()
        if n.x>0:n.negate()
        b = n.cross(a).normalized()
        rows = []
        for j in range(10):
            t = j/9
            c = face(u+t*du,v+t*dv)
            row = []
            for i in range(5):
                f = i*.25-.5
                lift = .0024+.0013*cos(12*t+v*6+i)+.0018*sin(f*7+4*t)
                if j==9: lift += .0018
                if pressure:
                    # Burnished into the metal near the aft fold. In raking
                    # sunlight, millimetre ripples throw very long shadows.
                    lift = .00093+.12*lift
                torn = (.2*sin(i*4.28+u*10)-.47*f)*(j==9)
                row.append(c+b*f*width+n*lift+a*(skew*f+.106*torn))
            rows.append(row)
        g.skin(metal,rows)
        g.skin(s.sleeve,[rows[-1],[x-n*.003 for x in rows[-1]]],False)


def mounts(s):
    """Small cuffed diagonal ties at the ends of the shroud. Bolt heads,
    warm film and safety wire are kept at the mechanical attachments.
    """
    g = Group(s)
    root = Vector((-1.19,.2,base.LM_DECK_Z-.004))
    end = Vector((-1.75,.015,4.285))
    v = (end-root).normalized()
    shoe = end-.042*v
    cover_gland(g,shoe+.009*v,-v,.092,.059,.2,s.sleeve)
    g.rod(s.tab,shoe-.082*v,shoe-.061*v,.032,16,.041)
    g.rod(s.silver,shoe-.079*v,shoe-.047*v,.027,10,.042)
    # Two outer pads carry the compression strap across the tank seam.
    pads = (Y-.04*X,-Y+.02*X)
    for i,u in enumerate(pads):
        start = shoe-.036*v+u*.041-.024*X
        anchor = shoe+.112*u+Z*.039-.011*X
        g.rod(s.milled,start,anchor,.014,10,.009)
        g.rod(s.sleeve,anchor+.009*Z,anchor-.013*Z,.019,8,.016)
    g.rod(s.lip,shoe-.034*v,shoe+.035*v,.041,12,.048)
    g.rod(s.dark,shoe-.014*v,shoe+.013*v,.046,12,.049)
    for k in (-1,1):
        q = shoe + Y*(k*.043)
        g.rod(s.tab,q,q+.021*k*Y,.022,8,.014)
        g.rod(s.silver,q+.021*k*Y,q+.031*k*Y,.012,6)
        # V strap turns onto the shroud on each side of the central stay.
        a = q+k*.01*Y+.023*v
        b = a+k*.079*Y+.062*Z
        g.skin(s.sleeve,[[p+i*X for i in (-.034,.024)] for p in (q,a,b)],False)
    for sign in (-1,1):
        # Splayed rods terminate at the original right-hand engine strut pads.
        a = Vector((-1.45,1.459*sign,base.LM_DECK_Z-.003))
        b = Vector((-1.509,.55*sign+.021,4.386))
        t = (b-a).normalized()
        cover_gland(g,b,-t,.067,.06,1.37*sign,s.sleeve)
        g.rod(s.silver,a,b,.0116,12)
        for p,e in ((a,t),(b,-t)):
            g.rod(s.dark,p,p+.085*e,.016,10)
            g.rod(s.sleeve,p+.034*e,p+.062*e,.019,10)
            g.rod(s.tab,p+.077*e,p+.095*e,.015,12)
        g.rod(s.silver,a-.007*Z,a+.019*Z,.057,12,.048)
        g.rod(s.line,a+.019*Z,a+.055*Z,.042,8,.027)
        g.rod(s.sleeve,a-.01*X+.033*Z,a-.042*X+.033*Z,.022,8,.015)
        g.rod(s.rim,a-.042*X+.033*Z,a-.049*X+.033*Z,.014,6)
    g.flush('Forked stay ends')


def rim_folds(s,r):
    """Turn strips over the tank edge. The laps pinch in near the tabs. At
    grazing incidence this gives an intermittent highlight a pixel across.
    """
    g = Group(s)
    rng = Random(SEED+71)
    for i,a in enumerate(r):
        radial = Vector((0,cos((i+.5)*pi/4),sin((i+.5)*pi/4)))
        b = r[(i+1)%N_SECTORS]
        tangent = (b-a).normalized()
        stops = (.064,.61,.94) if i%3==0 else (.075,.876)
        width = rng.uniform(.007,.011) * (.72 if i==5 else 1.)
        rows = []
        for j in range(25):
            u = j/24
            ripple = .0029*sin(u*9+i)+.0012*sin(24*u+.6*i)
            pinch = sum(.0035*exp(-((u-x)/.055)**2) for x in stops)
            h = width+ripple-pinch
            p = a.lerp(b,u)
            rows.append([p+X*x+radial*y for x,y in (
                (.004,-width),(-.003,-h),(-.004,-h*.45),
                (-.003,ripple+.001),(.001,.004+ripple*.6),
                (.009,.009+ripple),(.014,.011+ripple),(.016,.008))])
        metal = (s.silver,s.tab,s.silver,s.sleeve,s.silver,s.tab,s.silver,s.tab)[i]
        g.skin(metal,rows,flip=True)
        for j in stops:
            # A clamp at the end of the turned corner, compressed onto both
            # the shroud and the lap. Two small tabs sit slightly out of true.
            c = a.lerp(b,j)+radial*.002-.003*X
            hand = s.tab if j<.6 else s.silver
            clip(g,c,-X,-radial,rng.uniform(.026,.036),.024,
                 rng.uniform(-.074,.07),hand)
            arm = (X+radial*.645).normalized()
            g.skin(hand,[[c+u*arm+tangent*w+.004*radial for w in (-.012,.012)]
                         for u in (0,.021)],False)
    g.flush('Rolled cover margins')


def stay_boot(s):
    """Small crimped gaiters pinched under the necks of the quad stays."""
    g,h = Group(s),Group(s)
    rng = Random(SEED+12)
    for sign in (-1,1):
        p = Vector((-1.45,sign*1.459,base.LM_DECK_Z-.004))
        rows = []
        n = 38
        for j,(r,z) in enumerate(((.055,.003),(.066,.012),(.063,.023),
                                   (.048,.031),(.044,.051),(.042,.064),
                                   (.035,.075),(.033,.088),(.026,.093))):
            row = []
            for k in range(n):
                a = tau*(k+rng.uniform(-.21,.21))/n
                fold = abs(sin(a*5+.25*j+sign))+.34*sin(9*a-.3*j)
                wr = r+.011*(fold-.64)+rng.uniform(-.003,.003)
                row.append(p+wr*(X*cos(a)+Y*sin(a))+Z*(z+rng.uniform(-.002,.002)))
            rows.append(row)
        g.skin(s.nickel,rows,cyclic=True)
        for i,m in ((1,s.tape),(4,s.sleeve),(6,s.line)):
            h.skin(m,[[q+(q-p).normalized()*.0019 for q in row]
                       for row in rows[i:i+2]],False,cyclic=True)
        # Band ties and the bent-back lock wire.
        a = p+.058*Z
        h.tube(s.lip,spline([rows[3][15],a+.055*Y-.032*X,a+.049*Y-.055*X,
                             a+.007*Y-.045*X,rows[5][18]],4),.0032,6)
    fold_normals(g.flush('Crimped stay boots'),.47)
    h.flush('Boot keepers and ties')


def shoulder_laps(s,g,faces):
    """A single strip folded over the break between two cone angles. Run
    the ends into the adjacent laps. The centre can lift between two clips.
    """
    rng = Random(SEED+482)
    for i in SHOULDER_SKINS:
        outer,inner = faces[0,i],faces[1,i]
        def surface(u):
            a,b = outer(u,1),inner(u,0)
            p = a.lerp(b,.5)
            t = (outer(u+.002,1)-outer(u-.002,1)).normalized()
            left = (outer(u,.96)-a).normalized()
            right = (inner(u,.04)-b).normalized()
            n = t.cross(right-left).normalized()
            if n.x>0:n.negate()
            return p,n,t,left,right
        rows = []
        phase = rng.uniform(-pi,pi)
        for j in range(29):
            u = j/28
            p,n,t,l,r = surface(u)
            z = .0028+.0012*sin(pi*u)**2+.0009*sin(u*10.+phase)
            rows.append([p+n*h+l*wl+r*wr for h,wl,wr in
                         ((-.012,.012,0),(.001,.011,0),(z,.006,0),
                          (z+.001,0,0),(z,0,.005),(.0015,0,.011),(-.009,0,.014))])
        g.skin(s.bare if i in (4,5) else s.silver,rows)
        for u in ((.146,.804) if i in (7,4) else (.12,.527,.886)):
            p,n,t,l,r = surface(u)
            clip(g,p+.0045*n,n,l,.041,.036,rng.uniform(-.09,.09))


def tank(s):
    """Use the three outer rings of the right shroud as brake lines. Leave
    the shared, asymmetric far shroud black and intact.
    """
    ob = next(o for o in s.seed['Tank shroud'] if o.data.vertices[0].co.x<0)
    rings = [[v.co.copy() for v in ob.data.vertices[i:i+N_SECTORS]]
             for i in range(0,3*N_SECTORS,N_SECTORS)]
    for name in ('Shroud rim','Seam','Shroud pins','Bolt','Tank flange'):
        for o in s.seed[name]:
            if o.type=='CURVE': x = o.data.splines[0].points[0].co.x
            elif o.location.x: x = o.location.x
            else: x = o.data.vertices[0].co.x
            if x<0: s.retired.add(o)
    # Recess the continuous underblanket behind the separate metal skins.
    ob.data.materials[0] = s.seal
    for v in ob.data.vertices:
        v.co.x += .025
        v.co.y = .021+(v.co.y-.021)*.958
        v.co.z = 4.888+(v.co.z-4.888)*.958
    ob.data.update()
    g = Group(s)
    faces = {}
    for j,(outboard,inner) in enumerate(zip(rings,rings[1:])):
        for i in range(N_SECTORS):
            nxt = (i+1)%N_SECTORS
            outward = Vector((-.59 if j==0 else -.04,cos((i+.5)*pi/4),sin((i+.5)*pi/4)))
            a,b = outboard[i],outboard[nxt]
            d,c = inner[i],inner[nxt]
            corners = (a.lerp(b,.005),b.lerp(a,.004),c.lerp(d,.004),d.lerp(c,.005))
            mat = s.green[((1,0,2,0,3,0,1,2),(3,2,0,3,0,1,2,1))[j][i]]
            if j and i in (4,5): mat = s.black
            if j and i in (3,6): mat = s.smoke
            fold = -.015 if (j,i) in ((0,6),(0,1)) else 0
            bow = s.rng.uniform(.003,.014)
            lift = s.rng.uniform(.002,.011)
            if j==0 and i==7:
                bow,lift,fold = .0036,.0017,-.0037
            if j==0 and i==4:
                mat = s.smoke
                bow,fold,lift = .007,.013,.018
            if j==0 and i==0:
                mat = s.bare
                bow,lift,fold = .009,.006,.004
            # Overlaps on the two exposed lower gores turn at the
            # break in slope. The dark reflected blanket runs over both.
            joint = {(0,6):(0,.401,.535,s.green[4],.0065,(.065,.46,.932)),
                     (0,7):(1,.528,.469,s.green[0],-.004,(.076,.816)),
                     (0,5):(1,.704,.674,s.green[3],-.0046,(.075,.543,.957))
                     }.get((j,i))
            face = shield(s,g,corners,outward,mat,bow,fold,lift,24 if joint else 20,22,
                          (.101,.84) if j else (.095,.497,.905),True,
                          pressed=(j==0 and i in (7,0)),split=joint,
                          drawdowns=((.124,.16,.006,.045),(.517,.879,.004,.047))
                                    if (j,i)==(0,0) else ())
            faces[j,i] = face
            if (j,i) in ((0,0),(0,5)):
                along = (face(.374,.92)-face(.374,.91)).normalized()
                tangent = (face(.39,.916)-face(.36,.916)).normalized()
                norm = tangent.cross(along).normalized()
                if norm.dot(outward)<0: norm.negate()
                tape_corner(g,face(.374,.916),norm,along)
    bindings(g,faces[0,4],((.805,.124,.102,-.036,.029,.124,s.sleeve),
                            (.137,.711,-.024,.22,.028,-.119,s.line)))
    bindings(g,faces[0,5],((.156,.219,-.035,-.17,.032,-.13,s.tape),
                            (.478,.83,.176,.063,.029,.04,s.milled)))
    bindings(g,faces[0,6],((.114,.122,.212,.014,.03,.09,s.line),
                            (.821,.916,.102,-.05,.021,-.18,s.tab)))
    bindings(g,faces[0,7],((.131,.277,-.056,-.209,.025,.135,s.tab),))
    shoulder_laps(s,g,faces)
    g.flush('5056 tank gores')
    cap(s,rings[0])
    rim_folds(s,rings[0])


def cap_stud(g,p):
    """Draw the skin up to a turned flange. A short safety clip holds the
    head down in the dark centre of the cup."""
    s = g.s
    n = -X
    radial = [Y*cos(i*tau/36)-Z*sin(i*tau/36) for i in range(36)]
    profile = ((.058,-.012),(.055,.001),(.047,.002),(.044,.005),
               (.043,.01),(.040,.012),(.035,.012),(.032,.009),(.031,.003))
    g.skin(s.silver,[[p+v*r+n*dz for v in radial] for r,dz in profile],
           cyclic=True)
    g.rod(s.seal,p-X*.002,p-X*.006,.032,28)
    g.rod(s.tab,p-X*.005,p-X*.016,.020,6,.018)
    g.rod(s.dark,p-X*.016,p-X*.018,.009,8)
    # Downturned tail of the locking clip.
    v = (.51*Z+.86*Y).normalized()
    t = n.cross(v)
    g.skin(s.sleeve,[[p+v*a+n*b+t*side for side in (-.005,.005)] for a,b in
                      ((.012,.017),(.026,.015),(.037,.015),(.048,.005),(.068,.001))],False)


def cap(s,r):
    g = Group(s)
    # A square centre on four shallow cant strips. A slightly dropped lap.
    l = r[5].lerp(r[3],.413)-X*.007
    h = r[7].lerp(r[1],.413)-X*.007
    top = shield(s,g,(l,h,r[1],r[3]),-X,s.green[2],.009,-.0052,.002,
                 32,23,(.15,.78),True,pressed=True,
                 split=(0,.417,.441,s.green[4],.006,(.072,.73,.952)),
                 drawdowns=((.665,.225,.009,.063),))
    lower = shield(s,g,(l,r[5],r[7],h),-X,s.green[1],.011,.007,.0,
                   21,36,(.059,.376,.91),True,pressed=True,
                   drawdowns=((.663,.219,.009,.055),(.231,.84,.005,.048)))
    for u,v in ((.663,.219),(.231,.84)):
        p = lower(u,v)
        g.rod(s.tab,p+.005*X,p-.004*X,.019,12,.017)
        g.rod(s.dark,p-.003*X,p-.009*X,.012,8,.009)
    bindings(g,lower,((.767,.765,.134,.092,.031,-.109,s.line),))
    bindings(g,top,((.156,.735,.121,.044,.02,.142,s.silver),))
    # Fold the free end of the upper sheet over the joint, held by the
    # row of ears. A slight set between them catches the grazing light.
    edge = []
    for j in range(33):
        u = j/32
        p = top(u,0)
        bend = .005+.006*sin(tau*(u-.11)/.814)**2
        edge.append([p-Z*w-X*d for w,d in
                    ((-.011,-.002),(-.009,.003),(-.006,bend*.87),(.001,bend),
                     (.009,bend*.8),(.012,bend-.005),(.012,-.006))])
    g.skin(s.milled,edge)
    for i,mat in zip((0,2,4,6),(s.green[3],s.green[2],s.green[0],s.green[4])):
        a,rim,b = r[i-1],r[i],r[i+1]
        g.plate(mat,(a,b,rim))
        t = ((a+b)*.5-rim).normalized()
        hem = []
        for j in range(21):
            u = j/20
            p = a.lerp(b,u)
            slope = .007*min(u/.413,(1-u)/.587) if i in (0,4) else 0
            height = .003+.0016*sin(7*u+.32*i)
            hem.append([p+t*w-X*d for w,d in ((-.012,-.004),(-.009,.002),
                        (-.004,height+slope),(.002,height+slope),
                        (.008,.002+slope),(.01,-.004))])
        g.skin(s.silver,hem)
        for u in (.09,.87):
            clip(g,a.lerp(b,u)-X*.003,-X,t,.03,.032)
    for u,angle in ((.101,-.19),(.506,.035),(.925,.106)):
        clip(g,top(u,.004)-X*.007,-X,Z,.047,.042,angle)
    cap_stud(g,top(.665,.225))
    g.flush('Spliced tank end cover')


def facets(g,rows,mat,flip,rng):
    """Give the unequal folds independent diagonals."""
    nu,nv = len(rows[0])-1,len(rows)-1
    start = g.push(p for row in rows for p in row)
    for j in range(nv):
        for i in range(nu):
            k = start + j*(nu+1) + i
            q = (k,k+1,k+nu+2,k+nu+1)
            if flip: q = q[::-1]
            if rng.random()<.5: q = q[1:]+q[:1]
            g.face(mat,q[:3],True)
            g.face(mat,(q[2],q[3],q[0]),True)


def gathered(g,corners,direction,mat,nu,nv,amp,*,shear=.25,tension=1.,edge=.18):
    """Cut a near-square of insulation and gather along one edge. Ridges
    continue across the sheet, changing slope at a few short sharper folds.
    """
    rng = g.s.rng
    a,b,c,d = map(Vector,corners)
    n = (b-a).cross(d-a).normalized()
    flip = n.dot(direction)<0
    if flip: n.negate()
    ridge = []
    for i in range(max(3,nu//3)):
        k = rng.uniform(-.17,1.17)
        lean = shear*rng.uniform(-.7,1.35)
        ridge.append((k,lean,rng.uniform(.013,.072),rng.uniform(-1.24,1.43)))
    u0,v0 = rng.uniform(-.39,.31),rng.uniform(.12,.82)
    ph = rng.uniform(-pi,pi)
    rows = []
    for j in range(nv+1):
        row = []
        for i in range(nu+1):
            u = (i + (rng.uniform(-.316,.316) if 0<i<nu and 0<j<nv else 0))/nu
            v = (j + (rng.uniform(-.316,.316) if 0<j<nv and 0<i<nu else 0))/nv
            p = point(a,b,c,d,u,v)
            line = 0.
            for k,lean,w,h in ridge:
                t = abs(u-k-lean*v-.037*sin(6*v+9*k+ph))
                if t<w*6: line += h*exp(-t/w)
            # Scatter smaller kinks near the folded and taped ends.
            line += .52*(abs(sin(11*v+6*u+ph))-.57)
            line += .52*(abs(sin(18*(v-v0)+9*(u-u0)+ph+sin(12*u+2*v)))-.58)
            line += rng.uniform(-.21,.21)*(1.5-sin(pi*v))
            line *= (.9+.35*tension*cos(pi*v))*min(1,edge+9*min(u,1-u,v,1-v))
            row.append(p+n*amp*line)
        rows.append(row)
    facets(g,rows,mat,flip,rng)
    return rows


def fold_normals(ob,factor=.37):
    """Broad planes between the crumpled seams, retaining short breaks."""
    m = ob.data
    normals = [m.vertices[i].normal.lerp(f.normal,factor).normalized()
               for f in m.polygons for i in f.vertices]
    m.normals_split_custom_set(normals)


def blanket_binding(g,row,toward,width=.014,mat=None):
    n = toward.normalized()
    t = (row[-1]-row[0]).normalized()
    z = t.cross(n)
    vs = []
    for i,p in enumerate(row):
        off = .002*sin(i*1.16)+g.s.rng.uniform(-.001,.001)
        vs.append([p+z*h+n*(off+width*v) for v,h in
                   ((-.14,-.009),(-.155,.002),(.07,.004),(.85,.003),(1.,-.008))])
    g.skin(mat or g.s.tape,vs,False)


def corner_wrap(g, sign):
    """Tensioned between the two binding strips. The puff of insulation
    rolls onto the back. Partly flattened creases run across that roll.
    """
    rng = Random(SEED+337+sign)
    folds = []
    for i in range(AFT_PLEATS):
        # A cut edge pulled tight at intervals, gatherings on either side.
        z = (i+rng.uniform(.08,.92))/AFT_PLEATS
        lean = rng.uniform(-.13,.11)
        kink = rng.uniform(-.042,.028)
        w = rng.uniform(.014,.039)
        h = rng.uniform(.009,.022) * rng.choice((-1,1))
        folds.append((z,lean,kink,w,h))
    ny,nz = 12,78
    rows = []
    for j in range(nz+1):
        row = []
        for i in range(ny+1):
            u,v = i/ny,j/nz
            if 0<i<ny and 0<j<nz:
                u += rng.uniform(-.32,.32)/ny
                v += rng.uniform(-.39,.39)/nz
            bend = .64+.125*sin(14*v+sign)+.054*sin(37*v)
            depth = .024+.006*sin(26*v+.8)-.012*exp(-((v-.74)/.069)**2)
            bulk = depth*(1-abs((u-bend)/(bend if u<bend else 1-bend)))
            relief = 0.
            for z,lean,kink,w,h in folds:
                d = v-z+lean*(u-.5)+kink*abs(u-.65)
                relief += h*(max(0,1-abs(d)/w)-.53*max(0,1-abs(d/w-.89)))
            relief += rng.uniform(-.004,.004)
            rising = min(1.,.14+6*min(u,1-u))*min(1.,.24+18*min(v,1-v))
            x = 1.085+bulk+rising*max(-.024,relief)
            y = 1.893+.163*u+.0027*sin(39*v+3*u)
            row.append(Vector((sign*x,y,3.957+1.178*v)))
        rows.append(row)
    facets(g,rows,g.s.nickel,sign<0,rng)
    return rows


def equipment_edges(s):
    """Return the wrinkled nickel margins around the aft box. The darker
    removable panel is held down over the folds by strips at the corners.
    """
    s.replace('Thermal edge','Lap strip','Bottom strip')
    for sign in (-1,1):
        g,t = Group(s),Group(s)
        n = sign*X
        def p(y,z,r=.0): return Vector((sign*(1.078+r),y,z))
        # One bright wrap down the aft corner, two pieces on the side.
        upper = [p(1.082,4.29),p(1.904,4.37),p(1.904,5.123),p(1.082,5.123)]
        lower = [p(1.082,3.961),p(1.904,3.961),upper[1],upper[0]]
        for pts,amp in ((upper,.018),(lower,.012)):
            sheet = gathered(g,pts,n,s.nickel,23,14,amp,shear=-.39)
            blanket_binding(t,sheet[0],Z,.017,s.line)
            blanket_binding(t,[r[0] for r in sheet],Y,.022)
        row = corner_wrap(g,sign)
        for i in (0,-1):
            border = [r[i] for r in row]
            seam = border[::-1] if (i<0)==(sign<0) else border
            blanket_binding(t,seam,-Y if i<0 else Y,.013 if i<0 else .019,s.line)
            if i<0:
                turn = [q-n*.034+Y*.002 for q in border]
                t.skin(s.nickel,[border,turn],False)
                t.tube(s.sleeve,turn,.005)
        fold_normals(g.flush('Aft nickel corner %d'%sign),.76)
        # Pyromark side panel has a rearward step beneath the thruster root.
        pt = [p(1.066,4.52,.049),p(1.512,4.664,.052),
              p(1.879,4.522,.055),p(1.879,5.119,.037),
              p(1.518,5.147,.071),p(1.059,5.158,.042)]
        for i in (0,1):
            corners = (pt[i],pt[i+1],pt[4-i],pt[5-i])
            f = shield(s,t,corners,n,s.smoke if i else s.black,.006,
                       -.005 if i==1 else .004, .003,13,14,(.16,.79) if not i else (),
                       lap=(i==0))
            lower_edge = [f(j/12,0) for j in range(13)]
            blanket_binding(t,lower_edge,Z,.018,s.line)
        if sign<0:
            # The black cover closes over the bright corner of the aft bay.
            # Two small folded tabs hold the edge alongside the raised crease.
            for u in (.191,.691):
                clip(t,f(u,.962),n,-Z,.041,.062,.145 if u<.5 else -.065,s.sleeve)
            bindings(t,f,((.72,.61,.229,-.018,.021,.09,s.line),))
        for i in (2,3,4,5):
            a,b = pt[i],pt[(i+1)%6]
            t.skin(s.seal,[(a,b),(a-.089*n,b-.089*n)],False)
            t.rod(s.silver,a,b,.0042)
            if i==2:
                for u in (.087,.56,.92):
                    clip(t,a.lerp(b,u),n,-Y,.041,.054,s.rng.uniform(-.036,.078))
        for a,b in ((p(1.067,3.957),p(2.053,3.957)),
                    (p(1.074,5.105),p(2.055,5.134))):
            t.skin(s.blade,[(a,b),(a-.04*n,b-.04*n)],False)
        t.rod(s.lip,p(1.054,3.961),p(2.061,3.961),.008)
        t.flush('Aft Pyromark cap %d'%sign)


def jet_roots(s,g,q):
    """Collars, thermal standoffs and bright tabs around the four nozzles."""
    for jet in (o for o in q.children if o.name.startswith(PREFIX+'Jet')):
        d = jet.location.normalized()
        a = d.orthogonal().normalized()
        b = d.cross(a)
        z = .148 if abs(d.z)>.5 else .125
        g.rod(s.seal,d*(z-.018),d*(z+.001),.077,24,.069)
        g.rod(s.dark,d*z,d*(z+.007),.061,24,.058)
        g.rod(s.sleeve,d*(z+.005),d*(z+.008),.05,24)
        for k in (0,1,2,3):
            ang = (k+.5)*pi/2
            h = a*cos(ang)+b*sin(ang)
            side = d.cross(h)
            corners = [h*w+d*u+side*v for w,u,v in
                      ((.097,z-.004,-.015),(.097,z-.004,.015),(.057,z+.008,.011),
                       (.049,z+.008,-.009))]
            g.plate(s.tab if k%3 else s.sleeve,corners)
            pin = h*.071+d*(z+.001)
            g.rod(s.dark,pin,pin+d*.005,.006,6)


def socket_covers(s,g,t,out,fwd,index):
    """Thin overlapping covers let into the lampblack and Inconel housing.
    Compress the material at the punched holes and turn over the corners.
    """
    rng = Random(SEED+900+index)
    size = .124
    height = .147
    for d in (out,fwd,-fwd,-Z,Z):
        port = d != -fwd
        top = abs(d.z)>.5
        u = out if top else Z.cross(d)
        v = d.cross(u)
        w = height if top else size
        h = size if top else height
        corners = [-size*u-h*v,size*u-h*v,size*u+h*v,-size*u+h*v]
        # Work from a round, clamped opening to the hem around a box face.
        rows = [[] for _ in range(7)]
        for j in range(4):
            for i in range(HOOD_SPLITS):
                p = corners[j].lerp(corners[(j+1)%4],i/HOOD_SPLITS)
                near = p.normalized()*(.065 if port else .002)
                slope = rng.uniform(-.007,.011)
                bias = rng.uniform(-.009,.009)
                for k,row in enumerate(rows):
                    f = k/(len(rows)-1)
                    r = near.lerp(p,f)
                    if 0<k<6:
                        r += d.cross(r).normalized()*(bias*sin(f*pi))
                    z = w+.002+(.005+slope+rng.uniform(-.004,.004))*sin(pi*f)
                    if k==0: z=w-.005
                    if k==6: z=w
                    row.append(r+d*z)
        for j in range(4):
            begin,end = j*HOOD_SPLITS,(j+1)*HOOD_SPLITS
            sector = [(row+row[:1])[begin:end+1] for row in rows]
            black = d==Z or (not top and (j==2 or (not port and j!=0)))
            facets(g,sector,s.smoke if black else s.nickel,True,rng)
        if not port:
            t.plate(s.black,rows[0])
        if not top:
            for sign in (-1,1):
                # Wrap a narrow binding around the rim. Leave the turned
                # corner imperfect and hold it flat with two punched tabs.
                edge = d*size+sign*h*v
                arm = sign*v
                strip = []
                for i in range(HOOD_SPLITS+1):
                    p = edge+u*size*(2*i/HOOD_SPLITS-1)
                    dh = .002+.0009*sin(i*2.3+index)
                    strip.append([p+d*a+arm*b for a,b in
                                 ((-.023,-.002),(-.012,dh),(-.003,dh*2),
                                  (dh*2,-.003),(dh,-.014),(-.003,-.025))])
                t.skin(s.line if sign>0 else s.sleeve,strip)
                for f in (-.69,.61):
                    clip(t,edge+u*(size*f)+d*.003-arm*.009,d,-arm,.021,.028,
                         rng.uniform(-.09,.09),s.tab)


def hoods(s):
    """Sewn-on thermal covers behind each Inconel jet head. Preserve the
    original boom inside. Each set of creases follows its own fasteners.
    """
    assert len(s.seed['RCS quad'])==N_QUADS
    s.replace('Thruster blanket','Quad hood','Quad lap','Quad tie')
    for j,q in enumerate(s.seed['RCS quad']):
        sx = -1 if q.location.x<0 else 1
        sy = -1 if q.location.y<0 else 1
        out = sx*X
        fwd = sy*Y
        g,t = Group(s),Group(s)
        # Truncated rectangular sleeve with clipped corners. The aft one
        # extends into the flank of the equipment bay.
        profiles = []
        for x,y,lo,hi,w in ((.57,.098,-.19,.186,.174),(.404,.071,-.172,.197,.183),
                            (.225,.043,-.178,.151,.152),(.107,.013,-.139,.132,.119)):
            profiles.append([-x*out-fwd*y+fwd*v+h*Z for v,h in
                             ((-w+.031,lo),(w-.027,lo),(w,lo+.042),(w,hi-.02),
                              (w-.025,hi),(-w+.036,hi),(-w,hi-.034),(-w,lo+.042))])
        for i in range(8):
            side = (i+1)%8
            d = (-Z,fwd-Z,fwd,fwd+Z,Z,Z-fwd,-fwd,-fwd-Z)[i]
            for k,(a,b) in enumerate(zip(profiles,profiles[1:])):
                pts = (a[i],a[side],b[side],b[i])
                w = .012 if i%2==0 else .004
                black = (3<=i<=5 or (i in (2,6) and k==2 and sy<0))
                mat = s.smoke if black and i==4 else (s.black if black else s.nickel)
                if black: w *= .61
                sheet = gathered(g,pts,d,mat,11 if i%2==0 else 3,7,w,shear=.68,edge=.04)
                if i in (0,2,4,6) and k in (0,2):
                    line = sheet[-1] if k==0 else sheet[0]
                    blanket_binding(t,line,out,.012,s.line if k==0 else s.sleeve)
                if i in (2,6):
                    blanket_binding(t,[r[-1 if i==2 else 0] for r in sheet],-Z,.015)
        if sx<0:
            # A narrow raised binding pinches the blanket just outboard
            # of the cabin. It crosses the long wrinkles in the sleeve.
            belt = []
            for i in range(8):
                a,b = profiles[0][i],profiles[0][(i+1)%8]
                c,d = profiles[1][i],profiles[1][(i+1)%8]
                for k in range(9):
                    e = a.lerp(b,k/9)
                    h = c.lerp(d,k/9)
                    radius = (e-out*e.dot(out)+fwd*.092).normalized()
                    phase = (9*i+k)*tau/72
                    mid = .46+.097*sin(3*phase+.32*sy)+.025*cos(13*phase)
                    pinch = .014+.006*sin(18*phase-2*sy)+.003*cos(7*phase)
                    belt.append([e.lerp(h,mid+du)+radius*rise for du,rise in
                                 ((-.12,-.018),(-.088,.008),(-.049,pinch),
                                  (.061,pinch-.002),(.08,.006),(.138,-.018))])
            t.skin(s.sleeve if sy>0 else s.tab,belt+[belt[0]],False)
            for k in (3,16,49,57):
                mid = belt[k][3]
                d = (mid-out*mid.dot(out)+fwd*.085).normalized()
                clip(t,mid,d,out,.025,.048,.074*sin(k),s.line)
        # One turned-back nickel flange closes the gap behind the housing.
        for i in range(8):
            u,v = profiles[-1][i],profiles[-1][(i+1)%8]
            g.skin(s.nickel,[[u,v],[u*.84+.018*out,v*.84+.018*out]],False)
        socket_covers(s,g,t,out,fwd,j)
        # Gold foil cuffs on the boom corners, warm bare Inconel socket plate.
        for i in (0,2,5):
            d = profiles[1][i]-profiles[0][i]
            t.rod(s.line,profiles[0][i],profiles[1][i]+d*.18,.004,7)
        jet_roots(s,t,q)
        fold_normals(g.flush('Thermal hood %d'%j,q),.32)
        t.flush('Jet tapes and socket plates %d'%j,q)


def turned(g,mat,rings,n=48):
    """Short surface of revolution around local +Z."""
    circle = [X*cos(tau*i/n)+Y*sin(tau*i/n) for i in range(n)]
    g.skin(mat, [[v*r+z*Z for v in circle] for r,z in rings],cyclic=True)


def reflectors(s):
    """Thin reflectors, returned edges and gimbal fittings. In both cases
    use the existing attitude and feed struts. No antenna slew during S1.
    """
    s.replace('Rim')
    for o in s.seed['Gimbal']: o.location.z -= .026
    for name,r in (('Rendezvous radar',shared.LM_RR_D/2),
                   ('Steerable S-band',shared.LM_SBAND_D/2)):
        mount = s.seed[name][0]
        sb = name=='Steerable S-band'
        g = Group(s)
        back = s.smoke if sb else s.green[2]
        turned(g,back,[(r*j/16,.069*(j/16)**2-.005) for j in range(5,17)],72)
        turned(g,s.silver,[(r-.012,.057),(r-.003,.059),(r,.0625),
                           (r,.069),(r-.002,.071),(r-.008,.0705)],72)
        turned(g,s.rim,[(r-.009,.068),(r-.007,.0715),(r-.01,.072)],72)
        # Discrete clips over the rear lip. Front stays open to the horn.
        for j in range(6):
            t = (j+.5)*tau/6
            radial = X*cos(t)+Y*sin(t)
            v = Z.cross(radial)
            g.skin(s.lip if j%2 else s.blade,
                   [[radial*w+z*Z+i*v for i in (-.011,.011)] for w,z in
                    ((r-.029,.054),(r-.015,.055),(r-.009,.057),
                     (r-.004,.056),(r+.0006,.061),(r+.0006,.069))],False)
            c = radial*(r-.022)+Z*.054
            g.rod(s.dark,c-Z*.001,c-Z*.005,.006,6)
        # Split mounting rings and the edge of the black thermal jacket.
        turned(g,s.seal,[(.112,-.052),(.126,-.047),(.13,-.022),(.13,.009)],36)
        turned(g,s.sleeve,[(.119,-.128),(.122,-.124),(.122,-.119),
                           (.118,-.117)],36)
        turned(g,s.lip,[(.114,-.099),(.119,-.097),(.12,-.087),
                        (.117,-.083)],36)
        turned(g,s.blade,[(.119,-.022),(.137,-.015),(.141,-.011),
                          (.142,-.005),(.129,.008)],48)
        turned(g,s.lip,[(.091,.022),(.092,.025),(.087,.029),(.078,.029)],48)
        g.rod(s.seal,-.022*Z,.028*Z,.089,48)
        for j in range(8):
            a = (j+.2)*pi/4
            t = X*cos(a)+Y*sin(a)
            p = .131*t-.01*Z
            g.rod(s.tab,p,p-Z*.008,.008,6)
            p = .119*t-.094*Z
            g.rod(s.silver,p,p+t*.006,.005,6)
        # Strain relief and film over the centre receiver, three tabs to meet
        # the ends of the existing tripod.
        turned(g,s.sleeve,[(.036,.188),(.045,.189),(.046,.196),(.04,.198)],24)
        turned(g,s.black,[(.04,.215),(.046,.218),(.046,.232),(.037,.244)],24)
        g.rod(s.dark,Z*.235,Z*.245,.037,20)
        for j in range(3):
            a = j*tau/3+pi/2
            d = X*cos(a)+Y*sin(a)
            p = .85*r*d+.052*Z
            g.rod(s.seal,p-Z*.006,p+Z*.009,.018,10,.013)
            g.rod(s.lip,p+Z*.007,p+Z*.012,.011,8)
            v = (Z*.219-p).normalized()
            g.rod(s.blade,p-v*.009,p+v*.035,.012,8)
            g.rod(s.silver,p+v*.035,p+v*.043,.0095,8)
        g.flush(name+' rim and feed',mount)


def antenna_seats(s):
    """The same four penetrations as the flight hardware, through the
    sloping sheets on the right. Set the mounting feet on the actual roof,
    then turn the retaining bands normal to the axis of each spar.
    """
    g = Group(s)
    n = Vector((-.762,0,.648)).normalized()
    d = n.cross(Y)
    mountings = (
        (NEAR_SOCKET,(NEAR_TIP-NEAR_SOCKET).normalized(),.146,.064,.045),
        (Vector((-.85,.71,5.844)),Vector((-.68,0,.73)).normalized(),.07,.091,.065),
        (Vector((-1.087,-.824,5.66)),Vector((-.507,.765,.37)).normalized(),.009,.086,.072),
        (Vector((-.846,-.045,5.763)),Vector((-.826,-.016,.293)).normalized(),.132,.112,.086))
    for j,(p,axis,dist,r,h) in enumerate(mountings):
        ctr = p+axis*dist
        g.rod(s.smoke,ctr-n*.019,ctr+n*.009,r*1.22,16,r*1.16)
        g.rod(s.milled,ctr+n*.006,ctr+n*.018,r*1.15,16,r*1.07)
        cover_gland(g,ctr+.011*n,axis,r,h,.844*j,s.line if j in (1,2) else s.sleeve)
        for i in range(4):
            ang = i*pi*.5+.51*j
            stud = ctr+r*1.009*(cos(ang)*d+sin(ang)*Y)+.015*n
            g.rod(s.dark,stud,stud+n*.012,.01,6,.008)
        if j==0:
            # Short bare gland at the fixed end of the flexible mast.
            q = ctr + axis*h
            g.rod(s.sleeve,q-.006*axis,q+.014*axis,.029,14,.019)
            g.rod(s.tab,q+.014*axis,q+.025*axis,.019,12,.015)
        if j==1:
            # A turned-over flap in the VHF mast's insulating sleeve.
            strips = []
            for k in range(17):
                w = k/16
                mid = p+axis*(.15+w*.247)
                row = []
                for i in range(21):
                    z = tau*i/21
                    r1 = .057+.004*sin(z*5-.78*k)+.003*sin(z*8+k*.84)
                    row.append(mid+r1*(Y*cos(z)+d*sin(z))+.009*sin(z*4-.47*k)*axis)
                strips.append(row)
            g.skin(s.tape,strips,False,True)
            for k in (1,7,14):
                band = [[v+((v-p)-axis*(v-p).dot(axis)).normalized()*.003 for v in row]
                        for row in strips[k:k+2]]
                g.skin(s.sleeve if k==7 else s.line,band,False,True)
    g.flush('Mast flanges and VHF shield')


def flex_loop(g, hub):
    """Return the feed lead to the back of the elbow. The cable doubles
    back between a pair of swaged guides, with slack for the gimbal."""
    s = g.s
    q = hub+Y*.091-Z*.073
    guide = Vector((-1.539,-.011,6.007))
    u = (q-hub).normalized()
    g.rod(s.dark,q-u*.034,q+u*.008,.039,10,.031)
    g.rod(s.tab,q+u*.005,q+u*.017,.034,12,.027)
    g.rod(s.sleeve,guide-.041*Y,guide+.027*Y,.032,12,.025)
    g.rod(s.seal,guide+.022*Y,guide+.036*Y,.027,12,.02)
    path = spline([guide+.014*Y,guide+.064*Y,(-1.579,.103,5.965),
                   (-1.638,.123,5.937),(-1.707,.107,5.929),q+u*.082,
                   q+u*.024,q+u*.006],4)
    g.tube(s.seal,path,.011,9)
    for a,b,m in ((2,4,s.sleeve),(12,13,s.silver),(21,23,s.line),(24,27,s.black)):
        g.rod(m,path[a],path[b],.0145,10)


def brace_jacket(g,a,b,r):
    """A nickel sleeve gathered into three unequal hand-applied bands.
    Keep it in contact with the original tube at the roots of the folds."""
    s = g.s
    axis = (b-a).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    rng = Random(SEED+382)
    bands = ((.232,.012,.007,s.tape),(.577,.021,-.005,s.line),(.829,.009,.007,s.tape))
    def point_on(t,angle):
        pinch = min(min(1,abs(t-f)/(.029+width)) for f,width,_,_ in bands)
        gather = abs(sin(t*33+2*angle+sin(15*t+angle)))-.45
        ripple = sin(5*angle-10*t)+.72*cos(8*angle+8*t)
        radius = r+.002+pinch**.55*(.0035+.0018*ripple+.0042*gather)
        return a.lerp(b,t)+(radius+rng.uniform(-.0008,.0008))*(u*cos(angle)+v*sin(angle))
    rows = []
    for j in range(46):
        t = .088 + j*.837/45
        rows.append([point_on(t+.004*sin(i*.44+j),tau*i/21) for i in range(21)])
    g.skin(s.nickel,rows,cyclic=True)
    for t,width,slope,mat in bands:
        rows = []
        for k in (-1,0,1):
            row = []
            for j in range(21):
                z = j*tau/21
                y = t + slope*sin(z+.43)+k*(width+.0018*cos(4*z))
                row.append(point_on(y,z)+(u*cos(z)+v*sin(z))*.0027)
            rows.append(row)
        g.skin(mat,rows,cyclic=True)
        for i in (0,-1):
            g.skin(s.sleeve,[rows[i],[x-(x-a-axis*(x-a).dot(axis))*.16
                                      for x in rows[i]]],False,True)
    # Wrench marks on the exposed shoulders of the two couplings.
    for t in (.116,.884):
        p = a.lerp(b,t)
        g.rod(s.dark,p-.027*axis,p+.016*axis,.047,12,.045)
        g.rod(s.sleeve,p-.017*axis,p+.009*axis,.048,12)
        g.rod(s.milled,p+.009*axis,p+.016*axis,.046,12,.044)
        edge=[]
        for j in range(19):
            z = 2.5+j*.144+.57*t
            d = u*cos(z)+v*sin(z)
            edge.append([p+d*.0483+axis*(k+.002*sin(7*z)) for k in (-.014,-.004)])
        g.skin(s.tab,edge)


def communications_post(s):
    """Taped mast and brace run into a cuffed azimuth gear. The short bent
    service line clears the reflector on both axes.
    """
    g = Group(s)
    p = Vector((-1.672,-.061,6.056))
    for name in ('S-band mast','S-band brace'):
        o = s.seed[name][0]
        axis = o.rotation_quaternion @ Z
        lo,hi = min(v.co.z for v in o.data.vertices),max(v.co.z for v in o.data.vertices)
        a,b = o.location+lo*axis,o.location+hi*axis
        r = max(v.co.x for v in o.data.vertices)
        if name=='S-band brace':
            brace_jacket(g,a,b,r)
        else:
            for w,thickness,mat in ((.19,.023,s.tab),(.267,.013,s.tape),(.61,.018,s.line),
                                    (.842,.014,s.tape),(.968,.043,s.sleeve)):
                c = a.lerp(b,w)
                g.rod(mat,c-thickness*axis,c+thickness*axis,r*1.068,16,r*1.11)
        g.rod(s.smoke,b-axis*.072,b+axis*.012,r*1.16,14,r*1.13)
    # Elbow in the reference turns about Y, with seven fine cooling lands.
    s.replace('Elbow band')
    axis = s.seed['Steerable S-band'][0].rotation_euler.to_matrix() @ Z
    elbow = s.seed['S-band elbow'][0]
    elbow.location -= .055*axis
    hub = elbow.location.copy()
    for j in range(7):
        c = hub+Y*(j-3)*.021
        g.rod(s.blade,c-Y*.004,c+Y*.004,.129,28)
        g.rod(s.lip if j%3 else s.silver,c-Y*.003,c+Y*.003,.131,28)
    for axis in (Y,-Y):
        q = hub+.083*axis
        g.rod(s.seal,q-.002*axis,q+.008*axis,.113,28)
        g.rod(s.silver,q+.007*axis,q+.012*axis,.09,24,.085)
        g.rod(s.dark,q+.012*axis,q+.029*axis,.055,18,.05)
        g.rod(s.lip,q+.028*axis,q+.034*axis,.024,8)
        for i in range(6):
            d = X*sin(i*pi/3+.132)+Z*cos(i*pi/3+.132)
            q0 = q+d*.071
            g.rod(s.dark,q0+.012*axis,q0+.019*axis,.008,6)
    # Small tiled heat shield on the post, with staggered seams.
    e = Vector((-.942,0,.334)).normalized()
    f = -Y
    normal = e.cross(f).normalized()
    # The exposed side of the saddle faces down outboard.
    normal.negate()
    ctr = p-.14*e+.103*normal+.019*Y
    a,b,c,d = [ctr+e*x+f*y for x,y in ((-.085,-.091),(.085,-.091),(.085,.091),(-.085,.091))]
    g.skin(s.blade,[[a,b,c,d],[v+.012*normal for v in (a,b,c,d)]],False,True)
    g.plate(s.seal,[v+.011*normal for v in (a,b,c,d)])
    g.plate(s.silver,[a,d,c,b])
    for j in range(3):
        for i in range(4):
            center = ctr+e*(j-1)*.055+f*(i-1.5)*.044+normal*.014
            # Small mismatches in the tiles as the post turns away.
            tile = [center+e*x+f*y+normal*(x*.083*sin(3*i+j)+y*.064*cos(i-4*j))
                    for x,y in ((-.026,-.02),(-.026,.02),(.026,.02),(.026,-.02))]
            g.skin(s.blade,[[v-normal*.0035 for v in tile],tile],False,True)
            g.plate(s.aerial if i!=2 or j else s.silver,tile)
    g.rod(s.sleeve,ctr-normal*.007,p-e*.14,.037,12)
    g.rod(s.seal,ctr-normal*.008,ctr-normal*.002,.057,14)
    # Short boot and service loop, held to the lower side of the mast.
    path = spline(((-1.338,-.105,5.914),(-1.419,-.128,5.92),
                   (-1.58,-.166,5.926),(-1.692,-.198,5.954),
                   (-1.764,-.213,6.001),hub-.085*Y-.028*Z),5)
    g.tube(s.seal,path,.009,9)
    for a,b in ((1,3),(22,24)):
        g.rod(s.sleeve,path[a],path[b],.014,12)
    flex_loop(g,hub)
    g.flush('Steerable elbow, thermal tiles and flex')


def near_antenna(s):
    """Elastic mast, rigid wire basket. The slope at the end of a cantilever
    under tip load is 3/2 times deflection/span. Key that transform and the
    actual bent shaft at half-frame spacing. Neither dish is on this pivot.
    """
    span = NEAR_TIP-NEAR_SOCKET
    axis = span.normalized()
    normal = axis.cross(Y).normalized()
    direction = normal.cross(axis)
    basepoint = NEAR_SOCKET+span*.165
    hinge = NEAR_SOCKET+span*.69
    head = NEAR_SOCKET+span*.905
    free = (hinge-basepoint).length
    offset = (NEAR_TIP-hinge).length
    lever = free/1.5+offset
    pivot = s.k.empty('Omni basket',hinge,parent=s.body)
    pivot.rotation_mode = 'AXIS_ANGLE'
    s.retired.update(o for o in s.seed['Omni stem'] if o.location.x<0)
    # The seed wire ends go to the very tip. They terminate a little lower
    # in the aft flight photograph, leaving a short shiny whip above them.
    for name in ('Omni loop','Omni wire','Omni tip'):
        for o in s.seed[name]:
            if o.type=='CURVE':
                x = o.data.splines[0].points[0].co.x
            else:
                x = o.location.x
            if x>=0: continue
            # The factory may share data with the far aerial. Carry the
            # material on the object through batching at the near pivot.
            o.material_slots[0].link = 'OBJECT'
            o.material_slots[0].material = s.insulator if name=='Omni tip' else s.aerial
            if name=='Omni wire':
                a = o.location*2-NEAR_TIP
                v = head-a
                o.location = (head+a)*.5
                o.rotation_quaternion = v.to_track_quat('Z','Y')
                o.scale.z = v.length/(NEAR_TIP-a).length
            o.parent = pivot
            o.location -= hinge
    # Roll a light aft return along the inside of the cage and its swages.
    g = Group(s)
    h = head-hinge
    side = span.orthogonal().normalized()
    radial = [side*cos(i*tau/12)+axis.cross(side)*sin(i*tau/12) for i in range(12)]
    ring = [h*.424+u*.0599 for u in radial]
    g.tube(s.aerial,ring+[ring[0]],.00275,6)
    g.rod(s.mast,axis*-.002,h,.0105,16,.009)
    g.rod(s.dark,h,NEAR_TIP-hinge,.0064,12,.005)
    g.rod(s.aerial,h-axis*.016,h+axis*.007,.017,12,.016)
    g.rod(s.sleeve,h+axis*.007,h+axis*.016,.0165,14,.011)
    g.rod(s.milled,NEAR_TIP-hinge-axis*.038,NEAR_TIP-hinge-axis*.011,.009,10,.011)
    for p,rad,width in ((axis*.006,.015,.023),(h-.009*axis,.016,.022),
                        (h+.012*axis,.012,.016),(NEAR_TIP-hinge-.021*axis,.009,.016)):
        g.rod(s.lip,p,p+axis*width,rad,12,rad*.84)
    for i in range(0,12,2):
        p = radial[i]*.104
        g.rod(s.milled,p-.008*radial[(i+3)%12],p+.008*radial[(i+3)%12],.0058,7)
        v = (h-p).normalized()
        g.rod(s.sleeve,p-.003*v,p+.026*v,.0053,7,.0042)
    g.flush('Whip and cage swages',pivot)
    # The mast itself is continuous from inside the shield to the cage.
    g = Group(s)
    path = [NEAR_SOCKET]+[basepoint.lerp(hinge,i/MAST_STEPS) for i in range(MAST_STEPS+1)]
    g.tube(s.mast,path,.011,16)
    # Sleeves share the same displacement field as the spar underneath.
    for k,w,r in ((1,.025,.0148),(14,.013,.0125),(19,.024,.0136)):
        g.rod(s.aerial,path[k],path[k]+w*axis,r,14,r*.95)
    mast = g.flush('Inflight aerial flexure')
    mast.shape_key_add(name='Rest')
    bend = mast.shape_key_add(name='First mode')
    bend.slider_min = -1.35
    bend.slider_max = 1.35
    slope = PULSES[0]/lever
    for p in bend.data:
        x = min(1,max(0,(p.co-basepoint).dot(axis)/free))
        p.co += direction*(slope*free/1.5*x*x*(1.5-.5*x))
    for i in range((TRIM[0]-1)*2,(TRIM[1]+26)*2+1):
        frame = i*.5
        delta = sum(impulse*sin(1.23*(frame-f))*exp(-.24*(frame-f))
                    for f,impulse in zip(TRIM,PULSES) if frame>=f)
        if frame==TRIM[1]+26: delta=0.
        angle = delta/lever
        bend.value = delta/PULSES[0]
        bend.keyframe_insert('value',frame=frame)
        pivot.location = hinge+direction*(angle*free/1.5)
        pivot.rotation_axis_angle = (angle,*normal)
        pivot.keyframe_insert('location',frame=frame)
        pivot.keyframe_insert('rotation_axis_angle',index=0,frame=frame)
    # Fixed socket. The first shoulder sits under the sloping roof panel.
    g = Group(s)
    p = NEAR_SOCKET
    for a,b,r,mat in ((.06,.119,.052,s.black),(.112,.134,.043,s.tab),
                      (.135,.152,.025,s.dark),(.147,.161,.018,s.sleeve)):
        g.rod(mat,p+span*a,p+span*b,r,12,r*.82)
    g.flush('Inflight aerial gland')


def vhf(s):
    """Crossed VHF elements, paired arched leads and strain relief. Fixed."""
    g = Group(s)
    for mount in s.seed['VHF mount']:
        axis = mount.rotation_quaternion @ Z
        side = Vector((axis.z,0,-axis.x))
        foot = mount.location-axis*.215
        top = foot+axis*.656
        for a,b,r,mat in ((.073,.143,.064,s.smoke),(.136,.16,.061,s.rim),
                         (.29,.306,.054,s.tape),(.394,.442,.057,s.sleeve),
                         (.443,.461,.039,s.seal),(.463,.592,.033,s.black),
                         (.591,.628,.035,s.lip),(.63,.665,.031,s.tab),
                         (.665,.695,.019,s.dark)):
            g.rod(mat,foot+a*axis,foot+b*axis,r,14)
        for j,v in enumerate((side,Y)):
            u = top+(.009+j*.004)*axis
            lead = [u+.114*cos(i*pi/17)*v+(.132+j*.023)*sin(i*pi/17)*axis
                    for i in range(18)]
            g.tube(s.sleeve if j else s.silver,lead,.00355,7)
            for d in (-v,v):
                for a,b,r in ((.03,.087,.010),(.103,.123,.012),(.331,.357,.0085)):
                    g.rod(s.lip,top+a*d,top+b*d,r,10)
                g.rod(s.dark,top+d*.114,top+d*.114+axis*(.016+j*.004),.008,8)
        for d in (-Y,Y):
            p = foot+axis*.353+.035*d
            g.rod(s.silver,p-.033*axis,p+.041*axis,.024,10)
            g.rod(s.line,p+.036*axis,p+.062*axis,.026,10,.016)
    g.flush('VHF leads and collars')


def cheek_lap(s):
    """The narrow black cheek just outboard of the LMP window. Fold the
    outer shield against the original face and tuck it under the front
    boom. The window's chine itself stays in the factory position.
    """
    wall = next(o for o in s.seed['Cheek']
                if o.data.vertices[0].co.x < -1 and len(o.data.vertices)==4)
    a,b,c,d = [v.co.copy() for v in wall.data.vertices]
    n = (b-a).cross(d-a).normalized()
    if n.x>0:n.negate()
    # The lower end of the stamped sheet, below the attachment to the boom.
    p = point(a,b,c,d,.427,.041)
    q = point(a,b,c,d,.452,.949)
    g = Group(s)
    for i,corners in enumerate((
                (point(a,b,c,d,.03,.035),p,q,point(a,b,c,d,.029,.95)),
                (p,point(a,b,c,d,.977,.041),point(a,b,c,d,.99,.949),q))):
        pressed = [v+n*(.024 if i else .017) for v in corners]
        face = shield(s,g,pressed,n,s.smoke if not i else s.black,
                      .007+.005*i,-.008,.009,19,12,(.082,.73) if i else (),i==1,True)
        # Folds return over the blued back of the next shield. Leave two
        # tiny punched flanges in the gap between the dark and light sheets.
        for v in (0,1):
            seam = [face(j/19,v) for j in range(20)]
            toward = (face(.5,.91 if v else .09)-face(.5,v)).normalized()
            g.skin(s.smoke,[[x+toward*u+n*w for u,w in
                         ((.013,-.001),(.006,.004),(-.003,.001),(-.006,-.03))]
                         for x in seam])
            if v==0:
                g.tube(s.blade,seam,.005,8)
            for j in ((2,13) if i else (3,11,17)):
                clip(g,seam[j]+n*.003,n,toward,.031,.041,
                     .151*sin(.87*j+i),s.line if j%3 else s.sleeve)
        end = [face(i,k/12) for k in range(13)]
        g.skin(s.blade,[end,[x-n*.033 for x in end]],False)
        bindings(g,face,((.742,.519,.167,-.016,.023,.11,s.sleeve if i else s.line),))
    # A small dogleg in the wrinkled dark blanket below the boom.
    tri = next(o for o in s.seed['Cheek']
               if o.data.vertices[0].co.x < -1 and len(o.data.vertices)==3)
    u,v,w = [x.co.copy() for x in tri.data.vertices]
    n = (v-u).cross(w-u).normalized()
    if n.x>0: n.negate()
    tab = [p+n*.017 for p in (u.lerp(w,.08),v.lerp(w,.08),v.lerp(w,.79),u.lerp(w,.79))]
    fold = shield(s,g,tab,n,s.black,.012,.008,.007,19,12,(.178,.832),True)
    for z in (.07,.91):
        clip(g,fold(z,.084),n,w-v,.043,.05,.12 if z>.5 else -.04,s.tab)
    g.flush('Outboard cheek laps')


def junctions(s):
    """Retain shared hatch, seal and aperture positions. Bridge the remaining
    gaps at the handholds, front brace ferrules and drogue seat.
    """
    g = Group(s)
    for ob in s.seed['Handhold']:
        sign = 1 if ob.location.x>0 else -1
        for top in (-1,1):
            p = ob.location+Z*top*.091
            # Skin tapers towards the top of the brow.
            depth = .025 if top<0 else .034
            a = p-X*sign*depth
            g.rod(s.silver,a-.01*X*sign,a+.006*X*sign,.022,12)
            g.rod(s.dark,a,p,.015,12)
            g.rod(s.lip,p-.011*Z,p+.011*Z,.019,14)
    for ob in s.seed['Instruction strip']:
        ob.location.y += .00032
    for ob in s.seed['Hatch seal']:
        if len(ob.data.vertices)>8: ob.location.y += .004
    for ob in s.seed['Hinge']:
        c = ob.location-Y*.037-X*.016
        g.rod(s.dark,c-.062*Z,c+.062*Z,.011,12)
        for dz in (-.042,0,.042):
            p = c+Z*dz
            g.rod(s.tab if dz==0 else s.sleeve,p-.017*Z,p+.017*Z,.017,12)
    for ob in s.seed['Front brace']:
        t = ob.rotation_quaternion@Z
        lo,hi = min(v.co.z for v in ob.data.vertices),max(v.co.z for v in ob.data.vertices)
        for p,v in ((ob.location+lo*t,t),(ob.location+hi*t,-t)):
            g.rod(s.sleeve,p-.047*v,p+.027*v,.027,12,.023)
            g.rod(s.lip,p+.023*v,p+.031*v,.024,10)
            g.rod(s.line,p+.034*v,p+.052*v,.019,10)
    z = shared.LM_CAPTURE_Z
    turned(g,s.seal,[(.075,z-.006),(.082,z-.014),(.091,z-.016),
                     (.095,z-.009),(.091,z-.004)],40)
    g.flush('Hatch and drogue attachments')


def consolidate(s):
    """Keep factory pivots, shells and mechanisms, but collect the small
    static hardware under each parent. Don't merge across kinematic joins.
    """
    stations = {
        'Target graduations': ('Index','Target studs','Target truss'),
        'Tunnel hardware': ('Ring fastener','Latch stud','Latch','Capture rib'),
        'Shield flange hardware': ('Roof flange','Roof seam','Cover pins','Seam strip'),
        'Reflector hardware': ('Beacon pin','Reflector studs','Trim','Port'),
        'Front tab sets': ('Face tabs','Face seam','Glazing clips'),
        'Hatch fittings': ('Hatch screws','Hatch fastener','Hatch hub','Chine strip'),
        'Glare rails': ('Rail tabs','Glare shield lip','Glare shield'),
        'Far cheek hardware': ('Bolt','Shroud pins','Tank flange'),
        'Dipole elements': ('Aerial tip','VHF crossed rod'),
        'Cage elements': ('Omni wire',),
        'Port masks': ('Window velvet','Window fillet'),
    }
    for label,names in stations.items():
        stations_by_parent = {}
        for name in names:
            for o in s.seed[name]:
                if o in s.retired or o.type!='MESH' or o.modifiers: continue
                if o.parent not in stations_by_parent:
                    stations_by_parent[o.parent] = Group(s)
                cluster = stations_by_parent[o.parent]
                transform = o.matrix_basis.copy()
                start = cluster.push(transform@v.co for v in o.data.vertices)
                for p in o.data.polygons:
                    cluster.face(o.material_slots[p.material_index].material,
                                 tuple(start+j for j in p.vertices),p.use_smooth)
                s.retired.add(o)
        for parent,g in stations_by_parent.items():
            g.flush(label,parent)


def build():
    with base.package('ASCENT'):
        s = Stage()
        equipment_bay(s)
        equipment_edges(s)
        aft_fittings(s)
        tank(s)
        apron(s)
        struts(s)
        body_sheets(s)
        mounts(s)
        stay_boot(s)
        jet_extensions(s)
        hoods(s)
        near_antenna(s)
        vhf(s)
        reflectors(s)
        communications_post(s)
        antenna_seats(s)
        cheek_lap(s)
        junctions(s)
        consolidate(s)
        s.discard_replaced()
