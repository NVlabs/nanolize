"""Eagle, midsection and rear. LM-5 at GET 100:12.
Fit to shared.eagle's ascent frame in metres. The two tanks are deliberately
different. The forward -X shoulder is the near edge at the docked camera.
All the original hardware stays in SHELL under BASE_Ascent. The new fittings
use that same frame. The near shoulder flexes at release. Dimensions below in m.

For S1, start with side_covers(), buckle(), fitted_tab() and rolled_sheet().
For profile, start with shroud_rings(), shroud_panels() and shroud_hood().
For a rear view, see aft_bay() and its individual builders.
"""
from math import pi, tau, sin, cos, exp, sqrt
from random import Random

import bpy
from mathutils import Vector as V
import base
import shared

# Independent draws for the forming, fastening and blanket operations.
SEED = 60669
FOLD_SEED = SEED + 17
SHROUD_SEED = SEED + 100
EDGE_SEED = SEED + 170
INTERSTAGE_SEED = SEED + 288
STIFFENER_SEED = SEED + 306
RETURN_SEED = SEED + 907

# Stations follow shared.eagle. Keep the negative side first throughout.
TANK_AXES = {-1: (1.396, 4.888), 1: (1.504, 4.564)}
RINGS, FACETS = 4, 8
BLACK_RIM_PINS = (.079,.206,.363,.513,.664,.826,.952)
SHOULDER_Y = (-1.207, -.648, -.082, .484, 1.052)
CLIP_CENTERS = (.091, .278, .493, .694, .91)
EAVE_CENTERS = ((.174, .482, .856), (.163, .581, .875))
COVERS, SHROUD_PINS = len(SHOULDER_Y)-1, 5
RIVET_SEGMENTS = 24
AFT_STATIONS = (-1.048, -.521, .010, .513, 1.049)
AFT_CLIPS = (.031, .238, .506, .742, .971)
BAYS, CAPS, LOUVRES = len(AFT_STATIONS)-1, 2, 27
END_OFFSETS = {1:.014, 14:-.016, 25:.009}
BLANKET_BAYS = (-1.125, -.609, .186, .748, 1.123)
X, Y, Z = base.X, base.Y, base.Z


def part(name, i=0):
    return base.obj('SHELL_' + name + ('.%03d' % i if i else ''))


def stock(name):
    return bpy.data.materials['SHELL_' + name]


class Sheet:
    """Batch of small fittings in ascent axes. Hard at folds, soft within a sheet."""
    def __init__(self):
        self.vertices, self.faces, self.mats, self.ids, self.smooth = [], [], [], [], []

    def ring(self, points):
        start = len(self.vertices)
        self.vertices.extend(points)
        return list(range(start, len(self.vertices)))

    def face(self, row, mat, soft=False):
        if mat not in self.mats:
            self.mats.append(mat)
        self.ids.append(self.mats.index(mat))
        self.smooth.append(soft)
        self.faces.append(tuple(row))

    def loft(self, rows, mat, close=False, soft=False, caps=False, flip=False):
        first = last = None
        for row in rows:
            now = self.ring(row)
            if first is None:
                first = now
            else:
                for i in range(0 if close else 1, len(now)):
                    quad = (last[i-1], last[i], now[i], now[i-1])
                    self.face(quad[::-1] if flip else quad, mat, soft)
            last = now
        if caps:
            self.face(first[::-1], mat)
            self.face(last, mat)

    def pin(self, p, n, profile, mat, steps=12, angle=0):
        n = n.normalized()
        e = n.orthogonal().normalized()
        t = n.cross(e)
        axes = [e*cos(angle+i*tau/steps)+t*sin(angle+i*tau/steps) for i in range(steps)]
        self.loft([[p+n*h+a*r for a in axes] for h, r in profile], mat, True, steps>6, True)

    def finish(self, who, name, existing=None):
        mesh = who.k._geo(name, self.vertices, self.faces, None, False)
        for m in self.mats:
            mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index', self.ids)
        mesh.polygons.foreach_set('use_smooth', self.smooth)
        if existing is not None:
            old = existing.data
            existing.data = mesh
            existing.location = (0,0,0)
            existing.rotation_mode = 'XYZ'
            existing.rotation_euler = (0,0,0)
            existing.scale = (1,1,1)
            if not old.users:
                bpy.data.meshes.remove(old)
            return existing
        return who.k._obj(name, mesh, (0,0,0), (0,0,0), who.asc)


class Workshop:
    def __init__(self):
        self.asc = part('Pressure core').parent
        assert self.asc.parent == base.obj(base.LM)
        self.k = base.kit('SHELL')
        self.rng = Random(SEED)
        self.fold = Random(FOLD_SEED)
        self.dural = stock('Skin 2024')
        self.anod = stock('Shield 5056')
        self.black = stock('Pyromark')
        self.tape = stock('Tape')
        self.deep = stock('Kapton 5mil')
        self.foil = stock('Nickel blanket')
        self.steel = stock('Jet alloy')
        self.soft = self.k.mat('Brushed lip', 'B5B6AE', .79, .34)
        self.ink = self.k.mat('Stand-off sleeve', '282829', .36, .52)
        self.satin = self.k.mat('Passivated thin sheet', 'C5C9B5', .49, .414, noise=7, bump=.00013)
        self.frost = self.k.mat('Satin lower sheet', 'B6B8AC', .34, .525, noise=6, bump=.00011)
        self.silver = self.k.mat('Soft roll 2024', shared.DURAL, .68, .34, noise=6, bump=.00015)
        self.carbon = self.k.mat('Black heat shield','222328',.16,.50,noise=11,bump=.00038)
        self.tan = self.k.mat('Phenolic pad', 'C69865', .18, .4)
        self.gummed = self.k.mat('Ochre bond at clip', 'B38B58', .62, .391, noise=43, bump=.00009)
        self.dull = self.k.mat('Annealed shim', '948E7F', .69, .43, noise=35, bump=.00013)
        self.tin = self.k.mat('Dull 2024 return', 'B1B5B3', .63, .386, noise=11, bump=.00018)
        self.straw = self.k.mat('Warm anodizing', 'C6C3A5', .47, .392, noise=7, bump=.00017)
        self.pearl = self.k.mat('Upper leaf', 'CFD1BF', .39, .45, noise=9, bump=.00013)
        self.warm_black = self.k.mat('Dull thermal black', '282628', .12, .569, noise=8, bump=.00038)
        self.blue_black = self.k.mat('Painted edge', '252933', .19, .442, noise=12, bump=.00046)
        self.tabs = Sheet()

    def tab(self, p, u, v, n, m, w=.031, h=.046, double=False, bridge=False):
        """Crimped leaf over a lap. One edge bows, the other tucks under.
        The pin seat is 20 percent of a length toward the free end.
        """
        u, v, n = u.normalized()*w, v.normalized()*h, n.normalized()
        for i in range(1+int(double)):
            a = p + i*(-.18*u-.046*v+n*.00089)
            if a.y < -1.189:
                a.y = -1.189
            keys = ((-.52,-.0003,.84),(-.30,.00305,1.),(-.079,.00345,1.),
                    (.213,.0012,.99),(.458,.0027,.77))
            rows = []
            lean = self.fold.uniform(-.068,.077)
            rho = self.fold.uniform(.52,1.15)
            for x,z,width in keys:
                if i: x *= .86
                if bridge:
                    # Set the metal clear of the high lap before letting
                    # the tail turn down on the adjacent leaf.
                    z += .0049*exp(-((x+.216)/.254)**4)+.0010*(x<-.4)
                section = []
                for y in (-.5,0,.5):
                    dx = x+lean*y
                    dy = y*width-lean*x
                    bend = (y**2)*rho*.0036*cos(4.12*x+lean*19)+.0015*y*sin(7.8*x+1)
                    section.append(a+dx*v+dy*u+n*(z+bend))
                rows.append(section)
            self.tabs.loft(rows, m if not i else self.soft, flip=u.cross(v).dot(n)<0)


def rolled_sheet(w, name, tint, metal, rough, face):
    """Soft orbital return across mill finish. The only extra map is a low
    contrast roll / score pattern, aligned to the drawing direction. Avoid
    procedural normal noise on these very thin sheets at grazing incidence.
    """
    mat = w.k.mat(name, tint, metal, rough)
    graph = mat.node_tree
    node, link = graph.nodes.new, graph.links.new
    p = graph.nodes['Principled BSDF']
    tc = node('ShaderNodeTexCoord')
    tc.location = (-1410,70)
    axes = node('ShaderNodeMapping')
    axes.location = (-1180,60)
    axes.vector_type = 'POINT'
    axes.inputs['Rotation'].default_value = (0,.818,0) if face else (0,.818,1.474)
    axes.inputs['Location'].default_value = (.371 if face else .611, .117 if face else .88, 0)
    axes.inputs['Scale'].default_value = (2.21,1.04,2.21) if face else (1.76,1.18,1.76)
    link(tc.outputs['Object'],axes.inputs['Vector'])
    metal_map = shared._detail_map(mat,'SHELL_Roll','acg_metal035','rough.jpg',
                                   axes.outputs[0],.924,(-750,70))
    refl = node('ShaderNodeMapRange')
    refl.location = (-418,60)
    refl.inputs['From Min'].default_value = .175
    refl.inputs['From Max'].default_value = .338
    refl.inputs['To Min'].default_value = rough-(.059 if face else .089)
    refl.inputs['To Max'].default_value = rough+(.079 if face else .091)
    link(metal_map,refl.inputs[0])
    link(refl.outputs[0],p.inputs['Roughness'])
    mottle = node('ShaderNodeValToRGB')
    mottle.location = (-444,338)
    low,high = (.946,1.065) if face else (.942,1.066)
    for j,(t,amp) in enumerate(((.209,low),(.301,high))):
        e = mottle.color_ramp.elements[j]
        e.position = t
        e.color = tuple(amp*c for c in mat.diffuse_color[:3])+(1.,)
    link(metal_map,mottle.inputs[0])
    # Contact witness. The lacquer is darker in a thin band at the
    # hem and rubbed bright close to the crown of the clinch.
    stain = node('ShaderNodeAttribute')
    stain.attribute_name = 'SHELL_Hem'
    stain.location = (-430,564)
    tone = node('ShaderNodeVectorMath')
    tone.operation = 'SCALE'
    tone.location = (-138,388)
    link(stain.outputs['Fac'],tone.inputs['Scale'])
    link(mottle.outputs[0],tone.inputs[0])
    link(tone.outputs[0],p.inputs['Base Color'])
    # The rolling direction follows the local material as the ship yaws.
    # Use the transverse direction on the second leaf, cut across the roll.
    tangent = node('ShaderNodeVectorTransform')
    tangent.location = (-390,-319)
    tangent.vector_type = 'VECTOR'
    tangent.convert_from = 'OBJECT'
    tangent.convert_to = 'WORLD'
    tangent.inputs[0].default_value = (0,1,0) if face else (-.684,0,-.73)
    link(tangent.outputs[0],p.inputs['Tangent'])
    p.inputs['Anisotropic'].default_value = .405 if face else .265
    return mat


def index_samples(n, extra):
    return sorted(set([k/n for k in range(n+1)]+list(extra)))


def setback(batch, path, inward, mat):
    """Tucked sheet edge. No second surface across the hidden back."""
    batch.loft((path, [p+inward for p in path]),mat)


def rolled_trim(batch, path, cross, n, mat, height=1.):
    """Bridge strip with a turned-back free edge and a thin contact shadow."""
    batch.loft([[p + cross*x + n*(h*height)
                 for x,h in ((-.0085,-.0008),(-.0086,.0013),(-.0073,.0025),
                             (-.0039,.0031),(.005,.0026),(.006,.0021),
                             (.0064,.0001),(.0045,-.0015))] for p in path],mat)


def pressed_rivet(batch,w,p,n,scale,enamel):
    """Dished clinch washer, rolled head and a real shadowed mandrel hole.
    Cross-section advances up the outer flange, then back into the recess.
    """
    axis = n.normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    step = tau / RIVET_SEGMENTS
    arcs = [u*cos(i*step)+v*sin(i*step) for i in range(RIVET_SEGMENTS)]
    # A shallow tooling impression and the stem left in one mandrel.
    # The head on the doubled clip was set against two layers of metal.
    double_skin = -.649<p.y<-.609 and p.z>5.951
    offset=3.4*sin(49*p.y)
    def ring(h,r):
        pts=[]
        for i,e in enumerate(arcs):
            a=i*step+offset
            squeeze=max(0.,cos(2*a))**5
            dh=0.
            dr=0.
            if .002<h:
                dh=(.00054 if double_skin else .00025)*squeeze
                dr=.00024*cos(3*a+.35)+.00009*sin(7*a)
            elif h>0 and r>.007:
                dr=.00029*cos(3*a+.03)
                dh=.00019*cos(2*a+.2)
            pts.append(p+scale*((h-dh)*axis+(r+dr)*e))
        return pts
    # A darker gasket is visible as a very thin witness around this seat.
    batch.loft([ring(-.008,.0106),ring(.00018,.0106),ring(.00024,.0099)],
               w.ink,close=True,soft=True)
    batch.loft([ring(-.00021,.0103),ring(.00065,.01033),ring(.00115,.00991),
                ring(.00124,.00911),ring(.00094,.0061)],w.satin if enamel else w.soft,
               close=True,soft=True)
    batch.loft([ring(-.0004,.0065),ring(.00168,.00645),ring(.00257,.00612),
                ring(.00342,.00521),ring(.00385,.00374),ring(.00389,.00269),
                ring(.00351,.00218)],w.silver if enamel else w.soft,close=True,soft=True)
    batch.loft([ring(.00351,.00218),ring(.00124,.002),
                ring(.00092,.00182)],w.ink,close=True,soft=True)
    batch.face(batch.ring(ring(.00092,.00182)),w.steel)
    if double_skin:
        batch.pin(p+v*.00013,axis,[(.0005,.00152),(.00241,.00152),
                  (.00276,.00139),(.00284,.00107)],w.dull,12)


def button(batch, w, p, n, scale=1., fine=False, enamel=False):
    """Two resolutions of the same fastener, depending on lens distance."""
    if fine:
        pressed_rivet(batch,w,p,n,scale,enamel)
    else:
        def turn(profile,mat):
            batch.pin(p,n,[(h*scale,r*scale) for h,r in profile],mat,8)
        turn([(-.0018,.0101),(.0009,.0101),(.0014,.0095)],w.satin if enamel else w.soft)
        turn([(.001,.0064),(.0029,.0060),(.00375,.0048),(.00391,.0036)],w.dural if enamel else w.steel)


