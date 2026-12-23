"""Inside the lip. S1, east wall of the launcher, looking into No. 1.

All times are local film frames on the 144 Hz camera. No run-time Python.
"""
from math import cos, sin, radians, pi, exp
from itertools import product
from random import Random

import bpy
from mathutils import Vector
import base
import shared
import craft
import filmlook

FIRST, LAST = -7, 78
MOUNT = (6.59, -.13, -1.94)
AZIMUTH = 313.65               # clockwise from north
ELEVATION = 24.36
PRIME = 34.8
STOP = 6.3


def _camera(scene):
    cam = scene.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    cam.delta_rotation_euler = (0., 0., 0.)
    cam.delta_location = (0., 0., 0.)
    cam.location = MOUNT
    a, b = radians(AZIMUTH), radians(ELEVATION)
    axis = Vector((sin(a)*cos(b), cos(a)*cos(b), sin(b)))
    cam.rotation_euler = axis.to_track_quat('-Z', 'Y').to_euler()
    data.type = 'PERSP'
    data.sensor_width = 36.
    data.sensor_fit = 'HORIZONTAL'
    data.shift_x = data.shift_y = 0.
    data.lens = PRIME
    data.dof.aperture_blades = 8
    data.dof.focus_object = None
    # Bring the plane of best focus forward with the falling embers.
    # Both ends of the metal ellipse stay inside the circle of confusion.
    for f in (FIRST-1, 35, LAST+1):
        data.dof.focus_distance = 4.51 - (f-35)*.0068
        data.keyframe_insert('dof.focus_distance', frame=f)
        print('S1 focus', f, filmlook.dof(cam, 'close', STOP))
    for fc in craft.curves(data):
        for key in fc.keyframe_points:
            key.interpolation = 'LINEAR'
    shared.pad_shiver(cam, LAST-FIRST+1, base.T(FIRST), slow=base.SLOW,
                      site='deck', seed=5060, first_frame=FIRST)
    filmlook.motion_blur(scene, shutter=base.SHUTTER['S1'])
    samples = scene.cycles.samples
    filmlook.quality(scene, 'close')
    scene.cycles.samples = samples
    # Only the first few orders of reflection survive on the dull lining.
    scene.cycles.glossy_bounces = 3


def _light(label, xyz, colour, reach, radius, watts=0., target=None):
    name = 'S1_LAMP_' + label
    lamp = bpy.data.lights.new(name, 'POINT' if target is None else 'AREA')
    ob = bpy.data.objects.new(name, lamp)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = xyz
    lamp.color = colour
    lamp.energy = watts
    lamp.cycles.max_bounces = 1
    lamp.use_custom_distance = True
    lamp.cutoff_distance = reach
    if target is None:
        lamp.shadow_soft_size = radius
    else:
        lamp.shape = 'RECTANGLE'
        lamp.size, lamp.size_y = radius
        ob.rotation_euler = (Vector(target)-Vector(xyz)).to_track_quat('-Z', 'Y').to_euler()
    return ob


def _trim(name, gain):
    ob = bpy.data.objects.get(name)
    if ob is None or ob.type != 'LIGHT':
        return
    light = ob.data
    for fc in craft.curves(light):
        if fc.data_path == 'energy':
            for key in fc.keyframe_points:
                key.co.y *= gain
                key.handle_left.y *= gain
                key.handle_right.y *= gain
            fc.update()
            return
    light.energy *= gain


# The second, slower-breaking sides of the two charges. Frame, number
# of fragments, half-width of the pulse (frames), exposed hot fraction.
SPITS = {
    1: ((30, 15, 2.4, .14), (41, 18, 1.7, .26), (53, 11, 2., .16),
        (60, 28, 2.4, .36), (68, 24, 1.7, .22), (75, 13, 2.6, .15)),
    2: ((19, 9, 1.8, .08), (33, 24, 2.2, .35), (46, 22, 2.8, .26),
        (49, 9, 1.1, .22), (57, 7, 1., .11), (65, 31, 2.1, .42),
        (70, 14, 1.4, .19), (77, 12, 2.5, .25))
}


def _spit(side, f):
    return sum(power*exp(-((f-frame)/width)**2)
               for frame, _, width, power in SPITS[side])


