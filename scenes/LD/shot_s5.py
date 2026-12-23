"""Bar 20. ALOTS above the weather, looking up the line of flight.

For the next pass, change MARKS for the pan. POWER adjusts magnification
ahead of the 135 mm prime. At 5.74x the opening frame spans 1.013 km.
The warm light lives on the five exits and the separate recirculation gas.
"""
import math
import random
import bpy
from mathutils import Vector
import base
import cams_c1 as mount
import craft
import filmlook
import look
import region_fan as fan
import shared

# Tracking telescope in front of the selected 135 mm taking lens.
POWER = 5.74
FSTOP = 8.
# Frame, percent across, percent down to the plane of the exits.
# Ease into the first correction around beat three, when the blue gaps
# open. The aircraft continues along its own track at 212 m/s.
MARKS = [
    (-12, 46.21, 55.50),
    (  1, 50.68, 50.09),
    ( 15, 56.13, 45.06),
    ( 21, 58.17, 43.73),
    ( 29, 61.01, 40.96),
    ( 38, 62.77, 39.71),
    ( 44, 64.46, 38.35),
    ( 52, 66.98, 36.71),
    ( 64, 70.09, 33.57),
    ( 73, 71.34, 32.81),
    ( 86, 73.21, 31.05),
]


def _tracking(cam):
    """Ride the reconstructed aircraft track with level glass. The residual pan
    and tilt have separate timing as the operator tries to match the climb.
    """
    head = mount._head(MARKS)
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    mount._glass(cam.data, POWER, FSTOP)
    for f, _ in base.samples('S5', pre=10, post=10):
        eye = base.camera_at('S5', f)
        cam.location = eye
        cam.rotation_quaternion = mount._level((-eye).normalized(), *head(f), POWER)
        cam.data.dof.focus_distance = (eye - 42. * base.axis('S5', f)).length
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        cam.data.keyframe_insert('dof.focus_distance', frame=f)
    for owner in (cam, cam.data):
        for curve in craft.curves(owner):
            for k in curve.keyframe_points:
                k.interpolation = 'LINEAR'
    filmlook.dof(cam, 'wide', fstop=FSTOP)


def _handles(scene):
    """Carry the common clock through the extra third of a second at each cut.
    The assembly has a longer lead-in than the five-engine fields.
    """
    sid = 'S5'
    last = base.N[sid]
    day = base.sky()
    ship = scene.get('D_stack')
    plume = bpy.data.objects.get('FAN_EMIT_S5.Bell')
    for f, t in base.samples(sid, pre=10, post=10):
        # base._rig has three frames of overrun, bind_stack two, and
        # the flight sky and thin plume one. Leave those keys in place.
        if f > last + 3:
            step = base.travel(sid, f)
            for item, offset in [(base.air(sid), -step), (base.flight(sid), step)]:
                item.location = offset
                item.keyframe_insert('location', frame=f)
            body = base.body(sid)
            body.rotation_euler = shared.attitude(t)
            body.keyframe_insert('rotation_euler', frame=f)
        if f > last + 2 and ship:
            shared.set_stack(ship, t, f, flight=True)
        if f < 0 or f > last + 1:
            if day and day.get('sun'):
                shared.set_flight_sky(day, t, f)
            if plume and plume.get('Wake') and plume.get('Bloom'):
                shared.set_thin_plume(plume, t, f)
    # Continue the sector spread and the local moving textures. The long
    # advection controls are already linear. Keep the breathing envelope.
    for m in bpy.data.materials:
        if m.name.startswith('FAN_EMIT_S5.') and m.node_tree:
            for fc in craft.curves(m.node_tree):
                points = fc.keyframe_points
                if len(points) < 2:
                    continue
                if 'Heat return' in fc.data_path:
                    # Keep the small irregular return alive on both handles.
                    rng = random.Random(fan.SEED + 2)
                    for start, sign in ((0, -1), (last + 1, 1)):
                        energy = fc.evaluate(start) / fan.GLOW_GAIN - 1.
                        for i in range(1, 11):
                            energy = .91 * energy + .09 * rng.uniform(-.66, .66)
                            points.insert(start + sign*i, fan.GLOW_GAIN * (1.+energy))
                    fc.update()
                    continue
                if points[0].co.x == 0 and points[-1].co.x == last + 1:
                    fc.extrapolation = 'LINEAR'
                    points[0].handle_left_type = 'VECTOR'
                    points[-1].handle_right_type = 'VECTOR'
                    fc.update()


