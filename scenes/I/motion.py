"""Secondary motion in the rigid LM frame. All cue numbers are continuous I."""
import math

import bpy
import bmesh

import base


def _free(ob):
    if ob is None or ob.hide_render or ob.animation_data or ob.constraints:
        return False
    data = ob.data
    return not (getattr(data, 'animation_data', None) or getattr(data, 'shape_keys', None))


def _key(item, prop, pairs):
    for frame, value in pairs:
        setattr(item, prop, value)
        item.keyframe_insert(data_path=prop, frame=frame)
    base.clock(item.id_data)


def _flag(name, radii, moves, *, lag=0):
    """A soft moving interruption of the actual overhead flood.

    Only occlusion is needed. Keep the off-screen cap out of every lens
    and mirror. The flood diameter supplies the penumbra, even on metal.
    """
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    try:
        bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=1.)
        bm.to_mesh(mesh)
    finally:
        bm.free()
    ob = bpy.data.objects.new(name, mesh)
    ob.scale = radii
    ob.visible_camera = ob.visible_glossy = ob.visible_diffuse = False
    ob.visible_transmission = ob.visible_volume_scatter = False
    ob.display_type = 'WIRE'
    bpy.context.scene.collection.objects.link(ob)
    _key(ob, 'location', [(f,(x,y,z)) for f,x,y,z in moves])
    # A short recoil against the waist restraint. The sleeve follows the
    # cap by two frames. Settle at the next half-wave, no repeating tremor.
    settle = []
    for f, amount in ((54, .0065), (89, -.0023), (405, .0037), (427, -.0026),
                      (542, .0053), (568, -.0021)):
        for dt, factor in ((0,0.), (4,1.), (10,-.37), (15,.12), (21,0.)):
            amount_y = amount * factor * (.71 if lag else 1.)
            settle.append((f+dt+lag, (.24*amount_y,amount_y,.56*amount_y)))
    _key(ob, 'delta_location', settle)
    return ob


def _lean():
    if not any(ob.name.startswith(('PILOT_G.', 'DSKY_D.')) for ob in bpy.context.scene.objects):
        return 0
    if bpy.data.objects.get('MOTION_CDR shade'):
        return 0
    # His head inclines over the console, lifts at throttle-down and comes
    # back for the query. He goes to the sight well before manual control.
    # The eye is forward of the opaque lining of the bubble.
    _flag('MOTION_CDR shade', (.136,.126,.150), [
        (-14,.542,-1.372,5.175), (2,.571,-1.462,5.154),
        (17,.549,-1.428,5.166), (23,.546,-1.412,5.171),
        (40,.566,-1.471,5.143), (51,.547,-1.461,5.145),
        (59,.537,-1.419,5.170), (69,.531,-1.403,5.184),
        (78,.541,-1.412,5.177), (95,.568,-1.448,5.172),
        (112,.568,-1.443,5.169), (129,.551,-1.418,5.165),
        (145,.528,-1.404,5.173), (158,.536,-1.416,5.167),
        (172,.557,-1.454,5.147), (189,.558,-1.470,5.142),
        (203,.550,-1.460,5.144), (213,.547,-1.453,5.152),
        (227,.527,-1.409,5.181), (245,.547,-1.437,5.175),
        (258,.509,-1.432,5.156), (266,.475,-1.441,5.148),
        (282,.560,-1.437,5.180), (313,.562,-1.440,5.179),
        (347,.554,-1.444,5.181), (368,.555,-1.438,5.179),
        (381,.562,-1.430,5.181), (391,.559,-1.429,5.184),
        (406,.539,-1.452,5.165), (420,.531,-1.466,5.158),
        (427,.535,-1.461,5.160), (445,.565,-1.450,5.175),
        (465,.560,-1.431,5.179), (501,.585,-1.458,5.186),
        (533,.567,-1.428,5.186), (550,.551,-1.407,5.176),
        (574,.546,-1.429,5.181), (598,.497,-1.417,5.153),
        (618,.489,-1.399,5.150), (662,.554,-1.440,5.176),
        (725,.558,-1.451,5.178), (791,.548,-1.430,5.180),
        (854,.544,-1.446,5.182)])
    return 1