def _contacts():
    # Sample the keyed burn already in the two tablets. Small light sources
    # restore the contribution lost by excluding the grains from light sampling.
    sources = {}
    for engine, i in product((1, 2, 5), (1, 2)):
        tablet = bpy.data.objects.get(f'SPARK_Tablet.{engine}.{i}')
        if not tablet or not tablet.parent:
            continue
        power = next((fc for fc in craft.curves(tablet)
                      if fc.data_path == 'color' and fc.array_index == 3), None)
        if power is None:
            continue
        # The shutter opens on the first bite of the flash mixture.
        # Keep the zero immediately before the first frame.
        for fc in craft.curves(tablet):
            if engine != 1 or fc.data_path != 'color':
                continue
            for k in fc.keyframe_points:
                if abs(k.co.x-1.) < .001:
                    k.co.y = (1., .32, .08, .25 if i == 1 else .21)[fc.array_index]
                if k.co.x > 12.:
                    fresh = _spit(i, k.co.x)
                    if fc.array_index == 3:
                        k.co.y += fresh + .034
                    elif fc.array_index == 1:
                        k.co.y += .43*fresh + .039
                    elif fc.array_index == 2:
                        k.co.y += .15*fresh
            fc.update()
            if fc.array_index in (1,2,3):
                for f in range(73, LAST+2):
                    fresh = _spit(i, f)
                    fc.keyframe_points.insert(f, (1.,.135+.43*fresh,.006+.15*fresh,
                                                  .034+fresh)[fc.array_index])
        port = tablet.parent.matrix_world.translation
        a = (.07 + .5*(engine-1) + (i-1))*pi
        # SPARK's virtual release plane and the actual rolled socket are
        # a few cm apart. Key only the incandescent discharge. Let its hot
        # face advance out of the flare with each pulse, then burn back.
        # The casting and both emitter anchors remain exactly as built.
        radial = Vector((cos(a), sin(a), 0.))
        r = base.F1_D/2 - .056
        out = (radial*r + Vector((0., 0., .49))).normalized()
        rim = radial*r + Vector((0., 0., .18)) - .070*out
        delta = rim - tablet.parent.location
        fitted = .025 < delta.length < .12 and base.BELLS.get(engine) is not None
        if fitted:
            sources[(engine,i)] = (port, delta-.009*out)
            tablet.rotation_euler = (-out).to_track_quat('Z','Y').to_euler()
        glow = None
        if engine == 1:
            origin = port + (delta if fitted else Vector()) - Vector((.074*cos(a), .074*sin(a), .082))
            glow = _light('Tablet.' + str(i), origin, (1., .34, .063), .93, .063)
        for f in range(FIRST-1, LAST+2):
            e = max(0., power.evaluate(f))
            if fitted:
                stroke = .004 + .018*e**.5
                tablet.delta_location = delta - stroke*out
                tablet.scale.z = (.028+stroke)/.028
                tablet.keyframe_insert('delta_location', frame=f)
                tablet.keyframe_insert('scale', index=2, frame=f)
            if glow is not None:
                glow.data.energy = (7.2 if i == 1 else 2.7)*e**.72
                glow.data.keyframe_insert('energy', frame=f)
    return sources


