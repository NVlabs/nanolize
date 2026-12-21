"""North Spur 17 / The ridge. A rising traverse across the gate."""
import bpy
from math import radians, sin, cos, exp, pi
from random import Random
from mathutils import Vector
import base, craft, filmlook


TRACK = (
    (1, (6.89, -16.18, 1.055), (.055, 0., 4.405)),
    (120, (6.02, -15.79, 1.565), (-.412, 0., 4.613)),
)


def camera_move(s):
    """Maintain headroom above both poles while the right gate opens in parallax."""
    cam = s.camera
    cam.animation_data_clear()
    cam.data.lens = 26.30
    cam.data.dof.focus_distance = 16.6
    filmlook.dof(cam, 'wide', fstop=4.0)
    for frame, origin, target in TRACK:
        cam.location = origin
        cam.rotation_euler = (Vector(target)-Vector(origin)).to_track_quat('-Z', 'Y').to_euler()
        if frame == 1:
            craft.sway(cam, 'rotation_euler', 0, .00116, 37, 102)
            craft.sway(cam, 'rotation_euler', 1, .00082, 28, 131)
            craft.sway(cam, 'rotation_euler', 2, .00138, 45, 61)
        for path in ('location', 'rotation_euler'):
            cam.keyframe_insert(data_path=path, frame=frame)
    for fc in cam.animation_data.action.fcurves:
        fc.extrapolation = 'LINEAR'
        for key in fc.keyframe_points:
            key.interpolation = 'LINEAR'


def trim_stops(name, delta):
    """Use exposure so the lamp's original energy curve survives."""
    obj = bpy.data.objects.get(name)
    if obj and obj.type == 'LIGHT':
        obj.data.exposure += delta


def return_light(name, xyz, subject, watts, rgb, size, groups, spread=115):
    # Keep bounce cards local so the practicals still set the exposure.
    name = 'S1_'+name
    light = bpy.data.lights.new(name, 'AREA')
    ob = bpy.data.objects.new(name, light)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = xyz
    ob.rotation_euler = (Vector(subject)-Vector(xyz)).to_track_quat('-Z', 'Y').to_euler()
    light.shape = 'RECTANGLE'
    light.size, light.size_y = size
    light.color = rgb
    light.spread = radians(spread)
    light.energy = watts
    light.cycles.max_bounces = 0
    receivers = bpy.data.collections.new(name+' receivers')
    for group in groups:
        c = bpy.data.collections.get(group)
        if c: receivers.children.link(c)
    if len(receivers.children): ob.light_linking.receiver_collection = receivers
    else: ob.hide_render = True
    return light


def practicals():
    # A short, dense aureole just below the sodium hood. Keep the light
    # on the door itself, without veiling the enamel or the kick plate.
    # Keep the two mast beacons on the protected circuit, at different gains.
    for lamp, old_radius, radius, gain in (
            ('DOOR_LAMP_Sodium', 1.68, .56, 1.52),
            ('RIG_LAMP_Crown', .95, 1.55, 1.58),
            ('RIG_LAMP_East', .95, .76, .42)):
        obj = bpy.data.objects.get('LOOK_Scatter_'+lamp)
        if not obj: continue
        obj.scale = (radius/old_radius,)*3
        for node in obj.active_material.node_tree.nodes:
            if node.type == 'MATH' and node.operation == 'MULTIPLY_ADD':
                if abs(node.inputs[1].default_value + 1./old_radius) < .001:
                    node.inputs[1].default_value = -1./radius
            if node.type == 'EMISSION':
                color = node.inputs[0].default_value
                color[:3] = tuple(c*gain for c in color[:3])
    east = bpy.data.objects.get('RIG_Fresnel_East')
    if east:
        for slot in east.material_slots:
            if not slot.material.name.startswith('RIG_EMIT_'): continue
            local = slot.material.copy()
            slot.material = local
            for node in local.node_tree.nodes:
                if node.type == 'VALTORGB':
                    for el in node.color_ramp.elements:
                        el.color[:3] = tuple(c*.38 for c in el.color[:3])


