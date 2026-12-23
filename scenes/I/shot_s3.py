"""West through the CDR window. Frames 1–106 are I265–370, with handles.

The cabin is the reference frame. BASE_SITE owns the descent, including
the sighted rock. Keep the sight at the actual depths of both panes.
"""
import math

import bpy
import numpy as np
from mathutils import Quaternion, Vector

import base
import filmlook


CUE = base.WEST_FRAME - base.OFFSETS['S3']  # 18, film frame 3724
LENS_MM = 60.
EYE = Vector(base.LM_EYE)
RAY = Vector(base.WEST_AIM) - EYE
AZ = math.atan2(RAY.x, -RAY.y)
DIP = math.atan2(-RAY.z, math.hypot(RAY.x, RAY.y))
OUTER, INNER = (base.sight(35, 0, depth) for depth in base.LM_LPD_PANES)


def pose(frame):
    """Rise to align the two marks. Follow the crown with a few mm of lean."""
    f = frame - CUE
    if f < 0:
        s = min(1., -f / 25.8)
        w = s * s * (3 - 2*s)
        eye = EYE + Vector((-.129, .076, -.112)) * w

        # Solve the viewing direction from the bearing of the inner mark
        # and its desired screen position. The marks separate by parallax
        # alone. Turning along with the sight keeps the cuts legible as
        # the horizon sweeps up. At w=0 the axis is exactly WEST_AIM.
        sight = (INNER - eye).normalized()
        u, v, d = RAY.to_track_quat('-Z', 'Y').inverted() @ (INNER - EYE)
        h = -u/d - .249*w
        k = -v/d + .016*w
        dip = math.atan(k) - math.asin(sight.z * math.sqrt(1 + h*h/(1 + k*k)))
        az = math.atan2(sight.x, -sight.y) + math.atan2(h, math.cos(dip) + k*math.sin(dip))
        roll = 0.
    else:
        eye = EYE
        t = f / (base.LENGTHS['S3'] - CUE)
        track = t*t * (1.72 - .72*t)
        # Pick up the loose crown just before the call at 71. During
        # this dip the far lip rises and the nearer edge still descends.
        follow = .5 * (math.tanh((frame-63.) / 10.6) - math.tanh((CUE-63.) / 10.6))
        lean = .5 * (math.tanh((frame-43.) / 11.) - math.tanh((CUE-43.) / 11.))
        eye = eye + Vector((.002,-.003,.0015))*lean
        az = AZ + math.radians(3.21*track + .57*follow - .22*lean)
        dip = DIP + math.radians(1.37*track + 1.83*follow + 1.03*lean)
        roll = math.radians(.82*track - .34*follow + .24*lean)

    ray = Vector((math.sin(az)*math.cos(dip), -math.cos(az)*math.cos(dip), -math.sin(dip)))
    q = ray.to_track_quat('-Z', 'Y') @ Quaternion((0., 0., 1.), roll)
    return eye, q


def optical(frame, eye, orient):
    if frame < CUE:
        # Measured along the lens axis. Keep both planes in the opening
        # focus, then let the land soften as the scales draw together.
        focus = (INNER.lerp(OUTER, .445) - eye).dot(orient @ Vector((0, 0, -1)))
        s = max(0., min(1., (frame-1) / 9.))
        return focus, 13.0 * (2.85 / 13.0)**(s*s*(3-2*s))
    # The deep sight view needs a much smaller pupil than a normal wide.
    # At 4K West blurs by ~0.2 px and the near inscriptions by ~14 px.
    return 24., 78.