# ------ Forward shoulder and cabin support, close in S1 ------

def buckle(u,t,i,clips):
    """Metres from the panel's ruled surface. Gentle oil-canning interrupted
    by two short asymmetric pin pulls at the one join the near camera sees.
    """
    # Broad transverse and oblique changes of section, fading at the rails.
    a = sin(pi*u)*sin(pi*t)
    h = (.0064*sin(5.2*t + 1.73*u + i*2.63) -
         .0028*sin(7.8*u-4.9*t+i*1.3) + .0018*cos(14.4*t+4.9*u+1.3*i))*a
    # Edge roll between supports, not a perfectly straight ruler.
    h += .00165*sin(pi*t)*sin(4.8*pi*t+i*1.16)*(u**5+.68*(1-u)**5)
    h += .0012*sin(pi*u)*sin(10*u+i)*((1-t)**4 + .66*t**4)
    if i == 0:
        # A shallow set in the panel between two pinned edges.
        h += (.0036*exp(-((u-.627-.37*t)/.093)**2-((t-.153)/.227)**2)
              -.0026*exp(-((u-.908+.44*t)/.089)**2-((t-.08)/.192)**2)
              +.0029*exp(-((u-.922+.67*t)/.062)**2-((t-.164)/.141)**2)
              -.0021*exp(-((u-.51+.06*t)/.082)**2-((t-.07)/.093)**2))*sin(4.1*t+.27)
    if i == 1:
        h -= .0038*exp(-((u-.237+.18*t)/.103)**2-((t-.11)/.29)**2)
    for k,f in enumerate(clips):
        du = u-.032
        dt = t-f
        h -= .0018*exp(-(dt/.031)**2-(du/.053)**2)
        if i == 1 and k < 2:
            h += .00397*exp(-((dt-(.63-k)*du+.009)/(.017+.053*u))**2-((du-.093)/.145)**2)
            h -= .0024*exp(-((dt-(.37-k)*du-.019)/(.021+.083*u))**2-((du-.09)/.17)**2)
    return h


def shoulder_set(u,t,i):
    """Draw the metal towards two adjacent fasteners and set a crease
    against the rolled edge. Distances measured along the sheet, in metres.
    Keep a flat land at the very edge under the channel.
    """
    if t>.36 or (i==0 and u<.52) or (i==1 and u>.51):
        return 0.
    x = (1-u)*.556 if not i else u*.563
    y = t*.728
    # A shallow break in slope from the top stitch and a much shorter
    # opposite bend from where the two sheets meet.
    if not i:
        r = x-.080-.52*(y-.023)+.0025*sin(91*y-.5)
        h = .0045*exp(-((r-.008)/.033)**2-((y-.066)/.062)**2)
        h -= .00173*exp(-((r+.012)/.009)**2-((y-.050)/.045)**2)
        h += .00128*exp(-((x-.11+.44*y)/.008)**2-((y-.035)/.021)**2)
        h -= .00154*exp(-((y-.043-.33*x)/.0089)**2-((x-.103)/.035)**2)
        h += .00097*exp(-((y-.017-.18*x)/.007)**2-((x-.118)/.031)**2)
        q = y-.061+.34*x-1.27*x*x-.0024*sin(48*x)
        h += .0022*exp(-((q-.008)/.008)**2-((x-.037)/.053)**2)
        h -= .0014*exp(-((q+.004)/.014)**2-((x-.037)/.045)**2)
    else:
        r = x-.095+.81*(y-.021)-2.4*(y-.032)**2
        h = -.00174*exp(-((r-.011)/.014)**2-((y-.060)/.043)**2)
        h -= .00142*exp(-((y-.024-.83*x)/.0081)**2-((x-.044)/.022)**2)
        h += .00176*exp(-((r+.006)/.011)**2-((y-.063)/.035)**2)
        h -= .0012*exp(-((x-.081-.14*y)/.008)**2-((y-.063)/.023)**2)
        h += .0028*exp(-((x-.137-.30*y)/.036)**2-((y-.039)/.051)**2)
    # Drawn-down ring at the corner washer, softened outside the press.
    r = sqrt((x-(.080 if not i else .092))**2+(y-.0225)**2)
    h -= .00167*exp(-(r/.012)**2)
    h += .00097*exp(-((r-.016)/.0052)**2)
    return h*min(1.,max(0.,y/.012),max(0.,x/.010))


def shoulder_finish(side,plate,a,b,d,places):
    """Very local changes of value where sheet sits under a tool.
    Attribute is in material space, so it follows the flight keys.
    """
    shades = []
    width = (b-a).length
    for p in plate.vertices:
        x = p.y-a.y
        y = (p-a).dot(d)
        near = min(x,width-x,y)
        col = 1-.245*exp(-((near-.003)/.008)**2)*(.87+.13*sin(133*(x+y)))
        if y<.067:
            for f in places:
                r = sqrt((x-f*width)**2+(y-.0226)**2)
                col -= .21*exp(-(r/.017)**4)
                col += .08*exp(-((r-.020)/.0046)**2)
        shades.append(col)
    layer = side.data.attributes.new('SHELL_Hem','FLOAT','POINT')
    layer.data.foreach_set('value',shades)


def springback(side,a,b,d,n):
    """One impulse in a short unsupported span. Only the thin skin can
    ring. A compact envelope fixes the hem, screw lands and return folds.
    """
    side.shape_key_add(name='SHELL_Rest')
    keys=side.data.shape_keys
    keys.name='SHELL_Shoulder deflection'
    spring=side.shape_key_add(name='SHELL_Release')
    spring.slider_min=-1
    for v in spring.data:
        x=b.y-v.co.y
        y=(v.co-a).dot(d)
        if .016<x<.143 and .043<y<.137:
            # Displacement peaks just behind the crease. Keep the
            # gradient zero at the two limits and under the clips.
            span=(x-.016)/.127
            weight=sin(pi*span**.788)**2*sin(pi*(y-.043)/.094)**2
            v.co+=n*(.00231*weight*(1+.16*cos(66*y-73*x-.82)))
    # Decay within a beat of the impulse. S2 has a check around the
    # same frame. This edge is occluded in the subsequent views.
    for f,k in ((-1,0.),(0,0.),(1.75,1.),(4.5,-.58),(7.2,.32),(10,-.164),(13,.06),(16,0.)):
        spring.value=k
        spring.keyframe_insert('value',frame=base.RELEASE+f)
    action=keys.animation_data.action
    action.name='SHELL_Clamped sheet at release'
    for fc in action.fcurves:
        for key in fc.keyframe_points:
            key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'


def pressure_core(w):
    """Relieve the shared cabin cap beneath the pressed roof sheets.

    A shallow rebate keeps their low folds clear of the shell. Preserve the
    entire edge at FACE, the full perimeter and the pad beneath the central
    well at the factory height. The roof trim belongs to ROOF.
    """
    core = part('Pressure core')
    original = core.data
    surface = Sheet()
    pts = [p.co.copy() for p in original.vertices]
    surface.ring(pts)
    top = max(p.z for p in pts)
    for poly in original.polygons:
        last = list(poly.vertices)
        mat = original.materials[poly.material_index]
        if any(pts[k].z < top-.0001 for k in last):
            surface.face(last,mat)
            continue
        # Roll down just inside the outer rail. At the tunnel the relief
        # ends beyond the square opening in the four top sheets.
        for x,front,back,depth in ((.756,1.206,1.056,.0046),
                                   (.542,.542,.542,.0046),
                                   (.535,.535,.535,0)):
            now = surface.ring([V((-x if surface.vertices[k].x<0 else x,
                                   -front if surface.vertices[k].y<0 else back,top-depth)) for k in last])
            for i in range(4):
                surface.face((last[i-1],last[i],now[i],now[i-1]),mat)
            last = now
        surface.face(last,mat)
    surface.finish(w,'Pressure core with rebate',core)


def corner_rails(w):
    """Black channel behind the floating edge of the sloping cover.
    The outer lip is caught in the folded trim and the inner flange lands
    in the rebate. Keep both clear of the roof-panel pins.
    """
    bearers = Sheet()
    stations = ((.743,6.0352),(.753,6.036),(.757,6.0408),
                (.7597,6.0468),(.761,6.0491),(.7643,6.0488),
                (.7652,6.0469),(.7654,6.043),(.7682,6.0405))
    for s in (-1,1):
        sections = []
        for j in range(65):
            y = SHOULDER_Y[0]+(SHOULDER_Y[-1]-SHOULDER_Y[0])*j/64
            lift = .00026*sin(y*34+1.73*s)+.00019*cos(y*26)
            sections.append([(x*s,y,z+(lift if x>.757 else 0)) for x,z in stations])
        bearers.loft(sections,w.steel,flip=s<0)
    bearers.finish(w,'Shoulder rail returns')


def contact_surface(parts):
    """Local press tool for the close-up clips. Sample only the underlying
    metal of this shoulder. Nothing is evaluated after the geometry is built.
    """
    from mathutils.bvhtree import BVHTree
    vertices, faces = [], []
    for item in parts:
        start = len(vertices)
        vertices.extend(item.vertices)
        faces.extend([start+i for i in f] for f in item.faces)
    return BVHTree.FromPolygons(vertices,faces)


def fitted_tab(w, metal, p, u, v, n, scale, mat=None, doubled=False, across=False):
    """Crimp over the actual seam and leave a flat land under the washer.
    Here the displacement of the panel can exceed the thickness of a clip.
    v runs toward the free rounded end, u along the hem.
    """
    v = (v-n*v.dot(n)).normalized()
    lateral = v.cross(n)
    if lateral.dot(u)<0:
        lateral.negate()
    radius = .0109*scale
    def height(t,y):
        hit, _, _, distance = metal.ray_cast(p+v*t+lateral*y+n*.022,-n,.044)
        return .022-distance if hit is not None else 0.
    seat = max([0.]+[height(radius*cos(a*pi/8),radius*sin(a*pi/8)) for a in range(16)])
    if mat is None:
        return p+n*(seat+.00013)
    # Sheet elevations at the two folds set the bend radius. Break the
    # second leaf a little shorter so the edge of the first is exposed.
    length = .036 if across else .0235
    if across and p.y<-1.17:
        length = .029
    half = radius+.0043
    reach = radius+.0061
    tt = [-length*j/16 for j in range(16,0,-1)] + [reach*j/9 for j in range(10)]
    lifts = []
    for t in tt:
        ridge = max(height(t,half*y) for y in (-.975,-.64,-.25,0,.34,.72,.972))
        crest = .0042*exp(-((t+.019)/.0074)**2) if across else .0017*exp(-((t+.022)/.007)**2)
        lifts.append(max(.0007,ridge+.00062,crest+.00064))
    stand = max([seat+.00074]+[z for t,z in zip(tt,lifts) if abs(t)<=radius+.001])
    # Smooth across small creases without losing clearance on the high side.
    arch = []
    for t in tt:
        a = max(z-.50*abs(t-s) for s,z in zip(tt,lifts))
        arch.append(max(a,stand-.34*max(abs(t)-radius,0)))
    for _ in range(2):
        arch = [max(a,.23*arch[max(0,j-1)]+.54*a+.23*arch[min(len(tt)-1,j+1)])
                for j,a in enumerate(arch)]
    stand = max(z for z,t in zip(arch,tt) if abs(t)<radius+.0008)
    # Bedding strip beneath the two clamps nearest the camera. A cut
    # at one corner and a turned edge reveal the thinner, amber bond.
    close = p.y < -.611 and p.y > -.76 and p.x < -.755 and p.z > 5.96
    if close:
        # Follow the actual sheet after forming, including the pressure
        # trough. Stop the backing short of the raised seam.
        patch=[]
        for k in range(13):
            u=k/12
            t= -.008+u*(.029 if across else .026)
            row=[]
            for j in range(17):
                r=j/8-1
                y=(half+(.0042 if across else .00265))*r+.0019*u-.0011*across
                x=t-.0017*r-.0037*max(0.,(r-.5)*2)*u**6
                x-=.00145*max(-r,0.)**5*u**4
                y+=.00029*r*cos(14*u+.62*r)
                if not across:
                    # Skew at the adhesive end. One corner turns back on
                    # itself where the film was caught under the crimp.
                    y+=.0021*u-.0013-.0032*max(0.,-r)**5*u**4
                    x+=.0017*r+.00087*u**5*sin(12.9*r+.72)
                    x-=.0039*u**4*max(0.,-r)**3
                z=height(x,y)+.00039+.00011*sin(r*9+7*u)
                z+=max(0.,r)**5*(.00067+.00074*sin(pi*u))
                z+=.00097*u**6*(.5+.5*cos(11*r+.35*u))
                if not across:
                    z+=.00196*exp(-((u+.4*r-.56)/.087)**2)*max(0.,-r)**4
                    z+=.00077*u**4*sin(6*r+1.6)**4
                row.append(p+v*x+lateral*y+n*z)
            patch.append(row)
        w.tabs.loft(patch,w.dull if across else w.gummed,soft=True,flip=lateral.cross(v).dot(n)<0)
        for path in (patch[-1],[r[0] for r in patch],[r[-1] for r in patch]):
            setback(w.tabs,path,-.00065*n,w.dull)
    for layer in range(int(doubled)+1):
        rows = []
        for t,z in zip(tt,arch):
            if layer and (t<-.027 or t>reach*.862):
                continue
            rounded = max(0,(t-radius+.0016)/(reach-radius+.0016))
            tail = max(0,(-t-length+.005)/.005)
            width = half*(1-(.43 if across and not doubled else .29)*rounded**2-.18*tail)
            width *= 1-.084*layer
            drift = (.046*t if across else -.03*t)+layer*.00155
            if close:
                drift += layer*.00114+.00113*sin(122*t+.4)*rounded
                width *= 1-.062*layer+.061*sin(230*t)*tail
            if abs(t)<radius+.0008:
                z = stand
            row = []
            for r in (-1.,-.9,-.66,-.35,0,.38,.7,.9,1.):
                y = drift+width*r
                exposed = min(1,max(0,(sqrt(t*t+y*y)-radius)/.005))
                h = z+layer*.00094+exposed*(
                    .00054*r**4+.00029*r*sin(144*t)+.00066*rounded*(1-.38*r))
                x=t
                if close:
                    # Break the return obliquely. On the free edge the
                    # rolled corner lifts a millimetre off the backing.
                    x+=exposed*(.00127*r*tail+.00119*r*rounded)
                    h+=exposed*(.00113*sin(243*t-1.78*r)*r*r+.00049*sin(7*r+109*t)+.00067*rounded)
                    h+=.00089*exp(-((t+.014+.003*r)/.0023)**2)*(.73+.23*r)
                    if across:
                        # The punch has eased one ear of the saddle. The
                        # other corner is compressed into the seam.
                        h+=.0011*exp(-((t+.021+.005*r)/.003)**2-.66*(r-.4)**2)
                        h+=.00083*exp(-((t+.026-.0017*r)/.0029)**2-1.2*(r+.75)**2)
                        # The second leaf stops just short of the folded
                        # heel. A crease runs back from the loaded corner.
                        h+=.00132*exp(-((t+.017-.004*r)/.0037)**2-2.2*(r+.59)**2)
                        if layer:
                            x-=.00162*r*max(0.,-t/.032)**3
                            h+=.00119*exp(-((t+.025-.005*r)/.0039)**2-3.4*(r-.5)**2)
                            h+=.00088*exposed*exp(-((t+.012+.004*r)/.0031)**2-4.1*(r-.32)**2)
                            h+=.00054*exposed*exp(-((t+.013-.002*r)/.0027)**2-6.2*(r+.65)**2)
                    h=max(z+layer*.00094+.00006,h)
                row.append(p+v*x+lateral*y+n*h)
            rows.append(row)
        finish = w.dull if close and doubled else mat
        if layer:
            finish = w.tin if close else w.silver
        w.tabs.loft(rows,finish,soft=True,flip=lateral.cross(v).dot(n)<0)
        for e in (rows[-1],rows[0],[a[0] for a in rows],[a[-1] for a in rows]):
            setback(w.tabs,e,-n*.00057,w.steel)
    return p+n*(stand+.00094*int(doubled))


