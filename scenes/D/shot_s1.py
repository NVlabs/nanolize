"""Between shoulders. Follow the blue in from C, then wait for the return sweep."""
from math import asin, atan, atan2, cos, radians, sin, sqrt
import bpy
from mathutils import Vector
import base
import craft
import filmlook

LENS = 26.9
STOP = 7.1
ENTRY = Vector((8.277, .116, .433))
EXIT = Vector((8.09, .033, .482))


def _axis(eye, x, y):
    """Put the blue catch at (x,y) on the 36 x 20.25 gate with level roll."""
    v = (base.RADAR_BLUE - eye).normalized()
    u, w = (x - .5) * 36 / LENS, (.5 - y) * 20.25 / LENS
    a = atan2(v.y, v.x) + asin(u / (v.xy.length * sqrt(1 + u*u + w*w)))
    b = asin(v.z * sqrt(1 + u*u / (1 + w*w))) - atan(w)
    return Vector((cos(a)*cos(b), sin(a)*cos(b), sin(b)))


def _camera(cam):
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    data.type = 'PERSP'
    data.sensor_width, data.sensor_fit = 36., 'HORIZONTAL'
    data.shift_x = data.shift_y = 0.
    data.clip_start, data.clip_end = .004, 1.2e6
    data.lens = LENS
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    filmlook.dof(cam, 'wide', STOP)
    # Let the microphone dip through the dust line before the dolly takes
    # over. Peak travel per frame near 39. Ease to a stop just past the cut.
    for f in range(-5, 74, 3):
        t = (f + 5) / 78
        s = t**3 * (5 - 9*t*t + 5*t**3)
        eye = ENTRY.lerp(EXIT, s)
        axis = _axis(eye, .419 + s*.011, .464 - s*.024)
        cam.location = eye
        cam.rotation_euler = axis.to_track_quat('-Z','Y').to_euler('XYZ', cam.rotation_euler)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        data.dof.focus_distance = (base.RADAR - eye).dot(axis) - .081
        data.keyframe_insert('dof.focus_distance', frame=f)
    # Less than two pixels of slow, irregular give in the mount.
    bpy.context.scene.frame_set(1)
    craft.sway(cam, 'rotation_euler', 0, amplitude=.00087, frames_per_swing=27, seed=376)
    craft.sway(cam, 'rotation_euler', 2, amplitude=.00068, frames_per_swing=34, seed=4)
    cam.animation_data.action.name = 'S1_Between shoulders'
    data.animation_data.action.name = 'S1_Plane of the phosphor'


def _dimmer(name, gain):
    ob = bpy.data.objects.get(name)
    if ob is None or ob.type != 'LIGHT':
        return
    lamp = ob.data
    ad = lamp.animation_data
    curve = ad.action.fcurves.find('energy') if ad and ad.action else None
    if curve is not None:
        for key in curve.keyframe_points:
            key.co_ui = (key.co.x, key.co.y * gain)
        curve.update()
    else:
        lamp.energy *= gain


def _balance():
    # Keep the pulse of daylight. Allow the hooded lights to take over
    # in the web of enamel between the scopes, well above the resting wrist.
    for name, gain in (
        ('Port pane', .54), ('Starboard pane', .72), ('Shield glass', .68),
        ('Lower horizon', .37), ('Window return', .52), ('Liner return', .97),
        ('Upper', .32), ('Projector return', .47), ('Map light', .24),
        ('Hood lip', .36), ('Quadrant return', .28), ('Phosphor spill', 2.30)
    ):
        _dimmer('LOOK_' + name, gain)
    for name, gain in (('port', .78), ('centre', 1.08), ('starboard', .82), ('trim', .20)):
        _dimmer('PANEL_LAMP_' + name, gain)


def _edge(name, position, target, size, rgb, power, spread, region):
    receivers = bpy.data.collections.get(region)
    if receivers is None:
        return
    d = bpy.data.lights.new('S1_' + name, 'AREA')
    d.shape = 'RECTANGLE'
    d.size, d.size_y = size
    d.color, d.energy = rgb, power
    d.spread = radians(spread)
    d.cycles.max_bounces = 1
    lamp = bpy.data.objects.new(d.name, d)
    bpy.context.scene.collection.objects.link(lamp)
    lamp.location = position
    lamp.rotation_euler = (Vector(target)-Vector(position)).to_track_quat('-Z','Y').to_euler()
    lamp.light_linking.receiver_collection = receivers
    return lamp


