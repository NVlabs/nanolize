"""S3 · The fire rolls back down.  East-southeast metric pad head."""
import bpy
from mathutils import Vector

import base
import shared as s
import filmlook

HEAD = Vector((346.86, -192.12, -20.43))
FIRST, LAST = -8, 114


def _metric(cam):
    # The pier is still. A slight lift of the head leaves space over the soot.
    cam.animation_data_clear()
    lens = cam.data
    lens.animation_data_clear()
    cam.location = HEAD
    cam.rotation_mode = 'XYZ'
    cam.delta_rotation_euler = (0, 0, 0)
    cam.delta_location = (0, 0, 0)
    lens.lens = 271.
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36
    lens.shift_x = lens.shift_y = 0.
    for f in (FIRST, LAST):
        p = Vector((0., 1.64, 5.39 + (f-53)*.0046))
        cam.rotation_euler = (p-HEAD).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert('rotation_euler', frame=f)
    for fc in cam.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
        fc.extrapolation = 'LINEAR'
    lens.dof.focus_object = None
    lens.dof.focus_distance = 388.
    lens.dof.aperture_blades = 8
    filmlook.dof(cam, 'medium', fstop=2.85)
    s.pad_shiver(cam, LAST-FIRST+1, base.T(FIRST), site='metric',
                 slow=base.SLOW, seed=5062, first_frame=FIRST)


def _radiance(prefix, steps):
    # Remeter the rendering of the hot gas, upstream of the common print.
    # Preserve the transported temperature field.
    for m in bpy.data.materials:
        if not m.name.startswith(prefix) or not m.use_nodes:
            continue
        tree = m.node_tree
        for vol in list(tree.nodes):
            if vol.type != 'PRINCIPLED_VOLUME':
                continue
            power = vol.inputs['Emission Strength']
            if not power.is_linked:
                continue
            gain = tree.nodes.new('ShaderNodeMath')
            gain.name = 'S3_Radiant power'
            gain.operation = 'MULTIPLY'
            tree.links.new(power.links[0].from_socket, gain.inputs[0])
            tree.links.new(gain.outputs[0], power)
            for frame, value in steps:
                gain.inputs[1].default_value = value
                gain.inputs[1].keyframe_insert('default_value', frame=frame)


def _return(sc, name, at, radius, rgb, keys):
    # Short paths returned by the incandescent cloud to the two hoods.
    data = bpy.data.lights.new('S3_'+name, 'POINT')
    obj = bpy.data.objects.new(data.name, data)
    sc.collection.objects.link(obj)
    obj.location = at
    data.shadow_soft_size = radius
    data.color = rgb
    data.cycles.max_bounces = 1
    data.use_custom_distance = True
    # These are the diffuse returns off the outside of the roll. Treat
    # them as indirect, already integrated over the opaque flame.
    data.use_shadow = False
    data.cutoff_distance = 16.7
    for frame, watts in keys:
        data.energy = watts*(.52 if name=='North roll' else .76)
        data.keyframe_insert('energy', frame=frame)


def _fire(sc):
    # The eye goes below, above, then below. The camera keeps one stop.
    _radiance('JETS_EMIT_Turbine', [
        (FIRST, 5.), (1, 8.8), (7, 8.9), (12, 4.2), (18, 1.5), (26, .47), (45, .187),
        (70, .17), (103, .168), (LAST, .18)])
    _radiance('CHANNEL_EMIT_S3', [
        (FIRST, 1.42), (1, 2.15), (20, .82), (42, .34), (96, .45), (LAST, .49)])
    _radiance('BURST_EMIT_Start', [
        (FIRST, 1.), (37, .59), (52, .73), (54, .73), (67, .93),
        (80, 1.38), (89, 1.58), (102, 1.), (LAST, 1.)])
    for source in ('South','Ridge'):
        lamp = bpy.data.objects.get('BASE_LAMP_'+source)
        if not lamp or not lamp.data.animation_data:
            continue
        for curve in lamp.data.animation_data.action.fcurves:
            if curve.data_path != 'energy':
                continue
            for k in curve.keyframe_points:
                fade = max(0., min(1., (26.-k.co.x)/25.))
                k.co.y *= .053 if source=='South' else .44+1.4*fade**2
            curve.update()
    _return(sc, 'North roll', (10.3,7.9,10.5), 3.7, (1.,.212,.037),
            [(FIRST,0.),(31,0.),(43,2810.),(53,9910.),(70,6560.),(81,2560.),
             (88,448.),(97,0.),(LAST,0.)])
    _return(sc, 'SE return', (6.75,-8.75,9.65), 3., (1.,.167,.023),
            [(FIRST,0.),(32,0.),(47,3960.),(53,7450.),(61,5340.),(77,1140.),
             (88,0.),(LAST,0.)])
    if sc.node_tree:
        glow = sc.node_tree.nodes.get('LOOK_Print.Veil')
        if glow:
            # A broad, faint veil reaches the ribs from below. Limit
            # scattering from the clipped jet to keep the feet legible.
            glow.inputs['Threshold'].default_value = .88
            glow.inputs['Size'].default_value = .50
            glow.inputs['Strength'].default_value = .365
            glow.inputs['Maximum'].default_value = 8.85


