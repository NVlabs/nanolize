"""S1. Pilot's side of Panel 4, on the red wrist and the green glass.

Camera, lamp trims and the throttle change live entirely in LM coordinates.
Time on this shot is already time on I. All units are metres and radians
except the marked degree values and the lens and gate in millimetres.
"""
import math

import bpy
import numpy as np
from mathutils import Quaternion, Vector

import filmlook


# Endpoints on frames 1 and 123. The short track keeps travelling under
# both edits. Only the very end of the sight line tips toward the brow.
EYE_IN = Vector((-.354, -1.425, 4.825))
EYE_OUT = Vector((-.352, -1.237, 4.875))
AIM_IN = Vector((.157, -1.731, 4.529))
AIM_OUT = Vector((.143, -1.727, 4.554))
GLASS = Vector((-.0403, -1.8115, 4.5733))
THROTTLE = 54


def _curves(data):
    ad = getattr(data, 'animation_data', None)
    return ad.action.fcurves if ad and ad.action else ()


def _high_gate():
    """Stay on the first P64 sample. Compress the next interval on the cut.

    Restore every segment at I124, including ones whose identical neighbours
    were dropped by the display builder. The handles resume the running code.
    """
    panel = bpy.data.objects.get('DSKY_D.Guidance')
    if not panel:
        return
    for o in panel.children_recursive:
        if not o.get('cell', '').startswith('R'):
            continue
        for fc in _curves(o):
            if fc.data_path not in ('hide_render', 'hide_viewport'):
                continue
            gate, resume = fc.evaluate(89), fc.evaluate(124)
            for k in fc.keyframe_points:
                if 89 < k.co.x < 124:
                    k.co.y = gate
            if gate != resume:
                fc.keyframe_points.insert(124, resume).interpolation = 'CONSTANT'
            fc.update()

    # Keep the 30-frame caution and the original two pools of light under
    # its diffuser. Only the second 1202 has to read from this far away.
    lamp = bpy.data.materials.get('DSKY_EMIT_PROG')
    if lamp:
        for fc in _curves(lamp.node_tree):
            for k in fc.keyframe_points:
                if 19 <= k.co.x < 49:
                    k.co.y *= 2.
            fc.update()


def _bracket(frame):
    """Residual thrust vibration in the mount. One small damped release."""
    h = frame - THROTTLE
    load = .24 + .76 / (1. + math.exp((h - 2.) / 1.75))
    d = max(0., h)
    pitch = .00017 * load * math.sin(frame * 1.573 + .22 * math.cos(frame * .38))
    pitch -= .00125 * math.exp(-.15 * d) * math.sin(d * .49)
    yaw = load * (.00011 * math.sin(frame * .79) + .00013 * math.cos(frame * 1.991))
    return Quaternion((1, 0, 0), pitch) @ Quaternion((0, 1, 0), yaw)


def _camera(scene):
    camera = scene.camera
    data = camera.data
    camera.animation_data_clear()
    data.animation_data_clear()
    camera.rotation_mode = 'QUATERNION'
    data.lens = 34.5
    data.sensor_width = 36.
    data.sensor_fit = 'HORIZONTAL'
    data.dof.focus_object = None
    data.dof.aperture_blades = 9
    # The engraved keys sit a few cm closer than the red wrist. Keep
    # both, but let the brow controls and the foot of the casting go soft.
    filmlook.dof(camera, 'close', fstop=11.)

    for frame in range(-8, 133):
        u = (frame - 1) / 122.
        t = .38*u + .62*u*u*(3 - 2*u)
        eye = EYE_IN.lerp(EYE_OUT, t)
        # Let the panel rise a little through the warning. Allow the light
        # at the lower jamb into frame only after the crew sees the result.
        sight = AIM_IN.lerp(AIM_OUT, .32*t + .68*t*t)
        roll = math.radians(-17.7 + .8*t)
        q = (sight - eye).to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), roll)
        q = q @ _bracket(frame)
        camera.location = eye
        camera.rotation_quaternion = q
        camera.keyframe_insert('location', frame=frame)
        camera.keyframe_insert('rotation_quaternion', frame=frame)

        # Briefly favour the knuckles on release. The seven-segment
        # display stays legible. Return to the glass before high gate.
        bias = .014 + .056 * math.exp(-((frame - 61)/12.)**2)
        data.dof.focus_distance = (GLASS - eye).dot(q @ Vector((0, 0, -1))) + bias
        data.dof.keyframe_insert('focus_distance', frame=frame)

    for obj in (camera, data):
        for curve in _curves(obj):
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
            curve.update()


