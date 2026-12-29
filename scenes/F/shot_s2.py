"""F / S2. The four panes reassemble in the inclined steering mirror."""
import math
import bpy
from mathutils import Vector, Euler, Matrix
import base
import filmlook
import craft
import shot_s2_air

# Local frame, optical centre in the aircraft, screen position of the
# cell centre as fractions of the frame from left and top.
LENS = 32.5
IRIS = 8.
PATH = (
    (-9, 34.947,1.041, .514, .532, .725),
    (1,  34.939,1.034, .519, .535, .720),
    (39, 34.708, .690, .682, .613, .340),
    (51, 34.693, .702, .699, .618, .333),
    (84, 34.670, .787, .779, .635, .306),
    (96, 34.669, .793, .783, .637, .304),
)


def _pose(f):
    # Cubic Hermite. Settle onto the axis of the actual reflection at beat 4.
    def tangent(w, v):
        return 2.*w*v/(w+v) if w*v > 0 else 0.

    times = [row[0] for row in PATH]
    j = sum(t <= f for t in times)-1
    j = max(1, min(len(PATH)-3, j))
    (p,a,b,q) = PATH[j-1:j+3]
    d = b[0] - a[0]
    s = (f-a[0])/d
    out = []
    for i in range(1,6):
        slope = (b[i]-a[i])/d
        u = d*tangent((a[i]-p[i])/(a[0]-p[0]), slope)
        v = d*tangent(slope, (q[i]-b[i])/(q[0]-b[0]))
        out.append(a[i]+(b[i]-a[i])*s*s*(3.-2.*s)+s*(1.-s)*(u*(1.-s)-v*s))
    return Vector(out[:3]), out[3], out[4]


def _angle(pos, h, v):
    # Keep cabin verticals upright and place an off-axis point (unshifted gate).
    ray = (Vector(base.MIRROR)-pos).normalized()
    dx,dy = (h-.5)*36/LENS, (.5-v)*20.25/LENS
    up = math.asin(ray.z*math.sqrt(1.+dx*dx/(1.+dy*dy))) - math.atan(dy)
    pan = math.atan2(ray.y,ray.x)+math.atan2(dx,math.cos(up)-dy*math.sin(up))
    return Euler((math.pi/2+up,0.,pan-math.pi/2))


def _rack(f, lo, hi):
    t = min(max((f-lo)/(hi-lo),0.),1.)
    return t*t*(3.-2.*t)


def _operate(cam):
    data = cam.data
    cam.animation_data_clear()
    cam.constraints.clear()
    data.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36
    data.lens = LENS
    data.dof.focus_object = None
    filmlook.dof(cam, 'medium', fstop=IRIS)

    roof = Vector(base.CLOVER)
    face = Vector(base.MIRROR)
    normal = Vector(base.MIRROR_N)
    virtual = roof-2*normal.dot(roof-face)*normal
    for f in range(-2, 89, 2):
        eye, h, v = _pose(f)
        rot = _angle(eye,h,v)
        cam.location = eye
        cam.rotation_euler = rot
        cam.keyframe_insert('location',frame=f)
        cam.keyframe_insert('rotation_euler',frame=f)
        axis = rot.to_matrix() @ Vector((0,0,-1))
        # Pull in dioptres. At the catch the far edge of the virtual
        # clover must stay inside the sharp zone, with the rim just near it.
        a,b,c = [1./(point-eye).dot(axis) for point in (roof,virtual,face)]
        follow = _rack(f, 9, 31)
        land = _rack(f, 53, 77)
        through = a*(1-follow)+(.70*b+.30*c)*follow
        data.dof.focus_distance = 1./(through*(1-land)+c*land)
        data.keyframe_insert('dof.focus_distance',frame=f)
    # Attach the noise at the last keyed pose, beyond the outgoing cut.
    craft.sway(cam,'rotation_euler',0,amplitude=.0013,frames_per_swing=27,seed=14,frame=88)
    craft.sway(cam,'rotation_euler',2,amplitude=.0010,frames_per_swing=39,seed=28,frame=88)


