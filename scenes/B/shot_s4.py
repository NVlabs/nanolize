"""S4 · A white diagonal. Gando, starboard verge, 70 frames."""
from math import asin, atan, atan2, cos, pi, radians, sin, sqrt
from random import Random

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

import base
import filmlook
import sky


def _pose(f):
    b = base.beat_frame('S4', f)
    # The frame of reference is travelling. The pan head stays put.
    eye = base.ground_point(b, 156.3, 1775.55, 1.42)
    target = base.aircraft_point(b, 28., 0., 0.)
    focus = base.aircraft_point(b, 30., 0., 0.)
    # Hold through the condensation at the start of bar 13. Keep roughly
    # the same image size on the swing past, then let 001 recede.
    mm = 75. + 31.35*base.smooth(14., 37., f)
    x = .438 + .059*base.smooth(-2., 40., f) + .211*base.smooth(33., 78., f)
    y = .502 - .083*base.smooth(0., 38., f) - .101*base.smooth(27., 84., f)
    # Slight lag as the zoom runs out. The residual pan and tilt
    # corrections are small, on the order of five pixels at 4K.
    x += .012*base.smooth(35., 48., f)*(1. - base.smooth(49., 69., f))
    x += .0015*sin(.21*f+.42) + .00068*cos(.387*f-.84)
    y += .0021*cos(.245*f-1.2) + .00093*sin(.411*f)

    # Solve for a level horizon and the requested position on the gate.
    a = (x - .5)*36./mm
    h = (.5 - y)*20.25/mm
    ray = target - eye
    tilt = asin(ray.z * sqrt(1 + a*a/(1+h*h)) / ray.length) - atan(h)
    pan = atan2(-ray.x, ray.y) + atan2(a, cos(tilt)-h*sin(tilt))
    normal = (-sin(pan)*cos(tilt), cos(pan)*cos(tilt), sin(tilt))
    return eye, (pi/2+tilt, 0., pan), mm, (focus-eye).dot(normal)


def _pan(camera):
    lens = camera.data
    camera.animation_data_clear()
    lens.animation_data_clear()
    camera.constraints.clear()
    camera.rotation_mode = 'XYZ'
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36.
    lens.shift_x = lens.shift_y = 0.
    lens.dof.focus_object = None
    lens.dof.aperture_blades = 8
    for f in range(1, 71):
        camera.location, camera.rotation_euler, lens.lens, lens.dof.focus_distance = _pose(f)
        camera.keyframe_insert('location', frame=f)
        camera.keyframe_insert('rotation_euler', frame=f)
        lens.keyframe_insert('lens', frame=f)
        lens.dof.keyframe_insert('focus_distance', frame=f)
    # Keep the same velocity through each shutter interval, including
    # the first and last half-exposures.
    for block in (camera, lens):
        for fc in block.animation_data.action.fcurves:
            fc.extrapolation = 'LINEAR'
            for key in fc.keyframe_points:
                key.interpolation = 'LINEAR'
    filmlook.dof(camera, 'wide', 5.6)


def _wheel_faces():
    # S3 sees only the near truck. When the two trucks separate in this
    # view the shaded port wheels still have the simplified flat centres.
    # Carry the near wheel's recessed 12-port forging across to that dish.
    # The smaller nose rims get the same rolled edges on their castings.
    if not bpy.data.collections.get('GEAR'):
        return
    import region_gear as gear
    for end in ('F', 'A'):
        wheel = base.jet('Wheel.P.'+end+'.I')
        tyre = next(o for o in wheel.children if o.type == 'MESH')
        dish = gear.Part()
        gear.brake_windows(dish, end == 'F')
        gear.valve(dish)
        gear.tyre_child(dish, 'Port.vents', tyre)
    wheel = gear.Part()
    wheel.turn(gear.ZERO, gear.Y,
               [(.106,.190), (.112,.194,'dural'), (.119,.193,'spun'),
                (.124,.188,'bright'), (.124,.181,'stain'), (.117,.174),
                (.102,.17), (.099,.158,'cast'), (.099,.153)],
               'pewter', 64)
    wheel.turn(gear.ZERO, gear.Y,
               [(.09,.112), (.096,.107,'dural'), (.098,.101),
                (.095,.098), (.092,.096)], 'press', 56)
    for side in ('P','S'):
        tyre = next(o for o in base.jet('Wheel.N.'+side).children if o.type == 'MESH')
        gear.tyre_child(wheel, 'Nose.flange', tyre)