def _clear_sight():
    """Use an optically clear centre. Retain the wiping arc, the glancing
    reflection, and the UV coating along the perimeter of each plate.
    There is no angular deviation through the parallel faces. Keep the
    original sheets for all secondary rays and shade only the margin
    for direct viewing. This also lets the terrain read as itself.
    """
    for i in (1, 2):
        plate = bpy.data.objects.get('LEFT_W.Pane%d' % i)
        if not plate or plate.type != 'MESH':
            continue
        m = plate.data
        edge = [m.vertices[j].co.copy() for j in m.polygons[0].vertices]
        centre = sum(edge, Vector()) / len(edge)
        n = len(edge)
        # Rings follow the rolled corners of the pressure glass.
        verts = [p.lerp(centre, r) for r in (0., .145, .304) for p in edge]
        quads = [(j+k, (j+1)%n+k, (j+1)%n+k+n, j+k+n)
                 for k in (0, n) for j in range(n)]
        trim = bpy.data.meshes.new(plate.name+' margin')
        trim.from_pydata(verts, [], quads)
        weight = trim.attributes.new('S3_coating', 'FLOAT', 'POINT')
        weight.data.foreach_set('value', [1.]*(2*n) + [0.]*n)
        trim.update()
        glass = plate.active_material
        trim.materials.append(glass)
        rim = bpy.data.objects.new(trim.name, trim)
        plate.users_collection[0].objects.link(rim)
        rim.parent = plate.parent
        rim.matrix_basis = plate.matrix_basis
        rim.visible_diffuse = rim.visible_glossy = rim.visible_transmission = False
        rim.visible_shadow = rim.visible_volume_scatter = False
        plate.visible_camera = False
        tree = glass.node_tree
        out = next(x for x in tree.nodes if x.type=='OUTPUT_MATERIAL' and x.is_active_output)
        previous = out.inputs[0].links[0].from_socket
        def node(kind, x, y):
            v = tree.nodes.new('ShaderNode'+kind)
            v.location = out.location + Vector((x,y))
            return v
        fade = node('Attribute', 0, 380)
        fade.attribute_name = 'S3_coating'
        use = node('Math', 225, 380)
        use.operation = 'MAXIMUM'
        tree.links.new(fade.outputs['Fac'], use.inputs[0])
        # Surface weights for secondary rays are always one.
        path = node('LightPath', -260, 760)
        invert = node('Math', 0, 760)
        invert.operation = 'SUBTRACT'
        invert.inputs[0].default_value = 1.
        tree.links.new(path.outputs['Is Camera Ray'], invert.inputs[1])
        tree.links.new(invert.outputs[0], use.inputs[1])
        clear = node('BsdfTransparent', 225, 180)
        mix = node('MixShader', 445, 0)
        tree.links.new(use.outputs[0], mix.inputs[0])
        tree.links.new(clear.outputs[0], mix.inputs[1])
        tree.links.new(previous, mix.inputs[2])
        tree.links.new(mix.outputs[0], out.inputs[0])
        out.location.x += 675


def _wall_return():
    """Print up the diffuse return from the sunward wall. Keep direct
    exposure, solar angle and the black sky. No new light in the bowl.
    """
    if not bpy.data.objects.get('MARE_G.Tranquility'):
        return
    tree = bpy.data.objects['MARE_G.Tranquility'].active_material.node_tree
    def node(kind, x, y):
        v = tree.nodes.new('ShaderNode'+kind)
        v.location=(x,y)
        return v
    color = tree.nodes['Principled BSDF'].inputs['Base Color']
    coord = node('TexCoord', 600,1300)
    dist = node('VectorMath', 800,1300)
    dist.operation='DISTANCE'
    dist.inputs[1].default_value=(505,-105,-12)
    tree.links.new(coord.outputs['Object'],dist.inputs[0])
    falloff = node('MapRange',1000,1300)
    falloff.interpolation_type='SMOOTHSTEP'
    for j,v in enumerate((73.,112.,9.,0.),1):
        falloff.inputs[j].default_value=v
    tree.links.new(dist.outputs['Value'],falloff.inputs[0])
    rays = node('LightPath',1000,910)
    strength = node('Math',1210,1290)
    strength.operation='MULTIPLY_ADD'
    tree.links.new(rays.outputs['Is Diffuse Ray'], strength.inputs[0])
    tree.links.new(falloff.outputs[0],strength.inputs[1])
    strength.inputs[2].default_value=1.
    gain=node('VectorMath',1420,1140)
    gain.operation='SCALE'
    tree.links.new(color.links[0].from_socket,gain.inputs[0])
    tree.links.new(strength.outputs[0],gain.inputs['Scale'])
    tree.links.new(gain.outputs[0],color)