def side_covers(w):
    """Eight dissimilar sloping leaves, incl. the two at S1 upper left."""
    trim, clips = Sheet(), Sheet()
    substrate = []
    bare = rolled_sheet(w,'2024 rolled shoulder','C2C6C2',.695,.329,True)
    straw = rolled_sheet(w,'5056 ivory anodizing','CECFB9',.50,.409,False)
    for i in range(2*COVERS):
        s = -1 if i < COVERS else 1
        j = i % COVERS
        near = i in (0,1)
        side = part('Side cover', i)
        mat = [bare,straw,w.satin,w.silver,w.silver,w.anod,w.satin,w.silver][i]
        outer = V((s*1.265,0,5.514 if s<0 else 5.47))
        a = V((s*.767,SHOULDER_Y[j]+.0015,6.0455))
        b = V((s*.767,SHOULDER_Y[j+1]-.0015,6.0455))
        v = outer - V((a.x,0,a.z))
        d = v.normalized()
        n = d.cross(Y).normalized()*s
        centers = [t+w.rng.uniform(-.003,.003) for t in CLIP_CENTERS]
        places = EAVE_CENTERS[j%2]
        def skin(u,t):
            h = buckle(u,t,i,centers)
            if near:
                h += shoulder_set(u,t,i)
            line = a.lerp(b,u) + t*v + n*h
            # A sheet held at five points opens slightly between them.
            if near:
                sweep = .0028*sin(9.3*t+.31)*sin(4.63*t+.26)
                line += Y*sweep*(u if i==0 else 1-u)
                for k,lug in enumerate(places):
                    du = (u-lug)
                    if abs(du)<.21 and t<.32:
                        grip = exp(-((t-.028)/.028)**2 - (du/.043)**2)
                        bend = exp(-((du-(k-1.37)*t*.57)/(.023+t*.22))**2 - ((t-.068)/.098)**2)
                        # Grip makes a very short trough, then the sheet
                        # returns to plane over a few centimetres.
                        lip = exp(-((t-.052)/.049)**2-((du+(k-1.23)*.046)/.029)**2)
                        line += n*((.0037*bend-.00177*lip)*min(1,t*26)-.0024*grip)
            if i==0:
                roll = sin(pi*(t-.09)/.187)**2*u**6*min(1,t*16)
                line += (.0046*n-.0013*Y)*roll
            return line
        plate = Sheet()
        if not near:
            us = index_samples(12,(.013,.032,.967,.989)+places)
            ts = index_samples(16,[.013,.030,.972]+centers)
        else:
            # Spend the existing grid on the first 15 cm of each leaf.
            near_edge = [j*.34/45 for j in range(46)]+[.34+j*.66/22 for j in range(1,23)]
            if i==0:
                near_edge=[1-u for u in near_edge]
            us=sorted(set(near_edge+[.032,.967]+list(places)))
            ts=sorted(set([j*.244/54 for j in range(55)]+[.244+j*.756/36 for j in range(1,37)]+centers+[.031]))
        grid = [[skin(u,t) for u in us] for t in ts]
        plate.loft(grid,mat,soft=True,flip=s>0)
        for edge in (grid[0],grid[-1],[r[0] for r in grid],[r[-1] for r in grid]):
            setback(plate,edge,-n*.0045,w.soft)
        plate.finish(w,'Anodized sloping skin',side)
        if near:
            shoulder_finish(side,plate,a,b,d,places)
            if not i:
                springback(side,a,b,d,n)
        # A formed channel clips over the backed joint. The darker return
        # follows the irregular edge of this panel and hides the hull below.
        hem = Sheet()
        path = [r[0]-Y*.0015 for r in grid]
        if i==0:
            leading_edge = list(zip(ts,[r[-1] for r in grid]))
        if i==1:
            # The darker leaf rises higher in places. Spring the cap over
            # both edges to keep that leaf from piercing the rolled bead.
            j0 = 0
            for k,t in enumerate(ts):
                while leading_edge[j0+1][0]<t:
                    j0 += 1
                ta,pa = leading_edge[j0]
                tb,pb = leading_edge[j0+1]
                other = pa.lerp(pb,(t-ta)/(tb-ta))
                load = (other-path[k]).dot(n)
                path[k] += n*max(0.,load-.00135)
        if i==1:
            # Narrow formed joint held out of true by unequal pull on
            # either side. Flange width exceeds both edge offsets.
            for k,t in enumerate(ts):
                path[k] += Y*(.00205*sin(23*t+.4)*sin(11*t+.07)+.00054*cos(71*t))
                path[k] += n*(.00052+.00048*cos(t*49+1.728))
        rolled_trim(hem,path,Y,n,w.silver if i==1 else w.soft)
        if i == 1:
            hem.loft([[p+Y*y+n*z for y,z in ((-.002,-.003),(-.001,.002),(.001,.0041),
                                              (.0016,.0039),(.0028,.001))] for p in path],w.dural)
        left,right,depth = (.009,.010,.0063) if i==1 else (.012,.013,.0025)
        hem.loft(([p-Y*left-n*depth for p in path],
                  [p+Y*right-n*depth for p in path]),w.ink)
        hem.finish(w,'Shoulder Z strip',part('Seam strip',i))
        # Hard fold over the cabin corner. Finish against the roof edge only.
        path = grid[0]
        if near:
            path = [p+V((s*(.00061*sin(62*p.y)+.00032*cos(127*p.y)),0,
                         .00055*cos(73*p.y)+.00033*sin(118*p.y))) for p in path]
        trim.loft([[p+V((s*x,0,h)) for x,h in (
            (-.005,-.006),(-.005,.0006),(-.004,.00155),(.0002,.0016),(.002,.0007),
            (.0048,-.0022),(.0056,-.0035),(.0043,-.0054))] for p in path],w.soft)
        if j==COVERS-1:
            rolled_trim(trim,[r[-1] for r in grid],Y,n,w.soft)
        def normal_at(u,t):
            # Use a small annulus so the clips follow the local seat
            # without exaggerating any one of the concentrated wrinkles.
            span = skin(u+.017,t)-skin(u-.017,t)
            run = skin(u,t+.013)-skin(u,t-.013)
            return run.cross(span).normalized()*s
        if near:
            substrate += [plate,hem]
            press = contact_surface(substrate+[trim])
        staples = Sheet()
        for k,t in enumerate(centers):
            point = skin(.032,t)
            doubled = (i,k) == (1,0)
            seat = normal_at(.032,t) if near else n
            mat = (w.silver if i%2 else w.soft) if k in (0,3) or (i+k)%4==2 else None
            scale = w.rng.uniform(.85,1.06)
            if near:
                point = fitted_tab(w,press,point,d,Y,seat,scale,mat,doubled,True)
            elif mat:
                w.tab(point-.0095*Y,d,Y,n,mat,w=.0275,h=.049,bridge=True)
                point += n*.002
            button(staples,w,point,seat,scale,near,k in (0,3))
        staples.finish(w,'Panel pins',part('Cover pins',i))
        # Light folded leaves at the roof-edge fasteners. Opposite sides of
        # this rail were assembled in different orders.
        for k,u in enumerate(places):
            p = skin(u,.031)
            seat = normal_at(u,.031) if near else n
            scale = (.736 if j==0 else .69) if k==2 else (.619 if i==1 and k==0 else .69)
            mat = w.satin if j else (w.silver if k==2 else w.soft)
            if k!=1 and not (j==0 and k==2):
                mat = None
            if near:
                p = fitted_tab(w,press,p,Y,d,seat,scale,mat)
            elif mat:
                w.tab(p-d*.006,Y+.043*(k-1.25)*d,d,n,mat,
                      .022 if k==1 else .029,.035 if k==1 else .04)
                p += n*.00165
            button(clips,w,p,seat,scale,near,k!=2)
    trim.finish(w,'Turned eaves')
    clips.finish(w,'Corner fastenings')


# ------ Thermal blanket, aft housing and interstage gap ------

def foil_settings(w):
    """Same acg_foil002 maps as the other Eagle blankets, much less loft
    here. A few real spanning folds between the bindings do the larger work.
    """
    for mat,factor in ((w.foil,.26),(w.deep,.32)):
        for node in mat.node_tree.nodes:
            if node.type == 'BUMP':
                node.inputs['Distance'].default_value *= factor
            elif node.type == 'MAP_RANGE':
                r = mat.roughness+.03
                node.inputs[3].default_value = r-.086
                node.inputs[4].default_value = r+.102


def stretched(batch, corners, mat, rng, div=(16,12), depth=.024, reverse=False):
    """Clamped blanket with long diagonal folds gathered to a short seam."""
    a,b,c,d = map(V,corners)
    n = ((b-a)+(c-d)).cross((d-a)+(c-b)).normalized()
    if reverse:
        n.negate()
    nu,nv = div
    phase = rng.uniform(.1,5.7)
    lines = [(rng.uniform(.06,.97),rng.uniform(.03,.98),rng.uniform(.033,.079),
              rng.uniform(-1.,1.)) for i in range(7)]
    def surface(u,t):
        h = .19*sin(7*u+t*4.2+phase)+.12*sin(11.7*t+u*4.7+phase)+.038*sin(29*u+t*21)
        for p,q,r,m in lines:
            # A pair of close bends makes the ridge and its return.
            e = (u-p*(1-t)-q*t)/r
            h += m*(exp(-e*e)-.39*exp(-2*(e-.97)**2))
        f = min(1.,4.3*sqrt(max(0,u*(1-u)*t*(1-t))))
        return a.lerp(b,u).lerp(d.lerp(c,u),t)+n*depth*f*(h+rng.uniform(-.096,.096))
    grid = []
    for j in range(nv+1):
        row = []
        for i in range(nu+1):
            u = i/nu if i==0 or i==nu else (i+rng.uniform(-.24,.24))/nu
            t = j/nv if j==0 or j==nv else (j+rng.uniform(-.24,.24))/nv
            row.append(surface(u,t))
        grid.append(row)
    batch.loft(grid,mat,soft=True,flip=reverse)
    return grid


def interstage(w):
    """Copper blanket over the launch seam, clear of the underside flutes.
    The core extends to Y 1.06. Leave enough purchase at the two ends.
    """
    foil,bands = Sheet(),Sheet()
    rng = Random(INTERSTAGE_SEED)
    ends = BLANKET_BAYS
    for j,(lo,hi) in enumerate(zip(ends,ends[1:])):
        along = (1.102,1.105,1.117,1.107,1.104)
        a = V((lo,along[j],3.363))
        b = V((hi,along[j+1],3.363))
        c = b+V((-.014,.044, .598))
        d = a+V((-.014,.044, .598))
        grid = stretched(foil,[a,b,c,d],w.deep,rng,(23,14),.026,True)
        setback(foil,grid[0],-.072*Y,w.deep)
        path = [r[0] for r in grid]
        rolled_trim(bands,path,X,Y,w.tape)
        if j==0:
            setback(foil,path,-.138*Y,w.deep)
        if j==len(ends)-2:
            setback(foil,[r[-1] for r in grid],-.138*Y,w.deep)
        for k in (2,7,13):
            w.tab(path[k],Z,X,Y,w.steel,.021,.057)
    foil.finish(w,'Interstage gather',part('Interstage wrap'))
    bands.finish(w,'Interstage retaining tape')


def louvres(w):
    """Thin folded blades in an open frame below the raised bay. Normal
    pitch is 36 mm. Three uneven end cuts are covered by the side rail.
    """
    frame = Sheet()
    dark = w.k.mat('Louvre recess','29282A',.34,.49)
    mag = w.k.mat('Heater extrusion','89837F',.676,.302)
    frame.face(frame.ring([(-1.061,1.05,3.969),(1.061,1.05,3.969),
                           (1.061,2.045,3.969),(-1.061,2.045,3.969)]),dark)
    for j in range(LOUVRES):
        y = 1.071+j*.036
        plate = Sheet()
        extension = END_OFFSETS.get(j,0.)
        section = ((-.017,.005),(-.016,-.002),(-.013,-.005),(-.005,-.004),
                   (.012,.003),(.014,.006),(.013,.008),(.01,.009))
        plate.loft([[(x,y+t,3.955+h+z) for t,h in section]
                    for x,z in ((-1.058,0),(-.642,-.0008),(-.032,-.0003),
                                (.581,.0006),(1.058+extension,0))],
                   mag if j%7!=3 else w.soft)
        plate.finish(w,'Folded blade',part('Louvers',j))
    for x in (-1.059,.03,1.059):
        y0,y1 = 1.042,2.029
        profile = [(-.019,.023),(-.018,0),(-.013,-.005),(.014,-.005),(.019,.002),(.019,.023)]
        frame.loft([[(x+t,y,3.947+h) for t,h in profile] for y in (y0,y1)],w.soft)
        for j in range(8):
            p = V((x,y0+.085+j*.115,3.942))
            frame.pin(p,-Z,[(-.003,.008),(.002,.008),(.003,.006)],dark,8)
    for y in (1.053,2.025):
        frame.loft([[(x,y+u,3.953+v) for u,v in
                    ((-.02,.021),(-.018,-.008),(-.014,-.011),(.008,-.011),(.013,-.004),(.013,.023))]
                    for x in (-1.074,1.074)],w.silver)
    frame.finish(w,'Equipment sill and bearer')


