"""S3 · Where the blue was. One pinned mount through the cut at 36."""
import bpy
import bmesh
import numpy as np
from math import radians, tan
from mathutils import Vector

import base
import filmlook
import look
import region_corona as corona

# Mount and optical axis intercept on the middle pane, millimetres.
EYE = (4., -367., 29.)
AIM = (9., 0., 14.)
STOP = 48.
FOCUS = 2.1


def _camera(cam):
    # The ship supplies the relative movement. Keep the steel and both
    # near-field reflections registered through the time cut.
    lens = cam.data
    cam.animation_data_clear()
    lens.animation_data_clear()
    cam.location = Vector(EYE) * .001
    ray = Vector(AIM) * .001 - cam.location
    cam.rotation_mode = 'XYZ'
    cam.rotation_euler = ray.to_track_quat('-Z','Y').to_euler()
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = base.GATE
    lens.shift_x = lens.shift_y = 0.
    lens.lens = base.LENS
    lens.clip_start, lens.clip_end = .004, 1.e9
    # As on the other mounts the pressure pane is about a foot away.
    # filmlook.dof's f/8 medium limit lost the webbing in the test.
    # The deep stop leaves the lunar blur circle under two 4K pixels.
    dof = lens.dof
    dof.focus_object = None
    dof.focus_distance = FOCUS
    dof.use_dof = True
    dof.aperture_fstop = STOP
    dof.aperture_blades = 8


def _clear_glass():
    """Integrate the three clear coatings along the direct sightline.

    Here the pane normals are parallel, the path straight and the
    corresponding part of the cabin black. Do the transmission once on
    the exterior light, instead of sampling three black returns per ray.
    Keep every glass face in place for secondary rays. Trace the right
    hand return, all edge laps, finger oil and scratches in full.
    """
    throughput = np.ones(3)
    for i in range(1, 4):
        pane = bpy.data.objects['GLASS_Port.Pane %d' % i]
        nodes = pane.data.materials[0].node_tree.nodes
        index = next(n for n in nodes if n.type == 'FRESNEL').inputs[0].default_value
        tint = next(n for n in nodes if n.type == 'BSDF_TRANSPARENT').inputs[0]
        throughput *= np.array(tint.default_value[:3]) * (1.-((index-1)/(index+1))**2)

        bm = bmesh.new()
        bm.from_mesh(pane.data)
        def central(face):
            if face.material_index:
                return False
            p = face.calc_center_median()
            return p.x < .001*EYE[0] + .066*(p.y-.001*EYE[1]) and p.x*p.x+p.z*p.z < .106**2
        faces = [f for f in bm.faces if central(f)]
        verts = sorted({v for f in faces for v in f.verts}, key=lambda v:v.index)
        indices = {v:k for k,v in enumerate(verts)}
        clear = bpy.data.meshes.new(pane.name + '.Transmission')
        clear.from_pydata([tuple(v.co) for v in verts], [],
                          [[indices[v] for v in f.verts] for f in faces])
        polish = bm.verts.layers.float['GLASS_Polish']
        layer = clear.attributes.new('GLASS_Polish','FLOAT','POINT')
        layer.data.foreach_set('value',[v[polish] for v in verts])
        clear.materials.append(pane.data.materials[0])
        obj = bpy.data.objects.new(clear.name, clear)
        obj.parent = pane.parent
        obj.visible_camera = False
        for collection in pane.users_collection:
            collection.objects.link(obj)
        bmesh.ops.delete(bm, geom=faces, context='FACES')
        bm.to_mesh(pane.data)
        bm.free()
        pane.data.update()

    for mat in bpy.data.materials:
        if mat.name.startswith(('MOON_EMIT_M88','MOON_EMIT_M13','CORONA_EMIT_')):
            tree = mat.node_tree
            em = next(n for n in tree.nodes if n.type == 'EMISSION')
            filt = tree.nodes.new('ShaderNodeVectorMath')
            filt.label = 'Direct transmission through three panes'
            filt.operation = 'MULTIPLY'
            filt.location = em.location - Vector((205,0))
            filt.inputs[1].default_value = throughput
            tree.links.new(em.inputs['Color'].links[0].from_socket, filt.inputs[0])
            tree.links.new(filt.outputs[0], em.inputs['Color'])


