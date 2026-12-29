"""F  •  Touch pressure. The glass, the knuckles and the tape."""
from math import asin, atan, atan2, hypot, pi, radians
import bpy
from mathutils import Vector, Euler, Matrix, Quaternion
import base
import craft
import filmlook
import shot_s3_hand


LENS = 55.
IRIS = 10.
KNUCKLE = (32.912,-.516,-.133)
PAD = (32.964,-.471,-.125)
FLANGE = (32.826,-.156,-.394)

# Keep the head and tail of the camera travel outside the cut. A second
# movement across the rack continues under the tilt into the opening.
def _ease(f, a, b):
    t = max(0., min(1., (f-a)/(b-a)))
    return t*t*t*(10.+t*(-15.+6.*t))


def _marks():
    # Local frame, lens centre, position of the grip across and down the
    # frame and the point to focus on. These tracks are sampled at build
    # time. The only rig required for projection is the camera itself.
    for f in range(-3,156,3):
        back = _ease(f,-11,93)
        across = _ease(f,36,138)
        sink = _ease(f,54,117)
        eye = (33.306+.075*back-.331*across,
               -.889-.158*back-.228*across,
               .066-.003*back-.061*sink)
        u = .653-.143*_ease(f,-10,84)-.060*_ease(f,66,135)
        v = (.637-.083*back-.048*_ease(f,50,93)
             -.222*_ease(f,70,130)-.039*_ease(f,99,159))
        # From this side the dial, skin and milled edge nearly share a
        # plane. Follow the tension from joint to pad and into the pen.
        point = Vector(base.WRIST).lerp(Vector(KNUCKLE),.18+.59*_ease(f,13,74))
        point = point.lerp(Vector(PAD),_ease(f,63,94))
        point = point.lerp(Vector(base.INK),_ease(f,78,96))
        point = point.lerp(Vector(FLANGE),.89*_ease(f,100,124))
        yield f, eye, u, v, point


def _compose(eye, u, v):
    # Pitch and yaw to frame a given point with a level spherical lens.
    d = (Vector(base.GRIP)-Vector(eye)).normalized()
    x, y = (u-.5)*36/LENS, (.5-v)*20.25/LENS
    length = hypot(x, y, 1.)
    pitch = asin(d.z*length/hypot(1.,y)) - atan(y)
    yaw = atan2(-d.x,d.y)+asin(x/(length*hypot(d.x,d.y)))
    return Euler((pi/2+pitch,0.,yaw), 'XYZ')


def _camera(cam):
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    data.sensor_fit, data.sensor_width = 'HORIZONTAL', 36
    data.lens = LENS
    data.shift_x = data.shift_y = 0.
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    filmlook.dof(cam, 'close', IRIS)
    for f, pos, u, v, focus in _marks():
        rot = _compose(pos,u,v)
        cam.location, cam.rotation_euler = pos, rot
        cam.keyframe_insert('location',frame=f)
        cam.keyframe_insert('rotation_euler',frame=f)
        front = rot.to_matrix() @ Vector((0,0,-1))
        data.dof.focus_distance = (Vector(focus)-Vector(pos)).dot(front)
        data.keyframe_insert('dof.focus_distance',frame=f)
        # Close down one stop during the pull so the upper dial and
        # index survive in softer focus above the two sharp platters.
        data.dof.aperture_fstop = IRIS + 4.*_ease(f,75,119)
        data.keyframe_insert('dof.aperture_fstop',frame=f)
    # The weight of the mount filters the aircraft vibration.
    for axis, amplitude, period in [(0,.00095,31),(2,.00115,38)]:
        craft.sway(cam, 'rotation_euler', axis, amplitude, period, 64+axis,
                   frame=f)


def _trim(name, stops, tint=None):
    o = bpy.data.objects.get(name)
    if not o or o.type != 'LIGHT':
        return
    o.data.exposure += stops
    if tint:
        o.data.color = tint
    return o.data


