"""Take the measure. A fixed east-southeast metric station at 40 fps."""
import bpy
import math
import random
from mathutils import Vector
import base
import craft
import filmlook
import tremble

STATION = (389.65, -223.67, -19.74)
LENS = 53.7
AXIS_X = .511
CENTRE_Z = 56.9
STOP = 6.3
FIRST, LAST = -7, 78


def _station(cam):
    # Level back. Rise gives the mast its headroom and straight verticals.
    tremble.clear(cam)
    cam.animation_data_clear()
    data = cam.data
    data.animation_data_clear()
    cam.location = STATION
    axis = Vector((-STATION[0], -STATION[1], 0.))
    cam.rotation_mode = 'XYZ'
    cam.rotation_euler = axis.to_track_quat('-Z','Y').to_euler()
    data.sensor_width, data.sensor_fit = 36., 'HORIZONTAL'
    data.lens = LENS
    data.shift_x = .5 - AXIS_X
    data.shift_y = (CENTRE_Z - STATION[2]) * LENS / (36. * axis.length)
    data.dof.focus_object = None
    data.dof.focus_distance = axis.length
    data.dof.aperture_blades = 8
    print('S4_focus', filmlook.dof(cam, 'wide', fstop=STOP))
    for frame in (FIRST, LAST):
        for prop in ('location','rotation_euler'):
            cam.keyframe_insert(prop, frame=frame)
        data.keyframe_insert('lens', frame=frame)

    # The first pressure rise at the deflector arrives 1.31 s later here.
    # Same 6–17 Hz pitch/yaw as the shared mount, still well below the
    # post-release excursions. Sample at the overcranked camera rate.
    delay = axis.length / 343.
    def response(f):
        q = max(0., min(1., (base.T(f) - delay + 3.60) / 1.94))
        return .09 + .91*q*q*(3.-2.*q)
    key = 'S4_metric'
    tremble.PRESETS[key] = dict(tremble.PRESETS['shiver'], calm=.48,
        bump=(0.,0.), roll=(0.,0.,0.), fast_hz=(6./base.SLOW,17./base.SLOW),
        gust_every=1.24*base.SLOW)
    try:
        result = tremble.bake(cam, LAST-FIRST+1, first_frame=FIRST, seed=5063,
            preset=key, location=False, peak_px=1.42, width=3840, substeps=6,
            envelope=response)
        print('S4_mount', result['say'])
    finally:
        del tremble.PRESETS[key]


def _wash(f):
    # Return off the jet where it turns on the ridge. The shoulder at
    # f26 marks all five at full power. Exhaust crossing the mouth
    # intermittently obscures the hot centre after that.
    levels = ((-9,.05),(2,.105),(10,.27),(18,.60),(22,.53),(26,1.26),
              (31,.74),(37,1.18),(43,.91),(50,.72),(54,1.21),(61,.79),
              (66,.99),(71,.72),(76,1.09),(82,.87))
    for (a,x),(b,y) in zip(levels,levels[1:]):
        if f <= b:
            u=max(0.,(f-a)/(b-a))
            return x+(y-x)*u*u*(3.-2.*u)
    return levels[-1][1]


