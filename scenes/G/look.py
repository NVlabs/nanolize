"""G • Eagle. The same negative for all five set-ups.
Black beyond the windows. The grazing key turns with BASE_ENU, the work
lamps are fixed to the two recesses and the instruments carry their own light.
"""
import math
from random import Random

import bpy
from mathutils import Vector

import base
import filmlook


EXPOSURE = 1.6


def _age(name):
    """Independent of build order, including when one region is still a proxy."""
    r = Random('G.19690720.' + name)
    return r.randint(-300, 300), r.uniform(.68, 1.32)


def _gain(block, path, factor):
    # Preserve the step at the alarm and every zero in an ignition curve.
    ad = block.animation_data
    if not ad or not ad.action or not ad.action_slot:
        return False
    # In 4.5 a point source and its moving socket can be different slots
    # of one action. The legacy action.fcurves sees just the first slot.
    found = False
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(ad.action_slot)
            fc = bag and bag.fcurves.find(path)
            if not fc:
                continue
            for k in fc.keyframe_points:
                k.co.y *= factor
                k.handle_left.y *= factor
                k.handle_right.y *= factor
            fc.update()
            found = True
    return found


def _level(node, socket, factor):
    if factor == 1:
        return
    tree = node.id_data
    if socket.is_linked:
        src = socket.links[0].from_socket
        gain = tree.nodes.new('ShaderNodeMath')
        gain.operation = 'MULTIPLY'
        gain.name = 'LOOK_Trim'
        gain.location = (node.location.x - 195, node.location.y - 340)
        gain.inputs[1].default_value = factor
        tree.links.new(src, gain.inputs[0])
        tree.links.new(gain.outputs[0], socket)
    elif not _gain(tree, socket.path_from_id('default_value'), factor):
        socket.default_value *= factor


def _filter(color, gains):
    """Correct for the coloured filter in front of the phosphors.
    Keep the builder's gradients, grain and any animation intact.
    """
    if color.is_linked:
        tree = color.id_data
        first = color.links[0].from_socket
        n = tree.nodes.new('ShaderNodeVectorMath')
        n.name = 'LOOK_Filter'
        n.operation = 'MULTIPLY'
        n.location = (color.node.location.x - 214, color.node.location.y - 610)
        tree.links.new(first,n.inputs[0])
        n.inputs[1].default_value = gains
        tree.links.new(n.outputs[0],color)
    else:
        color.default_value = tuple(x*y for x,y in zip(color.default_value,gains)) + (1.,)


def _emitters():
    # Names of the shared pieces in the lead's stand-ins.
    proxy = {'BLOCK_Cabin.Activity': 'DSKY', 'BLOCK_Cabin.Legend': 'DIALS',
             'BLOCK_Lower.hot': 'LIFE', 'BLOCK_Lower.Jet rim': 'LIFE'}
    for m in bpy.data.materials:
        if not m.use_nodes or not m.users:
            continue
        if '_EMIT_' in m.name:
            owner, name = m.name.split('_EMIT_', 1)
        elif m.name.startswith('BLOCK_Cabin.DSKY.'):
            owner, name = 'DSKY', m.name
        elif m.name in proxy:
            owner, name = proxy[m.name], m.name
        else:
            continue
        dt, amp = _age(m.name)
        name = name.lower()
        if owner in ('DSKY', 'MOUNT', 'DIALS', 'HOME'):
            # Keep these weak or distant emitters visible to the eye and in
            # reflections while excluding them from expensive light sampling.
            m.cycles.emission_sampling = 'NONE'
        for node in tuple(m.node_tree.nodes):
            if node.type == 'BSDF_PRINCIPLED':
                c, p = node.inputs['Emission Color'], node.inputs['Emission Strength']
            elif node.type == 'EMISSION':
                c, p = node.inputs['Color'], node.inputs['Strength']
            else:
                continue
            factor = 1
            if owner == 'DSKY':
                if name.endswith('.prog'):
                    factor = .38
                    m.cycles.emission_sampling = 'FRONT'
                    _filter(c,(1.102,1.234,1))
                elif 'digit' in name:
                    factor = .497
                    # Aim for shared.PHOSPHOR after the smoked cover and AgX.
                    _filter(c,(.35,1.068,.654))
                elif 'divider' in name:
                    factor = .365
                    _filter(c,(.785,1,1))
                elif 'activity' in name or 'acty' in name:
                    factor = .33
                    _filter(c,(.747,.972,.998))
                elif name.endswith('.el'):
                    factor = .7
                else:
                    factor = .66
            elif owner in ('DIALS','MOUNT','LINER','WINDOW'):
                factor = (.58 if owner == 'MOUNT' else .83)*amp
                if c.is_linked and c.links[0].from_node.type=='BLACKBODY':
                    bb = c.links[0].from_node.inputs[0]
                    if not bb.is_linked:
                        bb.default_value = 4800 + dt
                elif not c.is_linked and min(c.default_value[:3]) > .5*max(c.default_value[:3]):
                    # Diffused white legends around 4800 K.
                    v = max(c.default_value[:3])
                    c.default_value = (v, (.928 + dt*.00011)*v, (.825 + dt*.00024)*v, 1)
            elif owner == 'LIFE':
                # Look into the recessed throat. The expanding gas in the
                # vacuum outside the lip should be almost imperceptible.
                factor = 1.04 if 'throat' in name else (.419 if 'dps' in name else .90)
            elif owner not in ('HOME','MARE','ASCENT','SKIRT'):
                factor = .77*amp
            _level(node, p, factor)