def _chips():
    # Give the cable-race group a wider kick at the same release. Air
    # removes the extra speed progressively, leaving the original tumble.
    from math import exp
    import random
    for ob in bpy.data.objects:
        if not ob.name.startswith('LIFE_') or ob.type != 'MESH':
            continue
        anim = ob.animation_data
        if not anim or not anim.action or 'release_T' not in ob:
            continue
        extra = ob.name.startswith('LIFE_Pressure0.')
        rng = random.Random('E39.'+ob.name)
        impulse = (rng.uniform(.23,.75), rng.uniform(.16,.87), -rng.uniform(.94,3.35))
        factor = rng.uniform(1.35,1.93) if extra else 1.
        for fc in anim.action.fcurves:
            points = fc.keyframe_points
            if len(points)<2:
                continue
            if fc.data_path == 'scale':
                # Extend the shot-end gate for ice still in free fall.
                if abs(points[-1].co.x - (base.N+.98)) < .02 and points[-2].co.y > 0.:
                    points[-1].co.x = LAST+1.
                    points[-2].co.x = LAST
                if extra:
                    for k in points:
                        k.co.y *= factor
                fc.update()
            elif fc.data_path in ('location','rotation_quaternion'):
                if extra and fc.data_path=='location':
                    dv = impulse[fc.array_index]
                    for k in points:
                        age = max(0.,base.T(k.co.x)-ob['release_T'])
                        k.co.y += dv * 2.1 * (1.-exp(-age/2.1))
                    fc.update()
                if points[-1].co.x < LAST:
                    fc.extrapolation = 'LINEAR'


def _extra_exposures():
    # The two steady flows have only one shutter handle in the cache.
    # Continue advecting only those two end fields, down into the well
    # and out along the trench. In-cut we see the true solve throughout.
    for obj in bpy.data.objects:
        if obj.type != 'VOLUME' or not obj.name.startswith(('CHANNEL_', 'JETS_')):
            continue
        anim = obj.animation_data
        if not anim or not anim.action:
            continue
        edge = None
        for fc in anim.action.fcurves:
            if fc.data_path not in ('hide_render','hide_viewport'):
                continue
            p = fc.keyframe_points
            if len(p)==3 and p[1].co.x==0.:
                edge = 0
                p[0].co.x=FIRST-1
                p[1].co.x=FIRST
                fc.update()
            elif len(p)>=2 and p[1].co.x==base.N+1:
                edge = base.N+1
                if len(p)==3:
                    p[2].co.x=LAST+1
                    fc.update()
        if edge is None:
            continue
        for f in (edge, LAST if edge else FIRST):
            dt = (f-edge)/base.RATE
            if obj.name.startswith('CHANNEL_'):
                obj.delta_scale.y = 1.+dt*(1.24 if edge else .67)
                obj.delta_location.y = obj.location.y*(obj.delta_scale.y-1.)
                obj.keyframe_insert('delta_scale',index=1,frame=f)
                obj.keyframe_insert('delta_location',index=1,frame=f)
            else:
                obj.delta_location.z = -dt*(19.8 if edge else 9.7)
                obj.keyframe_insert('delta_location',index=2,frame=f)
        for fc in anim.action.fcurves:
            if fc.data_path in ('delta_location','delta_scale'):
                for k in fc.keyframe_points:
                    k.interpolation = 'LINEAR'


