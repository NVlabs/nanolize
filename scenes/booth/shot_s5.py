"""S5  |  Runaway. Look up through the open magazine at the last fold."""

from math import asin, atan, atan2, cos, pi, sin, sqrt

import bpy
import numpy as np
from mathutils import Matrix, Vector
import base as b
import craft
import filmlook


LENS = 40.0
STOP = 11.0
ROLL = -.086
SHUTTER = .026

# Stations relative to the take-up spindle, then its position in the picture.
# The case stays put in the booth. The camera goes down and a little closer.
STATIONS = (
    (1,  (.812, -.389, -.351), .470, .507),
    (46, (.762, -.373, -.387), .505, .494),
    (92, (.712, -.357, -.423), .540, .481),
)
# Stay between the edge of the stock and the near casting, biasing focus
# towards each pass. The lens never has to track all 30 cm of the excursion.
FOCUS = ((1, 1.028), (29, .841), (46, .968),
         (63, .819), (76, .910), (92, .793))


def hub(x, y, z):
    a, f, h = b.LOWER
    return b.M(0, a + x, f + y, h + z)


def _station(cam, frame, offset, u, v):
    origin = hub(*offset)
    ray = (hub(0, 0, 0) - origin).normalized()
    # Place the spindle on the specified ray with no lens shift. A small
    # constant bank brings the two catches close to the same height.
    x, y = (u - .5) * 36 / LENS, (.5 - v) * 20.25 / LENS
    x, y = x * cos(ROLL) - y * sin(ROLL), x * sin(ROLL) + y * cos(ROLL)
    pitch = asin(ray.z * sqrt(1 + x*x / (1 + y*y))) - atan(y)
    pan = atan2(-ray.x, ray.y) + atan2(x, cos(pitch) - y * sin(pitch))
    cam.location = origin
    cam.rotation_euler = (pi/2 + pitch, 0, pan)
    cam.rotation_euler = (cam.rotation_euler.to_matrix() @ Matrix.Rotation(ROLL, 3, 'Z')).to_euler()
    cam.keyframe_insert('location', frame=frame)
    cam.keyframe_insert('rotation_euler', frame=frame)


def _key_shape(owner, interpolation):
    ad = owner.animation_data
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(ad.action_slot)
            if not bag:
                continue
            for fc in bag.fcurves:
                for key in fc.keyframe_points:
                    key.interpolation = interpolation
                    if interpolation == 'BEZIER':
                        key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
                fc.update()


def _camera(cam):
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    cam.data.lens = LENS
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.sensor_width = 36
    cam.data.shift_x = cam.data.shift_y = 0
    cam.data.dof.focus_object = None
    cam.data.dof.aperture_blades = 8
    for station in STATIONS:
        _station(cam, *station)
    for frame, distance in FOCUS:
        cam.data.dof.focus_distance = distance
        cam.data.dof.keyframe_insert('focus_distance', frame=frame)
    _key_shape(cam, 'LINEAR')
    _key_shape(cam.data, 'BEZIER')
    # The last camera pose is still current when adding the noise modifiers.
    craft.sway(cam, 'rotation_euler', 0, .00129, 29, 18, frame=92)
    craft.sway(cam, 'rotation_euler', 2, .00130, 36,  9, frame=92)
    filmlook.dof(cam, 'close', STOP)


def _receivers(name, objects):
    if not objects:
        return None
    receivers = bpy.data.collections.new('S5_' + name)
    for ob in objects:
        receivers.objects.link(ob)
    return receivers