def short_harness(w,metal):
    """Short paired leads in the recess under the aft quad. The lower
    strain relief turns around the sill. The two cables take slightly
    different bends before going under the gusset at the top."""
    # Form them around a pair of P-clips over the two narrow ribs.
    route=[V(p) for p in ((-1.049,1.141,3.961),(-1.094,1.141,3.957),
                          (-1.127,1.162,3.975),(-1.124,1.201,4.023),
                          (-1.098,1.274,4.075),(-1.095,1.301,4.132),
                          (-1.142,1.356,4.215),(-1.151,1.355,4.296),
                          (-1.121,1.321,4.346),(-1.094,1.314,4.404),
                          (-1.106,1.35,4.493),(-1.134,1.425,4.549),
                          (-1.118,1.457,4.612),(-1.057,1.469,4.656))]
    for layer in range(2):
        points=[pt+V((-.003*layer,layer*(-.022-.011*sin(.836*k)),.004*layer))
                for k,pt in enumerate(route)]
        for _ in range(2):
            points=[points[0]]+[a.lerp(b,u) for a,b in zip(points,points[1:]) for u in (.21,.79)]+[points[-1]]
        w.k.tube('Shielded aft lead',points,.008 if layer else .0102,
                 w.ink if layer else w.dull,w.asc)
    for j,index in enumerate((5,9)):
        center=route[index]-Y*.011
        # Each strap spans the pair. Both feet extend into the backing.
        line=[(-.049,.042),(-.043,.024),(-.027,.021),(-.024,.001),
              (-.02,-.011),(0,-.016),(.019,-.014),(.024,.007),
              (.029,.022),(.044,.024),(.047,.042)]
        metal.loft([[center+X*x+Y*(y+t*.12)+Z*t for y,x in line]
                    for t in (-.012,.012)],w.soft if j else w.satin)
        for sign in (-1,1):
            p=center+Y*(sign*.036)+X*.019
            metal.pin(p,-X,[(-.018,.009),(.002,.009),(.004,.007)],w.silver,8)
    for j,h in enumerate((0,-1)):
        p=route[h]-Y*.007
        metal.pin(p,-X,[(-.011,.034),(.025,.034),(.028,.029),(.032,.018)],w.steel,10)
        metal.pin(p,-X,[(.024,.026),(.035,.026)],w.soft if j else w.gummed,10)


def thermal_edges(w):
    """Small wrinkled nickel strip at either side of the equipment bay,
    wider diagonal gusset at the RCS attachment, dark recessed side field.
    """
    rng = Random(EDGE_SEED)
    for i,s in enumerate((-1,1)):
        blanket,frames = Sheet(),Sheet()
        n = s*X
        def p(y,z,d=0.):
            return V((s*(1.077+d),y,z))
        # Backing is stepped between an inner shield and an outer turned blanket.
        pressed(w,frames,[p(1.041,3.976,-.013),p(2.024,3.976,-.013),
                          p(2.024,5.106,-.013),p(1.041,5.15,-.013)],w.carbon,
                bow=.006,reverse=s<0,bands=(3,),pins=(0,3),folded=True,div=(11,12))
        # Hand-trimmed flanking strips, as on LOOK 16/17. The wider pleat
        # near the attachment is carried up to the boom at Y 1.44.
        strip = (p(1.925,3.96),p(2.056,3.975),p(2.056,5.127),p(1.889,5.121))
        grid = stretched(blanket,strip,w.foil,rng,(12,35),.014,s<0)
        for path in ([r[0] for r in grid],[r[-1] for r in grid]):
            rolled_trim(frames,path,Y,n,w.tape)
            setback(blanket,path,-n*.021,w.foil)
        gusset = (p(1.397,4.592,.007),p(1.935,3.992,.006),
                  p(1.916,4.864,.008),p(1.334,4.941,.006))
        grid = stretched(blanket,gusset,w.foil,rng,(19,21),.023,s<0)
        for k,path in enumerate((grid[0],grid[-1],[r[0] for r in grid])):
            rolled_trim(frames,path,Z if k<2 else Y,n,w.soft)
            setback(blanket,path,-n*.024,w.foil)
        for j in (2,6,12,18):
            w.tab(grid[0][j],Y,Z,n,w.tape if j==6 else w.silver,.029,.038)
        for y in (1.088,1.283):
            path = [p(y+.017*j,3.982+.255*j,-.011) for j in range(5)]
            rolled_trim(frames,path,Y,n,w.soft)
        rod_fit(part('Lap strip',i),p(2.050,3.964),p(2.050,5.123),.008)
        rod_fit(part('Bottom strip',i),p(1.048,3.959),p(2.059,3.959),.008)
        # Turn the nickel around the back edge, exposing the binding.
        a,b = p(2.058,3.971),p(2.058,5.119)
        setback(blanket,[a,b],-n*.037,w.foil)
        frames.loft([[p(y,z,q) for z,q in ((3.996,-.051),(3.968,-.019),
            (3.959,-.014),(3.959,.003),(3.965,.006),(3.992,.005))]
                      for y in (1.042,2.054)],w.soft)
        if s<0:
            short_harness(w,frames)
        blanket.finish(w,'Nickel end strips',part('Thermal edge',i))
        frames.finish(w,'Bay cheek stiffeners')


def aft_panels(w):
    """Four slightly dished panels with separately pinned edges. The exposed
    end of a free lip is brighter, the opening under it darker (LOOK 17).
    """
    frame = Sheet()
    sheets = (w.satin,w.anod,w.satin,w.anod)
    for i in range(BAYS):
        left,right = AFT_STATIONS[i:i+2]
        def surface(u,t):
            x = left+.002+(right-left-.004)*u
            x += (.0048*sin(pi*t)*cos(5*t+i*1.4))*(u**4+(1-u)**4)
            bow = sin(pi*t)*sin(pi*u)*(.013,.008,.016,-.0075)[i]
            wave = .004*sin(pi*t)*sin(3*t+5*u+.77*i)
            lift = (.032*(u**6)*exp(-((t-.482)/.18)**2) if i==2 else 0)
            air = .0035*cos(7.5*t+i)*((1-u)**4+u**4)
            y = 2.032+.016*t+bow+wave+lift+air
            z = 3.971+1.125*t+.004*sin(u*pi)*cos(i+.85)
            return V((x,y,z))
        sheet = Sheet()
        rows = [[surface(k/14,j/24) for k in range(15)] for j in range(25)]
        sheet.loft(rows,sheets[i],soft=True,flip=True)
        for e in (rows[0],rows[-1],[r[0] for r in rows],[r[-1] for r in rows]):
            setback(sheet,e,-Y*.006,w.soft)
        sheet.finish(w,'Aft shutter',part('Aft panel',i))
        a = V((left,2.029,3.972))
        b = V((left,2.046,5.1))
        rod_fit(part('Bay seam',i),a,b,.0043)
        # Treat seams as standing bands with independent turned returns.
        frame.loft([[p+X*x+Y*y for x,y in ((-.023,-.016),(-.022,-.004),
                       (-.019,.001),(.018,.001),(.022,-.004),(.022,-.016))]
                       for p in (a,b)],w.soft)
        fast, foot = Sheet(), Sheet()
        for k,t in enumerate(AFT_CLIPS):
            p = surface(.027,t)
            fast.pin(p,Y,[(-.006,.012),(.001,.012),(.003,.008)],w.soft,10)
            fast.pin(p,Y,[(.002,.005),(.004,.004)],w.ink,8)
            if k in (0,4) or (k==1 and i==0):
                w.tab(p-.004*X,Z,X,Y,w.silver,.030,.049)
        for k in range(3):
            p = surface((k+.5)/3,.013)
            if k==0:
                w.tab(p-.002*Z,X,Z,Y,w.tape if i!=1 else w.soft,
                      .031,.036,double=i in (0,2))
            foot.pin(p,Y,[(-.004,.009),(.002,.0093),(.004,.006)],w.steel,8)
        fast.finish(w,'Retaining snaps',part('Fasteners',i))
        foot.finish(w,'Lower edge snaps',part('Cap studs',i))
    # Stepped lower sill projects just over the blades. Gray and amber
    # corner tabs lap back onto it.
    for z in (3.972,5.093):
        frame.loft([[V((x,y,z+h)) for y,h in
                      ((2.007,.012),(2.022,.017),(2.029,.015),(2.032,-.012),
                       (2.037,-.014),(2.041,-.011),(2.043,.002))]
                     for x in (-1.057,1.057)],w.soft)
    frame.finish(w,'Backplate stand offs')


def aft_caps(w):
    """The ridged thermal hood follows the real asymmetric profile of the
    shared rear equipment box instead of continuing the pressure vessel."""
    rim = Sheet()
    top = [(-1.065,5.158),(-.398,5.609),(.19,5.609),(.259,5.609),
           (.769,5.438),(1.064,5.115)]
    # Left and right upper sheets meet at the offset bay stud.
    for k in range(CAPS):
        plate = Sheet()
        points = top[:3] if k==0 else top[2:]
        grid = [[] for _ in range(13)]
        for j,((a,z1),(b,z2)) in enumerate(zip(points,points[1:])):
            length = max(3,round(25*(b-a)))
            for i in range(length+1):
                if j and i==0: continue
                u = i/length
                x = a+u*(b-a)
                t = (x-points[0][0])/(points[-1][0]-points[0][0])
                x += .002*(1-2*t)
                for l,row in enumerate(grid):
                    v = l/12
                    roll = sin(pi*t)*(.0078*sin(5*t+.83*k+v*3.7)*sin(pi*v)
                           +.010*(1-v)**5)
                    y = 2.064-.022*v+roll
                    zz = (1-v)*(5.084-.005*sin(7*t+k))+v*(z1+(z2-z1)*u)
                    row.append(V((x,y,zz)))
        plate.loft(grid,w.silver if k==0 else w.anod,soft=True,flip=True)
        lower = grid[0]
        setback(plate,lower,-Y*.018,w.steel)
        setback(plate,grid[-1],-Y*.015,w.soft)
        rolled_trim(plate,[r[0] for r in grid],X,Y,w.soft)
        rolled_trim(plate,grid[-1],Z,Y,w.silver)
        for j in range(3,len(lower),6):
            p = lower[j]
            along = (lower[j+1]-lower[j-1]).normalized()
            up = (grid[1][j]-p).normalized()
            normal = up.cross(along).normalized()
            w.tab(p+up*.012,along,up,normal,w.soft,.030,.037)
            pin = p+up*.017
            plate.pin(pin,normal,[(-.009,.005),(.001,.005)],w.steel,8)
            button(plate,w,pin+.001*normal,normal,.88,enamel=True)
        for j in range(1,len(lower)-1,5):
            p = grid[-1][j]
            w.tab(p-.014*Z,X,Z,Y,w.dural,.032,.046)
            button(plate,w,p-Z*.019+Y*.001,Y,.84)
        plate.finish(w,'Hood lap',part('Aft cap',k))
    rod_fit(part('Bay seam',BAYS),V((-1.06,2.053,5.079)),V((1.06,2.054,5.084)),.0048)
    # Four running covers, riveted to the upper box, with bent side returns.
    corners = top[:2]+top[3:]
    for j,((x0,z0),(x1,z1)) in enumerate(zip(corners,corners[1:])):
        a,b = V((x0,1.046,z0)),V((x1,1.046,z1))
        c,d = V((x1,2.043,z1)),V((x0,2.043,z0))
        pressed(w,rim,(a,b,c,d),[w.satin,w.carbon,w.frost,w.ink][j],bow=.007,
                bands=(2,),pins=(2,3),folded=True)
        if j in (0,3):
            edge = [a,d] if j==0 else [b,c]
            setback(rim,edge,-Z*.077,w.carbon)
    for i,verts in enumerate((corners[:2][::-1],corners[2:])):
        pts = [V((verts[0][0],1.045,verts[0][1]))]
        refit_curve(part('Bay edge',i),pts+[V((x,2.045,z)) for x,z in verts],.0065)
    rim.finish(w,'Upper equipment housing')


def tan_cover(w):
    """Small tan capsule, unlettered. Function uncertain in the photo."""
    plate = Sheet()
    ob = part('Aft pad')
    q = V((.817,2.043,4.18))
    # Rounded ends of the stamped patch and the retaining flange.
    def perimeter(r,depth):
        return [q + V((r*cos(a),depth,r*sin(a)+mid)) for mid,offset in ((.052,0),(-.052,pi))
                for a in (offset+j*pi/12 for j in range(13))]
    loops = [perimeter(radius,depth) for radius,depth in
             ((.051,-.015),(.052,.001),(.050,.003),(.041,.004),
              (.039,.008),(.034,.017),(.023,.023),(.006,.026))]
    plate.loft(loops[:4],w.frost,close=True,soft=True,flip=True)
    plate.loft(loops[3:],w.tan,close=True,soft=True,flip=True)
    plate.face(plate.ring(loops[-1][::-1]),w.tan)
    for j in (1,6,11,14,19,24):
        plate.pin(loops[2][j],Y,[(-.003,.0035),(.002,.0035)],w.silver,8)
    plate.finish(w,'Tan oval',ob)


