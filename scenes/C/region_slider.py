"""C / SLIDER — fixed radome and raised metal shield, Flight 376.

x in metres aft from the nose and t in radians from the crown, as in base.skin.
Cross-sections and local surface offsets are in mm. The body remains welded.
Every part goes under the unmodified jet root. The only keys are the slight
spring of the pressure lip. No live Python or extra lights.
For the close-up adjust IMPACTS and the sections here, or see the packed
surface map in region_slider_enamel.py for rubbed paint and deposits.
The chips, ports and screw heads sit on the actual monocoque triangles.
"""
from math import sin, cos, tau, pi, exp, ceil, asin
import random
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import base
import shared
import region_slider_enamel as enamel


PREFIX = 'SLIDER_'
MM = 0.001
SEED_PITS = 376014
SEED_HEADS = 376018
SEED_RIVETS = 376021
SEED_WIPER = 376047
SEED_EROSION = 3761973
SEED_LAP = 376020
N_WIPER_SPOTS = 14
N_TAP_POCKETS = 2
N_RAIL_HEADS = 10
N_ACCESS_HEADS = 4
# Last tightened by hand. Index along the starboard return, slot angle (rad).
OPENED = {6: 1.52, 7: -.315, 8: .74}
NICKED = 7
N_TAP_SAMPLES = 64
N_PIT_SAMPLES = 22
N_HEAD_SAMPLES = 32
BOW_SAMPLES = 64
N_SHIELD_SAMPLES = 1312
N_DROOP_SAMPLES = 320
N_RADOME_SAMPLES = 256
N_RAIL_SAMPLES = 175
N_SERVICE_SAMPLES = 120
RAIL_LIMITS = (base.TRACK_BOW+.41,base.TRACK_BACK[1][0]-.080)
SERVICE_POS = (5.996,.970)
PROBE_JOINS = ((-.07,17.1,11),(-.57,14.0,9),(-.65,13.2,7))

SIDES = (1, -1)
# Offsets aft, round the circumference and DIAMETER of missing lacquer in mm.
# Close pairs are tiny satellite spalls of one strike. Starboard then port.
IMPACTS = (
    ((0, 0, 1.68), (-6.1, 1.23, 1.31), (-6.8, -16.9, 1.19),
     (3.7, 10.5, .65), (13.7, -1.55, 1.70), (18.6, -6.35, 1.48),
     (18.1, 3.8, .45), (-36.8, -12.6, 1.29), (-41.2, -6.4, .94),
     (42.1, 34.5, 1.38)),
    ((0, 0, 1.65), (3.8, -1.02, 1.1), (-4.2, 5.8, .71),
     (9.2, 20.2, 1.55), (13.73, 23.8, .89), (12.8, -13.4, 1.19),
     (-20.2, -30.1, .81)),
    ((0, 0, .89), (6, -1, .72), (8, .6, .78),
     (-5, -15, .92), (-8.2, -18, 1.24), (12.1, 18, .56))
)
# (side, x, |t|, extent in metres, width loss). Pressure at three stops.
PINCH = ((1, 6.415, .36, .061, .34), (1, 6.09, 1.15, .083, .26),
         (-1, 5.913, 1.148, .050, .22))
RUBS = ((1, 5.832, .085), (1, 5.641, .108), (-1, 4.45, .230), (1, 3.82, .110))
SQUEEZE = ((1, .468, .024), (1, .212, .011))
# Side, tap index, trail length and spread, leeward edge of the port and drift.
TRACES = ((1, 0, .134, .0053, .0241, .068),
          (-1, 0, .141, .0087, .0208, .079),
          (1, 0, .083, .0039, -.0243, .023))
POLISH = ((4.908, .499, .134), (6.359, .38, .119))
# (crown angle, half-width in radians, fraction of the paint worn through).
# Discontinuous reveals along the leading edge of the transverse split.
LAP_WEAR = ((-.771,.042,.49),(-.46,.091,.53),(-.074,.027,.86),
            (.167,.018,.60),(.263,.025,.49),(.346,.006,.72),
            (.388,.028,1.),(.449,.008,.51),(.571,.032,.69),
            (.647,.008,.58),(.945,.04,.67))


class Batch:
    """A single mesh per family. Rows swept along a curve, or rings turned inwards."""
    def __init__(self, kit, title):
        self.kit, self.name = kit, PREFIX + title
        self.v, self.f, self.m, self.slots = [], [], [], {}

    def row(self, points):
        start = len(self.v)
        self.v.extend(points)
        return list(range(start, len(self.v)))

    def face(self, loop, mat):
        if mat not in self.slots:
            self.slots[mat] = len(self.slots)
        self.f.append(loop)
        self.m.append(self.slots[mat])

    def bridge(self, a, b, mat):
        for j, key in enumerate(mat):
            self.face((a[j], b[j], b[j+1], a[j+1]), key)

    def sweep(self, rows, profile, closed=False):
        # Each row is a list of points across the path, outside towards +width.
        prev = first = self.row(rows[0])
        for row in rows[1:]:
            new = self.row(row)
            self.bridge(prev, new, profile)
            prev = new
        if closed:
            self.bridge(prev, first, profile)

    def turn(self, centre, u, v, rings, n, floor, warp=None, finish_at=None):
        # Facing u cross v. Section (radius, height, finish towards next radius).
        up = u.cross(v).normalized()
        circle = [(u*cos(tau*j/n) + v*sin(tau*j/n))*MM for j in range(n)]
        prev = None
        for i, (r, h, mat) in enumerate(rings):
            pts = []
            for j, d in enumerate(circle):
                a, b = (r, h) if warp is None else warp(i, j, r, h)
                pts.append(centre + d*a + up*(b*MM))
            row = self.row(pts)
            if prev is not None:
                for j in range(n):
                    surface = finish_at(i-1,j,last) if finish_at else last
                    self.face((prev[j-1], prev[j], row[j], row[j-1]), surface)
            prev, last = row, mat
        if floor:
            self.face(row, floor)

    def finish(self):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        for key in self.slots:
            me.materials.append(self.kit.m[key])
        me.polygons.foreach_set('material_index', self.m)
        me.polygons.foreach_set('use_smooth', [True]*len(self.f))
        me.update()
        ob = bpy.data.objects.new(self.name, me)
        self.kit.col.objects.link(ob)
        ob.parent = base.jet()
        return ob