def _ramp(x, a, b):
    v = np.clip((x-a)/(b-a), 0., 1.)
    return v*v*(3.-2.*v)


def _air_shapes():
    # LIFE stores material parcels in absolute shape keys. Change their
    # cross sections in the moving air, retaining the original advection
    # and all four individual nozzle tracks through the shutter interval.
    life = bpy.data.collections.get('LIFE')
    if not life:
        return
    for ob in life.objects:
        core = ob.name.startswith('LIFE_Core.')
        wake = ob.name.startswith('LIFE_Paired.')
        mist = ob.name.startswith(('LIFE_Fold.', 'LIFE_Overrun', 'LIFE_Filament.'))
        if not (core or wake or mist):
            continue
        keys = ob.data.shape_keys
        xyz = np.empty((len(ob.data.vertices),3), np.float32)
        if core:
            ob.data.attributes['LIFE_flow'].data.foreach_get('vector',xyz.ravel())
            # The transition previously began at the far end of the hot
            # lens, 1.53 m behind the lip. Mix a trace of soot in earlier.
            reach = (base.GAS_X - base.LIP_X - .18)*(1.-_ramp(xyz[:,0],0.,6.))
        for k in keys.key_blocks:
            if not k.name.startswith('LIFE_B'):
                continue
            b = int(k.name[6:])
            if b < 205:
                continue
            k.data.foreach_get('co',xyz.ravel())
            if core:
                xyz[:,1] += cos(base.pitch(b))*reach
                xyz[:,2] += sin(base.pitch(b))*reach
            elif wake:
                section = xyz.reshape(-1,9,3)
                axis = section[:,4:5,:]
                d = axis[0,0,1] - axis[:,:,1]
                opening = _ramp(d,1.,22.)
                # Spread sideways and vertically while the two streams
                # are still distinct. Never push a parcel below the field.
                for j, gain in ((0,.46),(2,.385)):
                    section[:,:,j] += (section[:,:,j]-axis[:,:,j])*opening*gain
                # Downwash relaxes in the older, airborne exhaust. Let
                # the warm lower edge lift first as it passes the ridge.
                rise = base.smooth(245.,273.,b)*_ramp(d,26.,66.)
                underside = np.maximum(axis[:,:,2]-section[:,:,2],0.)
                section[:,:,2] += rise*(.63+.24*underside)
                np.maximum(section[:,:,2],.04,out=section[:,:,2])
            else:
                x = xyz[:,0]
                # Keep the thin rim and the foot on the camber. Separate
                # the rolling top from both as the wing unloads.
                # As the line of sight swings aft, the outside roll is
                # projected over the name. Tuck it back under the letters
                # while the loose ends continue across the free air.
                tuck = base.smooth(222.,232.,b)*base.smooth(245.,235.,b)
                lift = .48*_ramp(x,36.,46.)*(1.-.70*_ramp(x,46.,50.))
                lift *= .77 + .23*np.sin(.66*x - .27*b)
                lift *= base.smooth(211.,223.,b)
                xyz[:,2] += lift - tuck*.205*_ramp(x,45.,49.)*_ramp(x,56.,52.)
            k.data.foreach_set('co',xyz.ravel())