def harness(w):
    """Recessed circular connector with backing flange, a compressed loop,
    grommet and short sleeves around both bends. No loose wires."""
    metal, dark = w.soft, w.steel
    fittings = Sheet()
    c = V((-.894,2.041,4.743))
    fittings.pin(c,Y,[(-.025,.083),(.002,.083),(.007,.079),(.009,.073)],w.silver,24)
    for j in range(8):
        d = X*cos(j*pi/4)+Z*sin(j*pi/4)
        fittings.pin(c+.009*Y+.069*d,Y,[(-.001,.007),(.005,.0065)],dark,6)
    ref = part('Aft connection')
    ref.location.y = 2.065
    w.k._bevel(ref,.004)
    ref = part('Aft wiring')
    w.k._bevel(ref,.003)
    for d,r,m in ((.043,.065,w.ink),(.06,.067,w.soft),(.071,.064,w.steel),
                  (.095,.035,w.soft),(.113,.037,w.silver),(.126,.035,w.ink)):
        fittings.pin(c+Y*d,Y,[(-.005,r),(.002,r),(.0035,r*.9)],m,16)
    hops = [(-.894,2.161,4.743),(-.891,2.175,4.735),(-.87,2.176,4.716),
            (-.832,2.175,4.693),(-.826,2.17,4.672),(-.837,2.171,4.613),
            (-.87,2.168,4.565),(-.909,2.16,4.539),(-.966,2.15,4.547),
            (-1.023,2.131,4.57),(-1.072,2.102,4.62),(-1.118,2.071,4.699),
            (-1.132,2.021,4.814),(-1.115,1.917,4.882),(-1.051,1.899,4.9)]
    hops = [V(p) for p in hops]
    # Two tighter bends with a little straight between.
    for i in range(2):
        hops = [hops[0]]+[a.lerp(b,t) for a,b in zip(hops,hops[1:]) for t in (.2,.8)]+[hops[-1]]
    refit_curve(part('Harness'),hops,.011)
    for j in (9,19,38,47):
        v = (hops[j+2]-hops[j-2]).normalized()
        fittings.pin(hops[j],v,[(-.013,.011),(-.011,.014),(.01,.014),(.013,.011)],metal,12)
    fittings.pin(hops[-1],-X,[(-.005,.041),(.029,.041),(.04,.028),(.051,.022)],metal,16)
    fittings.finish(w,'Harness necks')


def aft_bay(w):
    aft_panels(w)
    aft_caps(w)
    tan_cover(w)
    harness(w)
    interstage(w)
    louvres(w)
    thermal_edges(w)


def rod_fit(ob, a, b, radius=None):
    """Re-span an inherited cylindrical part using its original unscaled mesh."""
    lo = min(p.co.z for p in ob.data.vertices)
    hi = max(p.co.z for p in ob.data.vertices)
    ob.location = (a+b)*.5
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = (b-a).to_track_quat('Z','Y')
    ob.scale.z = (b-a).length/(hi-lo)
    if radius:
        ob.scale.x = ob.scale.y = radius/ob.data.vertices[0].co.x


def refit_curve(ob, pts, radius):
    sp = ob.data.splines[0]
    if len(pts) > len(sp.points):
        sp.points.add(len(pts)-len(sp.points))
    sp.points.foreach_set('co',[q for p in pts for q in (*p,1.)])
    ob.data.bevel_depth = radius


# ------ Asymmetric cheeks, skirts and tank anchors ------

def shroud_rings(i,s):
    """Develop the octagons from the stations of the shared tank, inner
    first. The rear left break is higher on the pale casing. At +X the
    octagon closes onto a nearly square, silvery cover (LOOK 20).
    """
    src = part('Tank shroud',i).data.vertices
    cage = [[vert.co.copy() for vert in src[j*FACETS:(j+1)*FACETS]] for j in range(RINGS)]
    c,h = TANK_AXES[s]
    if s < 0:
        cage.reverse()
        cage[1][1].y += .044
        cage[1][3].z += .038
        cage[2][0].x -= .034
        cage[2][5].z -= .044
        cage[2][7].y += .023
        cage[2][1].y += .053
        cage[2][2].z -= .027
        # Slightly irregular octagonal end, no stepped cylinder.
        for j,p in enumerate(cage[3]):
            p.y += (.016,.018,-.012,-.01,-.016,-.022,.012,.015)[j]
            p.z += (.012,-.013,-.03,-.028,-.012,.008,.03,.01)[j]
    else:
        cage[1][0].y += .036
        cage[1][3].z -= .027
        cage[2][1].y += .054
        cage[2][2].x += .026
        cage[2][5].z -= .062
        cage[2][0].x -= .029
        cage[2][6].x += .021
        outline = ((.357,.036),(.312,.326),(.002,.342),(-.315,.327),
                   (-.364,-.011),(-.305,-.325),(.018,-.361),(.310,-.312))
        cage[3] = [V((s*(c+.58), .021+dy,h+dz)) for dy,dz in outline]
    return cage


def lap_fastener(w,trim,pt,along,toward,n,scale,material,pair=False):
    """Folded keeper over the two turned edges. Fold on the high side,
    short finger over the low side. The clinch bears on the short end.
    """
    u=along.normalized()*scale
    v=toward.normalized()*scale
    lip=pt-v*.002
    for j in range(1+int(pair)):
        pts=[]
        for y,h,width,shear in ((-.038,.0008,.009,-.003),(-.029,.004,.014,-.002),
                                (-.014,.006,.014,0),(-.005,.007,.015,0),
                                (.009,.0038,.015,0),(.021,.003,.015,0),
                                (.031,.0036,.010,.001)):
            pts.append([lip+u*(x*width+.005*j)+v*(y*(1-.22*j)+x*shear)
                        +n*(h+j*.00137+x*x*.00124*(1+.73*sin(88*y)))
                        for x in (-1.,0.,1.)])
        trim.loft(pts,material if not j else w.silver,flip=u.cross(v).dot(n)<0)
        setback(trim,pts[-1],-.0017*n,w.dull)
    trim.pin(lip+.018*v,n,[(-.012,.0104),(.0048,.0104),(.007,.0066)],
             w.soft if material==w.silver else w.silver,9)


def cheek_leaf(w, skin, trim, corners, j):
    """Three folds meet at the projecting ends of the pale tank.
    The long cover is fitted from two pieces on either side of the batten,
    spliced at different stations. Small drawing creases terminate at pins.
    """
    n=-X
    t0,t1,t2,t3,t4=corners
    p0=t0.lerp(t1,.005)
    p4=t4.lerp(t3,.005)
    step=t2-(t1+t3)*.5
    stamps=((.091,.358,.766,.944),(.061,.479,.863))[j]
    station=(.36,.47)[j]
    def join(u):
        return station+(.033 if not j else -.048)*u+.0041*sin(7*u+.8*j)
    def tool(u,t,high):
        top=p0.lerp(t1,u)
        bottom=p4.lerp(t3,u)
        body=top.lerp(bottom,t)+step*u*min(2*t,2-2*t)
        # Spring in thin polygonal sheets. The perimeter and batten are
        # seats, the shapes between them span the angled folds of the cage.
        lead=.00135*(1-u)**6*(1 if j else -1)
        bulb=.006*sin(pi*t)*(1-u)**2
        a=sin(pi*t)*sin(pi*u)
        h=lead+bulb+a*(.0028*sin(6*t-2*u+1.7*j)-.0026*cos(4*u+2*t-3*j))
        h-=.0031*exp(-((t-.30+.32*u-.15*j)/.052)**2-(u/.23)**2)
        h+=.00197*a*sin(11*t+5*u-3*j)
        # Two long, very shallow set lines and the sharper return on one.
        ridge = t-(.87-.36*u if not j else .129+.22*u)+.017*sin(4*u)
        h+=a*(.0026*exp(-(ridge/.038)**2)-.00124*exp(-((ridge+.041)/.031)**2))
        edge=sin(pi*u)**.55 if 0<u<1 else 0.
        line=t-join(u)
        # The upper lap lifts in one span and is caught down at the ends.
        toe=(.003 if high else -.0026)
        h+=toe*exp(-(line/.059)**2)*edge
        h+=.00116*edge*sin(21*u+j)*exp(-(line/.064)**2)
        for pos in stamps:
            h-=(.0024 if high else .0016)*exp(-((line-.011)/.022)**2-((u-pos)/.049)**2)
        if high:
            h+=.0041*exp(-((u-(.586 if not j else .249))/.173)**2-(line/.043)**2)
        # Pin pulls on the central ribbon. Each has its own run-out.
        for k,q in enumerate((.108,.349,.671,.868)):
            z=1-q if j else q
            line=t-z+.32*cos(k*2+j)*u
            h+=.00191*exp(-(line/.022)**2-((u-.087)/(.124+.024*j))**2)*min(1,u*28)
        return body+n*h

    finish=((w.tin,w.straw),(w.frost,w.pearl))[j]
    us=index_samples(30,(.031,.964)+stamps)
    for high in (False,True):
        # Build each course with its own rolled lip. A backing fold, deeper
        # than the maximum local lift, keeps sunlight from leaking through.
        def row(u,r):
            if high:
                cut=join(u)-.0034
                return cut+(.5-cut)*r if r<=1 else .5+(r-1)*.5
            return (join(u)+.0012)*r
        steps=20 if not high else 8
        ts=[k/steps for k in range(steps+1)]
        if high:
            ts.extend([1+k/24 for k in range(1,25)])
        surface=[[tool(u,row(u,t),high) for u in us] for t in ts]
        skin.loft(surface,finish[high],soft=True,flip=True)
        for path in (surface[0],surface[-1],[r[0] for r in surface],[r[-1] for r in surface]):
            setback(skin,path,-n*.013,w.steel)
        path=surface[0] if high else surface[-1]
        across=(t4-t0).normalized()
        if not high:
            skin.loft((path,[p+across*.021-n*.007 for p in path]),w.ink)
        else:
            # Bare edge only a fraction of the width of the fastening tabs.
            rim=[]
            for u,p in zip(us,path):
                z=.00071*sin(13*u+j)
                rim.append([p+across*y+n*h for y,h in ((.008,.0006),(.0003,.002+z),
                    (-.003,.0011+z),(-.005,-.0025),(-.003,-.006),(.004,-.009))])
            trim.loft(rim,w.silver if not j else w.soft)
    for k,u in enumerate(stamps):
        t=join(u)
        p=tool(u,t,True)
        v=(tool(u,t+.083,True)-p).normalized()
        d=(tool(u+.027,t,True)-tool(u-.027,t,True)).normalized()
        if (k+j)%2:
            lap_fastener(w,trim,p-.002*n,d,v,n,.96 if j else 1.11,
                         w.dull if j else w.silver,k==1 and not j)
        else:
            # Smaller isolated pressure washer.
            p=tool(u,t+.023,True)
            trim.pin(p,n,[(-.007,.0125),(.002,.0125),(.003,.0076)],w.soft,10)
            trim.pin(p,n,[(.002,.006),(.006,.0056)],w.steel,7)
    # Two partial strips over the short bends. The sheet is broader here,
    # so the fold catches a longer glint as the lander turns.
    for i,(a,b) in enumerate(((t0,t1),(t3,t4))):
        d=(b-a).normalized()
        inward=X.cross(d).normalized()
        edge=[]
        for k in range(17):
            t=k/16
            p=a.lerp(b,t)
            width=.014 if i else .022
            h=.0027+.00176*sin(12*t+i+.9*j)
            edge.append([p+inward*x+n*y for x,y in
                         ((-.007,-.006),(-.006,.002),(-.001,.006),
                          (.005,.006),(.88*width,h), (width,-.004))])
        trim.loft(edge,w.frost if j else w.soft)


def shroud_cap(w, i, s, outer, skin, trim):
    """Close the broken shield with overlapping end sheets."""
    n = s*X
    materials = (w.silver,w.soft)
    r = .008 if s<0 else .005
    for j in range(2):
        corners = [outer[(2+4*j+k)%FACETS] for k in range(5)]
        if s<0:
            cheek_leaf(w,skin,trim,corners,j)
            continue
        # Left edge to seam for both halves, with the middle station at
        # the widest part of the octagon. Fill using two ruled sections.
        t0,t1,t2,t3,t4 = corners
        p0 = t0.lerp(t1,.005)
        p4 = t4.lerp(t3,.005)
        # Ruled half with a turn at the midline.
        def point(u,t):
            top = p0.lerp(t1,u)
            foot = p4.lerp(t3,u)
            step = t2-(t1+t3)*.5
            basept = top.lerp(foot,t)+step*u*min(2*t,2-2*t)
            billow = sin(pi*t)*(.006+.0094*sin(pi*u)*sin(t*4+2*u+.95*j))
            billow += sin(t*pi)*sin(u*pi)*.0035*cos(11*t+5*u-j)
            billow -= .0038*exp(-((t-.32+.41*u)/.064)**2-(u/.28)**2)
            lead = .0015*(1-u)**6*(1 if j else -1)
            return basept+n*(billow+lead)
        surface = [[point(k/20,t/32) for k in range(21)] for t in range(33)]
        skin.loft(surface,materials[j],soft=True,flip=s<0)
        for edge in (surface[0],surface[-1],[r[0] for r in surface],[r[-1] for r in surface]):
            setback(skin,edge,-n*.012,w.steel)
    # Shallow fold crosses the pair. Relieved land behind the lap.
    def ribbon(t):
        p=outer[2].lerp(outer[6],t)+n*(.006*sin(pi*t)+.0016)
        if s<0:
            p += Y*(.0034*sin(9.4*t)*sin(pi*t)+.001*sin(23*t))
        return p
    edge = [ribbon(t/32) for t in range(33)]
    rolled_trim(trim,edge,Y,n,w.soft)
    for j,t in enumerate((.108,.349,.671,.868)):
        p=ribbon(t)
        if s<0:
            sign=(-1,1,1,-1)[j]
            lap_fastener(w,trim,p,Z,Y*sign,n,(.91,1.18,.99,1.06)[j],
                         w.silver if j!=2 else w.dull,j==2)
        else:
            w.tab(p+.011*Y,Z,Y,n,w.silver,.022,.041)
            button(trim,w,p+.018*Y+.001*n,n,.92,enamel=True)
    for j in range(3):
        flange = Sheet()
        a = outer[j*2]
        b = outer[j*2+1]
        inside = n.cross(b-a).normalized()*s
        for k in range(4):
            p = a.lerp(b,(k+.5+.092*sin(3.61*(k+j)))/4)+inside*.012+n*.002
            flange.pin(p,n,[(-.009,r),(.0008,r*1.10),(.0034,r*.77)],w.silver,8)
        flange.finish(w,'Folded flange heads',part('Tank flange',i*3+j))


