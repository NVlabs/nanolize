"""B334–403. Engine 1 through the east liner window, 180 fps."""
from math import radians
from mathutils import Vector, Quaternion
import random
import bpy
import base
import shared
import filmlook


def _mount(camera, x, y, z, az, tilt, mm, stop, focus):
    # az is measured from due west towards north. A fixed head, no roll.
    camera.animation_data_clear()
    camera.constraints.clear()
    camera.delta_rotation_euler = (0., 0., 0.)
    camera.delta_location = (0., 0., 0.)
    camera.rotation_mode = 'XYZ'
    camera.location = (x, y, z)
    camera.rotation_euler = (radians(90 + tilt), 0., radians(90 - az))
    lens = camera.data
    lens.animation_data_clear()
    lens.type = 'PERSP'
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36.
    lens.shift_x = lens.shift_y = 0.
    lens.lens = mm
    lens.dof.focus_object = None
    lens.dof.aperture_blades = 8
    lens.dof.focus_distance = focus
    print("S5_focus", filmlook.dof(camera, 'medium', fstop=stop))
    # The well is already at full thrust throughout the shutter handles.
    info = shared.pad_shiver(camera, base.N + 16, base.T(-7),
                             slow=base.SLOW, site='deck', seed=5064, first_frame=-7)
    print("S5_mount",info['say'])


def _balance(sc):
    # Expose for the edge of the flow, keeping a small contribution from
    # the east slot on the coolest high spots of the stainless jacket.
    import look
    for name, gain in (('BASE_LAMP_Lips', .056), ('BASE_LAMP_Ridge', .095),
                       ('LOOK_East slot', 10.15), ('LOOK_Throat', .24),
                       ('LOOK_SE liner', .36)):
        ob = bpy.data.objects.get(name)
        if ob and ob.type == 'LIGHT':
            look._scale(ob.data, 'energy', gain)
    slot=bpy.data.objects.get('LOOK_East slot')
    if slot:
        slot.data.color=(.35,.653,1.)
        slot.data.size_y=1.26
        slot.data.size=3.4
    # Diffuse sky return from the north-east opening, across the
    # wet upper liner. Reuse the return aimed over the fairing off frame.
    lamp=bpy.data.objects.get('LOOK_Throat')
    if lamp:
        lamp.location=(4.98,5.39,2.74)
        lamp.rotation_euler=(Vector((3.6,6.77,.23))-lamp.location).to_track_quat('-Z','Y').to_euler()
        lamp.data.color=(.30,.59,1.)
        lamp.data.size=3.
        lamp.data.size_y=1.5
        look._scale(lamp.data,'energy',.84)
    sc.view_settings.exposure = -.68
    # Keep scatter broad but weak so the ice holds black in the flare.
    if sc.use_nodes:
        for node in sc.node_tree.nodes:
            if node.type == 'GLARE' and node.name.startswith('LOOK_Print'):
                node.inputs['Strength'].default_value *= .779
                if 'Veil' in node.name:
                    node.inputs['Size'].default_value = .39


