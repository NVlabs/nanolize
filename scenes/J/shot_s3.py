"""Weight. The sliver under the gold dish closes before the far foot lands."""
from math import atan, atan2, cos, sin
import bpy
import filmlook
from mathutils import Vector
import base

MOUNT = (-.264, 10.42, .611)
LENS = 69.8
# Position of the first contact datum in the 36 x 20.25 mm gate.
COMPOSE_X = .384
OPEN, DOWN = .791, .726
STOP = 11.
TRIM = .14
RETURN = 1.24
BANK = (-3.37, .08, .281)
NORMAL = (-.25, -.34, 1.)


def _ease(frame, begin, end):
    u = min(1., max(0., (frame - begin)/(end - begin)))
    return u*u*(3.-2.*u)


def _take(scene):
    cam = scene.camera
    optic = cam.data
    for block in (cam, optic):
        block.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    cam.location = MOUNT
    optic.type = 'PERSP'
    optic.lens = LENS
    optic.sensor_width = 36.
    optic.sensor_fit = 'HORIZONTAL'
    optic.shift_x = optic.shift_y = 0.
    optic.clip_end = 1.e9
    optic.clip_start = .018
    optic.dof.focus_object = None
    optic.dof.aperture_blades = 9

    # One geared head planted in the silt. Pan stays fixed, allowing
    # the lateral travel to register. Tilt comes to rest as weight comes on.
    eye = Vector(MOUNT)
    dx, dy, dz = eye - Vector(base.RIGHT_LOAD)
    az = atan2(dx, dy) - atan((COMPOSE_X-.5)*36./LENS)
    base_el = atan2(-dz, dx*sin(az) + dy*cos(az))
    for f in range(-8, 72):
        v = OPEN + (DOWN - OPEN)*_ease(f, -10., 46.) - .003*_ease(f, 38., 73.)
        el = base_el + atan((v-.5)*20.25/LENS)
        forward = Vector((-sin(az)*cos(el), -cos(az)*cos(el), sin(el)))
        cam.rotation_quaternion = forward.to_track_quat('-Z', 'Y')
        cam.keyframe_insert('rotation_quaternion', frame=f)

        # As the vehicle moves south, follow the joint in optical depth.
        # Favour the nearer probe first, then the two rims.
        joint = base.world('S3', f, (-base.LM_PAD_R, 0, .10))
        bias = -.246 + .68*_ease(f, 3., 48.)
        optic.dof.focus_distance = (joint - eye).dot(forward) + bias
        optic.dof.keyframe_insert('focus_distance', frame=f)
    for block in (cam, optic):
        base._linear(block)
    # Use the insert iris range for the two overlapping contact planes.
    filmlook.dof(cam, 'close', fstop=STOP)


