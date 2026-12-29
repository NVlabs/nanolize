"""H1–98. Two horizons, one of them in the lacquer."""
from math import sin, cos, tan, radians, pi
from mathutils import Vector
import bpy
import base
import filmlook


def _ease(t):
    t = max(0., min(1., t))
    return t*t*t*(10. + t*(-15. + 6.*t))


def _lift(t):
    # Integrate a raised cosine up to speed and a longer one down to rest.
    start, cruise, brake = 13., 19., 17.
    t = max(0.,t)
    if t < start:
        d = .5*(t - start/pi*sin(pi*t/start))
    elif t < start+cruise:
        d = t - .5*start
    else:
        u = min(1.,(t-start-cruise)/brake)
        d = .5*start + cruise + .5*brake*(u+sin(pi*u)/pi)
    return d/(.5*(start+brake)+cruise)


def _move(camera):
    data = camera.data
    for owner in camera, data:
        owner.animation_data_clear()
    camera.rotation_mode = 'QUATERNION'
    camera.constraints.clear()
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.shift_x = data.shift_y = 0.
    data.lens = base.LENS['S1']
    data.dof.focus_object = None
    data.dof.focus_distance = base.FOCUS['S1']
    # Common wing stop for the deep composition. The longer end of the
    # zoom needs a smaller iris to hold the lip of the bank as well.
    filmlook.dof(camera, 'wide', fstop=base.FSTOP['S1'])

    last = base.FRAMES['S1']
    for frame in range(0, last+2):
        # One rise. The sight follows the thread before coming to rest
        # on the crest. Hold back the pull to the distant layers.
        t = frame-1
        u = t/(last-1)
        rise = .89*_lift(t) + .11*_ease(u)
        drag = .44*_ease(u) + .56*_lift(t)
        look = .87*rise + .13*drag
        pull = _ease((t-7.)/78.)
        # Rock of a loaded mount, roughly a pixel. Leave the aircraft
        # and the roll alone. The 3 Hz vertical component is much smaller.
        yaw = .009*sin(.099*t) + .0028*sin(.283*t) if t > 0 else 0.
        tilt = .007*sin(.157*t) + .0011*sin(6*pi*t/base.FPS) if t > 0 else 0.
        camera.location = base.world(Vector(base.MOUNT) + Vector((0.,.024,.155))*rise)
        aft = radians(base.MOUNT_AFT + 3.48*look + yaw)
        down = radians(base.MOUNT_DOWN - 1.90*rise + tilt)
        axis = base.world((sin(aft),cos(aft),-tan(down)))
        camera.rotation_quaternion = axis.to_track_quat('-Z','Y')
        data.lens = base.LENS['S1'] + 12.*drag
        data.dof.focus_distance = base.FOCUS['S1'] + 1.36*pull
        data.dof.aperture_fstop = base.FSTOP['S1'] + 11.*(.6*rise+.4*drag)
        camera.keyframe_insert('location',frame=frame)
        camera.keyframe_insert('rotation_quaternion',frame=frame)
        data.keyframe_insert('lens',frame=frame)
        data.dof.keyframe_insert('focus_distance',frame=frame)
        data.dof.keyframe_insert('aperture_fstop',frame=frame)

    for owner in camera, data:
        ad = owner.animation_data
        for curve in base._curves(ad.action,ad.action_slot):
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
            curve.update()


def _keys(rna, path, pairs):
    for f, val in pairs:
        setattr(rna,path,val)
        rna.keyframe_insert(data_path=path, frame=f)
    ad = rna.id_data.animation_data
    for curve in base._curves(ad.action,ad.action_slot):
        if curve.data_path == rna.path_from_id(path):
            for k in curve.keyframe_points:
                k.interpolation = 'BEZIER'
                k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
            curve.update()