def _practicals():
    seen = set()
    for lamp in bpy.context.scene.objects:
        if lamp.type != 'LIGHT' or '_LAMP_' not in lamp.name:
            continue
        owner, kind = lamp.name.split('_LAMP_', 1)
        d = lamp.data
        if owner == 'BASE' or d in seen:
            continue
        seen.add(d)
        dt, amp = _age(lamp.name)
        if owner == 'LIFE':
            factor = .96 if 'core' in kind.lower() else .65
        else:
            kelvin = 4800 if owner in ('MOUNT','DIALS','DSKY') else 3200
            if any(s in kind.lower() for s in ('scale','legend','meter')):
                kelvin = 4800
            if min(d.color) > .7 * max(d.color):
                d.use_temperature = True
                d.temperature = kelvin + dt
            factor = amp * dict(POINT=.67, AREA=.69, SPOT=.64).get(d.type, 1)
        if not _gain(d, 'energy', factor):
            d.energy *= factor
        # The small source inside the bell is baffled. Its next bounce is
        # visually negligible and expensive in the planet-scale light tree.
        d.cycles.max_bounces = 0 if owner == 'LIFE' else 1


def _area(tag, pos, target, size, spread, watts, temperature, tint):
    name = 'LOOK_' + tag
    obj = bpy.data.objects.get('BASE_LAMP_'+tag)
    if obj is None:
        obj = bpy.data.objects.new(name, bpy.data.lights.new(name, 'AREA'))
        bpy.context.scene.collection.objects.link(obj)
    obj.name = obj.data.name = name
    obj.location = pos
    obj.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    d = obj.data
    d.shape = 'RECTANGLE'
    d.size, d.size_y = size
    d.spread = math.radians(spread)
    dt, amp = _age(name)
    d.energy = watts * amp
    d.color = tint
    d.use_temperature = True
    d.temperature = temperature + dt
    d.cycles.max_bounces = 2
    return obj


def _diffuser(light):
    # A patch of light returned from ivory cloth. Feather its edge so no
    # luminous white rectangle is printed on the glass of a helmet or dial.
    lamp = light.data
    lamp.use_nodes = True
    tree = lamp.node_tree
    source = tree.nodes['Emission']
    uv = tree.nodes.new('ShaderNodeTexCoord')
    uv.location = (-900, 200)
    radius = tree.nodes.new('ShaderNodeVectorMath')
    radius.operation = 'DISTANCE'
    radius.location = (-680, 200)
    tree.links.new(uv.outputs['UV'], radius.inputs[0])
    radius.inputs[1].default_value = (.5,.5,0)
    ramp = tree.nodes.new('ShaderNodeMapRange')
    ramp.location = (-470, 200)
    ramp.interpolation_type = 'SMOOTHERSTEP'
    ramp.inputs['From Min'].default_value = .07
    ramp.inputs['From Max'].default_value = .52
    ramp.inputs['To Min'].default_value = 2.56
    ramp.inputs['To Max'].default_value = .02
    tree.links.new(radius.outputs['Value'], ramp.inputs['Value'])
    # Two uneven shadows from the overhead wiring and a narrow strap
    # across the liner break up the highlight in each pressure helmet.
    diagonal = tree.nodes.new('ShaderNodeVectorMath')
    diagonal.location = (-680,-180)
    diagonal.operation = 'DOT_PRODUCT'
    diagonal.inputs[1].default_value = (.93,.11,0.)
    tree.links.new(uv.outputs['UV'], diagonal.inputs[0])
    bands = tree.nodes.new('ShaderNodeValToRGB')
    bands.location = (-470,-180)
    bands.color_ramp.interpolation = 'EASE'
    for x, shade in ((.31,.78), (.37,1.04), (.427,1.14), (.453,.19),
                     (.492,.19), (.518,1.11), (.631,1.17), (.645,.46),
                     (.657,.31), (.676,1.08), (.88,.86)):
        bands.color_ramp.elements.new(x).color = (shade,shade,shade,1.)
    tree.links.new(diagonal.outputs['Value'], bands.inputs[0])
    mix = tree.nodes.new('ShaderNodeMath')
    mix.operation = 'MULTIPLY'
    mix.location = (-135,180)
    tree.links.new(ramp.outputs['Result'], mix.inputs[0])
    tree.links.new(bands.outputs[0], mix.inputs[1])
    tree.links.new(mix.outputs[0], source.inputs['Strength'])


