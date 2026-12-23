"""C · Hammerhead at 398 ft. All geometry in Pad.L.Hammerhead axes.

The launch measurement is the crown of the folded cover at base.ROOF.
The shared shell, ten vault ribs, jib, slew table, stays, sheave, retrieved
caps and hoist are retained. New materials are local to the crane.

The sheet layout and its packed paint are made by region_crown_paint.py.
All animation is shot-local. Only run build() once, after base.build_base().
The pose and material passes for the jib rely on the member layout in
shared._lut_crane and the original vertex order in shared._Steel.
"""
from math import cos, sin, sqrt, pi, tau, exp
import random

import bpy
from mathutils import Vector, Matrix, Euler
import base as b
import shared as s
import sim
import region_crown_paint as paint

SEED = 390106
RIBS = 10
PANES = 5                       # per side
LOUVRES = 14
BLADES = 12
JIB_BAYS = 14
KEEPERS = 5
STAYS = 3
FALL_LENGTH = 2.16
HOOK_X = -17.11
# Two short service loops to the end limit switch. The old inboard
# saddles carry its armoured feed along the channel on the south side.
FESTOONS = ((-25.78,-23.97,.268),(-23.97,-22.07,.185))
LOOP_Y = -2.266
LADDER_POINTS = ((-.53,-2.186,1.,5.22,'red'),
                 (-8.0,2.166,1.,4.692,'red'),
                 (-14.0,-2.166,.99,3.53,'yellow'))
SPLICES = (2,8,13,16)
DUSTY_GLASS = (0,2,3)
RACE_SEGMENTS = 96
RACE_BOLTS = 32
GUIDES_PER_SIDE = 5
LIFELINE_RIBS = paint.LIFELINE_RIBS
MAST_BAYS = 16
SHEAVE_ARC = 12
XW, XE = b.SHED_X
RY = b.SHED_HALF_Y
SPRING = 2.10
ARCH = b.SHED_TOP - b.CRANE_ORIGIN[2]
RZ = ARCH - SPRING
HIGH = b.ROOF - b.CRANE_ORIGIN[2]
RIDGE_Y = b.RIDGE[1] - b.CRANE_ORIGIN[1]
MAST_H = b.MAST - b.CRANE_ORIGIN[2]
RIB_X = tuple(XW+.05+1.101*i for i in range(RIBS))
SIDES = (-1, 1)
Y_AXIS = Vector((0, 1, 0))
Z_AXIS = Vector((0, 0, 1))


def pad(name):
    return b.obj('Pad.L.' + name)


def palette():
    kit = s._Kit('CROWN_Metal')
    def mat(title, rgb, metal=.22, rough=.42, scale=4.6):
        m = kit.mat(title, rgb, metal, rough, noise=scale)
        s._lut_finish(m, .85, .42 if title in ('Chalking lead','Shop coat','Old oil varnish') else .29)
        return m
    return {
        'yellow': mat('Machinery yellow', s.LUT_YELLOW),
        'fade': mat('Sun on crown', 'E9B546', .16, .54),
        'fresh': mat('Maintenance enamel', 'D38B22', .15, .37),
        'hem': mat('Hem', 'B27320', .31, .45),
        'earth': mat('Greasy flange', '69411D', .31, .55),
        'red': mat('Orange lead', s.OXIDE, .23, .46),
        'primer': mat('Primer', '83382A', .29, .5),
        'iron': mat('Parkerized', '545455', .63, .49),
        'zinc': mat('Old galvanized', 'A69D89', .61, .49),
        'tin': mat('Folded metal', 'A8B7BE', .84, .28),
        'seal': mat('Rubber gasket', '25242A', .04, .67),
        'oil': mat('Oil', '382C25', .32, .36),
        'wire': mat('Steel line', '69605C', .68, .46),
        'ribRed': mat('Aged lead', '9F3C25', .19, .54),
        'oldRed': mat('Interior oxide', '91301F', .22, .59),
        'vent': mat('Vane return', '4C3021', .29, .59),
        'glass': mat('Salt on pane', '484B46', .42, .46),
        'grit': mat('Shaded sash', '2F393E', .35, .33),
        'haze': mat('Hard water on glass', '68716C', .37, .52),
        'caulk': mat('Bedding compound','38291F', .13, .72),
        'oxideTin': mat('Dipped strip','7B715E', .68, .47),
        'agedGold': mat('Runway edge','B57A20', .27, .51),
        'lead': mat('Weathered ochre','8B5B22', .24, .56),
        'flange': mat('Chalking lead', 'A6442B', .15, .64, 2.1),
        'darkRed': mat('Shop coat', '6C281C', .23, .65, 2.8),
        'resin': mat('Old oil varnish', '48251C', .31, .60, 3.2),
        'scale': mat('Mill scale', '392F2C', .48, .62, 2.7),
        'rope': mat('Graphite dressing', '282727', .46, .57),
        'tar': mat('Insulated flex', '181B1C', .02, .78, 3.9),
        'rim': mat('Recessed flange', '49201B', .12, .73, 2.3),
        'brake': mat('Brake dust', '231F1C', .18, .71),
    }


class Batch:
    """Closed profiles in a common frame. One mesh per service assembly."""
    def __init__(self, name, parent, mats):
        self.name = 'CROWN_' + name
        self.parent, self.mats = parent, mats
        self.verts, self.faces, self.index, self.smooth = [], [], [], []
        self.slots = {}

    def face(self, ids, mat, smooth=False):
        self.faces.append(tuple(ids))
        self.index.append(self.slots.setdefault(mat, len(self.slots)))
        self.smooth.append(smooth)

    def loft(self, mat, rings, smooth=False, cyclic=False):
        """Rings are CCW looking back toward the start."""
        start = len(self.verts)
        n = len(rings[0])
        if not cyclic:
            self.face(reversed(range(start, start+n)), mat)
        for i, ring in enumerate(rings):
            self.verts.extend(ring)
            if i:
                k = start+(i-1)*n
                for j in range(n):
                    a, c = k+j, k+(j+1)%n
                    self.face((a,c,c+n,a+n), mat, smooth)
        end = len(self.verts)
        if cyclic:
            for j in range(n):
                a, c = end-n+j, end-n+(j+1)%n
                self.face((a,c,start+(j+1)%n,start+j), mat, smooth)
        else:
            self.face(range(end-n, end), mat)

    def box(self, mat, centre, size, rot=None):
        x,y,z = (d*.5 for d in size)
        c = Vector(centre)
        ring = ((-x,-y),(x,-y),(x,y),(-x,y))
        if rot is not None:
            m = Euler(rot).to_matrix() if isinstance(rot, tuple) else rot
            self.loft(mat, [[c+m@Vector((u,v,h)) for u,v in ring] for h in (-z,z)])
        else:
            self.loft(mat, [[(c.x+u,c.y+v,c.z+h) for u,v in ring] for h in (-z,z)])

    def rail(self, mat, a, c, width, depth=None):
        a,c = Vector(a),Vector(c)
        d = c-a
        m = d.to_track_quat('Z','Y').to_matrix()
        self.box(mat, (a+c)/2, (width,depth or width,d.length), m)

    def rod(self, mat, a, c, r, n=8, r2=None):
        a,c = Vector(a),Vector(c)
        z = (c-a).normalized()
        x = z.cross(Z_AXIS if abs(z.z)<.97 else Y_AXIS).normalized()
        y = z.cross(x)
        ring = [cos(tau*i/n)*x+sin(tau*i/n)*y for i in range(n)]
        self.loft(mat, [[p+radius*e for e in ring] for p,radius in ((a,r),(c,r2 or r))], n>=10)

    def yz(self, mat, lo, hi, path):
        self.loft(mat, [[(x,y,z) for y,z in path] for x in (lo,hi)])

    def done(self):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts, [], self.faces)
        for mat in self.slots:
            mesh.materials.append(self.mats[mat])
        mesh.polygons.foreach_set('material_index', self.index)
        mesh.polygons.foreach_set('use_smooth', self.smooth)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = self.parent
        return obj


def arch_z(y):
    # Linear between the actual 32 facets of the common vault.
    a = abs(y)
    prev = (0., ARCH)
    for i in range(1,17):
        u,v = RY*sin(i*pi/32), SPRING+RZ*cos(i*pi/32)
        if a <= u:
            return prev[1]+(a-prev[0])*(v-prev[1])/(u-prev[0])
        prev = u,v
    return SPRING


def ridge(root, mats):
    """Continuous cover with a rounded crown and two folded returns.

    Falls to the external tangent of the rib at each shoulder. The lowest
    skirt sits in the curved cladding, so the rising camera cannot see sky
    between the two. No standing seam crosses the maximum.
    """
    cover = Batch('Ridge', root, mats)
    w = 1.03
    samples = [w*j/24 for j in range(-24,25)]
    def outer(y):
        t = y/w
        return HIGH-(HIGH-arch_z(w)-.093)*(.71*t*t+.29*t**4)
    path = [(y+RIDGE_Y,arch_z(y)-.002) for y in samples]
    path += [(y+RIDGE_Y,outer(y)) for y in reversed(samples)]
    cover.yz('yellow', XW,XE,path)
    ob = cover.done()
    ob['height_m'] = b.ROOF
    ob['crossing'] = f'{b.CROSS_SHOT} f{b.CROSS_FRAME}'
    # The top is smooth except for two rolled edges.
    for p in list(ob.data.polygons)[len(samples)+1:-2]:
        p.use_smooth = True
    flashing = Batch('Flashing', root, mats)
    for sign in SIDES:
        y = RIDGE_Y+sign*w
        z = arch_z(w)
        flashing.box('earth', (b.RIDGE[0],y,z+.044), (XE-XW,.039,.038))
        flashing.rod('yellow',(XW,y,z+.08),(XE,y,z+.08),.027,10)
    flashing.done()