def _flakes(sc):
    # Small fragments stripped from insulation above the camera. Use the
    # same torn, double-sided frost and soot as the two large LIFE plates.
    pieces = [bpy.data.meshes.get('LIFE_Cleavage_%02d'%k)
              for k in (2,4,5,6,7,8,11,12,13,14)]
    pieces = [p for p in pieces if p is not None]
    if not pieces:
        return
    rng = random.Random(70506)
    def axis():
        return Vector(tuple(rng.gauss(0.,1.) for _ in range(3))).normalized()
    # f, centre as it passes the camera's elevation, mean velocity, spread.
    groups = [(7, (5.28,.44,-.95), (-2.4,3.,-23.), .21, 24),
              (31, (5.07,.22,-.95), (-3.7,3.3,-25.), .19, 17),
              (53, (5.56,1.47,-.95), (-2.,-.81,-24.), .20, 15),
              (76, (5.27,1.18,-.95), (-1.7,2.47,-24.), .17, 9),
              (1, (5.43,1.27,-.84), (-1.3,2.41,-21.), .22, 22),
              (36, (5.57,1.1,-.33), (-2.2,-.21,-23.5), .235, 25),
              (68, (5.41,.74,-.74), (-1.81,1.64,-24.2), .205, 23),
              (17, (4.85,.58,-1.18), (-2.7,1.92,-22.4), .32, 23),
              (39, (4.38,.43,-1.83), (-2.4,3.77,-26.7), .255, 32),
              (57, (4.96,.68,-1.38), (-1.9,-.53,-24.6), .34, 31),
              (69, (4.32,.11,-1.48), (-3.5,1.4,-28.3), .28, 20)]
    for g,(mid,p,v,spread,n) in enumerate(groups):
        for j in range(n):
            ob = bpy.data.objects.new('S5_Shards_%d.%02d'%(g,j), rng.choice(pieces))
            sc.collection.objects.link(ob)
            width = .008 + .058*rng.random()**2.42
            if g>=7:
                width *= .84 if j else 1.65
            if g == 0 and j == 0:
                width = .136
            ob.scale = (width, width, width * rng.uniform(.78,1.3))
            ob.rotation_mode = 'QUATERNION'
            f0 = mid + rng.gauss(0.,4.8)
            drop = Vector(p) + axis()*rng.uniform(.08,spread*1.8)
            vel = Vector(v) + axis()*rng.uniform(1.,5.)
            acc = Vector((-4., 1.8, -13.))
            spin = axis()
            speed = rng.uniform(13,47)
            start = Quaternion(axis(), rng.uniform(-3.,3.))
            for frame in range(-10,83,3):
                dt = (frame-f0) / base.RATE
                ob.location = drop + dt*vel + .5*dt**2*acc
                ob.rotation_quaternion = Quaternion(spin,speed*dt) @ start
                ob.keyframe_insert('location', frame=frame)
                ob.keyframe_insert('rotation_quaternion',frame=frame)
            for curve in ob.animation_data.action.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation='LINEAR'



def _handles():
    """Carry through the eight extra frames in case the editor holds the cut.

    The steady flow has two parts. Outside the simulation range keep its
    terminal density fields available, and continue advection of the burning
    film on the same 180 fps clock.
    """
    jets = sorted((o for o in bpy.data.objects if o.type == 'VOLUME'
                   and o.name.startswith('JETS_S5.VDB_')), key=lambda o:o.name)
    if jets:
        for ob, at in ((jets[0],-10), (jets[-1],81)):
            if not ob.animation_data or not ob.animation_data.action:
                continue
            for curve in ob.animation_data.action.fcurves:
                if curve.data_path not in ('hide_render','hide_viewport'):
                    continue
                pts = curve.keyframe_points
                if at < 0 and len(pts) and pts[0].co.x > at and pts[0].co.y > .5:
                    pts[0].co = (at, 0.)
                if at > 0 and len(pts) and pts[-1].co.x < at and pts[-1].co.y > .5:
                    pts[-1].co.x = at
                curve.update()
        for mat in jets[0].data.materials:
            if not mat or not mat.use_nodes:
                continue
            node = mat.node_tree.nodes.get('Feed time')
            if node:
                plug = node.outputs[0]
                for f in list(range(-9,0)) + list(range(71,81)):
                    plug.default_value = base.T(f)
                    plug.keyframe_insert('default_value', frame=f)
    # Remove the shutter-only size masks at the edit edges on falling ice.
    # The release and fracture keys inside the shot stay in place.
    for ob in bpy.data.objects:
        if not ob.name.startswith('LIFE_') or ob.type!='MESH':
            continue
        if 'release_T' not in ob or not ob.animation_data or not ob.animation_data.action:
            continue
        for fc in ob.animation_data.action.fcurves:
            if fc.data_path in ('location','rotation_quaternion'):
                fc.extrapolation = 'LINEAR'
            elif fc.data_path == 'scale':
                pts = fc.keyframe_points
                if len(pts) < 4:
                    continue
                if abs(pts[0].co.x-.02)<.005 and pts[1].co.y > 0:
                    pts[0].co.x = -9.
                    pts[0].co.y = pts[1].co.y
                if abs(pts[-1].co.x-70.98)<.005 and pts[-2].co.y > 0:
                    pts[-1].co.x = 80.
                    pts[-1].co.y = pts[-2].co.y
                fc.update()