def _reflection(scene):
    """Specular return from the broad patch of sun glitter on the water."""
    t = base.time_at('S5', 35)
    az, el = (math.radians(a + (b-a)*shared._ease(t/159.))
              for a, b in zip(shared.PAD_SUN, shared.HIGH_SUN))
    axis = Vector((math.sin(az)*math.cos(el), math.cos(az)*math.cos(el), -math.sin(el)))
    distance = (shared.flight_position(t).z - base.SEA) / -axis.z
    glint = bpy.data.lights.new('S5_Atlantic', type='AREA')
    glint.shape = 'DISK'
    glint.size = .485 * distance
    glint.energy = math.pi * distance**2 * 1.58
    glint.color = (.94, .967, 1.)
    glint.volume_factor = 0.
    glint.cycles.max_bounces = 1
    lamp = bpy.data.objects.new('S5_Atlantic', glint)
    scene.collection.objects.link(lamp)
    lamp.parent = base.air('S5')
    lamp.location = base.travel('S5', 35) + axis*distance
    lamp.rotation_mode = 'QUATERNION'
    lamp.rotation_quaternion = (-axis).to_track_quat('-Z', 'Y')


def _base_glow(mat):
    """Let the heat become visible between the fins as ambient pressure falls.
    Keep FAN's growth in metres, circulation and local changes of intensity.
    """
    nt = mat.node_tree
    emission = next((n for n in nt.nodes if n.type == 'EMISSION'), None)
    if not emission or not emission.inputs['Strength'].is_linked:
        return
    socket = emission.inputs['Strength']
    gain = nt.nodes.new('ShaderNodeMath')
    gain.name = 'S5_Pink return'
    gain.label = 'Visibility at altitude'
    gain.operation = 'MULTIPLY'
    gain.location = (emission.location.x - 180, emission.location.y - 180)
    nt.links.new(socket.links[0].from_socket, gain.inputs[0])
    nt.links.new(gain.outputs[0], socket)
    for f, t in base.samples('S5', pre=10, post=10):
        gain.inputs[1].default_value = .785 + 1.24 * shared._ease((t - 106.62) / 3.92)
        gain.inputs[1].keyframe_insert('default_value', frame=f)