def service_end(root, mats):
    """Removable end of the hoisting machinery house, standing lap joints,
    stainless kick-out below the arch and two unequal sets of catches.
    """
    g = Batch('EndSheets',root,mats)
    x = XE
    z = paint.GABLE_Z
    for i,y in enumerate(paint.GABLE_SEAMS):
        top = arch_z(y)-.102
        # Outward fold, rust in the lap and a crease with a lit edge.
        g.yz('hem',x-.003,x+.014,[(y-.024,.991),(y+.018,.991),
                                     (y+.018,top),(y-.024,top)])
        g.box('yellow' if i!=3 else 'fresh',(x+.019,y-.009,(.995+top)*.5),
              (.044,.031,top-.995),(0.,0.,-.34))
        for j in range(1,1+int((top-1.035)/.296)):
            zz = 1.006+.294*j
            g.rod('hem' if (j+i)%7 else 'zinc',(x+.021,y-.012,zz),
                  (x+.044,y-.012,zz),.017,6)
    for d in SIDES:
        g.box('hem',(x+.013,d*(RY-.039),1.535),(.063,.102,1.131))
        g.box('yellow',(x+.041,d*(RY-.048),1.537),(.049,.066,1.126))
        g.box('yellow',(x-.036,d*RY,1.531),(.078,.048,1.096))
        # Clip on the corner channel and rolled bead on its outside edge.
        g.box('hem',(x+.035,d*(RY-.027),1.993),(.135,.18,.139))
        for v in (-.031,.031):
            g.rod('zinc',(x+.098,d*(RY-.038)+v,1.994),
                  (x+.123,d*(RY-.038)+v,1.994),.019,6)
        g.rod('fade',(x-.003,d*(RY+.02),1.013),(x-.003,d*(RY+.02),1.958),.024)
    g.box('earth',(x+.019,0,z-.013),(.045,5.232,.018))
    g.box('yellow',(x+.032,0,z+.01),(.036,5.243,.035),(0,.27,0))
    # The bottom section is removable, secured by draw latches.
    for i,(y,a) in enumerate(paint.LATCHES):
        g.box('hem',(x+.033,y,a),(.052,.141,.247))
        g.box('zinc' if i==2 else 'yellow',(x+.064,y,a-.012),(.039,.084,.151))
        g.rod('iron',(x+.072,y-.089,a+.047),(x+.072,y+.089,a+.047),.024)
        g.rod('tin' if i==2 else 'earth',(x+.095,y,a+.052),
              (x+.108,y-.014,a-.105),.019)
    # Small paired fasteners left of the centre seam.
    for y in paint.STUD_PAIRS:
        for u in (-.048,.048):
            g.rod('hem',(x-.003,y+u,1.051),(x+.019,y+u,1.051),.02,6)
    g.done()


def drip_edge(root, mats):
    """The bright narrow strip is the returned edge of the end flashing."""
    edge = Batch('Apron', root,mats)
    for mat,section in (
        ('hem',[(-.017,-.116),(.043,-.116),(.064,-.079),(.057,.016),(-.017,.016)]),
        ('yellow',[(.052,-.021),(.095,-.021),(.106,.019),(.096,.033),(.028,.033),(.028,.011)]),
        ('earth',[(.041,-.108),(.062,-.108),(.068,-.083),(.045,-.078)]),
        ('tin',[(.077+.026*cos(tau*j/12),-.054+.025*sin(tau*j/12)) for j in range(12)])):
        rings = []
        for i in range(65):
            a = pi*i/64
            rings.append([(XE+x,(RY+t)*cos(a),SPRING+(RZ+t)*sin(a)) for x,t in section])
        edge.loft(mat,rings,mat=='tin')
    for j in range(16):
        a = (j+.25)*pi/16
        y,z = (RY-.013)*cos(a), SPRING+(RZ-.013)*sin(a)
        edge.rod('hem',(XE+.088,y,z),(XE+.119,y,z),.021,6)
    edge.done()


def ribs(root,mats):
    ferrules = Batch('RibFeet',root,mats)
    for j,x in enumerate(RIB_X):
        rib = pad('Roof rib'+('' if j==0 else '.%03d'%j))
        key = 'fade' if j in (4,7) else 'yellow'
        if j in paint.BLACK_SEAMS:
            key = 'lead'
        rib.data.materials[0] = mats[key]
        for d in SIDES:
            y = d*RY
            # Split saddle. A turned lip sheds water onto the vertical wall.
            ferrules.box('earth' if j in paint.RUST_RIBS else 'hem',
                         (x,y+d*.027,2.14),(.12,.08,.161))
            ferrules.box('yellow',(x,y+d*.069,2.148),(.109,.047,.121))
            ferrules.rod('zinc',(x,y+d*.085,2.118),(x,y+d*.115,2.118),.023,6)
            for i in (3,8):
                t = i*pi/32
                yy,zz = d*1.004*RY*cos(t), SPRING+RZ*sin(t)+.013
                n = Vector((0,d*RZ*cos(t),RY*sin(t))).normalized()
                p = Vector((x,yy,zz))
                ferrules.rod('hem', p,p+n*.046,.047)
                ferrules.rod('yellow',p+n*.038,p+n*.066,.024,6)
    ferrules.done()


def louvres(mats):
    """Shape the square stock in the two original banks into tilted vanes."""
    mesh = pad('Crane.Crane paint').data
    for v in mesh.vertices:
        x,y,z = v.co
        if not (8.81<x<10.66 and abs(y)>2.67 and 1.30<z<2.20):
            continue
        j = round((x-8.90)/.129)
        side = 1 if y>0 else -1
        centre = 8.90+.129*j
        u,vv = x-centre,y-side*2.733
        scale = -.13 if j==3 else .38
        # The lips are the narrow returns on the ends of pressed shutters.
        # Recess the two banks between their guides.
        v.co.x = centre+scale*u-side*.082*vv
        v.co.y = side*(2.789+1.524*u)+.021*vv
    mesh.update()
    start = len(mesh.materials)
    for tone in ('vent','earth','hem','iron','fresh','brake'):
        mesh.materials.append(mats[tone])
    for face in mesh.polygons:
        x,y,z = face.center
        if x>XE and abs(y)<.746 and z>3.:
            k = round((z-paint.GRILLE_Z)/.055+5.5)
            # Shadow from the angle of the blades, the last one's zinc edge.
            if face.normal.x>.97:
                face.material_index = start+(3 if k==2 else 2)
            else:
                face.material_index = start+(1 if face.normal.z<0 else 0)
        elif 8.80<x<10.69 and abs(y)>2.67 and 1.30<z<2.21:
            # The return is in the shade. A narrower nose catches the wash.
            face.material_index = start+(0 if abs(face.normal.y)>.8 else 5)


def vent_hoods(root,mats):
    covers = Batch('VentHoods',root,mats)
    zc = paint.GRILLE_Z
    for d in SIDES:
        # Shadowed angle supports and removable screen keepers.
        y = d*.758
        covers.box('earth',(XE+.119,y,zc+.295),(.191,.029,.123))
        covers.rail('hem',(XE+.204,y,zc+.282),(XE+.088,y,zc+.15),.03,.057)
        for h in (-.292,0.,.288):
            covers.rod('iron',(XE+.156,y,zc+h),(XE+.181,y,zc+h),.023,6)
        covers.box('hem',(XE+.17,y,zc-.359),(.068,.078,.086))
        xc = 8.9+.129*(LOUVRES-1)/2
        covers.box('yellow',(xc,d*2.806,2.293),(2.021,.272,.039),(-d*.12,0,0))
        covers.box('primer',(xc,d*2.925,2.244),(2.009,.043,.077))
        covers.box('oil',(xc,d*2.899,2.161),(1.799,.11,.087))
        covers.box('primer',(xc,d*2.899,1.802),(1.811,.08,.053))
        covers.box('iron',(xc,d*2.913,1.76),(1.809,.082,.049))
        covers.box('earth',(xc,d*2.944,1.807),(1.838,.05,.066))
        for h in (-.92,.92):
            covers.box('primer',(xc+h,d*2.814,1.736),(.092,.142,.994))
            for z in (1.32,1.743,2.134):
                covers.rod('zinc',(xc+h,d*2.865,z),(xc+h,d*2.893,z),.022,6)
        covers.box('yellow',(xc,d*2.799,1.267),(1.956,.212,.052))
        covers.box('oil',(xc,d*2.877,1.336),(1.823,.127,.096))
    covers.rod('tin',(XE+.199,-.803,zc-.327),(XE+.199,.803,zc-.327),.025,10)
    covers.box('fresh',(XE+.236,.461,zc+.354),(.011,.384,.051))
    covers.done()


