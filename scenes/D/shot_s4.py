"""A sliver of black • the pilot, the socket, and the world below them.

S4, a profile in the moving frame of the upper stage. Fall past the
receiving plane to see the pilot disappear behind the near side.
"""
import bpy
from math import sin, exp
from mathutils import Vector, Quaternion
import base
import filmlook
import shared


FIRST, LAST = -8, 80
CROSSING = 19
LENS = 73.
STOP = 5.0


def framing(f):
    # Cut a three-second stretch from a longer drift. Follow
    # only part of the axial travel so both halves of the joint move.
    u = (f - 1) / 70.
    az = -39.15 - .94*u
    radius = 5.38 - .40*u
    height = .175 - .255*u - .088*u**3
    eye = base.polar(radius, az, height)
    aim = base.polar(.119 + .024*u, az + 90, .381 - .031*u)
    attitude = base.view(eye, aim, 29.5 + .21*u)
    mark = base.polar(.129, az, .097)
    depth = (mark - eye).dot((aim - eye).normalized())
    return eye, attitude, depth


def camera(cam):
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'QUATERNION'
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = LENS
    data.clip_start, data.clip_end = .005, 1.e9
    data.shift_x = data.shift_y = 0.
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    for frame in range(FIRST, LAST + 1):
        p, q, distance = framing(frame)
        base.keypose(cam, frame, p, q)
        data.dof.focus_distance = distance
        data.keyframe_insert('dof.focus_distance', frame=frame)
    base.linear(cam)
    base.linear(data)
    filmlook.dof(cam, 'medium', fstop=STOP)


def curves(obj, name):
    ad = obj.animation_data
    if ad and ad.action:
        return sorted((c for c in ad.action.fcurves if c.data_path == name),
                      key=lambda c: c.array_index)
    return []


def approach():
    # Drift across the sightline, then correct. Work perpendicular
    # to the closing velocity at the root, keeping the whole tripod rigid.
    cs = bpy.data.objects.get('SERVICE_CSM.Root')
    side = base.polar(1., 50., 0.)
    if cs is not None:
        loc = curves(cs, 'location')
        for c in loc[:2]:
            for k in c.keyframe_points:
                f = k.co.x
                entry = -.090 * (1 - base.ease((f + 18.) / 57.))
                check = .015 * exp(-((f-30.) / 14.)**2)
                settle = -.013 * exp(-((f-52.) / 12.)**2)
                k.co.y += side[c.array_index]*(entry + check + settle)
            c.update()
        # A small residual roll about Columbia's own axis. Local +Z
        # points back at the drogue. The pilot's apex stays on its track
        # while the reflection moves across the foil strips.
        qcs = curves(cs, 'rotation_quaternion')
        if len(qcs) == 4:
            for keys in zip(*(c.keyframe_points for c in qcs)):
                f = keys[0].co.x
                if f > 71:
                    break
                q = Quaternion([k.co.y for k in keys])
                q = q @ base.rz(-1.18 + 1.49*(f-1)/70.)
                for k, v in zip(keys, q):
                    k.co.y = v
            for c in qcs:
                c.update()
    # Carry the last approach velocity through the edit handles,
    # past the end of base.csm_pose's take.
    for objname in ('SERVICE_CSM.Root', 'EARTH_Atlas.Earth'):
        obj = bpy.data.objects.get(objname)
        if obj is None:
            continue
        for channel in ('location', 'rotation_quaternion'):
            for curve in curves(obj, channel):
                curve.extrapolation = 'LINEAR'
                if objname == 'SERVICE_CSM.Root':
                    start = curve.evaluate(71)
                    speed = start - curve.evaluate(70)
                    for f in range(72, LAST + 1):
                        curve.keyframe_points.insert(f, start + (f-71)*speed,
                                                     options={'FAST'}).interpolation = 'LINEAR'
                    curve.update()