def shield_edge(w, trim, surface, ts, n, k, s):
    """Open radius where the outer sloping panels meet at a chine.
    The spring fold is deep enough to make a narrow transverse shadow
    under grazing light.
    """
    rolled=[]
    for t in ts:
        p=surface(0,t)
        v=(surface(.14,t)-p).normalized()
        w0=.015+.0038*sin(9.8*t+2*k)+.004*(k in (3,5))
        height=.0033+.0024*sin(10*t+1.77*k)*sin(pi*t)
        rolled.append([p+v*x+n*z for x,z in ((-.004,-.006),(-.004,.001),
                         (-.001,.005),(.004,.0065),(.011,height+.001),(w0,height),
                         (w0+.001,-.0009),(w0-.001,-.004))])
    alloy=w.soft if k in (3,6,7) else w.dull if s<0 and k==5 else w.silver
    trim.loft(rolled,alloy,flip=s<0)
    for j,t in enumerate(((.097,.473,.938) if k in (3,5) else (.296,.89))):
        t+=.029*cos(8.2*k+j*3.5)
        p=surface(0,t)
        v=(surface(.14,t)-p).normalized()
        u=(surface(0,t+.04)-surface(0,t-.04)).normalized()
        # Slightly pinched heel between two panels. Scale of the head
        # stays constant on all the ribs, the saddle varies.
        if j==0 or k==5:
            collar=[]
            for a,z,f in ((-.005,.002,.85),(.004,.0072,1.),(.016,.0053,.97),
                          (.032,.0026,.91),(.047,.0022,.71)):
                collar.append([p+u*x*f+v*(a-.12*x)+n*(z+.0006*sin(x*110+k))
                               for x in (-.014,0,.016)])
            trim.loft(collar,w.satin if k%2 else w.soft,flip=u.cross(v).dot(n)<0)
            normal=(surface(.06,t)-p).cross(u).normalized()*s
            trim.pin(p+.033*v,normal,[(-.006,.008),(.004,.008),(.0056,.0067)],w.steel,8)
        else:
            trim.pin(p+.012*v,n,[(-.006,.009),(.005,.009),(.007,.005)],w.satin,8)


def panel_set(u,t,k,phase):
    """Cold folds left from the brake and short pulls off the rim. Avoid
    a repeated sine along the lengths of the radial panels."""
    center=.24+.47*(.5+.5*sin(5.6*k+phase))
    drift=.517*cos(3*k+phase)
    turn=u-center-drift*(t-.52)-.031*sin(6*t+phase)
    w=.057+.035*t
    h= (.0057*exp(-(turn/w)**2)-.0028*exp(-((turn-.093)/.075)**2))*sin(pi*t)
    # One end trails off near the long edge.
    h*=sin(pi*u)*(.5+.65*t)
    for j,q in enumerate((.16,.498,.81)):
        d=t-q-.38*sin(3.1*j+k)*u
        h+=.0035*exp(-(d/.054)**2-((u-.148)/.117)**2)*min(1,u*14)
    h+=.0034*exp(-((1-t)/.109)**2)*sin(14.1*u+k)*sin(pi*u)
    h-=.0047*exp(-((u-.952)/.054)**2)*sin(pi*t)
    # At the roll itself the old sheet and the brake fold make contact.
    return h*min(1.,t*18,(1-t)*18,u*18,(1-u)*18)


def field_patch(batch, surface, u0,t0, width,height, angle, mat, edge, lift=.0032):
    """Snipped foil over a fixing. Fit in metres on a warped parametric
    sheet instead of projecting a flat sticker onto the shape.
    """
    origin=surface(u0,t0)
    a=surface(u0+.02,t0)-origin
    b=surface(u0,t0+.02)-origin
    du=.02/a.length
    dt=.02/b.length
    n=a.cross(b).normalized()
    if n.x*origin.x<0:
        n.negate()
    rows=[]
    for i in range(8):
        t=i/7.
        y=height*(t-.5)
        row=[]
        for j in range(5):
            u=j/4.
            x=width*(u-.5+.018*sin(t*11+angle)-.19*t**8*u**3)
            f=y+.072*width*(u-.5)*cos(4.3*angle)
            pu=u0+du*(x*cos(angle)-f*sin(angle))
            pt=t0+dt*(x*sin(angle)+f*cos(angle))
            h=lift+.00071*sin(t*9-u*5+angle)+.0013*sin(pi*u)*t**4
            row.append(surface(pu,pt)+n*h)
        rows.append(row)
    batch.loft(rows,mat,soft=True,flip=a.cross(b).dot(n)<0)
    for e in (rows[0],rows[-1],[r[0] for r in rows],[r[-1] for r in rows]):
        setback(batch,e,-n*(lift+.003),edge)


def shroud_panels(w,i,s,cage):
    """Pressed thermal shields, three broken conical courses between rims.
    Read each angle break across the frame as one broad piece of metal.
    """
    skin = Sheet()
    trim = Sheet()
    rng = Random(SHROUD_SEED+i)
    pale, iron, dark = w.satin, w.soft, w.black
    if s<0:
        # Rear, top, forward, under. A lower leaf scatters broad lunar light.
        palette = ((pale,w.anod,w.silver,pale,pale,iron,dark,dark),
                   (iron,pale,w.anod,w.silver,w.tin,w.frost,dark,iron),
                   (w.straw,w.anod,w.tin,w.silver,w.straw,w.frost,iron,w.pearl))
    else:
        palette = ((dark,pale,pale,dark,dark,dark,dark,dark),
                   (dark,dark,dark,w.warm_black,w.blue_black,dark,dark,dark),
                   (dark,dark,dark,w.carbon,w.warm_black,w.carbon,dark,dark))
    for k in range(FACETS):
        ns = (k+1)%FACETS
        row = Sheet()
        for j in range(RINGS-1):
            a,b = cage[j][k],cage[j][ns]
            d,c = cage[j+1][k],cage[j+1][ns]
            mat = palette[j][k]
            n = ((b-a)+(c-d)).cross((d-a)+(c-b)).normalized()*s
            phase = rng.uniform(.7,5.9)
            amplitude = rng.uniform(.0047,.0122)
            visible = (s<0 or k in (3,4,5)) and (j==2 or (j==1 and k in (3,4)))
            def surface(u,t):
                h = amplitude*sin(pi*u)*sin(pi*t)*(
                        sin(3.7*u-1.98*t+phase)+.32*sin(6.22*t+4*u+phase))
                # Turn under at the radial join. Sparing glint across a field
                # of Pyromark on the side nearest the front jet.
                h += .0052*sin(u*pi)*sin(7.41*t+2.2*u+phase)*t*(1-t)
                h -= .0047*sin(t*pi)*exp(-((u-.075)/.076)**2)
                h += .0032*sin(8*u+phase)*sin(pi*u)*exp(-((t-.934)/.09)**2)
                if visible:
                    h+=panel_set(u,t,k,phase)
                return a.lerp(b,u).lerp(d.lerp(c,u),t)+n*h
            if visible:
                us = index_samples(17,(.028,.083,.958,.982))
                ts = index_samples(16,(.036,.961))
            else:
                us = (0,.028,.074,.141,.238,.35,.51,.70,.81,.884,.955,1.)
                ts = (0,.094,.22,.36,.493,.61,.76,.86,.934,1.)
            panel=[[surface(u,t) for u in us] for t in ts]
            skin.loft(panel,mat,soft=True,flip=s<0)
            if visible and j==2:
                # A return at each bend and a few patches against the
                # diagonal load. Keep the jet and guard envelopes clear.
                for path in (panel[0],panel[-1],[r[-1] for r in panel]):
                    setback(skin,path,-n*.006,w.steel)
                shield_edge(w,trim,surface,ts,n,k,s)
                if s<0 and k==4:
                    field_patch(trim,surface,.798,.141,.048,.087,.13,w.soft,w.dull)
                    field_patch(trim,surface,.753,.144,.033,.064,.07,w.dull,w.steel,.0052)
                if s<0 and k==7:
                    field_patch(trim,surface,.16,.805,.035,.071,1.2,w.silver,w.dull)
                if s>0 and k==4:
                    field_patch(trim,surface,.146,.612,.032,.086,-.031,w.frost,w.steel)
                if s<0 and k==5:
                    field_patch(trim,surface,.21,.208,.062,.056,.27,w.dull,w.steel)

            if j==0:
                continue
            tdir = (d-a).normalized()
            across = (b-a).normalized()
            if j==1:
                for m in range(SHROUD_PINS):
                    u = .038+rng.uniform(-.004,.005)
                    t = (m+.5+rng.uniform(-.115,.114))/SHROUD_PINS
                    p = surface(u,t)
                    if (m==0 and k%2==1) or (m==3 and k in (2,5,6)):
                        w.tab(p,tdir,across,n,w.silver,.025,.039)
                    r = rng.uniform(.0084,.0113)
                    row.pin(p,n,[(-.004,r),(.001,r*1.02),(.004,r*.76)],
                            w.satin if m%4 else iron,8)
            else:
                # Undulations at the end of the wider sheets, aligned with
                # their load-bearing pin line, break the reverse highlights.
                long_edge = s>0 and k in (0,4,7)
                advance = BLACK_RIM_PINS if long_edge else ((.18,.51,.814) if k%3 else (.18,.51))
                for m,t in enumerate(advance):
                    u = .044+.006*sin(m*4.4+k) if long_edge else .046
                    p = surface(u,t)
                    if (m==1 and k%2==1) or (long_edge and m==5 and k==4):
                        w.tab(p,tdir,across,n,w.soft,.032,.038)
                    if long_edge:
                        r = .0065+.0013*cos(1.8*m+2.6*k)
                        trim.pin(p,n,[(-.004,r),(.001,r),(.0034,r*.84)],
                                 w.satin if m%3 else w.silver,8)
                    else:
                        trim.pin(p,n,[(-.004,.0078),(.001,.008),(.004,.0058)],w.silver,8)
            # Folded silver seam well below the dark shroud on the side view.
            if not (visible and j==2) and (j,k) in ((1,3),(1,5),(2,4),(2,0),(2,2),(2,6)):
                path = [surface(0,t) for t in ts]
                rolled_trim(trim,path,across,n,w.silver)
        row.finish(w,'Shield eyelets',part('Shroud pins',i*FACETS+k))
        seam = part('Seam',i*FACETS+k)
        refit_curve(seam,[r[k] for r in cage],.0047 if k in (0,4,6) else .0027)
        seam.data.materials[0] = w.dural if k%2==0 else w.soft
    for j in range(RINGS):
        ring = part('Shroud rim',i*RINGS+j)
        refit_curve(ring,cage[j],(.004,.005,.0042,.0059)[j])
        ring.data.materials[0] = w.dural if j in (1,3) else w.soft
    for j,k in enumerate((2,4,6)):
        # Keep the small bolt carriers out of the long taped seams.
        vec = V((0,cos(k*pi/4),sin(k*pi/4)))
        p = cage[1][k].lerp(cage[2][k],.746)
        rod_fit(part('Bolt',3*i+j),p-.007*vec,p+.017*vec,.010)
        trim.pin(p,vec,[(-.009,.016),(.007,.016),(.01,.014)],w.steel,10)
    shroud_cap(w,i,s,cage[-1],skin,trim)
    # The innermost face is buried in the pressure core.
    skin.face(skin.ring(cage[0][::-s]),dark)
    skin.finish(w,'Developed octagons',part('Tank shroud',i))
    trim.finish(w,'Tank rolled edges')


def shield_tie(w,i,s,cage):
    """The two braces have unequal exposed lengths. Seat the upper ends
    through the heel of the respective lower facet, clear of the aft box.
    """
    a = V((s*1.19,.20,base.DECK+.012))
    b = cage[2][6].lerp(cage[3][6],.416 if s<0 else .486)
    v = (b-a).normalized()
    rod_fit(part('Shield tie',i),a+v*.015,b+v*.048,.0175)
    collar = Sheet()
    collar.pin(a,Z,[(-.020,.074),(.024,.074),(.033,.063)],w.steel,12)
    collar.pin(a,v,[(.018,.043),(.056,.045),(.065,.029),(.11,.028)],w.silver,12)
    collar.pin(b,v,[(-.065,.023),(-.038,.023),(-.027,.043),(.019,.048)],w.soft,12)
    for t in (.23,.79):
        p = a.lerp(b,t)
        collar.pin(p,v,[(-.017,.0175),(-.012,.02),(.012,.02),(.016,.018)],
                   w.tape if t<.5 else w.soft,10)
    collar.finish(w,'Tank stay bearings')
    stay_boot(w,a,b,v)


def pressed(w, skin, corners, mat, *, bow=.005, bands=(), pins=(), reverse=False,
            div=(8,8), pleat=0., folded=False, drawing=None):
    """Shallow dish in a four-edge shield. All fittings follow the displaced
    skin, including on the warped return panels. Edge zero is the bottom.
    """
    a,b,c,d = map(V,corners)
    n = ((b-a)+(c-d)).cross((d-a)+(c-b)).normalized()
    if reverse:
        n.negate()
    phase = w.fold.uniform(-pi,pi)
    def pos(u,t):
        pt = a.lerp(b,u).lerp(d.lerp(c,u),t)
        depression = sin(pi*t)*sin(pi*u)
        h = bow*(.81+.36*sin(4.4*t-3.2*u+phase)+.19*cos(7*u+phase))*depression
        h += pleat*exp(-((t-.48*u-.19)/.095)**2)*depression
        h += .0017*sin(9.5*t+phase)*sin(pi*t)*(u**5-.7*(1-u)**5)
        if drawing is not None:
            h+=drawn_apron(u,t,drawing)
            # Small variations of overlap at the free edge run into the
            # foot and the aperture with no change at the four corners.
            pt+=Y*(.0046*sin(pi*t)*sin(8.7*t+2*drawing)*(1-u)**4)
        return pt+n*h
    nu,nv = div
    rows = [[pos(u/nu,t/nv) for u in range(nu+1)] for t in range(nv+1)]
    skin.loft(rows,mat,soft=True,flip=reverse)
    paths = (rows[0],[r[-1] for r in rows],rows[-1][::-1],[r[0] for r in rows[::-1]])
    picks = (lambda u,v:(u,v),lambda u,v:(1-v,u),lambda u,v:(1-u,1-v),lambda u,v:(v,1-u))
    for k,path in enumerate(paths):
        du = (path[-1]-path[0]).normalized()
        dv = n.cross(du)*(-1 if reverse else 1)
        if folded:
            setback(skin,path,n*-.005,w.steel)
        if k in bands:
            rolled_trim(skin,path,dv,n,w.silver)
        if k in pins:
            count = max(2,round((path[-1]-path[0]).length/.176))
            inset = .018/(paths[(k+1)%4][0]-paths[(k+1)%4][-1]).length
            for z in range(count):
                tolerance=.13 if drawing is not None else .027
                t = (z+.5+w.fold.uniform(-tolerance,tolerance))/count
                p = pos(*picks[k](t,inset))
                if (k==0 and z==0 or k==3 and z==2) and (path[-1]-path[0]).length>.34:
                    w.tab(p-.006*dv,du,dv,n,w.silver,.026,.042)
                r = w.fold.uniform(.0069,.0096)
                skin.pin(p,n,[(-.005,r),(.002,r),(.0038,.72*r)],w.silver,8)
    return pos