def light(s):
    s.view_settings.exposure += .22
    for key, trim in [('Zinc', 1.50), ('Approach', 1.08), ('High cirque', .46),
                     ('Sodium reflector', 1.19), ('Window return', .57),
                     ('Suspended crystals', .54), ('Tower', .25), ('Ice rim', .44),
                     ('Over the cut', .31)]:
        trim_stops('LOOK_'+key, trim)
    trim_stops('RIG_LAMP_Crown', .85)
    trim_stops('RIG_LAMP_East', -.69)
    trim_stops('DOOR_LAMP_Sodium', .34)
    reflector = bpy.data.objects.get('LOOK_Sodium reflector')
    if reflector:
        reflector.data.spread = radians(118.)
        reflector.rotation_euler = Vector((.055,-.63,-1.)).to_track_quat('-Z','Y').to_euler()
    sun = bpy.data.objects.get('LOOK_High cirque')
    if sun:
        sun.data.angle = radians(7.5)
        sun.data.color = (.698,.724,.965)
    practicals()
    # Edge of a gap in the cloud, tracking across the wires.
    sock = return_light('Raking light', (-5.5, -11.5, 7.6), (-2.4, -8., 4.9),
                      32., (.97, .875, 1.), (2.3, .8), ('FENCE', 'S1_Frost grass'))
    rim = return_light('Over the pass', (-9., -1.77, 4.57), (-4.7, -4., 1.41),
                     119., (.41, .693, 1.), (3.7, .65), ('TRUCK', 'FENCE', 'LIFE', 'S1_Frost grass'))
    steel = return_light('Galvanized steel', (9., -.8, 6.7), (5.43, 2.8, 6.2),
                       31., (.638, .877, 1.), (1.1, 4.), ('MAST', 'RIG', 'PLANT'))
    return_light('Snow reflection', (-6., -6.35, 2.43), (-6.84, -3.81, 1.74),
                       3.85, (.898, .831, 1.), (1.12, .6), ('TRUCK',), 62.)
    # A reflection off the wet sill and a longer pool in the scoured tracks.
    gold = return_light('Amber spill', (-.99, -.73, 2.52), (.1, -3.07, .22),
                      107., (1., .395, .116), (.72, .32), ('YARD', 'TRUCK', 'MAST', 'PLANT', 'FENCE'), 132.)
    for f, k in base.POWER_KEYS:
        gold.energy = 107*k
        gold.keyframe_insert('energy', frame=f)
    drift = return_light('Spray', (-.8, 2.56, 4.64), (1.93, -.54, 3.38),
                       77., (.67, .784, 1.), (3.27, .88), ('LIFE', 'MAST'), 135.)
    for lamp, delay in ((sock, -5), (rim, 2), (drift, 4), (steel, 11)):
        power = lamp.energy
        for f, k in [(-24, .68), (10, .91), (23, 1.13), (43, .84), (59, 1.),
                    (76, .51), (101, 1.21), (140, .85)]:
            lamp.energy = power*k
            lamp.keyframe_insert('energy', frame=f+delay)


def squall():
    # The loose bight is immediately downwind of two jets. Let them
    # dissipate a little earlier past the drip edge. Keep the pulsing
    # heads and the keyed gust response, including their full travel.
    for obj in bpy.context.scene.objects:
        if not obj.name.startswith(('LIFE_roof_spindrift_', 'LIFE_lifted_veil_')): continue
        if obj.type != 'MESH' or not (3.2 < obj.location.z < 3.8 and obj.location.y < 1.7): continue
        density = obj.data.attributes.get('fray')
        if not density or density.domain != 'POINT' or density.data_type != 'FLOAT': continue
        for v, d in zip(obj.data.vertices, density.data):
            u = max(0., min(1., (v.co.x+obj.location.x-3.28)/1.24))
            d.value *= 1.-.67*u*u*(3.-2.*u)

    # Emphasize the short, tumbling crystals inside the beam and long
    # sweeps immediately in front of the gate, retaining LIFE trajectories.
    for tag, cross, sweep in [('cutting_across_gate', 1.05, 1.34),
                            ('gate_aggregates', .95, 1.07),
                            ('soft_near_gate', .83, .94),
                            ('crosswind', 1.01, 1.22),
                            ('sodium_motes', 1.29, 1.33),
                            ('porch', 1.15, 1.27),
                            ('sheltered_drift', 1.15, 1.17)]:
        obj = bpy.data.objects.get('LIFE_'+tag)
        if not obj or obj.type != 'MESH': continue
        grain = obj.data.attributes.get('grain')
        if grain and grain.data_type == 'FLOAT_VECTOR':
            for g in grain.data:
                g.vector.x *= cross
                g.vector.y *= sweep


