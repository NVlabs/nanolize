"""C · The floating edge. Factory geometry belongs to shared, dressing to WING.

All stations are aircraft metres (x aft, span positive outboard). New control
details are drawn in this same space, then attached at the factory pivot.
build() is the entry point. No work at import. Key both shape and rotation
in C frames so the shot cutter can shift them together before saving.

Adjustment points
    DEMAND, FLEX, flex()         control travel, heave and torsion
    deck(), temper_map()         upper cassettes and their heat patterns
    Paint, enamel()              only the port upper surfaces
    return_band(), bond_shoes()  moving hems, end closures and discharge fittings
    fittings()                   attachment and batching of all wing details
"""
import math
from math import cos, sin, radians, pi, tau
from random import Random

import bpy
import numpy as np
from mathutils import Vector

import base
import shared

SEED = 376033
SIDES = ((-1, 'Port.'), (1, 'Starboard.'))
HINGE = base.ELEVON_X
TIPS = base.SPAN * .5
FLEX_ROOT = 7.10
FLEX_MAX = .046
RING_HZ = 3.
LOAD, EASE, CALM = (base.CUES[k] for k in ('load', 'ease', 'calm'))
# Pitch command, degrees up.
# The two outboard jacks have different leverage at load. Keep their
# neutral settings nearly coincident and move both sides together.
LEVER = (.84, 1.035, 1.146)
DEMAND = ((1,.41), (57,.47), (90,.50), (110,.81), (LOAD-5,2.22),
          (LOAD-1,2.92), (LOAD+2,2.78), (EASE-5,.97), (EASE+.4,.075),
          (EASE+7,.651), (EASE+15,.32), (CALM,.395), (202,.36), (392,.34))
FLEX = ((1,0.), (61,.014), (94,.027), (110,.112), (LOAD-5,.672),
        (LOAD+1,.995), (LOAD+5,.81), (EASE-4,.348), (EASE,.065))
FLEX_PARTS = ('Ogive', 'Tip', 'HingeSeal', 'WingReg', 'Skin.seam',
              'Skin.alloy', 'Skin.steel', 'NavSeat', 'Nav',
              'Elevon2', 'Elevon3', 'TrimJoint2', 'TrimJoint2.001',
              'TrimJoint3', 'TrimJoint3.001')


# Stations of the removable cassettes. The ribs and the 9x7 cascade grids
# themselves are machined down in place on the supplied OlympusPair.
ENGINES = base.PIPES
DECK_START, DECK_SPLIT, DECK_END = HINGE+.011, 45.336, 46.292
BOX_Y = .698
GRILL = (45.811,.412,.549,.058)  # x, half length, half width, corner radius
COVER = (44.969,.263,.573,.028)
HEAD_DIV = 14
N_BLADES, N_FENCES, N_PETALS = 9, 7, 20


SOOT_STREAKS = ((6.3,-.305,.067,.81),(6.3,.186,.088,.54),(4.9,.353,.108,.66))
HOT_XY, HOT_SIZE, HOT_STEP = (44.55,4.16),(708,960),.003
RAIL_END = 46.609
RAIL_CENTRES = (4.265,6.935)


# Rest-space paint atlas. One pixel is 4 mm here, close to the camera's
# transverse footprint, smaller than its footprint along the slipstream.
MAP_ORIGIN = (35.70, 1.20)
MAP_SIZE = (2880, 2960)
TEXEL = .004
CLEAN = (.074, .325, .5)
WING_JOINS = (2.48,3.95,7.95,8.04,10.75)
PLATE_ROWS = (1.96,3.47,5.07,6.76,8.43,9.98)
PLATE_ORIGIN, PLATE_PITCH = 20.30, .975
SKIN_X = (40.05,43.28)
PANEL_ENDS = ((42.18,8.053,43.271, .048), (43.69,6.757,44.61,-.029))
DRAINS = ((44.091,8.232,.513,.036), (43.845,9.313,.697,-.052))
POLISHED = ((43.70,8.43,.147), (42.725,6.76,.11))
SOLE = ((38.30,3.824,.33),(38.816,3.526,-.092),(39.067,2.558,.48))
PATCHED_LIPS = ((9.08,9.68),(11.41,11.87))
RETOUCHED = ((7.314,7.717,.092),(10.032,10.647,.061))
EDGE_NICKS = ((7.043,.405,.124), (8.319,.054,.154), (9.567,.171,-.045),
              (9.664,.348,.24), (10.611,.081,.57), (11.573,.068,-.09))
TRIM_DEPTH = .319


# Physical joints, drill templates and screw colours on the service side.
N_HATCH = 44
N_DRAIN = 26
BAY_TOOLS = ((2,.060,.137,8), (3,.047,.114,6))
RIB_CLOSURES = (44.821,45.366,45.562,46.177,46.361,46.537,46.695,46.814)
REPLACEMENTS = ((2,0),(2,5),(3,1),(3,3))
N_EDGE_HEADS = (7, 9, 6)
N_TRIM_HEADS = (7, 8, 7)
N_POCKET_HEADS = (4, 6, 4, 5)
TE_SLIT = .298


# Vent and fillets visible on the intake at the edge of S1.
INLET_SKIN = ENGINES[-1]+.700
INLET_OUTLINE = (38.848,1.638,.364,.241,.042)
VENT_SIZE = (.227,.148)
NAV_Y = 12.28


def bend_keys(scale):
    """Damped response. The first trough lags the pitch correction by 3 frames."""
    for f, a in FLEX:
        yield f, scale*a
    for dt in range(1, CALM-EASE+1):
        # 4.8 mm excitation, <.25 mm by 55 local. Leave the tip unloaded.
        ring = .104 * cos(tau*RING_HZ/base.FPS*(dt+1)) * math.exp(-dt/8.9)
        yield EASE + dt, scale * ring * min(1., (CALM-EASE-dt)*.18)
    yield 392, 0.


def mark(block, label):
    action = base.flight_keys(block)
    if not action.name.startswith('WING_'):
        action.name = 'WING_' + label
    for curve in base.action_curves(action):
        for pt in curve.keyframe_points:
            pt.handle_left_type = pt.handle_right_type = 'AUTO_CLAMPED'


def flex(ob, matrix, side):
    """Apply the same bending line to every part, including the trim curves.
    The columns of matrix map local coordinates on the unposed part to the jet.
    The drooped spar goes a little outboard as it rises.
    """
    tag = ob.name.removeprefix(base.JET_PREFIX+'.').removeprefix('WING_')
    basis = ob.shape_key_add(name='WING_Rest', from_mix=False)
    key = ob.shape_key_add(name='WING_Load', from_mix=False)
    data = ob.data.shape_keys
    data.name = 'WING_' + tag
    key.slider_min = -.5
    key.slider_max = 1.5
    p = np.empty((len(basis.data), 3), dtype=np.float32)
    basis.data.foreach_get('co', p.ravel())
    rotation = np.array(matrix.to_3x3(), dtype=np.float64)
    r = p @ rotation.T + np.asarray(matrix.translation)
    s = np.maximum(0., np.abs(r[:,1])-FLEX_ROOT)/(TIPS-FLEX_ROOT)
    lift = FLEX_MAX * s**2 * (1.20-.20*s)
    # Droop gradient on the aft spar, integrated over the deflection.
    delta = np.zeros_like(r)
    delta[:,1] = side*lift*(.060+.051*s)
    delta[:,2] = lift
    p += delta @ np.linalg.inv(rotation).T
    key.data.foreach_set('co', p.ravel())
    for c,v in bend_keys(1. if side<0 else .963):
        key.value = v
        key.keyframe_insert(data_path='value', frame=c)
    # Small elastic twist superimposed on heave. The more flexible
    # trailing edge lags the spar and recovers briefly past neutral. No
    # rigid-body tilt of the engine station and no deformation of the root.
    if np.max(s)>.012:
        twist = ob.shape_key_add(name='WING_Washout', from_mix=False)
        twist.slider_min = -1.
        twist.slider_max = 1.2
        d = np.zeros_like(r)
        d[:,2] = -radians(.188)*(r[:,0]-HINGE)*s**1.83
        rest = np.empty_like(p)
        basis.data.foreach_get('co', rest.ravel())
        rest += d @ np.linalg.inv(rotation).T
        twist.data.foreach_set('co',rest.ravel())
        for c,v in ((1,0.),(88,.01),(110,.054),(LOAD-4,.36),(LOAD+3,1.),
                    (EASE-3,.204),(EASE+2,-.35),(EASE+8,.14),(EASE+14,-.051),
                    (EASE+20,.012),(CALM,0.),(392,0.)):
            twist.value=v
            twist.keyframe_insert(data_path='value',frame=c)
    mark(data, tag + '.bend')


def animate(extras):
    # Capture the rest frames before keying the pivots. Flex is outboard only.
    bpy.context.view_layer.update()
    local = base.jet().matrix_world.inverted()
    for s,side in SIDES:
        for ob in [base.part(side+t) for t in FLEX_PARTS] + extras[s]:
            if not ob.hide_render:
                flex(ob, local @ ob.matrix_world, s)
    for s,side in SIDES:
        for i, strength in enumerate(LEVER,1):
            ctrl = base.part(side+'Elevon'+str(i))
            for c, up in DEMAND:
                delay = (-.37,.0,.51)[i-1] if 100 < c < CALM else 0.
                trim = .367
                angle = trim+(up-trim)*strength
                if i==3 and EASE-5 <= c <= EASE+15:
                    # Slightly later unload, then an echo on the return.
                    angle += .012 if c<=EASE+1 else (-.086 if c<EASE+10 else 0.)
                ctrl.rotation_euler[1] = radians(-angle)
                ctrl.keyframe_insert(data_path='rotation_euler', index=1, frame=c+delay)
            mark(ctrl, side+'Elevon'+str(i)+'.hinge')


class Panels:
    """Batched pressings in starboard coordinates, mirrored at the last step."""
    def __init__(self, s):
        self.s = s
        self.p, self.f, self.ids, self.soft, self.mats = [], [], [], [], []

    def row(self, points):
        i = len(self.p)
        self.p.extend(points)
        return list(range(i, len(self.p)))

    def face(self, path, key, smooth=False):
        if key not in self.mats:
            self.mats.append(key)
        self.f.append(tuple(path[::self.s]))
        self.ids.append(self.mats.index(key))
        self.soft.append(smooth)

    def join(self, outer, inner, key, smooth=False, loop=True):
        n = len(outer)
        for i in range(n if loop else n-1):
            j = (i+1) % n
            self.face((outer[i], outer[j], inner[j], inner[i]), key, smooth)

    def skin(self, rows, material, smooth=True, loop=False):
        prev = None
        for j, row in enumerate(rows):
            current = self.row(row)
            if prev:
                key = material if type(material)==str else material[j-1]
                self.join(prev, current, key, smooth, loop)
            prev = current
        return prev

    def strips(self,rows,materials):
        prev = None
        for row in rows:
            current = self.row(row)
            if prev:
                for k,mat in enumerate(materials):
                    self.face((prev[k],prev[k+1],current[k+1],current[k]),mat,True)
            prev = current

    def make(self, col, tag, mats, parent=None):
        name = 'WING_'+('P.' if self.s<0 else 'S.')+tag
        me = bpy.data.meshes.new(name)
        pivot = parent.location if parent else Vector((0,0,0))
        points = [(x-pivot.x, self.s*y-pivot.y, z-pivot.z) for x,y,z in self.p]
        me.from_pydata(points, [], self.f)
        me.update()
        rest_coords(me,np.asarray(points,dtype=np.float32))
        for k in self.mats:
            me.materials.append(mats[k])
        me.polygons.foreach_set('material_index', self.ids)
        me.polygons.foreach_set('use_smooth', self.soft)
        ob = bpy.data.objects.new(name, me)
        col.objects.link(ob)
        ob.parent = parent if parent else base.jet()
        return ob


def rest_coords(me, data=None):
    """Lock fine shader scratches to the undeformed mesh, including the
    moving cap strips on the shared parts. Keep existing material slots."""
    pos = me.attributes.new('WING_RestPosition', 'FLOAT_VECTOR', 'POINT')
    if data is None:
        data = np.empty(len(me.vertices)*3,np.float32)
        me.vertices.foreach_get('co',data)
    pos.data.foreach_set('vector',data.ravel())


def stock(t,x,y):
    n=t.nodes.new('ShaderNodeAttribute')
    n.attribute_name='WING_RestPosition'
    n.location=(x,y)
    return n.outputs['Vector']


def seq(a,b,n):
    return [a+(b-a)*j/n for j in range(n+1)]


def round_rect(x,y,a,b,r,n=4):
    """CCW closed path by half sizes, with a real corner radius."""
    return [(x+i*(a-r)+r*cos(t), y+j*(b-r)+r*sin(t))
            for k,(i,j) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for t in seq(k*pi*.5,(k+1)*pi*.5,n)]


def mould(mesh, zfn, dims, profile, fill=None, n=4):
    """Series of offsets and levels around a pocket. Each step names its finish."""
    x,y,a,b,r = dims
    prev = None
    for shift, h, mat in profile:
        edge = mesh.row((u,v,zfn(u,v)+h)
                        for u,v in round_rect(x,y,a+shift,b+shift,max(.001,r+shift),n))
        if prev:
            mesh.join(prev, edge, mat, mat in ('edge','bright'))
        prev = edge
    if fill:
        mesh.face(edge, fill)
    return edge


def head(mesh, x, y, zfn, radius, phi, face='screw', border='well', slot='groove', n=HEAD_DIV):
    """Countersink, turned bevel, bright or painted cap, and a recessed slot."""
    r = radius
    prev = None
    for scale, level, key in ((1.,0,None),(.82,.025,border),(.716,.146,face)):
        ring = mesh.row((x+r*scale*cos(t),y+r*scale*sin(t),
                         zfn(x+r*scale*cos(t),y+r*scale*sin(t))+r*level)
                        for t in (phi+i*tau/n for i in range(n)))
        if prev:
            mesh.join(prev,ring,key)
        prev = ring
    mesh.face(ring,face)
    if slot:
        vec = [(x+r*(u*cos(phi)-v*sin(phi)),y+r*(u*sin(phi)+v*cos(phi)))
               for u,v in ((-.615,-.099),(.615,-.099),(.615,.099),(-.615,.099))]
        mesh.face(mesh.row((u,v,zfn(u,v)+r*.184) for u,v in vec),slot)


def roll(ob, radius, segments=3, degrees=32):
    mod = ob.modifiers.new('WING_fold','BEVEL')
    mod.width = radius
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = radians(degrees)
    mod.harden_normals = True
    return mod


def offset(surface, h):
    return lambda x,y: surface(x,y)+h


def rule(mesh, surface, a,b, width, key, count=1):
    x,y = a
    i,j = b[0]-x,b[1]-y
    k = width*.5 / math.hypot(i,j)
    def pair(t):
        for sign in (-1.,1.):
            u,v = x+t*i-sign*k*j, y+t*j+sign*k*i
            yield (u,v,surface(u,v))
    mesh.skin([list(reversed(list(pair(t)))) for t in seq(0,1,count)], key)


def pigment(tag, col, rough=.4, metal=.0, coat=0.):
    mat = bpy.data.materials.new('WING_'+tag)
    mat.use_nodes = True
    p = mat.node_tree.nodes.get('Principled BSDF')
    mat.diffuse_color = shared._linear(col)
    for item,value in (('Base Color',mat.diffuse_color), ('Metallic',metal),
                       ('Roughness',rough), ('Coat Weight',coat)):
        p.inputs[item].default_value = value
    return mat