def _phosphor():
    # The soft return of the hot sector into the enamel. Follow the
    # actual trace with a short lag for persistence. Bake the position
    # once, preserving the original antenna timing.
    m = bpy.data.materials.get('SCOPES_EMIT_PPI')
    nt = m.node_tree if m else None
    spot = nt.nodes.get('Spot angle') if nt else None
    if not spot or not nt.animation_data or not nt.animation_data.action:
        return
    path = spot.outputs[0].path_from_id('default_value')
    curve = nt.animation_data.action.fcurves.find(path)
    if not curve:
        return
    lamp = _edge('Weather return', base.RADAR + Vector((.044, 0, 0)), base.RADAR,
                 (.066,.066), (1.,.312,.036), .030, 117, 'SCOPES')
    if lamp is None:
        return
    lamp.visible_glossy = False
    lamp.data.shape = 'DISK'
    for frame in range(-4,78):
        angle = (.50*curve.evaluate(frame-.875) + .32*curve.evaluate(frame-3.6)
                 + .18*curve.evaluate(frame-6.75))
        lamp.location = base.RADAR + Vector((.044, .061*sin(angle), -.043+.074*cos(angle)))
        lamp.keyframe_insert('location', frame=frame)
    lamp.animation_data.action.name = 'S1_Phosphor return'


def _edges():
    # Narrow reflections of the instrument lights, flagged off the glazing.
    _edge('Brow on the flex', (6.816,.072,.108), (7.29,.249,.121),
          (.087,.24), (1.,.485,.154), .43, 49, 'LIFE')
    _edge('Quadrant trim', (7.381,.176,-.083), (7.168,.001,-.199),
          (.173,.020), (1.,.571,.257), .008, 22, 'POWER')
    _edge('Port hood', (6.705,-.325,.106), (7.03,-.412,.017),
          (.254,.031), (1.,.357,.077), .013, 49, 'COLUMN')
    _edge('Projector lip', (6.685,.26,.025), (7.073,.429,-.044),
          (.113,.028), (1.,.515,.251), .016, 41, 'COLUMN')
    liner = bpy.data.objects.get('LOOK_Liner return')
    if liner:
        liner.location.y -= .215
    # The liner returns the blue from the side windows across the straps.
    _edge('Chart bay return', (7.97,.152,.494), (7.54,.295,.199),
          (.195,.152), (.48,.69,1.), .035, 54, 'CREW')
    _edge('Port liner fold', (7.995,-.14,.36), (7.64,-.353,.065),
          (.22,.16), (.37,.64,1.), .046, 37, 'CREW')


def _port_view():
    """Model the clean centre of the slider by direct transmission.
    Keep the pressure glass return and the green bond line near the seal.
    The two visor sights retain their full coating and reflections.
    """
    import bmesh
    pane = bpy.data.objects.get('SHELL_Port.Slider.Optical')
    if pane is None or not bpy.data.objects.get('AIR_EMIT_far.Horizon'):
        return
    mesh = pane.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    margin = bm.verts.layers.float['SHELL_Margin']
    edge = bm.verts.layers.float['SHELL_Edge']
    clean = [p for p in bm.faces if all(v[margin] < .09 and not v[edge] for v in p.verts)]
    bmesh.ops.delete(bm, geom=clean, context='FACES')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mat = pane.active_material.copy()
    mat.name = 'S1_Slider edge'
    pane.active_material = mat
    t = mat.node_tree
    n = t.nodes
    blend = n.new('ShaderNodeMapRange')
    blend.interpolation_type = 'SMOOTHSTEP'
    blend.inputs[1].default_value = .085
    blend.inputs[2].default_value = .284
    t.links.new(n['Close to seal'].outputs['Fac'], blend.inputs[0])
    mix = n.new('ShaderNodeMixShader')
    t.links.new(blend.outputs[0], mix.inputs[0])
    t.links.new(n['Unfiltered spill'].outputs[0], mix.inputs[1])
    t.links.new(n['Single pane'].outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], n['Shadow bypass'].inputs[1])


