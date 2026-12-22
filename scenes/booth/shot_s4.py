"""The missed cue. Look through the upper glass and wait for the changeover."""
import math
from random import Random
import bpy
from mathutils import Vector
import base
import filmlook

# Metres. A little of the approach belongs before the cut.
START = (.052, -.343, 1.616)
STOP = (.051, -.262, 1.551)
AIM_IN = (-3.42, 23.64, -2.12)
AIM_OUT = (-3.18, 23.64, -2.22)
LENS = 30.5
FOCUS = 13.5
FSTOP = 8.


def _camera(camera):
    camera.animation_data_clear()
    data = camera.data
    data.animation_data_clear()
    camera.rotation_mode = 'XYZ'
    data.lens = LENS
    data.sensor_width = 36.
    data.dof.focus_object = None
    data.dof.focus_distance = FOCUS
    data.dof.aperture_blades = 7
    filmlook.dof(camera, 'medium', FSTOP)

    # The glass and the edges of the reveals expand out of the way of the
    # shaft. Ease into the stop before the cue. Let the print make the cut.
    for frame, location, mark in ((-26, START, AIM_IN), (86, STOP, AIM_OUT)):
        camera.location = location
        axis = Vector(mark) - Vector(location)
        camera.rotation_euler = axis.to_track_quat('-Z', 'Y').to_euler('XYZ')
        camera.keyframe_insert('location', frame=frame)
        camera.keyframe_insert('rotation_euler', frame=frame)
    for fc in camera.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'BEZIER'
            k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
        if fc.data_path == 'rotation_euler' and fc.array_index != 1:
            noise = fc.modifiers.new('NOISE')
            noise.strength = .00096
            noise.scale = 43 + fc.array_index * 6
            noise.phase = 31.33 + fc.array_index * 5.3
            noise.depth = 1


def _reflected_colour(rgb, white):
    """Match the dye cast that PRINT measured on each positive.

    Keep the tint of the reflecting surface, relative to the open gate.
    These values are sampled once here and stored on the new lights.
    """
    lamp = bpy.data.objects.get('PRINT_LAMP_return')
    if lamp and lamp.type == 'LIGHT':
        ad = lamp.data.animation_data
        if ad and ad.action:
            curves = [ad.action.fcurves.find('color', index=i) for i in range(3)]
            if all(curves):
                ref = [max(.1, c.evaluate(white)) for c in curves]

                def tint(f):
                    col = [a * c.evaluate(f) / b for a, c, b in zip(rgb, curves, ref)]
                    peak = max(1., max(col))
                    return tuple(v / peak for v in col)

                return tint
    return None


def _area(name, position, target, size, rgb, watts, spread, response=None):
    ld = bpy.data.lights.new('S4_' + name, 'AREA')
    lamp = bpy.data.objects.new(ld.name, ld)
    bpy.context.scene.collection.objects.link(lamp)
    lamp.location = position
    lamp.rotation_euler = (Vector(target)-Vector(position)).to_track_quat('-Z', 'Y').to_euler()
    ld.shape = 'RECTANGLE'
    ld.size, ld.size_y = size
    ld.color = rgb
    ld.energy = watts
    ld.spread = math.radians(spread)
    ld.cycles.max_bounces = 1
    if response:
        # setup_shot has already shifted the film clock. Key in local frames.
        offset = base.OFFSETS['S4']
        tint = _reflected_colour(rgb, base.WHITE-offset)
        for f in range(0, base.WHITE-offset+2):
            level = base.light_level(offset+f)
            if name == 'Canopy reflection':
                level = .064 + .936*level
            ld.energy = watts * level ** response
            ld.keyframe_insert('energy', frame=f)
            if tint:
                ld.color = tint(f)
                ld.keyframe_insert('color', frame=f)
        for fc in ld.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = 'CONSTANT'
    return lamp


def _aisle():
    # The hood casts its light down onto the worn strip of carpet.
    guides = [o for o in bpy.context.scene.objects
              if o.name.startswith('HALL_Shielded aisle guide') and o.location.x > 0]
    if not guides:
        return
    guide = max(guides, key=lambda o:o.location.y)
    p = guide.matrix_world @ Vector((-.108, .207, .328))
    _area('Aisle guide', p, p+Vector((-1., .05, -.46)), (.115, .043),
          (1., .29, .068), 2.7, 155)
    for m in guide.data.materials:
        if m and m.use_nodes and m.name.startswith('HALL_EMIT_foot'):
            for n in m.node_tree.nodes:
                if n.type == 'BSDF_PRINCIPLED':
                    n.inputs['Emission Strength'].default_value = 1.16