def metal(tag, low, high, rough=.43, metallic=.76):
    """Axial staining and variation in the grind of the metal."""
    mat = pigment(tag, low, rough, metallic)
    t = mat.node_tree
    p = t.nodes.get('Principled BSDF')
    co = stock(t,-1080,330)
    vec = t.nodes.new('ShaderNodeVectorMath')
    vec.operation = 'MULTIPLY'
    vec.location = (-865,330)
    vec.inputs[1].default_value = (9.7,16.3,13.1)
    t.links.new(co, vec.inputs[0])
    noise = t.nodes.new('ShaderNodeTexNoise')
    noise.location = (-640,330)
    noise.inputs['Scale'].default_value = 1.
    noise.inputs['Distortion'].default_value = .166
    noise.inputs['Detail'].default_value = 4.
    t.links.new(vec.outputs[0],noise.inputs['Vector'])
    ramp = t.nodes.new('ShaderNodeValToRGB')
    ramp.location = (-370,405)
    a,b = ramp.color_ramp.elements
    a.position, a.color = .275,shared._linear(low)
    b.position, b.color = .74,shared._linear(high)
    t.links.new(noise.outputs[0],ramp.inputs[0])
    t.links.new(ramp.outputs[0],p.inputs['Base Color'])
    surface = t.nodes.new('ShaderNodeMapRange')
    surface.location = (-343,128)
    surface.inputs['To Min'].default_value = rough-.09
    surface.inputs['To Max'].default_value = rough+.09
    t.links.new(noise.outputs[0],surface.inputs[0])
    t.links.new(surface.outputs[0],p.inputs['Roughness'])
    return mat


def palette():
    return {
        'liner':metal('Fence lap','#595A5F','#797674',.365,.486),
        'groove':pigment('Black oxide','#15151B',.61,.18),
        'well':pigment('Anodized inside','#353337',.51,.54),
        'screw':pigment('Dzus','#87827B',.30,.72),
        'bright':pigment('Wiped rim','#AAA69E',.27,.84),
        'edge':metal('Dressed edge','#424245','#696355',.458,.69),
        'titanium':metal('Titanium apron','#43434A','#54514E',.492),
        'cap':metal('Hot cover','#474548','#56534F',.54),
        'stain':metal('Exhaust patina','#323236','#484742',.49),
        'vane':metal('Cascade','#131417','#393631',.54,.645),
        'cross':metal('Fences','#202125','#454441',.48,.636),
        'darkhot':metal('Oxidized throat','#262325','#443C38',.58,.62),
        'links':metal('Blued pin ends','#323338','#534F4B',.526,.65),
        'pins':metal('Petal rivets','#484848','#787571',.469,.58),
        'stainless':metal('Steel lips','#46464C','#747478',.392,.76),
    }


def hot_finish(mat,temper=False):
    """A directional grind, finer than the heat stain. On the actual vanes
    colour is weighted by the exposure of that strip to the jetpipe."""
    t = mat.node_tree
    p = t.nodes.get('Principled BSDF')
    co = next(n for n in t.nodes if n.type=='ATTRIBUTE')
    vec = t.nodes.new('ShaderNodeVectorMath')
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(31.,164.,126.)
    vec.location=(-885,-122)
    t.links.new(co.outputs['Vector'],vec.inputs[0])
    noise = t.nodes.new('ShaderNodeTexNoise')
    noise.location=(-652,-122)
    noise.inputs['Scale'].default_value=1.
    noise.inputs['Detail'].default_value=2.5
    noise.inputs['Roughness'].default_value=.57
    t.links.new(vec.outputs[0],noise.inputs[0])
    bump=t.nodes.new('ShaderNodeBump')
    bump.location=(-337,-244)
    bump.inputs['Distance'].default_value=.000218
    bump.inputs['Strength'].default_value=.471
    t.links.new(noise.outputs['Fac'],bump.inputs['Height'])
    t.links.new(bump.outputs[0],p.inputs['Normal'])
    if temper:
        ramp=next(n for n in t.nodes if n.type=='VALTORGB')
        attr = t.nodes.new('ShaderNodeAttribute')
        attr.attribute_name='WING_Temper'
        attr.location=(-359,718)
        mix=t.nodes.new('ShaderNodeMixRGB')
        mix.location=(-34,580)
        mix.inputs[2].default_value=shared._linear('#110F11')
        t.links.new(attr.outputs['Fac'],mix.inputs[0])
        t.links.new(ramp.outputs[0],mix.inputs[1])
        t.links.new(mix.outputs[0],p.inputs['Base Color'])


def deck(x,y):
    # Tangent plane at the cut-out, falling a little aft and outboard.
    return -.607 - .021*(x-HINGE) - .039*(y-4.20)