def _cabin():
    # Fixtures sit just inside the lips of LINER's two lamp pans. In the
    # CDR pan a cooler sleeve over the lamp picks out the paired rate scales.
    _area('Brow', (.423,-1.272,5.466), (.045,-1.924,4.992),
          (.174,.038), 59, .868, 3200, (.232,.424,1))
    _area('Recess', (-.911,-1.364,5.417), (-.032,-1.793,4.942),
          (.136,.036), 51, .279, 3200, (.494,.612,1))
    cloth = _area('Quilt', (.327,-1.023,5.444), (.118,-1.445,5.092),
                  (1.158,.294), 143, .655, 3200, (.187,.357,1))
    _diffuser(cloth)
    # Integrated return from the glass-covered white scales. Grazes the rubber
    # from the near lip of the ledge, just above and across the keyboard.
    _area('Scale_return', (.139,-1.706,4.68), (-.086,-1.68,4.443),
          (.126,.041), 83, .048, 4800, (.473,.727,1))
    _windows()


def _aperture(obj, coordinates):
    """Weight the irradiance of a pane by its three physical edges."""
    light = obj.data
    light.use_nodes = True
    tree = light.node_tree
    source = tree.nodes['Emission']
    uv = tree.nodes.new('ShaderNodeTexCoord')
    uv.location = (-1320,160)
    inside = None
    for k,(u,v) in enumerate(coordinates):
        a,b = coordinates[(k+1)%3]
        x,y = v-b, a-u
        h = math.hypot(x,y)
        x,y = x/h, y/h
        p,q = coordinates[(k+2)%3]
        if (p-u)*x+(q-v)*y < 0:
            x,y = -x,-y
        edge = tree.nodes.new('ShaderNodeVectorMath')
        edge.location = (-1090, 360-190*k)
        edge.operation = 'DOT_PRODUCT'
        edge.inputs[1].default_value = (x,y,0)
        tree.links.new(uv.outputs['UV'],edge.inputs[0])
        margin = tree.nodes.new('ShaderNodeMath')
        margin.location = (-905,360-190*k)
        margin.operation = 'SUBTRACT'
        margin.inputs[1].default_value = x*u+y*v
        tree.links.new(edge.outputs['Value'],margin.inputs[0])
        dist = margin.outputs[0]
        if inside is not None:
            cut = tree.nodes.new('ShaderNodeMath')
            cut.location = (-735 + k*90,380-195*k)
            cut.operation = 'MINIMUM'
            tree.links.new(inside,cut.inputs[0])
            tree.links.new(dist,cut.inputs[1])
            inside = cut.outputs[0]
        else:
            inside = dist
    mix = tree.nodes.new('ShaderNodeMapRange')
    mix.interpolation_type = 'SMOOTHSTEP'
    mix.location = (-395,85)
    mix.inputs['From Min'].default_value = .015
    mix.inputs['From Max'].default_value = .067
    mix.inputs['To Max'].default_value = 2.67
    tree.links.new(inside,mix.inputs['Value'])
    tree.links.new(mix.outputs['Result'],source.inputs['Strength'])