def _light(sc):
    sc.view_settings.exposure += .09
    # Keep the reflection of the cue sheet from veiling the screen.
    for name, ev in (('LOOK_paper return', -1.6), ('PRINT_LAMP_return', -.96),
                     ('MOTION_Silver on the seat backs', .82)):
        o = bpy.data.objects.get(name)
        if o and o.type == 'LIGHT':
            o.data.exposure += ev
    # Concentrate the reflected light on the tops of the chairs. A second
    # softer return from the boards grazes the folds of the tabs.
    _area('Screen on seat backs', (.2,22.8,-.28), (.1,12.8,-3.22), (4.5,1.83),
          (.635,.794,1.), 103., 56, .56)
    _area('Off the boards', (-.48,21.75,-2.68), (-.12,23.23,.34), (5.68,.61),
          (1.,.58,.402), 64., 168, .49)
    # Part of the return reflected back down from the canopy covers the
    # rolled edges with a little colour, fading to black in the last rows.
    reflected = _area('Canopy reflection', (-1.46,6.35,2.42), (-1.87,12.87,-2.6),
                      (5.72,3.14), (.685,.826,1.), 131., 135, .49)
    # The moving silver strip on the water sweeps across the canopy too.
    # Its broader reflection settles as the last image leaves the gate.
    for frame,x in ((-10,-2.64),(36,-2.19),(87,-1.36),(111,-.67),(117,-.27)):
        reflected.location.x = x
        reflected.keyframe_insert('location',index=0,frame=frame)
    # Tucked up under the hood over the left exit. This and the amber
    # aisle marker hold their brightness when the picture goes dark.
    _area('Exit hood', (-6.066,20.41,-.982), (-6.19,20.42,-1.148), (.576,.012),
          (.36,1.,.64), .172, 163)
    _aisle()
    # The cold spill caught on the idle machine glances off the lower plate.
    echo = _area('Plate glint', (.267,-.355,1.305), (.131,.038,1.534), (.042,.027),
                 (.76,.845,1.), .0178, 130, .6)
    echo.data.shape = 'ELLIPSE'
    # Reflection of the brass work lamp along the worn inner jamb.
    _area('Brass return', (-.346,-.53,1.62), (-.155,.005,1.56),
          (.069,.128), (1.,.413,.118), .046, 81)
    # This eyeline sees only backscatter. Keep the changing bands of the
    # image and the air builder's own smoke and dust motion.
    gains = {'House air gain': 1.48, 'Fleck gain': 3.25, 'Smoke contrast': 1.48}
    for m in bpy.data.materials:
        if m.name.startswith('LIFE_EMIT_') and m.use_nodes:
            for name, factor in gains.items():
                n = m.node_tree.nodes.get(name)
                if n and n.type == 'VALUE':
                    n.outputs[0].default_value *= factor


def _wear():
    # A few runs of the older cloth remain among newer, darker covers.
    # Keep the arms planted on the rake. Tilt just the ply and its roll
    # about the fastenings at the bottom, once per linked mesh.
    rng = Random(7258)
    chairs = sorted((ob for ob in bpy.context.scene.objects
                     if ob.name.startswith('HALL_Seat ')),
                    key=lambda ob: ob.name)
    faded = set(rng.sample(chairs, round(.12*len(chairs))))
    tilted = set()
    for ob in chairs:
        ob.color = (1.,1.,1.,rng.uniform(.76,1.) if ob in faded else 0.)
        me = ob.data
        if me in tilted or ob.location.y < 9.3:
            continue
        tilted.add(me)
        # The front nine rows use the 13 by 10 rolled back section.
        angle = math.radians(rng.uniform(-2.95,2.95))
        sag = rng.uniform(-.053,.012)
        lean = rng.uniform(-.062,.062)
        for v in me.vertices[:130]:
            x,y,z = v.co
            h = max(0.,z-.42)
            v.co.y -= h*math.sin(angle)
            v.co.z += h*(sag+x*lean) + y*math.sin(angle)
        me.update()

    for label,colour,blend in [('Moquette',(.415,.139,.115,1.),.59),
                               ('Rose stock',(.41,.123,.079,1.),.53),
                               ('Bent ply',(.215,.093,.039,1.),.56)]:
        mat = bpy.data.materials.get('HALL_'+label)
        if not mat:
            continue
        nt = mat.node_tree
        p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        base_colour = p.inputs['Base Color']
        oi = next(n for n in nt.nodes if n.type == 'OBJECT_INFO')
        fade = nt.nodes.new('ShaderNodeMath')
        fade.operation = 'MULTIPLY'
        nt.links.new(oi.outputs['Alpha'],fade.inputs[0])
        fade.inputs[1].default_value = blend
        dye = nt.nodes.new('ShaderNodeMixRGB')
        nt.links.new(fade.outputs[0],dye.inputs[0])
        nt.links.new(base_colour.links[0].from_socket,dye.inputs[1])
        dye.inputs[2].default_value = colour
        nt.links.new(dye.outputs[0],base_colour)

    # Deepen the existing washed patches and dirt around the heads of
    # the bays. Retain the photographed limewash and its fine relief.
    for label in ('Oxide limewash','Claret plaster'):
        mat = bpy.data.materials.get('HALL_'+label)
        if not mat:
            continue
        nt = mat.node_tree
        p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        final = p.inputs['Base Color'].links[0].from_node
        if final.type == 'MIX_RGB' and final.blend_type == 'MULTIPLY':
            patina = final.inputs[0].links[0].from_node
            patina.inputs[0].links[0].from_node.inputs[0].default_value = .54
            final.inputs[2].default_value = (.24,.132,.081,1.)