def sole_beams(root, mats):
    """Crossmembers between the long rails and clamping ironwork below."""
    steel = Batch('Sole',root,mats)
    for j,x in enumerate(RIB_X[1:]):
        size = .182 if j%3==0 else .114
        steel.box('primer',(x,0,.744),(.063,3.597,.223))
        steel.box('hem' if j in (1,4,5) else 'earth',(x,0,.618),(size,3.65,.049))
        for d in SIDES:
            steel.box('primer',(x,d*1.708,.74),(.19,.123,.226))
            steel.box('hem',(x,d*2.181,.798),(.134,.886,.116))
            steel.box('earth',(x,d*2.181,.733),(.184,.896,.043))
            steel.rod('zinc',(x,d*2.492,.722),(x,d*2.492,.677),.031,6)
    # Conduit across the front, ending in two raised enclosures.
    steel.box('primer',(10.277,.571,.716),(.56,.62,.295))
    steel.box('iron',(10.277,.571,.565),(.574,.64,.048))
    steel.box('earth',(5.23,.553,.705),(.286,.473,.31))
    # Keep the external pair below the cross beams. The low removable
    # span of STEEL's railing clears the tube clamps by the sixth rib.
    for i in range(2):
        y = .414+.227*i
        r = .052-i*.011
        z = .523-.009*i
        metal = 'oxideTin' if i else 'iron'
        # Rigid pipe elbows into the two sealed terminal boxes.
        a = (5.317,y,.669)
        for q in ((5.423,y,.669),(5.467,y,.549),(5.518,y,z),
                  (9.772,y,z),(9.852,y,.558),(9.945,y,.674),(10.056,y,.674)):
            steel.rod(metal,a,q,r,10)
            a = q
        for x in (5.37,9.998):
            steel.rod('scale',(x-.031,y,.669),(x+.031,y,.669),r+.033,8)
        for x in RIB_X[4:8]:
            steel.rod('wire',(x-.046,y,z),(x+.046,y,z),r+.019,12)
        steel.rod('zinc',(8.011,y,z),(8.168,y,z),r+.016,10)
    for x in RIB_X[4:8]:
        steel.box('scale',(x,.522,.594),(.137,.557,.058))
        for y in (.316,.779):
            steel.rod('iron',(x,y,.572),(x,y,.478),.027,8)
            steel.rod('zinc',(x,y,.507),(x,y,.469),.044,6)
    # Removable inspection cover between the two fender rails.
    x,y = 9.83,-.802
    for d in SIDES:
        steel.box('primer',((RIB_X[7]+RIB_X[8])/2,y+.373*d,.787),
                  (RIB_X[8]-RIB_X[7]-.057,.118,.091))
    steel.box('resin',(x,y,.633),(.786,.881,.272))
    steel.box('scale',(x,y,.489),(.84,.946,.079))
    steel.box('oldRed',(x,y,.438),(.786,.873,.04))
    for a in SIDES:
        for d in SIDES:
            xx,yy = x+.323*a,y+.335*d
            steel.rod('zinc',(xx,yy,.441),(xx,yy,.379),.04,6)
    steel.rod('iron',(x-.212,y,.419),(x-.212,y,.319),.044,10)
    steel.rod('iron',(x+.212,y,.419),(x+.212,y,.319),.044,10)
    steel.rod('oxideTin',(x-.237,y,.342),(x+.237,y,.342),.046,10)
    steel.done()


def grilles(root, mats):
    """Set the existing twelve blades into a hooded high-level extractor."""
    g = Batch('EndGrilles', root, mats)
    bank = pad('Crane.Crane paint').data
    frame = pad('Crane.Galvanized').data
    zc = paint.GRILLE_Z
    # The slats and two end channels are islands of the batched steelwork.
    for v in bank.vertices:
        p = v.co
        if p.x>XE-.05 and abs(p.y)<.74 and 2.09<p.z<3.0:
            j = round((p.z-2.14)/.073)
            u,vz = p.x-11.562, p.z-(2.14+.073*j)
            p.x = XE+.089+1.35*u
            p.z = zc+(j-5.5)*.055+.293*vz-.278*u+.0055*(-1)**j
    bank.update()
    for v in frame.vertices:
        p = v.co
        if p.x>XE-.05 and abs(p.y)<.81:
            p.x = XE+.085+(p.x-11.56)*1.84
            p.z = zc+(p.z-2.57)*.79
    frame.update()
    for side, x in ((1,XE),(-1,XW)):
        g.box('seal',(x+side*.013,0,zc),(.031,1.50,.713))
        if side<0:
            for j in range(BLADES):
                g.box('hem',(x-.073,0,zc+(j-5.5)*.055),(.1,1.43,.017),(0,-.38,0))
            for y in (-.74,.74):
                g.box('hem',(x-.08,y,zc),(.16,.09,.74))
        g.box('vent',(x+side*.079,0,zc),(.121,.035,.687))
        if side>0:
            g.box('lead',(x+.148,-.079,zc),(.048,.046,.662))
            for h in (-.262,.257):
                g.rod('iron',(x+.169,-.079,zc+h),(x+.189,-.079,zc+h),.023,6)
        # Drip folds on the louvre lips split the fine slats into three banks.
        for j in (-2,2):
            g.box('hem',(x+side*.147,0,zc+.055*j),(.052,1.472,.038))
            g.box('yellow',(x+side*.178,0,zc+.055*j-.004),(.021,1.493,.027),(0,side*.18,0))
        g.box('earth',(x+side*.084,0,zc-.366),(.175,1.58,.061))
        g.box('tin',(x+side*.151,0,zc-.337),(.102,1.573,.027),(0,.13*side,0))
        g.box('yellow',(x+side*.114,0,zc+.397),(.24,1.745,.059),(0,.095*side,0))
        g.box('hem',(x+side*.226,0,zc+.348),(.022,1.738,.046))
    g.done()


def side_fittings(root, mats):
    windows = Batch('Sash', root, mats)
    curtain = Batch('LouvreFrames', root, mats)
    glass = pad('Crane.Glazing').data
    first = len(glass.materials)
    for key in ('glass','haze','grit'):
        glass.materials.append(mats[key])
    for i, face in enumerate(glass.polygons):
        pane = i//6
        if pane in DUSTY_GLASS:
            face.material_index = first+DUSTY_GLASS.index(pane)
    for side in SIDES:
        for j in range(PANES):
            x = 2.13+j*1.10
            for d in SIDES:
                windows.box('seal',(x+d*.326,side*2.795,1.863),(.041,.056,.595))
                windows.box('seal',(x,side*2.795,1.863+d*.272),(.672,.053,.039))
            windows.box('tin',(x,side*2.801,1.553),(.756,.119,.037),(-.094*side,0,0))
            windows.box('hem',(x,side*2.79,2.173),(.762,.158,.057))
        y = side*2.736
        xc = 8.90+.129*(LOUVRES-1)/2
        curtain.box('oil',(xc,side*2.70,1.75),(1.825,.033,.916))
        for d in SIDES:
            curtain.box('hem',(xc+d*.943,y,1.75),(.078,.154,1.01))
            curtain.box('hem',(xc,y,1.75+d*.484),(1.921,.154,.073))
        # Lower sill and continuous shade under the cabin.
        curtain.box('oil',(b.RIDGE[0],side*2.714,.849),(9.995,.116,.145))
        curtain.box('yellow',(b.RIDGE[0],side*2.747,.926),(10.,.129,.071))
    windows.done()
    curtain.done()


def end_hardware(root, mats):
    """Extractor disconnect, sealtight elbow and two pulls on the removable
    lower panels. All dimensions and locations are reconstructed. The old
    gable panel remains the weather skin and the centre stays clear.
    """
    f = Batch('DamperControl',root,mats)
    x = XE
    y = 1.438
    z = 2.569
    # The overhanging lid, its shadow line, and lower gland.
    f.box('lead',(x+.022,y,z),(.047,.354,.435))
    f.box('agedGold',(x+.073,y,z),(.109,.287,.385))
    f.box('caulk',(x+.135,y,z),(.023,.295,.378))
    f.box('fresh',(x+.156,y,z),(.041,.301,.355))
    f.box('fade',(x+.11,y,z+.196),(.207,.347,.046),(0.,.115,0.))
    for i in SIDES:
        for j in SIDES:
            u = y+i*.109
            v = z+j*.142
            f.rod('oxideTin',(x+.172,u,v),(x+.204,u,v),.022,6)
    f.rod('iron',(x+.097,y,z-.189),(x+.097,y,z-.276),.057,8)
    f.rod('wire',(x+.097,y,z-.25),(x+.097,y,z-.303),.034)
    # Radius of the conduit bend follows the stand-off below the vent.
    def elbow(points,radius,mat):
        a = points[0]
        for c in points[1:]:
            f.rod(mat,(x+.088,*a),(x+.088,*c),radius,10)
            a = c
    path = [(.773,3.594),(y-.161,3.594)]
    for i in range(1,8):
        a = pi*i/14
        path.append((y-.161+.161*sin(a),3.433+.161*cos(a)))
    elbow(path+[(y,z+.202)],.031,'oxideTin')
    f.rod('wire',(x+.088,.748,3.594),(x+.088,.906,3.594),.057,8)
    f.rod('zinc',(x+.088,y,z+.182),(x+.088,y,z+.301),.049,8)
    for a in (3.394,2.973):
        f.box('lead',(x+.041,y,a),(.088,.146,.063))
        f.rod('iron',(x+.087,y,a-.029),(x+.087,y,a+.029),.046,10)
    f.done()

    p = Batch('Pulls',root,mats)
    for i,a in enumerate((-1.322,1.245)):
        # One pair of galvanised replacements, slightly brighter than
        # those fasteners on the other pull.
        for d in SIDES:
            y = a+d*.137
            p.box('lead',(x+.014,y,1.421),(.033,.093,.173))
            p.rod('iron',(x+.027,y,1.421),(x+.133,y,1.421),.033,10)
            for h in (-.056,.056):
                p.rod('earth' if i==0 else 'zinc',(x+.023,y,1.421+h),
                      (x+.046,y,1.421+h),.02,6)
        p.rod('wire' if not i else 'tin',(x+.125,a-.153,1.421),
              (x+.125,a+.153,1.421),.029,10)
    for j,y in enumerate((-2.237,-.897,.891,2.226)):
        p.box('hem',(x+.042,y,1.054),(.086,.218,.129))
        p.rod('iron',(x+.085,y-.154,.999),(x+.085,y+.154,.999),.042,10)
        for d in SIDES:
            p.rod('agedGold' if j!=1 else 'oxideTin',(x+.085,y+.038*d,.999),
                  (x+.085,y+.128*d,.999),.052,10)
    p.done()


