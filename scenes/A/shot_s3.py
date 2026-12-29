"""Animate the roof crew, cleaning cloth and contact with the fuselage for A.S3."""

from math import pi, radians, sin, cos

import bpy
import numpy as np
from mathutils import Vector

import base
import filmlook
import shot_s3_body
import shot_s3_hands
import shot_s3_heads
import shot_s3_kinematics
import shot_s3_weight


def _head(cam):
    # Look past the near shoulder. The first point anchors the lower left,
    # the fourth stays clear as the second cleaner pushes himself up.
    cam.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    lens = cam.data
    lens.animation_data_clear()
    lens.sensor_width = 36.
    lens.sensor_fit = 'HORIZONTAL'
    lens.lens = 75.5
    lens.shift_x = .001
    lens.shift_y = .027
    lens.dof.focus_object = None
    lens.dof.aperture_blades = 8
    filmlook.dof(cam, 'medium', fstop=5.6)

    # The crane is still travelling when we cut in. Settle on the late gust,
    # leaving a little movement through the cut to the hand.
    for frame in range(-1, 87):
        t = (frame - 1) / 83
        u = t * (1.06 + t * (.54 - .6 * t))
        eye = Vector((27.57 + .30*u, -5.16 - .12*u, 14.50 - 1.26*u))
        yaw = radians(59.528 - 1.756*u + .047*u*(1.-u))
        tilt = radians(-37.848 + 3.975*u - .31*u*(1.-u))
        # Slight give in the crane under the crosswind, within two pixels.
        yaw += .00017*sin(.077*frame + .65) + .000062*sin(.159*frame)
        tilt += .00014*sin(.101*frame + .2) - .000046*sin(.213*frame)
        cam.location = base.W(eye)
        cam.rotation_euler = (pi/2 + tilt, 0., base.YAW - yaw)
        cam.rotation_euler.rotate_axis('Z', radians(21.))
        axis = Vector((sin(yaw)*cos(tilt), cos(yaw)*cos(tilt), sin(tilt)))
        focus = Vector((35.89 - .49*u, 0., 6.71))
        lens.dof.focus_distance = (focus - eye).dot(axis)
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_euler', frame=frame)
        lens.keyframe_insert('dof.focus_distance', frame=frame)

    for owner in (cam, lens):
        for curve in owner.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'