def _fresh_break():
    """Separate the fresh fracture and the darker offset half. No change to
    the shared rock's size, joint, or point intercepted by the sight ray.
    """
    rng = np.random.default_rng(3501)
    for ob in sorted(bpy.data.collections['WEST'].objects, key=lambda x:x.name):
        mesh = ob.data
        if ob.type != 'MESH' or 'WEST_Breccia' not in mesh.color_attributes:
            continue
        tint = mesh.color_attributes['WEST_Breccia']
        n = len(mesh.vertices)
        p, rgba = np.empty((n,3),'f'), np.empty((n,4),'f')
        mesh.vertices.foreach_get('co',p.ravel())
        tint.data.foreach_get('color',rgba.ravel())
        x,y,z = (p-np.asarray(base.AIM_HIT)).T
        if ob.name in ('WEST_Crown','WEST_Offset shoulder','WEST_Cleft'):
            # A pale crystalline exposure with a dusted toe. Retain
            # deep recesses in the fissure and warmth on the high side.
            top = np.clip((z + 2.24 + .22*y - .17*x)*.86,0.,1.)
            lift = {'WEST_Crown':1.7, 'WEST_Offset shoulder':.77, 'WEST_Cleft':.57}
            rgb = rgba[:,:3]
            rgb *= (1.+lift[ob.name]*top[:,None])*[1.045,1.,.934]
            np.minimum(rgb,.67,out=rgb)
        else:
            # Local variations in maturity at the scale of a boulder.
            island = _islands(mesh)
            u = rng.uniform(-.055,.055,island[-1]+1)[island]
            d = np.hypot(x,y)
            value = (1.-.32*np.clip((19.-d)/10.,0.,1.))
            rgba[:,:3] *= value[:,None] * np.column_stack([1.+u,1.-u*.09,1.-u])
            # Roll the worn edges of older ejecta. The split faces keep
            # the builder's sharp angle.
            if ob.name in ('WEST_Riven tops','WEST_Smaller facets'):
                mesh.set_sharp_from_angle(angle=.925)
        tint.data.foreach_set('color',rgba.ravel())
        mesh.update()


def _field_rocks():
    """Minute warm/cool change between adjacent basalt fragments."""
    mat = bpy.data.materials.get('MARE_G.Breccia')
    if mat is None:
        return
    t = mat.node_tree
    ink = t.nodes['Principled BSDF'].inputs['Base Color']
    geo = next(x for x in t.nodes if x.type=='NEW_GEOMETRY')
    mineral = t.nodes.new('ShaderNodeMixRGB')
    mineral.location = (75,1205)
    mineral.inputs[1].default_value = (.95,1.008,1.05,1.)
    mineral.inputs[2].default_value = (1.05,.992,.95,1.)
    t.links.new(geo.outputs['Random Per Island'],mineral.inputs[0])
    tint = t.nodes.new('ShaderNodeVectorMath')
    tint.location = (320,1205)
    tint.operation = 'MULTIPLY'
    t.links.new(ink.links[0].from_socket,tint.inputs[0])
    t.links.new(mineral.outputs[0],tint.inputs[1])
    t.links.new(tint.outputs[0],ink)