def _catch(sc, name, pos, target, size, color, cone, roll, watts, bounces=1):
    ld = bpy.data.lights.new('S3_'+name,'AREA')
    light = bpy.data.objects.new(ld.name,ld)
    sc.collection.objects.link(light)
    light.location = pos
    ray = Vector(target) - Vector(pos)
    light.rotation_euler = ray.to_track_quat('-Z','Y').to_euler()
    light.rotation_euler.rotate_axis('Z',radians(roll))
    ld.shape = 'ELLIPSE'
    ld.size, ld.size_y = size
    ld.spread = radians(cone)
    ld.cycles.max_bounces = bounces
    ld.color, ld.energy = color, watts
    return light


def _flag(light, objects):
    # Flag reflections from the neighbouring paintwork.
    group = bpy.data.collections.new(light.name+'_receivers')
    for ob in objects:
        group.objects.link(ob)
    if group.objects:
        light.light_linking.receiver_collection = group
    else:
        light.data.energy = 0.


def _reflect(light, stops):
    for f, gain in stops:
        light.data.exposure = gain
        light.data.keyframe_insert('exposure',frame=f)


def _sweep(lamp):
    # The line comes off the index, glances across the witness mark,
    # clears the nail and touches the upper hem above the supply reel.
    # Sample the bend in the original path in grip coordinates, mm.
    for f, hit, offset, roll in (
        (102,(-10,-43,  2),(239,-108,210),-37),
        (106,(  6,-32,  0),(233,-112,182),-39),
        (108,( 13,-26,  2),(220,-119,168),-40),
        (109,( 16,-23,  2),(211,-126,161),-41),
        (111,( 21,-16, -6),(191,-157,152),-41),
        (114,( 21,-21,-26),(146,-206,135),-38),
        (117,( 14,-16,-44),(111,-253,107),-34),
        (121,(-28, 61,-84),(102,-329, 75),-30),
        (125,(-79,100,-107),(198,-400,76),-29),
    ):
        d = Vector(offset)*.001
        lamp.location = Vector(base.GRIP) + Vector(hit)*.001 + d
        q = (-d).to_track_quat('-Z','Y') @ Quaternion((0,0,1), radians(roll))
        if q.w < 0:
            q.negate()
        lamp.rotation_quaternion = q
        lamp.keyframe_insert('location',frame=f)
        lamp.keyframe_insert('rotation_quaternion',frame=f)

    # Preserve the story-beat Concorde cabin sunlight sweep across fingers (f102) -> panel (f115),
    # keeping beam quiet before f094 (zero f082 dorsal spill) and gently attenuated (-1.7 stops,
    # soft warm daylight spread) so f102 fingers stay warmly shaded with zero white highlight clipping
    # and f115 has zero harsh white streak under the fingertips
    _reflect(lamp, ((74,-5.0),(92,-4.0),(97,-0.80),(102,-0.65),(110,-0.45),(115,-0.55),(121,-0.30)))
    blade = lamp.data
    blade.size_y = .118
    for f, cone in ((74,.016),(92,.032),(98,.092),(115,.108)):
        blade.spread = cone
        blade.keyframe_insert('spread',frame=f)
    for f, tint in ((95,(.72,.88,.96)),(110,(.78,.89,.94)),
                    (121,(.86,.91,.90))):
        blade.color = tint
        blade.keyframe_insert('color',frame=f)

    # Past the focus of the fan, let the stray rays between fingers
    # die away before they can make a second blue spot on the cabinet.
    nt = blade.node_tree
    path = nt.nodes.new('ShaderNodeLightPath')
    path.location = (-930,-630)
    fade = nt.nodes.new('ShaderNodeMapRange')
    fade.interpolation_type = 'SMOOTHERSTEP'
    fade.clamp = True
    fade.location = (-575,-455)
    for j, value in enumerate((.425,.525,1.,.018), 1):
        fade.inputs[j].default_value = value
    nt.links.new(path.outputs['Ray Length'],fade.inputs[0])
    gain = nt.nodes.new('ShaderNodeMath')
    gain.operation = 'MULTIPLY'
    gain.location = (-194,-159)
    strength = nt.nodes['Emission'].inputs['Strength']
    nt.links.new(strength.links[0].from_socket,gain.inputs[0])
    nt.links.new(fade.outputs[0],gain.inputs[1])
    nt.links.new(gain.outputs[0],strength)