def pressed_edges(root,mats):
    """Turned edges of the lower hatch and galvanized rail below the fan.
    The lip casts a narrow shadow across the removable bottom course.
    """
    p = Batch('Hatch', root, mats)
    x = XE
    h = paint.GABLE_Z
    # Hemmed drip and the spring clips retaining the middle section.
    p.box('earth',(x+.044,0,h-.038),(.071,5.202,.061))
    p.box('agedGold',(x+.064,0,h+.006),(.098,5.247,.042),(0.,.074,0.))
    p.rod('hem',(x+.111,-2.615,h-.017),(x+.111,2.618,h-.017),.026,10)
    for i,y in enumerate((-.855,.856)):
        p.box('lead',(x+.04,y,1.956),(.079,.162,.181))
        p.rod('oxideTin',(x+.112,y-.09,h-.043),(x+.112,y+.09,h-.043),.046,10)
        p.rod('zinc' if i==0 else 'iron',(x+.078,y,1.93),(x+.127,y,1.93),.037,6)
    # A swaged return across the lower edge. One pull has been re-set on
    # a galvanized patch with a slipped washer.
    for i,(a,c) in enumerate(((-2.563,-1.944),(-1.712,-.985),(-.762,.778),
                              (.996,1.704),(1.946,2.571))):
        y = (a+c)*.5
        p.box('hem',(x+.018,y,1.168),(.044,c-a,.077))
        p.rod('fade' if i!=3 else 'agedGold',(x+.034,a,1.194),(x+.034,c,1.194),.029,10)
    p.box('oxideTin',(x+.014,1.242,1.427),(.037,.517,.268),(-.034,0.,0.))
    p.box('lead',(x+.034,1.242,1.425),(.018,.46,.221),(-.034,0.,0.))
    for dy,dz in ((-.192,-.086),(.192,.086),(.184,-.07),(-.196,.081)):
        p.rod('zinc',(x+.039,1.242+dy,1.427+dz),(x+.067,1.242+dy,1.427+dz),.025,6)
    # Seal the disconnect cable into the skin on the side with the
    # conduit. Turn the elbow through the panel instead of leaving a stub.
    y = 1.438
    p.rod('scale',(x-.009,y,2.258),(x+.104,y,2.258),.036,10)
    p.rod('lead',(x-.009,y,2.258),(x+.045,y,2.258),.087,12)
    # Slightly kicked out return to shed rain below the extractor.
    z = paint.GRILLE_Z
    p.box('scale',(x+.128,0,z-.412),(.149,1.604,.058))
    p.box('oxideTin',(x+.199,0,z-.375),(.099,1.642,.042),(0.,-.12,0.))
    p.rod('tin',(x+.224,-.829,z-.38),(x+.224,.818,z-.38),.021,10)
    for d in SIDES:
        p.box('lead',(x+.145,d*.832,z+.002),(.062,.045,.78))
        p.rod('zinc',(x+.165,d*.832,z+.258),(x+.202,d*.832,z+.258),.031,6)
        p.rod('iron',(x+.165,d*.832,z-.258),(x+.202,d*.832,z-.258),.031,6)
    p.done()


def lap_flashing(root,mats):
    """Gasket skirts of the exposed three oil-blackened seams. The shared
    ten round stiffeners remain visible along the top of each lap.
    """
    g = Batch('VaultLaps',root,mats)
    for j in paint.BLACK_SEAMS:
        x = RIB_X[j]
        # The skirt follows the actual segmented vault, working upward
        # from the eave to where the sides of the ridge cover return.
        for d in SIDES:
            u = d*.033
            w = d*(.149 if d<0 else .105)
            profile = [(u,-.002),(u,.025),(w,.019),(w,-.003)]
            if d<0:
                profile.reverse()
            rings = []
            for i in range(13):
                a = pi*i/32
                y,z = -RY*cos(a), SPRING+RZ*sin(a)
                normal = Vector((0.,-RZ*cos(a),RY*sin(a))).normalized()
                rings.append([Vector((x+offset,y,z))+height*normal for offset,height in profile])
            g.loft('caulk' if d==1 else 'rope',rings)
        # Zinc clips over the lower ends and one lap joint.
        for i in (1,7 if j==2 else 8):
            a = pi*i/32
            p = Vector((x,-RY*cos(a),SPRING+RZ*sin(a)))
            normal = Vector((0.,-RZ*cos(a),RY*sin(a))).normalized()
            r = Z_AXIS.rotation_difference(normal).to_matrix()
            g.box('lead',p+.019*normal,(.258,.137,.062),r)
            g.box('agedGold' if j!=5 else 'oxideTin',p+.061*normal,(.153,.097,.037),r)
            for d in SIDES:
                v = p+Vector((.099*d,0.,0.))
                g.rod('iron',v+normal*.049,v+normal*.079,.024,6)
    g.done()


def lower_flange(root, mats):
    btm = Batch('Counterweight',root,mats)
    btm.box('oil',(XE-.024,0,.826),(.188,5.394,.192))
    btm.box('hem',(XE-.06,0,.941),(.229,5.38,.077))
    btm.box('yellow',(XE+.064,0,.973),(.077,5.425,.082))
    btm.box('primer', (XE-.152,0,.667),(.27,4.254,.158))
    for j in range(KEEPERS):
        y = (j-(KEEPERS-1)/2)*.979
        btm.box('iron',(XE-.003,y,.731),(.138,.173,.24))
        for d in (-.059,.059):
            btm.rod('zinc',(XE+.064,y,.731+d),(XE+.104,y,.731+d),.036,6)
    btm.done()


def pendulum(length=FALL_LENGTH, gain=1., offset=0):
    """Sample one short physical pendulum, common time history across cuts.

    Four falls keep the block parallel. The brief push is broad compared with
    the acoustics, with the 2.16 m pendulum integrating out rapid buffeting.
    Only the small arc displacement is stored. Units here are metres, seconds.
    """
    r = random.Random(SEED+offset)
    hz = 160
    h = 1./hz
    start = -4.
    pts = []
    x = y = vx = vy = wx = wy = 0.
    k = 9.81/length
    for i in range(int((b.END_T+1-start)*hz)):
        t = start+i*h
        pressure = exp(-((t-10.96)/.80)**2)
        wx = .88*wx+r.gauss(0.,.32)
        wy = .91*wy+r.gauss(0.,.30)
        q = .022+.061*pressure
        ax = q*wx-.056*pressure
        ay = q*wy+.009+.130*pressure
        vx += h*(gain*ax-k*x-.6*vx)
        vy += h*(gain*ay-k*y-.6*vy)
        x += h*vx
        y += h*vy
        pts.append(Vector((x,y,length-sqrt(length**2-x*x-y*y))))
    for f,t in b.samples(pre=1,end=1):
        u = (t-start)*hz
        yield f,pts[int(u)].lerp(pts[int(u)+1],u-int(u))


def hoist_motion(root):
    """Single keyed control. Modifier indices select only the lower sockets."""
    control = bpy.data.objects.new('CROWN_HookArc',None)
    control.empty_display_size = .2
    bpy.context.collection.objects.link(control)
    control.parent = root
    for name in ('Crane.Iron','Crane.Crane paint'):
        obj = pad(name)
        lower = [v.index for v in obj.data.vertices if v.co.z < -1.]
        h = obj.modifiers.new('CROWN_Falls','HOOK')
        h.object = control
        h.matrix_inverse = Matrix.Identity(4)
        h.falloff_type = 'NONE'
        h.vertex_indices_set(lower)
    for name in ('Hook block','Crane hook'):
        follow = pad(name).constraints.new('COPY_LOCATION')
        follow.name = 'CROWN_Suspension'
        follow.target = control
        follow.target_space = follow.owner_space = 'LOCAL'
        follow.use_offset = True
    for f,pos in pendulum(gain=1.31):
        control.location = pos
        control.keyframe_insert('location',frame=f)
    return control