def _raking_light():
    """Light caught in the last wipe below the amber return.
    Wipe and print stay on the first surface. The rolling light changes
    the proportion of wide scatter seen past the edge of the shade.
    """
    mesh = bpy.data.objects['GLASS_Port.Pane 1'].data
    p = np.empty(len(mesh.vertices)*3, np.float32)
    mesh.vertices.foreach_get('co',p)
    x,_,z = 1000.*p.reshape(-1,3).T
    # Distances along and across the curved stroke, in mm.
    a = .84*x-.54*z
    b = .54*x+.84*z
    u = .22 + (a-.0037*b*b)/152.
    v = .51 + b/152.
    coords = mesh.attributes.new('S3_Wipe','FLOAT_VECTOR','POINT')
    coords.data.foreach_set('vector',np.stack((u,v,0*x),axis=1).ravel())
    # Smooth runout well short of the unobstructed sightline.
    fading = (corona._smooth((x-36.)/21.)*corona._smooth((108.-np.hypot(x,z))/12.)
              * np.exp(-((z+26.)/44.)**2))
    for name,offset in (('Entry',55.),('Exit',68.)):
        streak = np.exp(-((x+.36*z-offset)/14.)**2)
        weight = fading*(.22+.84*streak)
        attr = mesh.attributes.new('S3_'+name,'FLOAT','POINT')
        attr.data.foreach_set('value',weight.ravel())
    for i in (0,2):
        nt = mesh.materials[i].node_tree
        link = nt.links.new
        def make(kind,name,x,y):
            node = nt.nodes.new('ShaderNode'+kind)
            node.name = node.label = 'S3_'+name
            node.location = x,y
            return node
        def attr(name,y):
            n = make('Attribute',name,-590,y)
            n.attribute_name = n.name
            return n.outputs
        tex = make('TexImage','Cloth marks',-310,-810)
        tex.image = bpy.data.images['GLASS_acg_surfaceimperfections003']
        tex.extension = 'CLIP'
        link(attr('Wipe',-810)['Vector'],tex.inputs['Vector'])
        blend = make('MixRGB','Grazing incidence',-310,-1140)
        link(attr('Entry',-1090)['Fac'],blend.inputs[1])
        link(attr('Exit',-1310)['Fac'],blend.inputs[2])
        phase = blend.inputs[0]
        for f in (-12,1,18,36,53,70,82):
            dx = (base.roll(f,-12) @ Vector((0,1,0))).x
            phase.default_value = abs(dx)/abs((base.roll(82,-12) @ Vector((0,1,0))).x)
            phase.keyframe_insert('default_value',frame=f)
        base.interp(nt,(phase.path_from_id('default_value'),))
        film = make('Math','Residue',40,-940)
        film.operation = 'MULTIPLY'
        link(blend.outputs[0],film.inputs[0])
        link(tex.outputs['Color'],film.inputs[1])
        scatter = make('BsdfDiffuse','Grazing scatter',295,-995)
        scatter.inputs[0].default_value = (.56,.52,.46,1)
        scatter.inputs['Roughness'].default_value = .28
        mix = make('MixShader','Cloth scatter',1320,190)
        link(film.outputs[0],mix.inputs[0])
        out = nt.nodes['Material Output']
        link(out.inputs[0].links[0].from_socket,mix.inputs[1])
        link(scatter.outputs[0],mix.inputs[2])
        out.location = (1550,190)
        link(mix.outputs[0],out.inputs[0])
        if i==2:
            nt.nodes['GLASS_Cut'].inputs[1].default_value = 1.0
            nt.nodes['GLASS_Haze'].inputs[1].default_value = .45


def _bounce(scene, name, pos, target, watts, size, color, spread):
    name = 'S3_' + name
    lamp = bpy.data.lights.new(name, 'AREA')
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = size
    lamp.color = color
    lamp.spread = radians(spread)
    lamp.energy = watts
    lamp.cycles.max_bounces = 1
    ob = bpy.data.objects.new(name, lamp)
    scene.collection.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z','Y').to_euler()
    ob.light_linking.receiver_collection = bpy.data.collections.get('FINISH_CabinReceivers')