def _stream_light(g, d):
    """Shading across the spreading gas. The near (-Y) face receives
    grazing ENE sunlight, the interior stays cool in the lee of the jets.
    Retain the broad changes in pressure behind finer moving filaments.
    """
    u = g.nodes['Crossflow'].inputs[0].links[0].from_socket
    width = u.node.inputs[1].links[0].from_socket
    y = next(n for n in g.nodes if n.type == 'SEPXYZ').outputs['Y']
    v = g.div(y, width)
    streak = g.nodes['Ribbon contrast'].inputs[0].links[0].from_socket
    fold = g.nodes['Unequal hot margins'].inputs[0].links[0].from_socket
    # Gas supplied by each stream remains confined to a few narrower
    # streaks at the outside. Reuse the animated coordinates of gas.fan.
    filament = g.ramp(streak, .54, .759, 0., 1., 'Incandescent strands')
    foldlight = g.ramp(fold, -.151, .19, .32, 1.)
    grazing = g.ramp(g.mad(u, .108, g.mul(v,-1.)), -.46, .53, .13, 1.,
                     'Sunward surface')
    lit = g.mul(foldlight, grazing)
    radius = g.nodes['Feather'].inputs[0].links[0].from_socket
    emerge = g.mul(g.ramp(d, 54., 180., 0., 1.),
                   g.ramp(radius, .08, .48, .12, 1., 'Quieter axis'))
    shade = g.mad(lit, .88, .594)
    ripples = g.mad(filament, 1.68, shade)
    gain = g.mad(emerge, g.sub(ripples, 1.), 1.)
    g.multiply(gain)
    # Local spectral change from the cool, thin margin to the sunlit
    # faces of the lobes. Preserve the hot tint closest to the exits.
    cold = g.nodes['Haze into the streams'].inputs[1]
    colour = g.node('MixRGB', 'Daylight on pressure ridges')
    g.link(g.mad(filament, .44, g.mul(lit, .75)), colour.inputs[0])
    colour.inputs[1].default_value = (.29, .51, .88, 1.)
    colour.inputs[2].default_value = (1., .918, .781, 1.)
    mix = g.node('MixRGB', 'Cooling through the fan')
    g.link(g.ramp(d, 30., 250., .83, .59), mix.inputs[0])
    g.link(cold.links[0].from_socket, mix.inputs[1])
    g.link(colour.outputs[0], mix.inputs[2])
    g.link(mix.outputs[0], cold)


def _downstream(wake):
    """Follow the thin gas farther, keeping the measured slope at the exits.
    Widen the integration step downstream where the structures span tens
    of metres. Each ray still crosses the same diverging pressure fields.
    """
    g = fan.Field(wake)
    fade = next(n for n in g.nodes if n.type == 'MATH'
                and n.operation == 'DIVIDE'
                and abs(n.inputs[1].default_value - base.FAN_LENGTH) < .01)
    d = fade.inputs[0].links[0].from_socket
    length = 3. * base.FAN_LENGTH
    for vert in wake.data.vertices:
        if vert.co.z < -1.:
            vert.co.z = -length
    fan._boundary(wake, fan.R_MERGE * fan.SLOPE / fan._spread(base.time_at('S5', -9)),
                  fan.SLOPE, 1.123)
    fade.inputs[1].default_value = length
    g.falloff(1.27, 4.18)
    # Move the scalloped contact, brightness and internal filaments
    # together, preserving the flow speeds and the onset at the lips.
    rolls = g.nodes['Side pressure'].outputs['Fac'].links[0].to_node.outputs[0]
    sinks = [l.to_socket for l in rolls.links]
    amount = g.ramp(d, 113., 402., 1., 1.34, 'Late shear')
    revised = g.mul(rolls, amount)
    for sock in sinks:
        g.link(revised, sock)
    g.nodes['Far mixing'].inputs[2].default_value = 732.
    g.nodes['Far mixing'].inputs[4].default_value = .234
    g.nodes['Interjet mixing'].inputs[4].default_value = .072
    g.nodes['Ribbon contrast'].inputs[3].default_value = .57
    g.nodes['Ribbon contrast'].inputs[4].default_value = 1.435
    # Longer coherent striations follow the same outflow velocity.
    streaks = g.nodes['Ribbon contrast'].inputs[0].links[0].from_node
    sweep = streaks.inputs['Vector'].links[0].from_node.inputs['Vector'].links[0].from_node
    sweep.inputs['Z'].links[0].from_node.inputs[1].default_value = .0083
    g.nodes['Unequal hot margins'].inputs[3].default_value = .094
    g.nodes['Unequal hot margins'].inputs[4].default_value = 2.14
    g.nodes['Bright return'].inputs[4].default_value = 13.1
    g.nodes['Release downstream'].inputs[4].default_value = .062
    # Let warmth linger in the short, translucent mixing layer, with
    # a cool edge on the older gas. Tint falls away over about 200 m.
    tint = g.nodes['Haze into the streams']
    transition = tint.inputs[0].links[0].from_node.inputs[0].links[0].from_node
    transition.inputs[1].default_value = 58.
    transition.inputs[2].default_value = 224.
    tint.inputs[2].default_value = (1., .427, .176, 1.)
    _stream_light(g, d)
    g.mat.cycles.volume_step_rate = 2.5
    fan._arrange(g.nt)