def trolley(root, mats):
    """Trolley rides inner running beams. Two pairs of flanged lead wheels."""
    tr = Batch('Trolley',root,mats)
    x = HOOK_X
    tr.box('primer',(x,0,.752),(.237,1.25,.117))
    for y in (-.311,0,.311):
        tr.box('iron',(x,y,.497),(1.24,.079,.202))
    for side in SIDES:
        tr.box('iron',(x+side*.619,0,.497),(.095,1.313,.186))
        tr.rod('zinc',(x+side*.372,-.383,.504),(x+side*.372,.383,.504),.068,14)
        tr.box('hem',(x,side*.642,.714),(1.402,.112,.485))
        for d in SIDES:
            a = x+side*.515
            y = d*.63
            tr.rod('iron',(a,y-.11,.798),(a,y+.11,.798),.175,16)
            tr.rod('zinc',(a,y-.123,.798),(a,y+.123,.798),.073,10)
    for d in SIDES:
        for side in SIDES:
            a = x+side*.37
            y = d*.17
            m = 'oil' if d==-1 else 'wire'
            tr.rod(m,(a,y-.045,.504),(a,y+.045,.504),.165,24)
            for i in SIDES:
                u = y+.053*i
                tr.rod('iron',(a,u-.01,.504),(a,u+.01,.504),.195,24)
            tr.rod('hem',(a,y-.088,.504),(a,y+.088,.504),.085,12)
            tr.rod('zinc',(a,y-.101,.504),(a,y+.101,.504),.043,6)
    tr.done()

    # Turn the two shared lower drum blanks into transverse cheeks on
    # the load pin. Preserve their centres, radius and attachment.
    yellow = pad('Crane.Crane paint').data
    drums = [v for v in yellow.vertices if v.co.z < -1.]
    for i,v in enumerate(drums):
        side = -1. if i<len(drums)//2 else 1.
        p = v.co
        p.y,p.z = side*.17-(p.z+1.65)*.39,p.y-side*.17-1.65
    yellow.update()
    control = hoist_motion(root)
    hanging = Batch('HookCheeks',control,mats)
    for d in SIDES:
        y = d*.233
        hanging.box('hem', (x,y,-1.616),(.498,.067,.32))
        hanging.rod('yellow',(x,y,-1.612),(x,y+d*.067,-1.612),.154,18)
        hanging.rod('oil',(x,y+.059*d,-1.612),(x,y+.083*d,-1.612),.091,16)
        hanging.rod('zinc',(x,y+.082*d,-1.612),(x,y+.104*d,-1.612),.056,6)
    hanging.rod('iron',(x,0,-1.788),(x,0,-1.981),.127,14)
    hanging.rod('wire',(x,0,-1.871),(x,0,-1.937),.147,14)
    hanging.rail('zinc', (x,0,-2.042),(x+.285,0,-2.379),.066,.027)
    # Bolted keepers bridge each pair of cheeks, with dark flared
    # fairleads around the two working reaches of each sheave. Only
    # these short sleeves move with the block, the falls pivot above.
    for d in SIDES:
        y = d*.17
        for sgn in SIDES:
            u = x+sgn*.206
            hanging.rod('iron',(u,y,-1.46),(u,y,-1.33),.058,10,.047)
            hanging.rod('rope',(u,y,-1.357),(u,y,-1.311),.061,10,.069)
            hanging.box('scale',(u,d*.237,-1.462),(.118,.117,.087))
            hanging.rod('resin',(u,d*.299,-1.483),(u,d*.327,-1.483),.059,12)
            hanging.rod('oxideTin',(u,d*.323,-1.483),(u,d*.356,-1.483),.038,6)
        # Open rounded shroud outside the load pin, where the block
        # knocks against the guides. The end of the axle protrudes.
        hood = []
        for i in range(17):
            a = pi*i/16
            hood.append([(x+r*cos(a),d*y1,-1.613+r*sin(a))
                         for r,y1 in ((.253,.258),(.253,.363),(.216,.363),(.216,.258))])
        if d<0:
            hood.reverse()
        hanging.loft('lead',hood)
        hanging.rod('scale',(x,d*.328,-1.612),(x,d*.372,-1.612),.083,12)
        hanging.rod('iron',(x,d*.355,-1.612),(x,d*.408,-1.612),.048,8)
    # The outermost backing plate shields the retaining nut. Its
    # edge and the four short wire-rope sockets move with the cheeks.
    hanging.rod('brake',(x,-.376,-1.612),(x,-.415,-1.612),.184,18)
    hanging.rod('earth',(x,-.411,-1.612),(x,-.461,-1.612),.091,12)
    hanging.rod('zinc',(x,-.456,-1.612),(x,-.485,-1.612),.049,6)
    hanging.done()
    # Oiled working reaches and a sun-dulled return. Leave the cast
    # hook and grease-darkened pin distinct from the yellow block.
    pad('Crane hook').data.materials[0] = mats['scale']
    pad('Hook block').data.materials[0] = mats['fresh']
    cable = pad('Crane.Iron').data
    cable.materials.append(mats['rope'])
    for face in cable.polygons[:30]:
        face.material_index = len(cable.materials)-1


def reeve(wheel, mats, head):
    """Lead the lanyard around the rim, then along the east side of the
    guardrail post. The parked line only ever sees this one reeving.
    The shared origins, keys and hook-up to the two tethers stay in place.
    """
    # All three wire and bracket transforms here are relative to Pad.L.
    origin = Vector(b.CRANE_ORIGIN)
    centre = Vector(s.LUT_SHEAVE)
    wire = pad('Hoist wire')
    sheave = pad('Sheave support')
    cable = pad('Retrieve')
    radius = .162                        # .152 m pulley plus the steel lay
    def tangent(p, sign):
        v = p-centre
        v.x = 0.
        axial = radius**2 / v.length
        v.normalize()
        d = sign*sqrt(radius**2-axial**2)
        return v*axial+Vector((0,-v.z,v.y))*d
    def move_ring(obj, top, aim):
        # Preserve the lay diameter and the IDs of the original vertices.
        me = obj.data
        rim = [p for p in me.vertices if (p.co.z>0)==top]
        ring = sum((p.co for p in rim),Vector())/len(rim)
        move = obj.matrix_basis.inverted() @ aim - ring
        for p in rim:
            p.co += move
        me.update()
    feed = wire.matrix_basis @ Vector((0,0,max(p.co.z for p in wire.data.vertices)))
    lead = feed + Vector((.148,-.086,-.025))
    a = tangent(head+origin,-1)
    b1 = tangent(lead,1)
    move_ring(cable,True,centre+a)
    move_ring(wire,False,centre+b1)
    move_ring(wire,True,lead)
    for line in (wire,cable,pad('TetherE'),pad('TetherW')):
        line.data.materials[0] = mats['brake']
    # Separately formed arc in the exposed groove. Two crimped ferrules
    # below it and the take-up pin in the fairlead at the north end.
    last = centre+a-origin
    for j in range(1,SHEAVE_ARC+1):
        pt = centre-origin+a.slerp(b1,j/SHEAVE_ARC).normalized()*radius
        wheel.rod('brake',last,pt,.012)
        last = pt
    up = (centre+a-origin-head).normalized()
    for d in (.259,.333):
        wheel.rod('wire',head+d*up,head+(d+.041)*up,.021)
    wheel.rod('brake',lead-origin,feed-origin,.012)
    axle = feed-origin + Vector((.122,-.074,-.009))
    wheel.rod('wire',axle-Z_AXIS*.122,axle+Z_AXIS*.122,.051,12)
    wheel.rod('iron',axle-Z_AXIS*.147,axle-Z_AXIS*.119,.079,16)
    wheel.rod('iron',axle+Z_AXIS*.115,axle+Z_AXIS*.148,.079,16)

    # Terminate the shared central strut on the flange with a bolted shoe.
    # Trim its inboard end square to the beam. Its pivot remains untouched.
    front = -b.COLUMN_HALF-.1455
    wheel.box('primer',(0,front-.011,-.349),(.255,.028,.287))
    for i in SIDES:
        for j in SIDES:
            wheel.rod('iron',(.096*i,front-.022,-.349+.107*j),
                      (.096*i,front-.067,-.349+.107*j),.021,6)
    m = sheave.matrix_basis
    for vert in sheave.data.vertices:
        if vert.co.z<0:
            vert.co.z += (origin.y+front-.015-(m@vert.co).y)/m[1][2]
    sheave.data.update()
    return up


def retrieve(root, mats):
    """Support for the Q-ball lanyard, preserving the shared keyed transforms."""
    wheel = Batch('SheaveFork',root,mats)
    x,y,z = Vector(s.LUT_SHEAVE)-Vector(b.CRANE_ORIGIN)
    for d in SIDES:
        a = x+.061*d
        wheel.rod('earth',(a,y,z),(a+d*.022,y,z),.17,24)
        wheel.rod('iron',(a+d*.015,y,z),(a+d*.124,y,z),.078,12)
        # End the side cheeks on the south beam's outer flange.
        front = -b.COLUMN_HALF-.1455
        wheel.rail('red',(a+d*.049,y,z),(d*.268,front-.024,-.368),.064,.132)
        wheel.box('primer',(d*.268,front-.011,-.368),(.221,.028,.341))
        for i in SIDES:
            for j in SIDES:
                x1,z1 = d*.268+.073*i,-.368+.119*j
                wheel.rod('iron',(x1,front-.022,z1),(x1,front-.068,z1),.026,6)
        wheel.rod('tin',(a+d*.12,y,z),(a+d*.154,y,z),.053,6)
    # Wire coming off the top of the shared sheave ends in a fairlead.
    wheel.rail('primer',(0,-2.97,1.366),(0,-1.93,1.027),.133,.136)
    wheel.box('iron',(0,-2.94,1.36),(.311,.217,.293))
    wheel.rod('wire',(-.188,-2.967,1.351),(.188,-2.967,1.351),.067,12)
    # The cap is fully retrieved before this scene. Bed a thimble and
    # swage into the two-to-one junction already on the shared wire.
    mid = pad('Retrieve').location
    head = 2*mid-Vector(s.LUT_SHEAVE)-Vector(b.CRANE_ORIGIN)
    u = reeve(wheel,mats,head)
    wheel.rod('wire',head+.091*u,head+.191*u,.029,10)
    wheel.rod('iron',head+.044*u,head+.113*u,.047,10)
    wheel.rod('earth',head+.007*u,head+.063*u,.038,10)
    wheel.rod('iron',head-.067*Y_AXIS,head+.067*Y_AXIS,.042,10)
    wheel.rod('zinc',head-.095*Y_AXIS,head+.095*Y_AXIS,.023,6)
    wheel.done()


def ladders(root, mats):
    ld = Batch('Access',root,mats)
    # Service access on the mast frame and at two jib joints.
    for x, y, bottom, top, m in LADDER_POINTS:
        for sign in SIDES:
            a = x+sign*.272
            ld.box(m,(a,y,(bottom+top)*.5),(.051,.071,top-bottom))
            for z in (bottom+.062,top-.081):
                ld.rail('primer',(a,y,z),(a,1.938*(1 if y>0 else -1),z),.044,.052)
        count = round((top-bottom)/.305)
        for j in range(count):
            z = bottom+(j+.57)*(top-bottom)/count
            ld.rod('zinc' if j%5 else 'iron',(x-.271,y,z),(x+.271,y,z),.019)
    ld.done()