def _stock(sc):
    # Use more of the existing camera-only optical gradient across the
    # four degrees of this shot. Don't change the light on the set.
    nt = sc.world.node_tree
    grade = nt.nodes.get('Map Range')
    sky = nt.nodes.get('Mix (Legacy)')
    if grade and sky:
        grade.inputs[1].default_value = .021
        grade.inputs[2].default_value = .119
        sky.inputs[1].default_value = (.478,.55,.59,1.)
        sky.inputs[2].default_value = (.161,.256,.365,1.)
    for n in sc.node_tree.nodes:
        if n.type == 'GLARE' and n.glare_type == 'BLOOM':
            n.inputs['Maximum'].default_value = 11.
            n.inputs['Strength'].default_value = .072
        if n.name.endswith('lens_grain'):
            n.inputs[0].default_value = .65


def _soot(mat, roll):
    """The dark absorbing soot limit of region_jets_film.black_soot.
    Sum cold and burning extinction and use thermal emission from the
    baked fields. Model diffuse sky return on suspended carbon locally.
    """
    nt = mat.node_tree
    link = nt.links.new
    def scalar(code, a, b):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = code
        for i,x in enumerate((a,b)):
            if isinstance(x,float):
                n.inputs[i].default_value = x
            else:
                link(x, n.inputs[i])
        return n.outputs[0]
    vol = next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME')
    absorb = next(n for n in nt.nodes if n.type=='VOLUME_ABSORPTION')
    mix = next(n for n in nt.nodes if n.type=='ADD_SHADER')
    smoke = vol.inputs['Density'].links[0].from_socket
    hot = absorb.inputs['Density'].links[0].from_socket
    em = nt.nodes.new('ShaderNodeEmission')
    link(vol.inputs['Emission Strength'].links[0].from_socket, em.inputs[1])
    link(vol.inputs['Emission Color'].links[0].from_socket, em.inputs[0])
    source = em.outputs[0]
    if roll:
        # Parts of the fresh charge on the near side are still optically
        # thin. Read the hotter interior through them. Retain the black cap.
        pos = next(n for n in nt.nodes if n.type=='SEPXYZ')
        front = nt.nodes.new('ShaderNodeMapRange')
        front.interpolation_type='SMOOTHSTEP'
        link(pos.outputs['X'],front.inputs[0])
        for i,v in enumerate((1.9,7.7,1.07,.533),1):
            front.inputs[i].default_value = v
        smoke = scalar('MULTIPLY',smoke,front.outputs[0])
        # The rich discharge to the north carries a darker skin than
        # the warmer foreground. Preserve internal light at its rim.
        north = nt.nodes.new('ShaderNodeMapRange')
        north.interpolation_type='SMOOTHSTEP'
        link(pos.outputs['Y'],north.inputs[0])
        for i,v in enumerate((.7,8.8,1.,2.16),1):
            north.inputs[i].default_value = v
        smoke = scalar('MULTIPLY',smoke,north.outputs[0])
        # Leave room between luminous folds. Grain comes primarily from
        # the reacting gas itself, with weaker high-frequency perturbations.
        for n in nt.nodes:
            if n.type=='TEX_NOISE':
                n.inputs['Detail'].default_value = 1.
            if n.type=='MAP_RANGE' and abs(n.inputs[3].default_value-25.2)<.01:
                n.inputs[3].default_value = 17.1
                n.inputs[4].default_value = 10.9
            if n.type=='MAP_RANGE' and abs(n.inputs[4].default_value-2.29)<.001:
                # The upper skin thins first under entrainment. A dark
                # mass still goes down as the tips shear apart in air.
                for f,v in ((FIRST,2.29),(67,2.29),(75,1.88),(85,.47),(99,.39)):
                    n.inputs[4].default_value=v
                    n.inputs[4].keyframe_insert('default_value',frame=f)
            if n.type=='MATH' and n.operation=='MULTIPLY':
                if abs(n.inputs[1].default_value+7.7)<.001:
                    n.inputs[1].default_value = -4.74
                if abs(n.inputs[1].default_value-.257)<.001:
                    n.inputs[1].default_value = .94
        nt.nodes['LOOK_Kerosene'].inputs[1].default_value=(1.,1.76,.83)
        # Warm haze in the interstices. The radiation field extends
        # beyond the reacting sheet and cools as the charge burns out.
        heat=next(n for n in nt.nodes if n.type=='ATTRIBUTE' and n.attribute_name=='BURST_bath')
        haze = scalar('MULTIPLY',heat.outputs['Fac'],.38)
        link(scalar('ADD',em.inputs[1].links[0].from_socket,haze),em.inputs[1])
        # First-order skylight into the unlit soot follows its local mass.
        scatter = nt.nodes.new('ShaderNodeEmission')
        # Use the parcels' own changing albedo. Cold thin layers pick up
        # more daylight, with a much shorter penetration in denser soot.
        pigment=vol.inputs['Color'].links[0].from_socket
        link(pigment,scatter.inputs[0])
        rho=next(n for n in nt.nodes if n.type=='ATTRIBUTE' and n.attribute_name=='density')
        shade=nt.nodes.new('ShaderNodeMapRange')
        shade.interpolation_type='SMOOTHSTEP'
        link(rho.outputs['Fac'],shade.inputs[0])
        for i,v in enumerate((.03,.26,.265,.056),1):
            shade.inputs[i].default_value = v
        link(scalar('MULTIPLY',smoke,shade.outputs[0]),scatter.inputs[1])
        add = nt.nodes.new('ShaderNodeAddShader')
        link(source,add.inputs[0])
        link(scatter.outputs[0],add.inputs[1])
        source = add.outputs[0]
    if mat.name.startswith('CHANNEL_'):
        # Admit more of the fine condensate in the upper shear layer,
        # retaining the feathered edge below the top of the domain.
        for n in nt.nodes:
            if n.type=='MAP_RANGE' and abs(n.inputs[2].default_value+8.35)<.001:
                n.inputs[2].default_value = -6.56
                n.inputs[1].default_value += .62
        # Light scattered back from the ridge by entrained moisture.
        mist=nt.nodes.new('ShaderNodeEmission')
        mist.inputs[0].default_value=(.82,.473,.237,1.)
        link(scalar('MULTIPLY',smoke,nt.nodes['Combustion'].outputs[0]),mist.inputs[1])
        total=nt.nodes.new('ShaderNodeAddShader')
        link(source,total.inputs[0])
        link(mist.outputs[0],total.inputs[1])
        source=total.outputs[0]
    link(scalar('ADD',smoke,hot), absorb.inputs['Density'])
    link(source,mix.inputs[0])
    nt.nodes.remove(vol)