def _streamers(key, a, h, gap, phase):
    """Angular sheets radiate from the *Sun*, below the lunar tangent.
    Integrate fine bundles over the unresolved inner corona. Let them
    separate in the outer, fainter part, with unequal lengths and bends.
    """
    centre = corona._source(key, gap, phase)
    bearing = a-np.angle(centre)
    burial = 1.-abs(centre)
    x = (1.+h)*np.cos(a) - centre.real
    y = (1.+h)*np.sin(a) - centre.imag
    r = np.hypot(x,y)
    az = np.arctan2(y,x)
    smooth = corona._smooth
    # Unequal, slightly swept bundles, with broader interleaved strands.
    sense = 1 if key=='M88' else -1
    az = sense*az + .11*r + .04*np.sin(3.1*az)*r
    rng = np.random.default_rng(6179 if key=='M88' else 6181)
    sheets = np.zeros_like(a)
    for axis,spread,weight in ((-.83,.25,.66),(-.37,.18,1.23),
                               (.16,.29,.51),(.68,.16,.98),(1.21,.26,.42)):
        for j in range(7):
            theta = axis + spread*rng.uniform(-1.,1.)
            width = rng.uniform(.017,.078)
            p = az - theta + rng.uniform(-.14,.14)*r
            w = np.hypot(width, .010/r)
            sheets += weight*rng.uniform(.4,1.4) * width/w * np.exp(-(p/w)**2)
    # The small bright contact falls faster than the diffuse wings.
    core = corona._near(key,x,y,gap)
    wing = corona._far(key,x,bearing,gap,h,burial)
    inner = .83*core*np.exp(-(h/.48)**2)
    outer = (.078*wing*(gap/burial)**1.2 +
             .105*(gap/r)**2.64 * np.exp(-(bearing/1.11)**2))
    contrast = smooth((r-.086)/.17)
    light = inner*(.94+.115*contrast*sheets) + outer*(.83+.35*sheets)
    feather = smooth((1.81-np.abs(a))/.88) * smooth((.85-h)/.56)
    return np.log(np.maximum(1.e-15,corona.CONTACT[key][0]*light*feather))