def jib(root, mats):
    detail = Batch('Galleries',root,mats)
    for d in SIDES:
        y = d*1.93
        # Leave a transverse break at the fixed west return rail.
        for a,c in ((b.JIB_X[0]+.056,-b.COLUMN_HALF-.042),(-b.COLUMN_HALF+.042,XW-.134)):
            detail.box('iron',((a+c)/2,d*1.64,1.048),(c-a,.55,.046))
            detail.box('hem',((a+c)/2,y,1.123),(c-a,.043,.134))
        for j in range(JIB_BAYS):
            x = b.JIB_X[0]+2*j
            detail.box('primer',(x,y,1.146),(.101,.103,.202))
        detail.box('primer',(-25.957,y,.813),(.121,.476,.611))
    detail.rod('oxideTin',(-16.28,-1.93,1.95),(-15.65,-1.93,1.95),.051,12)
    for x in (-16.228,-15.7):
        detail.rod('iron',(x-.026,-1.93,1.95),(x+.026,-1.93,1.95),.071,10)
        detail.rod('zinc',(x,-1.973,1.95),(x,-2.035,1.95),.031,6)
    # Terminate the galleries and brace the end of the cantilever.
    for z in (.828,1.57):
        detail.rail('red',(-25.975,-1.93,z),(-25.975,1.93,z),.124)
    detail.done()
    for i,(x0,x1,sag) in enumerate(FESTOONS):
        y = LOOP_Y
        line = sim.hang('CROWN_Festoon%02d'%(i+1),(x0,y,.695),(x1,y,.695),
                        sag=sag,radius=.037 if not i else .031,kink=.007,seed=SEED+i,
                        material=mats['tar'],collection=bpy.context.collection)
        line.parent = root
        # The local X axis of sim.hang is the chord through the gland centres.
        length = (x1-x0)*sag
        for f,p in pendulum(length,4.18,311+i):
            line.delta_rotation_euler.x = p.y/length
            line.keyframe_insert('delta_rotation_euler',index=0,frame=f)


def crown_z(x):
    return min(HIGH-.147,1.59+(x-b.JIB_X[0])*.178)


def flange_and_knees(root, mats):
    """Folded chord edges and connection plates. Keep the web openings clear."""
    web = Batch('Gussets',root,mats)
    rng = random.Random(SEED+1)
    # The outboard face of each upper node is scalloped to clear the chord.
    for d in SIDES:
        y = d*1.93
        for j in range(JIB_BAYS):
            x = b.JIB_X[0]+j*2
            h = crown_z(x)
            hh = crown_z(x+2)
            web.rail('resin',(x,y,h-.111),(x+2,y,hh-.111),.269,.038)
            web.rail('red',(x,y,h+.101),(x+2,y,hh+.101),.237,.029)
            # The cut-off corner leaves the diagonals visible.
            for high in (True,False):
                z = h if high else .862
                dz = -1 if high else 1
                w = .154 if j<6 else .194
                rise = .251 if j<6 else .342
                # Reduced webs beside the two fixed stair returns.
                if not high and j==11:
                    w = .126
                if not high and j==10:
                    rise = .165
                lip = .109 if high else .143
                section = [(-w,-.068),(w,-.068),(w,.123),
                           (.08,rise),(-.085,rise),(-w,.122)]
                if d==dz:
                    section.reverse()
                web.loft(('oldRed' if j in (3,6,9,10,13) else 'darkRed') if high else 'resin',
                         [[(x+u,y+d*(lip+t),z+v*dz) for u,v in section] for t in (-.014,.025)])
                for off in (-.092,.092):
                    m = 'iron' if rng.random()<.045 else 'primer'
                    web.rod(m,(x+off,y+d*(lip+.024),z),
                            (x+off,y+d*(lip+.062),z),.03,6)
                stud = z+dz*min(.173,.64*rise)
                web.rod('primer',(x,y+d*(lip+.023),stud),
                        (x,y+d*(lip+.059),stud),.027,6)
            # Inboard gusset and a transverse stiffener on the lower rail.
            web.box('resin',(x+.325,y+d*.157,.793),(.037,.094,.255))
            if j in (2,5,10,12):
                web.box('resin',(x+.591,y+d*.156,.779),(.039,.094,.251))
        # Pairs of tie bolts and an end stop at the terminus of each runway.
        xx = b.JIB_X[0]
        web.box('iron',(xx-.056,y,.842),(.107,.467,.613))
        web.box('hem',(xx-.117,y,.841),(.047,.487,.58))
        for i in SIDES:
            for k in SIDES:
                web.rod('primer',(xx-.13,y+.16*i,.842+.196*k),
                        (xx-.18,y+.16*i,.842+.196*k),.044,6)
        web.rod('seal',(xx-.135,y,.834),(xx-.306,y,.834),.165,14)
        # Tie each jib-end knee at the housing to the actual curved shell.
        web.rail('primer',(2.,y,5.31),(2.,y,arch_z(y)+.003),.097)
        web.box('primer',(2.,y,5.293),(.224,.289,.182))
        web.box('hem',(2.,y,arch_z(y)+.012),(.283,.222,.058),
                (-d*.864,0.,0.))
    web.rail('primer',(-.804,-1.92,5.238),(-.804,1.92,5.238),.15,.169)
    web.rail('red',(.877,-1.92,5.279),(.877,1.92,5.279),.147,.142)
    web.done()


def turntable(root, mats):
    """The two seating rims and the oiled band between the thrust races."""
    base = Batch('Race',root,mats)
    # Closed annular flange sections sitting a few mm in the existing casting.
    for material, r,z,d,h in (('primer',3.456,.023,.128,.105),
                              ('oil',3.476,.278,.033,.106),
                              ('wire',3.476,.268,.04,.021),
                              ('iron',3.465,.396,.085,.065)):
        rings = []
        for i in range(RACE_SEGMENTS):
            a = tau*i/RACE_SEGMENTS
            rings.append([(u*cos(a),u*sin(a),k)
                          for u,k in ((r,z),(r,z+h),(r+d,z+h),(r+d,z))])
        base.loft(material,rings,cyclic=True)
    for j in range(RACE_BOLTS):
        a = tau*(j+.5)/RACE_BOLTS
        n = Vector((cos(a),sin(a),0))
        p = n*3.511+Z_AXIS*.181
        base.rod('primer', p-n*.04,p+n*.031,.05,10)
        base.rod('zinc' if j in (2,28,29) else 'iron',p+n*.029,p+n*.071,.037,6)
        if j%4==1:
            base.box('primer',n*3.54+Z_AXIS*.432,(.18,.196,.128),(0.,0.,a))
            base.rod('oil',n*3.55+Z_AXIS*.485,n*3.55+Z_AXIS*.534,.058,6)
    base.done()


def bus(root,mats):
    """Mast air terminal, earth strip with standoffs and bonding straps."""
    strap = Batch('Downlead',root,mats)
    tip = MAST_H
    strap.rod('tin',(0,0,tip-.748),(0,0,tip-.432),.068,16,.043)
    strap.rod('iron',(0,0,tip-.801),(0,0,tip-.713),.086,12)
    # Angled glint in L26 interpreted as a fork. The small side points
    # terminate just below the height of the shared central needle.
    for d in SIDES:
        a = Vector((0,0,tip-.632))
        u = Vector((.086*d,.447*d,tip-(.14 if d>0 else .209)))
        strap.rod('wire',a,a.lerp(u,.31),.052,10,.041)
        strap.rod('oxideTin' if d<0 else 'tin',a.lerp(u,.29),u,.031,10,.016)
        strap.rod('iron',a.lerp(u,.283),a.lerp(u,.351),.051,10)
    strap.rod('scale',(0,0,tip-.455),(0,0,tip-.339),.058,12)
    a = Vector((-.172,-.451,0))
    strap.rod('wire',(0,0,tip-.67),a+Z_AXIS*(tip-1.264),.022)
    strap.rod('scale',a+Z_AXIS*5.19,a+Z_AXIS*(tip-1.253),.03)
    # Copper take-off shoe and the ferrules at a field splice and
    # the bolted disconnect. Keep the small gap to the mast open.
    for z in (6.655,10.66,tip-1.284):
        strap.rod('iron',a+Z_AXIS*(z-.13),a+Z_AXIS*(z+.134),.058,10)
        for dz in (-.071,.078):
            strap.rod('oxideTin',a+Z_AXIS*(z+dz),a+Z_AXIS*(z+dz+.034),.079,10)
    strap.rod('wire',(-.172,-.451,6.432),(-.172,-.257,6.432),.058)
    strap.rod('wire',(-.172,-.451,6.432),(-.44,-.727,5.29),.026)
    strap.box('scale',(-.44,-.727,5.34),(.113,.148,.118))
    # A short maintenance tread at the head of the access ladder,
    # bolted across the two existing transverse beams. No raised rail
    # in the sightline between the bell rims and the ridge.
    for x in (-.623,-.31,.003):
        strap.box('iron',(x,-1.016,5.374),(.257,1.644,.065))
    strap.box('darkRed',(-.31,-.219,5.432),(1.035,.069,.177))
    strap.box('rim',(.153,-1.009,5.427),(.046,1.656,.184))
    for y in (-1.684,-.367):
        strap.rail('primer',(-.808,y,5.291),(.876,y,5.30),.09,.135)
        strap.rod('zinc',(.149,y,5.441),(.197,y,5.441),.036,6)
    run = (tip-6.08)/MAST_BAYS
    for j in range(1,MAST_BAYS+1):
        z = 4.84+j*run
        if j%2==0:
            strap.box('primer',(-.16,-.357,z),(.11,.218,.069))
            strap.box('iron',(-.172,-.46,z),(.081,.089,.129))
        if j in SPLICES:
            strap.rod('iron',a+Z_AXIS*(z-.092),a+Z_AXIS*(z+.096),.047)
            strap.box('darkRed',(-.162,-.373,z),(.104,.182,.183))
            # Fishplates straddle the splices, with heads on the sunward side.
            for i in range(STAYS):
                angle = tau*i/STAYS
                n = Vector((cos(angle),sin(angle),0))
                p = n*.365+Z_AXIS*(z-.03)
                strap.box('primer',p,(.057,.108,.229),(0.,0.,angle))
                for dz in (-.075,.075):
                    u = p+Z_AXIS*dz
                    strap.rod('red',u+n*.025,u+n*.059,.029,6)
    strap.rail('wire',(-.172,-.451,5.207),(-.804,-.372,5.267),.043)
    # At the stub crossbeam, leave a pad under the bonding strap.
    strap.box('primer',(-.804,-.375,5.355),(.146,.197,.055))
    strap.rod('zinc',(-.805,-.382,5.361),(-.805,-.382,5.417),.038,6)
    return strap.done()