# Preserve LOOK's changing exposure on each window return. Only trim the
# steady wattage and colour of the lights that reach this corner.
TRIMS = {
    'CDR':       (.68, (1., .86, .76)),
    'Starboard': (.62, (.82, .98, 1.)),
    'Port':      (.76, (.88, .96, 1.)),
    'Chest':     (.93, (.89, .93, 1.)),
    'LMP':       (.51, None),
    'Shoulder':  (.86, None),
    'Liner':     (.91, None),
}

# Reflected patches. The two edge returns on the panel's lip are narrow
# enough to distinguish neighbouring rolls of the black pressure glove.
# Name, position, aim, ellipse, beam in degrees, watts, linear colour.
BOUNCES = (
    ('Sill', (.198, -1.765, 4.79), (.317, -1.72, 4.608),
     (.126, .035), 60, .010, (.58, .75, 1.)),
    ('Wrist', (.28, -1.345, 4.885), (.279, -1.545, 4.593),
     (.13, .04), 54, .010, (.97, .83, .68)),
    ('Suit', (.014, -1.538, 4.635), (-.117, -1.650, 4.527),
     (.086, .034), 49, .0062, (.92, .956, 1.)),
    ('Lip', (.366, -1.796, 4.718), (.316, -1.717, 4.597),
     (.105, .016), 79, .010, (1., .735, .51)),
    # Narrow return from the jamb across the loom and its elbow.
    ('Jamb', (.216, -1.620, 4.724), (.244, -1.806, 4.552),
     (.085, .013), 49, .008, (1., .68, .395)),
    # Light reflected off the pilot's suit into the lower recess.
    ('Rebound', (-.182, -1.469, 4.498), (.26, -1.70, 4.46),
     (.174, .126), 52, .010, (.68, .84, 1.)),
)


def _lamps(scene):
    for name, (gain, tint) in TRIMS.items():
        lamp = bpy.data.lights.get('LOOK_' + name)
        if lamp:
            lamp.energy *= gain
            if tint:
                lamp.color = tuple(x*y for x, y in zip(tint, lamp.color))

    for name, pos, target, size, spread, watts, color in BOUNCES:
        source = bpy.data.lights.new('S1_' + name, type='AREA')
        obj = bpy.data.objects.new(source.name, source)
        scene.collection.objects.link(obj)
        obj.location = pos
        axis = Vector(target) - Vector(pos)
        obj.rotation_euler = axis.to_track_quat('-Z', 'Y').to_euler()
        source.shape = 'ELLIPSE'
        source.size, source.size_y = size
        source.spread = math.radians(spread)
        source.energy = watts
        source.color = color
        source.cycles.max_bounces = 1