def _feather(obj):
    """Feather the broad reflected sky to zero before the lamp edge."""
    lamp = obj.data
    lamp.use_nodes = True
    tree = lamp.node_tree
    link = tree.links.new
    shader = next(n for n in tree.nodes if n.type == 'EMISSION')

    def node(kind, name, x, y):
        n = tree.nodes.new('ShaderNode'+kind)
        n.name = n.label = 'S1_'+name
        n.location = (shader.location.x+x, shader.location.y+y)
        return n

    pos = node('NewGeometry','Sky patch',-1270,0)
    offset = node('VectorMath','From centre',-1080,0)
    offset.operation = 'SUBTRACT'
    link(pos.outputs['Position'],offset.inputs[0])
    offset.inputs[1].default_value = obj.location
    axes = node('CombineXYZ','Ellipse',-655,0)
    for i, width in enumerate((lamp.size,lamp.size_y)):
        dp = node('VectorMath',('Across','Altitude')[i],-870,95-i*236)
        dp.operation = 'DOT_PRODUCT'
        dp.inputs[1].default_value = obj.rotation_euler.to_matrix().col[i]*(2./width)
        link(offset.outputs[0],dp.inputs[0])
        link(dp.outputs[1],axes.inputs[i])
    radius = node('VectorMath','Radius',-455,0)
    radius.operation = 'LENGTH'
    link(axes.outputs[0],radius.inputs[0])
    fade = node('MapRange','Sky falloff',-235,0)
    fade.interpolation_type = 'SMOOTHERSTEP'
    link(radius.outputs[1],fade.inputs[0])
    fade.inputs['To Min'].default_value = 1.
    fade.inputs['To Max'].default_value = 0.
    link(fade.outputs[0],shader.inputs['Strength'])


def _reflections(sc):
    # Scattered light just below the horizontal in the lacquer. Two
    # overlapping returns, first through the gap, then at the high lip.
    receivers = bpy.data.collections.new('S1_Starboard upper surfaces')
    sc.collection.children.link(receivers)
    prefixes = tuple(base.JET+'.Starboard.'+part for part in ('Ogive','Tip','Skin'))
    for obj in sc.objects:
        # The pressed edges of the long joints already pick up the sky.
        # Extra light on both edges draws a second line below the thread.
        if obj.name.startswith('FOIL_Feathered paint'):
            continue
        if obj.type == 'MESH' and obj.name.startswith(('FOIL_',)+prefixes):
            receivers.objects.link(obj)
    if not receivers.objects:
        return

    def band(name,az,el,w,h,colour,levels):
        d = bpy.data.lights.new('S1_'+name,'AREA')
        d.shape = 'ELLIPSE'
        d.size, d.size_y = w, h
        d.color = colour
        d.diffuse_factor = 0.
        obj = bpy.data.objects.new(d.name,d)
        sc.collection.objects.link(obj)
        obj.light_linking.receiver_collection = receivers
        offset = 160.*base.bearing(az,el)
        obj.location = base.world(base.THREAD)+offset
        obj.rotation_euler = (-offset).to_track_quat('-Z','Y').to_euler()
        _keys(d,'energy',levels)
        return obj

    band('Tangent',213.9,-3.14,34.,1.17,(1.,.883,.68),
         [(1,0.),(15,115.),(29,412.),(43,213.),(57,96.),(71,74.),(99,83.)])
    band('Cloud rim',224.4,-3.51,14.,1.03,(1.,.706,.427),
         [(1,0.),(29,14.),(43,75.),(57,108.),(71,146.),(99,79.)])
    sky = band('Blue shoulder',223.,.26,124.,32.,(.53,.76,1.),
               [(1,0.),(15,63.),(29,723.),(49,1920.),(71,2360.),(98,2750.)])
    _feather(sky)