def _jets(plume):
    """Slowly decorrelate the light of the five streaming jet roots.
    The combined return is still one light seen through the telescope.
    """
    for i, reach in enumerate((1.48, 1.60, 1.54, 1.43, 1.4), 1):
        source = plume['Source' + str(i)]
        source.scale.z *= reach
        g = fan.Field(source)
        g.falloff(1.2, 2.3)
        g.nodes['Mix'].inputs['A'].default_value = (1., .352, .082, 1.)
        g.nodes['Mix'].inputs['B'].default_value = (1., .916, .622, 1.)
        gain = g.value('F-1 %d radiance' % i)
        g.multiply(gain)
        rng = random.Random(50600+i)
        for f in range(-11, 84, 2):
            gain.default_value = (1.78 if i != 5 else .925) * rng.uniform(.88, 1.12)
            gain.keyframe_insert('default_value', frame=f)
        fan._arrange(g.nt)


def _upper_air(nt):
    """Subtle angular variation in the sunlit air below the upper sightlines.
    The field stays fixed in the sky while the aircraft pans through it.
    """
    slant = nt.nodes['LOOK_Slant column']
    variation = .024
    slant.inputs[1].default_value = .593 + .5 * variation
    slant.inputs[2].default_value = .647 + .5 * variation
    blue = nt.nodes['LOOK_Upper blue']
    blue.inputs[1].default_value = (.018, .034, .081, 1.)
    blue.inputs[2].default_value = (.0038, .0055, .018, 1.)
    direction = slant.inputs[0].links[0].from_node.inputs[0].links[0].from_socket
    axes = nt.nodes.new('ShaderNodeVectorMath')
    axes.operation = 'MULTIPLY'
    axes.location = (-270, -1070)
    axes.inputs[1].default_value = (32., 42., 164.)
    nt.links.new(direction, axes.inputs[0])
    veil = nt.nodes.new('ShaderNodeTexNoise')
    veil.name = 'S5_Slant variation'
    veil.location = (-42, -1070)
    veil.inputs['Scale'].default_value = 1.
    veil.inputs['Detail'].default_value = 4.
    veil.inputs['Roughness'].default_value = .53
    nt.links.new(axes.outputs[0], veil.inputs['Vector'])
    height = nt.nodes.new('ShaderNodeMath')
    height.operation = 'MULTIPLY_ADD'
    height.location = (171, -1070)
    height.inputs[1].default_value = variation
    nt.links.new(veil.outputs['Fac'], height.inputs[0])
    nt.links.new(slant.inputs[0].links[0].from_socket, height.inputs[2])
    nt.links.new(height.outputs[0], slant.inputs[0])


def _refraction(tree, plate):
    """Small local changes of refraction through the hot layer at the base.
    Use overexposed gas to locate the disturbance, including in a crop.
    """
    heat = filmlook._math(tree, 'S5_Hot gas', 'SUBTRACT', plate, 1.48, x=-1040, y=710)
    heat.node.use_clamp = True
    halo = filmlook._blur(tree, 'S5_Return layer', heat, 92., -826, 710)
    halo.node.filter_type = 'FAST_GAUSS'
    power = filmlook._math(tree, 'S5_Refraction', 'MULTIPLY', halo, 16., x=-570, y=710)
    tex = bpy.data.textures.new('S5_Refractive index', 'CLOUDS')
    tex.noise_basis = 'IMPROVED_PERLIN'
    tex.cloud_type = 'COLOR'
    tex.noise_depth = 1
    tex.noise_scale = .013
    cells = filmlook._new(tree, 'Texture', 'S5_Warm air', -1040, 1160)
    cells.texture = tex
    cells.inputs['Scale'].default_value = (1., 9/16, 1.)
    head = mount._head(MARKS)
    offset = cells.inputs['Offset']
    for f, t in base.samples('S5', pre=10, post=10):
        u, v = head(f)
        age = t - base.T0['S5']
        offset.default_value = (6.21 - 2*u + .319*age, 9.02 + 1.125*v + .107*age, .088*age)
        offset.keyframe_insert('default_value', frame=f)
    delta = filmlook._mix(tree, 'S5_Mean index', 'SUBTRACT', cells.outputs['Color'],
                          .5, x=-820, y=1160)
    refract = filmlook._new(tree, 'Displace', 'S5_Return shimmer', -300, 830)
    tree.links.new(plate, refract.inputs['Image'])
    tree.links.new(delta, refract.inputs['Vector'])
    for scale in ('X Scale', 'Y Scale'):
        tree.links.new(power, refract.inputs[scale])
    return refract.outputs[0]