def _shoulder():
    # The upper sleeve follows the weight shift a little late. Its edge
    # crosses the red forearm, away from the thumb on the rate switch.
    if bpy.data.objects.get('MOTION_Sleeve shade'):
        return 0
    if not any(ob.name.startswith('PILOT_G.') for ob in bpy.context.scene.objects):
        return 0
    _flag('MOTION_Sleeve shade',(.143,.119,.134), [
        (-16,.484,-1.252,4.944), (5,.506,-1.301,4.935),
        (24,.488,-1.295,4.927), (42,.517,-1.330,4.920),
        (54,.523,-1.342,4.922), (66,.512,-1.302,4.947),
        (75,.502,-1.310,4.940), (96,.483,-1.329,4.932),
        (122,.504,-1.307,4.921), (210,.496,-1.320,4.922),
        (275,.485,-1.298,4.937), (347,.508,-1.308,4.939),
        (367,.494,-1.297,4.949), (382,.502,-1.302,4.943),
        (398,.536,-1.334,4.936), (414,.545,-1.376,4.930),
        (427,.537,-1.372,4.928), (448,.489,-1.306,4.946),
        (470,.499,-1.319,4.937), (543,.530,-1.343,4.938),
        (589,.496,-1.318,4.931), (650,.508,-1.333,4.936),
        (780,.504,-1.326,4.944), (854,.483,-1.306,4.941)], lag=2)
    return 1


def _tray():
    # Fallback for the rigid version only. Leave the keyed leaf alone.
    # Axle parallel to LM X, with its origin on the hinge line. Keep
    # the hardware, printed transfer and impression in perfect register.
    count = 0
    for ob in bpy.context.scene.objects:
        if ob.type != 'EMPTY' or not ob.name.startswith('CABIN_LM.Reference card'):
            continue
        if not _free(ob) or abs(ob.rotation_euler.x+.487) > .05:
            continue
        if not any(child.name.startswith('CABIN_LM.Tray') for child in ob.children):
            continue
        if any(not _free(ch) for ch in ob.children_recursive):
            continue
        initial = tuple(ob.delta_rotation_euler)
        def deflection(f):
            # Preloaded against the stop. The hanging edge unloads a
            # fraction of a degree and rings as thrust comes off.
            v = min(1.,max(0.,(f-53)/6.))
            idle = .054*math.sin(.94*f+.41)+.034*math.sin(1.43*f)
            a = (.15+.85*(1-v))*idle + .74*v*v*(3-2*v)
            for cue, amp in ((54, .66), (89,.135), (188,.106), (423,.24), (542,.16)):
                t = f-cue
                if t>0:
                    a += amp * math.exp(-t/8.35)*math.sin(.766*t)
            return (initial[0]+math.radians(a), *initial[1:])
        _key(ob,'delta_rotation_euler', [(f,deflection(f)) for f in range(-3,857)])
        count += 1
    return count


# Reflected centre of the soft, grazing highlight caught on the crew's
# curved pressure glazing, in metres in the LM. The last column is relative
# radiance as the moving glint turns into and out of the specular direction.
# No facial or crew image. On the right it turns away before the splice.
_PORT = (
    (236,.544,-1.43,5.262,0), (263,.482,-1.480,5.190,.98),
    (272,.552,-1.463,5.219,.85), (282,.590,-1.468,5.242,.41),
    (305,.613,-1.464,5.251,.26), (322,.620,-1.459,5.267,.39),
    (342,.602,-1.454,5.246,.58), (366,.583,-1.452,5.235,.85),
    (403,.623,-1.458,5.208,.24), (440,.618,-1.459,5.214,.41),
    (466,.721,-1.472,5.246,.64), (490,.739,-1.454,5.242,.47),
    (528,.744,-1.457,5.286,.33), (547,.758,-1.478,5.314,.63),
    (575,.724,-1.473,5.297,.78), (589,.597,-1.456,5.274,.33),
    (607,.571,-1.447,5.250,0))
_STARBOARD = (
    (614,-.628,-1.445,5.270,0), (637,-.741,-1.457,5.363,.9),
    (663,-.810,-1.453,5.332,.65), (690,-.852,-1.451,5.304,.21),
    (731,-.856,-1.462,5.357,.82), (744,-.851,-1.471,5.369,.72),
    (766,-.762,-1.482,5.349,.35), (789,-.674,-1.477,5.320,0))