def mast_response(members):
    """First lateral bending mode above the stays. Approximate the very
    light mast with a damped cantilever driven by turbulent pressure.
    No displacement at the crane, no vertical motion or rotation of the
    parked gear. All attached pieces share one sub-frame time history.
    """
    rate = 320
    omega = tau*3.3
    h = 1./rate
    rng = random.Random(SEED+399)
    vel = tip = gust = 0.
    response = []
    for i in range(int((b.END_T+5)*rate)):
        t = -4.+i*h
        blast = exp(-((t-11.30)/1.03)**2)
        gust = gust*.91+rng.gauss(0.,.4)
        # Static displacement in metres under the instantaneous force.
        dr = (.00055+.0081*blast)*gust+.0075*blast
        vel += h*(omega*omega*(dr-tip)-.244*omega*vel)
        tip += h*vel
        response.append(tip)

    def sample(t):
        u = (t+4)*rate
        j = int(u)
        return (response[j]+(response[j+1]-response[j])*(u-j))/.04
    values = [(i*.5,sample(b.time_at(i*.5))) for i in range(2*b.N+3)]
    for obj in members:
        obj.shape_key_add(name='CROWN_Still',from_mix=False)
        obj.data.shape_keys.name = 'CROWN_Flex.'+obj.name
        key = obj.shape_key_add(name='CROWN_Wind',from_mix=False)
        key.slider_min = -1.
        for v in key.data:
            u = max(0.,(v.co.z-6.43)/(MAST_H-6.43))
            v.co.y += .04*u*u*(3.-u)*.5
        for frame,value in values:
            key.value=value
            key.keyframe_insert('value',frame=frame)


def tackle(root,mats):
    """Short reaches of the running wire, supports and service line hangers."""
    deck = Batch('Fairleads',root,mats)
    for d in SIDES:
        # Cable guides stand proud of the runway. Rollers keep wires off steel.
        for i in range(GUIDES_PER_SIDE):
            x = -15.98+4*i
            y = d*.447
            deck.box('primer',(x,y,1.073),(.116,.34,.232))
            deck.rod('iron',(x,y-.113,1.238),(x,y+.113,1.238),.087,12)
            for sign in SIDES:
                u = y+.081*sign
                deck.box('primer',(x,u,1.205),(.114,.05,.176))
                deck.rod('wire',(x,u,1.238),(x,u+sign*.061,1.238),.041,6)
        for i in range(GUIDES_PER_SIDE):
            p = Vector((-15.98+4*i,d*.447,1.338))
            q = p+Vector((4 if i<GUIDES_PER_SIDE-1 else 1.50,0,0))
            last = p
            for j in range(1,8):
                v = j/7
                nxt = p.lerp(q,v)-Z_AXIS*(.067 if i<GUIDES_PER_SIDE-1 else .016)*4*v*(1-v)
                deck.rod('wire',last,nxt,.0165,6)
                last = nxt
        deck.rod('iron',(-15.98,d*.447,1.338),
                  (HOOK_X+.408,d*.17,.616),.017,8)
    # Fixed armoured feed on the underside of the rail.
    deck.rod('scale',(-22.09,-2.169,.785),(-8.,-2.169,.785),.036,10)
    for x in (-22.07,-20.,-18.,-16.,-14.,-12.,-10.,-8.):
        deck.box('iron',(x,-2.088,.745),(.153,.107,.167))
        deck.rod('hem',(x,-2.126,.749),(x,-2.177,.749),.052,6)
        deck.rod('oxideTin',(x-.036,-2.169,.785),(x+.036,-2.169,.785),.054,10)
    # Feed to the cut-out. A turned steel lip over the cable, open at
    # the clamps. The armoured cable continues to a gland on the housing.
    for a,c in ((-23.86,-18.15),(-17.92,-12.143),(-11.92,-8.149),
                (-7.97,-2.136),(-1.946,1.429)):
        deck.box('rim',((a+c)*.5,-2.136,.935),(c-a,.198,.048))
        deck.box('resin' if a<-8. else 'scale',((a+c)*.5,-2.227,.897),(c-a,.031,.108))
    deck.rod('rope',(-8.01,-2.169,.785),(1.93,-2.169,.785),.041,10)
    for x in (-6.,-4.,-2.,.15):
        deck.box('iron',(x,-2.088,.745),(.153,.107,.167))
        deck.rod('wire',(x-.045,-2.169,.785),(x+.045,-2.169,.785),.065,10)
    deck.box('scale',(1.991,-2.198,.795),(.251,.281,.261))
    deck.rod('iron',(1.766,-2.169,.785),(1.911,-2.169,.785),.078,10)
    deck.done()
    limits = Batch('LimitSwitch',root,mats)
    for x in (FESTOONS[0][0],FESTOONS[0][1],FESTOONS[-1][1]):
        limits.box('darkRed',(x,-2.178,.865),(.163,.237,.245))
        limits.rod('wire',(x,LOOP_Y,.891),(x,LOOP_Y,.7),.078,10)
        limits.rod('rope',(x,LOOP_Y,.765),(x,LOOP_Y,.659),.091,10,.068)
        limits.rod('oxideTin',(x,-2.279,.898),(x,-2.34,.898),.041,6)
    # Weather cover and side arm of the west travel cut-out.
    x,y = FESTOONS[0][0], LOOP_Y
    limits.box('resin',(x,y,1.071),(.386,.257,.334))
    limits.box('agedGold',(x+.184,y,1.064),(.062,.287,.326))
    limits.box('primer',(x,y,1.259),(.453,.332,.056))
    limits.rod('scale',(x+.169,y,1.11),(x+.263,y,1.11),.093,12)
    limits.rod('zinc',(x+.256,y,1.11),(x+.297,y,1.11),.046,8)
    limits.rod('wire',(x+.184,y,1.11),(x+.184,-1.93,1.354),.04,8)
    limits.rod('iron',(x+.137,-1.93,1.354),(x+.24,-1.93,1.354),.081,10)
    limits.done()


def mast(root, mats):
    braces = Batch('Lightning',root,mats)
    # End sockets tie the three existing stays into the frame.
    for j in range(STAYS):
        a = tau*j/STAYS
        x,y = .321*cos(a),.321*sin(a)
        # On the east, the fixed stay enters the west end of the house.
        u,v = (1.46,0.) if j==0 else (5*x,5*y)
        braces.rod('primer',(u,v,4.56),(u*4.81/5,v*4.81/5,4.65),.087)
        if j==0:
            braces.box('primer',(1.468,0,4.691),(.095,.432,.464))
        else:
            braces.rail('red',(u,v,4.56),(u,v,5.31),.117)
            braces.box('primer',(u,v,5.285),(.231,.242,.08))
        braces.rod('primer',(x,y,6.32),(x,y,6.58),.073)
    # Finish the two open ends. The mid-height collars in bus() are
    # over existing crossbars of the common mast.
    for z in (6.43,MAST_H-1.24):
        for j in range(STAYS):
            a,c = tau*j/STAYS,tau*(j+1)/STAYS
            braces.rail('primer',(.321*cos(a),.321*sin(a),z),
                        (.321*cos(c),.321*sin(c),z),.084,.108)
    # Flanged couplers at the two main breaks in the lattice.
    # The lower set is darker where the shop coating survived.
    for index in (8,13):
        z = 4.84+index*(MAST_H-6.08)/MAST_BAYS
        for j in range(STAYS):
            angle = tau*j/STAYS
            p = Vector((.321*cos(angle),.321*sin(angle),z))
            braces.rod('rim' if index==8 else 'oldRed', p-Z_AXIS*.209,p+Z_AXIS*.172,.071,10)
            braces.rod('primer',p-Z_AXIS*.062,p+Z_AXIS*.052,.117,10)
            braces.rod('iron' if j else 'oxideTin',p-Z_AXIS*.029,p+Z_AXIS*.009,.122,10)
    for j in range(STAYS):
        a,c = tau*j/STAYS,tau*(j+1)/STAYS
        p = Vector((.321*cos(a),.321*sin(a),6.395))
        q = Vector((.321*cos(c),.321*sin(c),6.395))
        braces.rail('darkRed',p,q,.149,.175)
        braces.rod('resin',p-Z_AXIS*.177,p+Z_AXIS*.181,.091,10)
        braces.rod('oldRed',p+Z_AXIS*.151,p+Z_AXIS*.229,.106,10)
    braces.rod('iron',(0,0,MAST_H-.855),(0,0,MAST_H-.743),.084)
    return braces.done()