def grass_patch(seed, scale, bend):
    """Bend each dry stalk from its base, integrating along constant length.
    Generate the same stems, husks, awns and ice for every shape key."""
    rng = Random(seed)
    u = rng.uniform
    verts, faces, slots = [], [], []
    Y = Vector((-.21, 1, 0)).normalized()
    Z = Vector((0, 0, 1))
    wind = Vector((1, .21, 0)).normalized()
    def sheath(path, radii, color, n=4, flat=.76):
        start = len(verts)
        for i, (p, r) in enumerate(zip(path, radii)):
            t = (path[min(len(path)-1, i+1)]-path[max(i-1, 0)]).normalized()
            w = t.cross(Y).normalized()
            v = t.cross(w)
            for j in range(n):
                a = (j+.25)*2*pi/n
                verts.append(tuple(p+r*(cos(a)*w+flat*sin(a)*v)))
            if i:
                for j in range(n):
                    k = start+(i-1)*n
                    a, b = k+j, k+(j+1)%n
                    faces.append((a, b, b+n, a+n))
                    slots.append(color)
    for j in range(24):
        culm = j < 5
        reach = scale*(u(.23, .39) if culm else u(.092, .309))
        origin = Vector((u(-.093, .093), u(-.055, .047), -.087+u(-.012, .03)))
        az = u(0, 2*pi)
        side = Vector((cos(az), sin(az), 0))
        lean = u(.12, .62) if culm else u(.25, 1.26)
        sag = u(.23, .71) if culm else u(.42, 1.93)
        shear = u(.15, .66)
        flex = u(.5, .88) if culm else u(.71, 1.18)
        phase = u(0, 2*pi)
        p = origin
        path = [p]
        for step in range(1, 10):
            t = step/9
            a = lean+sag*t
            d = (side*sin(a)+Z*cos(a)+wind*(shear+.44*t*t)).normalized()
            turn = bend*(.34+.66*t)*flex*(1.+.114*sin(7*t+phase))
            along = d.dot(wind)
            tangent = d+wind*(along*(cos(turn)-1)+d.z*sin(turn))+Z*(d.z*(cos(turn)-1)-along*sin(turn))
            p = p+tangent*(reach/9)
            path.append(p)
        width = u(.0023, .0047)
        tint = rng.choice((0, 0, 1, 2))
        sheath(path, [width*(1-.91*(i/9)**3) for i in range(10)], tint, 4 if culm else 3, .94 if culm else .49)
        if j%3 == 0:
            end = rng.randint(5, 9)
            sheath([v-.002*wind+.001*Z for v in path[2:end]],
                   [width*u(.58, 1.48) for v in path[2:end]], 3, 4)
        if not culm: continue
        axis = (path[-1]-path[-2]).normalized()
        across = axis.cross(wind).normalized()
        up = axis.cross(across)
        for i in range(9):
            a = i*2.4+phase
            v = across*cos(a)+up*sin(a)
            start = p-axis*(.051-i*.0066)
            tip = start+axis*u(.013, .026)+v*u(.004, .013)
            mid = start.lerp(tip, .52)
            r = u(.0025, .0043)
            sheath([start, mid, tip, tip+axis*u(.006, .023)+v*.004], [.001, r, .001, .0002], rng.choice([1, 1, 2]), 4)
            if i%2 == 0:
                sheath([mid-wind*.004, mid-wind*.004+axis*.006, tip-wind*.003], [r*.55, r*1.19, r*.38], 3, 5)
    return verts, faces, slots