def _rubber():
    """Keep the factory ribs and stress patterns, break up the long
    white bands from the brow and reduce the close green reflection."""
    for prefix in ('PILOT_G.', 'QUERY_G.'):
        reaching = prefix == 'QUERY_G.'
        for material in ('Ribbed rubber', 'Hand bladder'):
            mat = bpy.data.materials.get(prefix + material)
            if not mat:
                continue
            tree = mat.node_tree
            p = tree.nodes.get('Principled BSDF')
            p.inputs['Metallic'].default_value = 0.
            p.inputs['Specular IOR Level'].default_value = .32 if reaching else .51
            # A single rubber surface. Retain the original varied
            # roughness from chalk, abrasive wear and mould pressure.
            for slot, value in (('Coat Weight', 0.), ('Sheen Weight', .15 if reaching else .055)):
                s = p.inputs[slot]
                for link in list(s.links):
                    tree.links.remove(link)
                s.default_value = value
            s = p.inputs['Roughness']
            if s.is_linked:
                diff = tree.nodes.new('ShaderNodeMath')
                diff.operation = 'MULTIPLY_ADD'
                diff.location = p.location + Vector((-182., -220.))
                diff.inputs[1].default_value = 1.20
                diff.inputs[2].default_value = .115 if reaching else .006
                tree.links.new(s.links[0].from_socket, diff.inputs[0])
                tree.links.new(diff.outputs[0], s)
            if not reaching:
                # The fine ribs in the reference run across the fingers.
                # Give them 1.08 mm pitch and a little more relief in the
                # gaps. Reduce the chalking on the rounded shoulders.
                for node in tree.nodes:
                    if node.type == 'ATTRIBUTE' and node.attribute_name == 'Arc':
                        for link in node.outputs['Fac'].links:
                            link.to_node.inputs[1].default_value = math.tau/1.08
                    if node.type == 'BUMP' and node.outputs[0].is_linked:
                        node.inputs['Distance'].default_value = .000104
                base = p.inputs['Base Color']
                gain = tree.nodes.new('ShaderNodeVectorMath')
                gain.operation = 'SCALE'
                gain.location = p.location + Vector((-190., 230.))
                gain.inputs['Scale'].default_value = .66
                tree.links.new(base.links[0].from_socket, gain.inputs[0])
                tree.links.new(gain.outputs[0], base)