def interior_primer(mats):
    """Exposed caps, inside faces, webbing sheltered below the cap and the
    oily girder of the runway weather quite differently. Retain the oxide
    on the outside. Pick up the shared members from their two end caps.
    """
    me = pad('Crane.Lead oxide').data
    slots = {}
    for key in ('oldRed','ribRed','primer','red','flange','darkRed','resin','scale','rim'):
        slots[key] = len(me.materials)
        me.materials.append(mats[key])
    k = 0
    rand = random.Random(SEED+2)
    while k<len(me.polygons):
        a,c = me.polygons[k],me.polygons[k+1]
        n = len(a.vertices)
        p,q = a.center,c.center
        centre = (p+q)*.5
        vertical = abs(q.x-p.x)<.001 and abs(q.y-p.y)<.001
        if centre.z>6.4 or (vertical and abs(centre.y)<.5):
            m = 'darkRed' if vertical else rand.choice(('oldRed','ribRed','darkRed','primer'))
            inside = 'resin' if vertical else m
        elif centre.z<1.05:
            m = 'darkRed' if abs(centre.y)>1.66 else 'resin'
            inside = 'resin'
        elif abs(centre.y)<1.8:
            m = rand.choice(('resin','darkRed','oldRed'))
            inside = 'resin'
        elif vertical:
            m = rand.choice(('darkRed','oldRed','darkRed','primer'))
            inside = 'resin'
        elif abs(q.z-p.z)>.44:
            m = rand.choice(('ribRed','oldRed','primer','flange','oldRed'))
            inside = 'darkRed'
        else:
            m,inside = 'ribRed','darkRed'
        for j in range(k,k+n+2):
            face = me.polygons[j]
            v = face.normal
            # Dirt collects on the recessed web and on the underside of
            # each built-up girder. Exposed flanges carry the new paint.
            web = ((vertical and abs(v.x)>.65) or v.z<-.28 or
                   (v.y*centre.y<-.5 and centre.z<6.4))
            # The inner leg of the open channel and the transverse
            # chords carry old primer in the lee of the top flange.
            tone = inside if web else m
            if centre.x < -1. and centre.z>1.07:
                if vertical and v.x>.7:
                    tone = 'rim'
                elif v.z < -.7:
                    tone = 'rim'
                elif centre.y>1.75:
                    tone = 'resin' if web else 'darkRed'
                elif centre.y< -1.79 and abs(q.z-p.z)>.44 and v.z<.1:
                    tone = 'darkRed' if centre.x<-14 else 'rim'
            face.material_index = slots[tone]
        k += n+2

    # Reused yellow paint also covers the continuous return under the
    # housing, the handrails and the louvre blades. Isolate the runway.
    me = pad('Crane.Crane paint').data
    for key in ('agedGold','hem','earth'):
        slots[key] = len(me.materials)
        me.materials.append(mats[key])
    for face in me.polygons:
        if face.center.x<-3.0 and .54<face.center.z<1.084:
            if abs(face.normal.z)>.75:
                m = 'agedGold' if face.normal.z<0 else 'earth'
            else:
                m = 'hem' if face.center.z<.74 else 'earth'
            face.material_index = slots[m]
    me = pad('Crane.Mill primer').data
    me.materials[0] = mats['resin']


def rolled_edges(root, mats):
    """Returns of the channels on the near side. The blade of each
    upright reads in silhouette while the return shades its recessed web.
    """
    g = Batch('ChannelReturns',root,mats)
    for i in range(2,JIB_BAYS):
        x = b.JIB_X[0] + 2*i
        z0, z1 = 1.103,crown_z(x)-.097
        if z1 <= z0:
            continue
        for j in SIDES:
            y = -1.93 + j*.071
            g.box(('flange' if i in (4,8,11) else 'oldRed') if j<0 else 'rim',
                  (x+.019,y,(z1+z0)/2),(.208,.032,z1-z0))
            if i in (5,8,10,12):
                # Sleeve where two lengths of channel meet under a fishplate.
                u = z1-.46
                g.box('darkRed',(x+.016,y,u),(.211,.043,.205))
                g.rod('iron',(x+.112,y,u),(x+.141,y,u),.028,6)
        # An open end drain on each lower stiffener, with a darker
        # collar only at the cable guides.
        g.box('resin',(x+.081,-1.927,1.227),(.043,.159,.193))
        if i in (3,5,7,9):
            g.rod('wire',(x+.091,-1.93,1.204),(x+.153,-1.93,1.204),.045,10)
    for i in (0,3,6,10):
        x = b.JIB_X[0]+2*i+.44
        # Built-up lower chord. Stagger the bearing splices.
        g.box('resin',(x,-2.081,.819),(.62,.057,.257))
        for u in (-.216,.18):
            for z in (.749,.891):
                g.rod('iron',(x+u,-2.102,z),(x+u,-2.15,z),.033,6)
    g.done()


def hook_forging():
    """Round the polygonal elbows of the shared hook around its design points."""
    hook = pad('Crane hook').data
    line = hook.splines[0]
    orig = [p.co.xyz.copy() for p in line.points]
    curve = [orig[0]]
    for i in range(1,len(orig)-1):
        p,m,q = orig[i-1:i+2]
        a = m.lerp(p,.43)
        c = m.lerp(q,.43)
        for j in range(6):
            u = j/5
            curve.append(a.lerp(m,u).lerp(m.lerp(c,u),u))
    curve.append(orig[-1])
    line.points.add(len(curve)-len(orig))
    for j,(point,v) in enumerate(zip(line.points,curve)):
        point.co = (*v,1.)
        u = j/(len(curve)-1)
        point.radius = 1.+.19*exp(-((u-.475)/.21)**2)-.51*max(0.,(u-.76)/.24)


def window_gear(root,mats):
    trim = Batch('WindowHoods',root,mats)
    for d in SIDES:
        for j in range(PANES):
            x = 2.13+j*1.1
            m = 'primer' if j in (0,1,3) else 'hem'
            for a in SIDES:
                trim.box(m,(x+a*.366,d*2.787,1.865),(.052,.111,.656))
                trim.rod('wire',(x+a*.23,d*2.82,2.151),(x+a*.23,d*2.849,2.151),.025)
                trim.box('earth',(x+a*.342,d*2.834,2.123),(.043,.16,.159))
            trim.box(m,(x,d*2.828,2.221),(.838,.269,.045),(-d*.193,0,0))
            trim.box('hem',(x,d*2.95,2.167),(.847,.034,.067))
            trim.box('iron' if j==3 else 'zinc',(x+.038,d*2.865,1.584),(.139,.073,.061))
    trim.done()


def safety_line(root,mats):
    """The small posts and fine line along the shoulder visible in L23/26.
    Attach to structural ribs. Leave both ends of the high line unobstructed.
    """
    stanchions = Batch('RoofLifeline',root,mats)
    y = -1.99
    foot = arch_z(y)
    z = HIGH+.238
    last = None
    for j in LIFELINE_RIBS:
        x = RIB_X[j]
        p = Vector((x,y,foot+.05))
        # The galvanized posts in L23 and L26 stand a little above
        # the sheet at the shoulder. Leave the ridge itself clear.
        q = Vector((x+.015*(j==7),y-.068,z+{1:.013,4:-.021,7:.0,9:-.079}[j]))
        stanchions.box('hem',p,(.196,.202,.072),(.89,0.,0.))
        stanchions.rod('oxideTin' if j in (1,7) else 'zinc',p,q,.031,10)
        stanchions.rod('iron',q-Z_AXIS*.085,q+Z_AXIS*.041,.049)
        stanchions.rod('darkRed',p-Z_AXIS*.014,p+Z_AXIS*.192,.068)
        stanchions.rod('wire',p+Z_AXIS*.16,p+Z_AXIS*.218,.073)
        if j in (LIFELINE_RIBS[0],LIFELINE_RIBS[-1]):
            stanchions.rod('wire',q-Z_AXIS*.045,
                            (x-.234 if j==LIFELINE_RIBS[-1] else x+.234,y,foot+.014),.016)
        if last:
            for i in range(1,11):
                t = i*.1
                point = last.lerp(q,t)-Z_AXIS*((.32 if j!=7 else .419)*t*(1-t))
                stanchions.rod('scale',prev,point,.016,6)
                prev = point
        prev = last = q
    stanchions.done()


def breathers(root,mats):
    """Low rain cowl on the haunch below the lifeline."""
    duct = Batch('RainCowl',root,mats)
    x,y = (RIB_X[6]+RIB_X[7])/2,-2.322
    z = arch_z(y)
    duct.box('hem',(x,y,z),(.523,.43,.058),(1.105,0,0))
    duct.box('yellow',(x,y-.071,z+.059),(.399,.187,.389))
    duct.box('earth',(x,y-.133,z+.273),(.377,.219,.086))
    duct.box('iron',(x,y-.251,z+.256),(.356,.019,.074))
    duct.box('fade',(x,y-.122,z+.343),(.478,.377,.087),(.094,0,0))
    duct.done()


def build():
    with b.active('CROWN'):
        root = pad('Hammerhead')
        mats = palette()
        paint.coat(pad('Crane shed'),SEED,RIB_X,XW,XE,RY,RZ,mats['hem'])
        ridge(root,mats)
        grilles(root,mats)
        drip_edge(root,mats)
        service_end(root,mats)
        end_hardware(root,mats)
        pressed_edges(root,mats)
        lap_flashing(root,mats)
        ribs(root,mats)
        louvres(mats)
        vent_hoods(root,mats)
        side_fittings(root,mats)
        safety_line(root,mats)
        breathers(root,mats)
        lower_flange(root,mats)
        sole_beams(root,mats)
        jib(root,mats)
        ladders(root,mats)
        flange_and_knees(root,mats)
        turntable(root,mats)
        tackle(root,mats)
        post = mast(root,mats)
        strips = bus(root,mats)
        mast_response((post,strips,pad('Crane.Stainless'),pad('Crane.Lead oxide')))
        retrieve(root,mats)
        interior_primer(mats)
        rolled_edges(root,mats)
        hook_forging()
        window_gear(root,mats)
        trolley(root,mats)
        sc = bpy.context.scene
        sc.frame_set(sc.frame_current,subframe=sc.frame_subframe)