def _windows():
    # Effective return of the mare scattered by the two pressure panes.
    # Integrate the solid angle for each side as the LM rolls. Only light
    # keys are stored, on the same clock as the Sun and the lunar surface.
    import numpy as np
    from mathutils import Matrix
    # Equal projected areas on the outward-looking hemisphere, restricted
    # by the heater and sill. Near-tangent rays see the edges of the frame.
    i = np.arange(4096)+.5
    r, a = .917*np.sqrt(i/len(i)), 2.39996323*i
    rays = np.vstack([r*np.cos(a),r*np.sin(a),np.sqrt(1-r*r)]).T
    for side, pane in (('CDR',base.PANE_L),('LMP',base.PANE_R)):
        tri = list(map(Vector,pane))
        v0,v1,v2 = tri
        x = (v2-v1).normalized()
        z = x.cross(v0-v1).normalized()
        if z.y>0:
            z.negate()
        y = z.cross(x)
        axes = Matrix((x,y,z))
        coords = [axes @ (v-v1) for v in tri]
        lo,hi = (Vector(fn(w) for w in zip(*coords)) for fn in (min,max))
        w,h = (hi-lo)[:2]
        centre = v1+axes.transposed()@((lo+hi)*.5)-.014*z
        uv = [((c.x-lo.x)/w,(c.y-lo.y)/h) for c in coords]
        obj = _area('Pane_'+side, centre, centre-z, (w,h), 146, .107, 6090, (.565,.746,1))
        obj.rotation_euler = axes.transposed().to_euler()
        # Keep real sightlines through the suit helmets.
        obj.visible_transmission = False
        _aperture(obj,uv)
        d = obj.data
        d.cycles.max_bounces = 1
        watts = d.energy
        for f in (1,36,71,72,89,111,120,*range(124,185,2),212,335,422):
            down = axes @ (base.enu(f) @ Vector((0,0,-1)))
            cutoff = math.sqrt(1 - (base.MOON_R/(base.MOON_R+base.height(f)))**2)
            seen = np.mean(rays @ np.asarray(down) > cutoff)
            day = base.sun_enu(f).z/base.sun_enu(36).z
            d.energy = watts*seen*day
            d.keyframe_insert('energy',frame=f)
        base.mark_global(d)
        base._linear(d)


def _print(sc):
    # Lift the toe on the lunar return before AgX. Preserve a true zero in space
    # and the short, much brighter, speculars printed by the foil.
    filmlook.grade(sc, saturation=1.093, look='AgX - Medium High Contrast')
    nt = sc.node_tree
    target = nt.nodes.get('FILM_grade_in')
    src = target.inputs[0].links[0].from_socket
    x = target.location.x - 1080
    luma = filmlook._new(nt,'RGBToBW','LOOK_Negative',x,-410)
    nt.links.new(src,luma.inputs[0])
    key = filmlook._math(nt,'LOOK_Heel','ADD',luma.outputs[0],.0057,x=x+175,y=-410)
    gain = filmlook._math(nt,'LOOK_Return','DIVIDE',.0094, key,x=x+350,y=-410)
    cast = filmlook._mix(nt,'LOOK_Dye','MULTIPLY',gain,(.91,1.038,1.18,1),x=x+525,y=-410)
    factor = filmlook._mix(nt,'LOOK_White','ADD',cast,1,x=x+700,y=-410)
    result = filmlook._mix(nt,'LOOK_Print','MULTIPLY',src,factor,x=x+875,y=-320)
    nt.links.new(result,target.inputs[0])


def _sun(sc):
    # Use the lead's orbital solution and clock. No world fill or second Sun.
    sc.world.name = 'LOOK_Vacuum'
    bg = sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (0,0,0,1)
    bg.inputs[1].default_value = 0
    sun = bpy.data.objects['BASE_LAMP_Sun']
    sun.name = sun.data.name = 'LOOK_Sun'
    d = sun.data
    d.energy = base.SUN_POWER
    d.angle = math.radians(base.SUN_DIAM)
    d.use_temperature = True
    d.temperature = base.SUN_K
    d.color = (.799, .924, 1.0)


def _negative(sc):
    c = sc.cycles
    sc.render.compositor_device = 'CPU'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = EXPOSURE
    c.use_adaptive_sampling = True
    c.adaptive_min_samples = 32
    c.adaptive_threshold = .034
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    c.denoising_use_gpu = True
    c.use_light_tree = True
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 6, 2, 4
    c.transmission_bounces, c.transparent_max_bounces = 6, 14
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_direct, c.sample_clamp_indirect = 35, 4
    filmlook.motion_blur(sc, .5)
    _print(sc)
    filmlook.lens(sc, grain=.029, grain_size=1.35, chroma=.24,
                  chromatic=.0024, distortion=-.003, halation=.13, vignette=.245)
    glow = sc.node_tree.nodes.get("FILM_lens_halation")
    if glow:
        glow.inputs["Threshold"].default_value = .393
        glow.inputs["Smoothness"].default_value = .16
        glow.inputs["Size"].default_value = .407


def apply():
    sc = bpy.context.scene
    _negative(sc)
    _practicals()
    _emitters()
    _sun(sc)
    _cabin()