def _reflections():
    # Cold skylight reaching the crimp and the loose pieces of rime through
    # the slot on the right. Warm return off the near liner as filings pass.
    _light('Recess', (6.26, 3.95, .97), (.66, .81, 1.), 5.4, (1.58, .44),
           4.9, (4.7, 1.92, -.26))
    _light('Abutment', (4.06, 2.87, -4.99), (.85, .865, .94), 9., (3.55, 2.23),
           38., (2.44, 3.81, .32))
    glint = _light('Steel return', (0,0,0), (1., .286, .042), 3.6, (.63,.29),
                   target=(4.76, 1.94, .04))
    for f, x, y, z, watts in (
        (FIRST-1, 6.37, 2.58, -.15, 0.), (1., 6.37, 2.58, -.15, 0.),
        (6., 6.37, 2.48, -.31, 4.7), (13., 6.37, 2.09, -.64, 1.5),
        (18., 6.37, 1.93, -.83, .71), (22., 6.37, 1.87, -.75, 2.9),
        (27., 6.37, 1.54, -.58, 7.9), (34., 6.37, 1.02, -.82, 5.1),
        (39., 6.37, .75, -1.04, 3.25), (43., 6.37, .55, -1.22, 5.7),
        (49., 6.37, .28, -1.41, 7.66), (54., 6.37, .59, -1.26, 3.41),
        (61., 6.37, 1.11, -1.47, 6.78), (64.,6.37,1.23,-1.5,4.1),
        (69., 6.37, 1.52, -1.69, 8.55), (LAST+1, 6.37, 1.96, -1.76, 3.9)):
        glint.location = (x,y,z)
        glint.rotation_euler = (Vector((4.76, 1.94, .04))-glint.location).to_track_quat('-Z','Y').to_euler()
        glint.data.energy = watts*2.26
        glint.keyframe_insert('location', frame=f)
        glint.keyframe_insert('rotation_euler', frame=f)
        glint.data.keyframe_insert('energy', frame=f)
    # A softer second image in the crinkles above the bolt line. It comes
    # off the silver of the other extension across the gap. The brightest
    # patch runs across the folds a few frames behind the near bevel.
    aim = Vector((4.19, 1.88, .28))
    echo = _light('Jacket return', (3.36,-.37,1.3), (1., .36, .075),
                  3.85, (1.15, .46), target=aim)
    for f, x, z, power in (
        (FIRST-1,3.36,1.30,0.), (1,3.36,1.30,0.), (5,3.43,1.38,2.95),
        (10,3.85,1.53,1.64), (16,4.28,1.51,.37), (20,4.67,1.40,1.25),
        (26,4.96,1.45,2.74), (30,4.81,1.65,3.76), (36,4.25,1.62,3.15),
        (41,3.65,1.49,2.38), (48,3.31,1.40,3.78), (54,3.45,1.26,1.79),
        (60,3.91,1.21,3.62), (64,4.3,1.17,2.53), (69,4.78,1.09,4.11),
        (74,5.09,1.05,2.31), (LAST+1,5.17,.94,2.99)):
        echo.location = (x,-.37,z)
        echo.rotation_euler = (aim-echo.location).to_track_quat('-Z','Y').to_euler()
        echo.data.energy = power*1.28
        echo.keyframe_insert('location', frame=f)
        echo.keyframe_insert('rotation_euler', frame=f)
        echo.data.keyframe_insert('energy', frame=f)


def _afterglow():
    """Warm secondary flashes in the same extension. Follow the packets
    across the bore, with a wider angular spread as they disintegrate."""
    lamp = bpy.data.objects.get('SPARK_LAMP_Extension.1')
    if not lamp:
        return
    data = lamp.data
    intensity = next(c for c in craft.curves(data) if c.data_path == 'energy')
    # Keep the first two major waves of the original ignition. The late
    # tail of the burn is the integrated image of the two fresh sprays.
    mid = intensity.evaluate(35.)
    old = intensity.evaluate(70.)
    times = (30, 34, 38, 42, 45, 49, 53, 57, 61, 64, 68, 72, 75, 79)
    strength = (1.42,1.26,1.01,1.36,1.1,1.57,1.34,1.18,1.61,1.26,1.65,1.40,1.,1.28)
    # Relative to the nozzle axis, metres. Fire lights the flutes obliquely.
    path = ((-.63,.20,.27),(-.48,.17,.25),(-.39,.09,.22),(-.19,-.08,.19),
            (-.09,-.06,.18),(.1,-.13,.22),(.19,-.14,.26),(.13,.07,.23),
            (-.15,.24,.26),(-.33,.34,.21),(-.51,.27,.25),(-.62,.06,.26),
            (-.56,-.12,.18),(-.36,-.23,.17))
    for owner in (lamp,data):
        for fc in craft.curves(owner):
            if fc.data_path not in ('energy','location','color','shadow_soft_size'):
                continue
            keys=fc.keyframe_points
            for j in reversed(range(len(keys))):
                if keys[j].co.x >= 29.:
                    keys.remove(keys[j],fast=True)
            fc.update()
    # Initial flash at the same shutter sample as the composition.
    # Keep the unlit key just ahead of the opening.
    intensity.keyframe_points.insert(.914,0.)
    intensity.keyframe_points.insert(1.,mid*.21)
    for f, gain, position in zip(times,strength,path):
        lamp.location=position
        lamp.keyframe_insert('location',frame=f)
        data.energy=mid*gain
        data.color=(1., .242+.065*gain, .041+.022*gain)
        data.shadow_soft_size=.25+.068*gain
        for key in ('energy','color','shadow_soft_size'):
            data.keyframe_insert(key,frame=f)
    print('S1 extension watts at 35/70',mid,old,'->',intensity.evaluate(35.),intensity.evaluate(70.))