def _glancing(side):
    # Analytic, blurred specular return on the *inner* anti-reflection
    # coating. Project the specular ray onto the tangent plane of the
    # moving glint. The reflection slides with the eye even at fixed time.
    # Evaluate this small radiance term directly so that a dim glint in a
    # transparent surface does not cost a new light or a glossy sample.
    port = side == 'LEFT'
    ob = bpy.data.objects.get(side+'_W.Pane2')
    if not _free(ob) or ob.type != 'MESH' or ob.data.users != 1:
        return 0
    m = ob.active_material
    if not m or not m.use_nodes or m.animation_data or m.node_tree.animation_data:
        return 0
    out = next((n for n in m.node_tree.nodes if n.type=='OUTPUT_MATERIAL'
                and n.is_active_output and n.inputs[0].is_linked),None)
    if not out or not any(n.type=='BSDF_TRANSPARENT' for n in m.node_tree.nodes):
        return 0
    # Prepare in isolation. Preserve all existing BSDFs and their links.
    layer = m.copy()
    layer.name = 'MOTION_'+side+' inside return'
    t = layer.node_tree
    out = t.nodes[out.name]
    surface = out.inputs[0].links[0].from_socket
    frame = t.nodes.new('NodeFrame')
    frame.label = 'Moving cabin reflection / metres in LM'
    frame.location = (out.location.x-3200,out.location.y-2460)
    def node(kind,x,y):
        n = t.nodes.new('ShaderNode'+kind)
        n.parent = frame
        n.location = (x*195,y*195)
        return n
    def input_(socket,a):
        if getattr(a,'is_output',False):
            t.links.new(a, socket)
        else:
            socket.default_value = a
    def op(kind,x,y,*args):
        n = node('Math',x,y)
        n.operation = kind
        for socket,a in zip(n.inputs,args):
            input_(socket,a)
        return n.outputs[0]
    def vec(kind,x,y,a,b):
        n=node('VectorMath',x,y)
        n.operation=kind
        input_(n.inputs[0],a)
        input_(n.inputs[3 if kind=='SCALE' else 1],b)
        return n.outputs[1 if kind=='DOT_PRODUCT' else 0]
    def split(a,x,y):
        n = node('SeparateXYZ',x,y)
        input_(n.inputs[0],a)
        return n.outputs
    geom = node('NewGeometry',0,0)
    ray = vec('REFLECT',1,-1.7,geom.outputs['Incoming'],geom.outputs['Normal'])
    r_y = split(ray,2,-1.7)[1]
    delta = vec('SUBTRACT',1,0,geom.outputs['Position'],(0.,0.,0.))
    path = _PORT if port else _STARBOARD
    origin = delta.node.inputs[1]
    origin.node.label = 'Pressure glazing highlight'
    _key(origin,'default_value', [(f,(x,y,z)) for f,x,y,z,_ in path])
    offset = split(delta,2,0)[1]
    d = op('DIVIDE',3,-1.2,offset,r_y)
    h = vec('SUBTRACT',5,0,delta,vec('SCALE',4,-1.2,ray,d))
    dx,_,z = split(h,6,0)
    # Local osculating parabola of a glint around the side of the bubble.
    u = op('MULTIPLY',7,0,dx,1. if port else -1.)
    v = op('MULTIPLY_ADD',7,-1.4,z,3.32,.47)
    cross = op('MULTIPLY_ADD',8,0,v,z,u)
    def lobe(a, radius, x, y):
        norm = op('MULTIPLY',x,y,a,1./radius)
        amount = op('MULTIPLY',x+1,y,norm,norm)
        return op('POWER',x+2,y,.36787944,amount)
    # Soft out-of-focus return, and a narrower line in its shoulder.
    broad = lobe(cross,.051,9,0)
    dogleg = op('ADD',9,-1.4,cross,.022)
    strip = lobe(dogleg,.011,10,-1.4)
    # The outer plate carries a weaker, softer secondary reflection.
    ghost = lobe(op('SUBTRACT',9,1.45,cross,.011),.013,10,1.45)
    pair = op('MULTIPLY_ADD',13,1.45,ghost,.36,strip)
    combined = op('MULTIPLY_ADD',13,0,broad,.42,pair)
    length = lobe(z,.084,9,-2.85)
    radiance = op('MULTIPLY',14,0,combined,length)
    strength = op('MULTIPLY',15,0,radiance,0.)
    _key(strength.node.inputs[1],'default_value',
         [(f,(.0132 if port else .0118)*gain) for f,_,_,_,gain in path])
    camera = node('LightPath',15,-1.4).outputs['Is Camera Ray']
    brightness = op('MULTIPLY',16,0,strength,camera)
    sheen = node('Emission',17,0)
    sheen.label='Specular return only'
    sheen.inputs[0].default_value=(.70,.865,1.,1.)
    input_(sheen.inputs[1],brightness)
    add = node('AddShader',18,1)
    input_(add.inputs[0],surface)
    input_(add.inputs[1],sheen.outputs[0])
    input_(out.inputs[0],add.outputs[0])
    layer.cycles.emission_sampling='NONE'
    ob.active_material=layer
    return 1


def apply():
    """Make the set that is in the scene move."""
    for label, action in (('Brow flood',_lean), ('Shoulder',_shoulder), ('Reference tray',_tray),
                          ('Port return', lambda: _glancing('LEFT')),
                          ('Starboard return', lambda: _glancing('RIGHT'))):
        try:
            print('MOTION %s · objects reached %d' % (label, action()))
        except Exception as exc:
            print('MOTION %s · objects reached 0 (%s)' % (label, exc))