def _air():
    # Retain the weather time and the physical drift. As the reflected
    # strip fades, let the first exposed faces of the bank take over.
    # Crest multiplies just the direct term, gated by the moving filter.
    # The gate opens progressively wider through f98. Back off the gain
    # after the downbeat so the lower, later faces retain their relief.
    for name, key, index, envelope in (
        ('BANK_EMIT_Penumbra','BANK_Crest',None,
            [(1,1.),(15,1.35),(29,4.4),(43,11.3),(52,14.4),(57,13.8),(71,8.3),(85,4.4),(98,2.5)]),
        ('SILK_EMIT_High ice','LOOK_meter',1,
            [(1,1.),(29,1.07),(57,1.32),(85,1.42),(98,1.33)]),
        ('DUST_EMIT_Scatter','Column density',None,
            [(1,1.),(29,.94),(57,.78),(85,.73),(98,.78)]),
        ('DUNES_Sand and reg','DUNES_Fold detail',None,[(1,1.),(43,2.05),(98,2.05)]),
        ('DUNES_Sand and reg','DUNES_Crosswind detail',None,[(1,1.),(43,2.2),(98,2.2)]),
        ('DUNES_Sand and reg','DUNES_Land level',None,[(1,1.),(57,1.29),(98,1.34)])):
        mat = bpy.data.materials.get(name)
        if not mat or not mat.use_nodes:
            continue
        n = mat.node_tree.nodes.get(key)
        if not n or (index is not None and len(n.inputs) <= index):
            continue
        socket = n.outputs[0] if index is None else n.inputs[index]
        if index is not None and socket.is_linked:
            continue
        # A later weather pass may already be changing this control.
        ad = mat.node_tree.animation_data
        if ad and ad.action:
            path = socket.path_from_id('default_value')
            if any(c.data_path == path for c in base._curves(ad.action,ad.action_slot)):
                continue
        level = socket.default_value
        _keys(socket, 'default_value', [(f,level*k) for f,k in envelope])


    lip = bpy.data.objects.get('BANK_230_Lip')
    bank = bpy.data.materials.get('BANK_EMIT_Penumbra')
    if lip and bank and bank.use_nodes:
        # Broaden the 230 degree group across the sight line only.
        # Retain its altitude, depth separation and shearing motion.
        lip.scale.x *= 1.10
        nodes = bank.node_tree.nodes
        _keys(nodes['BANK_Graze'].inputs[2], 'default_value',
              [(1,1.10),(29,1.05),(49,.84),(57,.83),(98,1.03)])
        _keys(nodes['BANK_Warmth'].inputs[1], 'default_value',
              [(1,(1.,.34,.22,1.)),(49,(1.,.48,.231,1.)),(98,(1.,.41,.24,1.))])


def _fasteners():
    # The fasteners show through the paint at the same stations as
    # FOIL.panel_edges. Strengthen the depressed collars on this print
    # in FOIL's own 2.5 x 4 mm chart. There are no new surface lookups.
    import numpy as np
    atlas = bpy.data.images.get('FOIL_Lacquer')
    if atlas is None:
        return
    import region_foil as foil
    if tuple(atlas.size) != (foil.NX, foil.NY):
        return
    rng = np.random.default_rng(376)
    p = np.empty((foil.NY,foil.NX,4), dtype='f')
    atlas.pixels.foreach_get(p.ravel())
    dx,dy = (foil.X1-foil.X0)/foil.NX, (foil.Y1-foil.Y0)/foil.NY
    x = foil.X0 + dx*(np.arange(foil.NX)+.5)
    y = foil.Y0 + dy*(np.arange(foil.NY)+.5)
    for k in (0,1,3,4,5,6,9,11,12,13,16,19,20,22):
        cx = 40.05 + (.032 if k < 9 else -.037)
        cy = 4.08 + .159*k
        a,b = np.searchsorted(x,(cx-.065,cx+.156))
        c,d = np.searchsorted(y,(cy-.05,cy+.05))
        u,v = x[None,a:b]-cx, y[c:d,None]-cy
        patch = p[c:d,a:b]
        r = np.hypot(u,v)
        age = rng.uniform(.37,.87)
        rim = np.exp(-((r-.0076)/.0028)**2)
        recess = np.exp(-(r/.0105)**4)
        spring = -.00024*age*np.exp(-(r/.016)**2) - .000065*rim
        sy,sx = np.gradient(spring,dy,dx)
        patch[...,0] -= sx/(2*foil.AMAX)
        patch[...,1] -= sy/(2*foil.AMAX)
        polish = np.exp(-((r-.0115)/.0034)**2)
        trail = np.exp(-((u-.027)/.046)**2-((v-.075*u)/.0048)**2)
        patch[...,2] += age*(.41*rim-.17*polish+.13*trail)
        patch[...,3] -= age*(.44*rim+.21*recess+.095*trail)
    np.clip(p,0.,1.,out=p)
    atlas.pixels.foreach_set(p.ravel())
    atlas.update()
    atlas.pack()


def _rim_section():
    """Assign the south and west facets of the shared sky to RIM.

    One shell, still in Hair's coordinate system. Keep the same vertices
    along both joins and the same live material on all six faces.
    """
    shell = bpy.data.objects.get(base.AIR+'.Horizon')
    group = bpy.data.collections.get('RIM')
    if not shell or not group:
        return
    mesh = shell.data
    if len(mesh.polygons) != 6:
        return
    points = [tuple(v.co) for v in mesh.vertices]
    sector, rest = [], []
    for face in mesh.polygons:
        west_or_south = face.normal.x < -.99 or face.normal.y < -.99
        (sector if west_or_south else rest).append(tuple(face.vertices))
    if len(sector) != 2:
        return
    corner = sorted({i for face in sector for i in face})
    rim = base._mesh(group,'Western horizon', [points[i] for i in corner],
                     [tuple(corner.index(i) for i in face) for face in sector],
                     mesh.materials[0])
    rim.parent = shell
    rim.visible_diffuse = rim.visible_volume_scatter = rim.visible_shadow = False
    mesh.clear_geometry()
    mesh.from_pydata(points, [], rest)
    mesh.update()