def drawn_apron(u,t,j):
    """Thin painted apron drawn up on a few tabs. Folds start at a
    fastener or at a free edge and travel only partway across a bay.
    """
    h=0.
    for k,clip in enumerate((.139,.37,.611,.892)):
        delta=t-clip+(.45 if (j+k)%2 else -.23)*u+.028*sin(u*12+j)*sin(pi*u)
        falloff=exp(-((u-.088)/(.177+.049*cos(2*k+j)))**2)
        h+=falloff*(.0061*exp(-(delta/(.026+.071*u))**2)
                  -.0043*exp(-((delta+.055)/(.026+.093*u))**2))*min(1.,u*29)
        h-=.0029*exp(-((u-.04)/.046)**2-((t-clip)/.038)**2)
    # The hem springs out between the screws, especially on leaf two.
    h+=.0061*(1-u)**4*sin(4*pi*t+.54*j)**2*sin(t*pi)
    h+=.0047*exp(-((t-.164-.26*u-.16*(j%2))/.056)**2)*sin(pi*u)
    h-=.0064*exp(-((t-.814+.21*u)/.073)**2)*sin(pi*u)*sin(5.1*u+.42*j)
    h-=.0035*exp(-((u-.834+.097*t)/.049)**2)*sin(pi*t)
    return h


def apron_bridges(w,batch,surface,j,s):
    """A small number of tape ends and folded metal straps confined to
    terminations of the lap, with the dark spans clear between them.
    """
    if s>0:
        tapes=[(.157,.682,.032,.074,-.81,w.dull)] if j==0 else []
    elif j==0:
        tapes=[(.889,.638,.036,.088,1.39,w.dull)]
    elif j==1:
        tapes=[(.324,.842,.041,.078,-.84,w.dull),(.852,.364,.029,.066,1.437,w.gummed)]
    elif j==2:
        tapes=[(.115,.389,.038,.063,-.24,w.soft),(.803,.208,.038,.098,.022,w.dull)]
    else:
        tapes=[(.102,.693,.038,.095,-1.311,w.gummed)]
    for u,t,width,height,angle,mat in tapes:
        field_patch(batch,surface,u,t,width,height,angle,mat,w.ink,.0034)
    if s>0 or not j:
        return
    for i,t in enumerate(((.163,.626,.902),(.146,.373,.884),(.364,.63))[j-1]):
        along=surface(.05,t+.036)-surface(.05,t-.036)
        across=surface(.17,t)-surface(0,t)
        n=along.cross(across).normalized()
        u=along.normalized()
        # The short end catches on the black return. The wider end is
        # clinched to the outer leaf, underneath the dark elastic washer.
        strips=[]
        for k,(d,wid,offset) in enumerate(((-.026,.009,-.003),(-.019,.016,.004),
                    (-.005,.019,.006),(.006,.019,.005),(.019,.017,.004),
                    (.027,.016,.0021),(.041,.012,.0022))):
            line=surface(max(0.,d/across.length*.17),t)+across.normalized()*min(d,0.)
            strips.append([line+u*(a*wid+.043*d)+n*(offset+.0013*a*sin(k+t)) for a in (-1,0,1)])
        batch.loft(strips,w.dull if i==1 else w.soft,soft=True)
        head=strips[-2][1]
        batch.pin(head,n,[(-.011,.011),(.002,.011),(.004,.009)],w.steel,9)
        batch.pin(head,n,[(.002,.006),(.005,.006),(.006,.004)],w.silver,8)


def apron_lap(w, body, hem, i, j, s, a, b, c, d):
    """Overlap a black shield on the adjacent sheet. The turned edge
    bears on its supports at top and bottom but rises a little between
    them. A narrow riveted band is exposed at the forward overlap.
    """
    mask=(w.carbon,w.warm_black,w.black,w.blue_black)[j] if not i else (
        w.warm_black,w.black,w.carbon,w.black)[j]
    axis = s*X
    # Put a little twist into the seat, with the free end toward -Y.
    if j:
        a = a-Y*(.018,.027,.015)[j-1]+axis*.007
        d = d-Y*(.033,.013,.024)[j-1]+axis*.004
    if j<3:
        b = b+Y*.008-axis*.006
        c = c+Y*.007-axis*.008
    # Shallow diagonal bends meet the leading edge of the overlap.
    value = w.fold.uniform(-.015,.011)
    fitted=s<0 or j==0
    surf = pressed(w,body,(a,b,c,d),mask,bow=(.013,-.010,.016,.009)[j],
                   bands=(3,) if j else (0,),pins=(0,3),reverse=s<0,
                   pleat=value,folded=True,div=(19,27) if fitted else (13,17),
                   drawing=j if fitted else None)
    apron_bridges(w,hem,surf,j,s)
    setback(hem,[a,b],axis*-.07,w.black)
    if not j:
        return surf
    # Dark return visible under the overlap at a raking angle.
    seam = [surf(0,k/17) for k in range(18)]
    fold = []
    for k,p in enumerate(seam):
        t = k/17
        dip = .0094*sin(pi*t)*(.86*sin(7.3*t+1.63*j)+.34*cos(13*t+j))
        fold.append([p+Y*y+axis*(x+dip*v) for y,x,v in
                    ((.007,-.001,0),(-.006,.0008,.26),(-.013,.0005,.7),
                     (-.015,-.0023,1),(-.015,-.0078,1),(-.008,-.019,0))])
    hem.loft(fold,w.steel if j==1 else w.black,flip=s>0)
    if (i,j) not in ((0,1),(1,2)):
        return surf
    # A handful of heads on the backing plate form a short second row.
    for k,t in enumerate((.075,.239,.435,.706,.949)):
        p = surf(.115+.063*t+.008*cos(7*t),t)
        n = (surf(.16,t)-surf(.1,t)).cross(surf(.14,t+.018)-surf(.14,t-.018)).normalized()*s
        r = .0063 if k not in (1,4) else .0082
        hem.pin(p,n,[(-.006,r),(.001,r),(.004,.65*r)],w.soft if k!=1 else w.tape,8)
    for u,t in ((.314,.827),(.352,.862)):
        p = surf(u,t)
        hem.pin(p,axis,[(-.007,.011),(.001,.011),(.003,.006)],w.soft,8)
    return surf


def apron_patch(w, hem, i, s, skin):
    """Small bare-metal return at the aft foot of each skirt. Lay it
    on the actual pressed surface, trimming one end obliquely.
    """
    n = s*X
    left,high,short = (.213,.646,.244) if i else (.196,.629,.287)
    def facing(u,t):
        a = (.965-left)*u+left+(.031*t if i else -.016*t)*(1-u)
        b = .014+(short+(high-short)*u)*t+.003*sin(pi*u)
        h = .0041+.0013*sin(4.4*u-2.7*t)*sin(pi*u)*sin(pi*t)
        h += (.0028 if i else .0019)*sin(pi*u)*t**5
        return skin(a,b)+n*h

    grid = [[facing(u/16,t/14) for u in range(17)] for t in range(15)]
    hem.loft(grid,w.silver if i else w.frost,soft=True,flip=s<0)
    for path in (grid[0],grid[-1],[r[0] for r in grid],[r[-1] for r in grid]):
        setback(hem,path,-n*.009,w.soft)
    rolled_trim(hem,grid[0],Z,n,w.soft)
    rolled_trim(hem,[r[-1] for r in grid],Y,n,w.silver)
    for j,u in enumerate((.042,.367,.684,.948)):
        p = facing(u,.927)
        if j in (0,3):
            w.tab(p+.004*Z,Y,-Z,n,w.silver if j else w.dural,.028,.036)
        hem.pin(p,n,[(-.006,.008),(.001,.0085),(.004,.0065)],w.steel,8)


def lower_skirts(w):
    """Dark overlapping aprons turn under the side shields. Keep the
    lower corners inboard of the four guard supports. The factory apron
    would pass through the asymmetric -X corner on the way down.
    """
    for i,s in enumerate((-1,1)):
        body, hem = Sheet(), Sheet()
        y = (-1.205,-.713,-.148,.514,1.057) if s<0 else (-1.205,-.54,.09,.617,1.057)
        edges = [V((s*x,k,z)) for k,x,z in zip(y,(1.134,1.154,1.14,1.166,1.128),
                                                 (3.385,3.37,3.373,3.386,3.387))]
        top = [V((s*x,k,z)) for k,x,z in zip(y,(1.282,1.321,1.33,1.307,1.28),
                                              (4.111,4.159,4.143,4.105,4.111))]
        for j,(a,b,c,d) in enumerate(zip(edges,edges[1:],top[1:],top)):
            backing = apron_lap(w,body,hem,i,j,s,a,b,c,d)
        for j in (0,-1):
            setback(hem,[edges[j],top[j]],X*(-s*.082),w.ink)
        apron_patch(w,hem,i,s,backing)
        body.finish(w,'Apron panels',part('Underbody skirt',i))
        refit_curve(part('Belly rail',i),[edges[-1],*top[::-1],edges[0]],.008)
        # Runs front to back along the lower fold over the launch mounts.
        w.k.tube('Chine under blanket',edges,.005,w.silver,w.asc)
        hem.finish(w,'Apron returns')
        yield i,s,top


def side_walls(w,i,s,top):
    """Large facets turn toward and away from the tank. The black areas
    carry through from the dark cabin mask but stop at the FACE join.
    """
    flank = Sheet()
    y = [p.y for p in top]
    rail_z = 5.514 if s<0 else 5.470
    rim = [V((s*1.265,k,rail_z)) for k in y]
    waist = [V((s*x,k,z)) for x,k,z in zip((1.282,1.395,1.37,1.387,1.28),
                                             y,(4.87,4.835,4.706,4.855,4.856))]
    panel_colors = ((w.black,w.satin,w.soft,w.ink),
                    (w.frost,w.satin,w.anod,w.black)) if s<0 else (
                    (w.black,w.black,w.anod,w.black),(w.black,w.satin,w.satin,w.carbon))
    for band,(low,high) in enumerate(((top,waist),(waist,rim))):
        for j in range(4):
            a,b,c,d = low[j],low[j+1],high[j+1],high[j]
            kind = panel_colors[band][j]
            exposed=(not j and (s<0 or not band)) or (s<0 and j==3 and band)
            skin=pressed(w,flank,(a,b,c,d),kind,bow=(.009 if j else -.008),
                         bands=(0,3) if j in (0,1,3) else (0,),pins=(3,0) if j!=2 else (),
                         reverse=s<0,pleat=.012 if j==3 else -.002,folded=True,
                         drawing=(band+2*i if exposed else None),div=(17,21) if exposed else (8,8))
            if not j and s<0:
                # Two exposed corners on the short flank. Thin backing
                # tabs over the joins, then a short hem near the jet base.
                field_patch(flank,skin,.086,.178,.033,.074,.27,w.soft,w.dull)
                if not band:
                    field_patch(flank,skin,.758,.708,.038,.057,-.29,w.steel,w.dull)
                else:
                    field_patch(flank,skin,.22,.79,.041,.067,1.03,w.tin,w.steel)
                for t in ((.188,.804) if not band else (.176,.591)):
                    p=skin(.084,t)
                    ax=(skin(.148,t)-skin(.058,t))
                    up=(skin(.085,t+.04)-skin(.085,t-.04))
                    n=up.cross(ax).normalized()
                    flank.pin(p,n,[(-.009,.012),(.002,.012),(.006,.01)],w.silver,10)
                    flank.pin(p,n,[(.005,.007),(.009,.006)],w.steel,8)
                fold=[]
                for k in range(17):
                    u=.084+.811*k/16
                    p=skin(u,.976)
                    h=.0032+.0026*sin(u*13.8+band*2)
                    fold.append([p-X*x+Z*z for x,z in ((.0,-.006),(h,-.005),(h+.002,.001),
                                          (.005,.009),(.002,.014),(-.004,.016))])
                flank.loft(fold,w.soft if not band else w.tin)
        for j in (0,-1):
            setback(flank,[low[j],high[j]],-s*.094*X,w.black)
    # Break on the outside of the two shield shelves, clear of the VHF feet.
    w.k.tube('Shoulder bottom roll',rim,.0062,w.silver,w.asc)
    flank.finish(w,'Midships shields')


def hood_cap(w, sheet, fabric, s):
    """Raised silver point on the lower leaf, between the breaks of the
    pale hood in LOOK 20. The small fitting on the high side is flush.
    """
    u,t = (.73,.575) if s>0 else (.732,.55)
    p = fabric(u,t)
    dy = (fabric(u+.02,t)-fabric(u-.02,t)).normalized()
    dz = (fabric(u,t+.04)-fabric(u,t-.04)).normalized()
    n = dy.cross(dz).normalized()*s
    w.tab(p+.002*n,dy,dz,n,w.satin,.049,.073)
    if s<0:
        sheet.pin(p,n,[(-.012,.027),(.009,.023),(.016,.012)],w.soft,10)
        return
    # Low seat, narrow shadow at its throat, broad turned cap casting a
    # small pointed shadow. The exact mechanism is unclear in the photo.
    sheet.pin(p,n,[(-.009,.037),(.002,.038),(.003,.035),(.004,.027)],w.soft,16)
    sheet.pin(p,n,[(.002,.024),(.008,.023),(.010,.016),(.016,.016)],w.steel,16)
    sheet.pin(p,n,[(.013,.027),(.014,.031),(.017,.031),(.045,.003)],w.satin,18)
    for a in (.46,2.52,4.71):
        q = p+.031*(dy*cos(a)+dz*sin(a))
        sheet.pin(q,n,[(-.002,.0046),(.005,.0046),(.006,.0038)],w.steel,8)


