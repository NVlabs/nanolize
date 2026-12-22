"""After closing. The camera clears the jamb and rises to look into the work."""
import math

import bpy
import numpy as np
from mathutils import Vector

import craft
import filmlook
import base


# Keep the desk centred as the camera passes the near door chain.
TRACK = (
    # Frame, optical centre, point on the optical axis, in metres
    (1,   (-.927, -3.493, 1.550), (-.107, .020, 1.408)),
    (120, (-.768, -3.135, 2.002), (-.078, .036, 1.476)),
)


def _camera(cam):
    cam.animation_data_clear()
    lens = cam.data
    lens.lens = 25.5
    # Take some of the downward framing on the film gate, to keep verticals.
    lens.shift_y = -.039
    for f, point, aim in TRACK:
        cam.location = point
        cam.rotation_euler = (Vector(aim) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        # Follow the watch at the front of the mat in camera space.
        axis = (Vector(aim) - cam.location).normalized()
        lens.dof.focus_distance = (Vector(base.HEART) - cam.location).dot(axis)
        lens.dof.keyframe_insert('focus_distance', frame=f)
    filmlook.dof(cam, 'wide', fstop=4.)

    # Very little play in the track. Run through both cuts at speed.
    cam.location = TRACK[0][1]
    craft.sway(cam, 'location', 0, .0023, 43, seed=19)
    craft.sway(cam, 'location', 2, .0020, 37, seed=61)
    for owner in (cam, lens):
        for fc in owner.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
            fc.extrapolation = 'LINEAR'


def _return(sc, name, pt, target, w, h, power, tint, spread, glossy=True):
    data = bpy.data.lights.new('S1_' + name, 'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = w, h
    data.spread = math.radians(spread)
    data.color, data.energy = tint, power
    data.cycles.max_bounces = 1
    ob = bpy.data.objects.new(data.name, data)
    sc.collection.objects.link(ob)
    ob.location = pt
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()
    ob.visible_glossy = glossy
    ob.visible_volume_scatter = False
    return ob


def _light(sc):
    # Keep the brass vent against plaster for more of the swing. Carry the
    # complete suspension and both practicals, including the moving returns.
    for ob in sc.objects:
        if ob.name.startswith('LAMP_') and not ob.parent:
            ob.delta_location.x += .058
    # Stop corrections relative to the shared look. The moving light outside
    # has keyed exposure, and the reflection from the sill has keyed energy.
    stops = {
        'LAMP_LAMP_Key': 1.75, 'LAMP_LAMP_Spill': .08,
        'LOOK_Amber rim': .49, 'LOOK_Filament': .16, 'LOOK_Lip': .53,
        'LOOK_Opal bounce': -1.15, 'LOOK_Maple bounce': -.86,
        'LOOK_Kick': .38, 'LOOK_Rim': 1.09, 'LOOK_Longcase': .54,
        'LOOK_Rose landing': -.068, 'LOOK_Return': .17,
        'LOOK_On slate': .47, 'LOOK_Blue hour': .16, 'LOOK_Wet sill': 1.96,
        'LIFE_LAMP_Bicycle': .76, 'STREET_LAMP_Lantern': .49,
    }
    for name, gain in stops.items():
        ob = sc.objects.get(name)
        if ob and ob.type == 'LIGHT':
            if name == 'LIFE_LAMP_Bicycle':
                ob.data.energy *= 2 ** gain
            else:
                ob.data.exposure += gain

    for name, col in (
        ('LOOK_Rose landing', (1., .536, .46)), ('LOOK_Ceiling', (.437, .5, 1.)),
        ('LOOK_Return', (.542, .64, 1.)), ('LOOK_Stairwell', (.46, .62, 1.)),
        ('LAMP_LAMP_Key', (1., .622, .292)), ('LOOK_Maple bounce', (1., .54, .315)),
    ):
        ob = sc.objects.get(name)
        if ob and ob.type == 'LIGHT':
            ob.data.color = col
            if name == 'LOOK_Stairwell':
                # Preserve the dark space behind the west regulator's glass.
                ob.data.energy *= .66
                ob.visible_glossy = False

    # Adjust both opalines without disturbing the tint and fluting of the glass.
    for mat in bpy.data.materials:
        if mat.name.startswith(('LAMP_EMIT_Malachite', 'STREET_EMIT_opal')) and mat.node_tree:
            bsdf = craft.principled(mat)
            if bsdf:
                bsdf.inputs['Emission Strength'].default_value *= 1.73 if mat.name.startswith('LAMP_') else 1.06

    _return(sc, 'Edge of doorway', (-.91, -.62, 1.48), (-1.43, .67, 1.31),
            .084, .56, 1.15, (1., .639, .34), 36)
    _return(sc, 'Window reveal', (-.13, .45, 1.38), (-1.13, .04, 1.05),
            .064, .56, 3.42, (.59, .76, 1.), 40)
    _return(sc, 'Mahogany', (-1.29, -.58, .98), (-2.03, -.62, 1.24),
            .32, .54, .34, (1., .47, .19), 82, glossy=False)
    side = _return(sc, 'Reflected opal', (.033, .019, 1.546), (.46, .82, 1.495),
                   .093, .49, 1.14, (1., .81, .50), 35)

    # Pass a narrow moving glint along the right regulator as the shade swings.
    key = sc.objects.get('LAMP_LAMP_Key')
    if key and key.type == 'LIGHT' and key.data.type == 'AREA':
        key.data.spread = math.radians(101.)
        if key.parent:
            side.parent = key.parent
            side.location = key.location + Vector((.307, -.066, -.034))
            # The reflected strip runs along the spindle of the lathe.
            lip = sc.objects.get('LOOK_Lip')
            if lip:
                lip.location.x -= .12
                lip.data.exposure += .39


def _patina(sc):
    # Smokier ivory under the glaze of the station clock. Leave its red
    # seconds hand, numerals, scratches and specular highlights untouched.
    mat = bpy.data.materials.get('CLOCKS_glaze_5')
    if mat:
        nt = mat.node_tree
        color = craft.principled(mat).inputs['Base Color']
        pigment = nt.nodes.new('ShaderNodeVectorMath')
        pigment.operation = 'MULTIPLY'
        pigment.inputs[1].default_value = (.67,.644,.593)
        nt.links.new(craft._source(nt, color), pigment.inputs[0])
        nt.links.new(pigment.outputs[0], color)

    # The shelf lips at working height are polished by jars. Little wear
    # reaches the upper rails or the protected runs of the longcase.
    for name in ('CASES_Under the jars','CASES_Last polishing'):
        ob = sc.objects.get(name)
        if not ob:
            continue
        me = ob.data
        for face in me.polygons:
            if len(face.vertices) != 5:
                continue
            x,y,z = face.center
            idx = list(face.vertices)
            zz = [me.vertices[i].co.z for i in idx]
            h = max(zz)-min(zz)
            if h < .0001 or h > .0035:
                continue
            contact = math.exp(-((z-1.22)/.47)**2) if name.endswith('jars') else .19
            grain = (.5+.5*math.sin(26*x+9*z+1.6*math.cos(41*x)))**2
            size = .0005+.0045*grain*contact*min(1.,h/.0018)
            for i,value in zip(idx,zz):
                me.vertices[i].co.z = z+(value-z)*size/h
        me.update()


def _life(sc):
    moth = sc.objects.get('LIFE_Noctua')
    if not moth:
        return
    # Preserve the original banking, wingbeat and dive. Frame the near part
    # of the loop clear of the little repair slip pinned above the brushes.
    moth.scale *= 2.05
    moth.delta_location = (-.012, -.132, .029)
    pearl = _return(sc, 'Opal through wings', (-.176, .146, 1.527), (-.21, -.19, 1.425),
                    .19, .095, 7.85, (1., .795, .415), 122)
    # Let the translucent edges catch light without washing over the dials.
    receiver = bpy.data.collections.new('S1_Winged')
    for part in moth.children_recursive:
        if part.type == 'MESH':
            receiver.objects.link(part)
    for bit in sc.objects:
        if bit.type == 'MESH' and bit.name.startswith(('LIFE_Dust ', 'LIFE_Chaff', 'LIFE_Catkin', 'LIFE_Fibre ')):
            bit.scale *= 2.43 if bit.name.startswith('LIFE_Dust ') else 1.32
            receiver.objects.link(bit)
    pearl.light_linking.receiver_collection = receiver


def _passage(sc):
    if not sc.objects.get('LIFE_LAMP_Bicycle'):
        return
    lamp = _return(sc, 'Wet road return', (1.1, .39, 1.37), (-1.7, .6, 1.6),
                   .22, .125, 0, (1., .706, .43), 19)
    lamp.data.shape = 'DISK'
    # Upper edge of the passing reflection. It lifts over the longcase,
    # breaks at the mullion and crosses the apron on the way out.
    for f, x, y, z, tx, ty, tz, strength in (
        (26,  .90, .36,  1.26, -2.00, -.80, 1.35, 0),
        (35,  .97, .24,  1.34, -1.93, -.14, 1.50, .38),
        (42, 1.06, .136, 1.36, -1.74,  .65, 1.56, 1.13),
        (47, 1.12, .12,  1.37, -1.23,  .81, 1.90, 1.47),
        (51, 1.18, .09,  1.32,  -.90,  .76, 1.65, 1.11),
        (56, 1.24, .04,  1.26,  -.58,  .71, 1.52, .58),
        (60, 1.31, .05,  1.24,  -.21,  .54, 1.47, .09),
        (65, 1.39, .11,  1.28,   .22,  .77, 1.57, .54),
        (70, 1.49, .21,  1.34,   .49,  .79, 1.65, .98),
        (74, 1.59, .31,  1.38,   .82,  .81, 1.58, .37),
        (76, 1.63, .38,  1.39,   .99,  .79, 1.62, 0),
        (79, 1.68, .52,  1.37,  1.87,  .14, 1.68, 0),
        (82, 1.72, .63,  1.35,  1.99,  .17, 1.72, .74),
        (87, 1.80, .68,  1.32,  2.16, -.43, 1.49, .88),
        (94, 1.91, .76,  1.23,  2.05, -1.09, 1.19, .28),
        (101,1.97, .78,  1.21,  1.83, -1.73, .97, 0),
    ):
        lamp.location = (x, y, z)
        dr = Vector((tx, ty, tz)) - lamp.location
        lamp.rotation_euler = dr.to_track_quat('-Z', 'Y').to_euler('XYZ', lamp.rotation_euler)
        lamp.data.energy = 1.32 * strength * dr.length_squared
        lamp.data.keyframe_insert('energy', frame=f)
        lamp.keyframe_insert('location', frame=f)
        lamp.keyframe_insert('rotation_euler', frame=f)


def _casement(sc):
    """A wiped patch in the condensation, with the drops still on the outside."""
    pane = sc.objects.get('WINDOW_Verre soufflé 01')
    if not pane:
        return
    # Confine the veil to the glass. The street already has real moving rain
    # between here and the lamp. A second, uniform volume costs contrast there.
    filmlook.haze(sc, density=0)
    glow = sc.node_tree.nodes.get('FILM_lens_halation') if sc.node_tree else None
    if glow:
        glow.inputs['Strength'].default_value = .68
        glow.inputs['Size'].default_value = .80

    # Light falls away gradually from the still-fogged edges. Model only the
    # residual film, avoiding a transparent bounce through the clear centre.
    me = pane.data
    mat = me.materials[0].copy()
    mat.name = 'S1_Wiped glass'
    corners = [v.co.copy() for v in me.vertices]
    verts, faces, mask = [], [], []
    n = 128
    for i in range(n):
        j, u = divmod(i, n//4)
        outer = corners[j].lerp(corners[(j+1)%4], u/(n//4))
        t = math.tau * (i/n - .375)
        r = 1 + .043*math.sin(3*t+.4) + .031*math.cos(7*t) + .014*math.sin(15*t)
        x, z = .235*r*math.cos(t), .474*r*math.sin(t)
        inner = Vector((1.687+x-.082*z, base.GLASS_Y, 1.717+z))
        verts.extend((inner, inner.lerp(outer, .56), outer))
        mask.extend((0., 1., 1.))
        a, b = i*3, ((i+1)%n)*3
        faces.extend(((a,a+1,b+1,b), (a+1,a+2,b+2,b+1)))
    me.clear_geometry()
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials[0] = mat
    uv = me.uv_layers.new(name='Elevation')
    for loop in me.loops:
        x, y, z = verts[loop.vertex_index]
        uv.data[loop.index].uv = ((x-.88)/1.24, (z-.86)/1.82)
    weights = me.attributes.new('S1_condensation','FLOAT','POINT')
    weights.data.foreach_set('value', np.asarray(mask, dtype='f'))
    nt = mat.node_tree
    a = nt.nodes.new('ShaderNodeAttribute')
    a.attribute_name = weights.name
    out = nt.nodes.get('Material Output').inputs['Surface']
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(a.outputs['Fac'], mix.inputs[0])
    nt.links.new(nt.nodes.new('ShaderNodeBsdfTransparent').outputs[0], mix.inputs[1])
    nt.links.new(out.links[0].from_socket, mix.inputs[2])
    nt.links.new(mix.outputs[0], out)

    # Widen the accelerating heads, leaving the fine, irregular trails.
    for ob in sc.objects:
        if not ob.name.startswith('WINDOW_Rain slipping ') or not ob.data.shape_keys:
            continue
        for key in ob.data.shape_keys.key_blocks:
            xyz = np.empty((len(key.data),3), dtype='f')
            key.data.foreach_get('co', xyz.ravel())
            cap = xyz[-56:]
            cap[:,0] += .43 * (cap[:,0]-cap[:14,0].mean())
            cap[:,1] += .35 * (cap[:,1]-base.GLASS_Y)
            key.data.foreach_set('co', xyz.ravel())

    # The lace draws back in the draught, then drops into its folds. Bias
    # the free selvedge, leave the rings on the rod and lag the loaded hem.
    lace = sc.objects.get('WINDOW_Dentelle • voile repris')
    if lace and lace.data.shape_keys:
        for key in lace.data.shape_keys.key_blocks:
            if not key.name.startswith('Exposure '):
                continue
            f = int(key.name.split()[-1])
            xyz = np.empty((len(key.data),3),dtype='f')
            key.data.foreach_get('co',xyz.ravel())
            x,y,z = xyz.T
            hanging = np.clip((2.744-z)/1.68,0.,1.)
            loose = np.clip((2.142-x)/.29,0.,1.) * np.minimum(1.,hanging*2.25)
            time = f-15.*hanging
            air = (.067*np.exp(-((time-5.)/19.)**2)
                  +.113*np.exp(-((time-86.)/17.)**2)) * loose
            x += air
            y -= .49*air
            z += .37*air*hanging
            key.data.foreach_set('co',xyz.ravel())


def _folds(sc):
    # Apply one rest-space displacement to the hide, both settling poses,
    # the thread and the scraps. Tacks and their contact shadows stay put.
    for name in ('BENCH_Gold skin', 'BENCH_Apron selvage'):
        ob = sc.objects.get(name)
        if not ob or not ob.data.shape_keys:
            continue
        me = ob.data
        pos = np.empty((len(me.vertices),3),dtype='f')
        me.vertices.foreach_get('co',pos.ravel())
        x,y,z = pos.T
        v = np.clip((.802-z-.52*(y+.394))/.383, 0., 1.)
        free = np.clip(v*1.8,0.,1.)
        free *= free*(3.-2.*free)
        wave = np.zeros_like(v)
        for mid,lean,width,depth in ((-.275,.083,.046,.042),(-.021,.049,.056,.060),(.279,-.075,.043,.051)):
            u = (x-mid-lean*v-.013*np.sin(v*6.+mid*11.))/(width*(.63+.58*v))
            wave += depth*(np.exp(-u*u)-.43*np.exp(-.58*(u-1.6)**2))
        folds = wave*free
        offset = np.column_stack((-.016*x*free, -folds*(1.-.67*v),
                                  v*(.76*folds-.037*free)))
        for block in me.shape_keys.key_blocks:
            block.data.foreach_get('co',pos.ravel())
            block.data.foreach_set('co',(pos+offset).ravel())
        me.shape_keys.key_blocks[0].data.foreach_get('co',pos.ravel())
        me.vertices.foreach_set('co',pos.ravel())
        me.update()


def _beat(sc):
    # Give the three large bobs more travel within their cases. Preserve all
    # zero crossings, which are tied to the escapements and the sound.
    for name, factor in (('CASES_Lyre pendulum',1.32),
                         ('CLOCKS_balancier_00',1.13),
                         ('CLOCKS_balancier_01',1.10)):
        ob = sc.objects.get(name)
        if ob and ob.animation_data:
            for fc in ob.animation_data.action.fcurves:
                if fc.data_path == 'rotation_euler' and fc.array_index == 1:
                    for k in fc.keyframe_points:
                        k.co.y *= factor
                    fc.update()
    steam = sc.objects.get('LIFE_Curls above the tea')
    if steam:
        steam.scale = (1.82,1.04,1.21)
        # A thin wisp contributes negligible bounce or shadow in the wide.
        steam.visible_diffuse = steam.visible_shadow = False
        tree = steam.data.materials[0].node_tree
        tree.nodes['LIFE_Steam density'].outputs[0].default_value = 28.
        # Pin the source inside the cup, letting it spread above the lip.
        xyz = next(n for n in tree.nodes if n.type == 'SEPXYZ')
        x, y, z = xyz.outputs
        sinks = [link.to_socket for link in x.links]
        flare = craft._math(tree, 'MULTIPLY', z, .19, clamp=True)
        root = craft._math(tree, 'SUBTRACT', 1.82, craft._math(tree,'MULTIPLY',flare,.82))
        width = craft._math(tree,'MULTIPLY',x,root)
        for sink in sinks:
            tree.links.new(width,sink)


def apply():
    scene = bpy.context.scene
    _camera(scene.camera)
    samples = scene.cycles.samples
    filmlook.quality(scene, 'wide')
    scene.cycles.samples = samples
    filmlook.motion_blur(scene, shutter=.23)
    scene.view_settings.exposure += .30
    _light(scene)
    _life(scene)
    _passage(scene)
    _casement(scene)
    _folds(scene)
    _beat(scene)
    _patina(scene)
    scene.frame_set(scene.frame_start)