def _spall(sources):
    """Late shavings from the SAME opposed sockets. Integrate on SPARK's
    capture clock, using the same material grades, drag and contact tests."""
    if (1,2) not in sources:
        return
    import region_spark as pyro
    group = bpy.data.collections['SPARK']
    root = bpy.data.objects['SPARK_F1.1'].parent
    grades = {k:[m for m in bpy.data.meshes if m.name.startswith('SPARK_Filing.'+k)]
              for k in ('Hot','Amber','Cinder')}
    r = Random(110639)

    def toss(side, label, tag, frame, velocity, drag, life, radius, gain, crack=None):
        socket, seat = sources[(1,side)]
        p = socket + seat + Vector([r.uniform(-.005,.005) for _ in range(3)])
        tr = pyro.path(p, velocity, drag, life)
        if len(tr)<3:
            return
        ob = pyro.fragment(group, root, 'S1.'+label, r.choice(grades[tag]), 1, side-1)
        t0 = base.T(frame)
        pyro.animate(ob, tr, radius, radius*r.uniform(3.7,10.), t0, r)
        pyro.cool(ob, tag, t0, tr[-1][0], False, False, False, False, gain, r, crack)

    # Each packet has a different centre. The fine scale stalls near the
    # mouth. A few heavier cuts cross to the opposite side of the ellipse.
    for side, events in SPITS.items():
        for frame, count, width, _ in events:
            heading = pyro.port_angle(1,side-1)+pi+r.uniform(-.42,.28)
            slope = r.uniform(.23,.74)
            for j in range(count):
                phi=r.gauss(heading,.22)
                v=Vector((cos(phi),sin(phi),-max(.13,r.gauss(slope,.21))))
                mass=r.random()**2
                vel=v*r.uniform(8.,17.)
                size=(.00083+.00364*mass)*r.uniform(.79,1.16)
                if frame >= 40:
                    size *= 1.37
                damping=r.uniform(5.,11.)*(1.-.79*mass)
                tag=r.choices(('Hot','Amber','Cinder'),(.30,.53,.17))[0]
                toss(side,f'Vein.{side}.{frame}.{j}',tag,r.gauss(frame,width*.67),vel,
                     damping,r.uniform(.094,.206)+mass*.157,size,.98+.44*mass)

    # A handful of harder fragments from the back cup cut across the
    # line of sight. Solve the drag law for a point near the east wall.
    # None turn toward the camera in flight. The new face flashes once
    # on a breaking shaving, then falls below incandescence.
    camera=bpy.context.scene.camera
    basis=camera.matrix_world.to_3x3()
    origin=sum(sources[(1,2)],Vector())
    for j,(start,end,x,y,d,size) in enumerate((
        (3.,37.,-.24,.04,.89,.0036), (9.5,43.,.29,-.16,.93,.0027),
        (19.,53.,.34,.10,.75,.0048), (22.,58.,-.31,-.17,.63,.0039),
        (26.,61.,.14,-.07,.82,.0025), (32.,68.,.32,-.12,.82,.0038),
        (33.,71.,.23,-.14,.94,.0022), (46.,78.,-.15,.13,.68,.0037))):
        dt=(end-start)/base.RATE
        drag=r.uniform(1.12,1.83)
        point=Vector(MOUNT)+basis@Vector((x,y,-d))
        term=pyro.GRAVITY/drag
        v=term+(point-origin-term*dt)*(drag/(1.-exp(-drag*dt)))
        toss(2,'Oblique.'+str(j),'Amber' if j%3 else 'Hot',start,v,drag,
             dt+.16,size,1.44,(.46,.61) if j in (2,5) else None)