def _return(name, receivers, offset, target, wh, rgb, watts):
    if receivers is None:
        return
    ld = bpy.data.lights.new('S5_' + name, 'AREA')
    ld.energy = watts
    ld.color = rgb
    ld.shape = 'RECTANGLE'
    ld.size, ld.size_y = wh
    ld.cycles.max_bounces = 1
    ob = bpy.data.objects.new(ld.name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = hub(*offset)
    ob.rotation_euler = (hub(*target) - ob.location).to_track_quat('-Z', 'Y').to_euler()
    ob.light_linking.receiver_collection = receivers


def _spring(me):
    # On recovery give the free 12 cm a little more inward curl. Bend
    # about seven successive sections where the strip is still square
    # to the axle. Rotation preserves the pitches on the free tongue.
    count = len(me.vertices)
    attr = np.empty((count,3), dtype=np.float32)
    me.attributes['REELS_stock'].data.foreach_get('vector', attr.ravel())
    x,q = attr[:,0],attr[:,1]
    pivots = [np.argmin(abs(x) + abs(q-s)) for s in np.linspace(.123,.143,7)]
    co = np.empty_like(attr)
    for key in me.shape_keys.key_blocks:
        if not key.name.startswith('strike_'):
            continue
        bend = {'07':.095,'08':.304,'09':.185,'10':.062}.get(key.name[-2:],0)
        if not bend:
            continue
        key.data.foreach_get('co',co.ravel())
        t = bend / len(pivots)
        rot = np.array(((cos(t),sin(t)),(-sin(t),cos(t))), dtype=np.float32)
        for i in pivots:
            free = q < q[i]
            centre = co[i,1:]
            co[free,1:] = (co[free,1:] - centre) @ rot + centre
        key.data.foreach_set('co',co.ravel())


def _stock():
    # The reel could be mounted at any angle when it was threaded.
    # Index the casting under the existing loose end, preserving both
    # the film transport and the precise moments of contact with the rim.
    rotor = bpy.data.objects.get('REELS_I_lower_reel')
    film = bpy.data.objects.get('REELS_I_lower_travelling_stock')
    if not rotor or not film:
        return
    phase = -.34
    rotor.delta_rotation_euler.x = phase
    lid = bpy.data.materials.get('MOTION_Flange light lower')
    if lid and lid.node_tree.animation_data:
        for curve in lid.node_tree.animation_data.action.fcurves:
            if 'Reflected spoke angle' in curve.data_path:
                for point in curve.keyframe_points:
                    point.co.y += phase
                    point.handle_left.y += phase
                    point.handle_right.y += phase
                curve.update()

    # Cut the normals at the punched openings and the outside edges
    # before solidifying. A smooth transition into the sidewalls makes
    # the flat margins read like rolled piping in the inspection light.
    me = film.data
    _spring(me)
    counts = [0] * len(me.edges)
    for loop in me.loops:
        counts[loop.edge_index] += 1
    for e, count in zip(me.edges, counts):
        if count == 1:
            e.use_edge_sharp = True
    me.update()
    film.modifiers['Safety base'].thickness = .00015

    # Preserve the original 4.75 mm pitch, KS punch and dirt coordinates.
    # Scored cream leader with a hard acetate glint and transmitting edges.
    for slot, rough, clear in ((1,.127,.45), (2,.126,.59), (5,.19,.26), (6,.15,.25)):
        mat = me.materials[slot].copy()
        me.materials[slot] = mat
        mat.name = 'S5_' + mat.name
        tree = mat.node_tree
        p = tree.nodes.get('Principled BSDF')
        for key in ('Roughness','Normal'):
            socket = p.inputs[key]
            if socket.is_linked:
                src = socket.links[0].from_node
                if key == 'Roughness':
                    src.inputs[3].default_value = rough + .083
                    src.inputs[4].default_value = rough - .083
                else:
                    src.inputs['Strength'].default_value *= .41
            elif key == 'Roughness':
                socket.default_value = rough
        p.inputs['Metallic'].default_value = 0
        p.inputs['IOR'].default_value = 1.48
        p.inputs['Specular IOR Level'].default_value = .73
        if slot == 6:  # stripe just inboard of the soundtrack perforations
            for node in tree.nodes:
                if node.type == 'VALTORGB':
                    for e in node.color_ramp.elements:
                        r,g,blue,a = e.color
                        e.color = (.32*r,.77*g,.92*blue,a)
        out = tree.nodes.get('Material Output').inputs[0]
        bsdf = out.links[0].from_socket
        base = tree.nodes.new('ShaderNodeBsdfTransparent')
        base.inputs[0].default_value = (1,.908,.72,1)
        blend = tree.nodes.new('ShaderNodeMixShader')
        blend.inputs[0].default_value = clear
        tree.links.new(bsdf,blend.inputs[1])
        tree.links.new(base.outputs[0],blend.inputs[2])
        tree.links.new(blend.outputs[0],out)
    roll = bpy.data.materials['REELS_roll'].node_tree.nodes.get('Principled BSDF')
    roll.inputs['Specular IOR Level'].default_value = .302


def _light_reel(sc):
    # Flag the reflections from the stairs, the arc and the service bulb.
    # Exposure trims leave the cue curves and all emitter colours intact.
    for name, delta in (
        ('REELS_LAMP_I_service', -2.75), ('LOOK_motor return', -3.89),
        ('GATE_LAMP_thread_I', -.77), ('ROOM_LAMP_stairs', -3.95),
        ('LOOK_dirty port', -2.5), ('ROOM_LAMP_indirect', -.85),
        ('LOOK_paper return', -1.22), ('LOOK_opal return', -1.0),
        ('LOOK_east plaster', -.75), ('LOOK_landing wall', -.6),
    ):
        lamp = bpy.data.objects.get(name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.exposure += delta

    lower = [o for o in sc.objects if o.type in {'MESH', 'CURVE'}
             and o.name.startswith('REELS_I_lower_')]
    tail = _receivers('stock', [o for o in lower if 'travelling_stock' in o.name])
    # Keep the lid and its pressed rib in ambient light. The rib would
    # otherwise make a second bright circle right beside the film.
    door = bpy.data.objects.get('REELS_I_lower_door')
    lid = set(door.children_recursive) if door else set()
    reel = _receivers('magazine', [o for o in lower if o not in lid
                                   and 'travelling' not in o.name])
    # Light the emulsion along the service lamp axis and from the sill below.
    # At the top it passes the cool reflection off the sound motor, then
    # the small warm pool between the two fire rollers.
    _return('inspection', tail, (.227,-.303,.212), (.023,.03,.04),
            (.111,.171), (1,.575,.264), 2.14)
    _return('sill', tail, (.257,.095,-.24), (.03,-.10,-.04),
            (.18,.25), (1,.708,.43), .83)
    _return('edge', tail, (.125,.150,.238), (.026,.135,.105),
            (.041,.154), (.61,.80,1), .385)
    _return('throat', tail, (.082,.077,.177), (.012,.123,.182),
            (.042,.050), (1,.795,.502), .098)
    # Two narrow reflections across the dark winding, left and right.
    _return('door return', reel, (.249,.186,.124), (.020,.10,-.09),
            (.028,.204), (.345,.64,1), .137)
    _return('service reflection', reel, (.16,-.259,-.007), (.02,-.11,-.08),
            (.031,.127), (1,.57,.272), .153)
    _return('floor return', reel, (.16,-.163,-.438), (.0,-.05,-.165),
            (.175,.31), (1,.785,.62), .455)
    # Warm return off the lip of the magazine up to the fire trap.
    trap = _receivers('guides', [o for o in lower if (o.parent and 'idler' in o.parent.name)
                       or o.name.startswith(('REELS_I_lower_shoe','REELS_I_lower_side_rail',
                                             'REELS_I_lower_flame_trap'))])
    _return('trap', trap, (.155,.04,.178), (.02,.11,.234),
            (.069,.031), (1,.578,.291), .062)
    # The reveal of the open stair door grazes the green dado.
    blocks = _receivers('west', [o for o in sc.objects
                      if o.name.startswith(('ROOM_Painted CMU West','ROOM_Pointing West'))])
    inv = b.MATS[0].inverted()
    def local(x,y,z):
        return inv @ Vector((x,y,z)) - Vector(b.LOWER)
    _return('landing reveal', blocks, local(b.LEFT+.285,-.99,1.07),
            local(b.LEFT,-.22,.77), (.32,.75), (.73,1,.81), .38)


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _stock()
    _light_reel(sc)
    # Keep the common negative, grain and halation. A longer exposure
    # smears the two rails into continuous stripes on the final turn.
    filmlook.motion_blur(sc, SHUTTER)
    cap = sc.cycles.samples
    filmlook.quality(sc, 'close', threshold=.034)
    # Opaque steel and wound print dominate this angle. Protect the
    # close specular paths but trim the last two indirect bounces.
    sc.cycles.max_bounces = 6
    sc.cycles.samples = cap
    sc.frame_set(sc.frame_start)