def _lights(sc):
    # Leave the skin in the window's penumbra. Preserve the falloff from
    # the shared grade and live wattage curves on the travelling line.
    for name, delta in (
        ('Panes_inboard',-1.17), ('Pearl_edge',-1.17), ('Aft_window',-1.17),
        ('Cuff',-1.17), ('Deck_bounce',-.84), ('Side_bounce',-1.81),
        ('Paper',-1.59), ('Watch',-1.07), ('Nib',-1.10),
        ('Slot_return',-.38), ('Slot_bounce',-.55), ('VU_bounce',-.4),
    ):
        _trim('LOOK_'+name, delta)
    _trim('LOOK_Knurl', .81, (1.,.724,.395))
    _trim('LOOK_Knuckle', -.96, (.315,.69,1.))
    _trim('LOOK_Paper_return', -.035, (1.,.63,.365))
    fingers = bpy.data.objects.get('LIFE_LAMP_Fingers')
    if fingers and fingers.type == 'LIGHT' and fingers.data.use_nodes:
        _sweep(fingers)
    # Keep a soft warm cabin-sunlight sweep kissing the left reel across f130-f145 without white clipping
    _trim('LIFE_LAMP_Glint', -1.95)

    dial = _catch(sc, 'Crystal', (32.519,-.741,.135), base.WRIST,
                  (.134,.039), (.819,.928,1.), 23,-12,.072,4)
    _flag(dial, (o for o in sc.objects if o.name.startswith('HAND_') and o.parent
                 and o.parent.name.startswith(('HAND_Timepiece','HAND_Seconds',
                                              'HAND_Minutes','HAND_Hours'))))
    _reflect(dial, ((-6,0.),(24,-.06),(46,-.46),(73,-1.87),(106,-2.85),(144,-3.77)))

    # Diffuse return from the recorder below the curled fingertips.
    fill = _catch(sc, 'Recorder', (33.035,-.643,-.354), (32.913,-.49,-.22),
                  (.128,.067), (1.,.89,.79), 43,5,.004,1)
    fill.visible_glossy = False
    _flag(fill, (bpy.data.objects['HAND_'+n] for n in
                 ('Operator', 'Long nail', 'Ring nail', 'Little nail',
                  'Long fold', 'Ring fold', 'Little fold', 'Index nail', 'Thumb nail')))
    # A cool reflection off the shoulder of the rack and a warmer one
    # from inside the slot, each grazing one side of the hand.
    edge = _catch(sc, 'Edge', (33.008,-.428,.016), (32.939,-.487,-.120),
                  (.093,.036), (.547,.837,1.), 47,-24,.010,3)
    _reflect(edge, ((1,-.33),(53,0.),(93,-.16),(132,-1.05),(154,-1.26)))
    _catch(sc, 'Ledge', (33.142,-.567,-.224), (32.979,-.46,-.16),
           (.082,.091), (1.,.782,.535), 49,6,.0043,2)
    wire = _catch(sc, 'Ferrule', (32.949,-.366,-.090), (33.043,-.390,-.108),
                  (.010,.12), (.55,.74,1.), 70,-12,.0135)
    _flag(wire, (o for o in sc.objects if o.name.startswith((
        'HAND_Bow','HAND_Ferrule','HAND_Crimp','HAND_Grip mark','HAND_Boot',
        'HAND_Relief','HAND_Eye','HAND_Wire stop','HAND_Bush'))))
    _catch(sc, 'Lead_shadow', (33.076,-.524,-.033), (33.029,-.384,-.112),
           (.031,.088), (.673,.82,.931), 29,-13,.0037)
    # A little of the upper meter on the capillary as the pen hunts.
    pen = _catch(sc, 'Pen', (33.066,-.511,-.062), (33.140,-.401,-.152),
                 (.026,.043), (1.,.757,.557), 27,-30,.00186,2)
    _reflect(pen, ((1,-.96),(63,-.59),(93,.07),(106,.35),(126,-1.03),(147,-2.19)))


