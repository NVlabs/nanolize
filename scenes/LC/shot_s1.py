"""Against the fall. Northwest socket, looking across the near corner at F-1 #2."""
import bpy
from mathutils import Vector

import base as b
import shared as s
import filmlook


MOUNT = (-13.29, 14.35, 4.37)
AIM = (-3.022, 3.065, 5.555)
LENS = 34.4
FOCUS = 12.85
STOP = 4.
FIRST, LAST = -8, 70  # Allow full shutter at both extended ends.


def _socket(cam):
    # The deck itself is the reference. Never follow the engine with the lens.
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    cam.delta_location = (0., 0., 0.)
    cam.delta_rotation_euler = (0., 0., 0.)
    cam.location = MOUNT
    cam.rotation_euler = (Vector(AIM)-cam.location).to_track_quat('-Z','Y').to_euler()
    d = cam.data
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    d.shift_x = d.shift_y = 0.
    d.lens = LENS
    d.dof.focus_object = None
    d.dof.focus_distance = FOCUS
    d.dof.aperture_blades = 8
    print('S1 optical depth', filmlook.dof(cam, 'close', STOP, coc_mm=.009375))
    vib = s.pad_shiver(cam, LAST-FIRST+1, b.time_at(FIRST), slow=b.SLOW,
                       site='deck', seed=506, first_frame=FIRST)
    print('S1 mount', vib['say'])