def _air_density():
    # Preserve the existing extinction/scattering relationship. A wider
    # vortex has less soot on any one sightline. Stretch its larger eddies
    # along the airflow to keep tall downward fingers out of the far end.
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        nt = m.node_tree
        if m.name == 'LIFE_BurntAir':
            # Keep the glancing refraction over the edge lights. Soften
            # the displacement where the wake crosses the distant ridge.
            for n in nt.nodes:
                if n.type == 'MAP_RANGE' and abs(n.inputs[3].default_value-.00678)<1.e-6:
                    n.inputs[3].default_value = .0058
                    n.inputs[4].default_value = .0022
        if not m.name.startswith('LIFE_EMIT_'):
            continue
        soot = m.name.startswith('LIFE_EMIT_Soot.')
        paired = m.name in ('LIFE_EMIT_Wake.P','LIFE_EMIT_Wake.S')
        if paired:
            for n in nt.nodes:
                if n.type == 'MATH' and n.operation == 'MULTIPLY_ADD':
                    scale = n.inputs[1]
                    if not scale.is_linked and abs(scale.default_value-.005) < 1.e-6:
                        scale.default_value = .012
                if n.type == 'COMBXYZ':
                    source = n.inputs[0].links[0].from_node if n.inputs[0].is_linked else None
                    if source and source.type == 'MATH' and source.operation == 'ADD':
                        source = source.inputs[0].links[0].from_node
                    if source and source.type == 'MATH' and source.operation == 'MULTIPLY':
                        k = source.inputs[1]
                        if not k.is_linked and .14 < k.default_value < .45:
                            k.default_value *= .53
                if n.type == 'MAP_RANGE':
                    lo, hi = n.inputs[1], n.inputs[2]
                    if abs(lo.default_value-.61)<1.e-5 and abs(hi.default_value-.008)<1.e-5:
                        lo.default_value = .79
                    if abs(lo.default_value-.36)<1.e-5 and abs(hi.default_value-.645)<1.e-5:
                        n.inputs[3].default_value, n.inputs[4].default_value = .35, 1.53
        for name in ('Exhaust','Condensation','Shedding'):
            node = nt.nodes.get(name)
            if not node:
                continue
            curve = nt.animation_data.action.fcurves.find(node.outputs[0].path_from_id('default_value'))
            if not curve:
                continue
            for key in curve.keyframe_points:
                if name == 'Exhaust':
                    if soot:
                        key.co_ui.y = min(1.39, key.co.y*1.21)
                    else:
                        key.co_ui.y *= (.785 if paired else .51) - .15*base.smooth(30.,60.,key.co.x)
                elif name == 'Condensation':
                    key.co_ui.y *= 1.08+.54*base.smooth(19.,42.,key.co.x)
                else:
                    key.co_ui.y *= 1.21
            curve.update()


def _light(scene):
    # One beam direction. Let the low air take light out of the ground
    # and hold the enamel in the sun. Keep the shared angular diameter.
    sun = bpy.data.objects.get('LOOK_East')
    air = bpy.data.collections.get('LOOK_Airframe')
    if sun and air:
        accent = bpy.data.objects.new('S4_Direct', sun.data.copy())
        accent.data.name = accent.name
        scene.collection.objects.link(accent)
        accent.matrix_world = sun.matrix_world
        accent.light_linking.receiver_collection = air
        accent.data.energy *= .37
        sun.data.energy *= .686
        sun.data.color = (1., .85, .695)
    scene.view_settings.exposure -= .145
    runway = bpy.data.objects.get('LOOK_Runway')
    if runway:
        runway.data.energy *= 2.3
    dust = bpy.data.objects.get('FILM_haze_0')
    if dust and dust.active_material and dust.active_material.use_nodes:
        for node in dust.active_material.node_tree.nodes:
            if node.type == 'EMISSION':
                node.inputs['Strength'].default_value *= 1.93
                node.inputs['Color'].default_value = (.152, .171, .212, 1.)
            if node.type == 'VOLUME_ABSORPTION':
                node.inputs['Density'].default_value *= 1.65
    # Use the look's light controls. The cool crest should separate
    # from warm enamel and each small detached strand should fade.
    # The port liner returns much more fire at grazing angles.
    for mat in bpy.data.materials:
        if not mat.use_nodes or '_EMIT_' not in mat.name:
            continue
        gain = mat.node_tree.nodes.get('LOOK_Filter')
        if gain is None:
            continue
        if mat.name.startswith('LIFE_EMIT_Pearl.'):
            gain.inputs[1].default_value = (1.29, 1.36, 1.47)
        elif mat.name.startswith('LIFE_EMIT_Shear.'):
            gain.inputs[1].default_value = (.92, .955, 1.015)
        else:
            if mat.name.startswith(('BASE_EMIT_BASE_001.hot', 'BASE_EMIT_BASE_001.Port.Reheat')):
                scale = .565
            elif mat.name.startswith(('RIM_EMIT_Reheat.', 'RIM_EMIT_Soaked')):
                scale = 2.45
            else:
                continue
            gain.inputs[1].default_value = tuple(x*scale for x in gain.inputs[1].default_value)