def foreground():
    # Cast at build time so the roots follow the final relief of the cut.
    bank = bpy.data.objects.get('RIDGE_Cut and shoulder')
    if not bank or bank.type != 'MESH': return
    group = bpy.data.collections.new('S1_Frost grass')
    bpy.context.scene.collection.children.link(group)
    mats = []
    for name, col, rough in [('Stubble', (.117, .055, .014), .69), ('Husk', (.32, .179, .069), .67),
                           ('Straw', (.48, .31, .148), .57), ('Rime', (.684, .758, .82), .41)]:
        mat = bpy.data.materials.new('S1_'+name)
        mat.use_nodes = True
        bs = mat.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value = (*col, 1.)
        bs.inputs['Roughness'].default_value = rough
        mats.append(mat)
    clumps = [(-.31, -11.04, 1.22), (-.133, -11.09, .88), (.091, -10.81, 1.07),
            (6.001, -11.04, 1.24), (6.167, -11.11, .83), (6.51, -11.14, .9)]
    for j, (x, y, scale) in enumerate(clumps):
        hit, position, _, _ = bank.ray_cast((x, y, 2.), (0., 0., -1.))
        if not hit: continue
        name = 'S1_Panicles_%02d'%j
        me = bpy.data.meshes.new(name)
        seed = 7319+413*j
        verts, faces, slots = grass_patch(seed, scale, 0.)
        me.from_pydata(verts, [], faces)
        for mat in mats: me.materials.append(mat)
        me.polygons.foreach_set('material_index', slots)
        ob = bpy.data.objects.new(name, me)
        group.objects.link(ob)
        ob.location = position
        ob.shape_key_add(name='S1_Rest', from_mix=False)
        for label, amount in [('Load', .71), ('Recover', -.25)]:
            verts, _, _ = grass_patch(seed, scale, amount)
            key = ob.shape_key_add(name='S1_'+label, from_mix=False)
            key.data.foreach_set('co', [v for p in verts for v in p])
            for f in range(-8, 130, 2):
                t = f-x*1.52+.83*j
                pressure = sum(k*exp(-((t-g)/w)**2) for g, w, k in zip(base.GUSTS, (8.6, 9.1, 6.2), (.68, .79, .62)))
                pulse = sin(t*.41+j*.69)*.114+sin(.77*t+j)*.067+.049
                drive = pressure+pulse
                key.value = min(1., max(drive if amount > 0 else -2.35*drive, 0.))
                key.keyframe_insert('value', frame=f)
        me.update()