def _exchange(nt):
    """Redistribute the simulated oxygen flux around the rolling shear layer.

    The solver stores the history of each 11 mm strip of the periphery.
    Reconstruct eddies between these strips in the moving frame. Invert
    vorticity on the periodic annulus for the two components of cross-flow.
    Backtrace the entrained gas in that field before sampling the flame.
    """
    import numpy as np
    source=next(n for n in nt.nodes if n.type=='TEX_IMAGE' and
                n.image.name.startswith('JETS_Edge exchange'))
    im=source.image
    w,h=im.size
    table=np.empty((h,w,4),np.float32)
    im.pixels.foreach_get(table.ravel())
    ny=h//5
    # Cylindrical surface unwrapped by distance around and by feed time.
    dx=base.F1_D*3.14159265/w
    dy=(base.T(base.N+2)-base.T0+.405)*17.6/(ny-1)
    kx=2*np.pi*np.fft.rfftfreq(w,d=dx)[None,:]
    ky=2*np.pi*np.fft.fftfreq(ny,d=dy)[:,None]
    k2=kx*kx+ky*ky
    def norm(a):
        return ((a-a.mean())/(a.std()+.00001)).astype('f')
    def inv(a):
        return np.fft.irfft2(a)
    yy,xx=np.indices((ny,w),dtype='f')
    for film in np.split(table,5):
        oxygen,roll,bend=(norm(c) for c in film.transpose(2,0,1)[:3])
        spectrum=np.fft.rfft2(roll)
        # Drop transport longer than one turnover time or finer than
        # two solver samples. Long scale variation stays with the VDB.
        stream=spectrum*np.exp(-.5*k2*.039**2)/(k2+22.)
        u=inv(1j*ky*stream)
        v=inv(-1j*kx*stream)
        factor=.027/(np.hypot(u,v).mean()+1.e-7)
        u=(u*factor/dx).astype('f')
        v=(v*factor/dy).astype('f')
        broad=norm(inv(spectrum*np.exp(-.5*k2*.141**2)))
        x,y=xx.copy(),yy.copy()
        def at(field):
            return (field[j,i]*(1.-fi)+field[j,i1]*fi)*(1.-fj)+(field[j1,i]*(1.-fi)+field[j1,i1]*fi)*fj
        for step in range(7):
            i=x.astype('i'); j=y.astype('i')
            i1=(i+1)%w; j1=(j+1)%ny
            fi=x-i; fj=y-j
            if step==6:break
            x=(x-at(u))%w
            y=(y-at(v))%ny
            np.minimum(x,w-.0001,out=x)
            np.minimum(y,ny-.0001,out=y)
        film[:,:,0]=.5+.152*norm(at(oxygen)+.54*broad+.29*at(roll))
        film[:,:,1]=.5+.172*norm(.54*at(roll)+.72*broad+.22*at(bend))
        film[:,:,2]=.5+.159*norm(.79*at(bend)+.48*broad)
    im.pixels.foreach_set(np.clip(table,0,1).ravel())
    im.update()
    im.pack()


def _ice():
    # Let the irregular half-clear fracture show through the soot.
    # Enlarge the face more than the depth of the frozen layer.
    for name in ('Undertow0','Undertow1','Lip tear0','Lip tear1'):
        ob=bpy.data.objects.get('LIFE_'+name)
        if not ob:continue
        k=1.67 if name.endswith('0') else 1.90
        ob.delta_scale=(k,1.48,k)
        if name.endswith('0'):
            ob.delta_rotation_quaternion=Quaternion((.51,.76,-.32),.31)
    # Height of the second fall puts its silhouette clear of the frame
    # edge as it rolls over the luminous transition.
    for ob in bpy.context.scene.objects:
        if ob.name.startswith(('LIFE_Undertow1','LIFE_Lip tear1','LIFE_Spindrift1.','LIFE_Well fracture1')):
            ob.delta_location=(-.38,-.27,.105)
    # Breaks really do have a rough transmission lobe. Let a little
    # more of the hot core refract through them.
    rim=bpy.data.materials.get('LIFE_Fresh break')
    if rim:
        bs=rim.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Transmission Weight'].default_value=.51
        for n in rim.node_tree.nodes:
            if n.type=='MIX_SHADER':
                n.inputs[0].default_value=.47
    # Preserve a chipped bright perimeter around the carbon-loaded face.
    for k in (0,1):
        me=bpy.data.meshes.get('LIFE_Cleavage_%02d'%k)
        if me:
            for p in me.polygons:
                if p.use_smooth:break
                if p.material_index in (4,5) and abs(p.normal.y)<.68:
                    p.material_index=1