def _high_haze(scene):
    # Continue the marine haze up into two thinner wind-sheared layers.
    # Use directions on the existing hemisphere so the pan passes through
    # these once, and the same lighter sky is reflected in the aeroplane.
    if not scene.get('LOOK_Gando'):
        return
    nt = scene.world.node_tree
    t = sky._T(nt,'S4_Trade_')
    dome = next(n for n in nt.nodes if n.type=='BACKGROUND')
    v = next(n for n in nt.nodes if n.type=='TEX_COORD').outputs['Generated']
    old = dome.inputs[0].links[0].from_socket
    h = t.sep(v)[2]
    dust = next(n for n in nt.nodes if n.type=='TEX_NOISE').outputs[0]
    billow = t.noise(t.vmath('MULTIPLY',v,(11.,11.,85.)), 1., 3., .54)
    billow.inputs['Distortion'].default_value = .26
    # Broad low-contrast ridges over the bare hills. Let the wisps break
    # up before reaching the probe and keep the high air blue.
    height = t.math('ADD', h, t.math('MULTIPLY_ADD',dust,.082,-.041))
    def band(z, width):
        offset = t.math('ABSOLUTE',t.math('SUBTRACT',height,z))
        return t.ramp(offset,0.,width,1.,0.)
    a = band(.090,.021)
    b = band(.133,.030)
    weight = t.math('MULTIPLY_ADD', a, .53, b)
    veil = t.math('MULTIPLY',weight,t.ramp(billow.outputs[0],.344,.712,0.,.122))
    haze = t.mix(veil,old,(.541,.546,.553))
    haze.node.label = 'High salt haze'
    t.link(haze,dome.inputs[0])
    import look
    look._layout(next(n for n in nt.nodes if n.type=='OUTPUT_WORLD'))


def _print(scene):
    if not scene.use_nodes:
        return
    # Reduce the modulation around unity without changing the print level.
    grain = scene.node_tree.nodes.get('FILM_lens_grain')
    if grain:
        grain.inputs[0].default_value = .70


def _apron():
    # A gap for the service road and a lower, replacement flood on the
    # north pad. Change the column, leaving lamp heads at full size.
    middle = bpy.data.objects.get('APRON_Day.flood.01')
    if middle:
        middle.location.y += 12.
    short = bpy.data.objects.get('APRON_Day.flood.02')
    if short:
        short.data = short.data.copy()
        for v in short.data.vertices:
            v.co.z -= 2.625*base.smooth(1.,15.,v.co.z)
        short.data.update()

    # Age of the cladding varies by bay. Preserve the grime on the lower
    # course and keep the glints unsaturated on the older sheet metal.
    for name, tint in (
            ('seafoam',(.60,1.07,.89)), ('zincwash',(.67,1.02,.96)),
            ('greenblind',(.66,1.05,.71)), ('tender',(.73,1.12,.77)),
            ('tow',(1.28,1.01,.46)), ('yellowoxide',(1.17,1.03,.71)),
            ('rustred',(1.39,.72,.58)), ('ironwash',(1.09,.88,.73)),
            ('straw',(1.07,.94,.72))):
        m = bpy.data.materials.get('APRON_'+name)
        if not m or not m.use_nodes:
            continue
        nodes = m.node_tree.nodes
        ramp = next((n for n in nodes if n.type=='VALTORGB'),None)
        def shade(c):
            return (*(a*b for a,b in zip(c,tint)),1.)
        if ramp:
            for el in ramp.color_ramp.elements:
                el.color = shade(el.color)
        else:
            color = nodes['Principled BSDF'].inputs['Base Color']
            color.default_value = shade(color.default_value)


def _glazing(scene):
    # One narrow return from the bright east sky swept across the tilted
    # side panes by the pan. No diffuse contribution on the cheek.
    from mathutils import Vector
    panes = [bpy.data.objects.get(base.PREFIX+'.'+tag+'.001')
             for tag in ('SlidingLight','AftLight')]
    if not all(panes) or not scene.get('LOOK_Gando'):
        return
    glass = bpy.data.collections.new('S4_Side glass')
    for pane in panes:
        glass.objects.link(pane)
    ray = Vector((.386, .489, .781)).normalized()
    light = bpy.data.lights.new('S4_Sky return','AREA')
    light.shape = 'RECTANGLE'
    light.size,light.size_y = 18., 2.25
    light.energy = 355.
    light.color = (.69,.86,1.)
    light.diffuse_factor = 0.
    light.cycles.max_bounces = 1
    ob = bpy.data.objects.new(light.name,light)
    scene.collection.objects.link(ob)
    ob.location = base.aircraft_point(245.,6.755,.95,.392) + 63.*ray
    ob.rotation_euler = ray.to_track_quat('Z','Y').to_euler()
    ob.light_linking.receiver_collection = glass