def _flows(sc):
    # The two keyed fire returns and the shared ridge/mouth lights
    # account for indirect illumination. Trace the dense fields directly,
    # without also marching their depth on bounce and shadow paths.
    # At the metric station the well subtends only a few degrees. The
    # common column is very short here and all five cores overlap it.
    for ob in sc.objects:
        if ob.type=='VOLUME' and ob.name.startswith(('BURST_', 'JETS_', 'CHANNEL_')):
            ob.visible_diffuse = ob.visible_glossy = False
            ob.data.render.step_size = (.255 if ob.name.startswith('BURST_') else
                                        .63 if ob.name.startswith('JETS_') else .81)
            ob.visible_shadow = False
        if ob.name.startswith('JETS_Hot.') and ob.type=='MESH':
            ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
    for mat in bpy.data.materials:
        if mat.name.startswith(('BURST_EMIT_Start','JETS_EMIT_Turbine','CHANNEL_EMIT_S3')):
            _soot(mat,mat.name.startswith('BURST_'))
            mat.cycles.volume_step_rate=1.
        if mat.name.startswith(('JETS_EMIT_Pad','JETS_EMIT_Lip')):
            mat.cycles.volume_step_rate = 18.
            nt=mat.node_tree
            gain=nt.nodes['Thrust'].inputs[1]
            fc=nt.animation_data.action.fcurves.find(gain.path_from_id('default_value'))
            for k in fc.keyframe_points:
                k.co.y *= .094 if mat.name.endswith('Pad') else .25
            fc.update()
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 2
    sc.cycles.volume_max_steps = 100


def _steel():
    # Let the differences in the old and new batches of paint survive
    # the long lens. Keep each seam, patch and rivulet in the wall map.
    mat=bpy.data.materials.get('DECK_Field paint')
    if mat:
        for n in mat.node_tree.nodes:
            if n.label=='Repainted panels':
                n.inputs[1].default_value=(.008,.011,.015,1.)
                n.inputs[2].default_value=(.173,.195,.210,1.)
            elif n.label=='Stain below lip':
                n.inputs[2].default_value=(.102,.062,.039,1.)


def apply():
    sc = bpy.context.scene
    _metric(sc.camera)
    sc.view_settings.exposure = .93
    _fire(sc)
    _stock(sc)
    _steel()
    _flows(sc)
    _chips()
    _extra_exposures()
    filmlook.motion_blur(sc, shutter=.5)
    sc.cycles.volume_bounces = max(sc.cycles.volume_bounces, 8)