def _handles():
    # LIFE has already integrated these flights on both sides of the edit.
    # Keep its attack, spin and drag. Slide only its shutter-end scale guards.
    for ob in bpy.context.scene.objects:
        if not ob.name.startswith(('LIFE_Plumbing', 'LIFE_Strap', 'LIFE_Thaw')):
            continue
        for fc in craft.curves(ob):
            if fc.data_path != 'scale':
                continue
            for key in fc.keyframe_points:
                x = key.co.x
                if abs(x-.02)<.001 or abs(x-.49)<.001:
                    key.co.x -= 9.
                elif abs(x-70.51)<.001 or abs(x-70.98)<.001:
                    key.co.x += 9.
            fc.update()


def _stocks():
    # A little test heat survives below the clean rolled edge. The temper
    # map is registered to the welds & laps, including the jet-test scars.
    for name in ('Rolled stock', 'Lip sheen', 'Lower straps', 'Smoked liner', 'Liner shingle'):
        mat = bpy.data.materials.get('BELLS_'+name)
        if not mat:
            continue
        tree = mat.node_tree
        tint = next(n for n in tree.nodes if n.label == 'Heat colours on nickel')
        inner = name in ('Smoked liner','Liner shingle')
        palette = (('504E43','484B45','414661','66495B','6D5846','805830','997448')
                   if inner else
                   ('9A967B','807E67','52647C','856071','947159','B08854','C0A36A'))
        for stop,hexcol in zip(tint.color_ramp.elements,palette):
            stop.color = shared._rgba(hexcol)
        if not inner:
            mix = tint.outputs[0].links[0].to_node
            mask = mix.inputs[0].links[0].from_node
            # Distinct stored oxide beneath the seal, less on the roll
            # polished by the seat. Keep the clamp scuffs and cold patch.
            mask.inputs[3].default_value *= 1.51
        elif name=='Smoked liner':
            # Keep the drawing grain in the flutes. Save the additional
            # per-sample distortion on the microscopic scratches alone.
            for n in tree.nodes:
                if n.type=='TEX_NOISE' and n.inputs['Scale'].default_value>80.:
                    n.inputs['Distortion'].default_value=0.
    for key in ('Flash plate','Replaced'):
        mat=bpy.data.materials.get('DECK_'+key)
        if not mat:
            continue
        nodes={n.label:n for n in mat.node_tree.nodes if n.label}
        if 'Ferric stain' not in nodes:
            continue
        # Bring out DECK's old weeps below the liner bolts. Mineral traces
        # and an olive ground where the wet steel has dried. No new paint.
        rust=nodes['Ferric stain']
        rust.inputs[0].links[0].from_node.inputs[1].default_value=1.28
        rust.inputs[2].default_value=shared._rgba('935535')
        nodes['Salt hem'].inputs[2].default_value=shared._rgba('AB9674')
        nodes['Dampening'].inputs[2].default_value=(.365,.328,.306,1.)
        nodes['Baked coating'].inputs[1].default_value=shared._rgba(
            '7D7B68' if key=='Flash plate' else '827B6E')
        nodes['Baked coating'].inputs[2].default_value=shared._rgba('231B1A')