class Fixture:
    def __init__(self):
        self.marks, self.panels, self.impact_sites = [], [], []
        self.rivet_rng = random.Random(SEED_RIVETS)
        self.col = bpy.data.collections.new('SLIDER')
        bpy.context.scene.collection.children.link(self.col)
        self.m = {'paint': base.paint('SLIDER')}
        self.bvh = BVHTree.FromObject(base.part('Monocoque'),
                                      bpy.context.evaluated_depsgraph_get())

    def seat(self, p):
        # Use actual triangles for paint chips. The smooth loft can lie 0.23 mm above them.
        q, normal, index, d = self.bvh.find_nearest(p)
        return q

    def finish(self, name, key, rgb=None, rough=None, metal=None, coat=None):
        m = shared.finish(key, PREFIX + name)
        p = m.node_tree.nodes['Principled BSDF']
        if rgb:
            p.inputs['Base Color'].default_value = m.diffuse_color = shared._linear(rgb)
        if rough is not None:
            r = p.inputs['Roughness']
            if r.is_linked:
                node = r.links[0].from_node
                node.inputs['To Min'].default_value = rough - .048
                node.inputs['To Max'].default_value = rough + .048
            else:
                r.default_value = rough
        if metal is not None:
            p.inputs['Metallic'].default_value = metal
        if coat is not None:
            p.inputs['Coat Weight'].default_value = coat
        self.m[name] = m
        return m


def finishes(kit):
    lip = kit.finish('lip', 'white', shared.ENAMEL, .335, .047, .33)
    lip.node_tree.nodes['Principled BSDF'].inputs['Coat Roughness'].default_value=.205
    kit.finish('wiper', 'rubber', '#35373A', .49)
    kit.finish('mastic', 'rubber', '#555554', .41)
    kit.finish('shoe', 'steel', '#82847F', .37, .66)
    kit.finish('polished', 'alloy', '#B6B7B2', .328)
    kit.finish('nickel', 'alloy', '#A7AAA9', .358, .73)
    kit.finish('abraded', 'alloy', '#A5A69E', .446, .64, .0)
    kit.finish('rolled', 'alloy', '#B5B6AF', .45, .71, .0)
    kit.finish('root', 'well', '#24252A', .56, .015)
    kit.finish('aperture', 'well', '#111316', .70, .0)
    kit.finish('sealant', 'rubber', '#85817B', .59)
    kit.finish('putty', 'seam', '#AEAFA7', .37, .16)
    kit.finish('scuffed', 'white', '#D1CFC6', .405, .11, .12)
    kit.finish('primer', 'seam', '#534C43', .64, .05)
    kit.finish('undercoat','seam','#A39D62',.58,.09)
    kit.finish('fleck','seam','#878278',.55,.22)
    kit.finish('strike','alloy','#BCB7A7',.395,.36)
    kit.finish('lacquer','white','#E5E4DB',.334,.061,.29)
    kit.m['lacquer'].node_tree.nodes['Principled BSDF'].inputs['Coat Roughness'].default_value=.143
    # Rubbed level with the surrounding film and touched up with a brush.
    # The slight loss of gloss is strongest on the filled heads.
    filled = kit.finish('filled','white','#E6E6DE',.376,.038,.19)
    filled.node_tree.nodes['Principled BSDF'].inputs['Coat Roughness'].default_value=.26
    kit.finish('fracture', 'white', '#EEEDE8', .34, .065, .14)
    kit.finish('shear', 'alloy', '#CECEC9', .316, .67, .11)
    kit.finish('tear', 'alloy', '#C5C4BB', .266, .79, .07)
    kit.finish('chalk', 'seam', '#958F82', .53, .08)
    kit.finish('scald', 'seam', '#947E6F', .51, .38)
    kit.finish('bed', 'seam', '#7E7D7A', .4, .21)
    rail = kit.finish('burnished', 'white', '#CFD1CC', .29, .32, .37)
    rail.node_tree.nodes['Principled BSDF'].inputs['Coat Roughness'].default_value=.184
    kit.finish('edge', 'white', '#DCDCD2', .35, .07, .29)
    kit.m['edge'].node_tree.nodes['Principled BSDF'].inputs['Coat Roughness'].default_value=.215
    # A film of opaque sealant broken by bright, rubbed stretches of metal.
    for name, c1, c2, size in [('mastic','#232528','#777067',68),
                               ('shoe','#585954','#B3B1AA',117),
                               ('edge','#BCB9AC','#ECECE5',90),
                               ('burnished','#81807A','#E5E4DB',56)]:
        m = kit.m[name]
        tree = m.node_tree
        p = tree.nodes['Principled BSDF']
        noise = next(n for n in tree.nodes if n.type=='TEX_NOISE')
        noise.inputs['Scale'].default_value=size
        noise.inputs['Detail'].default_value=2.5
        mottle=tree.nodes.new('ShaderNodeValToRGB')
        mottle.location=(-449,725)
        a,b=mottle.color_ramp.elements
        a.position,b.position=.306,.694
        a.color,b.color=shared._linear(c1),shared._linear(c2)
        tree.links.new(noise.outputs[0],mottle.inputs[0])
        tree.links.new(mottle.outputs[0],p.inputs['Base Color'])
    kit.finish('lead', 'seam', '#757471', .52, .38)
    kit.finish('cap', 'white', '#CACBC6', .35, .24, .17)


def tangent(x, t):
    dx = (base.skin(x+.002,t)-base.skin(x-.002,t))/.004
    dt = (base.skin(x,t+.002)-base.skin(x,t-.002))/.004
    return dx, dt, dx.cross(dt).normalized()


def bed(kit, x, t):
    dx, dt, up = tangent(x,t)
    u = dx.normalized()
    return kit.seat(base.skin(x,t)), u, up.cross(u), up


def segment(a, b, length):
    """Even intervals including the start, excluding the end."""
    n = max(1, ceil((a-b).length/length))
    return [a.lerp(b, j/n) for j in range(n)]


def rail_angle(x):
    # Continue the front of the track tangent into the straight slides.
    if x>base.NOSE_JOINT:
        a,b = base.TRACK_BACK[:2]
        return a[1]+(b[1]-a[1])*(x-a[0])/(b[0]-a[0])
    start = base.TRACK_BOW+.38
    u = (x-start)/(base.NOSE_JOINT-start)
    return 1.063 + (base.TRACK_BACK[0][1]-1.063)*u


def return_angle(t):
    a,b = base.TRACK_BACK[3:5]
    return b[0]+(t-b[1])*(a[0]-b[0])/(a[1]-b[1])