def _tint(name, rgb):
    # Keep all existing wear, roughness and bump maps.
    material = bpy.data.materials.get(name)
    if not material or not material.use_nodes:
        return
    tree = material.node_tree
    colour = tree.nodes['Principled BSDF'].inputs['Base Color']
    if colour.is_linked:
        old = colour.links[0].from_socket
        node = tree.nodes.new('ShaderNodeMixRGB')
        node.location = old.node.location + Vector((184,54))
        node.blend_type = 'MULTIPLY'
        node.inputs[0].default_value = 1.
        node.inputs[2].default_value = (*rgb,1.)
        tree.links.new(old, node.inputs[1])
        tree.links.new(node.outputs[0], colour)


def _details():
    # The drive, crank, fingertips and cable already share a 14.8 degree
    # stroke. Clock the inlay into the clear quadrant. Foreshortening
    # otherwise cancels most of that stroke as we pass the wheel.
    offset = radians(-52)
    turn = Matrix.Rotation(offset, 3, 'Y')
    for name in ('HAND_Index', 'HAND_Index recess'):
        mark = bpy.data.objects.get(name)
        if mark:
            mark.location = turn @ mark.location
            mark.rotation_euler.y += offset
            mark.scale.z *= 1.28

    # Use the existing low window return to rake the two strips of
    # locating tape, the fastener underneath and the tape speed plate.
    lip = bpy.data.objects.get('LOOK_Lip')
    if lip:
        lip.location = (32.501,-.454,-.232)
        lip.rotation_euler = (Vector((32.75,-.35,-.195))-lip.location).to_track_quat('-Z','Y').to_euler()
        lip.data.size, lip.data.size_y = .064, .417
        lip.data.spread = radians(36)
        lip.data.color = (.568,.862,.771)
        lip.data.energy = .0116
    _tint('LONDON_Indigo',(.77,1.62,1.01))
    _tint('HAND_Plate.rack',(1.14,1.09,.94))
    _tint('TAPE_Cloth',(1.35,1.16,.57))
    _tint('HAND_Countermark',(1.28,1.32,1.5))
    strip = bpy.data.objects.get('TAPE_Tape base')
    if strip and strip.active_material:
        green = strip.active_material.copy()
        green.name = 'S3_Rate strip'
        green.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.017,.116,.057,1.)
        strip.active_material = green
    # Gentle roughness lift on reel metals so warm sunlight sweep kisses the left reel cleanly without clipping.
    for mname, r_add in (('TAPE_Burnish', 0.10), ('TAPE_Silver', 0.12), ('TAPE_Rim', 0.08), ('TAPE_Alloy', 0.08), ('TAPE_Roller.chrome', 0.08)):
        mat = bpy.data.materials.get(mname)
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        pb = nt.nodes.get('Principled BSDF')
        if not pb:
            continue
        r_in = pb.inputs['Roughness']
        if r_in.is_linked:
            src = r_in.links[0].from_socket
            add_r = nt.nodes.new('ShaderNodeMath')
            add_r.operation = 'ADD'
            add_r.use_clamp = True
            add_r.inputs[1].default_value = r_add
            nt.links.new(src, add_r.inputs[0])
            nt.links.new(add_r.outputs[0], r_in)
        else:
            r_in.default_value = min(0.72, r_in.default_value + r_add)
    # Slightly more aged binder under the minute track, preserving
    # the dial's existing speckles and the radial brushing underneath.
    dial = bpy.data.materials.get('HAND_Dial')
    if dial and dial.use_nodes:
        for n in dial.node_tree.nodes:
            if n.type == 'MATH' and n.operation == 'ADD':
                k = n.inputs[1]
                if not k.is_linked and abs(k.default_value+2.354)<.001:
                    k.default_value = -2.19
                if not k.is_linked and abs(k.default_value+6.162)<.001:
                    k.default_value = -5.89


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _details()
    import shot_s3_biomech
    _, size = shot_s3_biomech.fit_reach_s3(sc)
    shot_s3_hand.pose_grip(sc, closeup=True, size=size)
    _lights(sc)
    samples = sc.cycles.samples
    filmlook.quality(sc, 'close')
    sc.cycles.samples = samples
    filmlook.motion_blur(sc, shutter=.33)
    sc.frame_set(sc.frame_start)