def _profiles(key, mesh, a, h, gap):
    """Sample ahead of and beyond the cut. Local cubic interpolation
    in log intensity avoids high-order extrapolation of very fine rays.
    """
    start, end = base.SPAN[key]
    samples = np.arange(start-11, end+12, 4)
    weights = {}
    for frame in range(start-10, end+11):
        t = (frame - samples[0])/4.
        i = int(t)
        u = t-i
        w = np.zeros(len(samples))
        for j, v in enumerate((-.5*u*(1-u)**2, 1.-u*u*(2.5-1.5*u),
                               u*(.5+u*(2.-1.5*u)), -.5*u*u*(1.-u))):
            w[min(max(0,i+j-1),len(samples)-1)] += v
        weights[frame] = w
    nt = mesh.materials[0].node_tree
    nt.animation_data_clear()
    total = next(n for n in nt.nodes if n.label == 'Log radiance')
    linear = next(n for n in nt.nodes if n.label == 'Scene linear')
    for i in range(len(samples)//3):
        if i < len(corona.LOG_FIELDS):
            attr = mesh.attributes[corona.LOG_FIELDS[i]]
            blend = total.inputs[i].links[0].from_node
        else:
            attr = mesh.attributes.new('S3_Solar%d'%i, 'FLOAT_VECTOR', 'POINT')
            read = nt.nodes.new('ShaderNodeAttribute')
            read.attribute_name = attr.name
            read.location = (-1180,145-i*295)
            blend = nt.nodes.new('ShaderNodeVectorMath')
            blend.operation = 'DOT_PRODUCT'
            blend.location = (-946,145-i*295)
            nt.links.new(read.outputs['Vector'],blend.inputs[0])
            extra = nt.nodes.new('ShaderNodeMath')
            extra.operation = 'ADD'
            extra.location = (-711,145-i*295)
            nt.links.new(total.outputs[0],extra.inputs[0])
            nt.links.new(blend.outputs['Value'],extra.inputs[1])
            total = extra
        phases = (samples[3*i:3*i+3]-start)/(end-start)
        fields = [_streamers(key,a,h,gap,p) for p in phases]
        attr.data.foreach_set('vector',np.stack(fields,axis=1).astype(np.float32).ravel())
        socket = blend.inputs[1]
        for frame,w in weights.items():
            socket.default_value = w[3*i:3*i+3]
            socket.keyframe_insert('default_value',frame=frame)
        base.interp(nt,(socket.path_from_id('default_value'),))
    nt.links.new(total.outputs[0],linear.inputs[0])
    nt.animation_data.action.name = 'S3_'+key+'.Occultation'


def _sector(key):
    """Extend the same polar grid, keeping the finest spacing at contact."""
    mesh = bpy.data.objects['CORONA_'+key+'.Light'].data
    axis = Vector(base.DIR[key]).normalized()
    sun = Vector(base.SUN[key]).normalized()
    u = (sun-axis*axis.dot(sun)).normalized()
    v = u.cross(axis).normalized()
    aperture = tan(radians(base.ARCS[key]*.5))
    gap = 1.-tan(axis.angle(sun))/aperture
    radius = base.CORONA_RANGE*aperture
    points = np.empty(len(mesh.vertices)*3, np.float32)
    mesh.vertices.foreach_get('co',points)
    xy = points.reshape(-1,3) / radius
    angle = np.arctan2(xy@np.array(v),xy@np.array(u))
    height = np.linalg.norm(xy,axis=1).astype(float)-1.
    a = angle+.15*angle**3
    h = height+3.25*height**3
    directions = np.outer(np.cos(a),u) + np.outer(np.sin(a),v)
    xyz = radius*(1.+h[:,None])*directions
    mesh.vertices.foreach_set('co',xyz.astype(np.float32).ravel())
    _profiles(key, mesh, a, h, gap)
    mesh.update()


def _fan(mat):
    # Let the outer light sink, then gather again on the opposite side.
    # The sector itself supplies all the shape change. Only vary the
    # light level here, independently of both the cabin and the Moon.
    _sector('M88' if 'M88' in mat.name else 'M13')
    if 'M88' in mat.name:
        exposure = ((-10, 4.68), (1, 4.08), (18, 3.29), (35, 2.56), (45, 2.05))
    else:
        exposure = ((26, 1.81), (36, 2.12), (53, 2.86), (70, 3.91), (81, 4.70))
    nt = mat.node_tree
    em = next((n for n in nt.nodes if n.type == 'EMISSION'), None)
    if not em:
        return
    strength = em.inputs['Strength']
    path = strength.path_from_id('default_value')
    if strength.is_linked or any(c.data_path == path for c in _curves(nt)):
        return
    scale = strength.default_value
    for f, gain in exposure:
        strength.default_value = gain * scale
        strength.keyframe_insert('default_value', frame=f)
    base.interp(nt, (path,))


def _earthshine(mat):
    # A much weaker, more frontal Earth return. Take away the impression
    # of a second key, letting only the pale highlands lift off the black.
    look._level(mat, .91)
    for node in mat.node_tree.nodes:
        if node.type == 'VECT_MATH' and node.operation == 'DOT_PRODUCT':
            node.inputs[1].default_value = Vector((.96,.26,.70)).normalized()
        if node.type == 'MAP_RANGE' and node.inputs[1].default_value > .5:
            node.inputs[1].default_value = .33


def _catch(mat):
    # The slotted head is angled away from the diffuser. Advance just
    # its highlight by .35 degrees, for a brief double catch at beat 4.
    look._level(mat, look.GLINT * 1.14)
    for c in _curves(mat.node_tree):
        if 'Roll displacement' in c.data_path:
            for p in c.keyframe_points:
                p.co.x -= 28.
            c.update()


def _finishes():
    # Cold metal visible through the enamel, warm thread against a cooler
    # weave. Modulate existing colour inputs, preserving wear and sheen.
    for mat in bpy.data.materials:
        if not mat.name.startswith(('LIFE_Finish.', 'RIM_')) or not mat.use_nodes:
            continue
        tint = {'warp': (.91,1.07,1.), 'thread': (1.1,.97,.88),
                'hem': (.93,1.,1.09), 'Hatch enamel': (.96,1.055,.96),
                'Socket steel': (.94,.97,1.09), 'Tool polish': (1.08,1.,.96)
                }.get(mat.name.split('.')[-1])
        if not tint:
            continue
        shader = mat.node_tree.nodes.get('Principled BSDF')
        if shader and shader.inputs['Base Color'].is_linked:
            node = shader.inputs['Base Color'].links[0].from_node
            if node.type == 'VECT_MATH' and node.operation == 'SCALE' and not node.inputs[0].is_linked:
                rgb = node.inputs[0]
                rgb.default_value = [v*t for v,t in zip(rgb.default_value,tint)]


def _light(scene):
    # The webbing curls through the first bounce. Warm light off the
    # right-hand enamel meets cool light off the liner in the left seal.
    _bounce(scene, 'LinerFold', (-.072,-.156,.114), (.061,-.114,.008),
            .0029, (.041,.018), (.84,.89,.96), 38)
    _bounce(scene, 'EnamelReturn', (.117,-.18,.04), (-.128,-.070,-.015),
            .0048, (.072,.025), (1.,.55,.29), 32)
    _bounce(scene, 'UpperLiner', (-.03,-.11,.25), (-.128,-.059,.018),
            .013, (.044,.044), (.73,.86,1.), 42)
    for name, gain in (('Spill', .45), ('Liner', 1.15),
                       ('Couch', .85), ('Enamel', .62)):
        lamp = bpy.data.objects.get('LOOK_' + name)
        if lamp is not None and lamp.type == 'LIGHT':
            lamp.data.energy *= gain
    for mat in bpy.data.materials:
        if not mat.users:
            continue
        if mat.name.startswith('MOON_EMIT_') and 'Earthshine' in mat.name:
            _earthshine(mat)
        elif mat.name.startswith('CORONA_EMIT_'):
            _fan(mat)
        elif mat.name.startswith('ECHO_EMIT_Slit'):
            look._level(mat, look.SLIT * 2.41)
        elif mat.name.startswith('ECHO_EMIT_Screw'):
            _catch(mat)
    scene.view_settings.exposure = 1.44
    veil = scene.node_tree and scene.node_tree.nodes.get('FILM_lens_scatter')
    if veil:
        veil.inputs['Strength'].default_value = .106


def _curves(block):
    ad = block and block.animation_data
    return ad.action.fcurves if ad and ad.action else ()


def _handles():
    # At the head, continue the same roll into the eight extra frames
    # for both pieces of the occultation and the hidden Sun. Never
    # extrapolate visibility switches through a cut.
    for ob in bpy.context.scene.objects:
        if ob.name.startswith(('MOON_M88.', 'CORONA_M88.', 'BASE_LAMP_Sun')):
            for c in _curves(ob):
                if c.data_path in ('location', 'rotation_quaternion'):
                    c.extrapolation = 'LINEAR'
        if ob.name.startswith('MO1_') and ob.name.endswith('.S3'):
            # Two more three-frame samples of the off-camera webs.
            # The original automatic handles stop at the -5 sample.
            for c in _curves(ob):
                if c.data_path == 'rotation_quaternion':
                    y0,y1,y2 = [c.evaluate(t) for t in (-5,-2,1)]
                    for j in (1,2):
                        y = y0 + j*(y0-y1) + .5*j*(j+1)*(y0-2*y1+y2)
                        c.keyframe_points.insert(-5-3*j, y)
                    c.update()
        if ob.name.startswith('LIFE_') and 'M88' in ob.get('coast_epochs','') and ob.type=='MESH':
            # The loop's absolute shape samples start at -5. Use its
            # preroll so there is no still at the head of an extended cut.
            for c in _curves(ob.data.shape_keys):
                if c.data_path == 'eval_time' and c.keyframe_points[0].co.x > -8:
                    for p in c.keyframe_points:
                        p.co.x -= 6.
                    c.update()
    # The sector fields interpolate log radiance. Outside the exposed
    # frames continue at their endpoint rates, as with the back-wall slot.
    for m in bpy.data.materials:
        if m.name.startswith(('CORONA_EMIT_', 'ECHO_EMIT_')):
            for c in _curves(m.node_tree):
                if c.data_path.endswith('default_value'):
                    c.extrapolation = 'LINEAR'


def apply():
    scene = bpy.context.scene
    _camera(scene.camera)
    _clear_glass()
    _raking_light()
    _finishes()
    _light(scene)
    _handles()
    # Keep the look's sampling budget, deeper glass paths and stock.
    samples = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=scene.cycles.adaptive_threshold)
    scene.cycles.samples = samples
    # These sources already model the first return off the liner.
    # Keep all three specular ghosts and the first diffuse bounce.
    scene.cycles.diffuse_bounces = 1
    scene.cycles.max_bounces = 4
    for ob in scene.objects:
        if ob.type == 'LIGHT' and ob.name.startswith('LOOK_'):
            ob.data.cycles.max_bounces = 1
    filmlook.motion_blur(scene, shutter=.5)
    scene.frame_set(scene.frame_current)
