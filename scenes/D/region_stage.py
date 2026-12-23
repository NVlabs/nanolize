"""Spent S-IVB, D. Details fit shared.saturn('SV') at Saturn stations in m.

The support stays at rest in SIVB.Datum. Only four foil lips flex. The blue on the
plugs and blankets comes from light scattered by LIFE and JET.

The shared assembly is built once before this module runs. Keep the original
upper rim and MOUNTS liner in place. For the S1 reflection tune the blanket
return in insulation_deck(), for the outer barrel see pressed_skirts().
"""
import math
from math import pi, tau, radians, sin, cos, sqrt, exp
import random
import bpy
from mathutils import Vector as V
import base
import shared

SEED = 50603
WEB_COUNT = 12
STRINGERS = 152
FORKS = 4
PODS = 2
CONDUITS = 2
COURSES = 7
ANTENNAS = 8
WEB_LOCKS = (.858,1.035,1.393,1.752,2.103,2.38,2.486)
CABLE_CLAMPS = (6,25,44)
CABLE_TIES = (6,11,18,25,33,38,44)
# Hand-crimped sheet at the outer fold. Signed draw in the direction
# of the pleats. The two returns near the pod take different angles.
PLEATS = {0:-.66, 4:.82, 5:.84, 6:-.32, 7:-.88, 8:-.59, 10:.75}
CLOTH_SECTORS = (4,10)
SHINY_SECTORS = (0,3,6,8)
LAPS = ((75.98, -33), (77.21, -11.9), (78.44, -53.8), (79.67, -71), (80.90, -18.8))
HOOP_RISE = (.009,.008,.009,.0085,.006)
SPRAY_BATCHES = (.821,.738,.862,.764,.885,.803)
# Paired recessed slots between the pressings on the forward skirt.
SKIRT_SLOTS = (STRINGERS-11, STRINGERS-10, 65, 66)
SHEET_LAPS = (6,25,44,63,82,101,120,139)
# Lengths of the outer covers which can be lifted without taking off
# the complete cable chase. The final one is split at the forward flange.
RACE_LIDS = ((75.568,77.161),(79.180,80.860),(80.969,81.891),(82.038,82.659))
RACE_ANCHORS = (77.21,79.67,81.96)
REPAIRS = ((-8, 80.58, .34, .46), (-62, 78.88, .25, .36), (-30.6, 75.55, .29, .225))
# Angle, station, width, height. Two cooler, replacement doors.
DOORS = ((-20, 85.21, .38, .48), (-83, 83.94, .29, .35), (107, 85.25, .63, .55),
         (76, 84.37, .19, .38), (144, 85.35, .27, .28), (-144, 85.20, .42, .38))
PORTS = ((-34, 85.29, .125), (4.3, 84.08, .090), (83, 85.25, .134), (-103, 83.81, .09))
CORNERS = (0, 1, 4, 5, 6, 7)
INSULATION_JOINS = (1, 3, 6, 7, 11)
# Each split outer blanket is laced over a narrow reinforcement. Index,
# fractional width of the left piece and the three radial pin locations.
SPLIT_GORES = {1: (.56, (1.69, 2.15, 2.48)), 4: (.41, (1.62, 2.07, 2.45)),
               11: (.353, (1.67, 2.14)),
               7: (.60, (1.67, 2.11, 2.51)), 10: (.367, (1.64, 2.04, 2.47))}
# The blanket surfaces behind the pump and in the umbra need few loops.
GORE_GRID = {4:(14,28), 5:(17,34), 6:(17,34), 7:(18,33), 8:(14,25),
             10:(40,68), 11:(39,59)}
SKIRT = 72.691
TAIL = 70.955
R = base.R_STAGE
CONE_SLOPE = 1.770 / (2.77-.624)


def polar(a, r, z, dy=0):
    return V((r*cos(a)-dy*sin(a), r*sin(a)+dy*cos(a), z))


def child(name, i):
    return base.part(name + ('.%03d' % i if i else ''))


class Stage:
    def __init__(self):
        self.p = base.part('SIVB.Datum')
        self.k = shared._Kit('STAGE_Trim')
        self.k.collection = base.collection('STAGE')
        self.rng = random.Random(SEED)
        mat = self.k.mat
        self.dural = mat('Burnished edges',shared.DURAL,.81,.32,noise=8,bump=.0005)
        self.cadmium = mat('Lock plating','AEA388',.73,.38,noise=17,bump=.0003)
        self.shield = mat('Shield','787472',.67,.46,noise=13,bump=.0025)
        self.titanium = mat('Oxidized alloy','756B61',.71,.44,noise=8,bump=.001)
        self.char = mat('Cavity','191818',.24,.59)
        self.seal = mat('Rubber','45423F',.18,.52)
        self.burnished = mat('Nozzle oxide','8E7963',.77,.36,noise=15,bump=.0006)
        self.pale = mat('Enamel fairings','D9D7CD',.14,.42,noise=5,bump=.0004)
        self.patch = mat('Seal coat','DCD9CF',.05,.59,noise=9,bump=.0003)
        self.gray = mat('Anodized','969794',.59,.42)
        self.black = mat('Black enamel',shared.CARBON,.07,.46,noise=5,bump=.0006)
        self.spare = mat('Touch up','111315',.055,.545,noise=9,bump=.0004)

    def obj(self, name, verts, faces, material, parent=None, smooth=False):
        return self.k.mesh(name, verts, faces, material, parent or self.p, smooth)

    def turn(self, name, profile, mat, n=96, loc=(0,0,0), axis=(0,0,1), parent=None, smooth=False):
        """Profile points in (radius, z). Increasing z for outside walls."""
        vv = [(r*cos(tau*i/n), r*sin(tau*i/n), z) for r,z in profile for i in range(n)]
        ff = [(i+j,i+(j+1)%n,i+(j+1)%n+n,i+j+n)
              for i in range(0,len(vv)-n,n) for j in range(n)]
        ob = self.obj(name, vv, ff, mat, parent, smooth)
        ob.location = loc
        ob.rotation_mode = 'QUATERNION'
        ob.rotation_quaternion = V(axis).to_track_quat('Z','Y')
        return ob

    def tab(self, name, angle, r, z, w, h, d, mat, bevel=.003, dy=0):
        return self.k.box(name, polar(angle,r,z,dy), (d,w,h), mat, self.p, (0,0,angle), bevel)

    def bolts(self, name, a, r, z, sockets, mat, size=.012):
        vv, ff = [], []
        for y,dz in sockets:
            i = len(vv)
            phase = self.rng.uniform(0,pi/3)
            for depth in (-.006,.008):
                for j in range(6):
                    t = tau*j/6+phase
                    vv.append(polar(a, r+depth, z+dz+size*sin(t), y+size*cos(t)))
            ff.extend((i+j,i+(j+1)%6,i+6+(j+1)%6,i+6+j) for j in range(6))
            ff.append(tuple(range(i+6,i+12)))
        return self.obj(name,vv,ff,mat)


def quilt_mat(s, name, color, metal, rough, amplitude):
    """Use the same CC0 wrinkle height scan as the ascent/descent blankets.
    A separate UV cut per gore keeps folds in metres on the inclined surface.
    """
    mat = s.k.mat(name,color,metal,rough,noise=4.8)
    image = bpy.data.images.get('FOIL_LM.acg_foil002.disp.jpg')
    if image is None:  # in case the LM itself gets replaced before integration
        image = bpy.data.images.load(__import__('os').environ['C2V_ASSETS']+'/pbr/acg_foil002/disp.jpg',
                                     check_existing=False)
        image.name = 'STAGE_FoilHeight'
        image.colorspace_settings.name = 'Non-Color'
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    tex = nodes.new('ShaderNodeTexImage')
    tex.location = (-750,-290)
    tex.image = image
    bump = nodes.new('ShaderNodeBump')
    bump.location = (-355,-250)
    bump.inputs['Strength'].default_value = .81
    bump.inputs['Distance'].default_value = amplitude
    link(tex.outputs['Color'],bump.inputs['Height'])
    link(bump.outputs['Normal'], nodes.get('Principled BSDF').inputs['Normal'])
    return mat


def lay_uv(ob, uv):
    me = ob.data
    layer = me.uv_layers.new(name='STAGE_Unrolled')
    layer.data.foreach_set('uv',[val for f in me.polygons for i in f.vertices for val in uv[i]])


class Hardware:
    """Batch small spun parts at arbitrary angles, with integral chamfers."""
    def __init__(self):
        self.verts, self.faces, self.slots, self.idx = [], [], [], []

    def spin(self, p, axis, n, profile, mat, cap=False, phase=0):
        if mat not in self.slots:
            self.slots.append(mat)
        slot = self.slots.index(mat)
        p, normal = V(p), V(axis).normalized()
        u = normal.orthogonal().normalized()
        v = normal.cross(u)
        rim = [u*cos(tau*j/n+phase)+v*sin(tau*j/n+phase) for j in range(n)]
        for k,(r,h) in enumerate(profile):
            a = len(self.verts)
            self.verts.extend(p+normal*h+x*r for x in rim)
            if k:
                self.faces.extend((a-n+j,a-n+(j+1)%n,a+(j+1)%n,a+j) for j in range(n))
                self.idx.extend([slot]*n)
        if cap:
            self.faces.append(tuple(range(a,a+n)))
            self.idx.append(slot)

    def nut(self, s, p, axis, r, washer=True):
        if washer:
            self.spin(p,axis,8, [(1.47*r,-.39*r),(1.47*r,.22*r),(1.26*r,.27*r)],
                      s.titanium,True)
        shade = s.dural if s.rng.random()<.73 else s.cadmium
        self.spin(p,axis,6,[(r,.04*r),(r,.84*r),(.81*r,.96*r)],shade,True,s.rng.random())

    def mesh(self,s,name,parent=None):
        ob = s.obj(name, self.verts, self.faces, self.slots[0], parent)
        for m in self.slots[1:]:
            ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',self.idx)
        return ob


def cone(r,drop=0):
    return TAIL + (r-.624)*CONE_SLOPE - drop


def thrust_frame(s):
    """Retain structural frustum. Replace round stock with twelve tapered webs."""
    cone_mesh = base.part('Thrust cone').data
    cone_mesh.materials[0] = s.shield
    # Keep the factory conical skin. Recess the solid end cap above the
    # fitting lands along the same generatrix to expose the stepped boss.
    for v in cone_mesh.vertices:
        if v.co.z < 0:
            v.co.xy = v.co.xy * (1+.037/(CONE_SLOPE*.624))
            v.co.z += .037
    cone_mesh.update()
    s.turn('Forging',[(.202,TAIL+.011),(.712,TAIL+.011),(.733,TAIL+.015),
                      (.736,TAIL+.083),(.713,TAIL+.096),(.639,TAIL+.10)],s.titanium,72)
    s.turn('Aft return',[(2.54,72.57),(2.59,72.541),(2.629,72.54),(2.67,72.555),
                         (2.715,72.62),(2.752,72.628),(2.781,72.657)],s.titanium,160)
    s.turn('Cut rim',[(3.24,72.693),(3.244,72.634),(3.265,72.622),(3.324,72.622),
                      (3.334,72.636),(3.334,72.718)],s.gray,240)
    # Soft bead-blasted finish on the flat web. Leave a small bright
    # radius at the rolled edge, including on the two sunward struts.
    brush = s.k.mat('Blast finish','797670',.38,.579,noise=18,bump=.00122)
    web_bolts = Hardware()
    for j in range(WEB_COUNT):
        child('Thrust rib',j).hide_render = True
        a = j*tau/WEB_COUNT
        vv,ff = [],[]
        # pressed hat with two feet buried under the quilt binding
        edge = ((.078,-.018),(.078,.025),(.071,.031),(.035,.031),(.029,.084),
                (.036,.087),(.036,.095),(.031,.100),(.026,.100),(.023,.0975))
        section = list(edge)+[(-y,z) for y,z in reversed(edge)]
        n = len(section)
        for i,(r,stretch,height) in enumerate(((.711,1.2,.51),(.81,1,1),(2.52,1,1),(2.707,1.4,1.08))):
            vv.extend(polar(a,r,cone(r,h*height),y*stretch) for y,h in section)
            if i:
                ff.extend((k,k+n,k+n+1,k+1) for k in range((i-1)*n,i*n-1))
        ff.extend((tuple(range(n)),tuple(reversed(range(3*n,4*n)))))
        ob = s.obj('Thrust web %02d'%j,vv,ff,s.titanium)
        ob.data.materials.append(s.shield)
        ob.data.materials.append(s.dural)
        ob.data.materials.append(brush)
        for f in ob.data.polygons:
            t = f.index%(n-1)
            if t in (5,6,12,13):
                f.material_index = 2
            elif t in (7,9,11):
                f.material_index = 3
            elif t in (1,2,8,10,16,17):
                f.material_index = 1
        for r in WEB_LOCKS:
            web_bolts.nut(s, polar(a,r,cone(r,.0975)),polar(a,CONE_SLOPE,-1),.013,washer=j in (0,1,4,5,6,7,10,11))
    web_bolts.mesh(s,'Web locknuts')