def _optics(tree, glare):
    """Air scatter and the soft skirt of the optical point spread,
    upstream of the one shared print. Keep fine structure in the checks.
    """
    plate = _refraction(tree, glare.inputs['Image'].links[0].from_socket)
    soft = filmlook._blur(tree, 'S5_Seeing', plate, 1.95, -30, 470)
    bs = filmlook._mix(tree, 'S5_Long lens', 'MIX', plate, soft, fac=.59, x=172, y=470)
    air = filmlook._mix(tree, 'S5_Upper scatter', 'MIX', bs,
                        (.009, .017, .049, 1.), fac=.105, x=378, y=470)
    tree.links.new(air, glare.inputs['Image'])
    gain = tree.nodes.get('LOOK_Print.FILM_lens_noise_gain')
    one = tree.nodes.get('LOOK_Print.FILM_lens_noise_one')
    if gain and one:
        value = gain.inputs[2].default_value[0] * .039/.027
        gain.inputs[2].default_value = (value, value, value, 1.)
        one.inputs[2].default_value = (1. - .5*value,)*3 + (1.,)


def _light(scene):
    """The flanks catch sunlight returned by the ocean and low cloud.
    Keep the rising line of sight on the blue side of the high veil.
    """
    scene.view_settings.exposure += .23
    day = base.sky()
    if day and day.get('sun'):
        day['sun'].data.exposure -= .31
    sky = scene.world.node_tree.nodes
    if 'LOOK_Atlantic' in sky:
        sky['LOOK_Atlantic'].inputs['Strength'].default_value *= .69
    if 'LOOK_Upper blue' in sky and 'LOOK_Slant column' in sky:
        _upper_air(scene.world.node_tree)
    lamp = bpy.data.lights.get('LOOK_F1')
    if lamp:
        lamp.exposure += .22
    for m in bpy.data.materials:
        if m.name.startswith('FAN_EMIT_S5.Wake'):
            look._trim(m, .789, (1., 1., 1.))
        elif m.name.startswith('FAN_EMIT_S5.Recirculation') and m.node_tree:
            _base_glow(m)
    if scene.node_tree:
        glare = scene.node_tree.nodes.get('LOOK_Print.Veil')
        if glare:
            _optics(scene.node_tree, glare)
            glare.inputs['Strength'].default_value *= 2.96
            glare.inputs['Tint'].default_value = (1., .587, .324, 1.)
        falloff = scene.node_tree.nodes.get('LOOK_Print.FILM_lens_fall')
        if falloff:
            falloff.inputs[1].default_value = -.294


def apply():
    scene = bpy.context.scene
    _tracking(scene.camera)
    _handles(scene)
    _reflection(scene)
    _light(scene)
    plume = bpy.data.objects.get('FAN_EMIT_S5.Bell')
    if plume:
        _downstream(plume['Wake'])
        _jets(plume)
    filmlook.motion_blur(scene, .5)
    filmlook.quality(scene, 'wide', threshold=.037)
    scene.cycles.volume_max_steps = 64
    scene.cycles.adaptive_min_samples = 16
    scene.frame_set(scene.frame_current)