def _scope_light():
    # Widen the reflected aperture in ray space. Keep the raked mullion,
    # curved lower lip and registration as the camera moves through it.
    m = bpy.data.materials.get('SCOPES_EMIT_Tube glass')
    if m:
        t = m.node_tree
        sky = next(n for n in t.nodes if n.type == 'TEX_IMAGE'
                   and n.image.name.endswith('Cold aperture'))
        map_uv = t.nodes.new('ShaderNodeVectorMath')
        map_uv.operation = 'MULTIPLY_ADD'
        map_uv.name = 'S1_Reflected slit'
        t.links.new(sky.inputs[0].links[0].from_socket, map_uv.inputs[0])
        map_uv.inputs[1].default_value = (.684,.368,1)
        map_uv.inputs[2].default_value = (.145,.287,0)
        t.links.new(map_uv.outputs[0], sky.inputs[0])
        cold = t.nodes.new('ShaderNodeVectorMath')
        cold.operation = 'MULTIPLY'
        cold.inputs[1].default_value = (.16,.77,1.25)
        emission = next(n for n in t.nodes if n.type == 'EMISSION')
        t.links.new(sky.outputs[0], cold.inputs[0])
        t.links.new(cold.outputs[0], emission.inputs['Color'])
        gain = t.nodes['Sky in glass'].outputs[0]
        # The stronger glancing return costs a little transmission in the
        # same patch of filter. Recover the full trace as the blue leaves.
        trans = next(n for n in t.nodes if n.type == 'BSDF_TRANSPARENT')
        aperture = t.nodes.new('ShaderNodeSeparateXYZ')
        t.links.new(sky.outputs[0], aperture.inputs[0])
        flare = craft._math(t, 'MULTIPLY', aperture.outputs[2], gain)
        passed = craft._math(t, 'SUBTRACT', 1., craft._math(t, 'MULTIPLY', flare, .417), clamp=True)
        tint = t.nodes.new('ShaderNodeVectorMath')
        tint.operation = 'SCALE'
        t.links.new(craft._source(t,trans.inputs['Color']),tint.inputs[0])
        t.links.new(passed,tint.inputs['Scale'])
        t.links.new(tint.outputs[0],trans.inputs['Color'])
        for frame, level in ((1,1.45),(5,1.35),(10,.99),(15,.34),(21,.12),
                             (31,.056),(70,.05)):
            gain.default_value = level
            gain.keyframe_insert('default_value', frame=frame)
    # Let the active spot lead. Keep all four arcs between passes.
    ppi = bpy.data.materials.get('SCOPES_EMIT_PPI')
    if ppi:
        nodes = ppi.node_tree.nodes
        # The generated PPI math nodes have no labels. Identify the spot
        # width, spot peak, halo and steady arc contribution by their
        # coefficients in region_scopes.display(). Leave the ages intact.
        for n in nodes:
            if n.type != 'MATH' or n.operation != 'MULTIPLY':
                continue
            for s in n.inputs[:2]:
                if not s.is_linked:
                    for old,new in ((-2450.,-1510.),(1.07,1.54),(.114,.20),(.269,.186)):
                        if abs(s.default_value-old)<.0001:
                            s.default_value = new
        nodes['PPI intensity'].inputs['Strength'].default_value *= 1.14
    opal = bpy.data.materials.get('SCOPES_EMIT_opal')
    if opal:
        craft.principled(opal).inputs['Emission Strength'].default_value *= .705