def _foil():
    mat=bpy.data.materials.get('BELLS_Silver jacket')
    if not mat:
        return
    tree=mat.node_tree
    nodes=tree.nodes
    link=tree.links.new
    bs=nodes['Principled BSDF']
    wide=next(n for n in nodes if n.type=='TEX_NOISE' and abs(n.inputs['Scale'].default_value-3.7)<.01)
    # Overlapping foil stock, slight warm darkening on the handled areas.
    # Vary roughness over the same patches. Retain the cool silver ground.
    mask=nodes.new('ShaderNodeMapRange')
    mask.label='S1 | handling film'
    mask.interpolation_type='SMOOTHSTEP'
    for j,x in enumerate((.49,.66,0.,1.),1):
        mask.inputs[j].default_value=x
    link(wide.outputs[0],mask.inputs[0])
    tarnish=nodes.new('ShaderNodeMixRGB')
    tarnish.blend_type='MULTIPLY'
    tarnish.inputs[2].default_value=(.76,.63,.51,1.)
    link(mask.outputs[0],tarnish.inputs[0])
    link(bs.inputs['Base Color'].links[0].from_socket,tarnish.inputs[1])
    link(tarnish.outputs[0],bs.inputs['Base Color'])
    rough=nodes.new('ShaderNodeMath')
    rough.operation='MULTIPLY_ADD'
    rough.inputs[1].default_value=.114
    link(mask.outputs[0],rough.inputs[0])
    link(bs.inputs['Roughness'].links[0].from_socket,rough.inputs[2])
    link(rough.outputs[0],bs.inputs['Roughness'])

    # Four-times broader creases from the supplied embossed foil, between
    # the tailored mesh folds and the two fine layers of relief. Reuse
    # the third bump stage that had added uniform high frequency grain.
    bump=bs.inputs['Normal'].links[0].from_node
    wrinkle=bump.inputs['Normal'].links[0].from_node
    layer=wrinkle.inputs['Normal'].links[0].from_node
    height=layer.inputs['Height'].links[0].from_node
    uv=height.inputs['Vector'].links[0].from_socket
    scale=nodes.new('ShaderNodeVectorMath')
    scale.operation='MULTIPLY_ADD'
    scale.inputs[1].default_value=(.25,.25,1.)
    scale.inputs[2].default_value=(.181,.407,0.)
    link(uv,scale.inputs[0])
    broad=nodes.new('ShaderNodeTexImage')
    broad.image=height.image
    broad.label='S1 | wide folds'
    link(scale.outputs[0],broad.inputs[0])
    link(broad.outputs['Color'],bump.inputs['Height'])
    bump.inputs['Strength'].default_value=.62
    bump.inputs['Distance'].default_value=.0128
    wrinkle.inputs['Strength'].default_value=.43


def _cuts():
    # Phases of the larger fragments tumbling away from the three
    # fittings. Let the open sky catch the fracture, then the flame.
    from mathutils import Quaternion
    for label,axis,angle in (
        ('Plumbing1.00',(0.,0.,1.),.95),
        ('Plumbing2.00',(1.,.3,-.38),.46),
        ('Plumbing3.00',(.1,0.,1.),.74),
        ('Strap00',(0.,0.,1.),.36)):
        piece=bpy.data.objects.get('LIFE_'+label)
        if not piece:
            continue
        shift=Quaternion(Vector(axis).normalized(),angle)
        track=sorted([c for c in piece.animation_data.action.fcurves
                      if c.data_path=='rotation_quaternion'], key=lambda c:c.array_index)
        for pose in zip(*(fc.keyframe_points for fc in track)):
            q=shift @ Quaternion(tuple(k.co.y for k in pose))
            for key,value in zip(pose,q):
                key.co.y=value
        for fc in track:
            fc.update()