def distance_layers(s):
    """Keep the near gate clear. Increase extinction beyond the steelwork
    and let some warmer suspended ice cross the darker shoulders."""
    if s.use_nodes:
        depth = s.node_tree.nodes.get('LOOK_depth')
        tint = s.node_tree.nodes.get('LOOK_scatter')
        if depth: depth.inputs[1].default_value = .290
        if tint: tint.inputs[2].default_value = (.081,.105,.16,1.)
        if depth and s.world: s.world.mist_settings.depth = 203.
    for name, amount, sky, light in (
            ('LOOK_Cirque', .99, -2.03, (.125,.166,.232,1.)),
            ('LOOK_Scree', .56, -2.22, (.153,.188,.246,1.))):
        mat = bpy.data.materials.get(name)
        if not mat: continue
        distance = 122. if name.endswith('Cirque') else 42.
        # The altitude mask reaches zero here. End the curtain just past
        # that line to avoid evaluating transparent noise on the high sky.
        plane = bpy.data.objects.get(name)
        if plane:
            top = -1.07*distance/sky
            for vtx in plane.data.vertices:
                vtx.co.z = min(vtx.co.z, top)
            plane.data.update()
        for n in mat.node_tree.nodes:
            if n.type == 'EMISSION': n.inputs[0].default_value = light
            if n.type != 'MATH' or n.operation != 'MULTIPLY_ADD': continue
            if abs(n.inputs[1].default_value - (.92 if distance>100 else .43)) < .001:
                n.inputs[1].default_value = amount
            if abs(n.inputs[1].default_value + 2.75/distance) < .0001:
                n.inputs[1].default_value = sky/distance

    # Cut a second joint system obliquely across the long smooth faces.
    # Calculate once on the surveyed vertices in metres, keep all the
    # snow deposition, shifting slides and fine striations in the shader.
    import numpy as np
    for label, strength in [('High divide', .59), ('Hanging valley', .39), ('North buttress', .23)]:
        ob = bpy.data.objects.get('RIDGE_'+label)
        if not ob: continue
        me = ob.data
        co = np.empty((len(me.vertices),3),'f')
        me.vertices.foreach_get('co',co.ravel())
        x,y,z = co.T
        u = x*.95+y*.31
        v = y*.95-x*.31
        # Two crossing families of faults, 2.8 and 4.3 metres apart.
        # Offsets decay at the silhouette where cornices are separate.
        bend = .24*np.sin(.68*u+.27*z)+.16*np.sin(.76*v-.53*z)
        p = (u+.29*z+.11*v+bend)/2.8
        q = (z-.42*u+.22*v-.75*bend)/4.3
        j = np.floor(p)
        k = np.floor(q)
        seed = np.sin(j*38.13 + k*71.41)
        chip = np.minimum(np.mod(p,1),np.mod(q,1))
        relief = .64*seed+.61*(chip-.25)+.27*np.sin(u*.69+v*.27)
        scale = strength*np.clip((z.max()-z)*.21,0.,1.)
        # Slide along the camera bearing to preserve the mountain profile.
        co += ((relief*scale)/np.maximum(30.,v+17.))[:,None]*(co-[5.5,-16.,1.35])
        me.vertices.foreach_set('co',co.ravel())
        light = me.attributes.get('RIDGE_light')
        if light:
            values = np.empty(len(x),'f')
            light.data.foreach_get('value',values)
            values *= 1.+.33*seed+.27*(chip-.25)
            light.data.foreach_set('value',values)
        me.update()
        # Accentuate short faces in raking light. The original mineral
        # texture already carries wind-blown snow and small ice deposits.
        for node in ob.active_material.node_tree.nodes:
            if node.type == 'BUMP': node.inputs['Strength'].default_value = .78


def gust_bands():
    """Compress the source spacing unevenly along the exposure. The
    existing integrator transports these patches along the wind lanes."""
    import numpy as np
    for name, span, waves, gain in [('summit_curtains',53.,6,.55),
                                    ('crosswind',30.,4,.58),
                                    ('cutting_across_gate',16.,2,.52),
                                    ('gate_aggregates',12.,2,.48),
                                    ('soft_near_gate',9.55,1,.45)]:
        ob = bpy.data.objects.get('LIFE_'+name)
        if not ob: continue
        def read(key):
            a = np.empty((len(ob.data.vertices),3),'f')
            ob.data.attributes[key].data.foreach_get('vector',a.ravel())
            return a
        def write(key,a):
            ob.data.attributes[key].data.foreach_set('vector',a.ravel())
        wind, src, offset = read('wind'), read('origin'), read('offset')
        left = read('lane')[:,0]
        k = 2.*pi*waves/span
        phase = (left+src[:,0]+.62*src[:,2]+.11*src[:,1])*k
        src[:,0] += gain/k*np.sin(phase+.46*np.sin(src[:,2]*1.33))
        # The strongest part of the gust carries grains at similar velocities.
        wind[:,0] = wind[:,0]*.56+1.74
        wind[:,1] = wind[:,1]*.67+.168
        wind[:,2] *= .54
        offset[:,1] = .21+.39*(offset[:,1]-.21)
        write('wind',wind)
        write('origin',src)
        write('offset',offset)

    # Let the existing low jets meet between the truck and the guy.
    # Keep dirty rolling snow close to the sills during the second gust.
    for name, stretch, height, lift, gain in [
            ('apron_spindrift_01',1.49,.83,.033,1.29),
            ('apron_spindrift_07',1.23,.80,0.,1.18),
            ('apron_spindrift_02',1.14,.80,.036,1.12),
            ('lee_wave_04',1.05,.68,-.18,.83),
            ('lee_wave_05',1.19,.71,0.,1.11),
            ('lee_wave_07',1.,.77,0.,1.),
            ('lee_wave_08',1.14,.67,0.,1.07)]:
        ob = bpy.data.objects.get('LIFE_'+name)
        if not ob: continue
        ob.scale.x *= stretch
        ob.scale.z *= height
        ob.location.z += lift
        for d in ob.data.attributes['fray'].data: d.value *= gain