def _age_apron():
    """Interleave weathered patches with the sharp minor bowls. Ease
    old lips in the actual height field. Carry the same vertical shift
    onto the seated ejecta. Keep the whole rim and sighted apron fixed.
    """
    from region_mare import _scatter_noise, _fade
    ground = bpy.data.objects.get('MARE_G.Tranquility')
    if not ground:
        return
    mesh = ground.data
    def coords(m):
        xyz = np.empty((len(m.vertices),3),'f')
        m.vertices.foreach_get('co', xyz.ravel())
        return xyz
    xyz = coords(mesh)
    nx = np.flatnonzero(xyz[:,1]!=xyz[0,1])[0]
    grid = xyz.reshape(-1,nx,3)
    a,b = np.searchsorted(grid[0,:,0],(202.,901.))
    c,d = np.searchsorted(grid[:,0,1],(-529.,263.))
    area = np.s_[c:d,a:b]
    x,y,z = grid[area].transpose(2,0,1)
    # Four low-pass steps give older lips uneven, broader edges.
    worn = z.copy()
    for _ in range(4):
        for axis in (0,1):
            worn = .5*worn + .25*(np.roll(worn,1,axis)+np.roll(worn,-1,axis))
    dxy = np.hypot(x-base.WEST[0],y-base.WEST[1])
    coarse = _scatter_noise(x,y,51.,3724)
    fine = _scatter_noise(x,y,13.,3725)
    weight = _fade(116.,160.,dxy)*_fade(332.,282.,dxy)
    u = coarse*.92 + fine*.34
    blur = .91*_fade(.01,.44,u) + .07 - .38*_fade(-.18,-.64,u)
    shift = (worn-z)*blur*weight
    z += shift
    mesh.vertices.foreach_set('co',xyz.ravel())
    tint = mesh.attributes.get('MARE_G.Fresh fines')
    if tint:
        amount = np.empty(len(xyz),'f')
        tint.data.foreach_get('value',amount)
        amount.reshape(-1,nx)[area] += weight*(-.088*coarse+.083*fine-.065*blur)
        tint.data.foreach_set('value',amount)
    mesh.update()
    # Bilinear heights in metres, in the original site grid.
    def coord(q,v):
        i = np.searchsorted(q,v).clip(1,len(q)-1)
        return i-1, ((v-q[i-1])/(q[i]-q[i-1])).clip(0.,1.)
    for ob in bpy.context.scene.objects:
        if ob.name != 'MARE_G.Rays and fragments' and not ob.name.startswith('WEST_'):
            continue
        if ob.type!='MESH':
            continue
        pts = coords(ob.data)
        i,u = coord(x[0],pts[:,0])
        j,v = coord(y[:,0],pts[:,1])
        dz = ((1.-v)*(shift[j,i]*(1.-u)+shift[j,i+1]*u)+
              v*(shift[j+1,i]*(1.-u)+shift[j+1,i+1]*u))
        if np.any(dz):
            pts[:,2]+=dz
            ob.data.vertices.foreach_set('co',pts.ravel())
            ob.data.update()


def _bed_chips():
    """Truncate the points of weathered spall and bury part of the heel.
    Only the small, three-ring fracture meshes beyond the sighted apron.
    """
    ob=bpy.data.objects.get('MARE_G.Rays and fragments')
    if not ob or not bpy.data.collections.get('WEST'):
        return
    mesh=ob.data
    xyz = np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',xyz.ravel())
    ids = _islands(mesh)
    begin = np.r_[0, np.flatnonzero(ids[1:]!=ids[:-1])+1]
    sizes = np.diff(begin,append=len(ids))
    x,y,_ = xyz[begin].T
    # Keep the cloven and dressed stones intact, including their heels.
    mask = (x>305.) & (np.hypot(x-540.,y+105.)>101.)
    mask &= ((x>636.) | (y<-152.) | (y>80.) | ((x>580.) & (y<-74.)))
    import region_west as west
    chips = west._Batch()
    rng = np.random.default_rng(6535)
    for i in np.flatnonzero(mask & np.isin(sizes,(15,18,21,24))):
        piece = xyz[begin[i]:begin[i]+sizes[i]]
        extent = np.ptp(piece[:,:2],axis=0).max()
        if extent<.39:
            continue
        heel,belly,cap=np.split(piece,3)
        h = np.ptp(piece[:,2])
        # Vary shoulder, cant, burial and flank fullness independently.
        age = rng.uniform(.16,.96)
        cap[:,:2]+= (belly[:,:2]-cap[:,:2])*(.51*age)
        belly[:,:2]+= (belly[:,:2]-belly[:,:2].mean(0))*rng.uniform(.04,.29)
        cap[:,2] += (cap[:,2].mean()-cap[:,2])*(.79*age)
        piece[:,2] -= h * (.035+.145*age*age)
        if x[i]>595 and -302.<y[i]<42 and extent>.64:
            west._facet(chips, piece.astype(float), 87000+int(i), 5 if extent>1.15 else 4)
    if chips.parts:
        o = chips.finish('Older foreground chips')
        o.name = o.data.name = 'S3_Foreground chips'
        o.data.set_sharp_from_angle(angle=.94)
        print('S3 chip facets', len(chips.parts),len(o.data.polygons))
    mesh.vertices.foreach_set('co',xyz.ravel())
    mesh.update()