def _flow(sc):
    """Integrate the turbine sheaths and the burning VDB in one pass.

    Keep both simulations of the annular transport. Use the slow, folding
    oxygen front to deflect the fast stream and erode its edges. Only the
    unmixed gas at the lip is constrained to follow a circular section.
    """
    from region_jets_film import Film, ROWS
    from math import tau
    jets = [o for o in sc.objects if o.type=='VOLUME' and o.name.startswith('JETS_S5.VDB_')]
    if not jets:
        return
    nt = jets[0].data.materials[0].node_tree
    # The same hot bounce is already integrated into LOOK's keyed area
    # returns. Don't march the 15 m wide VDB again on indirect or shadow rays.
    for ob in jets:
        ob.visible_diffuse = ob.visible_glossy = ob.visible_shadow = False
        ob.data.render.step_size = .355
    sc.cycles.volume_max_steps=14
    for ob in sc.objects:
        if ob.name.startswith('JETS_Hot.') and ob.type=='MESH':
            ob.visible_diffuse = ob.visible_shadow = False
            # Keep the shared F-1 columns for glossy paths. The camera
            # integrates the five cores directly with the surrounding gas.
            ob.visible_camera = False

    class Transport(Film):
        def __init__(self):
            self.nt = nt
            self.N, self.L = nt.nodes.new, nt.links.new

    _exchange(nt)
    f=Transport()
    m,add,sub,mad,mul,ramp=f.m,f.add,f.sub,f.mad,f.product,f.ramp
    d,fl=[next(n for n in nt.nodes if n.type=='ATTRIBUTE' and
               n.attribute_name==key).outputs['Fac'] for key in ('density','flame')]
    time=nt.nodes['Feed time'].outputs[0]
    sep=f.N('ShaderNodeSeparateXYZ')
    f.L(f.N('ShaderNodeNewGeometry').outputs['Position'],sep.inputs[0])
    x,y,z=sep.outputs
    # Exit-plane coordinates, fixed over the whole exposure including handles.
    pitch=base.F1_XY[0][0]
    off=m('GREATER_THAN',add(m('ABSOLUTE',x),m('ABSOLUTE',y)),pitch)
    a,b=[sub(q,mul(m('SIGN',q),off,pitch)) for q in (x,y)]
    radius=m('SQRT',mad(a,a,mul(b,b)))
    spread=ramp(z,.0,-2.52)
    f.spread,f.radius=spread,radius
    a,b,parcel_z=f.skin_sample(a,b,z)
    angle=mad(m('ARCTAN2',b,a),1/tau,.5)
    xs,ys=[m('LESS_THAN',q,0.) for q in (x,y)]
    index=mad(sub(mad(mad(xs,-2.,3.),ys,xs),4.),off,4.)
    def stream(track,arc,speed):
        sample=next(n for n in nt.nodes if n.type=='TEX_IMAGE' and n.image.name.startswith(track))
        lag=mad(parcel_z,1./speed,time)
        t=ramp(lag,base.T0-.37,base.T(base.N+2)+.035,.5/ROWS,1.-.5/ROWS,linear=True)
        uv=f.N('ShaderNodeCombineXYZ')
        f.L(arc,uv.inputs[0])
        f.L(mul(add(index,t),.2),uv.inputs[1])
        f.L(uv.outputs[0],sample.inputs[0])
        split=f.N('ShaderNodeSeparateXYZ')
        f.L(sample.outputs[0],split.inputs[0])
        return split.outputs

    air,roll,bend=stream('JETS_Edge exchange',angle,17.6)
    drift=mul(spread,sub(bend,.5))
    heat,width,shear=stream('JETS_Film mass flux',mad(drift,.039,angle),33.)
    # In the lower shear zone mix gas across the old boundary. Flame in
    # the 19.8 cm cells drives broad movement, with the transported mass
    # flux superimposed in the margin of each one.
    offset=mad(roll,.58,mad(width,.38,mad(fl,.38,-.59)))
    r=sub(radius,mad(spread,offset,1.782))
    veil=ramp(r,mad(spread,-.31,-.053),mad(spread,.25,.052),1.,0.)
    film=mul(veil,ramp(z,.024,-.014))
    heat=mad(sub(heat,.5),mad(spread,-.375,.46),.403)
    heat=mad(sub(air,.5),mad(spread,.395,.130),heat)
    heat=mad(sub(fl,.64),mul(spread,.73),heat)
    # More entrained oxygen brings the luminous front up the column.
    depth=mad(air,-.59,mad(width,.41,mad(fl,-.88,add(parcel_z,.57))))
    burn=ramp(depth,-1.75,-3.93)
    brown=f.mix(heat,(.54,.131,.098,1.),(1.,.338,.163,1.))
    gold=f.mix(fl,(1.,.266,.024,1.),(1.,.66,.167,1.))
    # Optical thickness falls with dilution, before full consumption.
    sigma=mul(d,film,mad(burn,-62.,63.))
    temp=mad(m('POWER',m('MAXIMUM',heat,.0),3.),.74,.021)
    temp=mul(temp,mad(shear,.55,.70))
    thermal=mul(temp,sigma)
    reaction=mul(d,fl,mad(sub(1.,film),ramp(z,-2.46,-3.96),film),burn,burn,44.)
    ab=next(n for n in nt.nodes if n.type=='VOLUME_ABSORPTION')
    em=next(n for n in nt.nodes if n.type=='EMISSION')
    f.wire(sigma,ab.inputs['Density'])
    # Same axial onset and radial falloff as the shared supersonic cores,
    # evaluated directly in the flow to avoid a second integration and
    # the sampling discontinuities at overlapping shell intersections.
    downstream=add(z,base.DARK-.31)
    front=ramp(mad(mul(radius,radius),.268,downstream),0.,-1.30)
    prof=mad(radius,mul(radius,-.264),1.)
    core=mul(front,m('POWER',m('MAXIMUM',prof,0.),1.5),13.2)
    reaction=add(core,reaction)
    gold=f.mix(front,gold,(1.,.787,.372,1.))
    f.wire(add(thermal,reaction),em.inputs['Strength'])
    f.wire(f.mix(burn,brown,gold),em.inputs['Color'])
    f.arrange()
    for ob in sc.objects:
        if ob.name.startswith("JETS_Hot.Lip") and ob.type=='MESH':
            nt=ob.data.materials[0].node_tree
            for n in nt.nodes:
                if n.type=='MATH' and n.operation=='MULTIPLY' and abs(n.inputs[1].default_value-78./3.67)<.01:
                    n.inputs[1].default_value *= .59