def slider_path():
    """One loop. Tangent bow, parallel runners, radiused folds and the crown chevron."""
    path = []
    for i in range(BOW_SAMPLES):
        u = i/BOW_SAMPLES
        path.append(Vector((base.TRACK_BOW+.38*u*u, 1.063*sin(.5*pi*u))))
    start = Vector((base.TRACK_BOW+.38,1.063))
    nodes = list(map(Vector, base.TRACK_BACK))
    path.extend(segment(start, nodes[0], .023))
    start = nodes[0]
    # Trim length along each incoming/outgoing flank, in local x,t.
    for i, trim in enumerate((.035, .060, .109, .012, .009), 1):
        centre = nodes[i]
        after = nodes[i+1] if i<5 else Vector((nodes[-2].x, -nodes[-2].y))
        a = centre + (nodes[i-1]-centre).normalized()*trim
        b = centre + (after-centre).normalized()*trim
        path.extend(segment(start, a, .0032))
        n = 24 if trim>.03 else 12
        for j in range(n if i<5 else n//2+1):
            k = j/n
            path.append(a.lerp(centre,k).lerp(centre.lerp(b,k),k))
        start = b
    half = [(p.x,p.y) for p in path]
    return half+[(x,-t) for x,t in half[-2:0:-1]]


def strip(kit, name, path, section, closed=False, vary=None, form=None):
    """Sweep shaped beads across the tangent plane, feather the edges into skin."""
    rows = []
    for i,(x,t) in enumerate(path):
        p = base.skin(x,t)
        a = path[i-1] if i or closed else path[0]
        b = path[(i+1)%len(path)] if i+1<len(path) or closed else path[i]
        dx,dt,n = tangent(x,t)
        across = n.cross(dx*(b[0]-a[0])+dt*(b[1]-a[1])).normalized()
        w,h = (1.,1.) if vary is None else vary(x,t)
        profile = section if form is None else form(x,t,section)
        rows.append([p+across*(r*w*MM)+n*(z*h*MM) for r,z,m in profile])
    batch = Batch(kit,name)
    batch.sweep(rows,[m for r,z,m in section[:-1]],closed)
    return batch.finish()


def compression(x,t):
    pinch = sum(depth*exp(-((x-a)**2+(abs(t)-b)**2)/length**2)
                for s,a,b,length,depth in PINCH if s*t>0)
    w = 1 + .031*sin(34*x+15*t)+.018*cos(103*t-5*x)+.021*sin(14*t-12*x)
    # Broken fronts round the fasteners, never a scalloped silhouette.
    local = min(1,max(0,(x-5.3)*1.8))
    w += local*(.032*sin(164*t+53*x)+.024*cos(299*t-76*x))
    # The packing spreads a little as it turns across the crown. Keep
    # the long legs to their running clearance against the bearing strips.
    w *= 1.+(.29-.12*local)*exp(-(t/(.54-.34*local))**2)
    return (w*(1-pinch), 1-.95*pinch+.052*cos(39*t+67*x))


def fitted_return(x,t,section):
    """One rigid flange opposite a sprung one. Clearance changes between fixings.

    The shoe follows the slide. On the return the wiper necks independently of
    the lip. Use distance along the bend to avoid widening both flanges at once.
    """
    stop = max(0.,min(1.,(x-6.10)/.18))
    # A shallow wave in the formed edge and a short loose length on the bend.
    drift = .23*sin(13*t+7*x) + .14*cos(43*t-26*x) + .075*sin(156*t+69*x)
    fold = exp(-((t-.578)/.073)**2) + .53*exp(-((t-.77)/.089)**2)
    travel = .9 + stop*(-.24+.25*fold) + (.42+.58*stop)*drift
    travel = max(.43,min(1.09,travel))
    out = []
    for r,z,m in section:
        # Form the edge over the packing. At either end the sheet is flush.
        f = min(1.,max(0.,(6.-abs(r))/2.9))
        dr = (r+.57)*(travel-1.)*f
        if r>1.2:
            dr *= .46
        wave = .079*sin(51*x-121*t)+.051*cos(242*x+63*t)
        if -2.0 < r < 1.2:
            z += .13*(1.-travel) + .3*wave
        elif r < -2.7:
            z += wave*f
        out.append((r+dr,z,m))
    return out


def track(kit):
    # Offset, height (mm), finish from here to next corner. The inner lip is painted.
    section = [
        (-7.5,-.46,'lip'), (-6.2,.13,'lip'), (-4.4,.61,'edge'),
        (-3.4,.67,'burnished'), (-3.14,.58,'shoe'), (-2.88,.23,'root'),
        (-2.78,.085,'root'), (-1.93,.09,'wiper'), (-1.66,.42,'wiper'),
        (-1.2,.54,'mastic'), (.66,.50,'mastic'), (1.08,.36,'root'),
        (1.20,.085,'root'), (1.77,.09,'shoe'), (1.98,.58,'polished'),
        (2.35,.65,'burnished'), (3.26,.62,'bed'), (3.54,.32,'bed'),
        (3.81,.45,'edge'), (4.78,.49,'lip'), (5.59,.19,'lip'), (6.89,-.41,None)]
    strip(kit,'Peripheral seal',slider_path(),section,True,compression,fitted_return)


def edge_strips(kit):
    """Narrow, nearly flush travel surfaces on the long legs only."""
    for s in SIDES:
        lo,hi = RAIL_LIMITS
        path = [(x,s*rail_angle(x)) for x in
                (lo+i*(hi-lo)/N_RAIL_SAMPLES for i in range(N_RAIL_SAMPLES+1))]
        profile = [(3.67,-.08,'putty'),(3.98,.41,'nickel'),(4.36,.58,'shoe'),
                   (5.58,.52,'edge'),(6.49,.27,'lip'),(7.16,-.37,None)]
        if s<0:
            mats=[a[2] for a in profile[:-1]][::-1]+[None]
            profile=[(-a[0],a[1],m) for a,m in zip(profile[::-1],mats)]
        strip(kit,'Slide.'+('S' if s>0 else 'P'),path,profile)


def transverse_split(kit):
    """One lapped joint. The forward edge is rubbed through in short runs."""
    tmax = rail_angle(base.TRANSVERSE)
    batch = Batch(kit,'Transverse lap')
    prev = None
    deflections = []
    x = base.TRANSVERSE
    for i in range(N_SHIELD_SAMPLES+1):
        t = tmax*(2*i/N_SHIELD_SAMPLES-1)
        p = base.skin(x,t)
        _,dt,n = tangent(x,t)
        across = n.cross(dt).normalized()
        wear = sum(q*exp(-((t-a)/b)**2) for a,b,q in LAP_WEAR)
        grain = .44*sin(t*441.2)+.32*cos(t*845.-.4)+.24*sin(t*1541.+1.7)
        wear = min(1.,wear*(1.+.64*grain+.29*sin(118*t)))
        w = 1+.059*cos(22*t)+.026*sin(164*t)+.013*grain
        h = .93+.076*sin(18*t)+.031*cos(98*t)
        edge = 1.05+1.64*wear
        z = .59-.095*wear+.025*grain
        seal = .18+.31*wear
        finish = 'abraded' if wear>.65 else 'burnished'
        rim = 'sealant' if wear>.53 else 'mastic'
        # The inner sheet returns over a deeper bedding at the crown.
        # Only move the aft fold, leaving the worn edge on its datum.
        bedding = (.24+.44*exp(-(t/.37)**2)+.346*sin(19*t-1.46)+
                   .22*cos(47*t+.90)+.117*cos(126*t)+.042*grain)
        profile = [
            (-6.12-bedding,-.36,'lip'),(-4.46-bedding,.11,'lip'),(-3.2-bedding,.38,'edge'),
            (-2.29-bedding,.47,'burnished'),(-1.97-bedding,.26,'shoe'),(-1.82-bedding,.086,'root'),
            (-1.56-bedding,.09,'wiper'),(-1.29-bedding*.86,seal,rim),(-.73-bedding*.43,seal*.87,'mastic'),
            (-.51,.15,'root'),(-.03,.082,'shoe'),(.21,.36,'abraded'),
            (.40,z-.052,'rolled'),(.61,z,finish),
            (edge,z-.052,'bed'),(edge+.31,.34,'edge'),(edge+.84,.48,'edge'),
            (edge+1.48,.39,'lip'),(edge+2.74,.16,'lip'),(edge+4.26,-.41,None)]
        row = batch.row([p+MM*(across*(r*w)+n*(y*h)) for r,y,m in profile])
        if -.34 < t < .19:
            # The sprung seal rolls slightly into the gap under load. The
            # fixed sides and the painted panels don't move. Distances in mm.
            for col,normal,roll in ((6,0.,.064),(7,.044,.126),(8,.048,.182),
                                    (9,.017,.203),(10,0.,.342),(11,.041,.319),
                                    (12,.068,.301),(13,.082,.259),(14,.022,.082),
                                    (15,0.,.044)):
                travel = -(n*normal + across*roll)*MM
                deflections.append((row[col],t,travel))
        if prev is not None:
            batch.bridge(prev,row,[m for r,y,m in profile[:-1]])
        prev = row
    ob=batch.finish()
    pressure_lip(ob,deflections)


def pressure_lip(ob,deflections):
    """A grazing catch moves as the free lip yields a fraction of a millimetre.

    A soft load and release across the crown. Actual moving reflection comes
    from the daylight, without keying the gloss or the colour of the metal.
    """
    ob.shape_key_add(name=PREFIX+'Fitted',from_mix=False)
    keys=ob.data.shape_keys
    keys.name=PREFIX+'Pressure lip'
    centre=base.CUES['curl']
    for name,station,lag in (('Inner',-.035,0),('Outer',-.122,3)):
        key=ob.shape_key_add(name=PREFIX+name+' lip',from_mix=False)
        for idx,t,travel in deflections:
            amount=exp(-((t-station)/.058)**2)
            key.data[idx].co+=travel*amount
        for frame,value in ((-41,0.),(-30,.15),(-22,.34),(-17,.23),
                            (-12,.58),(-6,.79),(-3,.91),(3,.19),
                            (6,.31),(11,.052),(14,.085),(21,0.)):
            key.value=value
            key.keyframe_insert(data_path='value',frame=centre+lag+frame)
    action=base.flight_keys(keys)
    action.name=PREFIX+'Lip settling after the crossing'


def nose_joint(kit):
    t0 = base.TRACK_BACK[0][1]
    path = [(base.NOSE_JOINT,t0+(tau-2*t0)*i/N_DROOP_SAMPLES)
            for i in range(N_DROOP_SAMPLES+1)]
    strip(kit,'Droop joint',path,[
        (-7,-.4,'edge'),(-5,.66,'edge'),(-3.7,.61,'shoe'),(-3.15,.21,'root'),
        (-2.58,.13,'root'),(1.49,.12,'wiper'),(2.9,.35,'shoe'),
        (3.3,.74,'nickel'),(4.38,.73,'edge'),(6,.18,'lip'),(6.8,-.4,None)])


def radome_ring(kit):
    # Lighter radome ring disappears under the bow, no second stripe across it.
    path = [(base.TRACK_BOW,.101+(tau-.202)*i/N_RADOME_SAMPLES)
            for i in range(N_RADOME_SAMPLES+1)]
    strip(kit,'Radome line',path,[
        (-2.21,-.24,'lip'),(-1.44,.17,'edge'),(-.82,.21,'putty'),
        (.82,.20,'edge'),(1.39,.15,'lip'),(2.25,-.19,None)])


def probe_foot(kit):
    # Keep the four original tapered tubes and their incidence vanes.
    b = Batch(kit,'Pitot gland')
    p = Vector((0,0,base.PROBE_Z))
    u,v = Vector((0,1,0)),Vector((0,0,-1))
    # The skirt curls back inside the radome all round, even at the shallow keel.
    b.turn(p,u,v,[(23,-99,'paint'),(26,-87,'paint'),(27.3,-65,'edge'),
                  (27.1,-50,'edge'),(26,-29,'edge'),
                  (25,-26,'sealant'),(24.8,-24,'root'),(24.8,-21,'shoe'),
                  (25,-20,'shoe'),(25,-8,'nickel'),(24.7,-6,'shoe'),
                  (23.7,-5,'root'),(22,-5,None)],48,None)
    # Dull bands at the transitions in gauge between probe sections.
    for x,r,length in PROBE_JOINS:
        b.turn(p+Vector((x,0,0)),u,v,[(r-2.9,-length,'shoe'),(r+.22,-length*.61,'shoe'),
                   (r+.41,-length*.46,'polished'),(r+.5,-length*.16,'polished'),
                   (r+.48,.2,'scald'),(r,-.02+length*.18,'shoe'),(r-3.1,length*.36,None)],40,None)
    b.finish()


def taps(kit):
    b = Batch(kit,'Static ports')
    for s in SIDES:
        for i,(x,t) in enumerate(base.TAPS):
            p,u,v,n = bed(kit,x,s*t)
            rings = [
                (22.6,-.72,'paint'),(21.5,-.02,'edge'),(20.4,.20,'putty'),
                (19.7,.26,'shoe'),(19.1,.36,'root'),(18.7,.42,'root'),
                (18.2,.54,'nickel'),(17.6,.75,'shoe'),(16.8,.86,'shoe'),
                (15.75,.86,'wiper'),(15.3,.66,'root'),(14.45,.62,'root'),
                (14.1,.87,'shoe'),(13.74,1.19,'shoe'),(13.36,1.24,'wiper'),
                (12.98,1.18,'root'),(12.42,.70,'root'),(12.15,.24,'aperture'),
                (10.4,.18,'aperture')]
            if i==1:
                rings = [(r*.83,h,'nickel' if m=='wiper' else m) for r,h,m in rings[:-6]]
                rings += [(8.9,1.21,'shoe'),(4.28,.98,'root'),(4.0,.18,'aperture')]
            b.turn(p,u,v,rings,N_TAP_SAMPLES,'aperture')
            if i==0:
                # Paired spanner pin sockets in the turned nickel land.
                for k in range(N_TAP_POCKETS):
                    theta = (1.19 if s>0 else .42) + k*tau/N_TAP_POCKETS
                    q = p+.01676*(u*cos(theta)+v*sin(theta))
                    b.turn(q,u,v,[(1.12,.74,'shoe'),(.97,.932,'nickel'),
                                  (.72,.98,'root'),(.61,.879,'aperture')],16,'root')
                # A faint secondary annulus deep in the bore.
                b.turn(p,u,v,[(9.27,.13,'root'),(8.74,.24,'wiper'),
                             (8.21,.27,'root'),(7.89,.12,None)],N_TAP_SAMPLES,None)
    b.finish()


def port_plates(kit):
    """20 mm of rolled, mostly enamelled land around each upper bore.

    Follow the skin under the outer flange. The inner edge beds under the
    original turned fitting. The four slotted fasteners stand just proud.
    """
    b = Batch(kit,'Port seats')
    x,angle = base.TAPS[0]
    for side in SIDES:
        t = side*angle
        p,u,v,n = bed(kit,x,t)
        dx,dt,normal = tangent(x,t)
        rings = [(36.2,-.093,'paint'),(34.9,.106,'lacquer'),
                 (34.17,.179,'putty'),(33.74,.118,'lead'),(33.46,.061,'shoe'),
                 (32.81,.085,'shoe'),(32.41,.255,'rolled'),(32.20,.357,'edge'),
                 (31.67,.424,'scuffed'),(30.8,.433,'scuffed'),(28.47,.438,'scuffed'),
                 (25.75,.438,'scuffed'),(23.41,.438,'scuffed'),(22.44,.453,'burnished'),
                 (21.79,.498,'rolled'),(21.38,.489,'nickel'),(21.07,.277,'mastic'),
                 (20.82,.156,'root'),(19.1,.057,'root'),(18.65,-.21,None)]
        nsteps = 88
        def form(row,j,r,h):
            a = j*tau/nsteps
            q = p+MM*r*(u*cos(a)+v*sin(a))
            sag = (kit.seat(q)-q).dot(n)/MM
            # A little squeeze where the screw pulled this plate tight.
            h+=.044*cos(4*a+side*1.22)+.011*sin(13*a)
            if 2<=row<=6:
                # The recess is puttied flush in short stretches. The
                # bedding has shrunk along the trailing edge of the seat.
                fill=max(0.,sin(3*a-.28*side)+.24*cos(7*a))
                h+=.127*fill
                r+=.18*sin(5*a)+.061*cos(17*a)
            return r, h+sag
        def chafe(row,j,mat):
            a = j*tau/nsteps
            if 2<=row<=6:
                bridge=sin(3*a-.28*side)+.24*cos(7*a)+.15*cos(16*a)
                if bridge>.77:
                    return 'putty' if row==4 else 'filled'
                if bridge>.03:
                    return 'bed' if row==4 else ('putty' if row==3 else 'scuffed')
                if row==5:
                    return 'putty'
            if row in (6,7,8) and j in (26,27,29,30,31,32,55):
                return 'lead' if j%3 else 'nickel'
            if row in (12,13) and j in (24,25,26,31,32,34,35,53,54,55):
                return 'abraded'
            return mat
        b.turn(p,u,v,rings,nsteps,None,form,chafe)
        for j in range(4):
            th = .448*side+j*tau/4
            a=x+.02693*cos(th)/dx.length
            c=t+.02693*sin(th)/dt.length
            loc,U,V,N = bed(kit,a,c)
            rivet(b,loc+.000414*N,U,V,3.15 if j==0 else 2.98,
                  touched=(j==2 and side<0),access=True)
    b.finish()


def split_head(b,p,u,v,r,z,tilt,head,touched,access):
    """Two milled halves. Each chord is one wall of the screwdriver slot."""
    up = u.cross(v)
    w = (.48+.063*sin(325*p.x+82*p.y)) if access else .41
    steps = N_HEAD_SAMPLES//2
    for side in SIDES:
        prev = None
        # Arc, height, half slot width, arc finish, chord finish. The base is
        # sunk just into the dark bed. The two slot mouths have unequal wear.
        profile = [(.88,.040,w-.11,'shoe','root'),
                   (.88,z-.155,w-.04,'nickel' if touched else 'cap','root'),
                   (.83,z-.030,w,'polished' if touched else 'edge','lead'),
                   (.77,z,w+(.14 if touched and side>0 else .06),None,None)]
        for radius,h,width,edge,wall in profile:
            radius *= r
            a = asin(width/radius)
            arc = []
            for j in range(steps+1):
                q = a+(pi-2*a)*j/steps
                x,y = side*radius*cos(q),side*radius*sin(q)
                arc.append(p+MM*(u*x+v*y+up*(h+tilt*x)))
            row = b.row(arc)
            if prev is not None:
                for j in range(steps):
                    b.face((prev[j],prev[j+1],row[j+1],row[j]),lip)
                b.face((prev[-1],prev[0],row[0],row[-1]),slot)
            prev,lip,slot = row,edge,wall
        b.face(prev,head)


def rivet(b,p,u,v,r,touched=False,access=False,station=None):
    """Painted countersink with a narrow annulus of exposed seat."""
    rng = b.kit.rivet_rng
    chroma = 'cap' if rng.random()<.38 or touched else 'edge'
    lip = 'lead' if touched else rng.choice(('putty','scuffed','cap','putty'))
    head = 'scuffed' if touched else chroma
    if touched and access:
        head = 'burnished'
    tilt = rng.uniform(-.015,.015)
    theta = rng.uniform(-pi,pi)
    if touched and not access:
        theta = OPENED[station]
        if station == NICKED:
            head = 'cap'
    u,v = u*cos(theta)+v*sin(theta), v*cos(theta)-u*sin(theta)
    z = .368 + rng.uniform(-.029,.026)
    cut = touched or access
    n = N_HEAD_SAMPLES
    def irregular(i,j,radius,h):
        a = tau*j/n
        waviness = .046*cos(2*a+theta)+.019*sin(5*a)
        if 1 <= i <= 4:
            radius += waviness
        return radius, h+tilt*radius*cos(a)
    # Three opened heads show metal. On the others paint fills a varying
    # fraction of the annulus. Keep the centre lighter than the pocket.
    root = 'root' if cut else ('shoe' if lip=='putty' else 'mastic')
    depth = 1. if cut else .76+.15*sin(theta)
    rings = [(1.55,-.16,'paint'),(1.38,.064,'lip'),(1.19,.194,'edge'),
             (1.095,.226,lip),(1.027,.171*depth,root),(.944,.092,root)]
    if cut:
        rings += [(.82,.084,'root'),(.69,.082,None)]
        def damage(row,j,mat):
            # Worn through where the blade ran out of the slot.
            if station == NICKED and row in (2,3) and j in (n-1,0,1,2):
                return 'nickel'
            return mat
        b.turn(p,u,v,[(a*r,h,m) for a,h,m in rings],n,'root',irregular,damage)
        split_head(b,p,u,v,r,z,tilt,head,touched,access)
    else:
        rings += [(.85,.107,'cap'),(.815,.221,'edge'),(.77,z*depth,head),
                  (.70,z*depth,head)]
        def filled(row,j,mat):
            # Paint bridges some of the countersink. The recess survives
            # on one side where the next coat couldn't quite fill it.
            angle = tau*j/n
            if row in (4,5):
                if cos(angle+theta)+.41*sin(3*angle-theta) > .51-tilt*13:
                    return 'cap' if chroma=='edge' else 'putty'
                if sin(angle-.24)+.41*cos(3*angle) < -.62:
                    return 'lead'
            return mat
        b.turn(p,u,v,[(a*r,h,m) for a,h,m in rings],n,head,irregular,filled)
    return theta


def service(kit):
    b = Batch(kit,'Flush access screws')
    for s in SIDES:
        x,t = SERVICE_POS[0],SERVICE_POS[1]*s
        dx,dt,n = tangent(x,t)
        kit.panels.append((x,t,.059/dx.length,.045/dt.length))
        path = [(x+.059*cos(tau*i/N_SERVICE_SAMPLES)/dx.length,t+.045*sin(tau*i/N_SERVICE_SAMPLES)/dt.length)
                for i in range(N_SERVICE_SAMPLES)]
        def fit(a,c):
            # A fresh shim at the aft fixing has taken up some of the gap.
            phase = (a-x)*dx.length*17.0
            side = (c-t)*dt.length*22.22
            pressure = exp(-((phase-.72)**2+(side-.68)**2)/.091)
            edge = .11*sin(9*side+2*phase)+.073*cos(19*phase-3*side)
            return 1.+edge-.29*pressure, 1.+.6*edge+.38*pressure
        strip(kit,'Service.'+('S' if s>0 else 'P'),path,[
            (-2.36,-.36,'paint'),(-1.72,.13,'edge'),(-1.22,.25,'burnished'),
            (-.89,.19,'putty'),(-.56,.07,'lead'),(.20,.089,'putty'),
            (.45,.18,'edge'),(1.12,.21,'paint'),(2.21,-.36,None)],True,fit)
        for i in range(N_ACCESS_HEADS):
            a = tau*(i+.47)/N_ACCESS_HEADS + (.0,-.014,.006,.018)[i]*s
            station=x+.049*cos(a)/dx.length
            angle=t+.036*sin(a)/dt.length
            p,u,v,n = bed(kit,station,angle)
            # The aft slot was opened more recently than the other three.
            exposed = s>0 and i==0
            r=3.93 if exposed else (3.69,3.58,3.76,3.81)[i]
            az=rivet(b,p,u,v,r,touched=exposed,access=True)
            if s>0:
                kit.marks.append((station,angle,r*MM,exposed,az))
    b.finish()


def countersinks(kit):
    rng = random.Random(SEED_HEADS)
    b = Batch(kit,'Return fasteners')
    for s in SIDES:
        for i in range(N_RAIL_HEADS):
            t = .158+i*.0385+rng.uniform(-.0007,.0007)
            x = return_angle(t)-.0165+rng.uniform(-.0004,.0004) - (.0048 if i==N_RAIL_HEADS-1 else 0)
            p,u,v,n = bed(kit,x,s*t)
            r = rng.uniform(2.89,3.26)
            touched = s==1 and i in OPENED
            angle = rivet(b,p,u,v,r,touched,station=i)
            kit.marks.append((x,s*t,r*MM,touched,angle))
    b.finish()


def lap_fasteners(kit):
    """Two staggered runs of painted flush rivets alongside the split.

    At 25 mm pitch the individual marks are mostly buried in enamel. Small
    variations in the countersink angle catch the light in broken crescents.
    No exposed screws on this surface. Leave space for the impact groups.
    """
    b = Batch(kit,'Filled lap rivets')
    rng = random.Random(SEED_LAP)
    for row,station in enumerate((.0162, -.0142)):
        step = .025/tangent(base.TRANSVERSE+station,0.)[1].length
        for j in range(-26,27):
            x = base.TRANSVERSE+station+rng.uniform(-.00034,.00034)
            t = (j+(.13 if row else -.37))*step+rng.uniform(-.0006,.0006)
            if any((x-a)**2+(t-c)**2<.006**2 for a,c,d in kit.impact_sites):
                continue
            p,u,v,up = bed(kit,x,t)
            phase = rng.uniform(0,tau)
            r = rng.uniform(2.29,2.57)
            # Most heads are overpainted. Finish the inner band on one flank
            # only. Several heads emerge from under the same feathered patch.
            n = 19
            seat = .45+.22*sin(10*t+.8)+.13*cos(27*t+row)+rng.uniform(-.17,.17)
            high = rng.uniform(.32,.88)*(.76+.22*cos(26*t-1.1*row))
            tilt = rng.uniform(.003,.011)
            # Broad changes of film thickness across a few heads, then
            # irregular coverage around each seat. Only the higher shoulders
            # show polished arcs. Leave the pitch of the drilling alone.
            exposed = seat+.18*sin(7*phase+row)
            filmed_over = exposed<.42
            film = 'paint' if filmed_over else ('filled' if exposed<.68 else 'lacquer')
            if filmed_over:
                high *= .49
                tilt *= .32
            def shape(i,k,radius,h):
                angle=tau*k/n
                w = .036*sin(3*angle+phase)+.019*sin(7*angle-phase)
                arc = cos(angle+phase)+.21*sin(5*angle-phase)
                depth = min(1.,max(.08,exposed+.64*arc))
                if i in (3,4,5,6):
                    h=.131+(h-.131)*depth
                z=h*high+tilt*radius*cos(angle+phase)
                return radius+w, (max(z,.021) if i else min(z,-.05))
            def paint(i,k,mat):
                angle=tau*k/n
                if i in (3,4):
                    arc=cos(angle+phase)+.32*sin(4*angle+.42*phase)
                    if arc < 1.24-1.74*exposed:
                        return film
                    if exposed>.64 and arc>.56:
                        return 'putty'
                    return 'scuffed'
                return mat
            rings=[(1.73,-.040,film),(1.47,.056,film),
                   (1.21,.124,film),(1.048,.117,film),
                   (.98,.079,film),(.89,.122,film),
                   (.81,.151,film),(.61,.137,None)]
            b.turn(p,u,v,[(a*r,h,m) for a,h,m in rings],n,film,shape,paint)
    b.finish()


def pits(kit):
    """Spall, standing fractured edge and a dished primer/metal floor.

    The common skin is continuous. Work above it like a layer of real enamel,
    down to 24 microns from the rolled metal. The largest lip is on the lee side.
    """
    rng = random.Random(SEED_PITS)
    b = Batch(kit,'Spalled lacquer')
    (xa,ta),(xf,tf) = base.PIT_CENTRES
    for (x,t),group in zip(((xa,ta),(xf,tf),(xf,-tf)),IMPACTS):
        dx,dt,_ = tangent(x,t)
        for i,(a,c,diam) in enumerate(group):
            xx,tt=x+a*MM/dx.length,t+c*MM/dt.length
            p,u,v,n = bed(kit,xx,tt)
            kit.impact_sites.append((xx,tt,diam))
            k = diam*.5
            rough = [rng.uniform(.841,1.165) for j in range(N_PIT_SAMPLES)]
            phase = rng.uniform(0,tau)
            deep = rng.uniform(.93,1.10)*diam/1.64
            deep *= .91 if x>6. else .72
            # One steeper face survives the scraping direction. The flatter
            # chips keep an undercut shadow instead of a full ring of glints.
            flat = i in ((2,8) if x>6. else (1,4,6))
            if flat:
                deep *= .72
            # At a few sites the last flake broke off altogether. These
            # retain dull ground coat instead of a whole reflecting bevel.
            bare = i in ((1,5,7,9) if x>6. else (4,5))
            facet = diam>1.23 and not (flat or bare)
            # The top of the spall is missing on one flank. Alternate
            # the break with the direction of the fractured film.
            gap = .31*sin(phase)+(.75 if i%2 else -.67)
            def chipped(row,j,r,h):
                q = tau*j/N_PIT_SAMPLES
                lean = .108*cos(q)+(.164 if flat else .079)*cos(2*q+phase)
                lean += .064*cos(3*q-phase*.71)
                # The outer skirt always sinks into the skin, even on a
                # submillimetre spall with almost no standing rim.
                if row:
                    missing = max(0.,-cos(q-gap))**4
                    h = .024+(h-.024)*(1.-.79*missing)
                    h = .024+deep*(h-.024)*(1+.115*cos(q)+.065*sin(q)+.031*cos(5*q-phase))
                irregularity = rough[j]-1.+lean
                scale = 1.-.48*min(1.,max(0.,(row-1)*.20))
                if facet and 5<=row<=9:
                    # A clean piece of the inner bevel survives on the
                    # leeward face of the hole, shielded by the broken lip.
                    f = max(0.,cos(q-1.03-.095*sin(phase)))**10
                    h += f*(.067+(r/k-1.08)*k*(.93 if x>6. else .57)-h)
                    scale *= 1.-.84*f
                return r*(1.+irregularity*scale), h
            # The strike lifted the enamel only slightly. Bare alloy catches
            # light on the inner bevel opposite the shadow of the chipped lip.
            wall = 'bed' if bare else ('fracture' if i%3==2 else 'shear')
            def spall(row,j,mat):
                a = tau*j/N_PIT_SAMPLES
                if facet and 6<=row<=8 and cos(a-1.13)>.893:
                    return 'tear' if row==7 else 'shear'
                if bare and 5<=row<=9:
                    if row==6 and cos(a-1.2)>.87:
                        return 'fracture'
                    return 'primer' if row<7 else 'root'
                # Fractured paint curls over the dark side of the cut. Let
                # the steep side lie opposite the one intact reflective face.
                if 6<=row<=8 and cos(a-1.1+.19*sin(phase))<-.14:
                    return 'primer' if row<8 else 'root'
                if row in (2,3,4) and sin(a+phase)+.29*cos(5*a)>.13:
                    return 'scuffed' if flat else 'fracture'
                if row in (5,6,7,8) and cos(a-gap)+.22*sin(4*a)<(-.68 if x>6. else -.22):
                    return 'primer' if flat else 'chalk'
                if row==9 and sin(a-phase)>.78:
                    return 'nickel'
                return mat
            rings = [(2.87,-.101,'paint'),(2.48,.032,'scuffed'),
                     (2.19,.157,'chalk'),(2.07,.313,'chalk'),
                     (1.97,.492,'primer'),(1.83,.598,'primer'),
                     (1.71,.574,wall),(1.59,.498,wall),
                     (1.39,.286,'bed'),(1.23,.109,'root'),
                     (1.,.061,'root'),(.94,.035,'aperture'),
                     (.65,.026,'aperture'),(.30,.024,'root')]
            b.turn(p,u,v,[(r*k,z,m) for r,z,m in rings],N_PIT_SAMPLES,
                   'lead' if i%3==1 else 'root',chipped,spall)
    b.finish()


def erosion(kit):
    """Small flush flakes on the windward fairing, below the high gloss.

    These are older, flatter marks than the pinholes beside the seals. Keep
    them well clear of the two ports. A scatter of five show the undercoat.
    """
    rng = random.Random(SEED_EROSION)
    b = Batch(kit,'Weathered fairing')
    # A few close families, then isolated remnants. Mostly on the nose side
    # of the lap. The high glazing starts aft of the last mark.
    families = ((4.921,.351,5,27), (4.704,.043,6,46), (4.858,-.240,4,29),
                (4.425,-.073,5,31), (4.759,-.501,4,23), (4.944,.058,3,19),
                (4.599,-.349,4,39), (4.953,-.432,4,21), (4.769,.236,3,34))
    sites=[]
    for x,t,count,d in families:
        for j in range(count):
            scale = (.23 if j<2 else 1.)*d*MM
            sites.append((x+rng.uniform(-scale,scale),t+rng.uniform(-scale,scale)))
    for j in range(12):
        sites.append((rng.uniform(4.31,4.997),rng.uniform(-.49,.335)))
    for index,(x,t) in enumerate(sites):
        p,u,v,up = bed(kit,x,t)
        theta=rng.uniform(-.52,.52)
        u,v=u*cos(theta)+v*sin(theta),v*cos(theta)-u*sin(theta)
        length=.59+3.34*rng.random()**1.74
        aspect=rng.uniform(.49,.94)
        v*=aspect
        # Preserve the peeling corner and a little of its chalked surround.
        floor = ('undercoat' if index in (0,8,17,30,37) else
                 rng.choice(('strike','fleck','scuffed','chalk','cap','bed')))
        n=13
        outline=[rng.uniform(.69,1.19) for j in range(n)]
        def split(row,j,r,h):
            a=tau*j/n
            r*=outline[j]*(1.+.18*cos(3*a+.37*index)+.21*cos(a))
            return r, h*(.86+.25*cos(a+index)+.14*sin(5*a))
        left = 'fracture' if index%3 else 'scuffed'
        def fade(row,j,mat):
            if row==1 and j<3+index%4:
                return 'chalk'
            if row==2 and j>8:
                return 'abraded' if index%2 else 'rolled'
            return mat
        rings=[(.82,-.04,'paint'),(.62,.042,left),(.52,.091,'strike'),
               (.42,.059,floor),(.32,.025,floor),(.21,.018,None)]
        b.turn(p,u,v,[(r*length,h,m) for r,h,m in rings],n,floor,split,fade)
    b.finish()


def wiper_marks(kit):
    """Local compression and witness lines embedded directly in the rail."""
    b = Batch(kit,'Wiper bedding')
    def stamp(path,section,taper,flip=False):
        rows=[]
        for i,(x,t) in enumerate(path):
            p = base.skin(x,t)
            a = path[max(i-1,0)]
            c = path[min(i+1,len(path)-1)]
            dx,dt,n = tangent(x,t)
            across = n.cross(dx*(c[0]-a[0])+dt*(c[1]-a[1])).normalized()
            pinch,depth = compression(x,t)
            if flip:
                across = -across
            width,h = taper(i/(len(path)-1))
            # End each contact inside the packing with a finite section.
            # A taper all the way to zero folds the last quads onto each other.
            sink = .39*max(0.,1.-width/.078)
            width = max(.078,width)
            rows.append([p + MM*(across*((r+offset*width)*pinch)+n*(z*depth*h-sink))
                         for r,offset,z,m in section])
        if flip:
            rows.reverse()
        b.sweep(rows,[m for r,w,z,m in section[:-1]])

    for j,(s,a,L) in enumerate(SQUEEZE):
        # Folded lip under the bright side of the bearing. Tuck both ends into
        # the lacquer. Width grows out of the seal then breaks off in two dabs.
        def taper(q):
            w = sin(pi*q)**.67*(.79+.12*cos(19*q)+.18*cos(30*q+j)+.059*sin(76*q))
            return w, .16+min(1.,w*1.67)*(.79+.17*sin(13*q)+.093*cos(51*q))
        path = []
        for i in range(61):
            t = a + (.5-i/60)*L
            path.append((return_angle(t),s*t))
        profile=[(.59,0.,-.06,'mastic'),(.72,.21,.54,'sealant'),(1.11,.44,.82,'sealant'),
                 (2.32,.98,1.07,'sealant'),(2.78,2.46,.93,'putty'),
                 (3.07,3.24,.86,'sealant'),(3.18,4.12,.58,'sealant'),
                 (3.26,4.48,.37,'lead'),(3.32,4.82,-.18,None)]
        stamp(path,profile,taper,s<0)
    for j,(s,a,L) in enumerate(RUBS):
        path = []
        for i in range(46):
            x = a+i*L/45
            t = rail_angle(x)
            path.append((x,s*t))
        def taper(q):
            w = sin(q*pi)**.63*(.82+.08*sin(46*q+.37*j)+.13*cos(15*q))
            return w, .34+min(w*2.,.75)
        # A second, narrower bright facet on the rubbed side of the shoe.
        pos=(5.39,4.99,4.79,5.03)[j]
        stamp(path,[(pos,-1.46,-.16,'lead'),(pos,-.97,.72,'shoe'),
                    (pos,-.55,.79,'polished'),(pos,.09,.73,'tear'),
                    (pos,.56,.67,'nickel'),(pos,.94,.39,'shoe'),
                    (pos,1.47,-.16,None)],taper,s<0)
    # Offset interruptions of the bright return. Most are rubbed through
    # near the packing stops where the slider runs over the same ground.
    rng=random.Random(SEED_WIPER)
    for side in SIDES:
        occupied = [(a,L) for sign,a,L in SQUEEZE if sign==side]
        for i in range(N_WIPER_SPOTS):
            # No two scuffs occupy the same patch of metal. Keep the squeeze
            # marks whole where they have flowed over the polished strip.
            for attempt in range(48):
                centre = rng.choice((.182,.237,.34,.357,.435,.462))+rng.uniform(-.023,.023)
                length = rng.uniform(.002,.017)
                if all(abs(centre-a)>.5*(L+length)+.001 for a,L in occupied):
                    break
            else:
                continue
            occupied.append((centre,length))
            path = []
            for step in range(13):
                t=centre+length*(.5-step/12)
                path.append((return_angle(t),side*t))
            def taper(q):
                w = sin(q*pi)**.72*(1.+.15*cos(i+16*q))
                return w, .51+min(.58,w)
            key = rng.choice(('shoe','polished','mastic','burnished','putty','lead'))
            position = rng.uniform(1.34,3.04)
            stamp(path,[(position,-1.43,-.1,key),(position,-.91,.69,key),
                        (position,.62,.73,key),(position,1.48,-.12,None)],taper,side<0)
    b.finish()


def lacquer(kit):
    enamel.apply(kit.m['paint'],slider_path(),kit.marks,kit.panels,TRACES,POLISH,
                 kit.impact_sites,LAP_WEAR)


def build():
    kit = Fixture()
    finishes(kit)
    probe_foot(kit)
    track(kit)
    edge_strips(kit)
    transverse_split(kit)
    nose_joint(kit)
    radome_ring(kit)
    taps(kit)
    service(kit)
    countersinks(kit)
    pits(kit)
    lap_fasteners(kit)
    erosion(kit)
    port_plates(kit)
    wiper_marks(kit)
    lacquer(kit)
    # Only the first Frame at TRACK_BOW belongs to this package.
    # Leave the shared geometry in place until every part has succeeded.
    tags = ('Frame','Nose.joint','Visor.track','Visor.track.001',
            'Shield.break','Shield.break.001','PressureTap','PressureTap.001',
            'PressureTap.002','PressureTap.003')
    for ob in [base.part(t) for t in tags]:
        ob.hide_render = ob.hide_viewport = True