def _islands(mesh):
    # The site builders append one closed shell at a time. Count the
    # open edges at each vertex to keep all the vertices of a rock together.
    n = len(mesh.vertices)
    edges = np.empty((len(mesh.edges),2),'i')
    mesh.edges.foreach_get('vertices', edges.ravel())
    edges.sort(axis=1)
    cuts = np.cumsum(np.bincount(edges[:,0],minlength=n)
                     -np.bincount(edges[:,1],minlength=n)) == 0
    return np.cumsum(cuts)-cuts


def _liner(scene):
    """Narrow interior return from the strip of pressure liner over the CDR."""
    name = 'S3_Brow'
    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, bpy.data.lights.new(name, 'AREA'))
        scene.collection.objects.link(ob)
    ob.location = (.649, -1.449, 5.395)
    ob.rotation_euler = (base.sight(34, .72) - ob.location).to_track_quat('-Z', 'Y').to_euler()
    lamp = ob.data
    lamp.shape = 'ELLIPSE'
    lamp.size, lamp.size_y = .025, .122
    lamp.spread = math.radians(10.75)
    lamp.use_temperature = True
    lamp.temperature = 4360
    lamp.energy = .011
    lamp.cycles.max_bounces = 1


def _lens(scene):
    # Keep the shared rectilinear gate, grain and halation. The additional
    # edge falloff holds the lesser craters and the metal jamb below West.
    filmlook.lens(scene, grain=.022, grain_size=1.36, chroma=.18, halation=.13,
                  chromatic=0., distortion=0., vignette=.48)
    bloom = scene.node_tree.nodes['FILM_lens_halation']
    bloom.inputs['Threshold'].default_value = .375
    bloom.inputs['Smoothness'].default_value = .24
    bloom.inputs['Size'].default_value = .49
    bloom.inputs['Tint'].default_value = (1., .51, .245, 1.)
    scene.view_settings.exposure = base.SPLICE_EXPOSURE + .06
    cap = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.031)
    scene.cycles.samples = cap
    filmlook.motion_blur(scene, .25)


def apply():
    scene = bpy.context.scene
    cam = scene.camera
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    d.sensor_fit, d.sensor_width = 'HORIZONTAL', 36.
    d.lens = LENS_MM
    d.shift_x = d.shift_y = 0.
    d.dof.focus_object = None
    filmlook.dof(cam, 'wide', fstop=11.)
    d.dof.aperture_blades = 9

    def set_focus(frame, values):
        d.dof.focus_distance, d.dof.aperture_fstop = values
        d.dof.keyframe_insert('focus_distance', frame=frame)
        d.dof.keyframe_insert('aperture_fstop', frame=frame)

    for frame in range(-9, base.LENGTHS['S3'] + 11):
        eye, orient = pose(frame)
        cam.location = eye
        cam.rotation_quaternion = orient
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_quaternion', frame=frame)
        set_focus(frame, optical(frame, eye, orient))

    # Change between the two quarter-frame shutter intervals. The full
    # exposure at 17 still sees only the marks. All of 18 resolves West.
    for frame, ref in ((CUE-.75, CUE-1), (CUE-.25, CUE)):
        set_focus(frame, optical(ref, *pose(ref)))
    base.linear(cam)
    base.linear(d)
    _clear_sight()
    _wall_return()
    if bpy.data.collections.get('WEST'):
        _fresh_break()
    _field_rocks()
    _age_apron()
    _bed_chips()
    _liner(scene)
    _lens(scene)
    scene.frame_set(scene.frame_current)