def shroud_hood(w,s):
    """Independent angular hood over the tank. Large three-panel pale
    field under the offset docking target, much shorter on the S-band side.
    Projection is limited by the two adjacent RCS booms.
    """
    cap = Sheet()
    if s>0:
        lip = [(1.572,-.834,4.704),(1.634,-.402,5.175),
               (1.661,.343,5.219),(1.556,.86,4.747)]
        ridge = [(1.623,-.833,5.722),(1.68,-.273,5.781),
                 (1.696,.279,5.77),(1.664,.865,5.721)]
        inner = [(1.002,y,5.737) for x,y,z in ridge]
        division = (.681,.522,.534,.692)
    else:
        lip = [(-1.408,-.742,5.104),(-1.535,-.368,5.505),
               (-1.543,.394,5.506),(-1.415,.807,5.125)]
        ridge = [(-1.454,-.709,5.563),(-1.604,-.361,5.704),
                 (-1.629,.382,5.714),(-1.435,.819,5.54)]
        inner = [(-1.065,y,5.702) for x,y,z in ridge]
    lip,ridge,inner = [[V(p) for p in row] for row in (lip,ridge,inner)]
    if s>0:
        # Unlike the apex of the tank, the square panel above it has an
        # almost straight horizontal lap.
        valley = [a.lerp(b,t) for a,b,t in zip(lip,ridge,division)]
        for j,p in enumerate(valley):
            p.z = (5.381,5.395,5.384,5.354)[j]
            p.x += (.043,.017,.022,.017)[j]
        courses = [lip,valley,ridge]
    else:
        courses = [lip,ridge]
    for k,(lower,upper) in enumerate(zip(courses,courses[1:])):
        for j in range(3):
            a,b,c,d = lower[j],lower[j+1],upper[j+1],upper[j]
            m = (w.frost,w.satin,w.anod,w.silver,w.anod,w.satin)[j+k*3]
            fabric = pressed(w,cap,(a,b,c,d),m,reverse=s<0,
                             bands=(0,3),pins=(0,3),bow=(.008,-.005,.011)[j],
                             pleat=.006 if j==1 else -.009,folded=True,div=(10,9))
            if j==1 and not k:
                hood_cap(w,cap,fabric,s)
        for j,f in ((0,-1),(-1,1)):
            a,b = lower[j],upper[j]
            ai = V((s*1.241,a.y+.024*f,a.z-.04))
            bi = V((s*1.195,b.y+.024*f,b.z-.064))
            pressed(w,cap,(ai,a,b,bi),w.carbon if s>0 else w.soft,
                    reverse=f*s>0,bands=(1,),pins=(1,),bow=.005,folded=True)
            if k==len(courses)-2:
                cap.face(cap.ring([bi,b,inner[j]]),w.ink)
    # The cover slopes back into the sloping shoulder and hides its skirt.
    for j in range(3):
        a,b,c,d = inner[j],ridge[j],ridge[j+1],inner[j+1]
        pressed(w,cap,(a,b,c,d),w.black if s>0 else w.silver,bow=.005,
                reverse=s<0,bands=(1,),pins=(1,),folded=True)
        aa = lip[j]
        bb = lip[j+1]
        # Black return to the octagon. Keeps light from passing through
        # the housing while preserving daylight below the jet booms.
        setback(cap,[aa,bb],-s*.362*X,w.black)
    cap.finish(w,'Tank thermal hood')


def rim_doubler(batch,p,u,v,mat,cut=.24):
    """Tiny clipped corner reinforcement. p is the outer point.
    u and v are the two vectors running along the fold, full patch length.
    """
    n = u.cross(v).normalized()
    profile = ((0,0),(1,0),(1,cut),(cut,1),(0,1))
    points = [p+u*x+v*y+n*.0018*sin(pi*x) for x,y in profile]
    batch.face(batch.ring(points),mat)
    batch.loft((points,[q-n*.0012 for q in points]),mat,close=True)


def shroud_stiffeners(w,s,cage):
    """Scalloped lap over the landing of the long join. Edge fittings
    stand only a few millimetres off the sheets even at their highest point.
    """
    ridge = Sheet()
    rng = Random(STIFFENER_SEED+s)
    for j in (3,4,5,7,0,2):
        k = (j+1)%FACETS
        a,b = cage[3][j],cage[3][k]
        toward = (b-a).normalized()
        side = X.cross(toward)*.017
        c = cage[2][j]
        d = cage[2][k]
        n = (b-a).cross(a-c).normalized()*s
        # Small folded keepers across selected bends. Leave the large
        # shield fields clear as in the flanks in LOOK 16.
        for t in ((.12,.83) if j in (4,5,0) else (.66,)):
            line = a.lerp(b,t)
            normal = (b-a).cross(line-c.lerp(d,t)).normalized()*s
            inner = (c.lerp(d,t)-line).normalized()
            width = rng.uniform(.009,.017)
            reach = .034 if j in (4,5) else .027
            path = [line+side*1.84+X*s*.005,line+side+X*s*.0055,
                    line+side*.17+X*s*.009,line+normal*.009,
                    line+inner*.019+normal*.004,line+inner*reach+normal*.0034]
            rows = [[point+toward*y*width*scale for y in (-1.,1.)]
                    for point,scale in zip(path,(.60,.94,1.,1.,.93,.64))]
            ridge.loft(rows,w.satin if j%3 else w.silver)
            ridge.pin(path[-2],normal,[(-.012,.006),(.002,.006),(.004,.005)],w.steel,8)
        # Broad triangular gusset on one end of the shroud, narrow nickelled
        # reinforcing strip with folded-off corners on the other.
        if j in (3,4,7):
            q = cage[2][j]
            p = q+n*.003
            u = (a-q).normalized()
            v = (d-q).normalized()
            rim_doubler(ridge,p,.057*u,.045*v,w.soft)
            ridge.pin(p+.014*u+.014*v,n,[(-.012,.009),(.002,.008),(.005,.006)],w.silver,8)
        if s<0 and j in (3,4):
            # Outer aluminium strip just below the edge. Flex it between
            # corner clips to throw a travelling grazing reflection.
            edge = []
            for r in range(12):
                t = r/11
                q = c.lerp(d,t)
                inner = (q-a.lerp(b,t)).normalized()
                stand = .003+.0032*sin(t*pi)*cos(4.72*t+j)
                edge.append([q+inner*u+n*h for u,h in
                    ((.003,-.003),(-.005,.004),(-.014,stand),(-.018,stand-.001),(-.019,-.002))])
            ridge.loft(edge,w.silver)
    ridge.finish(w,'Tank clipped corner bindings')


def stay_boot(w,a,b,v):
    """Nickel neck at the upper anchor, strapped over a fork. The narrow
    dark interval between ears is open right through to the light.
    """
    fork = Sheet()
    n = (Y-v*v.dot(Y)).normalized()
    t = n.cross(v).normalized()
    center = b-v*.058
    for sign in (-1,1):
        edge = [(-.035,-.007),(-.018,-.019),(.024,-.038),(.055,-.057),
                (.073,-.035),(.08,.044),(.028,.035),(-.018,.017)]
        fork.loft([[center+n*p*sign+v*x+t*y for x,y in edge] for p in (.016,.023)],
                  w.soft,close=True,caps=True)
        fork.pin(center+n*sign*.025,n*sign,[(-.007,.015),(.005,.015),(.006,.014)],w.silver,10)
        fork.pin(center+n*sign*.031,n*sign,[(-.004,.011),(.007,.011)],w.steel,6)
    fork.pin(center,n,[(-.032,.009),(.033,.009)],w.steel,10)
    # Two short lengths overlap across the join.
    for j in range(2):
        rows = []
        for i in range(6):
            row=[]
            for k in range(16):
                u = tau*k/16
                r = .023+.00082*sin(3*u+1.3*i+j) if i not in (0,5) else .017
                h = -.139-.043*j+.009*i+.005*cos(u-.8*j)
                row.append(b+v*h+r*(cos(u)*n+sin(u)*t))
            rows.append(row)
        fork.loft(rows,w.foil if j else w.tape,close=True,soft=True)
    for angle in (.54,2.91,4.7):
        pos = a+V((cos(angle)*.057,sin(angle)*.057,.025))
        fork.pin(pos,Z,[(-.009,.010),(.012,.010)],w.silver,6)
    fork.finish(w,'Strapped tie clevis')


def shrouds(w):
    for i,s in enumerate((-1,1)):
        cage = shroud_rings(i,s)
        shroud_panels(w,i,s,cage)
        shield_tie(w,i,s,cage)
        shroud_hood(w,s)
        shroud_stiffeners(w,s,cage)


def insulation_fold(w,apron,binding,rng):
    """The insulation turns up under the cheek here, immediately aft
    of the stay. Two pressure folds ease a strip of foil around the dog-leg.
    Both ends tuck into the existing insulation.
    """
    dark=w.k.mat('Matted inner liner','4A4543',.46,.479,noise=21,bump=.00037)
    # Fold back from the taped edge into the black facing. The light
    # catches first on the two projecting ridges, then on their valleys.
    fold=[V(p) for p in ((-1.594,.235,4.25),(-1.769,.429,4.378),
                         (-1.721,.561,4.358),(-1.726,.694,4.394),
                         (-1.65,.807,4.368),(-1.528,.872,4.326))]
    foot=[V(p) for p in ((-1.545,.224,4.185),(-1.561,.453,4.195),
                         (-1.563,.577,4.190),(-1.559,.691,4.203),
                         (-1.552,.812,4.192),(-1.521,.871,4.211))]
    heights=(.02,.062,.051,.069,.044,.019)
    sill=[p+V((h*1.11,-.006,-h)) for p,h in zip(fold,heights)]
    for j in range(len(fold)-1):
        a,b=fold[j:j+2]
        c,d=foot[j:j+2]
        e,f=sill[j:j+2]
        stretched(apron,(c,d,f,e),dark if j in (0,2) else w.ink,rng,(10,9),.013,True)
        strip=stretched(apron,(e,f,b,a),binding if j in (0,2,3) else w.dull,rng,(13,6),.006,True)
        # Close the top at the backing plate, well behind the corner.
        lip=[p+V((.024,.006,.024)) for p in (a,b)]
        apron.loft([(a,b),lip,[x+X*.127-Z*.065 for x in lip],[c,d]],w.ink,flip=True)
        turn=[]
        for i,pt in enumerate(strip[-1]):
            u=i/13
            stand=.0021+.0014*sin(pi*u)*sin(22*u+j)
            turn.append([pt-X*x+Z*z for z,x in ((-.018,-.017),(-.016,-.003+stand),
                             (-.01,stand+.0015),(.002,.0041),(.004,-.003))])
        apron.loft(turn,w.deep if j in (1,2,3) else w.soft,flip=True)
        if j in (0,2,3):
            k=10 if j!=3 else 5
            p=strip[-1][k]
            w.tab(p,Y,Z,-X,w.silver if j==2 else w.dull,.026,.046,double=(j==3))
            apron.pin(p,-X,[(-.013,.009),(.005,.009),(.008,.006)],w.soft,8)
        if not j:
            apron.loft(([c,e,a,lip[0]],[c+X*.013,e+X*.054,a+X*.088,lip[0]+X*.105]),w.carbon)


def tank_return(w):
    """Insulation behind the high cheek. Here the low local sun grazes
    the turned lip in the checking yaw. Terminate on the aft shield,
    inboard of the quad and its guard. No separate animation.
    """
    rng = Random(RETURN_SEED)
    dark = w.k.mat('Inner foil facing','373639',.36,.433,noise=24,bump=.00091)
    # Anodized binding and a strip of dull nickel between black leaves.
    binding = w.foil.copy()
    binding.name = 'SHELL_F.Nickel return'
    binding.diffuse_color = shared._rgba('BFB9AB')
    binding.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=binding.diffuse_color
    for node in binding.node_tree.nodes:
        if node.type=='BUMP':
            node.inputs['Distance'].default_value *= .58
    apron = Sheet()
    high = [V(p) for p in ((-1.545,.386,4.375),(-1.57,.574,4.422),
                           (-1.529,.878,4.333),(-1.227,1.043,4.267))]
    mid = [V(p) for p in ((-1.551,.19,4.194),(-1.572,.568,4.202),
                          (-1.547,.879,4.199),(-1.226,1.045,4.105))]
    low = [V(p) for p in ((-1.346,.157,4.053),(-1.322,.51,3.914),
                          (-1.279,.899,3.811),(-1.199,1.049,3.798))]
    for j in range(3):
        a,b,c,d = low[j],low[j+1],mid[j+1],mid[j]
        grid=stretched(apron,(a,b,c,d),dark,rng,(13,10),.017,True)
        if j==1:
            # This binding closes two sheets at a slight skew.
            rolled_trim(apron,[r[0] for r in grid],Y,-X,w.steel)
            w.tab(grid[-2][0],Z,Y,-X,w.dull,.029,.051)
            apron.pin(grid[-2][0],-X,[(-.006,.009),(.005,.009),(.009,.005)],w.soft,9)
        # One open cut at the upper junction. The creases have different
        # lengths either side of the seam over the insulation.
        a,b,c,d = mid[j],mid[j+1],high[j+1],high[j]
        grid = stretched(apron,(a,b,c,d),binding if j<2 else dark,rng,(15,11),.012,True)
        rolled_trim(apron,[a,b],Z,-X,w.soft)
        rolled_trim(apron,[d,c],Z,-X,w.steel)
        if j==1:
            rolled_trim(apron,[b,c],Y,-X,w.soft)
        setback(apron,[c,d],X*.35,w.black)
        setback(apron,[low[j],low[j+1]],X*.11,w.black)
        if j<2:
            w.tab(a.lerp(b,.56),Y,Z,-X,w.tape,.038,.042)
        if j==1:
            for r in (2,6):
                pt = grid[r][-1]
                w.tab(pt,Z,Y,-X,w.soft,.024,.045)
                button(apron,w,pt,-X,.91,enamel=True)
    # Folded end, secured to the inner side sheeting.
    setback(apron,[high[0],mid[0],low[0]],X*.32,dark)
    insulation_fold(w,apron,binding,rng)
    apron.finish(w,'Lower insulation lap')


def build():
    w = Workshop()
    foil_settings(w)
    pressure_core(w)
    corner_rails(w)
    side_covers(w)
    aft_bay(w)
    for i,s,top in lower_skirts(w):
        side_walls(w,i,s,top)
    shrouds(w)
    tank_return(w)
    w.tabs.finish(w,'Foil laps')