def _folds():
    """A small doubled pucker behind each raised joint. The fingers are
    lofts with arc length in mm. Restrict changes to the exposed back,
    away from the grip, webs, stitching and the pads fitted to the ACA.
    """
    from region_pilot import DIGITS, FINGER_GRID
    rows, n = FINGER_GRID
    a = np.arange(n)[None, :] * math.tau/n
    mask = np.maximum(0., (np.sin(a)-.25)/.75)**1.4
    for j, digit in enumerate(DIGITS):
        joint = bpy.data.objects.get('PILOT_G.' + digit)
        if not joint:
            continue
        mesh = next(o.data for o in joint.children if o.type == 'MESH')
        arc = np.empty((rows,n), dtype='f')
        mesh.attributes['Arc'].data.foreach_get('value', arc.ravel())
        basis = np.empty((rows,n,3), dtype='f')
        mesh.vertices.foreach_get('co', basis.ravel())
        r = basis - np.mean(basis, axis=1, keepdims=True)
        r /= np.maximum(np.linalg.norm(r,axis=2,keepdims=True),1.e-7)
        joints = ((53,89),(57,94),(54,88),(50,86))[j]
        delta = np.zeros_like(arc)
        for i, row in enumerate(joints):
            x = arc - arc[row, n//4] + (2.6,-1.4,3.2,-2.7)[j]*np.cos(a+i*.42)
            d = x + (10.5,8.1,9.4,7.6)[j] + .86*np.sin(2*a+.9*j)
            amount = (1., .68, .89, 1.07)[j] * (1.-.19*i)
            delta += amount * (.57*np.exp(-((d+1.8)/1.66)**2)
                              - .77*np.exp(-(d/1.28)**2)
                              - .48*np.exp(-((d+4.)/1.42)**2)
                              + .42*np.exp(-((x-1.)/4.5)**2))
        # Every shape rides the same seam. Let the extra fold flatten
        # slightly as the rest of the glove tightens around the shaft.
        shift = r * (.00135*mask*delta)[:,:,None]
        for block in mesh.shape_keys.key_blocks:
            pts = np.empty_like(basis)
            block.data.foreach_get('co', pts.ravel())
            pts += shift*(.60 if block.name=='Compression' else 1.)
            block.data.foreach_set('co', pts.ravel())
        mesh.vertices.foreach_set('co', np.asarray(basis+shift,dtype='f').ravel())
        mesh.update()


def _approach():
    """Let the audience see the index hesitate and then leave the key.
    Stretch free travel only. The ENTR spring and all pad corrections
    keep their original subframes through the strike at I38.
    """
    target = bpy.data.objects.get('QUERY_G.Touch')
    if not target:
        return
    # Swing the forearm around the key normal, leaving the contact
    # centre and the depth of the strike alone. The normal of the
    # panel is local Y. Turn back during the invisible recovery.
    for fc in _curves(target):
        if fc.data_path == 'rotation_euler' and fc.array_index == 1:
            fc.keyframe_points[0].co.y = math.radians(16.)
            fc.keyframe_points.insert(55., 0.)
            fc.update()
    for obj in [target, *target.children_recursive]:
        for curve in _curves(obj):
            for k in curve.keyframe_points:
                d = k.co.x-38.
                if 2.75 < abs(d) < 19.:
                    t = min((abs(d)-2.75)/4.5, (19.-abs(d))/11.75)
                    lag = math.copysign(5.6*t*t*(3.-2.*t),d)
                    k.co.x += lag
                # Lead in from just to the right of the key. This lets
                # the tip clear the RSET legend while the answer appears.
                if obj == target and curve.data_path == 'location':
                    distance = abs(k.co.x-38.)
                    if 2.75 < distance < 17.:
                        t = min((distance-2.75)/3., (17.-distance)/11.25)
                        k.co.y += (.026,0.,.037)[curve.array_index]*t*t*(3.-2.*t)
            curve.update()


def _casting():
    """Scuffs on the inboard face. Position one wear map in the stand's
    YZ plane, with the origin at the bellows. Dimensions in mm.
    """
    stand = bpy.data.objects.get('PILOT_C.Stand')
    if not stand:
        return
    from region_pilot_finish import Shader
    h,w = 600,800
    z,y = np.ogrid[-120.:0.:h*1j, -80.:80.:w*1j]
    rng = np.random.default_rng(19690720)
    def grain(n):
        ry,rx = np.mgrid[0:h,0:w]/n
        iy,ix = ry.astype(int),rx.astype(int)
        a,b = ry-iy,rx-ix
        field = rng.normal(size=(h//n+2,w//n+2))
        return ((field[iy,ix]*(1.-b)+field[iy,ix+1]*b)*(1.-a)
               +(field[iy+1,ix]*(1.-b)+field[iy+1,ix+1]*b)*a)

    grit = grain(1)*.41 + grain(4)*.56 + grain(11)*.36
    # The cover has come off twice. Unequal witness arcs around the
    # screws, including the short run-out from one slipped screwdriver.
    edge = np.minimum(28.25-abs(y-20.), 20.8-abs(z+60.))
    rubbed = np.exp(-((edge-.38)/.96)**2)*np.clip(.46+grit,0,1)
    wear = rubbed*.52
    def streak(y0,z0,y1,z1,width):
        dy,dz = y1-y0,z1-z0
        t = np.clip(((y-y0)*dy+(z-z0)*dz)/(dy*dy+dz*dz),0,1)
        d2 = (y-y0-t*dy)**2+(z-z0-t*dz)**2
        return np.exp(-d2/width**2)*np.clip(.72+grit,0,1)
    for v,d in ((42.7,-45.1),(-2.68,-75.36)):
        r = np.hypot(y-v,z-d)
        wear += np.exp(-((r-3.8)/.51)**2)*np.clip(.54+grit,0,1)
    wear += streak(40,-48,34,-54,.29)*.85
    wear += streak(39,-49,36,-52.5,.20)*.55
    # Scattered dings on the radius beneath the lid and a sleeve rub
    # at the projecting corner. The flat central field stays quiet.
    wear += streak(68,-27,-21,-27.4,.49)*.28
    wear += streak(71.2,-35,71.8,-70,.84)*.77
    wear += streak(69.4,-44,70.9,-52,.38)*.67
    wear += streak(71.4,-81,70.8,-88,.71)*.58
    wear += streak(47,-91,54,-85,.29)*.46
    wear += streak(47,-92,50,-90,.24)*.38
    wear += streak(-11,-58,-11,-61,.70)*.65
    patina = .066*grain(36)+.025*grit+.031*grain(9)
    atlas = bpy.data.images.new('S1_Enamel wear',width=w,height=h,alpha=False)
    atlas.colorspace_settings.name = 'Non-Color'
    pixels = np.ones((h,w,4),dtype='f')
    pixels[:,:,0] = np.clip(wear,0,1)
    pixels[:,:,1] = np.clip(.5+patina,0,1)
    atlas.pixels.foreach_set(pixels.ravel())
    atlas.pack()
    for tag in ('Controller','Access cover'):
        obj = bpy.data.objects['PILOT_C.' + tag]
        mat = obj.active_material.copy()
        mat.name = 'S1_' + tag
        obj.active_material = mat
        s = Shader(mat)
        position = s.new('TexCoord',-1400,160)
        position.object = stand
        axes = s.new('SeparateXYZ',-1210,160)
        s.feed(position.outputs['Object'],axes.inputs[0])
        uv = s.new('CombineXYZ',-709,153)
        for j, span in enumerate((.16,.12)):
            s.feed(s.math('MULTIPLY_ADD',axes.outputs[j+1],1./span,(.5,1.)[j]),uv.inputs[j])
        tex = s.new('TexImage',-486,180)
        tex.image = atlas
        s.feed(uv.outputs[0],tex.inputs[0])
        mask = s.new('SeparateXYZ',-180,195)
        s.feed(tex.outputs[0],mask.inputs[0])
        chip,smudge = mask.outputs[:2]
        paint = s.bs.inputs['Base Color']
        base = paint.links[0].from_socket if paint.is_linked else tuple(paint.default_value[:3])
        shaded = s.new('VectorMath',-185,-48)
        shaded.operation = 'SCALE'
        s.feed(base,shaded.inputs[0])
        s.feed(s.math('MULTIPLY_ADD',smudge,1.84,.08),shaded.inputs['Scale'])
        s.put('Base Color',s.mix(chip,shaded.outputs[0],'B7B5A4'))


# Pitch, roll and twist in degrees. The shared glove rides the ACA pivot.
# Reweight the existing recoil over six frames without moving any fingertip
# separately. The gaiter and the inverse bend at the elbow use 5° keys.
LOAD = {
    -8: (-.119, .046, -.038),
    48: (.66, -.48, .27),
    53: (1.10, -.66, .48),
    59: (-.61, .19, -.28),
    64: (.115, .05, .04),
}


def _release():
    pivot = bpy.data.objects.get('PILOT_C.ACA')
    if not pivot:
        return
    for curve in _curves(pivot):
        if curve.data_path == 'rotation_euler':
            for k in curve.keyframe_points:
                if k.co.x in LOAD:
                    k.co.y = math.radians(LOAD[k.co.x][curve.array_index])
            curve.update()

    for sk in bpy.data.shape_keys:
        if not sk.name.startswith('PILOT_'):
            continue
        for i, name in enumerate(('Pitch', 'Roll', 'Yaw')):
            block = sk.key_blocks.get(name)
            if not block:
                continue
            for curve in _curves(sk):
                if curve.data_path == block.path_from_id('value'):
                    for k in curve.keyframe_points:
                        if k.co.x in LOAD:
                            k.co.y = LOAD[k.co.x][i]/5.
                    curve.update()

    # A short counterturn of the red half of the disconnect. The cloth,
    # seams and folds retain the builder's separate release and delay.
    race = bpy.data.objects.get('PILOT_G.Glove race')
    for curve in _curves(race):
        if curve.data_path == 'rotation_euler' and curve.array_index == 1:
            for k in curve.keyframe_points:
                if 45 <= k.co.x <= 70:
                    k.co.y *= 1.47
            curve.update()


def apply():
    scene = bpy.context.scene
    _high_gate()
    _rubber()
    _folds()
    _approach()
    _casting()
    _release()
    _camera(scene)
    _lamps(scene)
    samples = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=.034)
    scene.cycles.samples = samples
    filmlook.motion_blur(scene, .5)
    scene.frame_set(scene.frame_current)