def _scatter(sc):
    lamp=bpy.data.lights.new('S5_Inner rim','AREA')
    lamp.shape='DISK'
    lamp.size=1.3
    lamp.energy=625.
    lamp.color=(1.,.62,.27)
    lamp.use_custom_distance=True
    lamp.cutoff_distance=5.
    lamp.cycles.max_bounces=1
    ob=bpy.data.objects.new(lamp.name,lamp)
    sc.collection.objects.link(ob)
    ob.location=(4.06,1.23,-3.)
    ob.rotation_euler=(Vector((5.1,.45,-.25))-ob.location).to_track_quat('-Z','Y').to_euler()


def apply():
    sc = bpy.context.scene
    _mount(sc.camera, 6.61, -.245, -1.06, 36.8, -3.3, 14.15, 2.8, 2.41)
    _balance(sc)
    _handles()
    _flakes(sc)
    _flow(sc)
    _ice()
    _scatter(sc)
    samples = sc.cycles.samples
    filmlook.quality(sc, 'medium')
    sc.cycles.samples = samples
    sc.cycles.volume_bounces = max(sc.cycles.volume_bounces, 8)
    sc.cycles.diffuse_bounces=1
    sc.cycles.glossy_bounces=1
    sc.cycles.transmission_bounces=3
    filmlook.motion_blur(sc, shutter=.25)