def _reflection(scene):
    # Grazing return off the rising ground northeast of the ladder pad.
    name = 'S3_Reflected sunlight'
    if not RETURN or scene.objects.get(name):
        return
    data = bpy.data.lights.new(name, 'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = 1.52, .86
    data.energy = RETURN
    data.color = (1., .923, .829)
    data.cycles.max_bounces = 1
    bank = bpy.data.objects.new(name, data)
    scene.collection.objects.link(bank)
    bank.location = BANK
    bank.rotation_euler = Vector(NORMAL).to_track_quat('-Z', 'Y').to_euler()


def _fans(scene):
    """Resolve both streams in depth at this low angle to the surface.
    Keep the shared sheet for reflections and its origin and clock for the
    flying clumps. LIFE's trajectory node group integrates g at subframes.
    """
    import numpy as np
    dust=scene.objects[base.DUST]
    grains=scene.objects['LIFE_North']
    dust.visible_camera=False
    dust.visible_diffuse=False
    rng=np.random.default_rng(20190720)
    u=rng.uniform
    track=sorted((fc for fc in dust.animation_data.action.fcurves if fc.data_path=='location'),
                 key=lambda fc:fc.array_index)
    # Sample the moving source about three frames before a group crosses
    # the leg. All dependent animation is in J except these shifted curves.
    samples=np.arange(-20,80,dtype=float)
    paths=[[fc.evaluate(float(k)) for k in samples] for fc in track]
    # The dense cores pass in small trains, accompanied by broader, weaker
    # veils of finer material. Release directions migrate along the skirt.
    f=np.repeat(np.arange(-11,73),54)
    n=len(f)
    group=rng.choice(5,n,p=(.23,.25,.19,.20,.13))
    center=np.choose(group,[59.,69.,84.,91.,78.])
    center+=3.4*np.sin(.138*f+group*2.)+1.67*np.cos(.29*f+group)
    center+=rng.normal(0.,np.choose(group,[7.,4.,3.5,6.,16.]))
    pulse=.65+.28*np.sin(.231*f+2.8*group)+.17*np.cos(.41*f+group)
    pulse*=1.-.5*np.exp(-((f-39.)/4.)**2)
    az=np.radians(center)
    fast=rng.random(n)<.35
    elevation=np.where(fast,2.6,.84)+rng.normal(0.,.35,n)
    r0=u(4.72,5.64,n)
    # Nested groups disperse over centimetres, led by the smaller grains.
    count=5
    f,az,fast,elevation,r0,pulse=(np.repeat(a,count) for a in (f,az,fast,elevation,r0,pulse))
    n=len(f)
    sub=np.arange(n)%count
    az+=rng.normal(0.,.009,n)
    r0+=u(-.18,.18,n)
    speed=np.where(fast,58.,40.)*u(.85,1.15,n)
    slope=np.tan(np.radians(elevation+u(-.14,.14,n)))
    release=f-r0*base.FPS/speed
    origin=np.stack([np.interp(release,samples,path) for path in paths],axis=1)
    from mathutils import Euler
    pole=Euler(base.REST_ROT).to_matrix() @ Vector((0.,0.,1.))
    x,y=-np.cos(az),np.sin(az)
    grade=-(pole.x*x+pole.y*y)/pole.z*np.exp(-(r0/7.)**2)
    skim=np.where(fast,0.,.092)
    z=r0*(grade+slope)-.5*base.GRAVITY_MOON*(r0/speed)**2-skim*(r0-1.)/5.
    vz=grade*(1.-2.*(r0/7.)**2)+slope-base.GRAVITY_MOON*r0/speed**2-skim/5.
    position=origin+np.stack((r0*x,r0*y,z),axis=1)
    phi=az+u(-.32,.32,n)/r0
    travel=np.stack((-np.cos(phi),np.sin(phi),vz),axis=1)
    velocity=travel*(speed/base.FPS)[:,None]
    # The broad particles are density samples, feathered to zero all around.
    # Their depth and inclination vary independently within each train.
    roll=u(-.075,.255,n)
    side=np.stack((-np.sin(phi)*np.cos(roll),-np.cos(phi)*np.cos(roll),np.sin(roll)),axis=1)
    width=np.choose(sub,[.119,.052,.026,.012,.005])*u(.52,1.45,n)
    span=np.choose(sub,[1.49,1.12,.88,.64,.43])*u(.63,1.45,n)
    strength=np.choose(sub,[.189,.184,.18,.219,.21])*pulse*u(.54,1.4,n)
    strength*=np.where(fast,.37,1.)
    strength*=np.where((sub==0) & (np.abs(phi-1.57)<.12),.74,1.)
    v=np.array([-.62,-.235,.061,.342,.55])
    w=np.array([.08,.89,1.,.65,.11])
    a=np.array([0.,.51,1.,.48,0.])
    across=np.array([-1.,-.46,0.,.46,1.])
    profile=np.array([0.,.255,1.,.255,0.])
    skew=u(-.13,.13,(n,5))
    contour=w[None,:]*u(.79,1.18,(n,5))
    h=width[:,None,None]*(contour[:,:,None]*across+skew[:,:,None])
    along=span[:,None]*v
    verts=(position[:,None,None,:]+along[:,:,None,None]*travel[:,None,None,:]
           +h[:,:,:,None]*side[:,None,None,:])
    # A face normal toward the light over the sampled packet.
    indices=np.arange(n*25).reshape(n,5,5)[:,:4,:4].ravel()
    faces=(indices[:,None]+[0,5,6,1]).astype('i')
    weight=strength[:,None,None]*a[None,:,None]*profile
    # Broken shoulders around the peak. Hold the shape to each parcel.
    weight*=u(.72,1.28,weight.shape)
    mesh=bpy.data.meshes.new('S3_Saltation')
    mesh.vertices.add(n*25)
    mesh.vertices.foreach_set('co',verts.astype('f').ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set('vertex_index',faces.ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set('loop_start',np.arange(0,faces.size,4,dtype='i'))
    mesh.update()
    for key,kind,prop,arr in (
          ('LIFE_Skim','FLOAT','value',np.repeat(~fast,25)),
          ('LIFE_Crossing','FLOAT','value',np.repeat(f+base.START['S3']-1,25)),
          ('LIFE_Velocity','FLOAT_VECTOR','vector',np.repeat(velocity,25,axis=0)),
          ('LIFE_Weight','FLOAT','value',weight)):
        mesh.attributes.new(key,kind,'POINT').data.foreach_set(prop,arr.astype('f').ravel())
    veil=grains.active_material.copy()
    veil.name='S3_Sun on fines'
    shader=next(n for n in veil.node_tree.nodes if n.type=='BSDF_DIFFUSE')
    shader.inputs[0].default_value=(.351,.342,.333,1.)
    shader.inputs[1].default_value=.60
    mesh.materials.append(veil)
    obj=bpy.data.objects.new('S3_Close fines',mesh)
    scene.collection.objects.link(obj)
    obj.parent=grains.parent
    obj.modifiers.new('S3_Ballistic motion','NODES').node_group=grains.modifiers[0].node_group
    obj.visible_shadow=False
    obj.visible_diffuse=False
    obj.visible_glossy=False


def _press(scene):
    """The shoe breaks the crust. Keep the unbroken bed through first load."""
    import numpy as np
    rim=scene.objects['SITE_Core.Right soil']
    original,loaded=rim.data.shape_keys.key_blocks[:2]
    xyz=np.empty((len(loaded.data),3),'f')
    loaded.data.foreach_get('co',xyz.ravel())
    # Extend the existing torn bank around the visible shoulder. The keys
    # that carry it fore and aft are already on the actual pad trajectory.
    x,y,z=xyz.T
    cx,cy,_=base.PAD_CENTRES['Right']
    theta=np.arctan2(y-cy,x-cx)
    r=np.hypot(x-cx,y-cy)
    rng=np.random.default_rng(317)
    ridges=(.74+.19*np.sin(theta*15.+11*r)+.15*np.cos(31*theta-2.)+
            .13*np.sin(52.*theta+29*r)+rng.uniform(-.13,.13,len(z)))
    leading=np.maximum(0.,np.cos(theta+.69))
    flank=np.maximum(0.,np.cos(theta-1.03))**3
    weight=np.minimum(1.,.95*leading+flank)
    crest=.457+.006*np.cos(12*theta)+.004*np.sin(27*theta)
    rise=(.0145+.003*np.cos(4*theta))*weight*ridges*np.exp(-((r-crest)/.049)**2)
    rise*=np.array([0.,0.,.12,.51,.9,1.,1.,.92,.18,0.])[np.arange(len(z))%10]
    z+=rise
    loaded.data.foreach_set('co',xyz.ravel())
    # Give the outer edge a brief, asymmetric overrun as the crust
    # crumbles. Its timing follows the skid, after both feet have arrived.
    original.data.foreach_get('co',xyz.ravel())
    runout=rim.shape_key_add(name='S3_Sheared edge',from_mix=False)
    xyz[:,0]+=rise*.87*np.cos(theta)
    xyz[:,1]+=rise*.87*np.sin(theta)
    xyz[:,2]+=rise*.26
    runout.data.foreach_set('co',xyz.ravel())
    for f,v in ((39,0.),(42,.21),(47,1.),(51,.83),(56,.53),(64,.47),(70,.47)):
        runout.value=v
        runout.keyframe_insert('value',frame=f)
    print('S3 bank additional rise mm',round(float(rise.max())*1000,2))

    # Lift the existing broken chips with the taller portions of the lip.
    # Follow the pad travel in material space, retaining each chip's roll.
    from mathutils.kdtree import KDTree
    tree=KDTree(len(rise))
    for i,(ang,rad) in enumerate(zip(theta,r)):
        tree.insert((cx+rad*cos(ang),cy+rad*sin(ang),0.),i)
    tree.balance()
    import bmesh
    for label in ('Crushed crust','Sliding aggregates','Right shear fragments'):
        piece=scene.objects['PRESS_'+label]
        basis=piece.data.shape_keys.key_blocks[0]
        pos=np.empty((len(basis.data),3),'f')
        basis.data.foreach_get('co',pos.ravel())
        posed=pos.copy()
        # The builder stored incremental translations between poses.
        for key in list(piece.data.shape_keys.key_blocks)[1:]:
            delta=np.empty_like(pos)
            key.data.foreach_get('co',delta.ravel())
            posed+=delta-pos
        # Carry each small island as one rigid piece. The nearest three
        # surface samples give a conservative estimate of the new height.
        bm=bmesh.new()
        bm.from_mesh(piece.data)
        for seed in bm.verts:
            if seed.tag: continue
            todo=[seed]
            group=[]
            seed.tag=True
            while todo:
                vert=todo.pop()
                group.append(vert.index)
                for edge in vert.link_edges:
                    adj=edge.other_vert(vert)
                    if not adj.tag:
                        todo.append(adj)
                        adj.tag=True
            centre=posed[group].mean(0)
            centre[2]=0.
            push=np.mean([rise[i] for _,i,_ in tree.find_n(centre,3)])
            pos[group,2]+=push*.91
        bm.free()
        lifted=piece.shape_key_add(name='S3_Carried chips',from_mix=False)
        lifted.data.foreach_set('co',pos.ravel())
        for f,v in ((39,0.),(43,.42),(48,.93),(53,1.),(62,.985),(69,.98)):
            lifted.value=v
            lifted.keyframe_insert('value',frame=f)

    # At the outside of the pad the hollow boom yields along a second
    # crease. Only bend the span between the sole and the hood. Keep
    # both the hinge and the switch shoe on their surveyed paths.
    cage=scene.objects['FOOT_Crush guide']
    keys=cage.data.shape_keys.key_blocks
    for pose in list(keys)[1:]:
        j=int(pose.name.rsplit(' ',1)[-1])
        early=_ease(j,277,300)*(1.-_ease(j,310,318))
        late=_ease(j,317,328)
        for pt,p in zip(pose.data,keys[0].data):
            t=.78-p.co.z*cage.scale.z
            bend=max(0.,min((t-.86)/.29,(1.495-t)/.345))
            end=max(0.,min(1.,(t-.84)/.23,(1.50-t)/.17))
            pt.co.y-=(.018*early*bend+.021*late*end)/cage.scale.y

    # A slot in the collapsing silt exposes a short length of the
    # ferrule. Push the fines into two lips along the same axis.
    bed=scene.objects['PRESS_Right bed']
    head=base.probe_tip('Right',353)
    axis=(Vector(base.PAD_CENTRES['Right'])-head).xy.normalized()
    xyz=np.empty((len(bed.data.vertices),3),'f')
    bed.data.shape_keys.key_blocks[0].data.foreach_get('co',xyz.ravel())
    dx=xyz[:,0]-head.x
    dy=xyz[:,1]-head.y
    d=dx*axis.x+dy*axis.y
    side=dy*axis.x-dx*axis.y
    lip=np.exp(-((abs(side)-.045)/.017)**2)
    core=np.exp(-(side/.028)**2)
    taper=np.maximum(0.,np.minimum(1.,np.minimum((d-.042)/.1,(.60-d)/.2)))
    grain=.9+.13*np.cos(d*86)+.11*np.sin(side*138.+d*44.)
    xyz[:,2]+=(.005*lip-.012*core)*taper*grain
    groove=bed.shape_key_add(name='S3_Open collar',from_mix=False)
    groove.data.foreach_set('co',xyz.ravel())
    for f,v in ((50,0.),(53,.41),(56,.97),(60,1.),(69,.96)):
        groove.value=v
        groove.keyframe_insert('value',frame=f)


def _materials(scene):
    """Break the colour of the gold at the turnover and fresh contact."""
    import numpy as np
    for label,amount in (('FOOT_Turned skirt',.83),('FOOT_Axial tension',.87),
                         ('FOOT_Bright MLI',.91),('GEAR_Front.Skid rub',.88)):
        tree=bpy.data.materials[label].node_tree
        p=tree.nodes['Principled BSDF']
        socket=p.inputs['Base Color']
        hue=tree.nodes.new('ShaderNodeHueSaturation')
        hue.name='S3_Film density'
        hue.inputs['Saturation'].default_value=amount
        hue.inputs['Value'].default_value=.975
        hue.location=p.location+Vector((-212,360))
        tree.links.new(socket.links[0].from_socket,hue.inputs['Color'])
        tree.links.new(hue.outputs[0],socket)
    mesh=scene.objects['FOOT_Dish .940'].data
    attr=mesh.attributes['FOOT_Spray']
    spray=np.empty(len(attr.data),'f')
    attr.data.foreach_get('value',spray)
    attr.data.foreach_set('value',np.minimum(1.18,np.maximum(0.,spray)**.82*1.45))
    # Keep the skirt smooth as in LOOK 19. Bring the spun bands in
    # the coating and the heat-affected return out of the shade.
    tree=bpy.data.materials['DESCENT_Aluminide on niobium'].node_tree
    rough=tree.nodes['Map Range']
    rough.inputs[3].default_value=.221
    rough.inputs[4].default_value=.597
    lay=tree.nodes['Map Range.001']
    lay.inputs[3].default_value=.592
    lay.inputs[4].default_value=1.215
    tree.nodes['Bump'].inputs['Distance'].default_value=.00022
    obj=scene.objects['DESCENT_Skirt']
    tint=obj.data.attributes['DESCENT_Temper']
    for pt in tint.data:
        pt.value=min(1.8,pt.value*1.35+.053)


def apply():
    scene = bpy.context.scene
    _take(scene)
    _reflection(scene)
    _fans(scene)
    _press(scene)
    _materials(scene)
    scene.view_settings.exposure = 2.2 + TRIM
    filmlook.motion_blur(scene, shutter=.25)
    samples = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=.036)
    scene.cycles.samples = samples
    # Ground return, then the second bounce into the shadow of the rim.
    # No glazing on this sightline. Keep the full transparent path budget.
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.frame_set(scene.frame_current, subframe=scene.frame_subframe)