def _house():
    # A low tungsten pilot in the existing opal side bowls. Limit its
    # throw to the wall just above the lip, including during the leader.
    for ob in list(bpy.context.scene.objects):
        if ob.name.startswith('HALL_Unlit wall bowl') and ob.location.y > 10.:
            side = 1 if ob.location.x > 0 else -1
            if side > 0 and ob.location.y < 14.:
                continue
            lip = ob.location + Vector((-.226*side,0,.17))
            glimmer = _area('Opal uplight',lip,lip+Vector((.115*side,0,.35)),
                            (.245,.15), (1.,.51,.218),
                            2.91 if ob.location.y < 14. else 2.07, 152)
            glimmer.data.cycles.max_bounces = 0
        elif ob.name.startswith(('LIFE_I_House_', 'LIFE_I_Draught_')):
            if ob.scale.x < .00112:
                ob.scale *= 1.38
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        if m.name.startswith(('HALL_Inlay', 'HALL_Green enamel', 'HALL_Dimmed opal')):
            p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
            if m.name.startswith('HALL_Dimmed'):
                tint, level = (1.,.423,.137), .192
                nt = m.node_tree
                xyz = nt.nodes.new('ShaderNodeSeparateXYZ')
                nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Generated'], xyz.inputs[0])
                glow = nt.nodes.new('ShaderNodeMapRange')
                glow.interpolation_type = 'SMOOTHSTEP'
                for i, value in enumerate((.086,.828,.029,level),1):
                    glow.inputs[i].default_value = value
                nt.links.new(xyz.outputs[2],glow.inputs[0])
                nt.links.new(glow.outputs[0],p.inputs['Emission Strength'])
            elif m.name.startswith('HALL_Inlay'):
                tint, level = (.47,1.,.665), .31
            else:
                tint, level = (.078,1.,.412), .026
            p.inputs['Emission Color'].default_value = (*tint,1.)
            p.inputs['Emission Strength'].default_value = level
            m.cycles.emission_sampling = 'NONE'

    screen = bpy.data.materials.get('PRINT_EMIT_picture')
    if screen:
        power = screen.node_tree.nodes['PRINT_screen gain'].inputs[1]
        white = base.WHITE - base.OFFSETS['S4']
        power.keyframe_insert('default_value',frame=white-1)
        power.default_value *= .67
        power.keyframe_insert('default_value',frame=white)

    # Keep the lens, field angles and screen coordinates locked together.
    # The longer sightline through the house picks up the layer over the stalls.
    mat = bpy.data.materials.get('LIFE_EMIT_I_projected_air')
    if mat:
        nt = mat.node_tree
        gain = nt.nodes['House air gain'].outputs[0]
        dst = gain.links[0].to_socket
        ramp = nt.nodes.new('ShaderNodeMapRange')
        ramp.inputs[1].default_value = 1.2
        ramp.inputs[2].default_value = 15.
        ramp.inputs[3].default_value = .87
        ramp.inputs[4].default_value = 3.12
        nt.links.new(nt.nodes['World metres'].outputs[1],ramp.inputs[0])
        depth = nt.nodes.new('ShaderNodeMath')
        depth.operation = 'MULTIPLY'
        nt.links.new(gain,depth.inputs[0])
        nt.links.new(ramp.outputs[0],depth.inputs[1])
        # More suspended haze in the upper half of the field. Follow the
        # existing vertical image coordinate, from -1 to 1 in the frustum.
        z = nt.nodes['World metres'].outputs[2]
        height = next(l.to_node for l in z.links
                      if l.to_node.type == 'MATH' and l.to_node.operation == 'SUBTRACT')
        v = next(l.to_node for l in height.outputs[0].links
                 if l.to_node.type == 'MATH' and l.to_node.operation == 'DIVIDE')
        upper = nt.nodes.new('ShaderNodeMapRange')
        upper.interpolation_type = 'SMOOTHSTEP'
        for i,value in enumerate((-.39,.82,.91,2.27),1):
            upper.inputs[i].default_value = value
        nt.links.new(v.outputs[0],upper.inputs[0])
        field = nt.nodes.new('ShaderNodeMath')
        field.operation = 'MULTIPLY'
        nt.links.new(depth.outputs[0],field.inputs[0])
        nt.links.new(upper.outputs[0],field.inputs[1])
        nt.links.new(field.outputs[0],dst)
        mat.cycles.volume_step_rate = 1.52


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _light(sc)
    _house()
    _wear()
    # Retain the common negative and the farm's sample ceiling.
    cap = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.04)
    sc.cycles.samples = cap
    filmlook.motion_blur(sc, .42)
    sc.frame_set(sc.frame_current)