def insulation_deck(s):
    """Aft bulkhead with an inward-folded strip around the outside edge.
    These folds can see the receding thrust below the exit. Leave the
    annulus beyond them matte and mostly in the shadow of the skirt."""
    base.part('Aft insulation').data.materials[0] = s.shield
    nickel = quilt_mat(s,'Aft folded metal','D5D5C9',.971,.155,.00285)
    silver = quilt_mat(s,'Exposed backing','E7E6E0',.982,.13,.00104)
    # Mirror-bright inner ply where the soft face folds back on the
    # pressed return. Slow creases remain in the metal itself.
    pressed=quilt_mat(s,'Polished turn','E6E6E1',.939,.082,.00133)
    rough=next(n for n in pressed.node_tree.nodes if n.type=='MAP_RANGE')
    rough.inputs[3].default_value=.051
    rough.inputs[4].default_value=.091
    lips=[]
    grey = quilt_mat(s,'Aft carrier','625C56',.64,.409,.0085)
    s.turn('Binding ring',[(2.714,72.622),(2.806,72.615),(2.814,72.624),
                           (2.824,72.653)],s.gray,192)
    bolts = Hardware()
    for j in range(WEB_COUNT):
        width = tau/WEB_COUNT
        a = width*j
        # Zigzag flange of the bulkhead blanket, laced behind each cleat.
        rows = ((2.765,.643,0),(2.795,.631,.24),(2.821,.621,.92),(2.905,.586,1),
                (2.989,.554,.91),(3.023,.548,.70),(3.046,.559,.44),(3.086,.636,.22),
                (3.145,.642,0),(3.210,.636,0),(3.268,.650,0))
        vv,ff,uv,idx=[],[],[],[]
        # Resolve two oblique creases in the thin silver return.
        if j==4:
            extra=[]
            for row in (2,3):
                p,q=rows[row:row+2]
                extra.extend(tuple(a+(b-a)*t for a,b in zip(p,q)) for t in (0,.25,.5,.75))
            rows=(*rows[:2],*extra,*rows[4:])
        add=len(rows)-11
        n = 82 if j in (4,5,6,10) else (27 if j in (7,8,11) else 15)
        rng = random.Random(SEED+289*j)
        # Each pleat draws in length at the apex of the return, with an
        # uneven pitch, broad brushed face and a short reverse bend.
        count=7 if j%3 else 5
        knots = [0]+[(k+rng.uniform(-.36,.36))/count for k in range(1,count)]+[1]
        lift = [rng.uniform(.006,.019) for k in range(count)]
        level = [rng.uniform(.70,1.10) for k in range(count+1)]
        crease = [rng.uniform(.41,.86) for k in range(count)]
        phase=s.rng.uniform(-pi,pi)
        for i,(r,d,draw) in enumerate(rows):
            for k in range(n+1):
                t=k/n
                b=a+width*t + .012*(1-2*t)
                fold = sin(pi*t)*(.0024*sin(24*t+4*r+phase)+.0021*cos(15*t-17*r+phase)+rng.uniform(-.0009,.0009))
                if j in PLEATS:
                    off = t+.021*sin(t*pi)*sin(17*t+14*r+phase)
                    q = next(k for k in range(count) if off<=knots[k+1])
                    along = (off-knots[q])/(knots[q+1]-knots[q])
                    peak = crease[q]
                    pleat = abs(along-peak)/(peak if along<peak else 1-peak)
                    pressure=level[q]+(level[q+1]-level[q])*along
                    fold += PLEATS[j]*lift[q]*draw*(1-2*pleat)*min(1,11*t,11-11*t)*pressure
                    fold += draw*(r-2.91)*(.028*sin(24*t+phase)+(.045 if j==6 else 0))
                # A short section turned back over itself alongside the shoe.
                # Its axial and circumferential slope face the engine.
                if j in (5,6,10):
                    u=(t-(.31 if j==5 else .67))/.207
                    fold += draw*(.027 if j!=10 else -.018)*(-2*u)*exp(-u*u*1.68)
                # Leave part of the fold flat where it was pressed over
                # the former. The outward crease faces the exhaust flare.
                if j in (5,6):
                    radial, cross, centre = ((-.304,-.13,.312) if j==5 else (-.403,-.103,.65))
                    q=(t-centre)*1.47
                    pad=.586+(r-2.905)*radial+cross*q
                    weight=base.ease((.169-abs(q))/.080)*base.ease((draw-.28)/.60)
                    fold+=weight*(pad-d-fold+.00058*sin(39*q+9*r))
                # The next two turns face the brighter side of the cone
                # of exhaust. Each has a several-cm flat and rolled sides.
                if j==4:
                    for mid,slope,cant in ((.247,-.23,-.135),(.59,-.256,-.162)):
                        arc=(t-mid)*1.45
                        flat=.587+slope*(r-2.905)+cant*arc
                        flat+=-.069*(r-2.905)**2-.022*arc**2+.00014*cos(35*arc+4*r)
                        along=r-2.905
                        bias=.35 if mid>.5 else -.26
                        # Crease and counter-crease, pinched at the turned
                        # edge. The narrow flats fall in between.
                        u=arc+along*bias+.006*sin(32*along+mid)
                        flat+=.0027*exp(-((u+.029)/.018)**2)
                        flat-=.0011*exp(-((u-.071+.51*along)/.022)**2)
                        flat+=.00019*sin(47*arc+22*along)
                        margin=.182+.022*cos(33*along+mid*13)
                        flat+=.00145*exp(-((u+.061+.82*along)/.014)**2)
                        wgt=base.ease((margin-abs(u))/.086)*base.ease((draw-.21)/.62)
                        fold+=wgt*(flat-d-fold)
                z = 72+d+fold
                vv.append(polar(b,r,z))
                uv.append((r*.788+phase+t*.21, t*1.13-.16*r))
                if k and i:
                    u=len(vv)-1
                    ff.append((u-n-2,u-n-1,u,u-1))
                    gloss = j in PLEATS and 2<=i<=6+add
                    back = (j==5 and .19<t<.503 or j==6 and .45<t<.85 or j==10 and .3<t<.54)
                    flat = j==4 and .08<t<.742 and 3<=i<=4+add
                    plate = 4 if flat else (3 if back else 1)
                    idx.append(plate if gloss else (2 if i==9+add else 0))
        ob=s.obj('Aft blanket.%02d'%j,vv,ff,grey,smooth=True)
        for e in ob.data.edges:
            row=e.vertices[0]//(n+1)
            if e.vertices[1]//(n+1)==row and row in (1,2,4+add,6+add,7+add,9+add):
                e.use_edge_sharp = True
        ob.data.materials.append(nickel)
        ob.data.materials.append(s.shield)
        ob.data.materials.append(silver)
        ob.data.materials.append(pressed)
        if j in (4,5,6,10):
            # Only the free fold moves. Pin the cleats and both hems.
            ob.shape_key_add(name='STAGE_Basis')
            ob.data.shape_keys.name='STAGE_Pleated return %02d'%j
            shape=ob.shape_key_add(name='STAGE_Return')
            shape.slider_min=-1.
            for point in shape.data:
                v=point.co
                r=math.hypot(v.x,v.y)
                t=(math.atan2(v.y,v.x)-a)%tau/width
                if 2.79<r<3.09 and .10<t<.9:
                    depth = .0013 if j==4 else .005
                    v.z+=depth*sin(pi*(t-.1)/.8)**2*sin(pi*(r-2.79)/.3)*sin(21*t+phase)
            lips.append((j,shape))
        ob.data.polygons.foreach_set('material_index',idx)
        lay_uv(ob,uv)
        # Flared shoe, two opposing retained studs at its foot.
        prof = [(2.58,72.535),(2.62,72.514),(2.74,72.517),(2.774,72.539),
                (2.922,72.602),(3.173,72.610),(3.211,72.632),(3.21,72.67),(2.636,72.67)]
        vv=[polar(a,r,z,(.088 if r<2.75 else .116)*sign)
            for sign in (-1,1) for r,z in prof]
        q=len(prof)
        ff=[(i,i+q,(i+1)%q+q,(i+1)%q) for i in range(q)]
        ff.extend([tuple(range(q)),tuple(range(q,2*q))[::-1]])
        s.obj('Load foot',vv,ff,s.titanium)
        for side in (-1,1):
            bolts.nut(s,polar(a,3.137,72.608,side*.071),(0,0,-1),.016)
        bolts.nut(s,polar(a,2.692,72.516),(0,0,-1),.021)
    bolts.mesh(s,'Frame anchors')

    @base.on_shot
    def flex(sid):
        for j,shape in lips:
            keys=shape.id_data
            keys.animation_data_clear()
            shape.value=0.
            if sid!='S1':
                continue
            for f in (*range(-1,65),217):
                t=f-base.CUTOFF
                # Engine vibration and a short ring-down of the foil
                # before coasting. Force releases over two frames.
                amp=(.32*sin((1.07+.017*j)*t+j)+.19*cos(2.22*t-.7*j))
                release=base.ease((t+1)/2)
                ring=.73*sin(1.09*t+.85*j)*exp(-max(0,t)*.21)
                shape.value=(amp*(1-release)+ring*release)*(1-base.ease((t-17)/9))
                shape.keyframe_insert('value',frame=f)
            keys.animation_data.action.name='STAGE_Pleat %02d'%j