def bed_cascades(side):
    """Keep the supplied paired pods and re-bed their protruding grilles.
    Upper fittings are separate four-point extrusions. Find the leading
    corner of each cassette in aircraft space. Don't touch the engine axes.
    """
    pod = base.part(side+'OlympusPair')
    data = pod.data
    treated = data.attributes.new('WING_Temper','FLOAT','POINT')
    folds = pod.vertex_groups.new(name='WING_Cascade')
    vertices = []
    vert = data.vertices
    for cy in ENGINES:
        zc = -1.494-.032*(cy-ENGINES[0])
        start = next(v.index for v in vert if abs(v.co.x-(45.506-1.737*.5)) < .0001 and
                     abs(abs(v.co.y)-cy+.664)<.0001 and abs(v.co.z-zc-.7055)<.0001)
        rng = Random(SEED+round(cy*100))
        for k in range(5+N_BLADES+N_FENCES):
            exposure = rng.uniform(.055,.49)
            if k>=5:
                vertices.extend(range(start+8*k,start+8*k+8))
            for j in range(8):
                v = vert[start+8*k+j]
                x,y,z = v.co
                if k>=5:
                    t = abs((abs(y)-cy)/.56)
                    treated.data[v.index].value = exposure*(.9-.31*t)+.14*(j%4<2)
                # Keep the original bed, two bolt bars and shutter underneath.
                if k<4:
                    v.co.z -= .143
                elif k==4:
                    v.co.z = deck(x,abs(y))-.061-(.808-(z-zc))
                elif k < 5+N_BLADES:
                    # Each vane turns back towards the nose. Light falls on
                    # its bevel and not into the bottom of the throat.
                    jx = k-5-(N_BLADES-1)//2
                    base_x = GRILL[0] + jx*.089
                    d,h = ((.002,-.066),(.044,-.073),(-.014,-.019),(-.039,-.016))[j%4]
                    # Three re-set vanes and a fourth which has taken a
                    # little twist at its outboard seat. The profile pivots
                    # about the foot, keeping the throat open everywhere.
                    tau_y = (abs(y)-cy)/.544
                    angle = radians({-3:2.6,-2:2.2,1:-3.5,3:tau_y*2.64}.get(jx,0.))
                    rise = h+.07
                    new_x = base_x+d*cos(angle)+rise*sin(angle)+.0017*sin(jx*3.2+tau_y)
                    v.co.x = new_x
                    v.co.z = (deck(new_x,abs(y))-.07+rise*cos(angle)-d*sin(angle)
                              +.00147*cos(jx*4.2+tau_y))
                else:
                    # Radial dividers are raked away from the partition.
                    h = -.012 if j%4>1 else -.066
                    rack = 1 if cy>5.6 else -1
                    new_y = abs(y)+rack*(h+.038)*(.32+.037*sin(k))
                    new_y += .0016*sin(12*k+j//4)+.0018*(1 if j%4 in (0,3) else -1)*cos(k)
                    if k in (5+N_BLADES+1,5+N_BLADES+5):
                        new_y += -.0029 if j<4 else .0029
                    new_x = GRILL[0]+(GRILL[1]-.002)*(-1 if j%4 in (0,3) else 1)
                    v.co.x = new_x
                    v.co.y = new_y if y>0 else -new_y
                    v.co.z = deck(new_x,new_y)+h
        # The matching set of extrusions underneath has a shallower frame.
        lower_start = next(v.index for v in vert if abs(v.co.x-(45.506-1.737*.5)) < .0001 and
                           abs(abs(v.co.y)-cy+.664)<.0001 and abs(v.co.z-zc+.7725)<.0001)
        for j in range(lower_start,lower_start+8*(5+N_BLADES+N_FENCES)):
            v = vert[j]
            assert 44.637<v.co.x<46.375 and -.863<v.co.z-zc<-.705
            v.co.z = zc-.703 + .452*(v.co.z-zc+.714)
        # Clear the underside of the fairing over the square-to-round transition.
        for v in vert:
            x,y,z = v.co
            dy = abs(y)-cy
            if abs(x-46.704)<1.e-4 and abs(dy)<.700 and z>zc:
                v.co.z = zc + .91*(z-zc)
    data.update()
    folds.add(vertices,1.,'REPLACE')
    mod = roll(pod,.00345,3)
    mod.limit_method = 'VGROUP'
    mod.vertex_group = folds.name


def lower_return(mesh,cy,zc):
    """Fair the lower cassette into the round throat. There should be no
    visible step at the forward or aft corner in the first S1 angle.
    """
    rows = []
    for x,h,w in ((44.741,.704,.619),(44.972,.736,.65),(45.171,.766,.664),
                  (45.27,.774,.665)):
        rows.append([(x,cy+w*y,zc-h+.009*y**8) for y in seq(-1.,1.,16)])
    mesh.skin(rows,'stain')
    # Roll up onto the cylinder over a half-metre of chord. Reverse the
    # winding here because belly_frame inverts the whole group below.
    rows = []
    for t in (0.,.031,.118,.335,.50,.652,.829,.968,1.):
        x = 46.360+t*.509
        width = .667+(.703-.667)*t
        fall = t*t*(2.-t)
        rows.append([(x,cy+width*sin(u),zc-.776+(.776-.704*cos(u))*fall)
                     for u in seq(-pi/2,pi/2,28)])
    mesh.skin(rows,['links']+['stain']*6+['links'])
    for sign in (1,-1):
        rim = [row[0 if sign<0 else -1] for row in rows]
        rim=rim[::sign]
        mesh.skin([rim,[(x,y,zc+.006) for x,y,z in rim]],'stain')


def belly_frame(mesh,cy):
    """Fair the lower cascade edge so that individual bars don't project
    through the S1 silhouette. Lower shutters and doors remain closed."""
    zc = -1.494-.032*(cy-ENGINES[0])
    def z(x,y):
        return zc-.779
    first = len(mesh.f)
    edge = mould(mesh,z,(45.82,cy,.557,.667,.031),
                 ((0,.094,None),(0,.012,'stain'),(-.006,.003,'stainless'),
                  (-.014,0,'vane')))
    throat = mould(mesh,z,(45.82,cy,.473,.568,.026),
                   ((0,0,None),(-.006,.003,'vane'),(-.008,.039,'well')))
    mesh.join(edge,[i-2*len(throat) for i in throat],'stain')
    lower_return(mesh,cy,zc)
    # Reverse the upper-surface convention of mould().
    mesh.f[first:] = [q[::-1] for q in mesh.f[first:]]


def hot_joint(mesh,cy):
    """Turn the forward edge of the cowl under the skin of the rear spar.
    There is no exposed front face or view straight into the hinge well.
    """
    paths = []
    for y in seq(cy-BOX_Y+.003,cy+BOX_Y-.003,51):
        skin = base.wing_z(HINGE-.010,y)
        apron = deck(DECK_START,y)
        h = max(apron+.0005,skin+.0004)
        paths.append([(HINGE+dx,y,z) for dx,z in (
            (-.033,base.wing_z(HINGE-.033,y)+.00016),
            (-.025,base.wing_z(HINGE-.025,y)+.00025),
            (-.021,base.wing_z(HINGE-.021,y)+.00077),
            (-.010,skin+.00132),(-.003,h+.0017),(.001,h+.0014),
            (.004,h-.0001),(.006,apron-.0055),(.009,apron-.010),
            (.021,apron-.016))])
    mesh.strips(paths,['fine','lead','film','lead','edge','edge','flank','well','seal'])


def frames(mesh, cy):
    """Separate apron fore and aft, return the folds onto the shoulders."""
    hot_joint(mesh,cy)
    for first,last,opening in ((DECK_START, DECK_SPLIT-.002, COVER),
                              (DECK_SPLIT+.002, DECK_END, GRILL)):
        a = (last-first)/2
        x = first+a
        u,w,h,r = opening
        rect = (x,cy,a,BOX_Y,.009)
        flange = mould(mesh, deck, rect,
                       ((0,-.018,None),(0,-.0032,'well'),
                        (-.001,-.001,'titanium'),(-.003,0,'edge')), n=7)
        edge = mould(mesh, deck, (u,cy,w,h,r),
                     ((.007,0,None),(.003,-.0017,'edge'),
                      (0,-.006,'titanium'),(-.001,-.011,'stain'),
                      (-.001,-.055,'vane')), n=7)
        # Mate the apron face to the first loop of the throat
        throat = [i-4*len(edge) for i in edge]
        mesh.join(flange, throat, 'titanium')
    # Heat shields over the outer and inner edge of each exhaust trunk.
    for s in (-1,1):
        y = cy+s*(BOX_Y-.001)
        run = seq(DECK_START+.004,DECK_END-.003,10)
        if s<0:
            run.reverse()
        mesh.skin([[(x,y,deck(x,y)+h) for x in run] for h in (-.015,-.21,-.29)],
                  ['stain','vane'])


def duct_path(cx,cy,sign,margin):
    """Two shallow ramped slots. The slot flares towards its aft wall."""
    a,b = .196+margin,.037+margin
    frame = round_rect(cx,cy,a,b,.006+margin)
    result = []
    for k,(x,y) in enumerate(frame):
        # Extra stations on the straight to allow for the curved wall.
        if k in (5,15):
            u,v = frame[k-1]
            result.extend((u+(x-u)*i/13,v) for i in range(1,13))
        result.append((x,y))
    for x,y in result:
        t = min(1.,max(0.,(x-cx+a)/(2*a)))
        w = .242 + .758*(t**1.72)
        yield x,cy+(y-cy)*w+sign*(1.-w)*.019,t


def covers(mesh,cy):
    """A dull removable fairing round the short ramped slots in the reference."""
    x,a,b,r = COVER
    dims = (x,cy,a,b,r)
    outline = mould(mesh, deck, dims, ((-.0005,-.019,None),(-.006,-.018,'well'),
                    (-.009,-.007,'stain'),(-.013,-.005,'edge')))
    split = mesh.row((x+sgn*(a-.013),cy,deck(x+sgn*(a-.013),cy)-.005) for sgn in (-1,1))
    for s in (-1,1):
        y = cy+s*.286
        previous = None
        for shift,h,slope,key in ((.006,-.005,0,None),(.003,-.0043,0,'edge'),
                                  (.0018,-.0053,0,'stainless'),(.0003,-.0082,0,'stain'),
                                  (0.,-.0086,.022,'darkhot')):
            path = [(i,j,deck(i,j)+h-t*t*slope) for i,j,t in duct_path(x-.004,y,s,shift)]
            row = mesh.row(path)
            if previous:
                mesh.join(previous,row,key)
            else:
                # Bridge the two halves of each annulus separately. All flat
                # points lie exactly on the same raked deck plane.
                if s==1:
                    top = outline[:10]
                    bottom = split[:]
                else:
                    top = split[::-1]
                    bottom = outline[10:]
                mesh.face(top + row[:22][::-1],'cap')
                mesh.face(bottom + row[22:][::-1],'cap')
                mesh.face([top[-1],bottom[0],row[22],row[21]],'cap')
                mesh.face([bottom[-1],top[0],row[0],row[-1]],'cap')
            previous = row
        mesh.face(previous,'darkhot')
        p = [(x-.186,cy+s*.513), (x-.156,cy+s*.472),
             (x+.117,cy+s*.451), (x+.196,cy+s*.501)]
        # The fairing over the slot is pressed, with a long radius on the
        # entry and two much tighter folds at the rear.
        rows = []
        for t,h in ((0,0),(.016,.004),(.056,.0074),(.152,.0091),(.48,.0101),
                    (.864,.0092),(.954,.0082),(.987,.0054),(.997,.002),(1.,0.)):
            row = []
            for k in (0,3):
                i,j = p[k]
                u,v = p[1 if k==0 else 2]
                i += (u-i)*t
                j += (v-j)*t
                row.append((i,j,deck(i,j)+h-.005))
            rows.append(row[::-s])
        mesh.skin(rows,['stain','edge','titanium','cap','cap','cap','edge','stain','well'])
        for n in (0,1):
            points = [r[n] for r in rows]
            mesh.face(mesh.row(points[::-1] if n==0 else points),'stain')



def rails(mesh,heads,s):
    """Sides of the recess continue past the hot grilles to meet the flap edge."""
    rng = Random(SEED+s*73)
    for cy in RAIL_CENTRES:
        def surface(x,y):
            return deck(x,y)+.014
        x0 = DECK_START+.001
        r = .015
        for x1 in (DECK_SPLIT-.003, RAIL_END):
            a = (x1-x0)*.5
            mould(mesh,surface,(x0+a,cy,a,.063,r),
                  ((0,-.264,None),(0,-.049,'vane'),(0,-.008,'stain'),
                   (-.002,-.003,'titanium'),(-.005,-.001,'titanium'),
                   (-.009,0.,'edge')), 'titanium')
            n = 4 if x1<46. else 8
            for k,u in enumerate(seq(x0+.045,x1-.055,n)):
                v=cy+rng.uniform(-.00136,.00136)
                if s<0 and cy>6 and x1>46 and k in (2,7):
                    lock_set(heads,u,v,offset(surface,.00026),
                             .0118,rng.random()*pi,'alo' if k==2 else 'screw','well','darkhot')
                else:
                    head(heads,u,v,offset(surface,.00018),rng.uniform(.0103,.0118),
                         rng.random()*pi, rng.choice(('stain','stainless','stainless','edge')))
            x0 = x1+.005


def aft_closure(mesh,cy):
    """Folded end and inner closure of the thin exhaust fence. Both faces
    fall into shade once the adjacent control has settled. Round the ends
    just enough to return some of the blue light from below.
    """
    a=RAIL_END
    b=cy-.063
    def ref(x,y):
        return deck(x,y)+.014
    # Develop the two little pressings flat. Wrap the short one on to the
    # end of the fence and the other into the hotter face beside the duct.
    for inside in (False,True):
        start = len(mesh.p)
        x = -.093 if inside else 0.
        wide = .082 if inside else .0472
        high = .099 if inside else .114
        z = -.124 if inside else -.135
        flat = lambda u,v:0.
        mould(mesh,flat,(x,z,wide,high,.0115),
              ((.004,-.0016,None),(.0035,.00057,'edge'),(.0016,.00143,'liner'),
               (-.0018,.00186,'stainless'),(-.004,.00232,'stain'),
               (-.0068,.0034,'liner')), 'liner',7)
        for j,u in enumerate((-.051,-.115,-.198) if inside else (-.053,-.211)):
            t = -.052 if inside else .001
            head(mesh,t,u,offset(flat,.00345),.0111,.447+1.54*j,
                 'pins' if j!=1 else 'stainless','darkhot','well',16)
        if inside:
            mould(mesh,flat,(-.125,-.119,.027,.067,.0245),
                   ((.003,.0039,None),(.0012,.00477,'stainless'),
                    (-.002,.0052,'edge'),(-.006,.00528,'links')), 'stain',5)
            mesh.p[start:]=[(a+u,b-h,ref(a+u,b-h)+v)
                            for u,v,h in mesh.p[start:]]
        else:
            mesh.p[start:]=[(a+h,cy+u,ref(a+h,cy+u)+v)
                            for u,v,h in mesh.p[start:]]
    # Outside edge of a sheet bent through a quarter turn.
    rows=[]
    for v in (-.252,-.248,-.245,-.044,-.039,-.036):
        arc=[]
        for t in seq(0.,-pi/2,12):
            x = a-.015+.017*cos(t)
            y = b+.015+.017*sin(t)
            arc.append((x,y,ref(x,y)+v))
        rows.append(arc[::-1])
    mesh.skin(rows,['links','edge','liner','edge','links'])


def apron_lap(mesh,at):
    """A shallow overlapping ferrule at the front of the hot fairing."""
    # 'at' unrolls the sheet onto the square-to-round transition.
    ring = seq(.477*pi,-.477*pi,72)
    paths = []
    for t,d in ((.016,.00036),(.023,.00158),(.033,.00191),
                (.089,.00182),(.096,.00168),(.102,.00122),(.107,.00038)):
        rows = []
        for u in ring:
            x,y,z = at(t,u)
            rows.append((x,y,z+d))
        paths.append(rows)
    mesh.skin(paths,['well','links','stain','links','darkhot','links'])
    # Heads on a constant station, continuing the six overhead fasteners.
    for y0 in (-.488,-.293,-.073,.073,.293,.488):
        u = math.asin(y0/BOX_Y)
        prev = None
        for r,d,key in ((.009,.00185,None),(.0078,.0023,'darkhot'),(.0064,.003,'links')):
            arc=[]
            for i in range(12):
                t = tau*i/12
                x,y,z = at(.059+r*cos(t)/.582,u+r*sin(t)/(.699*cos(u)))
                arc.append((x,y,z+d))
            row = mesh.row(arc)
            if prev:
                mesh.join(prev,row,key)
            prev = row
        mesh.face(prev,'links')


def shoulder(mesh, cy):
    """The upper skin changes from square to round just before the petal ring."""
    zc = -1.494-.032*(cy-ENGINES[0])
    half = BOX_Y
    # A gentle curve, with long shoulders at either edge falling onto the pipe.
    def at(t,u):
        c = math.cos(u)
        x = DECK_END-.004 + t*(46.870-DECK_END+.004)
        r = .699 + .008*t
        y = cy+(half*(1-t)+r*t)*math.sin(u)
        zp = deck(x,y)-.007
        return (x,y,(1-t)*zp+t*(zc+r*c))
    apron_lap(mesh,at)
    rows = []
    for t in (0,.019,.055,.13,.24,.39,.54,.68,.81,.895,.957,1.):
        rows.append([at(t,u) for u in seq(pi*.5,-pi*.5,64)])
    mesh.skin(rows, ['well','links']+['stain']*7+['links','vane'])
    for sign in (1,-1):
        rim = [row[0 if sign==1 else -1] for row in rows]
        if sign<0:
            rim.reverse()
        mesh.skin([rim,[(x,y,zc-.04) for x,y,z in rim]], 'stain')


def cowl_heads(mesh,cy,seed):
    rng = Random(seed)
    # Flush fasteners in distinct pitches for the surround and its cover.
    for s in (-1.,1.):
        if abs(cy+s*.634-5.60)<.15:
            for x in seq(44.704,45.252,4) + seq(45.375,46.242,6):
                y = cy+s*.634
                head(mesh,x,y,offset(deck,.00035),rng.uniform(.009,.011),rng.random()*pi,
                     rng.choice(('stain','screw','edge')))
        for j,y in enumerate(seq(-.465,.465,6)):
            cx,dy = COVER[0]+s*.222,cy+y
            if (s>0 and j==2) or (s<0 and j==5):
                lock_set(mesh,cx,dy,offset(deck,-.0048),.009,rng.random()*pi,
                         'stainless' if s>0 else 'edge','groove','stain')
            else:
                head(mesh,cx,dy,offset(deck,-.0046),rng.uniform(.0082,.0092),
                     rng.random()*pi, rng.choice(('stain','stainless','edge')))
    for x in (45.365,46.256):
        for y in (-.473,-.293,-.082,.082,.293,.473):
            head(mesh,x,cy+y,offset(deck,.0004),.0081,rng.random()*pi,'edge')


def darken_tongues(ob,m):
    """Pressure vanes are satin inside the mouth and burnished along the fold."""
    data = ob.data
    idx = len(data.materials)
    for k in ('vane','cross','well'):
        data.materials.append(m[k])
    for f in data.polygons:
        x,_,z = f.center
        if 45.373<x<46.255 and z>-.855:
            # The bevel and raked face both belong to the vane. The
            # top of the recessed shutter itself stays dark.
            is_cascade = all(data.vertices[i].groups for i in f.vertices)
            if is_cascade:
                f.material_index = idx + int(f.material_index==6)
            else:
                f.material_index = idx+2


def settle_pins(pair, m):
    """The factory discs sat about seven mm above the flat leaves. Keep
    their centres and seat them on the turned washers of petal_folds()."""
    me = pair.data
    index = len(me.materials)
    me.materials.append(m['links'])
    me.materials.append(m['pins'])
    for f in me.polygons:
        x,y,z = f.center
        if x<46.707:
            continue
        if f.material_index==1:
            f.material_index=index
        if len(f.vertices)!=10 or abs(x-47.556)>.0002:
            continue
        f.material_index=index+1
        cy = min(ENGINES,key=lambda q: abs(abs(y)-q))
        cz = -1.494-.032*(cy-ENGINES[0])
        y0 = math.copysign(cy,y)
        for i in f.vertices:
            vert = me.vertices[i]
            radial = Vector((0,vert.co.y-y0,vert.co.z-cz)).normalized()
            vert.co -= .0045*radial
    me.update()


def petal_folds(mesh,cy):
    """Return the thin upper ribs of all twenty leaves to their backing sheet."""
    zc = -1.494-.032*(cy-ENGINES[0])
    for i in range(N_PETALS):
        angle = tau*i/N_PETALS
        def at(x,r,f):
            t = angle+pi*f/N_PETALS
            return (x,cy+r*cos(t), zc+r*sin(t))
        # Fold down to the skin, keeping all three original rib stations.
        rows = []
        for x,r,w,b in ((46.76,.707,.148,.69), (47.037,.718,.148,.666),
                        (47.038,.718,.073,.666),(47.422,.641,.073,.609)):
            rows.append([at(x,R,W) for W,R in ((-w,b),(-w,r-.00012),(w,r-.00012),(w,b))])
        for j in (0,2):
            mesh.skin([r[j:j+2] for r in rows],'darkhot',False)
        mesh.face(mesh.row(rows[-1][::-1]),'stain')
        mesh.face(mesh.row(rows[0]),'stain')
        # Slightly heat-darkened seats for the paired outer fasteners.
        for t in (-.66,.66):
            loops = []
            for w,h in ((.0164,.603),(.0151,.6067),(.011,.60825)):
                row = []
                for a in range(12):
                    u = tau*a/12
                    dx = w*sin(u)
                    offset = w*cos(u)*20/(pi*h)
                    row.append(at(47.556+dx,h-.2124*dx,t+offset))
                loops.append(row)
            mesh.skin(loops,['darkhot','links'],False,True)
        # Flutes either side of the narrower part of the link.
        for s in (-1.,1.):
            lip = [at(47.021,.7166,s*.146),at(47.039,.7158,s*.146),
                   at(47.070,.709,s*.073),at(47.039,.7175,s*.073)]
            mesh.face(mesh.row(lip[::int(s)]),'links')
            sidewall = [lip[1],lip[2],at(47.07,.678,s*.073),at(47.039,.679,s*.146)]
            mesh.face(mesh.row(sidewall[::int(s)]),'darkhot')
        # Pinned heel of the actuator and a smaller stop towards the tail.
        for x,radius,size,slope in ((46.961,.71498,.0122,.0397),
                                    (47.346,.6562,.0096,-.2)):
            n = 12
            prev = None
            for q,h,key in ((1.25,-.001,None),(1.1,.0031,'darkhot'),
                            (.76,.006,'stainless'),(.56,.0065,'stain')):
                shaft = mesh.row(at(x+size*q*sin(t), radius+h+slope*size*q*sin(t),
                                    size*q*cos(t)*20/(radius*pi)) for t in
                                 (tau*j/n for j in range(n)))
                if prev:
                    mesh.join(prev,shaft,key)
                prev = shaft
            mesh.face(shaft,'well')


def heat_back(ob,m):
    """Three weak, spreading deposits aft of the hot slots."""
    data = ob.data
    temp = data.attributes.new('WING_temper','FLOAT','POINT')
    for v in data.vertices:
        x,y,z = v.co
        if x<DECK_END-.0041:
            continue
        d = x-DECK_END
        deposit = 0.
        # The inner and outer trunks have different wear on each side.
        station = abs(y) if y<0 else sum(ENGINES)-y
        for cy,dy,width,amount in SOOT_STREAKS:
            u = (station-cy-dy-d*(.056+dy*.14))/(width+.138*d)
            if abs(u)<3:
                deposit += amount*math.exp(-u*u)*min(1.,.4+10*d)*max(.04,1.-1.75*d)
        temp.data[v.index].value = deposit if y<0 else deposit*.78
    if 'exhaust' not in m:
        mat = m['exhaust'] = metal('593 shoulder','#28282B','#41403D',.564,.63)
        hot_finish(mat)
        t = mat.node_tree
        patina = t.nodes.get('Color Ramp')
        p = t.nodes.get('Principled BSDF')
        attr = t.nodes.new('ShaderNodeAttribute')
        attr.attribute_name = 'WING_temper'
        attr.location = (-276,708)
        mix = t.nodes.new('ShaderNodeMixRGB')
        mix.location = (20,566)
        mix.inputs[2].default_value = shared._linear('#201D1C')
        t.links.new(attr.outputs['Fac'],mix.inputs[0])
        t.links.new(patina.outputs[0],mix.inputs[1])
        t.links.new(mix.outputs[0],p.inputs['Base Color'])
    for slot in ob.material_slots:
        if slot.material==m['stain']:
            slot.material=m['exhaust']


def stain_deck(ob):
    """Map both upper cowls at aircraft stations with the same grain scale."""
    me = ob.data
    p = np.empty((len(me.vertices),3),np.float32)
    me.vertices.foreach_get('co',p.ravel())
    # Keep wear around the same screw stations. Swap cassettes on the
    # starboard pair so no two outer cowls have identical polished patches.
    p[:,1] = np.where(p[:,1]<0,-p[:,1],sum(ENGINES)-p[:,1])
    uv = (p[:,:2]-np.float32(HOT_XY))/(np.float32(HOT_SIZE)*HOT_STEP)
    idx = np.empty(len(me.loops),np.int32)
    me.loops.foreach_get('vertex_index',idx)
    layer = me.uv_layers.new(name='WING_Casing',do_init=False)
    layer.data.foreach_set('uv',uv[idx].ravel())


def mill_mark(X,Y,dirt,dull,x,y,slope,bow,a,b,opacity,polish):
    """Evaluate the curled scratch only over the few affected texels."""
    r = 3.75*a
    w = 3.75*b + abs(slope)*r + abs(bow)*r*r
    col = slice(*X[0].searchsorted([x-r,x+r]))
    row = slice(*Y[:,0].searchsorted([y-w,y+w]))
    u = X[:,col]-x
    v = Y[row,:]-y-slope*u+bow*u*u
    line = softly(u,a)*softly(v,b)
    dirt[row,col] -= opacity*line
    dull[row,col] -= polish*line


def temper_map(X,Y,noise,data):
    """Dressing of the hot end at actual blade and screw stations.
    Dirt, dulling and thin oxide are independent. The slots trail off
    across the join and so do a few scratches on the removable fairing.
    """
    dirt,dull,oxide = (data[:,:,k] for k in range(3))
    random = np.random.default_rng(SEED+454)
    # Fourteen local hot cells out of 72 on the nearer cassette. Some
    # neighbours share an oxide colour on one side of their common divider.
    warm = ((1,4),(1,5),(2,5),(5,1),(6,1),(6,2),(6,4),(7,4))
    blue = ((2,2),(3,2),(3,3),(4,3),(7,6),(8,6))
    for cy in ENGINES:
        # The reverser bed is recessed. At each welded joint the thin film
        # deepens, leaving the lip of the folded vane lighter in places.
        x,y = X-GRILL[0], Y-cy
        iy,ix=np.nonzero(np.abs(y)<.564)[0],np.nonzero(np.abs(x)<.416)[1]
        region=np.s_[iy[0]:iy[-1]+1,ix[0]:ix[-1]+1]
        u,v=x[:,ix],y[iy,:]
        grain=noise[region]
        heat=oxide[region]
        soot=dirt[region]
        matte=dull[region]
        edge=smooth((.415-np.abs(u))/.027)*smooth((.556-np.abs(v))/.028)
        for j in range(9):
            dx=u-(j-4)*.089+.016
            land=softly(dx,.046)*edge
            soot += land*random.uniform(-.105,.176)
            heat += land*random.uniform(-.127,.103)
            matte += land*random.uniform(-.224,.142)
            for k in range(8):
                dv=v-(k-3.5)*.151
                t=softly(dx+.011*np.cos(v*12.),.052)*softly(dv,.102)*edge
                stain=t*(.95+.11*grain+.24*np.cos(96*dv+11*dx))
                colour= .68 if (j,k) in warm else (-.65 if (j,k) in blue else random.uniform(-.15,.2))
                heat += colour*stain
                matte += random.uniform(-.164,.175)*stain
                soot += random.uniform(-.156,.157)*stain
        for k in range(-3,4):
            line=softly(v-k*.151-.006,.024)*edge
            soot += line*(.106+random.uniform(-.033,.102))
            matte += .094*line
            heat -= .079*line
        # Around the pressure cover the pressing is rubbed more at the rear.
        # Offset arcs over the rear turn-locks and blade-like ramps.
        x=X-COVER[0]
        area=smooth((.29-np.abs(x))/.028)*smooth((.565-np.abs(y))/.026)
        oxide += area*(.151*np.sin(x*8-y*4)+(.061 if cy>5 else -.279))
        dirt += area*(.07*np.cos(x*7.+y*16+cy)+(.021 if cy>5 else .105))
        for dy in (-.286,.286):
            side=math.copysign(1,dy)
            u,v=x-.185,y-dy
            r = np.hypot(u*.93,v+.019)
            ring=softly(r-.103,.012)+.61*softly(r-.083,.004)
            tone=softly(v,.141)*softly(u,.234)
            heat_band=ring*area*tone
            oxide += .166*heat_band
            dull -= .184*heat_band
            dirt -= .064*heat_band
            # Two raised pressed ribs flank the pair of inlets. Blue near
            # the feet, tan near the rear, and rubbed steel at the corners.
            span=y-side*(.469-.062*x)
            bluing=softly(span,.056)*softly(x-.02,.17)
            oxide -= bluing*(.38+.081*noise)
            dirt += bluing*.106
            dull -= .24*softly(span,.019)*area
        # Handled edges, especially on the near rail. A burnished patch
        # which dies into the duller centre with no repeating scratch stamp.
        for sign in (-1,1):
            v = y-sign*.634
            for j,xc in enumerate(seq(44.70,46.51,12)):
                if j in (1,5,9):
                    continue
                d=X-xc
                b=softly(v-.011*np.cos(17*d+cy),random.uniform(.038,.079))*softly(d,.098)
                oxide += b*random.uniform(-.32,.41)
                dull += b*random.uniform(-.311,.221)
                dirt += b*random.uniform(-.14,.20)
            for j in range(18):
                xc = random.uniform(44.72,46.55)
                w = random.uniform(-.05,.046)
                s = random.uniform(-.74,.52)
                mill_mark(X,Y,dirt,dull,xc,cy+sign*.634+w,s,.611,
                          random.uniform(.018,.061),random.uniform(.0015,.0045),.19,.34)
    for cy,dy,width,amount in SOOT_STREAKS:
        # Narrow baked-on trace with feathering, breaking up as it reaches
        # the grille, and a broader, much weaker blue-grey band around it.
        u=X-45.161
        v=Y-cy-.286*math.copysign(1,dy)
        t=smooth((u+.041)/.089)*smooth((.331-u)/.15)
        v=v-.121*u*math.copysign(1,dy)-.0022*noise
        deposit=(.82+.19*noise)*t*amount
        mask=deposit*softly(v,.036+.26*np.clip(u,0,.246))
        dirt += .309*mask
        dull += .32*mask
        oxide -= .32*mask
        for j in range(4):
            l=random.uniform(.071,.249)
            tail = deposit*softly(v+random.uniform(-.042,.041)-u*random.uniform(-.041,.083),
                                 random.uniform(.004,.014))*softly(u-.026,l)
            dirt += .217*tail
            dull += .278*tail


def ground_metal(mats):
    """Heat-tinted areas near the apertures. Tool marks follow the edges of
    each removable cover. Ground strokes stop short of the fixed surround.
    """
    nx,ny = HOT_SIZE
    rand = np.random.default_rng(SEED+813)
    X = HOT_XY[0]+(np.arange(nx,dtype=np.float32)[None,:]+.5)*HOT_STEP
    Y = HOT_XY[1]+(np.arange(ny,dtype=np.float32)[:,None]+.5)*HOT_STEP
    noise = rand.standard_normal((ny,nx),dtype=np.float32)
    data = np.ones((ny,nx,4),np.float32)
    dirt, dull, oxide = (data[:,:,i] for i in range(3))
    dirt[:],dull[:],oxide[:] = .473+.028*noise,.554+.075*noise,.42
    for cy in ENGINES:
        y = Y-cy
        area = (np.abs(y)<.699)
        # Fine axial brushing, with interrupted marks from a fitter's tool.
        warp = .0023*np.sin(X*18.+cy)+.001*np.sin(35*X)
        brush = np.cos(760*(Y+warp))*.4+np.sin(491*Y-4.*X)*.6
        shine = (.12+.06*noise)*brush
        dull -= shine*area
        dirt -= shine*.29*area
        for x0,a,b,r in (COVER,GRILL):
            x = X-x0
            u,v = np.abs(x)-a+r,np.abs(y)-b+r
            d = np.hypot(np.maximum(u,0),np.maximum(v,0))+np.minimum(0,np.maximum(u,v))-r
            wear = softly(d-.013,.011)*(.87+.24*np.sin(X*12+Y*18))
            dirt -= .12*wear
            dull -= .24*wear
            oxide += .15*softly(d-.022,.031)
        for side in (1,-1):
            dy = y-side*.287
            # Thin oxide film on the ramp, and a less coloured rubbed rim.
            heat = softly(X-COVER[0]-.127,.168)*softly(dy,.115)
            oxide += heat*(.69+.088*noise)
            dirt += .081*heat
            for k in range(21):
                xc = rand.uniform(44.70,45.268)
                yc = side*rand.uniform(.429,.554)
                s = rand.uniform(-.53,.36)
                mill_mark(X,Y,dirt,dull,xc,cy+yc,s,-1.91,
                          rand.uniform(.024,.094),rand.uniform(.001,.0039),.195,.327)
            # Circular tool lands where the captive screws turn in the cover.
            for v0 in seq(-.465,.465,6):
                r = np.hypot(X-COVER[0]-side*.222, y-v0)
                worn = softly(r-.014,.004)*(.82+.33*noise)
                dirt += .11*softly(r,.022)-.132*worn
                dull -= .28*worn
    for cy,dy,width,amount in SOOT_STREAKS:
        dx = X-45.145
        y = Y-cy-.286*math.copysign(1,dy)
        spread = width*(.63+.83*smooth(dx/.16))
        deposit = amount*softly(dx-.133,.145)*softly(y-dx*.041,spread)
        dirt += deposit*(.43+.041*noise)
        dull += deposit*.209
        oxide -= deposit*.476
    temper_map(X,Y,noise,data)
    image = pack_image('Cowling',np.clip(data,.001,1.))
    for key in ('titanium','cap','vane','cross'):
        blade = key in ('vane','cross')
        t = mats[key].node_tree
        p = t.nodes.get('Principled BSDF')
        paint = p.inputs['Base Color'].links[0].from_socket
        co = t.nodes.new('ShaderNodeUVMap')
        co.uv_map='WING_Casing'
        co.location=(-1230,849)
        im = t.nodes.new('ShaderNodeTexImage')
        im.image = image
        im.extension='EXTEND'
        im.location=(-1028,849)
        t.links.new(co.outputs[0],im.inputs['Vector'])
        sep = t.nodes.new('ShaderNodeSeparateColor')
        sep.location=(-688,849)
        t.links.new(im.outputs[0],sep.inputs[0])
        value = t.nodes.new('ShaderNodeMapRange')
        value.location=(-472,800)
        value.inputs['To Min'].default_value=1.91
        value.inputs['To Max'].default_value=.11
        t.links.new(sep.outputs[0],value.inputs[0])
        mix = t.nodes.new('ShaderNodeMixRGB')
        mix.location=(-179,681)
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1.
        t.links.new(paint,mix.inputs[1])
        t.links.new(value.outputs[0],mix.inputs[2])
        hue = t.nodes.new('ShaderNodeValToRGB')
        hue.location=(-373,1114)
        a,b = hue.color_ramp.elements
        a.color,b.color = (.535,.764,1.276,1.),(1.311,.992,.575,1.)
        neutral = hue.color_ramp.elements.new(.484)
        neutral.color = (.931,.940,.997,1.)
        t.links.new(sep.outputs[2],hue.inputs[0])
        col = t.nodes.new('ShaderNodeMixRGB')
        col.location=(22,845)
        col.blend_type='MULTIPLY'
        col.inputs[0].default_value=.81 if blade else .826
        t.links.new(mix.outputs[0],col.inputs[1])
        t.links.new(hue.outputs[0],col.inputs[2])
        t.links.new(col.outputs[0],p.inputs['Base Color'])
        gloss = next(n for n in t.nodes if n.type=='MAP_RANGE' and n!=value)
        t.links.new(sep.outputs[1],gloss.inputs[0])
        gloss.inputs['To Min'].default_value=.311 if blade else .266
        gloss.inputs['To Max'].default_value=.75 if blade else .714


def engines(col,m,side,s):
    pair = base.part(side+'OlympusPair')
    for slot in pair.material_slots:
        k = slot.material.name.split('.')[-1]
        if k=='steel':
            slot.material = m['stainless']
        if k=='scorch':
            slot.material = m['stain']
    bed_cascades(side)
    darken_tongues(pair,m)
    settle_pins(pair,m)
    rest_coords(pair.data)
    stain_deck(pair)
    plates,heads = Panels(s),Panels(s)
    fillets, petal = Panels(s), Panels(s)
    for idx,y in enumerate(ENGINES):
        frames(plates,y)
        belly_frame(plates,y)
        covers(plates,y)
        shoulder(fillets,y)
        petal_folds(petal,y)
        cowl_heads(heads,y,SEED+idx+2*s)
    rails(plates,heads,s)
    if s<0:
        aft_closure(plates,RAIL_CENTRES[1])
    stain_deck(plates.make(col,'Aprons',m))
    heat_back(fillets.make(col,'Heat shields',m),m)
    petal.make(col,'Nozzle links',m)
    heads.make(col,'Apron fittings',m)


def intake_sides(col, s, m):
    """Cold side of the outer trunk. The small dark divided panel on the
    Gando photograph is interpreted as a vent. No auxiliary door opening.
    Draw in x, -z, y before mirroring the whole cheek.
    """
    rng = Random(SEED-53*s)
    sheet = Panels(s)
    side = lambda x,v: INLET_SKIN
    cx,cy,w,h,r = INLET_OUTLINE
    mould(sheet,side,INLET_OUTLINE,((.018,.0002,None),(.011,.0011,'satin'),
          (.005,.0016,'lead'),(0,.0017,'primer'),(-.007,.00285,'film')), 'tape')
    a,b = VENT_SIZE
    mould(sheet,side,(cx+.029,cy,a,b,.012),((.018,.003,None),
          (.009,.008,'lead'),(.001,.009,'edge'),(0,.004,'well')), 'well')
    for dh in (-.075,0,.075):
        rule(sheet,offset(side,.010),(cx+.034-a,cy+dh),(cx+.024+a,cy+dh),.014,'primer')
    for du in (-.065,.071):
        rule(sheet,offset(side,.011),(cx+.029+du,cy-b),(cx+.029+du,cy+b),.015,'flank')
    for i in (-1,1):
        for j in (-1,1):
            head(sheet,cx+i*(w-.034),cy+j*(h-.036),offset(side,.0031),
                 .013,rng.random()*pi,'lead')
    for x,y0,y1 in ((36.607,1.123,2.187),(37.609,1.109,2.242),(39.277,1.119,2.196)):
        rule(sheet,offset(side,.001),(x,y0),(x,y1),.009,'wear')
    rule(sheet,offset(side,.002),(36.607,2.156),(39.350,2.158),.009,'lead')
    rule(sheet,offset(side,.003),(35.20,1.109),(39.496,1.119),.018,'primer')
    rule(sheet,offset(side,.002),(36.573,2.201),(39.518,2.223),.017,'satin')
    for x in seq(36.694,39.330,15):
        head(sheet,x,2.189,offset(side,.0033),.009,rng.random()*pi,'satin','wear',None,8)
    sheet.p = [(x,v,-u) for x,u,v in sheet.p]
    sheet.make(col,'Intake side',m)


def smooth(t):
    t = np.clip(t,0.,1.)
    return t*t*(3.-2.*t)


def softly(x,r=1.):
    return np.exp(-np.square(x/r))


def plate_stations():
    for y in PLATE_ROWS:
        for j in range(16,25):
            x = PLATE_ORIGIN + j*PLATE_PITCH
            if x>base.wing_le(y)+1.1:
                yield x,y, (.147 if j%3==0 else .110)


class Paint:
    """Flat patterns for one roll of metal. R = soil, G = dulling, B = relief.
    A single packed non-colour image instead of separate overlaid decals.
    All indexing and painting is done once here, before animation.
    """
    def __init__(self):
        self.rng = np.random.default_rng(SEED)
        nx,ny = MAP_SIZE
        self.x = MAP_ORIGIN[0]+(np.arange(nx,dtype=np.float32)+.5)*TEXEL
        self.y = MAP_ORIGIN[1]+(np.arange(ny,dtype=np.float32)+.5)*TEXEL
        self.planes = np.empty((3,ny,nx),np.float32)
        self.planes[:] = np.float32(CLEAN)[:,None,None]
        self.fleck = self.rng.standard_normal((ny,nx), dtype=np.float32)

    def rect(self,x0,y0,x1,y1):
        ix = slice(*self.x.searchsorted([x0,x1]))
        iy = slice(*self.y.searchsorted([y0,y1]))
        return (self.x[None,ix],self.y[iy,None],*self.planes[:,iy,ix],self.fleck[iy,ix])

    def patch(self,x,y,a,b):
        return self.rect(x-a,y-b,x+a,y+b)

    def roll(self,px,py):
        """Smooth zero-mean value noise in metres; independent grain each pass."""
        def lookup(n,step):
            v = np.arange(n,dtype=np.float32)*TEXEL/step
            i = v.astype(np.int32)
            return i, smooth(v-i.astype(np.float32))
        u,v = lookup(MAP_SIZE[0],px)
        i,j = lookup(MAP_SIZE[1],py)
        coarse = self.rng.standard_normal((i[-1]+2,u[-1]+2), dtype=np.float32)
        middle = coarse[:,u]*(1-v[None,:])+coarse[:,u+1]*v[None,:]
        return middle[i,:]*(1-j[:,None])+middle[i+1,:]*j[:,None]

    def skin(self):
        """Long polishing passes, variations in age, oil-canning between fasteners."""
        C,G,H = self.planes
        # Gently vary the gloss much more than the colour.
        C += self.fleck*.005
        for a,b,dc,dg,dh in ((.91,.68,.026,.090,.121),
                             (.32,.36,.018,.061,.098),
                             (.139,.051,.011,.029,.009),
                             (.045,.019,.006,.013,.003)):
            n = self.roll(a,b)
            C += dc*n
            G += dg*n
            H += dh*n
        for y in WING_JOINS:
            X,Y,c,g,h,f = self.rect(35.70,y-.19,HINGE,y+.19)
            Y = Y-y
            wash = softly(Y,.069)*(.73+.19*np.sin(X*6+.71)+.106*f)
            c += .036*wash + .021*softly(Y,.012)
            g += .165*wash
            h -= .151*softly(Y,.036)
        for x in SKIN_X:
            X,Y,c,g,h,f = self.rect(x-.2,1.2,x+.2,11.)
            amp = .57+.36*np.sin(Y*9.+x)+.094*f
            c += .025*softly(X-x,.043)*amp
            g += .083*softly(X-x,.078)*amp
            h -= .16*softly(X-x,.028)
        # Lightly chalked film aft of the front doubler.
        X,Y,c,g,h,f = self.rect(39.4,7.95,44.63,10.75)
        c += .048*(X>40.05)*(X<43.28)*(Y>8.04)
        g += .049*(X>40.05)*(X<43.28)*(Y>8.04)
        # Removable polished lip, two less buffed replacements.
        X,Y,c,g,h,f = self.rect(35.7,7.,47.2,12.8)
        leading = np.array([base.wing_le(float(y)) for y in Y[:,0]],np.float32)[:,None]
        d = X-leading
        lip = smooth((.578-d)/.012)
        c -= .021*lip
        g -= .123*lip
        c += (.126+.028*f)*softly(d-.575,.021)
        h -= .158*softly(d-.575,.041)
        for y0 in (9.68,10.28,10.88,11.41,11.87,12.27,12.60):
            band = softly(Y-y0,.017)*lip
            c += band*(.105+.034*f)
            g += .117*band
            h -= .182*band
        for y0,y1 in PATCHED_LIPS:
            replacement = lip*((Y>y0)&(Y<y1))
            c += .132*replacement
            g += .328*replacement
        # A faintly flatter strip over each actuator housing.
        X,Y,c,g,h,f = self.rect(42.75,3.5,44.637,7.72)
        for cy in ENGINES:
            near = softly(Y-cy,.68)*smooth((X-42.75)/1.9)
            c += near*(.058+.011*f)
            g += near*.118
            h -= .062*near

    def plates(self):
        """Rings warmed at the rim, not an even decal of grime on every lid."""
        rand = self.rng
        for x,y,r in plate_stations():
            X,Y,c,g,h,f = self.patch(x,y,.48,.36)
            dx,dy = X-x,Y-y
            d = np.hypot(dx,dy)-r+.002
            band = softly(d,.014)
            edge = .65+.3*np.sin(16.*dy+10.*dx+x)+.11*f
            colour = rand.uniform(-.045,.101)
            c += band*edge*rand.uniform(.124,.227) + colour*smooth(-d/.011)
            g += band*.1+rand.uniform(-.091,.093)*smooth(-d/.004)
            h -= softly(d,.023)*.134
            h += rand.uniform(-.044,.05)*softly(d,.051)
            if r>.135:
                for a in range(8):
                    bx,by = .124*cos(a*pi/4), .124*sin(a*pi/4)
                    dimple = softly(dx-bx,.018)*softly(dy-by,.018)
                    c += rand.uniform(.052,.178)*dimple
                    h -= .055*dimple
        for x,y,r in POLISHED:
            X,Y,c,g,h,f = self.patch(x,y,.305,.32)
            rr = np.hypot(Y-y,X-x)
            band = softly(rr-r+.003,.033)
            strokes = np.sin(rr*723.+.01*f)
            buff = band*(.74+.22*np.cos(25*(X-x))+strokes*.137)
            c -= .044*buff
            g -= (.312 if r>.14 else .24)*buff
            h += .025*strokes*band
        # Shadow of an earlier mask around the outboard inspection plate.
        X,Y,c,g,h,f = self.patch(42.663,8.433,.46,.34)
        X,Y = X-42.663,Y-8.433
        u = np.abs(X+.006*Y)-.255
        v = np.abs(Y-.006*X)-.181
        d = np.hypot(np.maximum(u,0),np.maximum(v,0))+np.minimum(0,np.maximum(u,v))-.044
        mask = softly(d+.0015*f,.011)*np.clip(.66+.28*np.sin(Y*18+X*17)+.14*f,0,1)
        c += .226*mask - .036*smooth(-d/.016)
        g += .31*mask

    def walkway(self):
        for x,y,a in SOLE:
            X,Y,c,g,h,f = self.patch(x,y,.25,.25)
            dx = (X-x)*cos(a)+(Y-y)*sin(a)
            dy = (Y-y)*cos(a)-(X-x)*sin(a)
            d = np.hypot(dx/.107,dy/.059)
            rub = (.66*softly(d) + .31*softly(d-.81,.24))*np.maximum(0.,.78+.24*f)
            rub *= (1+.18*np.cos(dy*442+7*dx))
            c += .126*rub
            g += .165*rub

    def streak(self,x,y,length,drift,width,dark):
        """A narrow, contaminated core and weaker fans broken into hairlines."""
        X,Y,c,g,h,f = self.rect(x-.035,y-.22,x+length+.04,y+.22)
        t = np.clip((X-x)/length,0.,1.)
        k = Y-y-t*(drift+.0061*np.sin(4.*t))
        k = k+.0035*np.sin(27*t+y)*t*t+.0014*f
        stop = smooth((X-x+.018)/.028)*smooth((1.-t)*5.2)
        width = width*(.22+t*1.17)
        amount = .53*softly(k,width*1.54)+.47*softly(k,width*.46)
        for i in range(7):
            centre = self.rng.uniform(-1.18,1.18)*width
            amount += self.rng.uniform(.083,.26)*softly(k-centre,self.rng.uniform(.002,.007))
        # Uneven wetting and a short, spreading footprint at the source.
        trail = .81 + .17*np.cos(12*t+4*y) + .083*np.cos(38*t+3*x)
        pulse = .48*softly(t-.045,.111)*softly(k,.018)
        fade = (amount*trail+pulse)*stop*(1.-.75*t)*(.95+.161*f)
        c += fade*dark
        g += fade*.175

    def wiped_faces(self):
        # Faint broad strokes where the outboard controls were wiped down.
        for x,y,a,b,angle in ((45.47,7.302,.61,.17,.113),(45.94,8.099,.51,.15,-.029),
                            (45.087,8.69,.356,.119,-.174),(46.194,9.43,.62,.242,.052),
                            (45.443,10.892,.81,.161,.081),(44.135,8.666,.411,.174,.052)):
            X,Y,c,g,h,f = self.patch(x,y,a*1.6,b*2.33)
            u = (X-x)*cos(angle)+(Y-y)*sin(angle)
            v = (Y-y)*cos(angle)-(X-x)*sin(angle)
            sweep = v-.066*(u/a)**2
            stroke = softly(u,a*.72)*softly(sweep,b*.84)
            # Buff along a short arc, broken in places where the rag lifts.
            grit = (.69+.08*f+.057*np.sin(287*sweep+.5*u)
                    +.083*np.sin(133*sweep+u))
            c += .093*stroke*grit
            g -= .189*stroke*grit
        # Wind-driven soil leaving the access cut-outs.
        for x,y,l,d in ((44.71,7.068,.63,.05),(44.699,8.346,.427,.032),
                        (44.704,8.406,.787,.012),(44.699,10.681,.336,-.009),
                        (46.46,8.324,.34,-.027),(46.39,10.627,.19,.008)):
            self.streak(x,y,l,d,.049,.149)

    def streaks(self):
        for x,y,a,s in PANEL_ENDS:
            self.streak(x,y,a-x,s,.056,.314)
        for x,y,l,s in DRAINS:
            self.streak(x,y,l,s,.038,.348)

    def abrasions(self):
        """Short, local marks. The hand sweeps a rag in arcs at the exposed
        turn-locks. The pale remains of the earlier mask intersect the old rub.
        """
        rand = np.random.default_rng(SEED+91)
        for x,y,r in POLISHED:
            X,Y,c,g,h,f = self.patch(x,y,.36,.36)
            dx,dy = X-x,Y-y
            rr = np.hypot(dx,dy)
            for start in (-2.52, .84, 1.76):
                offx,offy=rand.uniform(-.048,.048,2)
                u,v = dx-offx,dy-offy
                rx = np.hypot(u,v)
                favoured = u*cos(start)+v*sin(start)
                wiped = smooth((favoured-.07)/.128)
                for i in range(7):
                    s = rand.uniform(.0019,.0065)
                    line = softly(rx-r-rand.uniform(.008,.093),s)
                    pressure = wiped*line*np.clip(.873+.25*f,0.,1.)
                    c += rand.uniform(-.038,.167)*pressure
                    g += rand.uniform(-.26,.13)*pressure
                    h -= .023*pressure
            # A few nicks from the quarter-turn tool at the centre.
            soil = softly(rr-.018,.014)*(.91+.19*f)
            c += .109*soil
            g += .17*soil
            for i in range(4):
                theta = rand.uniform(-pi,pi)
                u = dx*cos(theta)+dy*sin(theta)
                v = dy*cos(theta)-dx*sin(theta)
                scar = softly(v-.008,.0036)*softly(u-.024,.026)
                c += .225*scar
                h -= .064*scar
        # Leading edge erosion clustered at the removable panel returns.
        # Flakes are on the shoulder, where they break the grazing sheen.
        edge_rng = np.random.default_rng(SEED+590)
        for yc,n in ((9.686,4),(10.263,3),(10.962,5),(11.383,2),
                     (11.464,4),(11.689,4),(12.674,3),(12.725,3)):
            for j in range(n):
                y = yc+edge_rng.normal()*.011
                x = base.wing_le(y)+edge_rng.uniform(.404,.563)
                X,Y,c,g,h,f = self.patch(x,y,.039,.031)
                a,b = edge_rng.uniform(.0042,.0091),edge_rng.uniform(.0039,.0062)
                r = np.hypot((X-x-.85*(Y-y))/a,(Y-y)/b)
                fleck = smooth((1.18-r+.21*f)*1.96)
                c += fleck*edge_rng.uniform(.52,.88)
                h -= .27*fleck
                g -= .124*fleck
        # Slight lacquer loss in a few places on the trailing joints.
        for y0,d,a in EDGE_NICKS:
            X,Y,c,g,h,f = self.patch(base.wing_te(y0)-d,y0,.17,.13)
            u,v = X-base.wing_te(y0)+d,Y-y0
            marks = np.zeros(c.shape,dtype=np.float32)
            for i in range(11):
                offx,offy = rand.normal(size=2)*(.03,.013)
                mark = softly(u-offx,rand.uniform(.003,.021))
                mark = mark*softly(v-offy+a*u,rand.uniform(.0028,.009))
                marks += mark*rand.uniform(.09,.311)
            lost = marks*smooth(.69+.28*f)
            c += lost*2.13
            h -= .44*lost
            g += .51*lost

    def controls(self):
        """The skin rounds off a very little before the hinge and the split."""
        X,Y,c,g,h,f = self.rect(44.03,1.3,47.18,12.78)
        chord = np.array([base.wing_te(float(y)) for y in Y[:,0]],np.float32)[:,None]
        aft = chord-X
        u = X-HINGE
        activity = np.clip(.64+.228*np.cos(Y*16.)+.118*f,.18,.94)
        c += activity*(.128*softly(u,.071)+.11*softly(u,.017))
        g += .154*softly(u,.10)
        h -= (.128+.051*np.cos(Y*7.4))*softly(u,.036)
        # Shallow ripples left by drawing the spar skin against its fasteners.
        # This patch interrupts the specular line above the exhaust recess.
        ripples = (.44*np.sin(47.*Y-.9*X)+.31*np.sin(19.*Y)+.19*np.cos(77.*Y+X))
        h += .072*ripples*softly(u+.076,.071)
        # A slightly yellower replacement skin and a different batch of paint.
        for j,(a,b) in enumerate(base.ELEVON_Y):
            middle = (a+b)/2.
            zone = (Y>=a)&(Y<=b)&(X>HINGE)
            c += zone*(.033 if j==1 else .057)
            g += zone*(.023 if j==1 else -.015)
            c += zone*(Y>middle)*(.039 if j==1 else -.043)
            g += zone*(Y>middle)*.069
            # The reflected image of the sky steps at the rear spar.
            line = aft-TRIM_DEPTH
            c += zone*(.032*smooth(-line/.016)+activity*.081*softly(line,.027))
            g += zone*activity*.099*softly(line,.058)
            h -= zone*.131*softly(line,.027)
            h += zone*.14*softly(aft-.036,.033)
            for yy in (a,middle,b):
                dy = Y-yy
                smear = softly(dy,.031)*(.69+.23*np.sin(16.*X+yy)+.121*f)
                c += zone*(.165*smear+.131*softly(dy,.009)+.026*softly(dy,.15))
                g += zone*.125*smear
                h -= zone*.18*softly(dy,.034)
            # Hints of the attachments below the surface. No exposed ribs.
            for ry in seq(a,b,8)[1:-1]:
                h -= .142*zone*softly(Y-ry,.034)*(.7+.27*np.sin(6*X-ry))
        # Traces of rubber transfer beside the compressed side seals.
        for y in (7.033,9.576,9.624,11.691):
            yx = Y-y
            rub=softly(yx,.013)*(.55+.19*np.cos(X*26)+.16*f)
            c += rub*.128
            h -= rub*.036
        # Faint grey-brown deposits at the edges of the hot metal.
        c += softly(Y-7.015,.089)*.122*smooth(u/.81)
        c += softly(Y-4.164,.045)*.117*smooth(u/.66)
        g += softly(Y-7.01,.063)*.176*smooth(u/.81)
        # Two feathered, hand-applied repairs to the edge lacquer.
        # Irregular strokes and a dry feather at the ends of each repair.
        prng = np.random.default_rng(SEED+78)
        for a,b,depth in RETOUCHED:
            s = np.clip((Y-a)/(b-a),0.,1.)
            n = -.019*(2*s-1)**2 + .006*s
            for cnt,scale in ((6,.0077),(14,.0036),(42,.0017)):
                v = np.interp(s, np.linspace(0.,1.,cnt), prng.normal(0.,scale,cnt))
                n += v
            end = smooth((Y-a+.37*n-.184*aft+.003*f)/.041)
            end *= smooth((b-Y+.5*n-.31*aft+.0061*f)/.065)
            d = depth+n+.0023*f-aft
            coating = end*smooth(d/.009)
            c -= (.153+.013*f)*coating
            g += (.26+.028*f)*coating
            h += .032*coating
            c += (.217+.041*f)*softly(d,.0055)*end

    def batches(self):
        """Colour changes stop at real joints. A fresh panel in the centre
        and the one ahead of it have been cut back and polished together.
        Age and buffing affect gloss, yellowing and reflectance separately.
        """
        # Between the removable lip and the rear spar. The narrow 90 mm
        # butt strap beside the access panels has a different paint mix.
        for y0,y1,cuts in (
                (3.95,7.95,((.026,.038),(.004,.023),(.071,.162))),
                (7.95,8.04,((.094,.16),(.091,.151),(.104,.177))),
                (8.04,10.75,((.018,.02),(.047,.086),(-.051,-.128))),
                (10.75,11.72,((.088,.11),(.067,.044),(.029,.085))),
                (11.72,12.78,((.007,.04),(.013,.02),(.033,.085)))):
            for i,(age,patina) in enumerate(cuts):
                x0,x1 = (35.7,*SKIN_X)[i], (*SKIN_X,HINGE)[i]
                X,Y,c,g,h,f = self.rect(x0,y0,x1,y1)
                leading = np.asarray([base.wing_le(float(y)) for y in Y[:,0]],np.float32)[:,None]
                area = smooth((X-leading-.569)/.011)
                c += age*area
                g += patina*area
        # The newer, less yellowed sheet reflects a cooler white. The two
        # trailing strips were finished separately and have their own mask.
        for i,values in ((1,((.124,.112),(-.093,-.201))),
                         (2,((.030,.077),(.116,.16)))):
            a,b = base.ELEVON_Y[i]
            for j,(soil,matte) in enumerate(values):
                lo,hi = (a,(a+b)*.5,b)[j:j+2]
                X,Y,c,g,h,f = self.rect(HINGE,lo,47.1,hi)
                back = np.array([base.wing_te(float(y)) for y in Y[:,0]],np.float32)[:,None]-X
                front = smooth((back-TRIM_DEPTH+.003)/.006)
                c += soil*front + (.05 if j==1 else .031)*(1.-front)
                g += matte*front + (.085 if i==1 else .121)*(1.-front)
                # The strip seats into a narrow rebate on the control spar.
                lip = softly(back-TRIM_DEPTH,.042)
                c += (.074+.03*f)*lip
                h -= lip*.117
                # A trace of unevenness in the skin over the rib channels.
                for yy in seq(lo,hi,4)[1:-1]:
                    band = softly(Y-yy,.053)
                    t = np.sin(4.1*X+yy*6.)*.29+.61
                    c += band*front*(.031+.009*f)*t
                    g += band*front*.109*t
                    h -= band*front*.11*t

    def runback(self):
        """Feathered runback from the few joints the slipstream picks up.
        Most fasteners don't leave a mark. Adjacent small marks join in the
        downstream fan. Break this film at panels cleaned after servicing.
        """
        rnd = np.random.default_rng(SEED+441)
        # Service covers. Start deposits only behind the open edge of the ring.
        for x,y,r,power in ((43.7,6.76,.147,.84),(42.725,6.76,.110,.69),
                            (43.7,8.43,.147,.76),(42.725,8.43,.11,.45),
                            (41.75,8.43,.11,.48),(43.7,9.98,.147,.82)):
            for _ in range(3):
                dy = rnd.uniform(-.93,.93)*r
                start = x+math.sqrt(r*r-dy*dy)-.004
                distance = min(rnd.uniform(.36,1.09), (43.28 if x<43.28 else 44.62)-start)
                self.streak(start,y+dy,distance,rnd.uniform(-.021,.016),
                            rnd.uniform(.013,.041),power*rnd.uniform(.124,.264))
        # Pairs of countersinks around the two chordwise seams.
        for y,indices in ((7.92,(134,140,146,152)),(8.07,(137,145,148,154)),
                          (10.72,(143,149,153)),(10.78,(148,151))):
            for i in indices:
                x = 19.31+i*.16
                if x < base.wing_le(y)+.65:
                    continue
                self.streak(x,y,rnd.uniform(.34,.99),rnd.uniform(-.021,.035),
                            rnd.uniform(.013,.032),rnd.uniform(.131,.27))
        # Vary wear by hinge station. Longer tracks confined to the inboard
        # control and the outer jack. Small drier crescent around the source.
        for i in (1,2):
            a,b = base.ELEVON_Y[i]
            m = (a+b)*.5
            for lo,hi in ((a+.047,m-.17),(m+.17,b-.042)):
                taps = seq(lo,hi,N_EDGE_HEADS[i])
                for j in rnd.choice(len(taps),4,replace=False):
                    y = taps[j]
                    l = rnd.uniform(.34,1.78)
                    q = rnd.uniform(.118,.255)
                    self.streak(HINGE+.034,y,l,rnd.uniform(-.048,.047),
                                rnd.uniform(.016,.054),q)
        # A narrow deposit in the hot corner flares towards the rear.
        # The darker residue stays close to the rail.
        X,Y,c,g,h,f = self.rect(44.642,7.009,47.12,8.43)
        x,y = X-HINGE,Y-7.016
        t = smooth((x-.41)/1.92)
        v = y-.055*t
        fan = (softly(v,.095+t*.505)*.091 + softly(y,.035+t*.067)*.161)
        edge = .72+.096*f+.154*np.sin(29*v+.7*np.sin(x*5.))
        plume = t*fan*edge
        c += plume
        g += plume*1.05
        for j in range(5):
            self.streak(45.386+.143*j,7.024+.005*j,1.39-.11*j,
                        .02+.024*j,.023+.01*j,.085)

    def opening_marks(self):
        """Short wrench slips at the bay and inspection locks. A few
        longer streaks stay under the rag where dust accumulated against
        a rim. Use the chord and span of the actual bent parts.
        """
        rnd = np.random.default_rng(SEED+186)
        for x,y,r,theta in ((43.7,6.76,.147,.92),(43.7,8.43,.147,-2.381),
                            (42.725,6.76,.110,2.886),(42.725,8.43,.11,1.336)):
            X,Y,c,g,h,f=self.patch(x,y,.34,.32)
            u,v=X-x,Y-y
            rr=np.hypot(u,v)
            # A narrow lens of soil left on one edge when the lid lifted.
            side=smooth((u*cos(theta)+v*sin(theta)-.061)/.069)
            edge=softly(rr-r-.017,.022)
            c += .157*edge*side*(.81+.29*f)
            g -= .168*edge*side
            for k in range(12):
                angle=theta+rnd.normal()*.27
                rho=r+rnd.uniform(-.012,.043)
                d=rnd.uniform(-.97,.71)
                dx=u*cos(angle)+v*sin(angle)-rho
                dy=v*cos(angle)-u*sin(angle)
                # Tool slips and the odd short flake of white missing.
                w=rnd.uniform(.0023,.0064)
                a=rnd.uniform(.007,.034)
                loss = softly(dx,a)*softly(dy+d*dx,w)*smooth(.82+.25*f)
                c += rnd.uniform(.167,.473)*loss
                g += .237*loss
                h -= .112*loss
            # Repeated use of the lock leaves darker soil in a corner,
            # with a few interrupted arcs from the heads of the tools.
            for j in range(4):
                a=j*pi/2+theta
                cut=softly(rr-.022-.008*j,.004)*smooth((u*cos(a)+v*sin(a))/.022)
                c += .149*cut*smooth(.42+.41*f)
            for _ in range(7):
                angle=rnd.uniform(.19,.48)
                s=rnd.uniform(-.04,.047)
                rx=rr-r-rnd.uniform(.027,.102)
                run=(u*cos(theta+angle)+v*sin(theta+angle))
                mark=softly(rx+.018*run,.0036)*softly(run+s,.076)
                c += rnd.uniform(.012,.091)*mark
                g -= .214*mark*(.921+.17*f)

        for i,a,b,_ in BAY_TOOLS:
            x,y = HINGE-a-.057,sum(base.ELEVON_Y[i-1])*.5
            X,Y,c,g,h,f=self.patch(x,y,.212,.293)
            dx,dy=np.abs(X-x)-a+.028,np.abs(Y-y)-b+.028
            d = np.hypot(np.maximum(dx,0),np.maximum(dy,0))+np.minimum(0,np.maximum(dx,dy))-.028
            perimeter = softly(d-.008,.019)
            c += perimeter*(.113+.028*f+.049*np.sin(35*Y+21*X))
            g += .19*perimeter
            h -= .12*perimeter

        # Stain at the fixed spar is broken at the two exhaust cassettes.
        X,Y,c,g,h,f=self.rect(44.30,4.63,44.64,7.018)
        d=HINGE-X
        end=softly(Y-5.60,.068)+.6*softly(Y-6.943,.061)
        c += (.074+.041*f)*softly(d-.105,.018)+.131*end*softly(d-.126,.079)
        g += .221*end*softly(d-.11,.104)
        h -= .057*end*softly(d-.121,.054)
        # Areas of local handling gather near the two end fixings, together
        # with the last small rub of metal where the fence was withdrawn.
        for xx,yy in ((46.49,7.065),(44.853,8.318),(46.412,9.63)):
            X,Y,c,g,h,f=self.patch(xx,yy,.326,.183)
            u,v=X-xx,Y-yy
            for a in range(14):
                offset=rnd.uniform(-.053,.06)
                b=rnd.uniform(-.39,.07)
                t=rnd.uniform(-.174,.136)
                width=rnd.uniform(.0023,.0081)
                smear=softly(v-offset-b*u+.56*u*u,width)*softly(u-t,rnd.uniform(.034,.108))
                c += (.74+.26*f)*rnd.uniform(.044,.159)*smear
                g -= .225*smear
                h -= .064*smear

    def pack(self):
        # The unworked forward portion sees the same neutral colour as the body.
        nx,ny = MAP_SIZE
        X = smooth((self.x[None,:]-self.x[0])/.6)
        Y = smooth((self.y[:,None]-self.y[0])/.43)
        rgba = np.ones((ny,nx,4),np.float32)
        for i,v in enumerate(CLEAN):
            band = v + (self.planes[i]-v)*X*Y
            np.clip(band,.001,1.,out=rgba[:,:,i])
        return pack_image('Enamel finish',rgba)


def pack_image(label,rgba):
    """Generated data maps always travel inside the blend file."""
    ny,nx,_ = rgba.shape
    image = bpy.data.images.new('WING_'+label,width=nx,height=ny,
                                alpha=False,float_buffer=False,is_data=True)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    image.pack()
    return image


def enamel():
    film = Paint()
    film.skin()
    film.plates()
    film.walkway()
    film.streaks()
    film.wiped_faces()
    film.controls()
    film.abrasions()
    film.batches()
    film.runback()
    film.opening_marks()
    atlas = film.pack()
    del film
    mat = shared.finish('white','WING_Skin')
    tree = mat.node_tree
    p = tree.nodes.get('Principled BSDF')
    # Keep the factory BRDF and paint colour. Vary the coat at a finer
    # scale than the main finish. One unique UV set survives the flex.
    for node in list(tree.nodes):
        if node not in (p,tree.nodes.get('Material Output')):
            tree.nodes.remove(node)
    def node(typ,x,y):
        n = tree.nodes.new('ShaderNode'+typ)
        n.location = (x,y)
        return n
    def link(a,b):
        tree.links.new(a,b)
    def channel(src,level,low,high,key):
        v = node('MapRange',-386,level)
        v.label = key
        v.inputs['To Min'].default_value = low
        v.inputs['To Max'].default_value = high
        link(src,v.inputs[0])
        link(v.outputs[0],p.inputs[key])
    co = node('UVMap',-1360,380)
    co.uv_map = 'WING_Pattern'
    tex = node('TexImage',-1125,380)
    tex.image = atlas
    tex.interpolation = 'Cubic'
    tex.extension = 'EXTEND'
    link(co.outputs[0],tex.inputs['Vector'])
    sep = node('SeparateColor',-730,342)
    link(tex.outputs[0],sep.inputs[0])
    mix = node('MixRGB',-392,573)
    mix.inputs[1].default_value = (.863,.874,.833,1.)
    mix.inputs[2].default_value = (.069,.078,.084,1.)
    link(sep.outputs[0],mix.inputs[0])
    # Slow ambering of the less polished lacquer. Restrict this to a few
    # percent so a newly replaced plate still belongs on the same wing.
    batch = node('MixRGB',-148,680)
    batch.blend_type = 'MULTIPLY'
    batch.inputs[2].default_value = (1.033,.981,.893,1.)
    link(sep.outputs[1],batch.inputs[0])
    link(mix.outputs[0],batch.inputs[1])
    link(batch.outputs[0],p.inputs['Base Color'])
    channel(sep.outputs[1],331,.153,.486,'Roughness')
    channel(sep.outputs[1],83,.044,.208,'Coat Roughness')
    bump = node('Bump',-385,-190)
    bump.inputs['Strength'].default_value = .644
    bump.inputs['Distance'].default_value = .0025
    link(sep.outputs[2],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    link(bump.outputs[0],p.inputs['Coat Normal'])
    p.inputs['Metallic'].default_value = .092
    p.inputs['IOR'].default_value = 1.55
    p.inputs['Coat Weight'].default_value = .93
    p.inputs['Coat IOR'].default_value = 1.63
    p.inputs['Specular IOR Level'].default_value = .698
    return mat


def lay_sheet(tag, material):
    ob = base.part(tag)
    me = ob.data
    p = np.empty((len(me.vertices),3),np.float32)
    me.vertices.foreach_get('co',p.ravel())
    rest_coords(me,p)
    p += np.array(ob.location,dtype=np.float32)
    p[:,1] = np.abs(p[:,1])
    uv = (p[:,:2]-np.float32(MAP_ORIGIN))/(np.float32(MAP_SIZE)*TEXEL)
    idx = np.empty(len(me.loops),np.int32)
    me.loops.foreach_get('vertex_index',idx)
    layer = me.uv_layers.new(name='WING_Pattern',do_init=False)
    layer.data.foreach_set('uv',uv[idx].ravel())
    me.materials.append(material)
    for poly in me.polygons:
        if poly.normal.z>.09:
            poly.material_index=1
    me.update()


def folded_finish():
    """The folded hem is burnished along the edge. Its reflection breaks
    first at scratches in the old enamel, before the rest of the control."""
    mat = pigment('Burnished edge','#DAD9D1',.319,.239,.48)
    t = mat.node_tree
    p = t.nodes.get('Principled BSDF')
    tangent = t.nodes.new('ShaderNodeVectorTransform')
    tangent.vector_type = 'VECTOR'
    tangent.convert_from = 'OBJECT'
    tangent.convert_to = 'WORLD'
    tangent.inputs[0].default_value=(0,1,0)
    tangent.location=(-400,-372)
    t.links.new(tangent.outputs[0],p.inputs['Tangent'])
    p.inputs['Coat Roughness'].default_value=.186
    co=t.nodes.new('ShaderNodeAttribute')
    co.attribute_name = 'WING_RestPosition'
    co.location=(-1130,312)
    noise=t.nodes.new('ShaderNodeTexNoise')
    noise.location=(-890,312)
    noise.inputs['Scale'].default_value=3.6
    noise.inputs['Detail'].default_value=3.
    t.links.new(co.outputs['Vector'], noise.inputs[0])
    # The older, more polished patches lose more of the white top layer.
    # A broader lobe along the fold catches a short flash as the blade lifts.
    for k,(key,low,high) in enumerate((('Metallic',.124,.759), ('Roughness',.39,.237),
                                       ('Anisotropic',.747,.947))):
        remap = t.nodes.new('ShaderNodeMapRange')
        remap.location = (-626,443-k*275)
        remap.inputs['From Min'].default_value=.333
        remap.inputs['From Max'].default_value=.648
        remap.inputs['To Min'].default_value=low
        remap.inputs['To Max'].default_value=high
        t.links.new(noise.outputs[0],remap.inputs[0])
        t.links.new(remap.outputs[0],p.inputs[key])
    return mat


def hardware():
    return {
        'wick':pigment('Discharge fibre','#3F4046',.516,.091),
        'oldhot':metal('Glass cloth','#C6C3B9','#E7E6DF',.381,.108),
        'wear':metal('Tinted filler','#777776','#AAAAA0',.41,.23),
        'primer':metal('Hot primer','#747471','#989899',.48,.19),
        'lead':metal('Polished seam','#A6A7A6','#C9C9C4',.343,.23),
        'fine':pigment('Paint joint','#BBBAB8',.41,.12,.13),
        'flank':metal('Cut face','#5C5C61','#8A8783',.41,.29),
        'seal':pigment('Rebate','#3E3B3B',.55,.16),
        'satin':pigment('Satin flange','#D2D0C9',.32,.20,.44),
        'alo':pigment('Buffed to metal','#B1B0AD',.202,.76,.12),
        'hem':folded_finish(),
        'film':pigment('Return edge','#DBDBD5',.275,.08,.53),
        'tape':pigment('Older enamel','#E3E2DB',.331,.079,.39),
        'bleach':pigment('Chalked walk line','#939394',.487,.06),
        'lamp_p':pigment('Port ruby filter','#661525',.121,.26,.87),
        'lamp_s':pigment('Starboard filter','#164738',.107,.24,.88),
        'joint':pigment('Trim line','#AAA9A4',.451,.18),
    }


def factory(side,s,m):
    # The old red and green lamps used full daylight filter colour with the
    # lights off. The reflective dark glass is all we see at 10:20 UT.
    base.part(side+'Nav').data.materials[0] = m['lamp_p' if s<0 else 'lamp_s']
    base.part(side+'NavSeat').data.materials[0] = m['stainless']
    rest_coords(base.part(side+'Skin.seam').data)
    rest_coords(base.part(side+'NavSeat').data)
    # One rubbed interruption in the original black dashed walkway.
    if s<0:
        me = base.part(side+'Skin.ink').data
        me.materials.append(m['bleach'])
        for f in me.polygons:
            x,y,z=f.center
            if abs(y+3.95)<.025 and 38.34<x<38.64:
                f.material_index = 1
    # Soften flush joins painted over on the last visit to the workshop.
    me = base.part(side+'Skin.seam').data
    me.materials.append(m['fine'])
    me.materials.append(m['lead'])
    for f in me.polygons:
        x,y,z = f.center
        y = abs(y)
        if 35.7<x<HINGE and z>base.wing_z(x,y)-.004:
            if len(f.vertices)>4:
                f.material_index = 2 if y>7.8 else 1
            elif abs(y-8.)<.075:
                f.material_index = 0
            elif abs(y-10.75)<.01:
                f.material_index = 2
            else:
                f.material_index = 1
    # Keep the factory pivots. Paint aluminium on the walls between the
    # controls without moving the external white outline of the blade.
    for i,(a,b) in enumerate(base.ELEVON_Y,1):
        ob = base.part(side+'Elevon'+str(i))
        ob.data.materials.append(m['flank'])
        ob.data.materials.append(m['primer'])
        for f in ob.data.polygons:
            if abs(f.normal.y)>.93:
                y = abs(f.center.y)
                at_pod = (abs(y-base.ELEVON_Y[1][0])<.002 or
                          abs(y-base.ELEVON_Y[0][1])<.002)
                f.material_index = 3 if at_pod else 2
            elif f.normal.x<-.9:
                f.material_index=2
        roll(ob,.0026,3,32)
        for extra in ('','.001'):
            joint = base.part(side+'TrimJoint'+str(i)+extra)
            joint.data.bevel_depth = .00255
            joint.data.materials[0] = m['joint']


def wheel(mesh,x,y,surface,profile,n=N_HATCH,aspect=1.,fill=None):
    """Turned rings draped onto the nonplanar skin."""
    roll = [(aspect*cos(tau*k/n),sin(tau*k/n)) for k in range(n)]
    prev = None
    for r,h,mat in profile:
        ring=mesh.row((x+r*a,y+r*b,surface(x+r*a,y+r*b)+h) for a,b in roll)
        if prev:
            mesh.join(prev,ring,mat,False)
        prev=ring
    if fill:
        mesh.face(ring,fill)


def lids(mesh, rng):
    """Scallop at the lip of each previously flat access port. Large lids
    already have their eight screws and turn-lock, small ones get a lighter set.
    """
    top = base.wing_z
    for j,(x,y,r) in enumerate(plate_stations()):
        if y<3.4 or x<37.2:
            continue
        buffed = (round(x,3),y,r) in POLISHED
        step = .00177 if buffed else rng.uniform(.00071,.00137)
        lip = 'alo' if buffed else rng.choice(('film','satin','tape','film'))
        rim = 'edge' if buffed else ('fine' if j%4 else 'lead')
        # The inside line appears to sink into the white instead of being
        # drawn on top of it. Retain the unbroken patina across the face.
        wheel(mesh,x,y,top,
              ((r+.005,.0001,None),(r+.0005,.00122,lip),(r-.002,.00117,rim),
               (r-.0038,.00117,'wear' if buffed else 'lead'),(r-.0067,step+.0007,lip),
               (r-.010,.0016,lip),(r-.014,.00013,'film')),
               n=N_HATCH)
        if buffed:
            # Patchy white around the most recently opened pair. Let the
            # smaller ring keep its painted inner land under the burnish.
            for band in range(6):
                for k in range(N_HATCH):
                    theta = tau*k/N_HATCH
                    worn = .3*sin(4*theta+3*x)+.5*cos(2*theta+x)+.2*sin(theta*9)
                    finish = None
                    if r<.14 and band in (3,4,5):
                        finish = 'satin' if worn<.32 else 'film'
                    elif band in (0,1,3,4) and worn<-.28:
                        finish = 'tape' if band!=1 else 'lead'
                    if finish is not None:
                        index = (band-6)*N_HATCH+k
                        if finish not in mesh.mats:
                            mesh.mats.append(finish)
                        mesh.ids[index] = mesh.mats.index(finish)
        if r>.14:
            wheel(mesh,x,y,top,((.023,.0003,None),(.0185,.00145,'lead'),
                                (.015,.00124,'edge')),n=20)
        else:
            n = N_POCKET_HEADS[(j*3)%len(N_POCKET_HEADS)]
            angle = rng.uniform(-.55,.55)
            cap = rng.choice(('satin','lead','film'))
            if buffed:
                cap = 'screw'
            for k in range(n):
                u = angle+tau*k/n
                head(mesh,x+(r-.023)*cos(u),y+(r-.023)*sin(u),offset(top,.0006),
                     .0067, rng.random()*pi, cap,'wear','primer',10)
            if j%3 or buffed:
                head(mesh,x,y,offset(top,.00056),.0115,rng.uniform(.15,1.3),
                     'wear' if buffed else 'lead','primer','edge',14)


def drain_eyes(mesh):
    for x,y,_,_ in DRAINS:
        wheel(mesh,x,y,base.wing_z,
              ((.020,.00025,None),(.014,.0022,'fine'),(.011,.00232,'lead'),
               (.008,.00125,'edge'),(.007,.00096,'well')),
              n=N_DRAIN,aspect=1.42,fill='groove')


def lock_set(mesh,x,y,zfn,r,phi,face,slot='well',well='flank'):
    """Low-profile cam lock. A cut in the head reveals the turning slot,
    including the two small radius ends and the bottom under the bevel.
    """
    outer = None
    for scale, h, key in ((1.19,0,None),(1.076,.081,'lead'),(1.,.064,well),
                           (.894,.038,'seal'),(.844,.101,face),(.703,.144,face)):
        ring = mesh.row((x+r*scale*cos(a), y+r*scale*sin(a),
                         zfn(x+r*scale*cos(a),y+r*scale*sin(a))+h*r)
                        for a in (phi+j*tau/24 for j in range(24)))
        if outer:
            mesh.join(outer,ring,key,False)
        outer=ring
    def slot_ring(rad,height):
        pts = []
        for sign in (1,-1):
            for a in seq(-pi*.5,pi*.5,11):
                u,v=sign*(.496+rad*cos(a)),sign*rad*sin(a)
                i=x+r*(u*cos(phi)-v*sin(phi))
                j=y+r*(v*cos(phi)+u*sin(phi))
                pts.append((i,j,zfn(i,j)+r*height))
        # Align seam of the polygon with the positive end of the slot.
        return mesh.row(pts[5:]+pts[:5])
    bevel=slot_ring(.159,.144)
    mesh.join(outer,bevel,face)
    lip=slot_ring(.114,.104)
    mesh.join(bevel,lip,'edge')
    floor=slot_ring(.096,.042)
    mesh.join(lip,floor,well)
    mesh.face(floor,slot)


def aft_straps(mesh,rng):
    """Flush hot-side rub plates broken at the nacelle joint. Put a few
    shallow pressure marks into the long highlight, just ahead of the seal.
    """
    for cy,finish in zip(ENGINES,('oldhot','tape')):
        lo,hi=cy-BOX_Y+.004,cy+BOX_Y-.004
        stations = [u+rng.uniform(-.0011,.0011) for u in seq(lo+.072,hi-.061,7)]
        path = ((-.094,.00007),(-.089,.00082),(-.087,.00118),(-.084,.00104),
                (-.079,.00147),(-.072,.00152),(-.044,.00162),(-.034,.00171),
                (-.031,.00121),(-.026,.00102),(-.023,.00004))
        def sag(y):
            return sum(.00067*math.exp(-((y-i)*38)**2) for i in stations)
        strip=[]
        for y in seq(lo,hi,135):
            wave = 1.+.17*sin(13*y)+.109*cos(41*y+.9)
            strip.append([(HINGE+d,y,base.wing_z(HINGE+d,y)+wave*h
                           -sag(y)*math.exp(-((d+.054)/.026)**2)) for d,h in path])
        mesh.strips(strip,['film','fine','lead',finish,finish,finish,finish,
                           'satin','lead','wear'])
        for k,y in enumerate(stations):
            x = HINGE-.055+rng.uniform(-.0015,.0012)
            lustre = ('satin','film','lead','satin','lead','film','primer','satin')[k]
            head(mesh,x,y,offset(base.wing_z,.00142),.0078,
                 rng.random()*pi,lustre,'wear','primer',14)
        for y in (lo,hi):
            rule(mesh,offset(base.wing_z,.00221),(HINGE-.03,y),
                 (HINGE-.089,y),.0027,'fine')


def service_locks(mesh):
    """Cap the large factory lock centres and put shallow chamfers on the
    painted screws. The old plunger remains partly visible below each lip.
    """
    rng=Random(SEED+171)
    for y,phi,colour in ((6.76,.404,'screw'),(8.43,2.205,'alo'),(9.98,1.19,'lead')):
        x=43.7
        lock_set(mesh,x,y,offset(base.wing_z,.00156),.014,phi,colour,'groove','primer')
        for k in range(8):
            t=k*pi/4.
            cx,cy=x+.124*cos(t),y+.124*sin(t)
            mat=rng.choice(('lead','lead','satin','satin','screw','alo'))
            head(mesh,cx,cy,offset(base.wing_z,.0016),.00837,
                 t*1.7+24,mat,'primer','well',14)


def service_plates(mesh, rng):
    """Two flush inspection doors just ahead of the trim joints."""
    top = base.wing_z
    for i,a,b,n in BAY_TOOLS:
        x = HINGE-a-.057
        y = sum(base.ELEVON_Y[i-1])*.5
        r = .028
        mould(mesh,top,(x,y,a,b,r),
              ((.011,.00012,None),(.006,.0019,'tape'),(.003,.0018,'lead'),
               (0,.00119,'primer'),(-.003,.00135,'wear'),
               (-.005,.002,'satin'),(-.008,.00245,'film')), 'tape',6)
        count=n//2
        for k in range(n):
            sign = 1 if k<count else -1
            u=x+sign*(a-.024)
            v=y+(2*(k%count)/(count-1)-1)*(b-.026)
            metal = 'screw'
            if (i,k) in REPLACEMENTS:
                metal = ('satin','bright','film','darkhot')[REPLACEMENTS.index((i,k))]
                lock_set(mesh,u+.00074,v,offset(top,.00271),.0108,rng.random()*pi,
                         metal,'groove','wear')
            else:
                head(mesh,u,v,offset(top,.00284),.00955,rng.random()*pi,metal)
        # Exposed central receptacle and the slot left by the driver.
        wheel(mesh,x,y,top,
              ((.022,.00285,None),(.016,.0039,'lead'),(.0145,.0037,'flank')),
              n=23,fill='well')
        lock_set(mesh,x,y,offset(top,.00395),.0124,rng.random()*pi,'alo','groove','well')


def fixed_lips(mesh, rng):
    """Land on the spar on both sides of the recessed hinge seal."""
    for i,(start,end) in enumerate(base.ELEVON_Y):
        a = max(1.49,start)
        upper,lower = base.wing_z,lambda x,y:base.wing_z(x,y,False)
        n = math.ceil((end-a)/.055)
        for surface,sign in ((upper,1),(lower,-1)):
            path = ((-.086,.00025),(-.081,.00062),(-.078,.00069),(-.035,.00176),
                    (-.024,.0026),(-.016,.00214),(-.011,.00065),(-.009,-.0024),
                    (-.008,-.009),(-.005,-.012),(0.,-.014))
            strip = [[(HINGE+dx,y,surface(HINGE+dx,y)+sign*h) for dx,h in path]
                     for y in seq(a,end,n)[::sign]]
            mesh.strips(strip,['fine','lead','tape','tape','hem','hem','satin','flank','seal','well'])
        # Small breaks in the fastener pitch over the servicing pockets.
        k = N_EDGE_HEADS[i]
        for lo,hi in ((a+.047,(a+end)/2-.17),((a+end)/2+.17,end-.042)):
            for j,y in enumerate(seq(lo,hi,k)):
                head(mesh,HINGE-.052+.0011*sin(31*y),y,offset(upper,.0015),
                     .00795 if j in (0,k) else .00704, rng.random()*pi,
                     'satin' if j%4 else 'lead','primer','wear',12)


def rolled_edge(mesh,index):
    """Return of the external sheet around the narrow trailing edge.
    The exposed bead is no higher than 3.6 mm. Keep a slot at midspan.
    """
    a,b = base.ELEVON_Y[index-1]
    cy = (a+b)*.5
    for lo,hi in ((max(a,1.46)+.004,cy-.0092),(cy+.0092,b-.004)):
        path = ((-.042,.00021),(-.034,.00063),(-.021,.00191),(-.013,.00314),
                (-.010,.00346),(-.0068,.00333),(-.003,.00268),(-.001,.00216),
                (.0004,.00151),(.0014,.00031),(.0019,-.0013),(.00181,-.0059),
                (.00069,-.0092),(-.001,-.0101))
        rows = []
        for y in seq(lo,hi,44):
            slope = .84+.115*sin(23*y)+.064*cos(81*y)
            te = base.wing_te(y)
            rows.append([(te+d,y,base.wing_z(te+d,y)+slope*h) for d,h in path])
        mesh.strips(rows,['tape','tape','tape','film','hem','hem','hem','hem',
                          'satin','satin','satin','wear','flank'])
        for i in (0,-1):
            mesh.face(mesh.row(rows[i][::1 if i==-1 else -1]),'flank')


def end_fold(mesh,index):
    """A rolled cap closes the ends of both outboard controls. A little
    clearance at the pivot widens into a narrow V at their trailing edges.
    The square cut end of the fold stops just shy of the return bead.
    """
    if index not in (2,3):
        return
    out = 1 if index==2 else -1
    y0 = base.ELEVON_Y[index-1][1 if out>0 else 0]
    x0 = HINGE+.036
    x1 = base.wing_te(y0)-.006
    z = base.wing_z
    profile = ((-.020,.00004),(-.013,.00062),(-.0045,.00118),(-.0016,.0014),
               (0,.0012),(.63,.00053),(.94,-.00065),(1.,-.0022),
               (1.,-.0052),(.68,-.0062),(-.0006,-.007))
    rows = []
    for t in seq(0.,1.,58):
        x = x0 + (x1-x0)*t
        lip = .00525-.00447*(.21*t+.79*t*t)
        r = []
        for d,h in profile:
            y = y0+out*(d*lip if d>0 else d)
            r.append((x,y,z(x,y)+h))
        rows.append(r)
    # Reverse the longitudinal run on the positive-span side so the normals
    # on the white surface point up. Only a few mm of the inner wall show.
    mesh.strips(rows[::-out],['film','tape','satin','hem','hem','lead',
                             'lead','flank','flank','seal'])
    mesh.face(mesh.row(rows[-1][::-out]),'flank')
    mesh.face(mesh.row(rows[0][::out]),'flank')


def side_rib(mesh,y):
    """The small return only clears the hot rail at the crest of the load.
    Include the fastenings on its side, attached to the control's own end rib.
    """
    lower = lambda x: base.wing_z(x,y,False)
    upper = lambda x: base.wing_z(x,y)
    X = seq(HINGE+.045,base.wing_te(y)-.018,42)
    rows = []
    profile = ((.043,0),(.096,.00069),(.151,.00125),(.171,.00131),(.223,.00068),
               (.754,.00068),(.797,.00131),(.864,.00139),(.925,.00105),(.963,0))
    for t,d in profile:
        rows.append([(x,y-d,lower(x)+t*(upper(x)-lower(x))) for x in X])
    mesh.skin(rows,['primer','lead','edge','wear','primer','wear','edge','satin','satin'])
    for j,x in enumerate(RIB_CLOSURES):
        z = (lower(x)+upper(x))*.5
        q = .0057 if x>46.39 else .0076
        prev = None
        for scale,offset,key in ((1,.00070,None),(.77,.00101,'well'),(.64,.00172,'lead')):
            row = mesh.row((x+q*scale*cos(t),y-offset,z+q*scale*sin(t))
                           for t in (tau*i/12 for i in range(12)))
            if prev:
                mesh.join(prev,row,key)
            prev = row
        mesh.face(prev,'edge' if j%3==1 else 'screw')


def trim_hardware(mesh, rng, index):
    """Painted lap on the moving strip, with a short slot opening at the edge."""
    a,b = base.ELEVON_Y[index-1]
    a = max(a,1.5)
    mid = sum(base.ELEVON_Y[index-1])*.5
    n = math.ceil((b-a)/.049)
    upper,lower = base.wing_z,lambda x,y:base.wing_z(x,y,False)
    for surface,sign in ((upper,1),(lower,-1)):
        # Chordwise split in the aft trimming strip. The earlier section
        # keeps the finer joint built by the shared builder.
        path = ((-.010,.00014),(-.005,.00124),(-.002,.00144),(.002,.00152),
                (.005,.0018),(.008,.00113),(.013,.00014))
        rows = []
        for y in seq(a+.006,b-.005,n)[::sign]:
            split = base.wing_te(y)-TRIM_DEPTH
            rows.append([(split+d,y,surface(split+d,y)+sign*h) for d,h in path])
        mesh.strips(rows,['tape','lead','wear','fine','satin','tape'])
        slit = []
        for d in seq(.0045,TE_SLIT,10):
            half = .0096*(1.-.31*d/TE_SLIT)
            x = base.wing_te(mid)-d
            slit.append([(x,mid+u,surface(x,mid+u)+sign*h) for u,h in
                         ((-half,.00043),(-half*.67,.00155),(0,.00325),
                          (half*.67,.00151),(half,.00047))][::sign])
        mesh.strips(slit,['flank','well','well','primer'])
        # Rolled edge facing the dark hinge well. Build the lip inside the
        # control's own frame so that it always follows both lift and flex.
        path = ((.006,-.009),(.0075,-.0015),(.012,.00078),
                (.019,.00153),(.039,.00073),(.045,.00056),(.051,.0001))
        rows = [[(HINGE+d,y,surface(HINGE+d,y)+sign*h) for d,h in path]
                for y in seq(a+.004,b-.004,n)[::sign]]
        mesh.strips(rows,['flank','lead','satin','tape','fine','film'])
    # A handful of flush screws at the ends of the capping strip.
    for p,q in ((a+.04,mid-.037),(mid+.038,b-.042)):
        for k,y in enumerate(seq(p,q,N_TRIM_HEADS[index-1])):
            key = ('satin','film','satin','tape','lead','satin','satin','film','lead')[k]
            head(mesh,base.wing_te(y)-TRIM_DEPTH+.036+.0008*sin(y*21),y,offset(upper,.0006),
                 .00715,rng.random()*pi,key,'wear' if index>1 else 'fine','primer',12)
    # Joint return down the side of the part. Finished in light primer near the pod.
    if index==2:
        side_rib(mesh,a)


# Small trailing discharge fittings. Positions and lengths are reconstructed.
# The last one's on the fixed tip, not the moving outboard cap.
DISCHARGE = ((2,8.891,.163), (2,9.346,.172), (3,10.126,.182),
             (3,10.765,.162), (3,11.173,.169), (0,12.056,.187))


def bond_shoes(mesh,index):
    """Flush lozenge under each wick, two recessed attachments, aluminium
    ferrule with a spun shoulder and a fine dark brush. Local +X is aft.
    """
    top = base.wing_z
    for k,(station,y,length) in enumerate(DISCHARGE):
        if station != index:
            continue
        x = base.wing_te(y)
        z = (top(x,y)+top(x,y,False))*.5
        # Each shoe rounds into the leading ends of the matching edge plugs.
        path = ((-.122,.005,.00012),(-.116,.0123,.00156),(-.106,.0162,.00201),
                (-.081,.0167,.00219),(-.044,.0149,.00255),(-.031,.014,.0028),
                (-.015,.0142,.0041),(-.007,.0139,.0043),(.0011,.0136,.0034))
        shape = ((-1.,-.00161),(-.971,-.00048),(-.834,0),(.837,0),
                 (.962,-.00042),(1.,-.00161))
        rows=[]
        for d,w,h in path:
            rows.append([(x+d,y+t*w,top(x+d,y+t*w)+h+u) for t,u in shape])
        mesh.skin(rows[::-1],'oldhot' if k!=4 else 'tape')
        for a,b in ((0,1),(-1,-1)):
            topedge=[row[a] for row in rows[::b]]
            mesh.skin([topedge,[(i,j,min(h-.00025,top(i,j)-.0016))
                                for i,j,h in topedge]],'wear')
        for i,d in enumerate((-.091,-.047)):
            head(mesh,x+d,y,offset(top,.00261+i*.00031),
                 .0057, .527+1.35*k+.84*i,'lead','wear','flank',12)
        # Moulded end socket and crimp rings. The brush tapers downstream,
        # with the base axis in the trailing-edge plane.
        profile = ((-.016,.0091,'flank'),(-.002,.0112,'lead'),
                   (.0014,.01125,'satin'),(.0056,.0104,'alo'),(.0084,.0091,'lead'),
                   (.013,.0077,'flank'),(.017,.0077,'stainless'),(.018,.0061,'lead'),
                   (.021,.0059,'flank'),(.023,.0068,'alo'),(.026,.0068,'lead'),
                   (.027,.0044,'primer'),(.035,.0043,'flank'),(.044,.0031,'wick'),
                   (.097,.00273,'wick'),(length-.018,.00213,'wick'),
                   (length-.016,.00268,'primer'),(length-.013,.00256,'stainless'),
                   (length-.012,.00213,'flank'),(length,.00138,'wick'))
        rows=[]
        for d,r,key in profile:
            t=max(d,0.)/length
            bend=(.0027*sin(k*2.1)-.0044)*t*t
            rows.append([(x+d,y+.0012*t*sin(k)+r*cos(u),z+bend+r*sin(u))
                         for u in (j*tau/14 for j in range(14))])
        mesh.skin(rows,[q[2] for q in profile[1:]],True,True)
        mesh.face(mesh.row(rows[-1]),'wick')


def return_band(mesh,index):
    """Dress the back wall below the bright bead. The lower folded margin
    appears as a broken silver line only where the angle opens it to the lens.
    The white top of the tip feathers all the way into the fixed rounded end.
    """
    fixed = index==0
    if fixed:
        spans = ((11.721,12.776),)
    else:
        a,b=base.ELEVON_Y[index-1]
        mid=(a+b)*.5
        spans=((a+.002,mid-.0085),(mid+.0085,b-.002))
    for lo,hi in spans:
        rows=[]
        for y in seq(lo,hi,96):
            te=base.wing_te(y)
            z0,z1=base.wing_z(te,y,False),base.wing_z(te,y)
            t=z1-z0
            roll=.00042*sin(21.*y)+.00026*sin(71.*y+.411)
            path = ((-.035,.00021),(-.03,.00066),(-.021,.00143),(-.008,.00254),
                    (-.003,.00237),(.00011,.00178),(.0015,.00057),(.0021,-.00146))
            lip = [(te+d,y,base.wing_z(te+d,y)+h) for d,h in path] if fixed else [
                   (te+.00146,y,z1-.0037)]
            row = lip + [(te+d,y,z1+h) for d,h in (
                (.00224,-.005),(.0027,-.0061),(.00284,-t*.54+roll),
                (.00266,-t*.79+roll),(.0023,-t+.00195),(.0016,-t+.00061),
                (.0002,-t-.00054),(-.0019,-t-.00134),(-.0057,-t-.00144),
                (-.012,-t-.00023),(-.014,-t+.0015))]
            rows.append(row)
        finish = ['satin','lead','flank','wear','primer','lead',
                  'hem','satin','tape','lead','tape']
        if fixed:
            finish = ['fine','tape','film','hem','hem','satin','lead']+finish
        mesh.strips(rows,finish)
        for j in (0,-1):
            mesh.face(mesh.row(rows[j][::1 if j==-1 else -1]),'flank')
        # Slightly irregular tips of the anti-erosion coating. The worn
        # substrate is brighter under grazing light than the outer film.
        rng=Random(SEED+int(hi*1000))
        for centre in (rng.uniform(lo+.083,hi-.08),rng.uniform(lo+.043,hi-.06)):
            for k in range(rng.randint(3,7)):
                y0 = centre+rng.gauss(0,.014)
                if not lo+.01 < y0 < hi-.01:
                    continue
                w = rng.uniform(.0019,.0102)
                a = rng.uniform(.0035,.011)
                xx = rng.uniform(.020,.044)
                outline=[]
                for j in range(9):
                    r=rng.uniform(.56,1.23)
                    dx = (r*cos(j*tau/9))*a-xx
                    y = y0+r*sin(j*tau/9)*w
                    x = base.wing_te(y)+dx
                    h = (.00067+.00239*max(0.,1.-abs(dx+.014)/.024))
                    outline.append((x,y,base.wing_z(x,y)+h))
                mesh.face(mesh.row(outline),rng.choice(('wear','primer','lead','satin')))


def split_seal(mesh,index):
    """Lip of the expansion seal on the inner blade. Only its crown shows,
    4 mm below the rolled ends. The adjacent blade is free to rotate past it.
    """
    y = base.ELEVON_Y[index-1][1]
    width = .0128 if index==2 else .0102
    spans = ((.024,.61),(.614,1.344),(1.348,base.wing_te(y)-HINGE-.043))
    for lo,hi in spans:
        rows=[]
        for u in seq(lo,hi,32):
            x = HINGE+u
            t = u/2.1
            a = width*(1.+.048*sin(17*x))-t*.00171
            cross=((-.001,-.0084),(.18,-.0066),(.38,-.0055),
                   (.66,-.0054),(.91,-.0061),(1.,-.008),(.91,-.013),(-.001,-.015))
            row=[]
            for dy,z in cross:
                v = y+(a*dy if dy>0 else dy)
                row.append((x,v,base.wing_z(x,v)+z))
            rows.append(row[::-1])
        mesh.strips(rows,['well','seal','flank','primer','flank','seal','well'])


def nav_fillet(mesh,side):
    # Feather the circular factory fitting into the short leading-edge chord.
    # Keep the same lens, seat, anchorage and colour convention.
    lamp = base.part(side+'Nav')
    seat = base.part(side+'NavSeat')
    for ob in (lamp,seat):
        ob.scale = (.6,.6,1.)
    origin = Vector((base.wing_le(NAV_Y), NAV_Y,0))
    origin.z = base.wing_z(origin.x,NAV_Y)
    axis = Vector((.216,.073,0)).normalized()
    up = Vector((0,0,1))
    inward = axis.cross(up)
    for x,y,sign in ((-.096,-.033,-1),(.120,.040,1)):
        pt = origin+Vector((x,y,0))
        rows = []
        for u,r,v in ((-.022,.0277,.0),(-.010,.0289,.0),(.001,.0284,.0),
                      (.031,.025,.004),(.078,.014,.014),(.112,.003,.025)):
            centre = pt+sign*u*axis+inward*v
            rows.append([tuple(centre + r*(up*cos(t)+inward*sin(t))) for t in
                         (sign*tau*j/24 for j in range(24))])
        mesh.skin(rows,['stainless','lead','satin','tape','film'],True,True)
        mesh.face(mesh.row(rows[-1]),'film')


def distant_enamel():
    """A separate, less repaired starboard wing only seen in the wide shot."""
    mat = shared.finish('white','WING_Starboard')
    t = mat.node_tree
    n = next(k for k in t.nodes if k.type=='TEX_NOISE')
    p = t.nodes.get('Principled BSDF')
    q = t.nodes.new('ShaderNodeMixRGB')
    q.location = (-480,560)
    q.inputs[1].default_value = shared._linear('#E3E2DB')
    q.inputs[2].default_value = shared._linear('#EEEEEA')
    n.inputs['Scale'].default_value = 2.7
    t.links.new(stock(t,-954,370),n.inputs['Vector'])
    t.nodes.remove(next(k for k in t.nodes if k.type=='TEX_COORD'))
    t.links.new(n.outputs[0],q.inputs[0])
    t.links.new(q.outputs[0],p.inputs['Base Color'])
    p.inputs['Coat Roughness'].default_value=.11
    return mat


def fittings(col,side,s,m,extras):
    rng = Random(SEED+44*s)
    fixed,plates = Panels(s),Panels(s)
    fixed_lips(fixed, rng)
    nav_fillet(fixed,side)
    if s<0:
        drain_eyes(fixed)
        service_plates(fixed,rng)
        lids(plates,rng)
        service_locks(plates)
        return_band(fixed,0)
        bond_shoes(fixed,0)
        aft_straps(fixed,Random(SEED-35))
        extras.append(plates.make(col,'Flush inspection plates',m))
    extras.append(fixed.make(col,'Rear spar',m))
    for j in range(1,4):
        ctrl = base.part(side+'Elevon'+str(j))
        moving = Panels(s)
        trim_hardware(moving,rng,j)
        rolled_edge(moving,j)
        end_fold(moving,j)
        if j>1 and s<0:
            return_band(moving,j)
            split_seal(moving,j)
            bond_shoes(moving,j)
        ob = moving.make(col,'Trim hardware '+str(j),m,parent=ctrl)
        if j>1:
            extras.append(ob)


def build():
    col = bpy.data.collections.new('WING')
    bpy.context.scene.collection.children.link(col)
    extras = {-1:[], 1:[]}
    m = palette()
    for key in ('vane','cross','titanium','cap','stain','stainless','edge'):
        hot_finish(m[key],key in ('vane','cross'))
    ground_metal(m)
    m.update(hardware())
    m["coat"] = enamel()
    m["far"] = distant_enamel()
    for s,side in SIDES:
        engines(col,m,side,s)
        intake_sides(col,s,m)
        for name in ("Ogive","Tip","Elevon1","Elevon2","Elevon3"):
            lay_sheet(side+name,m["coat" if s<0 else "far"])
        factory(side,s,m)
        fittings(col,side,s,m,extras[s])
    animate(extras)