def _headset():
    # The port microphone dips through the last band of light. Keep the
    # rest pose at the cut and avoid moving the join with the shoulder.
    nod = bpy.data.objects.get('CREW_Port_Nod')
    if nod and nod.animation_data:
        for curve in nod.animation_data.action.fcurves:
            gain = 1.31 if curve.data_path == 'rotation_euler' else 1.22
            rest = curve.evaluate(1.)
            for key in curve.keyframe_points:
                key.co_ui = key.co.x, rest + gain*(key.co.y-rest)
            curve.update()

    # Re-solve the hanging lead at fixed length with a stronger first
    # swing. Transfer the change to the baked samples in material space,
    # including the tape, binding, wire and both reliefs at the plugs.
    cup = bpy.data.objects.get('LIFE_Cup displacements')
    ferrule = bpy.data.objects.get('LIFE_Joining ferrule')
    if not (cup and ferrule):
        return
    import numpy as np
    import region_life as wire
    curves = sorted(cup.animation_data.action.fcurves, key=lambda c:c.array_index)
    length, span = wire._cut_length()
    def solve(f):
        offset = np.array([c.evaluate(f) for c in curves])
        return wire.Pose(f, offset, length, span)
    frames = [f for f in wire.FRAMES if f <= 75]
    original = [solve(f) for f in frames]
    stock = wire.SWING
    try:
        # Launch the crimp from rest, with a small return past equilibrium.
        swing = [0.,1.,13.,47.,60.,40.,11.,-5.,2.,12.,13.,10.,10.48,10.63,10.61,10.61]
        wire.SWING = [(f,d,lag*1.3,roll) for (f,_,lag,roll),d in zip(stock,swing)]
        poses = [solve(f) for f in frames]
    finally:
        wire.SWING = stock
    for ob in bpy.data.collections['LIFE'].objects:
        if ob.type != 'MESH' or ob.parent or not ob.data.shape_keys:
            continue
        attr = ob.data.attributes.get('LIFE_rest_xyz')
        if not attr:
            continue
        xyz = np.empty((len(attr.data),3),dtype='f')
        attr.data.foreach_get('vector', xyz.ravel())
        local = xyz.astype(float)*1000
        for key,prev,pose in zip(ob.data.shape_keys.key_blocks,original,poses):
            key.data.foreach_get('co',xyz.ravel())
            xyz += pose.sweep(local)-prev.sweep(local)
            key.data.foreach_set('co',xyz.ravel())
    for pose in poses:
        ferrule.location, ferrule.rotation_quaternion = pose.carrier(wire.FERRULE,pose.roll)
        ferrule.keyframe_insert('location',frame=pose.f)
        ferrule.keyframe_insert('rotation_quaternion',frame=pose.f)


def _twill():
    # Fade on the outside of the older sleeve. Follow the existing cut
    # pieces and rubbed ridges through the lean, with no swimming texture.
    for name,scale,dye in (('Older_twill',194.,(.995,1.43,1.14)),
                           ('Test_twill',161.,(1.,1.,1.))):
        mat = bpy.data.materials.get('CREW_'+name)
        if not mat:
            continue
        t = mat.node_tree
        p = craft.principled(mat).inputs
        p['Specular IOR Level'].default_value *= .63
        p['Sheen Roughness'].default_value = .68
        p['Sheen Tint'].default_value = (.42,.19,.15,1.)
        nap = next((n for n in t.nodes if 'Raised nap' in n.name), None)
        if not nap:
            continue
        nap.inputs['Scale'].default_value = scale
        value = t.nodes.new('ShaderNodeMath')
        value.operation = 'MULTIPLY_ADD'
        t.links.new(nap.outputs[0],value.inputs[0])
        value.inputs[1].default_value = .58
        value.inputs[2].default_value = .73
        base_colour = p['Base Color']
        faded = craft._source(t,base_colour)
        tint = t.nodes.new('ShaderNodeVectorMath')
        tint.operation = 'MULTIPLY'
        t.links.new(faded,tint.inputs[0])
        tint.inputs[1].default_value = dye
        colour = t.nodes.new('ShaderNodeVectorMath')
        colour.operation = 'SCALE'
        t.links.new(tint.outputs[0],colour.inputs[0])
        t.links.new(value.outputs[0],colour.inputs['Scale'])
        t.links.new(colour.outputs[0],base_colour)


def apply():
    scene = bpy.context.scene
    _camera(scene.camera)
    _balance()
    _edges()
    _phosphor()
    _port_view()
    _scope_light()
    _headset()
    _twill()
    grain = scene.node_tree.nodes.get('FILM_lens_grain')
    if grain:
        grain.inputs[0].default_value = .62
    scene.view_settings.exposure = .62
    filmlook.motion_blur(scene, .5)
    cap = scene.cycles.samples
    filmlook.quality(scene, 'wide')
    scene.cycles.samples = cap
    # Use the wide-shot limits for long paths through the glass.
    # The liner lamps supply the second diffuse return in this view.
    scene.cycles.max_bounces = 5
    scene.cycles.glossy_bounces = 3
    scene.cycles.diffuse_bounces = 1
    scene.frame_set(scene.frame_current)