def _return(scene, label, origin, target, size, power, tint):
    data = bpy.data.lights.new('S1_' + label, 'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.energy, data.color = power, tint
    data.cycles.max_bounces = 1
    obj = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(obj)
    obj.location = origin
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    return data


def _meter(scene):
    scene.view_settings.exposure = -.48
    for name, ev in (('Lips',-1.13), ('Impact',-1.73)):
        lamp = bpy.data.objects.get('FIRE_LAMP_'+name)
        if lamp is not None and lamp.type == 'LIGHT':
            lamp.data.exposure += ev
            # The two reinforcing returns duplicate part of the real
            # in-scatter in the VDB. Avoid lighting hot mist twice.
            lamp.data.volume_factor = .38 if name=='Impact' else .67

    # Two parts of the hot liner, glimpsed as reflections in the turned seams.
    _return(scene, 'East liner', (-.84,4.20,1.7), (-3.3,4.8,4.7),
            (2.75,1.6), 1580., (1.,.595,.214))
    _return(scene, 'West liner', (-5.55,.8,1.01), (-5.3,3.1,4.7),
            (2.8,1.4), 460., (1.,.41,.083))
    # Indirect light from the white pipe runs picks up the falling ice.
    _return(scene, 'Lagging', (-3.98,10.96,9.97), (-5.62,8.28,6.8),
            (3.45,2.25), 128., (.911,.957,1.))
    # Open sky reflected in the north face of the quilt.
    _return(scene, 'North sky', (-8.46,6.71,8.32), (-3.35,4.46,5.01),
            (2.9,4.2), 19., (.75,.841,1.))
    # A much fainter edge from the western sky on the mast vents and hoses.
    _return(scene, 'West sky', (-12.4,1.3,8.5), (-7.09,1.81,5.7),
            (3.15,5.1), 97., (.618,.81,1.))


def _ice_handles():
    # Continue the near, already airborne plates across the editorial handles.
    # LIFE has a key on either side of the shutter to retire each instance.
    # Only touch the cut keys, never the physical release and impact keys.
    from craft import curves
    from math import sqrt
    col = bpy.data.collections.get('LIFE')
    if col is None:
        return
    for ob in col.objects:
        if 'release_T' not in ob or ob.type != 'MESH':
            continue
        motion = {(fc.data_path,fc.array_index): fc for fc in curves(ob)}
        z = motion.get(('location',2))
        scale = [motion.get(('scale',axis)) for axis in range(3)]
        if not (z and all(scale)):
            continue
        full = max(k.co.y for k in scale[0].keyframe_points)
        for edge,idx,step in ((.49,0,-1.), (b.N+.51,-1,1.)):
            height = z.evaluate(edge)
            if not b.DECK_Z < height < 17. or full <= 0.:
                continue
            if scale[0].evaluate(edge) < .999*full:
                continue
            keys = [fc.keyframe_points[idx] for fc in scale]
            if any(abs(k.co.x - (edge + step*.47)) > .01 or k.co.y!=0 for k in keys):
                continue
            stop = max(FIRST,b.frame_at(ob['release_T'])) if idx==0 else LAST
            if idx==-1:
                # Last tangent to the flight, bounded at deck height.
                v = b.RATE*(height-z.evaluate(edge-1.))
                t = (v+sqrt(v*v+19.6133*(height-b.DECK_Z)))/9.80665
                stop = min(stop,edge+b.RATE*t)
            if (stop-edge)*step < .5:
                continue
            for fc in motion.values():
                if fc.data_path in ('location','rotation_quaternion'):
                    fc.extrapolation='LINEAR'
            for fc,k in zip(scale,keys):
                size = fc.evaluate(edge)
                k.co.x=stop+.33*step
                fc.keyframe_points.insert(stop,size).interpolation='LINEAR'
                fc.update()


def _spray_handles():
    # Let the existing drops complete their analytic paths through the tail.
    from craft import curves
    tree = bpy.data.node_groups.get('SPRAY_S1_Scatter')
    if tree:
        for n in tree.nodes:
            if n.type == 'MATH' and n.operation == 'MINIMUM' and n.inputs[0].is_linked:
                node = n.inputs[0].links[0].from_node
                if node.bl_idname == 'GeometryNodeInputSceneTime' and n.inputs[1].default_value == b.N+1:
                    n.inputs[1].default_value = LAST
    # Keep the specular ripples travelling once the jets are fully open.
    for name in ('SPRAY_S1_Spindrift', 'SPRAY_S1_AeratedWater'):
        mat = bpy.data.materials.get(name)
        if mat is None or not mat.use_nodes:
            continue
        for fc in curves(mat.node_tree):
            pts = fc.keyframe_points
            if len(pts) == 2 and pts[0].co.x == 1 and pts[1].co.x == b.N+1:
                pts[0].interpolation = pts[1].interpolation = 'LINEAR'
                fc.extrapolation = 'LINEAR'


def _column_handles():
    """Keep the column attached through the eight spare frames each side.
    There is one bake for 1..61. Continue its boundary field between the
    stationary wedge and the moving outlet, only outside that interval.
    """
    from craft import curves
    # The white core is parented to the stack. Match FIRE's keyed depth to
    # the fixed wedge while the lip and the simulation boundary travel up.
    core = bpy.data.objects.get('FIRE_Heart.Pad')
    if core is not None and core.type == 'MESH':
        depth = -min(v.co.z for v in core.data.vertices)
        if depth > 0:
            for f in (*range(FIRST, 0), *range(b.N+2, LAST+1)):
                core.scale.z = (s.rise(b.time_at(f)) + core.location.z - b.APRON_Z) / depth
                core.keyframe_insert('scale', index=2, frame=f)

    for edge, stop, step in ((1,FIRST,-1), (b.N,LAST,1)):
        ob = bpy.data.objects.get('FIRE_S1_Column.VDB_%04d' % edge)
        if ob is None or ob.type != 'VOLUME':
            continue
        if edge == 1:
            for prop in ('hide_render','hide_viewport'):
                setattr(ob, prop, False)
                for f in (FIRST,0):
                    ob.keyframe_insert(prop, frame=f)
        z, scale = ob.location.z, ob.scale.z
        height = s.rise(b.time_at(edge)) - b.APRON_Z
        for f in range(edge, stop+step, step):
            stretch = (s.rise(b.time_at(f))-b.APRON_Z) / height
            ob.scale.z = scale * stretch
            ob.location.z = b.APRON_Z + (z-b.APRON_Z) * stretch
            ob.keyframe_insert('scale', index=2, frame=f)
            ob.keyframe_insert('location', index=2, frame=f)
    # The column shader carries a gas-kind suffix. The optical core has
    # its own copy of the same moving boundary at the join.
    for mat in bpy.data.materials:
        if not mat.name.startswith(('FIRE_EMIT_Mantle', 'FIRE_EMIT_Pad')) or not mat.use_nodes:
            continue
        for fc in curves(mat.node_tree):
            if 'Shear time' in fc.data_path:
                # Carry the last measured rate, including through the shutter.
                for f, offset in ((0, -1), (b.N+1, 1)):
                    rate = fc.evaluate(f) - fc.evaluate(f-offset)
                    fc.keyframe_points.insert(f+9*offset,fc.evaluate(f)+9*rate)


def _handles():
    # Extend the same ascent clock past the last two shutter keys in base.
    for frame in range(b.N+3, LAST+1):
        t = b.time_at(frame)
        s.set_stack(b.STACK, t, frame)
        s.set_pad(b.PAD, t, frame)
        s.set_cape(b.CAPE, t, frame)
    wash = bpy.data.objects.get('FIRE_Wash.Bounce')
    if wash is not None and all(wash.get(k) is not None for k in
                                ('Lips','Impact','Ridge','South','North','Column')):
        for frame in (*range(FIRST,0), *range(b.N+2,LAST+1)):
            s.set_flame_light(wash, b.time_at(frame), frame)



def _hot_flow(sc):
    """Resolve the fuel film on a primary ray. A deck reflection or a
    multiple scattering path sees the averaged heat of the same VDB."""
    from region_fire import Field
    m = bpy.data.materials.get('FIRE_EMIT_Mantle.column')
    if m is None:
        return
    F = Field(m)
    nodes = F.tree.nodes
    def tune(name, *values):
        node=nodes[name]
        for i,x in enumerate(values):
            if x is not None:
                node.inputs[i].default_value=x

    # Start dark directly from the lip. The thinner threads glow
    # through a lower optical depth. Vary the erosion and mixing distance
    # with each of FIRE's moving fields in the local injector coordinates.
    tune('Map Range.009', None,.404,.606,15.6,2.28)
    tune('Map Range.008', None,1.35,1.79,.071,1.)
    tune('Map Range.001', None,.393,.577)
    tune('Map Range.002', None,.0,1.49)
    tune('Math.030', None,.237,-.1185)
    tune('Math.039', None,.59,-1.15)
    tune('Math.040', None,1.72)
    tune('Map Range.003', None,-.19,.185)
    tune('Math.048', None,3.39)
    tune('Math.049', None,-1.12)
    tune('Map Range.006', None,-.23,.197)
    tune('Map Range.007', None,-.275,.219)
    tune('Mix (Legacy)',None,(.004,.001,.0006,1.),(.204,.032,.009,1.))
    tune('Mix (Legacy).001',None,None,(6.25,2.11,.24,1.))
    tune('Map Range.011',None,.528,.637)
    tune('Map Range.012',None,.015,1.86,.38,1.)
    tune('Math.069',None,None,.604)
    tune('Math.075',.25)
    tune('Math.079',.23)
    tune('Math.100',.67)
    # The core is seen in projection through the cooler rim. Its first
    # metre is rich amber before the unprotected white gas opens up.
    radial = nodes['Math.022'].outputs[0]
    depth = nodes['Math.021'].outputs[0]
    density = nodes['Math.045'].outputs[0]
    folds = nodes['Noise Texture'].outputs[0]
    hot = F.times(F.ramp(radial,1.01,1.64,1.,0.), F.ramp(depth,0.,1.99,.08,1.),
                  F.ramp(depth,2.21,3.13,1.,0.),F.ramp(folds,.29,.7,.17,2.21),density)
    em = nodes['Emission']
    F.wire(F.vec('ADD',em.inputs[0].links[0].from_socket,
                 F.vec('SCALE',(1.,.209,.027),hot)),em.inputs[0])

    # The simulation's white-hot interior is veiled by a yellower fringe.
    edge,heart = [i for i in nodes['Mix'].inputs if i.enabled][-2:]
    edge.default_value=(1.,.34,.009,1.)
    heart.default_value=(1.,.81,.32,1.)
    # Return light from the hot liner falls off quickly above the steel.
    tune('Math.113',2.83)
    tune('Vector Math.023',(1.,.52,.052))
    tune('Map Range.031',None,1.86,3.07)
    # Keep the small camera scattering term. Pure absorption gave the
    # denoiser the normals of a different engine behind the column.
    # Existing averaged shader retains the combustion grids and band.
    # Avoid evaluating four turbulent scales on secondary paths.
    mix=nodes['Mix Shader']
    path=nodes['Light Path'].outputs['Is Camera Ray']
    F.wire(F.op('SUBTRACT',1.,path),mix.inputs[0])
    # Don't evaluate the fuel layer at all in a cell without soot or flame.
    vacuum=F.node('ShaderNodeMixShader')
    F.wire(F.op('GREATER_THAN',density,.00001),vacuum.inputs[0])
    F.wire(mix.outputs[0],vacuum.inputs[2])
    F.wire(vacuum.outputs[0],nodes['Material Output'].inputs['Volume'])
    # The cooling jackets reflect the hot volume. The six return lamps
    # supply diffuse bounce. Keep the separate white cores inside the flow.
    for ob in bpy.data.collections['FIRE'].objects:
        if ob.type=='VOLUME' or ob.name.startswith('FIRE_Heart.'):
            ob.visible_diffuse=False
            ob.visible_shadow=ob.type=='VOLUME'
            ob.visible_volume_scatter=False

    for name in ('Pad','Lip1','Lip2','Lip3','Lip4','Lip5'):
        core=bpy.data.materials.get('FIRE_EMIT_'+name)
        if core:
            nt=core.node_tree
            edge,heart=[i for i in nt.nodes['Mix'].inputs if i.enabled][-2:]
            edge.default_value=(1.,.465,.031,1.)
            heart.default_value=(1.,.815,.41,1.)
            pin=nt.nodes['Emission'].inputs['Strength']
            factor=nt.nodes.new('ShaderNodeMath')
            factor.operation='MULTIPLY'
            factor.inputs[1].default_value=.42
            nt.links.new(pin.links[0].from_socket,factor.inputs[0])
            nt.links.new(factor.outputs[0],pin)
    # Maintain cloud self-shadowing and the eight scattering events.
    # Distant bounced light from the small sliver of southern cloud is
    # already present in the hemispheric sky and the south return lamp.
    for ob in sc.objects:
        if ob.type=='VOLUME' and ob.name.startswith('SOUTH_'):
            ob.visible_diffuse=False
            ob.visible_glossy=False
            ob.data.render.step_size=2.1
    c=sc.cycles
    c.diffuse_bounces=1
    c.glossy_bounces=2
    c.transmission_bounces=4
    c.volume_step_rate=3.32
    c.volume_bounces=8


def _shoulder(sc):
    # One stock and one exposure for the shot. Protect the high end of
    # the negative before the light scatters through the camera port.
    nt=sc.node_tree
    glow=nt.nodes.get('LOOK.Veil')
    if not glow:
        return
    glow.inputs['Size'].default_value=.247
    glow.inputs['Strength'].default_value=.154
    bloom=nt.nodes.get('LOOK.FILM_lens_halation')
    if bloom:
        bloom.inputs['Size'].default_value=.54
        bloom.inputs['Strength'].default_value=.021
    src=glow.inputs[0].links[0].from_socket
    bw=nt.nodes.new('CompositorNodeRGBToBW')
    nt.links.new(src,bw.inputs[0])
    # Unit gain up to three times reference white. Asymptotic response
    # approaches a white exposure of about 11 through the clear aperture.
    high=filmlook._math(nt,'S1_knee','SUBTRACT',bw.outputs[0],3.)
    high=filmlook._math(nt,'S1_high','MAXIMUM',high,0.)
    div=filmlook._math(nt,'S1_shoulder','MULTIPLY_ADD',high,1./11.3,1.)
    gain=filmlook._math(nt,'S1_response','DIVIDE',1.,div)
    nt.links.new(filmlook._mix(nt,'S1_port','MULTIPLY',src,gain),glow.inputs[0])
    grain=nt.nodes.get('LOOK.FILM_lens_grain')
    if grain:
        grain.inputs[0].default_value=.58



def _carbon():
    """Fire on the return flow. Little knots of incandescent carbon and
    eroded liner grit lifted from just INSIDE the wet northwest rim.
    Compact particles only, with gravity and linear drag. The continuous
    jet, its dark film, absorption and radiance all stay in the VDB."""
    import sim, numpy as np
    col=bpy.data.collections.get('FIRE')
    if not col or not bpy.data.materials.get('FIRE_EMIT_Mantle.column'):
        return
    rng=np.random.default_rng(392506)
    # Correlated bursts as the shear front rises into view. A quicker and
    # narrower outflow beside the west mast than beside the north casting.
    count=385
    n=32*count
    def packets(lo,hi):
        return np.repeat(rng.uniform(lo,hi,count),32)
    def jitter(a):
        return rng.normal(0.,a,n)
    north=packets(0.,1.)<.42
    off=packets(2.33,6.43)+jitter(.084)
    rim=b.LINER-packets(.19,.62)+jitter(.045)
    p=np.column_stack((-np.where(north,off,rim), np.where(north,rim,off),
                       b.DECK_Z+packets(-.16,-.046)+jitter(.021)))
    t=packets(.027,1.218)+jitter(.023)
    drag=rng.uniform(4.6,9.6,n)
    life=rng.uniform(.104,.324,n)
    speed=packets(1.4,6.6)+jitter(1.34)
    along=packets(-3.3,3.8)+jitter(.86)
    up=packets(3.7,9.6)+jitter(1.26)
    v=np.column_stack((-np.where(north,along,speed),np.where(north,speed,along),up))
    far=np.column_stack((-np.where(north,.5,1.78)*np.ones(n),
                        np.where(north,2.9,1.2),-9.80665/drag))
    radius=.00197+.0065*rng.random(n)**1.5
    size=rng.uniform(1.25,2.86,n)
    name='FIRE_S1_Incandescent carbon'
    me=bpy.data.meshes.new(name)
    me.vertices.add(n)
    def buf(a):
        return np.ascontiguousarray(a,dtype=np.float32).ravel()
    me.vertices.foreach_set('co',buf(p))
    me.update()
    ob=bpy.data.objects.new(name,me)
    col.objects.link(ob)
    for key,attr in (('slip',v-far),('terminal',far),('birth',t),('drag',drag),
                     ('life',life),('size',radius),('elongation',size)):
        vector=attr.ndim==2
        data=me.attributes.new(key,'FLOAT_VECTOR' if vector else 'FLOAT','POINT').data
        data.foreach_set('vector' if vector else 'value',buf(attr))
    me.attributes.new('id','INT','POINT').data.foreach_set('value',np.arange(n,dtype=np.int32))

    # The pale minority has only just left the bright part of the flow.
    mat=bpy.data.materials.new('FIRE_EMIT_S1_suspended carbon')
    mat.use_nodes=True
    mat.cycles.emission_sampling='NONE'
    nt=mat.node_tree
    rnd=nt.nodes.new('ShaderNodeObjectInfo').outputs['Random']
    heat=nt.nodes.new('ShaderNodeValToRGB')
    stops=heat.color_ramp.elements
    stops[0].color=(.091,.033,.004,1.)
    stops[1].color=(18.,9.,1.96,1.)
    stops.new(.51).color=(.47,.137,.024,1.)
    stops.new(.864).color=(2.54,.65,.069,1.)
    nt.links.new(rnd,heat.inputs[0])
    rad=nt.nodes.new('ShaderNodeEmission')
    nt.links.new(heat.outputs[0],rad.inputs[0])
    nt.links.new(rad.outputs[0],nt.nodes['Material Output'].inputs[0])
    source=sim._ico(name+' grain',1.,col)
    source.data.materials.append(mat)

    gn,src,dst=sim._gn(name)
    new,link=gn.nodes.new,gn.links.new
    def a(key,vec=False): return sim._attr(gn,key,'FLOAT_VECTOR' if vec else 'FLOAT')
    def op(k,x,y): return sim._m(gn,k,x,y)
    def sub(x,y): return op('SUBTRACT',x,y)
    def mul(x,y): return op('MULTIPLY',x,y)
    def plus(x,y): return sim._vm(gn,'ADD',x,y)
    def scale(x,y): return sim._vm(gn,'SCALE',x,scale=y)
    def sat(x,y): return sim._m(gn,'MULTIPLY',x,y,clamp=True)
    frame=new('GeometryNodeInputSceneTime').outputs['Frame']
    age=sub(mul(sub(frame,b.frame_at(b.WATER_T)),1./b.RATE),a('birth'))
    T=op('MINIMUM',a('life'),op('MAXIMUM',0.,age))
    decay=sim._m(gn,'EXPONENT',mul(-1.,mul(T,a('drag'))))
    displacement=plus(scale(a('terminal',True),T),
                      scale(a('slip',True),op('DIVIDE',sub(1.,decay),a('drag'))))
    speed=plus(a('terminal',True),scale(a('slip',True),decay))
    gain=mul(sat(T,28.),sat(sub(a('life'),T),11.))
    pos=new('GeometryNodeSetPosition')
    link(src.outputs[0],pos.inputs[0])
    link(displacement,pos.inputs['Offset'])
    align=new('FunctionNodeAlignRotationToVector')
    align.axis='Z'
    link(speed,align.inputs['Vector'])
    r=mul(gain,a('size'))
    shape=sim._xyz(gn,r,r,mul(r,a('elongation')))
    io=sim._instance(gn,pos.outputs[0],source,dst,shape,align.outputs[0])
    link(op('GREATER_THAN',gain,.002),io.inputs['Selection'])
    ob.modifiers.new(name,'NODES').node_group=gn
    ob.visible_shadow=False
    ob.visible_diffuse=False
    ob.visible_volume_scatter=False



def _enamel():
    """Unequal service ages. Let the existing oil, scuffs, salt run marks
    and the hardware pass determine where the underlying colour shows."""
    finishes={
        'Beam guard 1':(.55,.775,.68),
        'Beam guard 2':(.83,.923,.974),
        'North shield':(.73,.854,.915),
        'Mast uprights':(1.58,.91,.745),
        'Sluice panel':(.46,.86,.72),
        'Bay access 1':(.45,.72,.625),
        'Salt sill 1':(.709,.85,.955),
        'Machine cover':(.455,.837,.681),
        'Cast Reinforcement':(1.94,.855,.691),
        'Cast Hinge seat':(1.55,.84,.673),
        'Axle ends':(1.12,1.18,1.28),
    }
    for name,rgb in finishes.items():
        m=bpy.data.materials.get('DECK_'+name)
        if m is None or not m.use_nodes:
            continue
        tree=m.node_tree
        for n in list(tree.nodes):
            if n.type!='BSDF_PRINCIPLED':
                continue
            pin=n.inputs['Base Color']
            if not pin.is_linked:
                continue
            mult=tree.nodes.new('ShaderNodeVectorMath')
            mult.operation='MULTIPLY'
            mult.label='Service paint'
            mult.inputs[1].default_value=rgb
            tree.links.new(pin.links[0].from_socket,mult.inputs[0])
            tree.links.new(mult.outputs[0],pin)


def _thin_ice():
    # Keep the big peel at the cut, in proportion to the accompanying
    # powder, while breaking down the later near-metre slabs more.
    import numpy as np
    from mathutils import Matrix
    c=bpy.data.collections.get('LIFE')
    if not c:
        return
    seen=set()
    for ob in c.objects:
        if ob.type!='MESH' or 'release_T' not in ob or ob.data in seen:
            continue
        me=ob.data
        seen.add(me)
        coord=np.empty(3*len(me.vertices),np.float32)
        me.vertices.foreach_get('co',coord)
        width=np.ptp(coord[::3])
        if width<.2:
            continue
        q=.74 if me.name.startswith('LIFE_Cast08') else .62 if width>.43 else .86
        me.transform(Matrix.Diagonal((q,.81,q*.93,1.)))
        me.update()
    for name in ('LIFE_Rime.Rime','LIFE_Hoar.Rime'):
        m=bpy.data.materials.get(name)
        if not m: continue
        for n in m.node_tree.nodes:
            if n.label=='Dark roots':
                n.inputs[1].default_value=.04
                n.inputs[2].default_value=.58
                n.inputs[3].default_value=.26
                n.inputs[4].default_value=.89
            elif n.label=='Blue ice':
                n.inputs[2].default_value=(.163,.316,.406,1.)
            elif n.label=='Air cavities':
                n.inputs[3].default_value=.395
            elif n.label=='Consolidation':
                n.inputs['Scale'].default_value=7.45


def _shear():
    """Use the actual ballistic water flights. Faster transverse flow
    behind the mast, a higher roll at the north casting, with the bursts
    landing in different pockets. Keep the time at the nozzle intact."""
    import numpy as np
    obj=bpy.data.objects.get('SPRAY_S1_Scatter')
    if obj is None:
        return
    me=obj.data
    n=len(me.vertices)
    pos=np.empty((n,3),np.float32)
    me.vertices.foreach_get('co',pos.ravel())
    def attr(key,vec=False):
        data=np.empty((n,3) if vec else n,np.float32)
        me.attributes[key].data.foreach_get('vector' if vec else 'value',data.ravel())
        return data
    slip,wind=attr('slip',True),attr('terminal',True)
    r,span,t=attr('radius'),attr('stretch'),attr('birth')
    x,y,z=pos.T
    live=(z>b.DECK_Z+.01)&(x<-1.85)&(y>2.)&(z<b.DECK_Z+1.29)
    west=live&(abs(x+b.LINER)<.55)
    north=live&(abs(y-b.LINER)<.55)
    rng=np.random.default_rng(6184)
    for group,side,lift in ((west,1,3.1),(north,0,1.6)):
        ts=t[group]
        knots=np.linspace(0.,1.,19)
        strength=np.interp(ts,knots,rng.uniform(.33,1.,len(knots)))
        count=len(ts)
        slip[group,side]+=strength*rng.normal(-1.62,2.8,count)
        slip[group,2]+=strength*rng.normal(lift,1.55,count)
        r[group]*=1.+.27*strength
        span[group]*=.81
    # Air at a crossing jet tears small droplets off a coherent stream.
    # Broaden the spray in the northwest quadrant as pressure comes up.
    free=live&(np.maximum(-x,y)>b.LINER+1.6)&(np.linalg.norm(slip+wind,axis=1)>7.)
    stretch=np.clip(t[free]*6.,0.,1.)
    count=len(stretch)
    slip[free,2]+=rng.normal(.45,1.23,count)*stretch
    slip[free,0]+=rng.normal(-.25,1.54,count)*stretch
    span[free]*=.82
    r[free]*=1.12
    for key,data in [('slip',slip),('stretch',span),('radius',r)]:
        me.attributes[key].data.foreach_set('vector' if data.ndim>1 else 'value',data.ravel())
    me.update()


def apply():
    sc = bpy.context.scene
    _socket(sc.camera)
    _meter(sc)
    _handles()
    _ice_handles()
    _spray_handles()
    _column_handles()
    samples = sc.cycles.samples
    filmlook.quality(sc, 'close')
    sc.cycles.samples = samples

    _enamel()
    _thin_ice()
    _shear()
    _carbon()
    _hot_flow(sc)
    _shoulder(sc)
    filmlook.motion_blur(sc, .25)
    sc.frame_set(sc.frame_current)