def _shoulder():
    # Lift the light over the ice at a fixed bearing on the horizon.
    # One radiance for both the seen and the reflected sky. Preserve
    # the calibrated Gain, Partial and Drift, including the opening.
    mat = bpy.data.materials.get(base.RIM_MAT)
    if not mat or not mat.use_nodes:
        return
    tree = mat.node_tree
    slot = tree.nodes.get('RIM_Tangent light')
    light = next((n for n in tree.nodes if n.type == 'EMISSION'),None)
    if not slot or not light:
        return
    direction = slot.inputs.get('Direction')
    power = light.inputs['Strength']
    height = slot.inputs.get('Height')
    if not (direction and direction.is_linked and height and height.is_linked and power.is_linked):
        return
    x,y = light.location
    link = tree.links.new

    def node(alias,operation,dx,dy,kind='Math'):
        n = tree.nodes.new('ShaderNode'+kind)
        n.name = n.label = 'S1_'+alias
        n.operation = operation
        n.location = (x+dx, y+dy)
        return n

    d = node('Above the ice','DOT_PRODUCT',-865,-650,'VectorMath')
    link(direction.links[0].from_socket,d.inputs[0])
    d.inputs[1].default_value = base.bearing(229.8,3.)
    limit = node('Facing west','MAXIMUM',-695,-650)
    link(d.outputs[1],limit.inputs[0])
    limit.inputs[1].default_value = 0.
    spread = node('Air column','POWER',-525,-650)
    link(limit.outputs[0],spread.inputs[0])
    spread.inputs[1].default_value = 73.
    # Let the high air widen to blue without burning the cream tangent
    # directly behind the cloud. Height is sine elevation above sea dip.
    blue = tree.nodes.new('ShaderNodeMapRange')
    blue.name = blue.label = 'S1_Upper air'
    blue.location = x-525,y-885
    blue.interpolation_type = 'SMOOTHSTEP'
    for i,v in enumerate((.018,.059,-.58,1.21),1):
        blue.inputs[i].default_value = v
    link(height.links[0].from_socket,blue.inputs[0])
    shoulder = node('Blue shoulder','MULTIPLY',-350,-880)
    link(blue.outputs[0],shoulder.inputs[0])
    link(spread.outputs[0],shoulder.inputs[1])
    level = node('Through the veil','MULTIPLY_ADD',-355,-650)
    link(shoulder.outputs[0],level.inputs[0])
    _keys(level.inputs[1],'default_value',
          [(1,0.),(22,.075),(43,.49),(57,.88),(75,.98),(100,.97)])
    _keys(level.inputs[2],'default_value',
          [(1,1.),(29,.96),(57,.84),(85,.96),(100,1.03)])
    gain = node('Returning light','MULTIPLY',-185,-420)
    link(power.links[0].from_socket,gain.inputs[0])
    link(level.outputs[0],gain.inputs[1])
    link(gain.outputs[0],power)


def apply():
    sc = bpy.context.scene
    _move(sc.camera)
    _rim_section()
    _air()
    _fasteners()
    _shoulder()
    _reflections(sc)
    c = sc.cycles
    # Avoid oversampling the dark, clear part of the sky. Keep the
    # sample cap, light selection and accurate normal-guided denoising.
    samples, tree = c.samples, c.use_light_tree
    filmlook.quality(sc, 'medium', threshold=.030)
    c.samples, c.use_light_tree = samples, tree
    c.adaptive_min_samples = 16
    c.filter_width = 1.28
    if sc.use_nodes:
        nodes = sc.node_tree.nodes
        grain = nodes.get('FILM_lens_grain')
        if grain:
            grain.inputs[0].default_value = .65
        # The high threshold pass is for direct solar light. The softer
        # emulsion halation stays on for the reflections in this shot.
        flash = nodes.get('LOOK_Forward scatter')
        if flash:
            flash.mute = True
    filmlook.motion_blur(sc, .5)
    sc.frame_set(sc.frame_start)