def glint():
    # Use the one existing torn corner. Re-aim its inertial track at the
    # open interval between lips, and rotate its whole free tumble by the
    # change of specular half-vector. Keep the original torque-free spin.
    chip = bpy.data.objects.get('LIFE_Free.Crossing')
    if chip is None:
        return
    pcs = curves(chip, 'location')
    qcs = curves(chip, 'rotation_quaternion')
    if len(pcs) != 3 or len(qcs) != 4 or len(qcs[0].keyframe_points) < 2:
        return
    eye = framing(CROSSING)[0]
    sun = Vector(base.SUN_DIR)
    bpy.context.scene.frame_set(CROSSING)
    probe = bpy.data.objects.get('PROBE_CSM.Probe')
    if probe is None:
        return
    aim = probe.matrix_world @ Vector((0., 0., shared.CSM_PROBE_EXTENSION))
    radius = eye.xy.length
    # At a grazing angle the far rim bounds the black slot.
    rim = eye.z * (.512 + aim.xy.dot(eye.xy.normalized())) / (radius + .512)
    aim.z = (aim.z + rim)*.5
    point = aim.lerp(eye, .265)
    halfway = (sun + (eye - point).normalized()).normalized()
    old = Quaternion([c.evaluate(CROSSING) for c in qcs]).normalized()
    flash = halfway.to_track_quat('Z', 'Y') @ base.rz(-24.) @ base.ry(3.07)
    delta = flash @ old.inverted()
    chip.scale = (1.87,)*3
    # The folded face still flashes only once. On either side a torn
    # backing scatters light over a larger solid angle.
    for mat in chip.data.materials:
        if mat.name.endswith(('Bared backing', 'Sheared margin')):
            bsdf = mat.node_tree.nodes.get('Principled BSDF')
            bsdf.inputs['Metallic'].default_value = .51
    vel = Vector((-eye.y, eye.x, 0)).normalized() * .282
    vel.z = -.035
    frames = [k.co.x for k in qcs[0].keyframe_points]
    rotations = [delta @ Quaternion([c.evaluate(f) for c in qcs]) for f in frames]
    for i,c in enumerate(pcs):
        for k in c.keyframe_points:
            k.co.y = point[i] + vel[i]*(k.co.x - CROSSING)/24.
        c.extrapolation = 'LINEAR'
        c.update()
    for i,c in enumerate(qcs):
        for k,q in zip(c.keyframe_points, rotations):
            k.co.y = q[i]
        c.update()
    spin = rotations[1] @ rotations[0].inverted()
    for f in range(FIRST, int(frames[0])):
        q = Quaternion(spin.axis, spin.angle*(f-frames[0])/(frames[1]-frames[0]))
        q = q @ rotations[0]
        for i,c in enumerate(qcs):
            c.keyframe_points.insert(f,q[i]).interpolation = 'LINEAR'


def finish(scene):
    # Keep the applied strips and the real reflected environment. The
    # film has slight compression wrinkles across as well as down the roll.
    film = bpy.data.materials.get('MIRROR_CM.SiO over aluminised film')
    if film:
        nt = film.node_tree
        nodes = nt.nodes
        coords = nodes.get('Texture Coordinate')
        tooth = nodes.get('Noise Texture')
        bump = nodes.get('Bump')
        if coords and tooth and bump:
            nt.links.new(coords.outputs['Object'], tooth.inputs['Vector'])
            tooth.inputs['Scale'].default_value = 32.
            tooth.inputs['Detail'].default_value = 1.48
            bump.inputs['Distance'].default_value = .00109
        for n in nodes:
            if n.label == 'Alloy' and n.type == 'VECT_MATH':
                n.inputs[1].default_value = (.754, .987, 1.27)
            if n.label == 'Roughness' and n.type == 'MATH':
                n.inputs[1].default_value = .72

    # Each roll has one coverage value. Vary the scattering by stock
    # so both the pressed film and the narrow lap share the variation.
    for ob in bpy.data.objects:
        if not ob.name.startswith('MIRROR_CSM.Kapton strips'):
            continue
        me = ob.data
        cover = me.attributes.get('MIRROR_coverage')
        if not cover:
            continue
        for patch in cover.data:
            v = patch.value
            patch.value = v + .0065*sin(3750*v) + .003*sin(1843*v)
    edge = bpy.data.materials.get('MIRROR_CM.Exposed tape selvage')
    if edge:
        nt = edge.node_tree
        metal = nt.nodes['Principled BSDF'].inputs['Metallic']
        ct = nt.nodes.new('ShaderNodeAttribute')
        ct.attribute_name = 'MIRROR_coverage'
        ct.location = (-457,580)
        # Spare tabs and the access plate have no layup weights.
        keep = nt.nodes.new('ShaderNodeMath')
        keep.operation = 'MAXIMUM'
        keep.inputs[1].default_value = metal.default_value
        keep.location = (-255,580)
        nt.links.new(ct.outputs['Fac'], keep.inputs[0])
        nt.links.new(keep.outputs[0], metal)
    # A more diffuse oxide scatters some of the planet light across the
    # two cheeks of the clevis. Use the same finish on all three arms.
    for stock, level in [('Cold worked slot',.64),('Drawn | cold temper',.68),
                         ('Clevis | case-hardened race',.75)]:
        mat = bpy.data.materials.get('PROBE_CSM.' + stock)
        if mat:
            mat.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = level

    # Develop a little farther into the blue return on the lower strut.
    if scene.use_nodes:
        nodes = scene.node_tree.nodes
        speed = nodes.get('FILM_stock_Speed')
        if speed:
            speed.inputs[0].default_value = .0224
        glow = nodes.get('FILM_lens_halation')
        if glow:
            glow.inputs['Threshold'].default_value = .74
            glow.inputs['Strength'].default_value = .412


def apply():
    scene = bpy.context.scene
    camera(scene.camera)
    approach()
    glint()
    finish(scene)
    scene.view_settings.exposure -= .04
    cap = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=.032)
    scene.cycles.samples = cap
    # Let clear sky and plain sheets finish one sampling interval sooner.
    scene.cycles.adaptive_min_samples = 24
    # No window sightlines in profile. Keep three reflective bounces
    # for the multiple returns from the foil and the two collars.
    scene.cycles.max_bounces = 5
    scene.cycles.glossy_bounces = 3
    scene.cycles.diffuse_bounces = 2
    filmlook.motion_blur(scene, .5)
    scene.frame_set(1)