def _return(name, where, target, shape, reach, tint, watts):
    name = 'S4_' + name
    light = bpy.data.lights.new(name, 'AREA')
    ob = bpy.data.objects.new(name, light)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = where
    ob.rotation_euler = (Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
    light.shape = 'RECTANGLE'
    light.size, light.size_y = shape
    light.color = tint
    light.cycles.max_bounces = 1
    light.use_custom_distance = True
    light.cutoff_distance = reach
    for f in range(FIRST-1, LAST+2):
        u = _wash(f - (2.5 if name.endswith('Mouth') else 0.))
        light.energy = watts * (.04 + .96*u)
        light.keyframe_insert('energy', frame=f)
    # Small changes in how the turbulence reflects the hot core.
    noise = craft.flicker(ob, amount=.22, frames_per_change=3.6,
                          seed=412 if name.endswith('Mouth') else 508, frame=LAST+1)
    mod = noise.modifiers[-1]
    mod.use_restricted_range = True
    mod.frame_start, mod.frame_end = 4., LAST + 12.
    mod.blend_in = 19.


def _light(scene):
    # The two visible reflecting patches on either side of the jet.
    _return("Apron", (23., -7., -11.22), (15.,4.,-1.),
            (31., 6.), 62., (1.,.374,.085), 235000.)
    _return("Mouth", (1.,-56.,-9.), (2.,-93.,19.),
            (12., 6.), 80., (1.,.58,.245), 161000.)

    # The core lights the steel progressively to all-five thrust OK.
    for tag, low, high in (('Ridge', .42, 3.24), ('South', .50, 1.06),
                           ('North', .53, .79), ('Lips',.58,1.72)):
        ob = bpy.data.objects.get('BASE_LAMP_'+tag)
        if ob is None or ob.type != 'LIGHT': continue
        anim = ob.data.animation_data
        if not anim or not anim.action: continue
        for fc in anim.action.fcurves:
            if fc.data_path != 'energy': continue
            for f in range(FIRST-1,0):
                fc.keyframe_points.insert(f,fc.evaluate(0.))
            for f in range(base.N+2,LAST+2):
                fc.keyframe_points.insert(f,fc.evaluate(base.N+1))
            for key in fc.keyframe_points:
                u = _wash(key.co.x)
                key.co.y *= low + (high-low)*u
                key.interpolation='LINEAR'
            fc.update()

    # Slightly denser at the top of the graduated filter, leaving the
    # sun direction and size intact. Reduce fill by 14%.
    scene.view_settings.exposure -= .22
    sky = scene.world.node_tree.nodes.get('Background')
    if sky and not sky.inputs['Strength'].is_linked:
        sky.inputs['Strength'].default_value *= .86
    world=scene.world.node_tree
    for n in world.nodes:
        if n.type == 'MIX_RGB' and n.inputs[0].is_linked:
            n.inputs[1].default_value = (.495,.531,.57,1.)
            n.inputs[2].default_value = (.119,.175,.222,1.)
    # Sample higher into the same photographed overcast for the lens.
    # Leave the shared hemispheric light and reflection map alone.
    gamma=next((n for n in world.nodes if n.type=='GAMMA'),None)
    if gamma and gamma.inputs[0].is_linked:
        env=gamma.inputs[0].links[0].from_node
        rot=env.inputs[0].links[0].from_node
        coord=world.nodes.new('ShaderNodeMapping')
        coord.inputs['Rotation'].default_value=rot.inputs['Rotation'].default_value
        coord.inputs['Rotation'].default_value[2]+=.373
        coord.inputs['Scale'].default_value[2]=1.07
        world.links.new(rot.inputs[0].links[0].from_socket,coord.inputs[0])
        sky=world.nodes.new('ShaderNodeTexEnvironment')
        sky.image=env.image
        world.links.new(coord.outputs[0],sky.inputs[0])
        world.links.new(sky.outputs[0],gamma.inputs[0])
        gamma.inputs[1].default_value=2.24
    if scene.node_tree:
        for n in scene.node_tree.nodes:
            if n.name.endswith('FILM_lens_fall'):
                n.inputs[1].default_value = -.145
            if n.name == 'LOOK_Print.Veil':
                n.inputs['Strength'].default_value *= 2.05
                n.inputs['Size'].default_value = .525
            if n.name.endswith('FILM_lens_grain'):
                n.inputs[0].default_value = .65


def _outlets(scene):
    # Both outlet grids start at grade. Match the AS-506 crest at the end
    # of this exposure, retaining the mouth positions and the 40 Hz clock.
    # Changes apply to actual grid space before the handle extrapolation.
    settings = {'SOUTH': (1.092, 1.72, .074), 'NORTH': (1.23, 1.18, .08),
                'CHANNEL': (1.,1.22,.016), 'JETS': (1.,.70,.012)}
    for ob in scene.objects:
        if ob.type!='VOLUME' or 'gas_key' not in ob.data: continue
        owner=ob.name.partition('_')[0]
        if owner not in settings: continue
        scale, step, threshold=settings[owner]
        ob.scale.z=scale
        ob.location.z=base.GRADE + (ob.location.z-base.GRADE)*scale
        ob.data.render.step_size=step
        ob.data.render.clipping=threshold

    # Daylight and diffuse return in the two big banks. Sample by optical
    # depth, leaving the full eight scattering events for the white steam.
    for m in bpy.data.materials:
        owner,_,part=m.name.partition('_EMIT_')
        if not part or owner not in settings: continue
        m.cycles.volume_sampling='DISTANCE'
        if owner=='JETS':
            # The overlapping core meshes are saturated at this distance.
            m.cycles.volume_step_rate=4.
        if owner=='CHANNEL':
            # Incandescence of the deflected sheet follows pressure in
            # the well, with less modulation than the grazing reflection.
            nt=m.node_tree
            power=nt.nodes['Combustion'].outputs[0]
            for f in range(FIRST-1,LAST+2):
                power.default_value=.415+1.73*_wash(f)
                power.keyframe_insert('default_value',frame=f)
        if owner not in ('SOUTH','NORTH'): continue
        nt=m.node_tree
        nodes={n.label:n for n in nt.nodes if n.label}
        pv=next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME')
        # Narrow hot channels in the moving folds. The outer condensate
        # picks up amber from the walls, the core sees the jet directly.
        if owner=='SOUTH':
            inner=nodes['Hot inner walls']
            inner.inputs[1].default_value=.29
            inner.inputs[2].default_value=.83
            inner.inputs[3].default_value=.035
            nodes['Reach of reflected fire'].inputs[3].default_value=7.35
            nodes['Penumbra'].inputs[1].default_value=5.
            nodes['Shade under the overturn'].inputs[2].default_value=14.
            tint=nt.nodes.new('ShaderNodeMixRGB')
            tint.inputs[1].default_value=(1.,.205,.026,1.)
            tint.inputs[2].default_value=(1.,.529,.146,1.)
            nt.links.new(inner.outputs[0],tint.inputs[0])
            nt.links.new(tint.outputs[0],pv.inputs['Emission Color'])
        else:
            nodes['Heat from the mouth'].inputs[3].default_value=2.5
            nodes['Open hot pockets'].inputs[1].default_value=.84
            nodes['Open hot pockets'].inputs[2].default_value=1.54
            nodes['Diffuse return'].inputs[3].default_value=.26
            nodes['Reflected fire beneath the cap'].inputs[2].default_value=10.
            tint=nodes['Return filtered by the soot']
            nt.links.new(nodes['Open hot pockets'].outputs[0], tint.inputs[0])
            tint.inputs[1].default_value,tint.inputs[2].default_value=(
                (1.,.195,.032,1.),(1.,.45,.135,1.))

    # The small close-up bounce lights inside the liner have no reach
    # outside it. The jet, channel and their major returns remain active.
    for ob in scene.objects:
        if ob.type!='LIGHT': continue
        if ob.name.startswith('LOOK_'):
            ob.hide_render=True
        if ob.name in ('BASE_LAMP_Lips','BASE_LAMP_Ridge','S4_Apron'):
            ob.visible_volume_scatter=False


def _gas_handles(scene):
    """Extrapolate only beyond the cache. Keep the four fully simulated
    fields unaltered on every exposed frame including the shutter tails.
    The south solve already includes the entire incoming handle.
    """
    # Fractional expansion per second about a fixed origin, in XYZ.
    # At cut-out: ~46 m/s upward at the 110 m south crest, ~20 north.
    flows = {
        'SOUTH': ((0., base.MOUTHS[0], base.GRADE), (.16,.48,.42)),
        'NORTH': ((0., base.MOUTHS[1], base.GRADE), (.13,.38,.43)),
        'CHANNEL': ((0.,0.,base.APRON_Z), (0.,.17,0.)),
        'JETS': ((0.,0.,0.), (0.,0.,.14)),
    }
    for ob in scene.objects:
        if ob.type != 'VOLUME' or 'gas_key' not in ob.data: continue
        owner = ob.name.partition('_')[0]
        if owner not in flows or not ob.parent or 'gas' not in ob.parent: continue
        start, end = ob.parent['gas']['frames']
        for edge, target in ((start, FIRST-1), (end, LAST+1)):
            if edge < FIRST or edge > LAST: continue
            if not ob.name.endswith('_%04d'%edge): continue
            incoming = target < edge
            # Extend the outlying exposure. Leave the inner switch intact.
            for fc in craft.curves(ob):
                if fc.data_path not in ('hide_render','hide_viewport'): continue
                for k in fc.keyframe_points:
                    if (k.co.x-edge)*(target-edge)>0:
                        k.co.y = 0.
                fc.update()
            # The leading front at the north outlet is still accelerating.
            pivot, rate = flows[owner]
            if incoming and owner=='NORTH': rate=(.62,1.36,1.54)
            sec = (target-edge)/base.RATE
            start_pos = ob.location.copy()
            start_scale=ob.scale.copy()
            for f, dt in ((edge,0.),(target,sec)):
                factor=tuple(1.+dt*r for r in rate)
                ob.scale = tuple(s*q for s,q in zip(start_scale,factor))
                ob.location = tuple(p+(x-p)*q for p,x,q in zip(pivot,start_pos,factor))
                ob.keyframe_insert('location',frame=f)
                ob.keyframe_insert('scale',frame=f)
            for fc in craft.curves(ob):
                if fc.data_path in ('scale','location'):
                    for k in fc.keyframe_points: k.interpolation='LINEAR'


def _ice_handles(scene):
    """Continue the velocity of each flying plate past the window trim.
    Respect release times and end low trajectories at the launcher."""
    for ob in scene.objects:
        if not ob.name.startswith('LIFE_Ice.') or 'release_T' not in ob: continue
        curves = craft.curves(ob)
        height = next((fc for fc in curves if fc.data_path=='location' and fc.array_index==2),None)
        if height is None: continue
        for fc in curves:
            if fc.data_path in ('location','rotation_quaternion'):
                fc.extrapolation = 'LINEAR'
        birth = base.frame_at(ob['release_T'])
        stop = LAST+2.
        if height.evaluate(LAST) < 7.:
            for f in range(base.N+1, LAST+1):
                if height.evaluate(f)<7.:
                    stop=f
                    break
        for fc in curves:
            if fc.data_path != 'scale': continue
            pts=fc.keyframe_points
            if len(pts)<4: continue
            # The first and last zeroes belong to the generic shot cut.
            # Only move those zeroes, never a contact or release key.
            if abs(pts[0].co.x-.02)<.01 and pts[1].co.y>0.:
                t = max(FIRST-1., birth)
                pts[0].co.x = t
                size = pts[1].co.y
                fc.update()
                if t+base.SLOW < .48:
                    pts.insert(t+base.SLOW, size).interpolation='LINEAR'
            if abs(pts[-1].co.x-(base.N+.98))<.01 and pts[-2].co.y>0.:
                if height.keyframe_points[-1].co.x < base.N+1.4: continue
                size = pts[-2].co.y
                pts[-1].co.x = stop
                fc.update()
                if stop>base.N+2.:
                    pts.insert(stop-1., size).interpolation='LINEAR'
            fc.update()


def _gull_pose(shoulder, wrist, tuck):
    """Gull at 200 m. Keep the breast and tail full-sized through the
    upstroke, with the primaries lagging the wrist on the return."""
    vertices, faces, feather = [], [], []
    def strip(row, tone):
        i = len(vertices)
        for j,section in enumerate(row):
            vertices.extend(section)
            if j:
                p=i+2*j
                faces.append((p-2,p,p+1,p-1))
                feather.append(tone)
    # Rings along the keel through the nape and bill.
    for j,(x,r,h,z) in enumerate(((-.192,.009,.009,.022),(-.104,.045,.05,.0),
            (.006,.062,.061,-.006),(.092,.047,.049,.006),(.139,.036,.04,.039),
            (.184,.034,.033,.045),(.211,.014,.012,.04),(.268,.002,.002,.032))):
        for k in range(8):
            a=k*math.pi/4
            vertices.append((x,r*math.cos(a),z+h*math.sin(a)))
            if j:
                p=8*j+k
                q=8*j+(k+1)%8
                faces.append((p-8,q-8,q,p))
                feather.append(1 if j<6 else 2)
    strip([((-.109,-.038,.01),(-.109,.038,.01)),
           ((-.268,-.084,.037),(-.268,.084,.037))],0)
    # The leading edge folds toward the body on the recovery stroke.
    for sign in (-1,1):
        row=[]
        for span,lead,chord in ((.029,.073,.186),(.148,.058,.197),(.254,.097,.184),
            (.303,.105,.173),(.415,.081,.156),(.506,.035,.118),
            (.577,-.016,.083),(.636,-.082,.044),(.665,-.137,.009)):
            reach=min(span,.303)
            end=max(0.,span-.303)
            y=sign*(reach*math.cos(shoulder)+end*math.cos(wrist)*(1.-tuck))
            z=.015+reach*math.sin(shoulder)+end*math.sin(wrist)
            x=lead-tuck*end
            row.append(((x,y,z),(x-chord,y,z-.104*chord)))
        strip(row[:6],0)
        strip(row[5:],2)
    return vertices,faces,feather


def _birds(scene):
    rng=random.Random(394)
    birds=[o for o in scene.objects if o.name.startswith('MOTION_bird_0_')]
    if not birds: return
    materials=[]
    for tag,col in (('Mantle',(.215,.227,.238)),('Breast',(.50,.48,.44)),
                    ('Tips',(.053,.046,.044))):
        m=bpy.data.materials.new('S4_'+tag)
        m.use_nodes=True
        tree=m.node_tree
        bs=tree.nodes['Principled BSDF']
        bs.inputs['Roughness'].default_value=.89
        mix=tree.nodes.new('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1.
        mix.inputs[1].default_value=(*col,1.)
        tree.links.new(tree.nodes.new('ShaderNodeObjectInfo').outputs['Color'],mix.inputs[2])
        tree.links.new(mix.outputs[0],bs.inputs['Base Color'])
        materials.append(m)
    poses=[_gull_pose(*args) for args in ((.69,.96,.015),(.41,.84,.01),
          (-.09,.35,0.),(-.47,-.27,.015),(-.48,-.80,.053),(-.06,-.86,.32),
          (.47,-.48,.38),(.74,.39,.16))]
    for ob in birds:
        scale=ob.scale.x*.925
        for fc in craft.curves(ob):
            if fc.data_path=='scale':
                ob.animation_data.action.fcurves.remove(fc)
        ob.scale=(scale,)*3
        k=rng.uniform(.7,1.)
        ob.color=(k,k,k,1.)
        me=bpy.data.meshes.new('S4_Gull')
        me.from_pydata(poses[0][0],[],poses[0][1])
        for mat in materials: me.materials.append(mat)
        for poly,slot in zip(me.polygons,poses[0][2]):
            poly.material_index=slot
            poly.use_smooth=True
        me.update()
        ob.data=me
        ob.shape_key_add(name='Soaring')
        keys=me.shape_keys
        keys.use_relative=False
        for phase,(verts,_,__) in enumerate(poses[1:]+poses[:1]):
            block=ob.shape_key_add(name='Flight %i'%(phase+1),from_mix=False)
            block.interpolation='KEY_CARDINAL'
            for v,p in zip(block.data,verts): v.co=p
        # Independent phases and rates at the 40 fps capture speed.
        duration=base.RATE/rng.uniform(2.72,3.32)
        start=rng.uniform(-duration,0.)
        for f,t in ((start,0.),(start+duration,keys.key_blocks[-1].frame)):
            keys.eval_time=t
            keys.keyframe_insert('eval_time',frame=f)
        fc=craft.curves(keys)[0]
        for pt in fc.keyframe_points: pt.interpolation='LINEAR'
        fc.modifiers.new('CYCLES')


def _weather():
    """Pull the water marks down the actual sloping pours. Deepen the
    damp joins selectively and retain the concrete's aggregate underneath."""
    from region_apron import Finish
    for i in range(3):
        mat=bpy.data.materials.get('APRON_Beton'+str(i))
        if not mat: continue
        g=Finish(mat)
        uv=next((n for n in g.t.nodes if n.type=='ATTRIBUTE' and
                 n.attribute_name=='APRON_downhill'),None)
        if not uv: continue
        p=uv.outputs['Vector']
        slope=g.node('SeparateXYZ',-1640,3800)
        g.set(slope,0,p)
        w=g.noise(g.scale(p,(.345,2.3,.19),-1660,4180),1.,3.1,-1450,4180)
        runs=g.noise(g.scale(p,(2.17,1.65,.36),-1660,4900),1.,2.6,-1450,4900)
        patches=g.math('ADD',w,g.math('MULTIPLY',runs,.47,-1090,4450),-882,4400)
        damp=g.ramp(patches,[(.42,.78),(.52,.68),(.605,.38),(.702,.04),(.764,.0)],-630,4400)
        wet=g.math('MULTIPLY',damp,slope.outputs['Z'],-320,4290)
        rain=g.ramp(runs,[(.415,.012),(.558,.05),(.665,.46),(.773,.78)],-590,5070)
        fall=g.ramp(slope.outputs['Y'],[(0,.98),(.21,.61),(.63,.08),(.99,.33)],-590,4750)
        oxide=g.math('MULTIPLY',g.math('MULTIPLY',rain,fall,-210,4890),slope.outputs[2],15,4800)
        inp=g.p.inputs['Base Color']
        old=inp.links[0].from_socket
        stain=g.mix(old,'8C6146',oxide,232,4340,'MULTIPLY')
        g.set(g.p,'Base Color',g.mix(stain,'676768',wet,476,4290,'MULTIPLY'))
        g.set(g.p,'Roughness',g.math('SUBTRACT',.82,g.math('MULTIPLY',wet,.64,62,4000),393,3990))

    # Scattering changes across the existing insulation frost. The fuel
    # tank, vehicle marks and adhesion mask are untouched.
    import shared as s
    from region_stack import Finish as Enamel
    used=set()
    for belt in s.ICE_BELTS:
        ob=bpy.data.objects.get(base.STACK['stack_prefix']+'.'+belt[0]+'.Ice')
        if not ob: continue
        mat=ob.data.materials[0]
        if mat in used: continue
        used.add(mat)
        g=Enamel(mat)
        bands=g.streaks((.46,.46,1.62),detail=3.5)
        p=g.math('MULTIPLY_ADD',bands,3.9,-1.68,clamp=True)
        g.tint(p,(.671,.751,.824,1.))


def apply():
    scene = bpy.context.scene
    _station(scene.camera)
    _light(scene)
    _outlets(scene)
    _gas_handles(scene)
    _ice_handles(scene)
    _weather()
    _birds(scene)
    cap = scene.cycles.samples
    filmlook.quality(scene, 'wide')
    scene.cycles.samples = cap
    scene.cycles.volume_bounces = max(8, scene.cycles.volume_bounces)
    scene.cycles.adaptive_min_samples = 12
    scene.cycles.max_bounces = 8
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 3
    filmlook.motion_blur(scene, shutter=.50)
    scene.frame_set(scene.frame_current)