def _ice():
    _cuts()
    # The LIFE solids already have a pitted edge, an air side and a wet
    # side. Preserve the back's profile and tumbling dynamics, while making
    # the broad plates read as compact pieces shed from the feed elbow.
    for ob in bpy.context.scene.objects:
        if not ob.name.startswith(('LIFE_Plumbing','LIFE_Strap')):
            continue
        scale = [c for c in craft.curves(ob) if c.data_path=='scale']
        width = max((k.co.y for c in scale for k in c.keyframe_points),default=0.)
        large = width>.04
        for fc in scale:
            # Local Y is across the fracture. Retain about 5 mm of edge
            # on the three largest pieces after narrowing their faces.
            gain = (1.48 if large else 1.24) if fc.array_index==1 else (.595 if large else .84)
            for k in fc.keyframe_points:
                k.co.y *= gain
            fc.update()
    for label, scatter in (
        ('Granular frost',.155),('Fresh break',.09),
        ('Sodden rime',.09),('Spalled powder',.32)):
        material=bpy.data.materials.get('LIFE_'+label)
        if not material:
            continue
        tree=material.node_tree
        p=tree.nodes['Principled BSDF']
        p.inputs['Specular IOR Level'].default_value=.49
        # Compressed patches melt to a clearer glaze than the aerated face.
        wet=p.inputs['Roughness'].links[0].from_node
        if label=='Spalled powder':
            p.inputs['Transmission Weight'].default_value=.21
            for i in (3,4):
                wet.inputs[i].default_value *= .56
        else:
            granular=label=='Granular frost'
            wet.interpolation_type='SMOOTHSTEP'
            for i,v in enumerate((.415,.558,.041,.43 if granular else .222),1):
                wet.inputs[i].default_value=v
            clear=tree.nodes.new('ShaderNodeMapRange')
            clear.interpolation_type='SMOOTHSTEP'
            for i,v in enumerate((.392,.547,.94,.20 if granular else .51),1):
                clear.inputs[i].default_value=v
            tree.links.new(wet.inputs[0].links[0].from_socket,clear.inputs[0])
            tree.links.new(clear.outputs[0],p.inputs['Transmission Weight'])
            p.inputs['Coat IOR'].default_value=1.31
            p.inputs['Coat Weight'].default_value=.38
            p.inputs['Coat Roughness'].default_value=.085
            tint=next(n for n in tree.nodes if n.type=='VALTORGB')
            tint.color_ramp.elements[0].color=(.128,.208,.28,1)
        # Fine, milky backscatter catches the flickering light from
        # *inside* the bell even with the face turned towards the lens.
        mix=next((n for n in tree.nodes if n.type=='MIX_SHADER'),None)
        if not mix:
            soft=tree.nodes.new('ShaderNodeBsdfTranslucent')
            soft.inputs[0].default_value=(.9,.94,.96,1.)
            tree.links.new(p.inputs['Normal'].links[0].from_socket,soft.inputs['Normal'])
            mix=tree.nodes.new('ShaderNodeMixShader')
            tree.links.new(p.outputs[0],mix.inputs[1])
            tree.links.new(soft.outputs[0],mix.inputs[2])
            tree.links.new(mix.outputs[0],tree.nodes['Material Output'].inputs['Surface'])
        mix.inputs[0].default_value=scatter
        # Thin ice transmits light through its reverse face. Keep an
        # attenuated shadow for that direct light, including the hot jets
        # of filings on the far side of the debris.
        ray=tree.nodes.new('ShaderNodeLightPath')
        passage=tree.nodes.new('ShaderNodeBsdfTransparent')
        passage.inputs[0].default_value=(.76,.8,.82,1.)
        shadow=tree.nodes.new('ShaderNodeMixShader')
        tree.links.new(ray.outputs['Is Shadow Ray'],shadow.inputs[0])
        tree.links.new(mix.outputs[0],shadow.inputs[1])
        tree.links.new(passage.outputs[0],shadow.inputs[2])
        tree.links.new(shadow.outputs[0],tree.nodes['Material Output'].inputs['Surface'])


def _grains(sources):
    # Hold a little more radiating surface in the tiny shavings at this angle.
    for ob in bpy.context.scene.objects:
        if not ob.name.startswith('SPARK_') or ob.get('engine') not in (1,2,5):
            continue
        curves = craft.curves(ob)
        # Blend into the unchanged ballistic paths over the first ~3
        # frames. Preserve the initial spread across the crumbling face.
        xyz = sorted((fc for fc in curves if fc.data_path == 'location'),
                     key=lambda fc: fc.array_index)
        outlet = (ob.get('engine'), ob.get('source'))
        if len(xyz) == 3 and outlet in sources:
            port, offset = sources[outlet]
            for pts in zip(*(fc.keyframe_points for fc in xyz)):
                distance = (Vector(tuple(p.co.y for p in pts))-port).length
                if distance > .5:
                    continue
                correction = offset*(1.-shared._ease(distance/.5))
                for pt, d in zip(pts, correction):
                    pt.co.y += d
            for fc in xyz:
                fc.update()
        if ob.get('engine') != 1:
            continue
        for fc in curves:
            if fc.data_path != 'scale':
                continue
            factor = 1.22 if fc.array_index == 2 else 1.24
            if ob.name.startswith(('SPARK_Grit','SPARK_Powder')):
                factor *= 1.31
            for key in fc.keyframe_points:
                key.co.y *= factor
            fc.update()


def apply():
    scene = bpy.context.scene
    _camera(scene)
    bpy.context.view_layer.update()
    _trim('LOOK_East slot', .54)
    _trim('BASE_LAMP_Sun', .72)
    _trim('SPARK_LAMP_Extension.1', 1.08)
    for i in (2,5):
        _trim('SPARK_LAMP_Extension.' + str(i), .76)
    sources = _contacts()
    _reflections()
    _handles()
    _grains(sources)
    _stocks()
    _foil()
    _ice()
    _afterglow()
    _spall(sources)
    scene.view_settings.exposure += .09