def _strip(sc, name, pos, point, watts, size, rgb, cone, roll=0., station=True):
    d = bpy.data.lights.new('S2_'+name, 'AREA')
    d.shape = 'ELLIPSE'
    d.size, d.size_y = size
    d.color = rgb
    d.energy = watts
    d.cycles.max_bounces = 1
    d.spread = math.radians(cone)
    ob = bpy.data.objects.new(d.name, d)
    sc.collection.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = (Vector(point)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    ob.rotation_euler.rotate_axis('Z', math.radians(roll))
    if station:
        link = bpy.data.collections.get('PARIS')
        if link:
            ob.light_linking.receiver_collection = link
    return ob


def _balance(sc):
    # Lift a cool upper edge and let the unlit paint between reflections fall away.
    sc.view_settings.exposure += .085
    for key,ev in {
        'Cell':-1.75, 'IAP_barrel':-.95, 'IAP_pads':.18, 'IAP_bounce':-.50,
        'Silica':-.21, 'Vernier':-1.37, 'Paris_bounce':-1.97, 'Vessel':-1.54,
        'Pupil_return':-.23, 'Petal_edge':.69, 'Motor_rim':.02,
        'Clover':-1.24, 'Port_reveal':-1.32, 'Cell_rim':.62,
        'Vessel_rim':-1.3,
    }.items():
        ob = bpy.data.objects.get('LOOK_'+key)
        if ob and ob.type=='LIGHT':
            ob.data.exposure += ev

    # Open the diffused lamp over the roof by a fraction of a stop.
    sky = bpy.data.materials.get('BASE_EMIT_Zenith')
    if sky and sky.use_nodes:
        bsdf = sky.node_tree.nodes.get('Principled BSDF')
        if bsdf:
            bsdf.inputs['Emission Strength'].default_value *= 2.**.54

    # Horizon on the turned shoulders of the cell. The underside picks up
    # a warmer second reflection from the spun copper vessel.
    _strip(sc, 'Lower_bead', (35.29,-.065,.425), (35.37,0.,.738),
           .159, (.222,.036), (1.,.42,.192), 39, 12)
    # Flag the travelling glint off the adjacent brass hose coupling.
    waist = _strip(sc, 'Waist', (35.586,.151,.687), (35.503,.125,.758),
                   .0075, (.062,.010), (.47,.835,1.), 55,-31)
    cell = bpy.data.objects.get('PARIS_CellCentre')
    if cell:
        metal = bpy.data.collections.new('S2_Bezel')
        for part in cell.children_recursive:
            if part.type == 'MESH':
                metal.objects.link(part)
        waist.light_linking.receiver_collection = metal
        _return_on_bead(sc,waist,cell)
    bellows = _strip(sc, 'Bellows_return', (36.134,.027,.73), (35.759,.35,.588),
                     .146, (.255,.084), (.652,.86,1.), 45,18)
    hose = bpy.data.objects.get('PARIS_Hose')
    if hose:
        edge = bpy.data.collections.new('S2_Corrugations')
        edge.objects.link(hose)
        bellows.light_linking.receiver_collection = edge
    # Diffuse light from the warm liner. Keep the engraved ticks readable.
    tint = _strip(sc, 'Trim', (35.735,.525,1.144), (35.717,.207,.848),
                  .108, (.136,.108), (1.,.691,.425), 38,27)
    tint.visible_glossy = False
    _strip(sc, 'Skim', (35.53,-.472,1.154), (35.526,-.121,.96),
           .255, (.17,.042), (.496,.782,1.), 32,52)

    # A narrow reflection from the cell glances off the stepped black well
    # and the mounting hardware. It should never cross the glass itself.
    lamp = _strip(sc, 'Recess', (35.377,-.083,1.067), (35.528,.018,1.36),
                  .152,(.316,.089),(.6,.908,1.),82,-19,station=False)
    flag = bpy.data.collections.new('S2_Retainers')
    for ob in sc.objects:
        if ob.name.startswith('Roof.IR.') and 'Optic' not in ob.name:
            flag.objects.link(ob)
    lamp.light_linking.receiver_collection = flag


def _return_on_bead(sc,lamp,cell):
    # The return from the moving optics crosses the turned shoulder.
    # Reflect the sight line in the cylinder to locate its source.
    now = sc.frame_current
    lamp.rotation_mode = 'QUATERNION'
    lamp.data.size, lamp.data.size_y = .055,.012
    last = None
    for f,a,power in ((-1,1.3,.004),(12,1.11,.0045),(29,.73,.004),
                      (36,.86,.006),(43,1.085,.008),(50,1.24,.009),
                      (58,1.59,.011),(62,1.64,.011),(72,1.36,.007),
                      (82,1.09,.005),(89,1.07,.005)):
        sc.frame_set(f)
        M = cell.matrix_world
        r = Vector((math.cos(a),math.sin(a),0))
        n = M.to_3x3() @ r
        hit = M @ (.179*r-Vector((0,0,.019)))
        view = (sc.camera.matrix_world.translation-hit).normalized()
        z = 2.*view.dot(n)*n-view
        side = M.to_3x3() @ Vector((-r.y,r.x,0))
        y = z.cross(side).normalized()
        q = Matrix((y.cross(z),y,z)).transposed().to_quaternion()
        if last is not None and q.dot(last) < 0:
            q.negate()
        last = q
        lamp.location = hit+.13*z
        lamp.rotation_quaternion = q
        lamp.keyframe_insert('location',frame=f)
        lamp.keyframe_insert('rotation_quaternion',frame=f)
        lamp.data.energy = power
        lamp.data.keyframe_insert('energy',frame=f)
    sc.frame_set(now)


def _light_motion():
    # Use the spill already coming off the well. A narrower scrap
    # tracks down the graduated arc as the reflected image rises.
    objs = bpy.data.objects
    lamp = objs.get('LOOK_Vernier')
    if lamp:
        d = lamp.data
        d.size, d.size_y = .123,.016
        d.spread = math.radians(9)
        lamp.location = (35.361,.382,1.023)
        for f,z,w in ((-5,.90,.010),(12,.872,.009),(28,.968,.007),
                      (38,.929,.014),(44,.878,.022),(51,.836,.025),
                      (58,.776,.029),(64,.750,.014),(79,.847,.006),
                      (91,.866,.007)):
            q = Vector((35.659,.244,z))-lamp.location
            lamp.rotation_euler = q.to_track_quat('-Z','Y').to_euler()
            lamp.rotation_euler.rotate_axis('Z',math.radians(-12))
            lamp.keyframe_insert('rotation_euler',frame=f)
            d.energy = w
            d.keyframe_insert('energy',frame=f)
    lamp = objs.get('LOOK_Motor_rim')
    if lamp:
        lamp.location = (35.142,.012,1.102)
        lamp.data.size, lamp.data.size_y = .227,.048
        lamp.data.spread = math.radians(45)
        lamp.data.energy = .068
        lamp.data.color = (.79,.93,.97)
        lamp.rotation_euler = (Vector((35.269,-.233,.79))-lamp.location).to_track_quat('-Z','Y').to_euler()
        lamp.rotation_euler.rotate_axis('Z',math.radians(53))
        lamp.light_linking.receiver_collection = bpy.data.collections.get('PARIS')
    lamp = objs.get('LOOK_IAP_bounce')
    if lamp:
        lamp.location = (37.357,.333,.717)
        lamp.rotation_euler = (Vector((38.123,.052,.812))-lamp.location).to_track_quat('-Z','Y').to_euler()
        lamp.data.color = (.53,.72,1.)
    lamp = objs.get('LOOK_IAP_pads')
    if lamp:
        lamp.data.color = (.714,.92,.749)
    lamp = objs.get('MOTION_LAMP_CloverReturn')
    if lamp:
        lamp.delta_location = (.245,-.224,.03)
        lamp.data.size, lamp.data.size_y = .41,.111
        lamp.data.exposure -= .58
    # The other end of the same moving return rakes over the ribs.
    lamp = objs.get('S2_Bellows_return')
    if lamp:
        d = lamp.data
        d.size, d.size_y = .15,.032
        d.spread = math.radians(18)
        for f,u,w in ((-4,.36,.052),(15,.465,.08),(29,.529,.245),
                      (42,.450,.065),(52,.398,.141),(61,.364,.302),
                      (69,.399,.13),(80,.474,.062),(91,.5,.051)):
            pos = Vector((35.5+.65*u-.025,.76*u+.018,.655-8*(u-.424)**2))
            lamp.rotation_euler = (pos-lamp.location).to_track_quat('-Z','Y').to_euler()
            lamp.rotation_euler.rotate_axis('Z',math.radians(74))
            lamp.keyframe_insert('rotation_euler',frame=f)
            d.energy = w
            d.keyframe_insert('energy',frame=f)


def _glass(sc):
    # Maintain the actual path through both surfaces of the ZnS panes.
    # Edge absorption under the seats, with very slight variation in the
    # transmitted sky. Use each disc's own bounding box including the pilot.
    mat = bpy.data.materials.get('Roof.zns')
    if mat:
        nt = mat.node_tree
        def node(kind,op,x,y):
            n = nt.nodes.new('ShaderNode'+kind)
            if op:
                n.operation = op
            n.location = (x,y)
            return n
        bs = nt.nodes['Principled BSDF']
        uv = node('TexCoord',None,-1360,-160)
        xy = node('VectorMath','MULTIPLY_ADD',-1140,-160)
        xy.inputs[1].default_value=(2,2,0)
        xy.inputs[2].default_value=(-1.043,-1.047,0)
        nt.links.new(uv.outputs['Generated'],xy.inputs[0])
        r = node('VectorMath','DOT_PRODUCT',-930,-160)
        nt.links.new(xy.outputs[0],r.inputs[0])
        nt.links.new(xy.outputs[0],r.inputs[1])
        n = node('TexNoise',None,-941,-425)
        n.inputs['Detail'].default_value = 3.5
        geometry = node('NewGeometry',None,-1200,-560)
        nt.links.new(geometry.outputs['Position'],n.inputs['Vector'])
        n.inputs['Scale'].default_value = 142.
        dust = node('Math','MULTIPLY_ADD',-726,-390)
        nt.links.new(n.outputs['Fac'],dust.inputs[0])
        dust.inputs[1].default_value = .41
        dust.inputs[2].default_value = .815
        transmit = node('Math','MULTIPLY_ADD',-510,-199)
        nt.links.new(r.outputs['Value'],transmit.inputs[0])
        transmit.inputs[1].default_value = -.615
        nt.links.new(dust.outputs[0],transmit.inputs[2])
        tint = node('VectorMath','SCALE',-292,-130)
        tint.inputs[0].default_value = bs.inputs['Base Color'].default_value[:3]
        nt.links.new(transmit.outputs[0],tint.inputs['Scale'])
        nt.links.new(tint.outputs[0],bs.inputs['Base Color'])
    # The two overlapping chamois passes in the original silver respond
    # to the light as the reflection travels over them.
    silver = bpy.data.materials.get('PARIS_silver')
    if silver:
        for op in silver.node_tree.nodes:
            if op.type == 'MATH' and op.operation == 'MULTIPLY' and abs(op.inputs[0].default_value-7.9)<.001:
                op.inputs[0].default_value = 16.2
    scatter = sc.node_tree.nodes.get('LOOK_Scatter') if sc.use_nodes else None
    if scatter:
        scatter.inputs['Size'].default_value = .744
        scatter.inputs['Strength'].default_value = .65


def _colour():
    # Keep the existing grain, abrasions and grime under each tint.
    for name, colour in (('CAMERA_twill',(3.26,.37,.34)),
                         ('CAMERA_foam',(.53,.59,.38)),
                         ('PARIS_housing',(.81,1.09,.84)),
                         ('PARIS_cloth tape',(1.24,.88,.32)),
                         ('PARIS_index',(1.62,.57,.51))):
        m = bpy.data.materials.get(name)
        if not m: continue
        nt = m.node_tree
        sock = nt.nodes['Principled BSDF'].inputs['Base Color']
        dye = nt.nodes.new('ShaderNodeVectorMath')
        dye.operation = 'MULTIPLY'
        dye.location = (-202,-680)
        dye.inputs[1].default_value = colour
        if sock.is_linked:
            nt.links.new(sock.links[0].from_socket,dye.inputs[0])
        else:
            dye.inputs[0].default_value = sock.default_value[:3]
        nt.links.new(dye.outputs[0],sock)


def _trim():
    # Brake against the camera move, cross zero on F155, then one
    # correction while the camera is almost planted. The engraved drum
    # is on this same spindle, read against a fixed brass index.
    pitch = bpy.data.objects.get('PARIS_Pitch')
    if pitch and pitch.animation_data and pitch.animation_data.action:
        for fc in base.action_curves(pitch.animation_data.action):
            if fc.data_path == 'rotation_euler' and fc.array_index == 0:
                zero = fc.evaluate(43)
                fc.keyframe_points.clear()
                for f,deg in ((-7,-2.98),(5,-2.34),(15,-1.44),(21,-1.93),
                              (29,-4.10),(32,-3.60),(37,-1.04),(41,-.086),
                              (43,0.),(47,.19),(51,.85),(57,3.53),
                              (61,4.29),(64,4.13),(73,2.08),(77,1.68),
                              (86,1.92),(95,2.06)):
                    k = fc.keyframe_points.insert(f,zero+math.radians(deg))
                    k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
                fc.update()

    # Seven frames behind the carriage, the hose develops a small change
    # in the radius of the bend. Keep its two ferrules seated at both ends.
    hose = bpy.data.objects.get('PARIS_Hose')
    keys = hose.data.shape_keys if hose and hose.type == 'MESH' else None
    if not keys or not keys.animation_data or not keys.animation_data.action:
        return
    slack = keys.key_blocks.get('Loaded bend')
    if slack:
        path = slack.path_from_id('value')
        for fc in base.action_curves(keys.animation_data.action):
            if fc.data_path == path:
                slack.slider_min = -1.65
                slack.slider_max = 1.65
                for p in fc.keyframe_points:
                    p.co_ui = (p.co.x, p.co.y*1.60)
                fc.update()

    # Free upper bight responds a little later than the rigid table.
    # The existing travel weights run along the arc, flat at both cuffs.
    import numpy as np
    n = len(hose.data.vertices)
    def coords(block):
        a = np.empty((n,3), dtype=np.float32)
        block.data.foreach_get('co',a.ravel())
        return a
    rest = coords(keys.reference_key)
    along = 1.-np.linalg.norm(coords(keys.key_blocks['Travel'])-rest,axis=1)/.012
    u = np.clip(along/.30,0.,1.)
    load = (u*(1-u)**4 / .08192).reshape(n,1)
    bend = hose.shape_key_add(name='S2 free bight',from_mix=False)
    bend.slider_min = -1.
    delta = np.array([.012,-.002,.006],dtype=np.float32)
    bend.data.foreach_set('co',(rest+load*delta).ravel())
    for f,w in ((-8,.35),(8,-.09),(28,-.87),(43,-.08),(60,1.),
                (72,.44),(88,-.55),(102,-.17)):
        bend.value = w
        bend.keyframe_insert('value',frame=f)


def _service_loop(sc):
    # A little slack between ties on the shoulder run, just off the lens.
    # Two cables of different stiffness under a cotton whipping.
    def cable(name, pts, r, material):
        crv = bpy.data.curves.new('S2_'+name, 'CURVE')
        crv.dimensions = '3D'
        crv.bevel_depth = r
        crv.bevel_resolution = 5
        crv.twist_mode = 'MINIMUM'
        spline = crv.splines.new('POLY')
        spline.points.add(len(pts)-1)
        for p,pt in zip(spline.points,pts):
            p.co = (*pt,1.)
        ob = bpy.data.objects.new(crv.name,crv)
        sc.collection.objects.link(ob)
        crv.materials.append(material)

    def span(t):
        a = Vector((35.222,.89,.914))
        b = Vector((35.31,.851,.57))
        c = Vector((35.637,.782,.636))
        d = Vector((35.787,.891,.914))
        s = 1.-t
        return s**3*a+3*t*s*s*b+3*s*t*t*c+t**3*d

    def plane(t):
        tangent = (span(t+.001)-span(t-.001)).normalized()
        out = Vector((0,1,0))
        v = tangent.cross(out).normalized()
        return v.cross(tangent), v

    def twin(t):
        u,v = plane(t)
        lay = 2.85*t-.45
        return span(t)+(.0106+.011*math.sin((t-.319)*4.6)**2)*(math.cos(lay)*v-math.sin(lay)*u)

    dark = base._mat('S2_Fibre', '#29272A', .05, .34)
    test = base._mat('S2_Vinyl', '#6C321E', .09, .4)
    braid = base._mat('S2_Wax', '#8B8174', 0., .58)
    cable('Cable', [span(i/110) for i in range(111)], .0064, dark)
    cable('Tracer', [twin(i/110) for i in range(111)], .0043, test)
    ties = []
    for i in range(153):
        angle = math.tau*i/36
        t = .312+.014*i/152
        u,v = plane(t)
        centre = span(t).lerp(twin(t), .407)
        lay = 2.85*t-.45
        d = math.cos(lay)*v-math.sin(lay)*u
        e = math.sin(lay)*v+math.cos(lay)*u
        ties.append(centre+(.01159*math.sin(angle))*d+(.00692*math.cos(angle))*e)
    cable('Lace',ties,.00097,braid)


def apply():
    sc = bpy.context.scene
    _trim()
    _operate(sc.camera)
    _balance(sc)
    _light_motion()
    _glass(sc)
    _colour()
    _service_loop(sc)
    # The air of the cabin in the loose things (hose, tag, spare lead).
    shot_s2_air.apply(sc)
    cap = sc.cycles.samples
    filmlook.quality(sc, 'medium')
    # Retain the full specular and transmission paths through the optics.
    # A single diffuse bounce suffices with the stronger reflected fill.
    sc.cycles.diffuse_bounces = 1
    sc.cycles.samples = cap
    filmlook.motion_blur(sc,shutter=.46)
    sc.frame_set(sc.frame_current)