def _bogies():
    # The wind catches each trailing axle as the bogies are unloaded.
    # Let the beam pass its hanging angle once, then damp the return.
    for side, lag, peak in [('P', .9, 5.4), ('S', 0., 6.1)]:
        obj = bpy.data.objects.get(base.PREFIX+'.Truck.'+side)
        if not (obj and obj.animation_data and obj.animation_data.action):
            continue
        fc = obj.animation_data.action.fcurves.find('rotation_euler', index=1)
        if not fc or fc.modifiers:
            continue
        def original(f):
            b = base.beat_frame('S4', f)
            return -base.pitch(b)+radians(4.8*base.smooth(202., 240., b))

        # Leave an existing motion pass on the same part intact.
        if any(abs(fc.evaluate(f) - original(f)) > .00001 for f in range(1, 71)):
            continue
        for key in fc.keyframe_points:
            f = key.co.x-lag
            offset = (peak*base.smooth(2., 22., f)
                      - (peak+1.)*base.smooth(22., 40., f)
                      + 1.42*base.smooth(40., 54., f)
                      - .42*base.smooth(54., 71., f))
            key.co_ui.y += radians(offset)
        fc.update()


def _fringe(scene):
    # Three small clumps on the seaward shoulder, below the airfield.
    # Reuse the live plant meshes, including their bending tips.
    soil = bpy.data.objects.get('VERGE_East • salt shoulder')
    if soil is None:
        return
    forms = sorted((o for o in bpy.data.objects if o.name.startswith('VERGE_') and
                    o.name[6:8].isdigit() and o.type == 'MESH'), key=lambda o: o.name)
    if not forms:
        return
    surface = BVHTree.FromObject(soil, bpy.context.evaluated_depsgraph_get())
    clumps = [(144.2, 1769.74, 15, .71, .53, .82),
              (136.42, 1783.42, 17, .68, .87, .82),
              (141.25, 1803.54, 11, .54, .83, .65)]
    rng = Random(3764)
    for j, (t, s, count, wt, ws, gain) in enumerate(clumps):
        for i in range(count):
            thin = i > 1
            label = rng.choice(('Straw', 'Oat grass', 'Straw')) if thin else ('Thorn', 'Saltbush', 'New shoots')[j]
            possible = [ob for ob in forms if ob.name.endswith(label)]
            if not possible:
                continue
            form = rng.choice(possible)
            x = t + rng.gauss(0., wt if thin else .21)
            y = s + rng.gauss(0., ws if thin else .25)
            root = surface.ray_cast((x, y, 2.), (0., 0., -1.))[0]
            if root is None:
                continue
            p = bpy.data.objects.new('S4_Dry tips %d %02d'%(j,i), form.data)
            scene.collection.objects.link(p)
            p.parent = soil
            p.location = root
            size = gain*rng.uniform(.73,1.6) if thin else gain*rng.uniform(.7,.85)
            p.scale = (size, size*rng.uniform(.87,1.21),size*rng.uniform(.83,1.06))
            p.rotation_euler.z = rng.uniform(-.62, .21)
            # The prevailing wind streams down the runway. The stiffer
            # stems do most of their bending at the tips.
            flex = rng.uniform(.6,1.02) if thin else rng.uniform(.24,.55)
            yaw = rng.uniform(-.12,.07)
            phase = rng.uniform(-.35,.35)-.39*y-.05*x
            for f in range(-1,74,2):
                gust = sin(phase+.159*f)+.47*cos(2.2*phase+.47*f)
                p.rotation_euler.x = flex*(.24+.111*gust)
                p.rotation_euler.y = yaw-.025*flex*gust
                p.keyframe_insert('rotation_euler',frame=f)


def apply():
    scene = bpy.context.scene
    _pan(scene.camera)
    _wheel_faces()
    _air_shapes()
    _air_density()
    _light(scene)
    _high_haze(scene)
    _print(scene)
    _apron()
    _glazing(scene)
    _bogies()
    _fringe(scene)
    import shot_s4_reheat
    shot_s4_reheat.build(scene)
    filmlook.motion_blur(scene, shutter=.123)
    filmlook.quality(scene, 'wide', threshold=.033)
    # Most of the lower field is dry diffuse ground. Keep the first
    # bounce under the aircraft and two specular returns inside the lips.
    c = scene.cycles
    c.max_bounces, c.diffuse_bounces = 6, 1
    c.glossy_bounces, c.transmission_bounces = 2, 5
    scene.frame_set(scene.frame_start)