def bearing_plate(s):
    """Ring pack and the seats of the four forks, above the JET boundary.
    Centre of the angled supply at the mating plane is x=.490, y=0.
    """
    axis = V((0,0,-1))
    # Keep the mounting lands proud of the recessed end cap.
    s.turn('Bearing shoulder',[(.207,TAIL+.018),(.207,TAIL+.005),(.217,TAIL+.002),
                 (.279,TAIL+.002),(.289,TAIL+.011),(.289,TAIL+.020)],s.gray,52)
    s.turn('Seal land',[(.31,TAIL+.012),(.31,TAIL+.002),(.332,TAIL+.002),
                       (.338,TAIL+.007)],s.seal,52)
    s.turn('Outer bead',[(.697,TAIL+.009),(.701,TAIL+.002),(.718,TAIL+.002),
                       (.741,TAIL+.013),(.742,TAIL+.028),(.73,TAIL+.033)],s.gray,128)
    pt = V((.490,0,TAIL))
    s.turn('Feed union',[(.089,.022),(.091,.010),(.099,-.002),(.133,-.002),
                 (.147,.003),(.151,.022)],s.cadmium,32,pt)
    s.turn('Feed gasket',[(.100,.003),(.100,-.003),(.107,-.004),(.109,.003)],s.seal,32,pt)
    burnish = s.k.mat('Lapped stainless','D3D4CD',.85,.231,noise=11,bump=.00041)
    s.turn('Bright cut',[(.143,.007),(.149,.001),(.154,.000),(.157,.002),
                          (.159,.006),(.163,.011),(.163,.018)],burnish,40,pt,smooth=True)
    s.turn('Machined seat',[(.281,TAIL+.008),(.285,TAIL+.003),(.291,TAIL+.002),
                 (.302,TAIL+.006),(.304,TAIL+.014)],burnish,56,smooth=True)
    studs = Hardware()
    for j in range(FORKS):
        b = j*pi/2+pi/4
        p = polar(b,.63,TAIL)
        s.turn('Fork lands',[(.065,.014),(.067,-.001),(.073,-.002),(.103,-.002),
                    (.119,.009),(.114,.030)],s.dural,20,p)
        # A dished keeper just outside the J-2 foot, with its own
        # captive flange nut. The four trunnions load the inner plate.
        land=polar(b,.656,TAIL+.005)
        studs.spin(land,axis,16,[(.041,-.014),(.041,.004),(.032,.009)],s.titanium,True)
        studs.nut(s,land+axis*.009,axis,.023,False)
        for side in (-1,1):
            studs.nut(s,polar(b,.653,TAIL+.010,.137*side),axis,.014)
    for j in range(24):
        studs.nut(s,polar(tau*(j+.5)/24,.257,TAIL+.003),axis,.007,False)
    for j in range(8):
        studs.spin(pt+polar(tau*j/8,.124,0),axis,6,
                   [(.009,.0005),(.009,.0034),(.007,.0047)],burnish,True,phase=j*.47)
    studs.mesh(s,'Seat studs')