def worn_track():
    import numpy as np
    ob = bpy.data.objects.get('YARD_Wind_cut_apron')
    if not ob: return
    me = ob.data
    co = np.empty((len(me.vertices),3),'f')
    me.vertices.foreach_get('co',co.ravel())
    x,y,z = co.T
    # Preserve the existing snow skin and all five stages of deposition.
    # A tapering bank upwind of the rocker, cut away around the leading tyre.
    a = base.TRUCK_YAW
    u = (x-base.TRUCK[0])*cos(a)+(y-base.TRUCK[1])*sin(a)
    v = -(y-base.TRUCK[1])*cos(a)+(x-base.TRUCK[0])*sin(a)
    def pile(p,w,r,h):
        q = v-r+.054*np.sin(4.8*u)+.029*np.sin(10*u+v*2)
        return h*np.exp(-((u-p)/w)**2-(q/np.where(q>0,.625,.405))**2)
    bank = (pile(-1.71,1.21,1.055,.56)+pile(-.06,1.12,1.13,.29)
            +pile(1.36,.69,1.07,.28))
    bank *= 1.+.044*np.sin(10*u-19*v)+.075*np.sin(5*v+u*6)
    # Keep the descending apron and the seam to the approach untouched.
    dz = np.maximum(0.,bank-np.maximum(.001,z)*.64)
    co[:,2] += dz
    me.vertices.foreach_set('co',co.ravel())
    if me.shape_keys:
        for key in me.shape_keys.key_blocks:
            key.data.foreach_get('co',co.ravel())
            co[:,2] += dz
            key.data.foreach_set('co',co.ravel())
    # Press a broken sheen into the boot path. Keep rough granular edges.
    mat = ob.active_material
    nt = mat.node_tree
    mask = me.attributes.new('S1_crust','FLOAT','POINT')
    hard = np.empty((len(x),4),'f')
    me.color_attributes['Compaction'].data.foreach_get('color',hard.ravel())
    lane = np.exp(-((x+.89+.19*(y+1.))/.98)**4-((y+1.9)/1.61)**6)
    fac = lane*np.clip(.26+hard[:,0]*2.2+.23*np.sin(x*11+y*7)+.17*np.cos(y*19-x*5),0,1)
    mask.data.foreach_set('value',fac.astype('f'))
    attr = nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name = 'S1_crust'
    attr.location=(-240,-1550)
    bs = nt.nodes.get('Principled BSDF')
    for i,(socket,amount) in enumerate([('Roughness',-.26),('Coat Weight',.39)]):
        inp = bs.inputs[socket]
        old = inp.links[0].from_socket
        n = nt.nodes.new('ShaderNodeMath')
        n.location=(20,-1530-200*i)
        n.operation='MULTIPLY_ADD'
        n.use_clamp=True
        nt.links.new(attr.outputs['Fac'],n.inputs[0])
        n.inputs[1].default_value=amount
        nt.links.new(old,n.inputs[2])
        if socket == 'Roughness':
            floor = nt.nodes.new('ShaderNodeMath')
            floor.operation = 'MAXIMUM'
            floor.location = (216,-1530)
            floor.inputs[1].default_value = .087
            nt.links.new(n.outputs[0],floor.inputs[0])
            nt.links.new(floor.outputs[0],inp)
        else:
            nt.links.new(n.outputs[0],inp)
    me.update()


def apply():
    s = bpy.context.scene
    camera_move(s)
    foreground()
    light(s)
    squall()
    distance_layers(s)
    gust_bands()
    worn_track()
    # look.py already installed the shared lens, mist and halation.
    filmlook.quality(s, 'wide')
    filmlook.motion_blur(s, .24)
    s.frame_set(s.frame_start)