def _return(label, source, aim, size, power, colour, *, spread=160.,
            specular=1., member=None, prefixes=()):
    """A local bounce. Light links keep the existing set in its collections."""
    scene = bpy.context.scene
    name = 'S3_' + label
    data = bpy.data.lights.new(name, 'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.energy, data.color = power, colour
    data.specular_factor = specular
    data.spread = radians(spread)
    data.volume_factor = 0.
    data.cycles.max_bounces = 1
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    ob.location = base.W(source)
    ob.rotation_euler = (base.W(aim) - ob.location).to_track_quat('-Z', 'Y').to_euler()
    if member or prefixes:
        receivers = bpy.data.collections.new(name + ' receivers')
        for part in scene.objects:
            if part.type in {'MESH', 'CURVE'} and (
                    (member and part.get('CREW_member') == member)
                    or part.name.startswith(prefixes)):
                receivers.objects.link(part)
        if receivers.objects:
            ob.light_linking.receiver_collection = receivers
        else:
            data.energy = 0.
    return ob


def _light():
    for name, factor in [('RAMP_LAMP_Crown', .68), ('LOOK_Reflected sky', .82),
                         ('LOOK_Breaking blue', .85)]:
        ob = bpy.data.objects.get(name)
        if ob and ob.type == 'LIGHT':
            ob.data.energy *= factor
    bpy.context.scene.view_settings.exposure -= .155

    # Keep the broad reflection subdued, and let the upper edge of the
    # reflector graze the working hand and cast a soft shadow under the boot.
    _return('Upper reflector', (37.15, -3.75, 7.78), (35.32, 0., 7.08),
            (1.42, .204), 7.96, (1., .525, .23), spread=22., specular=.015)
    _return('Warm enamel', (36.29, -.13, 7.47), base.CLOVER, (.75, .51),
            6.15, (1., .76, .49), prefixes=('TOUCH_',), specular=.57)
    # The Atlantic break seen along the far edges of the two cotton shirts.
    _return('Chalk', (35.75, 3.44, 8.05), (34.78, 0., 7.04),
            (2.4, .78), 70.5, (.57, .79, 1.), member='Chalk')
    _return('Celery', (40.65, 1.35, 7.93), (39.43, .1, 7.22),
            (2.5, .87), 29., (.61, .78, 1.), member='Celery')
    # Crisp cool-sky fill on Celery's 2-ply cotton muslin (keeps opaque bright white cotton
    # crests vs cool slate fold valleys across f01..f83 — zero peach film cast)
    _return('Muslin', (39.35, -1.35, 8.20), (40.12, -0.06, 6.84),
            (1.90, 1.05), 4.8, (.86, .93, 1.0), specular=.04,
            prefixes=('CREW_Spare', 'CREW_Curled', 'CREW_Thenar',
                      'CREW_Rig_SpareCloth', 'CREW_Rig_SpareHem',
                      'CREW_Rig_SpareLip', 'CREW_Rig_SpareFingers'))

    # Ease back the saturation of the Atlantic light only.
    world = bpy.context.scene.world
    if world and world.use_nodes:
        for node in world.node_tree.nodes:
            if node.type == 'HUE_SAT':
                node.inputs['Saturation'].default_value *= .8
            if node.type == 'BACKGROUND' and node.inputs[0].is_linked:
                source = node.inputs[0].links[0].from_socket
                mix = world.node_tree.nodes.new('ShaderNodeHueSaturation')
                mix.location = node.location - Vector((190., 55.))
                mix.inputs['Saturation'].default_value = .91
                world.node_tree.links.new(source, mix.inputs['Color'])
                world.node_tree.links.new(mix.outputs[0], node.inputs[0])

    # A ribbon of sky, almost parallel to the crown. The two ends are
    # at slightly different elevations so the return walks up the tube.
    sky = _return('Slit', (43.28, 3.353, 11.15), (43.28, 0., 6.59),
                  (16.2, .102), 11.4, (.48, .81, 1.),
                  prefixes=('JET_A.IR.', 'JET_A.QMC.Pane',
                            'JET_A.IAP.Pane', 'JET_A.LANL.Pane'))
    sky.rotation_euler.rotate_axis('Z', radians(1.17))


def _ease(t):
    a = np.clip(t, 0., 1.)
    return a*a*(3.-2.*a)


def _lapping():
    """Scant polishing compound round station two, in three broken swipes.
    Lay it on the actual chord of each roof sheet, clear of the seals. Carry
    the sprayed finish through the rubbed edges. No alpha or shadow sheet.
    """
    coll = bpy.data.collections.get('GLASS')
    shell = bpy.data.objects.get('JET_A.Monocoque')
    if not coll or not shell:
        return
    paint = shell.data.materials[0].copy()
    paint.name = 'GLASS_Buffed margin'
    tree = paint.node_tree
    for n in tree.nodes:
        if n.type == 'TEX_COORD' and n.object is None:
            n.object = shell
    bs = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    a = tree.nodes.new('ShaderNodeAttribute')
    a.attribute_name = 'lap'
    a.location = bs.location - Vector((780., -650.))
    for i, (key, tone) in enumerate([('Base Color', (.763, .71, .637, 1.)),
                                     ('Roughness', (.64, .64, .64, 1.)),
                                     ('Coat Roughness', (.455, .455, .455, 1.))]):
        slot = bs.inputs[key]
        mix = tree.nodes.new('ShaderNodeMixRGB')
        mix.location = bs.location - Vector((460., i*182. - 570.))
        mix.blend_type = 'MULTIPLY'
        tree.links.new(a.outputs['Fac'], mix.inputs[0])
        if slot.is_linked:
            tree.links.new(slot.links[0].from_socket, mix.inputs[1])
        else:
            val = slot.default_value
            mix.inputs[1].default_value = val if i == 0 else (val, val, val, 1.)
        mix.inputs[2].default_value = tone
        tree.links.new(mix.outputs[0], slot)
    rng = np.random.default_rng(1652)
    for j, (start, end, breadth, angle, peak) in enumerate((
            (-1.78, .44, .143, .074, .69), (.46, 2.53, .103, .178, .49),
            (2.68, 4.453, .106, -.066, .55))):
        m, n = 112, 64
        t, q = np.mgrid[0.:1.:complex(m), 0.:1.:complex(n)]
        phi = start + t*(end-start) + angle*(q-.5)
        radius = .148 + .008*np.sin(2*phi+1.3*j)**2 + q*breadth*(
                .94+.085*np.cos(2*phi-.6*j)) + .005*np.sin(3*phi+q)
        x = radius*np.cos(phi)
        y = radius*np.sin(phi)
        step = 2*pi/160.
        face = (np.floor(np.arcsin(y/base.RADIUS)/step)+.5)*step
        z = (base.RADIUS*cos(step*.5)-y*np.sin(face))/np.cos(face)
        z -= base.RADIUS-.000132
        coords = np.stack((x, y, z), axis=-1).reshape(-1, 3)
        r = q + .019*np.sin(6*t+2*j+q*3.)+.009*np.sin(17*t-q*4.)

        def pulse(mid, w):
            return np.exp(-((r-mid)/w)**2)

        streak = (.146+.086*np.sin(9*r+j)+.044*np.sin(42*r+3*t)
                  + .185*pulse(.67, .092)+.35*pulse(.694, .023)
                  + .25*pulse(.256, .034)+.4*pulse(.801, .009))
        streak *= .61+.29*np.sin(9*t+2*q+j)+.18*np.cos(23*t+5*q)
        streak += rng.normal(0., .023, (m, n))
        pressure = peak*np.clip(streak, 0., 1.)*_ease(t*7)*_ease((1-t)*6)
        pressure *= _ease(q*7)*_ease((1-q)*6)
        k = np.arange(m*n).reshape(m, n)[:-1, :-1].ravel()
        faces = np.stack((k, k+1, k+n+1, k+n), 1)
        name = 'GLASS_Wipe '+str(j+1)
        me = bpy.data.meshes.new(name)
        me.from_pydata(coords.tolist(), [], faces.tolist())
        me.materials.append(paint)
        me.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
        att = me.attributes.new('lap', 'FLOAT', 'POINT')
        att.data.foreach_set('value', pressure.astype('f').ravel())
        me.update()
        me.normals_split_custom_set_from_vertices(np.stack((
            x*0, y/base.RADIUS, np.sqrt(1-(y/base.RADIUS)**2)), 2).reshape(-1, 3).tolist())
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        ob.parent = bpy.data.objects['GLASS_Apron']
        ob.location = base.CLOVER
        ob.visible_shadow = False


def _poplin():
    """Refined fabric & skin shader polish (preserves crisp Chalk poplin warp stripes)."""
    for name in ('Chalk', 'Celery', 'Ink', 'Smoke', 'Burnish', 'Sun'):
        mat = bpy.data.materials.get('CREW_' + name)
        if not mat:
            continue
        nt = mat.node_tree
        bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        for node in nt.nodes:
            if node.type == 'BUMP':
                node.inputs['Distance'].default_value *= 1.25
            if node.type == 'TEX_NOISE' and 260. < node.inputs['Scale'].default_value < 330.:
                node.inputs['Scale'].default_value *= .68
            if node.type == 'MAP_RANGE' and abs(node.inputs['To Max'].default_value - 1.61) < .01:
                node.inputs['To Min'].default_value = .18
                node.inputs['To Max'].default_value = 1.85
        if name in {'Burnish', 'Sun'}:
            bs.inputs['Subsurface Weight'].default_value = .21
        if name != 'Chalk':
            continue
        # Crisp blue-grey warp stripe on Chalk's cotton poplin shirt (readable across folds)
        warp = next((n for n in nt.nodes if n.type == 'ATTRIBUTE' and n.attribute_name == 'CREW_Pattern'), None)
        if warp is None:
            continue

        def node(kind, x, y):
            n = nt.nodes.new('ShaderNode' + kind)
            n.location = (x, y)
            return n

        sep = node('SeparateXYZ', -900, -1200)
        nt.links.new(warp.outputs['Vector'], sep.inputs[0])
        angle = node('Math', -712, -1215)
        angle.operation = 'MULTIPLY'
        angle.inputs[1].default_value = 2 * pi * 13
        nt.links.new(sep.outputs[0], angle.inputs[0])
        wave = node('Math', -511, -1200)
        wave.operation = 'COSINE'
        nt.links.new(angle.outputs[0], wave.inputs[0])
        amount = node('MapRange', -313, -1205)
        amount.inputs['From Min'].default_value = .45
        nt.links.new(wave.outputs[0], amount.inputs[0])
        tint = node('MixRGB', -119, -1206)
        tint.blend_type = 'MULTIPLY'
        tint.inputs[2].default_value = (.66, .74, .79, 1.)
        nt.links.new(amount.outputs[0], tint.inputs[0])
        nt.links.new(bs.inputs['Base Color'].links[0].from_socket, tint.inputs[1])
        nt.links.new(tint.outputs[0], bs.inputs['Base Color'])


def _wax():
    # Work into the materials' own packed pressure and finish maps.
    for wing in (False, True):
        img = bpy.data.images.get('Finish · ' + ('Service walk' if wing else 'Pressure skin'))
        if not img:
            continue
        x0, y0, sx, sy = (28., 1.17, 17., 6.) if wing else (-.5, -4.53, 48., 6.48)
        w, h = img.size
        pixels = np.empty((h, w, 4), np.float32)
        img.pixels.foreach_get(pixels.ravel())
        x = x0 + (np.arange(w, dtype='f') + .5) * sx / w
        y = y0 + (np.arange(h, dtype='f') + .5) * sy / h
        i, j = np.searchsorted(x, [31.4, 43.8])
        k, l = np.searchsorted(y, ([1.18, 6.8] if wing else [-1.55, 1.38]))
        area = pixels[k:l, i:j, :3]
        weight = _ease(np.minimum(x[i:j] - 31.4, 43.8 - x[i:j]) / .89)[None, :]
        weight = weight * _ease(np.minimum(y[k:l] - y[k], y[l - 1] - y[k:l]) / .43)[:, None]
        area += (area - .5) * weight[:, :, None] * (.46 if wing else .83, .33, .17)
        if not wing:
            rng = np.random.default_rng(1973)

            def arc(s, t, r, span, offset, width, depth):
                a, b = np.searchsorted(x, [s - r - .17, s + r + .17])
                c, d = np.searchsorted(y, [t - r - .17, t + r + .17])
                u, v = x[None, a:b] - s, y[c:d, None] - t
                theta = np.arctan2(v, u) - offset
                theta = (theta + pi) % (2 * pi) - pi
                radial = np.hypot(u, v) - r + .003 * np.sin(theta * 8.) + .007 * theta
                smear = .29 * np.exp(-(radial / width) ** 2)
                for count in range(7):
                    strand = rng.normal(0., width * .59)
                    strand += .004 * np.cos(theta * 4. + count)
                    smear += rng.uniform(.10, .46) * np.exp(-((radial - strand) / rng.uniform(.005, .012)) ** 2)
                amount = np.exp(-(theta / span) ** 2) * smear * depth
                amount *= np.clip(rng.normal(.86, .32, amount.shape), .11, 1.62)
                pixels[c:d, a:b, 0] -= amount
                pixels[c:d, a:b, 1] -= amount * .91

            for params in ((35.62, -.06, .31, .58, -.75, .054, .194),
                           (35.62, -.03, .37, .36, -.97, .023, .123),
                           (35.045, .055, .403, .26, -1.263, .036, .14),
                           (37.12, -.036, .39, .65, -1.44, .062, .081),
                           (36.18, -.096, .308, .71, .43, .063, .103),
                           (36.97, -.311, .477, .48, 1.23, .061, .08),
                           (38.03, .056, .29, .6, -2.11, .044, .16),
                           (38.29, -.188, .082, .64, -.653, .021, .217),
                           (39.82, -.21, .239, .87, -.75, .053, .158),
                           (40.21, .08, .219, .48, .05, .044, .11),
                           (34.28, -.20, .109, .63, -1.22, .023, .23),
                           (33.02, -.03, .229, 1.26, .53, .038, .119)):
                arc(*params)
        img.pixels.foreach_set(np.clip(pixels, 0., 1.).ravel())
        img.update()
        img.pack()


def _hands():
    # Warm, weathered backs of hands, with colour variation surviving medium-shot scale.
    for name, scale in (('TOUCH_Sun and wind', .127), ('CREW_Burnish', 135.), ('CREW_Sun', 129.)):
        m = bpy.data.materials.get(name)
        if not m:
            continue
        nt = m.node_tree
        bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        v = next((n for n in nt.nodes if n.type == 'ATTRIBUTE' and n.attribute_name in ('rest', 'CREW_Rest')), None)
        if v is None:
            continue
        noise = nt.nodes.new('ShaderNodeTexNoise')
        noise.location = bs.location - Vector((840, 965))
        noise.inputs['Scale'].default_value = scale
        noise.inputs['Detail'].default_value = 2.
        nt.links.new(v.outputs['Vector'], noise.inputs[0])
        mask = nt.nodes.new('ShaderNodeMapRange')
        mask.location = bs.location - Vector((618, 965))
        mask.inputs['From Min'].default_value = .472
        mask.inputs['From Max'].default_value = .747
        nt.links.new(noise.outputs[0], mask.inputs[0])
        mix = nt.nodes.new('ShaderNodeMixRGB')
        mix.blend_type = 'MULTIPLY'
        mix.location = bs.location - Vector((320, 965))
        nt.links.new(mask.outputs[0], mix.inputs[0])
        nt.links.new(bs.inputs['Base Color'].links[0].from_socket, mix.inputs[1])
        mix.inputs[2].default_value = (.754, .641, .592, 1.)
        nt.links.new(mix.outputs[0], bs.inputs['Base Color'])


def apply():
    sc = bpy.context.scene
    _head(sc.camera)
    shot_s3_kinematics.clear_cache()
    # Build the crew before linking the three lights in _light().
    shot_s3_heads.apply()
    shot_s3_body.apply()
    shot_s3_hands.apply()
    _light()
    _lapping()
    _poplin()
    _wax()
    _hands()
    shot_s3_weight.apply()
    shot_s3_kinematics.clear_cache()
    cap = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.029)
    sc.cycles.samples = cap
    filmlook.motion_blur(sc, shutter=.5)
    sc.render.compositor_device = 'CPU'
    sc.frame_set(sc.frame_current)