def loom(s):
    """Retained instrumentation on the thrust frame. A pair of jacketed
    runs over three webs, with formed bends into both end sockets. All
    vectors refer to the frame, not to the gimbal or its moving services.
    """
    jacket = s.k.mat('Braided sleeve','B4B3A8',.68,.351,noise=81,bump=.00104)
    braid = s.k.mat('Earth lead','876944',.62,.377,noise=66,bump=.00102)
    twill = s.k.mat('Twill tape','C2BCAE',.12,.55,noise=43,bump=.00064)
    tape = s.k.mat('Cloth ties','403F3B',.23,.58,noise=45,bump=.00041)
    fittings = Hardware()

    def sweep(name, path, radius, material):
        # Follow a cylindrical braid, retaining its local axis at the bends.
        vv,ff = [],[]
        n = 10
        for i,pt in enumerate(path):
            tangent = (path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
            normal = V((pt.x,pt.y,-math.hypot(pt.x,pt.y)/CONE_SLOPE)).normalized()
            lateral = tangent.cross(normal).normalized()
            up = lateral.cross(tangent)
            vv.extend(pt+radius*(cos(tau*j/n)*up+sin(tau*j/n)*lateral) for j in range(n))
            if i:
                a = n*(i-1)
                ff.extend((a+j,a+(j+1)%n,a+n+(j+1)%n,a+n+j) for j in range(n))
        s.obj(name,vv,ff,material,smooth=True)

    for side in (0,1):
        offset = pi*side
        for index, (dr,thick) in enumerate(((-.024,.019),(.017,.012))):
            path=[]
            for i in range(-25,26):
                u = i/19
                a = u*pi/6 + offset
                x = .5+.5*u
                r = (1.719-.33*x+.065*sin(pi*x*1.3) if not side
                     else 1.884+.28*x-.064*sin(pi*x*1.42))
                r += dr + .008*sin(pi*u*2.4+index)
                t = .099+1.31*thick+.013
                t += (.026+.022*side)*sin(pi*u)**2 + .006*sin(3*pi*u+index)
                if abs(i)>21:
                    t -= (.018,.039,.059,.082)[abs(i)-22]
                path.append(polar(a,r,cone(r,t)))
            sweep('Signal loom',path,thick,jacket if index==0 else tape)
            for i in (0,1):
                pt = path[0 if not i else -1]
                norm = V((pt.x,pt.y,-math.hypot(pt.x,pt.y)/CONE_SLOPE)).normalized()
                fittings.spin(pt,norm,12,[(thick*1.75,-.059),(thick*1.75,.019),
                               (thick*1.44,.027),(thick*1.35,.048)],s.titanium,True)
                if index==0:
                    # Junction box under the two glands. Local X normal to
                    # the shield, Y along hoop, Z towards the outer rim.
                    b = math.atan2(pt.y,pt.x)
                    rc = math.hypot(pt.x,pt.y)+.019
                    mid = polar(b,rc,cone(rc,.034))
                    tangent = polar(b,1,CONE_SLOPE).normalized()
                    across = polar(b+pi/2,1,0)
                    rot = (0,math.atan(1/CONE_SLOPE),b)
                    s.k.box('Loom terminal',mid,(.060,.140,.214),s.titanium,s.p,rot,.012)
                    s.k.box('Terminal cap',mid+norm*.030,(.008,.117,.192),s.shield,s.p,rot,.003)
                    # Flexible ground connection. Return a short tinned
                    # braid from the junction case to the adjacent frame.
                    if not side and not i:
                        start=mid+norm*.037+tangent*.072+across*.040
                        anchor=polar(-pi/6,2.103,cone(2.103,.103))
                        h1=start+norm*.109+tangent*.222-across*.052
                        h2=anchor+norm*.062-tangent*.13-across*.171
                        wire=[]
                        for m in range(19):
                            u=m/18.
                            wire.append(start*(1-u)**3+3*h1*u*(1-u)**2+
                                        3*h2*u*u*(1-u)+anchor*u**3)
                        sweep('Bond jumper',wire,.0105,braid)
                        for endpoint,direction in ((start,wire[1]-start),(anchor,wire[-2]-anchor)):
                            fittings.spin(endpoint,direction,10,[(.015,-.007),(.015,.043),
                                      (.012,.050)],s.gray,True)
                            fittings.spin(endpoint,direction,10,[(.014,.021),(.016,.023),
                                      (.016,.032),(.014,.035)],s.cadmium)
                        # Backing gasket returns underneath the folded cap.
                        s.k.box('Case rim',mid+norm*.018,(.016,.161,.222),s.gray,s.p,rot,.005)
                    for e1,e2 in corners(.085,.153):
                        fittings.nut(s,mid+norm*.033+across*e1+tangent*e2,norm,.009,False)
                fittings.spin(pt,norm,14,[(thick*1.78,.023),(thick*1.73,.030),
                    (thick*1.41,.032),(thick*1.45,.038),(thick*1.22,.042)],s.gray)
                fittings.spin(pt,norm,14,[(thick*1.30,.046),(thick*1.30,.050),
                    (thick*1.2,.052),(thick*.69,.052),(thick*.69,.047)],s.seal)
                # Compression gland aligned with the approach of the cable.
                run=(path[1 if not i else -2]-pt).normalized()
                fittings.spin(pt,run,12,[(1.19*thick,.016),(1.41*thick,.028),
                  (1.35*thick,.063),(1.1*thick,.071),(.94*thick,.072)],s.titanium)
                fittings.spin(pt,run,10,[(1.32*thick,.034),(1.48*thick,.037),
                  (1.48*thick,.048),(1.31*thick,.051)],s.cadmium)
            # A few loose ends of binding and the short metal ferrule
            # on the heavier cable. Strap every lead, mark only one.
            if index==0:
                tap=12 if not side else 35
                axis=(path[tap+1]-path[tap-1]).normalized()
                fittings.spin(path[tap],axis,12,[(.018,-.043),(.022,-.038),
                              (.022,.034),(.019,.04)],twill)
                for p in (-.028,.012):
                    fittings.spin(path[tap]+axis*p,axis,12,[(.021,0),(.023,.003),
                                     (.023,.010),(.021,.011)],s.titanium)
                point=path[17] if not side else path[14]
                ax=(path[18]-path[16] if not side else path[15]-path[13]).normalized()
                fittings.spin(point,ax,12,[(.017,-.068),(.025,-.064),(.027,-.058),
                                           (.027,.029),(.022,.033),(.017,.037)],s.titanium)
                for j,z in enumerate((-.052,-.036,.009)):
                    fittings.spin(point+ax*z,ax,12,[(.026,-.002),(.029,.001),(.029,.010),
                                  (.026,.012)],s.cadmium if j==1 else s.dural)
            for i in CABLE_TIES:
                axis = (path[i+1]-path[i-1]).normalized()
                fittings.spin(path[i],axis,10,[(.93*thick,-.016),(thick+.004,-.013),
                          (thick+.004,.013),(.94*thick,.016)],s.dural if i in CABLE_CLAMPS else (twill if side and i in (11,33) else tape))
            if index==0:
                for i in CABLE_CLAMPS:
                    pt = path[i]
                    b = math.atan2(pt.y,pt.x)
                    center = math.hypot(pt.x,pt.y)+.018
                    # strap crosses both leads, returns onto the web
                    s.k.box('Hold down',polar(b,center,cone(center,.166)),(.178,.037,.012),
                             s.gray,s.p,(0,-math.atan(CONE_SLOPE),b),.003)
                    for ends in (-.062,.062):
                        r = center+ends
                        s.k.box('Clip foot',polar(b,r,cone(r,.129)),(.014,.033,.078),
                                 s.titanium,s.p,(0,0,b),.002)
                        fittings.nut(s,polar(b,r,cone(r,.173)),polar(b,CONE_SLOPE,-1),.008)
    fittings.mesh(s,'Loom crimps')


def insulation(s):
    """Metal-faced gores. Pressed edges, seam laps and puckers pulled out of
    the fasteners. Vary the lay of the several pieces, not the structure."""
    scrim = quilt_mat(s,'Aft carbon cloth','645D57',.12,.69,.0017)
    cloth_edge = quilt_mat(s,'Waxed selvage','756C5D',.19,.61,.0014)
    stitch = s.k.mat('Silica cord','ACA38D',.23,.62,noise=37,bump=.00044)
    veil = quilt_mat(s,'Aft nickel cloth','857D76',.74,.436,.0043)
    tape = quilt_mat(s,'Binding tape','A19F94',.78,.37,.0051)
    hem = quilt_mat(s,'Folded binding','47413A',.16,.665,.0035)
    stud = Hardware()
    grommet = Hardware()
    dark = quilt_mat(s,'Ceramic wrap','403A37',.05,.695,.00175)
    # A nap of dark ceramic cloth over the reflective support. Under
    # grazing sunlight the exposed film shines between the stitches.
    nd,link = dark.node_tree.nodes, dark.node_tree.links.new
    pbs = nd.get('Principled BSDF')
    cloth = nd.new('ShaderNodeBsdfDiffuse')
    cloth.location = (30,-310)
    cloth.inputs['Color'].default_value = dark.diffuse_color
    cloth.inputs['Roughness'].default_value = .52
    link(pbs.inputs['Normal'].links[0].from_socket,cloth.inputs['Normal'])
    both = nd.new('ShaderNodeMixShader')
    both.location = (323,30)
    both.inputs[0].default_value = .64
    link(pbs.outputs[0],both.inputs[1])
    link(cloth.outputs[0],both.inputs[2])
    nd.get('Material Output').location = (540,90)
    link(both.outputs[0],nd.get('Material Output').inputs['Surface'])
    for j in range(WEB_COUNT):
        rng = random.Random(SEED+117*j)
        a0 = j*tau/WEB_COUNT
        n,m = GORE_GRID.get(j,(12,24))
        split, pins = SPLIT_GORES.get(j,(0,()))
        mid = round(n*split)
        p = rng.random()*tau
        offset_u, offset_v = rng.random(), rng.random()
        cloth = veil if j in SHINY_SECTORS else (dark if j in CLOTH_SECTORS else scrim)
        # Offset a splice by up to 85 mm. Five joins carry extra diagonal lap.
        splice = 1.39+rng.uniform(-.081,.081)
        skew = rng.choice((-1,1))*rng.uniform(.03,.061) if j in INSULATION_JOINS else .004
        valleys = [(rng.uniform(.84,2.59),rng.uniform(0,1),rng.uniform(-.4,.4),
                    rng.uniform(.009,.019),rng.uniform(.04,.09)) for _ in range(10)]

        def surface(r,v):
            b = a0 + tau*v/WEB_COUNT + .057*(1-2*v)/r
            x = (v-.5)*(tau*r/WEB_COUNT-.114)
            y = (r-.68)*sqrt(1+CONE_SLOPE**2)
            # Distort the field slightly before fitting edge tape.
            e = min(v,1-v)*(r*tau/WEB_COUNT-.114)
            ds = r-splice-skew*(v-.5)
            sag = min(1, max(0, e/.079),max(0,(r-.711)/.110),max(0,(2.695-r)/.097))
            center = sin(12*y+5*x+p)*sin(13*x-3*y+p)*.003
            center += .002*cos(23*x+2*y+p)*cos(5*y+p)
            for rc,vc,t,amp,span in valleys:
                # narrow diagonal folds widen and flatten as they leave a seam
                d = r-rc-t*(v-vc)
                center += .73*amp*exp(-(d/span)**2-((v-vc)/.38)**2)
            center += .007*exp(-((abs(ds)-.063)/.043)**2)*sin(32*v+p)
            depth = .010+sag*(.021+center)*(.22+.78*(1-exp(-(ds/.055)**2)))
            return b,depth,x,y

        def lap(r):
            bias = (.235*(r-1.98) if j==11 else 0)
            return split+bias+.009*sin(7*r+p)+.003*sin(18*r)

        vv,ff,uv,idx = [], [], [], []
        # extra rows define the hem and its little turned-under edge
        for i in range(m+1):
            for h in range(n+1):
                v = h/n
                sp = splice+skew*(v-.5)+.004*sin(8*v+p)
                d = i-round(.39*m)
                if d<-1:
                    r = .711+(sp-.052-.711)*i/(round(.39*m)-2)
                elif d<=2:
                    r = sp+(-.028,-.021,.020,.025)[d+1]
                else:
                    r = sp+.053+(2.695-sp-.053)*(d-3)/(m-round(.39*m)-3)
                if pins:
                    # Redistribute the cut mesh across the tape so the binding
                    # stays the same physical width all the way up the cone.
                    w = r*tau/WEB_COUNT-.114
                    half = (.018+.0016*sin(31*r+p))/w
                    c = lap(r)
                    if h<mid-1:
                        v = (c-half)*h/(mid-1)
                    elif h>mid+1:
                        v = 1-(1-c-half)*(n-h)/(n-mid-1)
                    else:
                        v = c+(h-mid)*half
                b,depth,x,y = surface(r,v)
                if pins and d>1:
                    # Blanket draws in to the stay, with the hem returning on
                    # one side. Short creases radiate from the metal eyelets.
                    u=(v-c)*w
                    depth -= .016*exp(-(u/.066)**2)
                    # Stiff tape and intermittent draw lines on either side,
                    # especially visible between the two sunlit webs.
                    if j in (10,11):
                        depth += .0038*sin(57*r-9*abs(u)+p)*exp(-(u/.083)**2)
                        depth += .009*exp(-((abs(u)-.06)/.033)**2)*(.67+.33*cos(26*r+p))
                    for rc in pins:
                        dy = r-rc
                        depth -= .008*exp(-(dy/.048)**2-(u/.064)**2)
                        for k in (-.55,.26,.77):
                            d1 = dy-u*(k+.14*sin(12*rc+k))
                            depth += .023*exp(-(d1/(.021+.12*abs(u)))**2-(u/.184)**2)*(1-exp(-(u/.046)**2))
                    if h==mid-1:
                        depth += .006+.002*sin(55*r+p)
                    if h==mid:
                        depth += .005+.0024*cos(40*r+p)
                        count=m-round(.39*m)-3
                        if any(round(count*(rc-sp-.053)/(2.695-sp-.053))==d-3 for rc in pins):
                            # Flared washer, recessed centre and a plated stem.
                            depth=max(.007,depth)
                            pt=polar(b,r,cone(r,depth))
                            axis=polar(b,CONE_SLOPE,-1)
                            grommet.spin(pt,axis,12,[(.030,-.010),(.030,.005),(.027,.008),
                                          (.014,.008),(.012,.006)],s.titanium,True)
                            grommet.spin(pt,axis,8,[(.010,.004),(.010,.013),(.008,.015)],s.cadmium,True)
                    depth = max(.005,depth)
                if d in (0,1):
                    depth += .006+.001*sin(23*v+p)
                if h in (1,n-1):
                    depth += .004
                vv.append(polar(b, r, cone(r,depth)))
                # Unroll each cut and vary its angle on the stock.
                uv.append((offset_u+(x+.088*y)/1.04,offset_v+(y-.107*x)/(1.16+.066*cos(p))))
                if i and h:
                    k = len(vv)-1
                    ff.append((k-n-2,k-n-1,k,k-1))
                    if d in (0,1,2) or h in (1,n):
                        idx.append(1)
                    elif pins and d>2 and h in (mid,mid+1):
                        idx.append(3)
                    elif d==3 and j in INSULATION_JOINS:
                        idx.append(2)
                    else:
                        idx.append(0)
        ob = s.obj('Blanket.%02d'%j,vv,ff,cloth,smooth=True)
        ob.data.materials.append(tape)
        ob.data.materials.append(s.titanium)
        ob.data.materials.append(hem if j!=10 else cloth_edge)
        ob.data.polygons.foreach_set('material_index',idx)
        lay_uv(ob,uv)
        if j in (10,11):
            # Retain the overlap with a short herringbone run. Interpolate
            # on the actual cut edges, leaving the eyelets unobstructed.
            vv2,ff2=[],[]
            for row in range(round(.39*m)+4,m-1):
                x=row*(n+1)+mid
                left,right=vv[x-1],vv[x+1]
                r=math.hypot(left.x,left.y)
                if not 1.54<r<2.48 or any(abs(r-rc)<.057 for rc in pins):
                    continue
                if row%2:
                    left,right=right,left
                if j==11 and r>2.27:
                    continue
                end=right.lerp(vv[x+(1 if row%2==0 else -1)+n+1],
                               .64+.176*sin(7.1*row+2*j))
                tip=left.lerp(end,.49)
                tip.z=min(tip.z,vv[x].z+(end.z-left.z)*.5)-.0016+.0007*cos(row*3.84)
                axis=(end-left).normalized()
                up=polar(a0+.19,CONE_SLOPE,-1).normalized()
                normal=axis.cross(up).normalized()
                root=len(vv2)
                for pos,rad in ((left,.0016),(tip,.0018),(end,.0016)):
                    vv2.extend(pos+rad*(cos(d)*normal+sin(d)*up) for d in (0,pi/2,pi,3*pi/2))
                for h in range(2):
                    k=root+h*4
                    ff2.extend((k+l,k+4+l,k+4+(l+1)%4,k+(l+1)%4) for l in range(4))
            if vv2:
                s.obj('Lacing',vv2,ff2,stitch,smooth=True)
        for v in (.115,.5,.885):
            r = splice+skew*(v-.5)+.004*sin(8*v+p)
            b,depth,*_ = surface(r,v)
            stud.nut(s,polar(b,r,cone(r,depth+.007)),polar(b,CONE_SLOPE,-1),.012)
    stud.mesh(s,'Blanket studs')
    grommet.mesh(s,'Binding eyelets')


def pod_shape(s,pod):
    """Ruled APS fairing. The leading cap contracts against the skirt, the
    aft end is flatter and takes the axial jet. Keep the shared pivot and
    approximately the same dimensions as the stowed box."""
    for ob in pod.children:
        if ob.name.startswith(('STAGE_Jet','STAGE_Settling jet','STAGE_APS ')):
            ob.hide_render = True
    # One half from skin to the crown, with a rolled corner facing outboard
    edge = [(-.057,.373),(.034,.394),(.119,.394),(.350,.389),(.407,.376),
            (.452,.355),(.487,.322),(.513,.286),(.528,.247),(.534,.211)]
    contour = [(x,-y) for x,y in edge]+list(reversed(edge))
    # z, x and y scales. Negative x tucks into the carrier.
    sections = [(-.920,.83,.815),(-.915,.88,.855),(-.90,.924,.906),
                (-.868,.967,.958),(-.839,.990,.985),(-.806,1,1),(-.790,1,1),
                (-.782,.988,.988),(-.773,.988,.988),(-.767,1,1),
                (-.565,1,1),(.463,1,1),(.55,.998,.992),
                (.592,.99,.986),(.598,.973,.97),(.610,.973,.97),
                (.616,.986,.98),(.662,.962,.97),(.788,.78,.86),
                (.862,.623,.735),(.902,.514,.638),(.919,.443,.587),
                (.924,.398,.56)]
    vv,ff,slots=[],[],[]
    n = len(contour)
    for i,(z,sx,sy) in enumerate(sections):
        for x,y in contour:
            # leading end rolls down to the inner mounting rail
            vv.append((x*sx + ((1-sx)*.135 if z<0 else 0), y*sy, z))
        if i:
            a=(i-1)*n
            for j in range(n):
                ff.append((a+j,a+(j+1)%n,a+n+(j+1)%n,a+n+j))
                slots.append(1 if i in (7,8,14,15) else (2 if i<7 or i>=16 else 0))
    ff.append(tuple(range(n-1,-1,-1)))
    ff.append(tuple(range(len(vv)-n,len(vv))))
    slots.extend([2,2])
    shroud=s.obj('APS shroud',vv,ff,s.pale,pod)
    shroud.data.materials.append(s.gray)
    shroud.data.materials.append(s.patch)
    shroud.data.polygons.foreach_set('material_index',slots)
    # Smooth the rounded portions while keeping the shoulders machined.
    shroud.data.polygons.foreach_set('use_smooth',
        [m!=1 and (i%n not in (9,19)) for i,m in enumerate(slots[:-2])]+[False]*2)
    for side in (-1,1):
        s.k.box('APS mounting strip',(-.011,side*.383,-.012),(.073,.093,1.615),s.pale,pod,bevel=.012)
        for dz in (-.538,.437):
            s.k.box('APS dog',(.046,side*.401,dz),(.085,.095,.108),s.gray,pod,bevel=.012)
    s.k.box('Shroud seal',(.524,0,-.071),(.036,.487,1.27),s.gray,pod,bevel=.017)
    s.k.box('Crown plate',(.539,0,-.071),(.02,.463,1.245),s.patch,pod,bevel=.009)
    hardware = Hardware()
    for side in (-1,1):
        for z in (-.630,-.184,.071,.478):
            hardware.spin((.548,side*.199,z),(1,0,0),8,[(.011,-.002),(.010,.006)],s.titanium,True)
        s.k.box('Cap catch',(.062,side*.152,.922),(.104,.061,.024),s.gray,pod,bevel=.009)
        s.k.box('Catch key',(.063,side*.152,.937),(.033,.018,.009),s.titanium,pod,bevel=.004)
    s.k.box('Nose clip',(.243,0,.876),(.093,.14,.047),s.pale,pod,(0,1.03,0),bevel=.012)
    hardware.mesh(s,'APS locks',pod)


def pucker(s,pod,side,mat):
    """A little bunched foil at each foot where the shoe closes on the mask."""
    vv,ff,uv=[],[],[]
    n,m=9,12
    phase = s.rng.random()*tau
    for j in range(m+1):
        t=j/m
        z=-.792+.34*t
        for i in range(n+1):
            u=i/n
            x=-.032+.214*u
            d = sin(pi*u)*sin(pi*t)
            q = .031+.010*sin(phase+t*21+u*6)+.006*sin(25*u-t*8)
            y = side*(.393+.038*sin(pi*u)+d*q+.002*s.rng.normalvariate(0,1))
            vv.append((x,y,z))
            uv.append((x+side*.324,z+.275*phase))
            if i and j:
                k=len(vv)-1
                ff.append((k-n-2,k-n-1,k,k-1)[::-side])
    ob=s.obj('Pod foil cheek',vv,ff,mat,pod,True)
    lay_uv(ob,uv)


def heat_pad(s,pod):
    """Plate under the APS settling jet. Its folded return seats through the
    paint of the end cap, leaving just the edge and four captive screws."""
    vv,ff=[],[]
    outline=((.050,-.135),(.107,-.212),(.343,-.212),(.431,-.130),
             (.431,.130),(.343,.212),(.107,.212),(.050,.135))
    for k,(z,factor) in enumerate(((-.914,1),(-.923,1),(-.927,.973))):
        vv.extend((.244+(x-.244)*factor,y*factor,z) for x,y in outline)
        if k:
            i=(k-1)*8
            ff.extend((i+j,i+j+8,i+8+(j+1)%8,i+(j+1)%8) for j in range(8))
    ff.append(tuple(range(23,15,-1)))
    pad=s.obj('APS doubler',vv,ff,s.pale,pod)
    pad.data.materials.append(s.titanium)
    for f in pad.data.polygons:
        if f.index<8: f.material_index=1
    bolts=Hardware()
    for dx,dy in corners(.258,.346):
        bolts.spin((.239+dx,dy,-.926),(0,0,-1),8,
                   [(.012,-.004),(.012,.004),(.009,.006)],s.gray,True)
    bolts.mesh(s,'End cover screws',pod)


def jets(s):
    cheek = quilt_mat(s,'Pod packing','ADA89E',.71,.398,.011)
    for i in range(PODS):
        pod = child('Auxiliary unit',i)
        pod_shape(s,pod)
        heat_pad(s,pod)
        pod_finish(s,pod,i)
        seat = Hardware()
        for side in (-1,1):
            p = (.247,.49*side,-.091)
            axis = V((0,-side,.042)).normalized()
            s.turn('Attitude jet',[(.033,.104),(.073,.042),(.089,.004),(.094,0),
                (.102,.002),(.105,.011),(.099,.019),(.067,.078),(.066,.115)],s.burnished,24,p,axis,pod)
            s.turn('Jet liner',[(.017,.109),(.054,.073),(.086,.009),(.089,.003)],s.char,20,p,axis,pod,True)
            s.turn('APS port',[(.065,.103),(.068,.073),(.083,.070),(.094,.075),(.10,.084),
                                 (.147,.087),(.155,.093),(.155,.122)],s.gray,24,p,axis,pod)
            s.k.rod('Jet blind',(.247,side*.388,-.086),(.247,side*.410,-.087),.061,s.char,pod,n=20)
            for k in range(6):
                b=tau*(k+.5)/6
                tangent=V((0,side*.042,1)).normalized()
                rim=V(p)+axis*.0885+V((.125*cos(b),0,0))+tangent*(.125*sin(b))
                seat.nut(s,rim,-axis,.008,False)
            pucker(s,pod,side,cheek)
        p=(.253,0,-1.06)
        s.turn('Settling mouth',[(.044,.15),(.099,.007),(.105,0),(.112,.003),(.113,.014),(.108,.027),
                (.071,.128),(.069,.179)],s.titanium,28,p,parent=pod)
        s.turn('Settling liner',[(.037,.135),(.047,.111),(.100,.008)],s.char,24,p,parent=pod)
        s.k.cyl('Jet throat',(.253,0,-.925),.056,.012,s.char,pod,n=32)
        s.turn('Rolled exhaust lip',[(.096,.009),(.098,.000),(.105,-.002),(.112,-.001),
                   (.113,.003),(.11,.009)],s.dural,28,p,parent=pod)
        s.turn('APS aft bezel',[(.068,.141),(.074,.086),(.078,.083),(.092,.086),(.105,.106),
                  (.112,.111),(.154,.111),(.162,.119),(.162,.15)],s.gray,28,p,parent=pod)
        for k in range(9):
            b=tau*(k+.5)/9
            seat.nut(s,(.253+.136*cos(b),.136*sin(b),-.949),(0,0,-1),.010)
        seat.mesh(s,'APS base hardware',pod)


def enamel(s,name,color,metal,rough,variance=.1):
    """Manufacturing finish. Slight change of value on the long spray passes
    over a smaller scale of gloss variation. No running weather stains."""
    mat = s.k.mat(name,color,metal,rough,noise=5.6,bump=.00041)
    nd, link = mat.node_tree.nodes,mat.node_tree.links.new
    bsdf = nd.get('Principled BSDF')
    rgb = mat.diffuse_color
    val = next(node for node in nd if node.type=='MAP_RANGE')
    val.inputs[3].default_value = rough-.095
    val.inputs[4].default_value = rough+.095
    tex = next(node for node in nd if node.type=='TEX_COORD')
    scale = nd.new('ShaderNodeVectorMath')
    scale.operation = 'MULTIPLY'
    scale.inputs[1].default_value = (2.2,2.2,.624)
    scale.location = (-940,475)
    link(tex.outputs['Object'],scale.inputs[0])
    pat = nd.new('ShaderNodeTexNoise')
    pat.location = (-695,475)
    pat.inputs['Detail'].default_value = 4
    pat.inputs['Scale'].default_value = 1.39
    pat.inputs['Roughness'].default_value = .51
    link(scale.outputs['Vector'],pat.inputs['Vector'])
    tone = nd.new('ShaderNodeValToRGB')
    tone.location = (-454,475)
    for end,x in zip(tone.color_ramp.elements,(-.69,.31)):
        end.color = tuple(min(.9,v*(1+x*variance)) for v in rgb[:3])+(1.,)
    link(pat.outputs['Fac'],tone.inputs['Fac'])
    link(tone.outputs[0],bsdf.inputs['Base Color'])
    return mat


def shell_marks():
    """Paint batch variation and witness streaks below splice plates, vent
    slots and the two cable tracks. Bake once at approx 1 cm/texel, close
    to the 4K resolving power at separation. No lighting in this map."""
    import numpy as np
    rng = np.random.default_rng(SEED+91)
    nx, ny = 2048, 768
    z = (74.61+7.345*(np.arange(ny,dtype=np.float32)+.5)/ny)[:,None]
    a = (np.arange(nx,dtype=np.float32)+.5)*(360./nx)-180.
    rgba = np.ones((ny,nx,4),np.float32)
    tone = rgba[:,:,:3]
    # Piecewise linear noise at fixed physical scales gives a dry brush
    # edge. Smaller, narrower streaks start within the broader dull run.
    def wisps(n, stretch):
        samples=rng.normal(size=(int(n/float(stretch))+2))
        return np.interp(np.arange(n)/stretch,np.arange(len(samples)),samples).astype(np.float32)

    def wash(bearing, start, length, width, opacity, warm):
        x = ((bearing+180)%360)*nx/360
        span = int(width*nx/(tau*R)*2.0)+6
        cols = np.arange(int(x)-span,int(x)+span+1)
        rows = np.where((z[:,0]<=start) & (z[:,0]>=start-length))[0]
        if len(rows)<1:
            return
        # Faint feather spreading slightly aft. Short, offset tracks
        # under the plate record separate passes during preparation.
        along=(start-z[rows])/length
        vary=wisps(len(rows),15)[:,None]
        wear=wisps(len(cols),max(1,span/14))[None,:]
        dist=((cols[None,:]+.5-x)*tau*R/nx/width+.047*vary+.072*along)
        stream=np.exp(-(dist/(.63+.31*along))**2)
        stroke=np.clip(1+.14*vary+.23*wear, .13,1.53)
        amount=opacity*stream*(1-along)**.82*stroke
        colors=np.array((.95,1.,1.11) if warm else (1.06,1.,.93))
        tone[rows[:,None],cols[None,:]%nx]*=(1-amount[:,:,None]*colors)

    # Vary the edge of each pass. Selvedges are dull on the old paint,
    # narrow, and slightly colder where a second coat covered the weld.
    for height,_ in LAPS:
        offset = .004*wisps(nx,6)+.002*wisps(nx,1)
        wd=.027+.008*wisps(nx,17)
        sy=np.flatnonzero(abs(z[:,0]-height)<.31)
        edge=np.exp(-abs(z[sy]-height-offset)/np.maximum(.009,wd))
        tone[sy]*=1-(.33*edge[:,:,None])*np.array((1,1.,1.06),np.float32)
    for deg in (-81.5,-9.1,48.5,115.2,183,236):
        dist = (a-deg+180)%360-180
        v = wisps(ny,37)[:,None]
        sx=np.flatnonzero(abs(dist)<3.6)
        line=np.exp(-abs(dist[sx]+.065*v)*2.6)
        tone[:,sx]*=1-(.21*line[:,:,None])*np.array((.89,.98,1.1),np.float32)
    # Six footprints of brushed seal coat. Unequal margins and a little
    # masking creep at the outer corners, no repeating rectangular grid.
    for b,h,w,l,factor in ((-10,77.15,.47,.34,.19),(-61.1,80.66,.31,.57,.16),
              (-25.1,81.82,.67,.32,.21),(-79,78.82,.45,.71,.125),
              (-47.2,75.91,.24,.18,.194),(-105,76.42,.48,.28,.22)):
        dx=(a-b)*R*pi/180.
        sx=np.flatnonzero(abs(dx)<w/2+.09)
        sy=np.flatnonzero(abs(z[:,0]-h)<l/2+.09)
        dx=dx[sx]+.004*wisps(ny,4)[sy,None]+(z[sy]-h)*.019
        dz=(z[sy]-h)+.005*wisps(nx,4)[sx]
        edge=np.maximum(abs(dx)-w/2,abs(dz)-l/2)
        ink=np.clip(.51-edge/.035,0,1)
        tone[sy[:,None],sx]*=1-factor*ink[:,:,None]*np.array((1.,1.,.90 if b<-50 else 1.16))
    groups=[(-2.5,81.92,5),(-24.1,81.94,5),(-57.7,81.94,4),(-95,81.93,2),
            (-8.9,79.66,3),(-45.8,77.14,4),(-52,75.95,2),(-81,78.43,3),
            (-11.9,77.2,3),(-3.1,76.0,2)]
    groups+= [(a,h,2) for h,a in LAPS]
    for b,h,count in groups:
        for j in range(count):
            wash(b+rng.normal()*.93,h+rng.normal()*.011,rng.uniform(.32,2.45),
                 rng.uniform(.025,.105),rng.uniform(.096,.246),j%3!=0)
    np.clip(tone,.44,1.,out=tone)
    image=bpy.data.images.new('STAGE_Barrel coat',width=nx,height=ny,alpha=False,
                              float_buffer=False,is_data=True)
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    image.pack()
    return image


def coat_uv(tank,mat):
    me=tank.data
    uv=me.uv_layers.new(name='STAGE_Tank')
    for face in me.polygons:
        pts=[me.vertices[i].co for i in face.vertices]
        u=[.5+math.atan2(v.y,v.x)/tau for v in pts]
        if max(u)-min(u)>.5:
            u=[x+1 if x<.5 else x for x in u]
        for i,t,v in zip(face.loop_indices,u,pts):
            uv.data[i].uv=(t,(v.z-74.61)/7.345)
    nd,link=mat.node_tree.nodes,mat.node_tree.links.new
    pbs=nd['Principled BSDF']
    layer=nd.new('ShaderNodeTexImage')
    layer.location=(-389,1560)
    layer.image=shell_marks()
    layer.interpolation='Linear'
    mul=nd.new('ShaderNodeMixRGB')
    mul.blend_type='MULTIPLY'
    mul.inputs[0].default_value=1.
    mul.location=(221,882)
    link(pbs.inputs['Base Color'].links[0].from_socket,mul.inputs[1])
    link(layer.outputs['Color'],mul.inputs[2])
    link(mul.outputs[0],pbs.inputs['Base Color'])
    # The brush marks disturb the specular reflection where the pigmented
    # undercoat shows, in addition to ordinary enamel orange peel.
    surface=nd.new('ShaderNodeMath')
    surface.operation='SUBTRACT'
    surface.location=(-82,441)
    surface.inputs[0].default_value=1.
    link(layer.outputs['Color'],surface.inputs[1])
    rough=nd.new('ShaderNodeMath')
    rough.operation='MULTIPLY_ADD'
    rough.location=(155,215)
    rough.inputs[1].default_value=.40
    link(surface.outputs[0],rough.inputs[0])
    link(pbs.inputs['Roughness'].links[0].from_socket,rough.inputs[2])
    link(rough.outputs[0],pbs.inputs['Roughness'])
    pbs.location=(454,236)
    nd['Material Output'].location=(835,236)


def dress_tank(mat):
    """Local overspray by the circumferential welds. Restrict this finish
    to the barrel. The coordinates here are the stack stations in metres."""
    nd, link = mat.node_tree.nodes, mat.node_tree.links.new
    bsdf = nd['Principled BSDF']
    tc = next(n for n in nd if n.type=='TEX_COORD')
    axis = nd.new('ShaderNodeSeparateXYZ')
    axis.location=(-1130,880)
    link(tc.outputs['Object'],axis.inputs[0])
    phase=nd.new('ShaderNodeMath')
    phase.operation='SUBTRACT'
    phase.inputs[1].default_value=LAPS[0][0]
    phase.location=(-925,880)
    link(axis.outputs[2],phase.inputs[0])
    curve=nd.new('ShaderNodeMath')
    curve.operation='PINGPONG'
    curve.inputs[1].default_value=(LAPS[1][0]-LAPS[0][0])*.5
    curve.location=(-733,880)
    link(phase.outputs[0],curve.inputs[0])
    edge=nd.new('ShaderNodeMapRange')
    edge.clamp=True
    edge.location=(-540,880)
    for i,v in enumerate((.010,.146,1.,0.),1):
        edge.inputs[i].default_value=v
    link(curve.outputs[0],edge.inputs[0])
    lacquer = nd.new('ShaderNodeMixRGB')
    lacquer.blend_type='MULTIPLY'
    lacquer.location=(-230,626)
    link(edge.outputs[0],lacquer.inputs[0])
    link(bsdf.inputs['Base Color'].links[0].from_socket,lacquer.inputs[1])
    lacquer.inputs[2].default_value=(.817,.803,.777,1)
    # Each course was sprayed separately. Keep the join under the actual
    # welded hoop so there is no free-standing line in the coating.
    batch = nd.new('ShaderNodeMapRange')
    batch.location = (-919,1200)
    batch.inputs[1].default_value=74.61
    batch.inputs[2].default_value=81.955
    link(axis.outputs[2],batch.inputs[0])
    fade = nd.new('ShaderNodeValToRGB')
    fade.location=(-675,1200)
    link(batch.outputs[0],fade.inputs[0])
    ramp = fade.color_ramp
    ramp.interpolation='CONSTANT'
    ramp.elements.remove(ramp.elements[1])
    for i,tint in enumerate(SPRAY_BATCHES):
        stop = ramp.elements.new((LAPS[i-1][0]-74.61)/7.345) if i else ramp.elements[0]
        stop.color=(tint,tint,tint+(.045 if i in (1,4) else -.016),1)
    coat = nd.new('ShaderNodeMixRGB')
    coat.blend_type='MULTIPLY'
    coat.inputs[0].default_value=1
    coat.location=(-20,700)
    link(fade.outputs[0],coat.inputs[1])
    link(lacquer.outputs[0],coat.inputs[2])
    link(coat.outputs[0],bsdf.inputs['Base Color'])
    # The weld land is peened smooth and the adjoining paint a little flatter.
    dull=nd.new('ShaderNodeMath')
    dull.operation='MULTIPLY_ADD'
    dull.location=(-201,214)
    dull.inputs[1].default_value=.075
    link(edge.outputs[0],dull.inputs[0])
    link(bsdf.inputs['Roughness'].links[0].from_socket,dull.inputs[2])
    link(dull.outputs[0],bsdf.inputs['Roughness'])
    # Shallow press ripples below the paint, stretched along the tank.
    ripple=nd.new('ShaderNodeBump')
    ripple.location=(-193,-394)
    ripple.inputs['Strength'].default_value=.58
    ripple.inputs['Distance'].default_value=.005
    link(bsdf.inputs['Normal'].links[0].from_socket,ripple.inputs['Normal'])
    link(lacquer.inputs[1].links[0].from_socket,ripple.inputs['Height'])
    link(ripple.outputs[0],bsdf.inputs['Normal'])


def skirt_slot(s, corners4, mat):
    """Replace a single flat between ribs with a rolled-through reveal.
    The opening has a recessed back so no light leaks into the stage."""
    pts = [V(p) for p in corners4]
    y = (pts[1]-pts[0]).normalized()
    y.z=0
    y.normalize()
    rad = V((y.y,-y.x,0))
    mid = (pts[0]+pts[1])*.5
    mid.z=83.041
    # Loops run anticlockwise as seen from outside the stage.
    vv = pts[:]
    ff, idx = [], []
    for i,(r,offset) in enumerate(((.030,0),(.027,.005),(.021,.004),
                                     (.020,-.017),(.017,-.024))):
        k = len(vv)
        for j in range(12):
            a = j*pi/6
            z = (.057 if j<=5 else -.057) + r*sin(a+pi/12)
            vv.append(mid+y*(r*cos(a+pi/12))+V((0,0,z))+rad*offset)
        if not i:
            for outer, start, count in ((2,0,2),(3,3,2),(0,6,2),(1,9,2)):
                for h in range(start,start+count):
                    ff.append((outer,k+(h+1)%12,k+h))
                ff.append((outer,(outer+1)%4,k+(start+3)%12,k+start+2))
            idx.extend([0]*12)
        else:
            for h in range(12):
                l=(h+1)%12
                ff.append((k-12+h,k-12+l,k+l,k+h))
                idx.append((0,0,1,2,3)[i])
    ff.append(tuple(range(k,k+12)))
    idx.append(3)
    slot=s.obj('Skirt vent',vv,ff,mat)
    for m in (s.pale,s.gray,s.char):
        slot.data.materials.append(m)
    slot.data.polygons.foreach_set('material_index',idx)


def pressing_finish(obj, mat, courses, dies, punch, name, lo, hi):
    """Paint between the formed returns gives away the sheet boundaries.
    Apply the shade of each sheet across multiple webs. Do not randomise
    their spacing, since each web has to register with a flange bolt."""
    me = obj.data
    rng = random.Random(SEED+round(lo*715))
    sheet = [rng.uniform(.804,1.02) for k in range(13)]
    rib = [rng.uniform(.907,1.069) for j in range(STRINGERS)]
    sootless = name=='Aft skirt'
    # In the aft skirt, the paint that met the interstage is warmer
    # and flatter. At the upper flange there is a narrow retouched zone.
    shades=[]
    for i in range(courses):
        for j in range(STRINGERS):
            edge=(j-6)%19
            shade=sheet[((j-6)%STRINGERS)//19]*rib[j]
            for step in range(dies):
                if (i*STRINGERS+j+1)*dies-1 in punch and step==dies-1:
                    continue
                value=shade
                if step == dies-1:
                    value*=.81 if edge==0 else .945
                if edge in (0,18):
                    value*=.885
                if i==0:
                    value*=.70 if sootless else .894
                elif i==courses-1:
                    value*=.958
                shades.append(value)
    attr=me.attributes.new(name='STAGE_Formed',type='FLOAT',domain='FACE')
    attr.data.foreach_set('value',shades)
    nd,link = mat.node_tree.nodes,mat.node_tree.links.new
    pbs=nd['Principled BSDF']
    tone=nd.new('ShaderNodeAttribute')
    tone.attribute_name='STAGE_Formed'
    tone.location=(-875,835)
    mult=nd.new('ShaderNodeMixRGB')
    mult.blend_type='MULTIPLY'
    mult.location=(-155,576)
    mult.inputs[0].default_value=1
    link(pbs.inputs['Base Color'].links[0].from_socket,mult.inputs[1])
    source=tone.outputs['Fac']
    if sootless:
        xyz=nd.new('ShaderNodeSeparateXYZ')
        xyz.location=(-1030,1130)
        tex=next(n for n in nd if n.type=='TEX_COORD')
        link(tex.outputs['Object'],xyz.inputs[0])
        weight=nd.new('ShaderNodeMapRange')
        weight.location=(-798,1180)
        link(xyz.outputs['Z'],weight.inputs[0])
        for i,v in enumerate((lo,hi-.45,.72,1),1):
            weight.inputs[i].default_value=v
        aft=nd.new('ShaderNodeMath')
        aft.operation='MULTIPLY'
        aft.location=(-461,927)
        link(source,aft.inputs[0])
        link(weight.outputs[0],aft.inputs[1])
        source=aft.outputs[0]
    link(source,mult.inputs[2])
    link(mult.outputs['Color'],pbs.inputs['Base Color'])


def skirt_fittings(s):
    """Inspection points near the external service stations and small
    doubler strips across the end flutes. All openings are closed."""
    putty = s.k.mat('Fillet putty','A59B85',.20,.62,noise=12,bump=.00061)
    lid = enamel(s,'Replaced panel','C2BFB4',.13,.50,.35)
    strip=s.k.mat('Alclad strap','B9BDB5',.54,.46,noise=21,bump=.00043)
    for i,(ang,z,w,h) in enumerate(((-57.1,82.80,.481,.588),(-89.1,73.47,.46,.52),
                                   (-31.7,73.91,.326,.442))):
        a=radians(ang)
        cover(s,'Umbilical doubler',a,z,w+.051,h+.052,R-.009,R+.032,.053,putty,.005)
        cover(s,'Umbilical cover',a,z,w,h,R+.028,R+.049,.035,
              (lid,s.pale,s.patch)[i],.006)
        sites = corners(w-.061,h-.065)
        sites += [(y*(w-.061)*.5,dz*h) for y in (-1,1) for dz in (-.145,.135)]
        s.bolts('Captive screws',a,R+.049,z,sites,s.titanium,.0135)
        for offset in ((.112,-.089) if not i else (.042,)):
            rr = (.063 if not i else .086)
            center=polar(a,R+.050,z+offset,.016)
            norm=polar(a,1,0)
            s.turn('Sealed test point',[(rr*1.13,-.004),(rr*1.13,.011),(rr,.016),
                     (rr*.78,.016),(rr*.71,.009)],strip,18,center,norm)
            s.k.rod('Seal',center,center+.01*norm,.78*rr,s.seal,s.p,n=16)
            s.tab('Test key',a,R+.061,z+offset,.054,.019,.009,putty,.0015,dy=.016)
        s.tab('Hinge leaf',a,R+.053,z-h*.431,.149,.048,.014,strip,.003)
    # Brushed bridge plates over selected butt straps. No open path
    # through the skirt. These locations align with the wide valleys.
    for j,(at,z,w,h) in enumerate(((-109,82.17,.255,.212),(-111,82.46,.241,.154),
                         (-87,83.19,.293,.211),(-28.8,82.231,.23,.172),
                         (-11.5,73.29,.255,.325),(-55.9,74.25,.313,.174))):
        ang=radians(at)
        cover(s,'Skirt land',ang,z,w,h,R-.002,R+.034,.018,strip if j%3==2 else lid,.0035)
        s.bolts('Land studs',ang,R+.036,z,corners(w-.052,h-.044),s.titanium,.013)
        if j in (0,4):
            s.tab('Slot liner',ang,R+.036,z,.13,.053,.011,s.seal,.004)
            s.tab('Hood',ang,R+.048,z+.03,.15,.026,.046,putty,.0045)


def pressed_skirts(s):
    """Full formed returns. Both white skirts have 152 stringers, as in the
    factory stack. The dark part of the front skirt has shallower relief."""
    white = enamel(s,'Barrel lacquer',shared.PORCELAIN,.058,.446,.582)
    dress_tank(white)
    coat_uv(base.part("Hydrogen"),white)
    forward = enamel(s,'White pressings','E2DFD4',.092,.446,.207)
    aft = enamel(s,'Aft pressings','DAD7CB',.163,.44,.155)
    roll = enamel(s,'Roll lacquer',shared.CARBON,.055,.51,.203)
    paint = enamel(s,'Avionics lacquer','191A1D',.073,.439,.209)
    base.part('Hydrogen').data.materials[0] = white
    base.part('Instrument unit').data.materials[0] = paint
    # Match the existing strake and stud courses. Tuck the ends under the
    # splices and round off the die corners rather than using square steps.
    folds = ((-.017,0),(.020,.065),(.101,.89),(.137,1),(.317,1),(.35,.89),(.433,.066),(.47,0))
    for name,mat,lo,hi,depth in (
            ('Aft skirt',aft,SKIRT,74.61,.0265),
            ('Forward skirt',forward,81.955,83.41,.0255),
            ('Roll band',roll,83.41,base.IU,.014)):
        base.part(name).hide_render = True
        vv, ff = [], []
        rng = random.Random(SEED+int(lo*10))
        sheets = [rng.uniform(.935,1.053) for _ in range(STRINGERS)]
        # Tool drift and a little compression at the bolt lands. Both
        # ends are pinned, and local bends die out before the next span.
        forms = [rng.uniform(-.0027,.0027) for _ in sheets]
        pressed = {j:rng.choice((-1,1))*rng.uniform(.003,.008)
                   for j in rng.sample(range(STRINGERS),11)}
        # Compound bend where forward skirt catches the separation light
        stations = ((lo-.001,0),(lo+.04,.31),(lo+.091,1),(hi-.088,1),(hi-.033,.24),(hi+.001,0))
        if name != 'Forward skirt':
            stations = (stations[0],stations[2],stations[3],stations[5])
        dies = folds if name!='Aft skirt' else (folds[0],folds[1],folds[3],folds[4],folds[6],folds[7])
        ct = len(dies)*STRINGERS
        for i,(z,strength) in enumerate(stations):
            for j in range(STRINGERS):
                z0 = z + (rng.uniform(-.003,.003) if strength else 0)
                sign = -1 if z<(lo+hi)*.5 else 1
                squeeze = pressed.get(j,0.)
                crush = abs(squeeze) if sign*squeeze>0 else 0
                drift = forms[j]*sign+crush*sign
                for d,rise in dies:
                    a = tau*(j+d)/STRINGERS+strength*drift*rise/R
                    r = R + strength*(rise*(depth*sheets[j]-crush)+(.0018 if name=='Roll band' else -.0025))
                    vv.append(polar(a,r,z0-rise*sign*crush*2.5))
            if i:
                start = (i-1)*ct
                ff.extend((start+j,start+(j+1)%ct,start+(j+1)%ct+ct,start+j+ct)
                           for j in range(ct))
        punch=set()
        if name=='Forward skirt':
            punch={2*ct+(j+1)*len(dies)-1 for j in SKIRT_SLOTS}
            for i in sorted(punch):
                skirt_slot(s,[vv[idx] for idx in ff[i]],s.patch)
        obj = s.obj('Drawn '+name, vv,[face for i,face in enumerate(ff) if i not in punch],mat)
        # Some root bends retain slightly more paint inside the valley.
        obj.data.materials.append(s.spare if name=='Roll band' else s.pale)
        mids=[]
        for i in range(len(ff)):
            if i in punch:
                continue
            bay,step=divmod(i%ct,len(dies))
            valley = step in (0,len(dies)-2) and name!='Roll band'
            lap = bay in SHEET_LAPS and step==len(dies)-1
            mids.append(int(valley or lap))
        obj.data.polygons.foreach_set('material_index',mids)
        pressing_finish(obj,mat,len(stations)-1,len(dies),punch,name,lo,hi)
    skirt_fittings(s)
    for j in range(COURSES):
        # A few replaced nuts, mostly paint over the heads on the barrels.
        ob = child('Studs',j)
        m = s.gray if j in (1,2,3) else s.titanium
        ob.data.materials.append(m)
        idx = len(ob.data.materials)-1
        rng = random.Random(SEED+j*3)
        ix = []
        for i in range(STRINGERS):
            ix.extend([idx if rng.random() < (.31 if j in (1,2,3) else .13) else 0]*7)
        if len(ix)==len(ob.data.polygons):
            ob.data.polygons.foreach_set('material_index',ix)


def arc_tab(s,name,a,z,w,h,rad,sink,mat,tilt=0,n=6):
    """A lapped, edge-turned metal or paint repair on a round skin."""
    vv, ff = [], []
    for dh,r in ((-.5,rad-sink),(-.475,rad),(.475,rad),(.5,rad-sink)):
        for i in range(n+1):
            y = w*(i/n-.5)
            # Feather the masked ends of a spot repair. The coating
            # creeps under a short length of the masking tape.
            creep = .006*sin(69*y+3*z+dh) if name=='Spot repair' else 0
            vv.append(polar(a+y/rad,r,z+dh*h+tilt*y+creep))
            if i and dh>-.5:
                k=len(vv)-1
                ff.append((k-n-2,k-n-1,k,k-1))
    for off,sgn in ((0,1),(n,-1)):
        face=tuple(off+j*(n+1) for j in range(4))
        ff.append(face[::sgn])
    return s.obj(name,vv,ff,mat)


def connect_flange_courses(s):
    """Tuck the returns of the seven factory flanges under sheet metal.
    Preserve their crown, width, coating and rows of studs."""
    for i in range(COURSES):
        me = child('Strake',i).data
        # Outer rims with the same 192-sample angular grid as the tank.
        n = len(me.vertices)//4
        for ix in (*range(n),*range(3*n,4*n)):
            v=me.vertices[ix]
            v.co.xy = v.co.xy.normalized()*(R-.004)
        me.update()

    # Inboard seat of the floor beneath the liner. Carrier stops behind
    # the wall at 3.269. Its forward flange overlaps the first channel.
    z=base.IU
    s.turn('Floor ledger',[(3.220,z-.472),(3.297,z-.472),(3.297,z-.292),
                 (3.277,z-.292),(3.277,z-.411),(3.228,z-.411),
                 (3.22,z-.419),(3.22,z-.472)],s.titanium,80)


def race_covers(s,p,i):
    """Lapped chase covers and their mounting saddles. Local x is normal
    to the drum. Keep the bottom face of the race open to shadow."""
    primer=s.k.mat('Chase coating','C5C5BC',.16,.53,noise=7,bump=.00043)
    hardware=Hardware()
    for j,(lo,hi) in enumerate(RACE_LIDS):
        length = hi-lo
        center=(hi+lo)/2
        finish=primer if j==2-i else (s.patch if j<3 else s.pale)
        s.k.box('Latch cover',(.141,0,center),(.016,.155,length),finish,p,bevel=.0055)
        s.k.box('End fold',(.142,-.002,lo+.021),(.019,.164,.034),s.gray,p,bevel=.003)
        # Hold the long edges down to the internal channel. Leave a
        # millimetre of the seal visible below the edge of the lid.
        for d in (-1,1):
            s.k.box('Lid seal',(.138,.074*d,center),(.009,.020,length-.006),s.gray,p)
            sites = (.089,length-.060) if length<1 else (.079,.637,1.109,length-.075)
            for k,h in enumerate(sites):
                hardware.spin((.149,d*.052,lo+h),(1,0,0),8,
                              [(.0105,-.002),(.0105,.004)],s.gray if k%3 else s.titanium,True)
    for j,z in enumerate(RACE_ANCHORS):
        # Strap bridges over the painted weld and returns to the body on
        # either side of the run. The last pair clear the skirt joint.
        reach=.041 if j==2 else .012
        for d in (-1,1):
            s.k.box('Race anchor',(.018,d*.140,z),(.066+reach,.130,.091),
                    s.pale,p,bevel=.011)
            x=.051+reach*.5
            hardware.nut(s,(x,d*.163,z),(1,0,0),.013)
    hardware.mesh(s,'Lid fasteners',p)


def barrel(s):
    undercoat=s.k.mat('Bond primer','A49C86',.34,.62,noise=17,bump=.00084)
    retouch=enamel(s,'Overcoat','BABBB4',.132,.58,.47)
    warm=enamel(s,'Repair wash','B9B39E',.102,.61,.315)
    for i,(z,b) in enumerate(LAPS):
        a=radians(b)
        # The structural hoops and their stations are unchanged. Dress down
        # the proud edge and return it into the tank under the seal coat.
        hoop=child('Strake',COURSES+i)
        hoop.data.materials[0]=s.pale if i in (0,3) else s.patch
        height=HOOP_RISE[i]
        for v in hoop.data.vertices:
            a0=math.atan2(v.co.y,v.co.x)
            rise = height+.0009*sin(14*a0+z)+.0005*cos(27*a0-z)
            v.co.xy = v.co.xy.normalized()*(R+(rise if abs(v.co.z-z)<.01 else -.0015))
        hoop.data.update()
        arc_tab(s,'Weld strap',a,z,.223+.019*(i%3),.062,R+height+.005,.01,
                retouch if i%2 else warm,.008)
        arc_tab(s,'Strap end',a-.024,z,.044,.077,R+height+.008,.014,undercoat,.008,n=2)
    s.turn('Skirt seal',[(R-.003,81.895),(R+.013,81.900),(R+.014,81.930),
                           (R+.006,81.940)],s.titanium,144)
    for i,(b,z,w,h) in enumerate(REPAIRS):
        arc_tab(s,'Spot repair',radians(b),z,w,h,R+.0018,.004,
                (retouch,warm,s.patch)[i],(-.026,.017,.022)[i])
    # Thin weld lines between barrel sections. Break into the tank hoops.
    for b in (-81.5,-9.1,48.5,115.2,183,236):
        s.tab('Vertical seam',radians(b),R,78.29,.019,7.286,.005,retouch,.0015)
    for i in range(CONDUITS):
        p = child('Conduit',i)
        race_covers(s,p,i)
        # two joint repairs, one on each conduit
        s.k.box('Shim',(.084,0,82.736-3.6*i),(.162,.214,.014),s.gray,p,bevel=.004)
        for j in range(6):
            z = 73.713+1.8*j
            # lip with an undercut, plus a pair of captive turn fasteners
            s.k.box('Fishplate',(.155,0,z),(.019,.152,.092),s.pale,p,bevel=.006)
            for side in (-1,1):
                s.k.cyl('Quarter turn',(.162,side*.051,z),.012,.017,s.titanium,p,(0,pi/2,0),n=8)
            if j==5:
                s.k.box('Drain slot',(.145,0,z+.38),(.011,.086,.041),s.seal,p,bevel=.005)
        for d in (-.095,.095):
            s.k.box('Chase foot',(-.013,d,78.302),(.049,.045,10.846),s.pale,p,bevel=.005)


def corners(w,h):
    return [(x*w*.5,y*h*.5) for x in (-1,1) for y in (-1,1)]


def cover(s, name, a, z, w, h, r1, r2, curve, mat, bevel=.003):
    """Form a 4-radius sheet with a small bevel on its outside lip."""
    vv, ff = [], []
    n = 16
    for i,(rad,d) in enumerate(((r1,0),(r2-bevel,0),(r2,bevel))):
        for j,(cy,cz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for k in range(4):
                t = (j+k/3)*pi/2
                y = cy*(w/2-curve)+(curve-d)*cos(t)
                dz = cz*(h/2-curve)+(curve-d)*sin(t)
                vv.append(polar(a,rad,z+dz,y))
        if i:
            base_ix = (i-1)*n
            ff.extend((base_ix+j,base_ix+(j+1)%n,base_ix+(j+1)%n+n,base_ix+j+n)
                      for j in range(n))
    ff.append(tuple(range(2*n,3*n)))
    return s.obj(name,vv,ff,mat)


def scuff(s,a,z,i):
    """Several narrow chips on one corner where the antenna pad was handled."""
    rng = random.Random(SEED+31*i)
    side = (1,-1)[i%2]
    ys = (-1,1)[(i//2)%2]
    pts = []
    for j in range(9):
        t = j/8
        y = (.052+.082*t)*ys
        dz = (.188+.002*sin(t*pi)+.002*t)*side
        pts.append(polar(a,3.36594,z+dz,y))
        pts.append(polar(a,3.3661,z+dz-rng.uniform(.006,.027)*side,y+.002))
    s.obj('Primer show through',pts,[(j,j+1,j+3,j+2)[::side*ys] for j in range(0,16,2)],s.titanium)


def antennae(s):
    oxidized = s.k.mat('Straw chromate','B7A778',.63,.426,noise=16,bump=.00035)
    white = s.k.mat('Warm junction plates','BDB7A8',.08,.431,noise=7,bump=.00021)
    for i in range(ANTENNAS):
        pad, aerial = child('IU plate',i),child('IU aerial',i)
        a,z = pad.rotation_euler.z,pad.location.z
        cover(s,'Gasket',a,z,.349,.437,R-.008,R+.019,.027,s.seal)
        # Same plate sizes on the RF pairs. Distinguish surface treatment only.
        aerial.material_slots[0].link='OBJECT'
        aerial.material_slots[0].material = (oxidized if i in (2,6) else
                                           s.gray if i in (0,4) else s.dural)
        pad.material_slots[0].link='OBJECT'
        pad.material_slots[0].material = white if i%2 else s.k.mat('Anodized pads','B1B5AC',.33,.51)
        s.bolts('Pad hardware',a,3.366,z,corners(.243,.339),s.gray,.011)
        cover(s,'Feed shim',a,z,.212,.291,3.363,3.372,.019,s.titanium,.002)
        if i in (2,6,3,7):
            # narrow dielectric separators let the curved body read in reflection
            for dz in (-.075,.075):
                s.tab('Aerial joint',a,3.400,z+dz,.160,.009,.004,s.titanium,.001)
        if i in CORNERS:
            scuff(s,a,z,i)


def access_doors(s):
    """Two doors have a darker retouch. Each has a knuckle and a small latch."""
    for i,(b,z,w,h) in enumerate(DOORS):
        a = radians(b)
        face = s.spare if i in (0,1) else s.black
        cover(s,'Door seal',a,z,w+.033,h+.030,R-.018,R+.020,.043,s.seal)
        cover(s,'Access',a,z,w,h,R+.019,R+.033,.035,face,.004)
        pts = corners(w-.061,h-.066)
        if i in (0,1,4):
            pts += [(x*(w*.5-.031),t*h) for x in (-1,1) for t in (-.137,.156)]
        if h>.4:
            pts += [(0,-h*.5+.032),(0,h*.5-.032)]
        s.bolts('Access hardware',a,R+.032,z,pts,s.gray,.0115)
        side = -1 if i%2 else 1
        s.tab('Latch foot',a,R+.036,z-.019,.078,.09,.012,s.seal,.003,dy=side*(w/2-.032))
        s.tab('Latch key',a,R+.044,z-.019,.058,.026,.015,s.titanium,.004,dy=side*(w/2-.027))
        c = polar(a,R+.033,z,-side*w/2)
        s.k.cyl('Pintle',c,.009,.204,s.gray,s.p,n=10)
        for end in (-1,1):
            s.k.cyl('Knuckle',c+V((0,0,end*.060)),.015,.073,s.titanium,s.p,n=10)


def sockets(s):
    pins = Hardware()
    for i,(b,z,r) in enumerate(PORTS):
        a = radians(b)
        c = polar(a,R+.017,z)
        axis = polar(a,1.,0)
        s.turn('Connector face',[(r*1.22,-.03),(r*1.22,.006),(r*1.18,.011),(r*.86,.011),
                        (r*.64,.005)],s.titanium,24,c,axis)
        s.turn('Service port',[(r,.007),(r,.038),(r*.955,.042),(r*.80,.042),
                        (r*.745,.036),(r*.745,.012)],s.gray,24,c,axis)
        s.k.rod('Blind',c-.004*axis,c+.012*axis,.8*r,s.char,s.p,32)
        s.bolts('Socket hardware',a,R+.028,z,[(r*1.088*cos(tau*j/6),r*1.088*sin(tau*j/6))
            for j in range(6)],s.dural,.009)
        s.turn('Sleeve',[(r*.662,.008),(r*.662,.019),(r*.571,.018),(r*.571,.010)],
                        s.seal,18,c,axis)
        for k in range(5):
            t = (k+.23)*tau/5
            p = polar(a,R+.028,z+r*.385*sin(t),r*.385*cos(t))
            pins.spin(p,axis,8,[(r*.084,-.002),(r*.084,.009)],s.cadmium,True)
        pins.spin(c,axis,12,[(.21*r,.010),(.20*r,.019),(.14*r,.024)],s.gray,True)
        for d in (-1,1):
            s.tab('Bayonet',a,R+.043,z+.002,.026,.032,.022,s.titanium,.003,dy=d*r)
    pins.mesh(s,'Connector cores')


def belt_finish(s):
    """Avionics enclosure joint strips and the lower-side test panel.
    Keep adjoining fittings clustered, in the gaps between the RF pads.
    Small lands project no further than the nearest aerial."""
    primer = s.k.mat('Phenolic','574638',.27,.51,noise=12,bump=.001)
    gun = enamel(s,'Graphite frame','393A39',.38,.476,.23)
    seal = enamel(s,'Joint paint','232528',.16,.50,.383)
    # Discontinuities of the black topcoat at the edge of the sector.
    ring=base.part('Instrument unit')
    ring.data.materials.append(enamel(s,'Retouched black','14151A',.065,.494,.267))
    ring.data.materials.append(enamel(s,'IU panel','212121',.079,.54,.365))
    groups=(0,1,0,0,2,0,1,0,2,1,0,0)
    for polygon in ring.data.polygons:
        i=int((math.atan2(polygon.center.y,polygon.center.x)+pi)*6/pi)%12
        polygon.material_index=groups[i]
    for j,b in enumerate((-120,-90,-60,-30,0,30)):
        a=radians(b)
        arc_tab(s,'Sector seal',a,85.224,.031,.811,R+.01,.008,seal,n=1)
        if j in (0,2,3,5):
            z=85.005 if j!=3 else 85.469
            cover(s,'Sector strap',a,z,.204,.116,R+.003,R+.019,.016,gun)
            s.bolts('Wrap fasteners',a,R+.019,z,[(-.079,0),(.079,0)],s.gray,.014)
    # Two banks of small round caps share a rectangular ground plate.
    # Raised backing, gasket, plated lip, dull face, key slot and screws.
    buttons=Hardware()
    for j,(bearing,z,w,h) in enumerate(((-44.35,83.944,.314,.354),
                                      (-116.65,85.181,.396,.256))):
        a=radians(bearing)
        r=R+.038
        cover(s,'Control plate seal',a,z,w+.033,h+.031,R-.005,r-.011,.031,s.seal)
        cover(s,'Test plate',a,z,w,h,r-.012,r,.023,gun if j==0 else primer,.005)
        s.bolts('Plate locks',a,r,z,corners(w-.048,h-.059),s.cadmium,.013)
        norm=polar(a,1,0)
        for k in range(2):
            dy,dz=((-.08+k*.16,0) if j else (0,.084-.166*k))
            pt=polar(a,r,z+dz,dy)
            buttons.spin(pt,norm,16,[(.068,-.004),(.068,.012),(.058,.019),(.052,.019)],
                         s.titanium if k else s.gray)
            buttons.spin(pt,norm,10,[(.053,.013),(.051,.026),(.042,.028)],
                         s.seal if k else s.cadmium,True)
            s.tab('Key slot',a,r+.028,z+dz,.051,.017,.004,s.char,0,dy=dy)
    buttons.mesh(s,'Control caps')
    # A narrow grounding braid bonded across the join in two locations.
    for j,(b,side) in enumerate(((-79.6,1),(-13.28,-1))):
        a=radians(b)
        pts=[]
        for t in range(13):
            x=t/12.
            dz=84.537+x*.453
            y=side*((x-.5)*.116+.021*sin(tau*x))
            q=R+.033+.062*sin(pi*x)**.81
            pts.extend(polar(a,q+dr,dz,y+dy) for dr,dy in ((0,-.023),(.008,-.02),(.008,.02),(0,.023)))
        faces=[(4*i+t,4*i+t+4,4*i+(t+1)%4+4,4*i+(t+1)%4) for t in range(4) for i in range(12)]
        s.obj('Bonding strap',pts,faces,s.titanium if j else s.gray)
        for v in (0,1):
            z=84.537+v*.453
            y=side*(v-.5)*.116
            s.tab('Crimp heel',a,R+.016,z,.098,.089,.04,gun,.004,dy=y)
            s.tab('Crimp',a,R+.043,z,.065,.053,.016,s.cadmium,.003,dy=y)
            s.bolts('Bond stud',a,R+.052,z,[(y,0.)],s.titanium,.019)
    # The white cable race ends on the dark skirt at a long split cap.
    for j,a in enumerate((0,pi)):
        cover(s,'Cable box',a,83.96,.274,.25,R-.006,R+.052,.046,gun,.009)
        cover(s,'Gland plate',a,83.973,.246,.184,R+.051,R+.061,.025,s.titanium)
        s.bolts('Gland lid studs',a,R+.062,83.973,corners(.183,.125),s.dural,.011)


def pod_finish(s,pod,i):
    """Weather seal, recessed latches and paint at the rolled leading cap."""
    lid=enamel(s,'Pod access lid','C2C2B9',.24,.521,.23)
    nut=Hardware()
    for d in (-1,1):
        axis=(0,d,0)
        # Side skins turn in at the top. Cope the rolled corners and
        # bring the end of each hinge up just proud of the fairing.
        s.k.box('APS service lip',(.202,d*.393,.272),(.274,.018,.281),s.gray,pod,bevel=.006)
        s.k.box('APS cover',(.202,d*.402,.272),(.248,.008,.254),lid if i else s.patch,pod,bevel=.003)
        s.k.box('APS retainer',(.317,d*.408,.270),(.043,.023,.095),s.titanium,pod,bevel=.005)
        for dz in (-.10,.10):
            for x in (.105,.298):
                nut.spin((x,d*.405,.272+dz),axis,6,[(.012,-.002),(.012,.005)],s.titanium,True)
        # Short heat band of straw and purple-grey at the bare lip.
        face=V((.247,.49*d,-.091))
        jet=V((0,-d,.042)).normalized()
        nut.spin(face,jet,22,[(.104,.007),(.107,.011),(.103,.022),(.096,.027)],
                 s.k.mat('APS straw','98683F',.68,.42,noise=14,bump=.00061))
    s.k.box('Cap land',(.116,0,.925),(.142,.185,.012),s.gray,pod,bevel=.004)
    s.k.box('Front hatch',(.119,0,.933),(.109,.164,.009),lid,pod,bevel=.003)
    s.k.box('Access lever',(.115,.019,.941),(.026,.081,.011),s.titanium,pod,bevel=.003)
    nut.mesh(s,'APS lid screws and temper bands',pod)


def build():
    s = Stage()
    thrust_frame(s)
    insulation(s)
    insulation_deck(s)
    bearing_plate(s)
    loom(s)
    jets(s)
    pressed_skirts(s)
    connect_flange_courses(s)
    barrel(s)
    antennae(s)
    access_doors(s)
    sockets(s)
    belt_finish(s)
