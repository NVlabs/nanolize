"""Tranquility Base | S4 | The fixed stone.

158 played frames. The lens stays bolted down through the clearance fronts.
Local detail on the south return of the stone and the lowest flying grains.
"""
import math
import random

import bpy
import numpy as np
import base as B
import filmlook
import shot_s4_flight as flight
from mathutils import Vector, Quaternion, Matrix


def frame_stone(camera, eye, aim, lens, focus, stop):
    camera.animation_data_clear()
    camera.constraints.clear()
    camera.rotation_mode = 'QUATERNION'
    camera.location = eye
    camera.rotation_quaternion = (Vector(aim) - Vector(eye)).to_track_quat('-Z', 'Y')
    data = camera.data
    data.animation_data_clear()
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = lens
    data.shift_x, data.shift_y = 0., 0.
    data.dof.focus_object = None
    data.dof.focus_distance = focus
    data.dof.aperture_blades = 9
    data.dof.use_dof = True
    data.dof.aperture_fstop = stop
    print('S4 lens', lens, focus, stop)


def apply():
    scene = bpy.context.scene
    # This cut has five more frames leading into the same J353 cue.
    # Move only the J clock. Everything continues to run at 24 fps.
    scene.frame_end = 158
    scene['J_start'] = B.CUTOFF - flight.CUT + 1
    B._offset_actions(scene['J_start'] - 1)
    scene.frame_set(1)
    # Keep the cleft just right of centre, and both illuminated toes in
    # the same plane of acceptable focus as the near edge of the crown.
    frame_stone(scene.camera, (-15.883, 2.009, 1.187), (-17.610, 3.388, .072),
                94., 2.391, 16.)
    filmlook.quality(scene, 'close')
    scene.view_settings.exposure = 2.53
    filmlook.motion_blur(scene, shutter=.25)
    _light_and_rock(scene)
    _fragments(scene)
    _clearance(scene)
    _sprays(scene)
    _saltation(scene)
    _near_grains(scene)
    flight.continue_flight(scene)


def _light_and_rock(scene):
    # Allow a little more return from sunlit regolith seen in diffuse
    # reflection. Leave the direct exposure and the one Sun unchanged.
    for mat in B.ob(B.GROUND).data.materials:
        if not mat or not mat.name.startswith('GRIT_'):
            continue
        tree = mat.node_tree
        p = next((n for n in tree.nodes if n.label.endswith('Fine bed')), None)
        if not p or not p.inputs['Base Color'].is_linked:
            continue
        col = p.inputs['Base Color']
        src = col.links[0].from_socket
        ray = tree.nodes.new('ShaderNodeLightPath')
        ray.location = (-310, 4320)
        gain = tree.nodes.new('ShaderNodeMath')
        gain.location = (-50, 4250)
        gain.operation = 'MULTIPLY_ADD'
        tree.links.new(ray.outputs['Is Diffuse Ray'], gain.inputs[0])
        gain.inputs[1].default_value = .32
        gain.inputs[2].default_value = 1.
        tint = tree.nodes.new('ShaderNodeVectorMath')
        tint.location = (165, 4250)
        tint.operation = 'SCALE'
        tint.label = 'S4 Sun bounced from the fines'
        tree.links.new(src, tint.inputs[0])
        tree.links.new(gain.outputs[0], tint.inputs['Scale'])
        tree.links.new(tint.outputs[0], col)

    if scene.use_nodes:
        balance = scene.node_tree.nodes.get('LOOK_Balance')
        if balance:
            # Open the bottom end of the print without a black pedestal.
            for e in balance.color_ramp.elements:
                t = e.position ** 2.5
                value = .023*t/max(1.e-6, 1.-t)
                amount = 1.+.47/(1.+(value/.0018)**2)
                e.color = tuple(amount*v for v in e.color[:3])+(1.,)

    rock = B.ob(B.ROCK)
    if not rock.data.attributes.get('STONE_Patina'):
        return
    import region_stone as R
    m = rock.data
    # Work in the stone builder's millimetre survey, including the darker
    # wall of the smaller lobe. No disturbance of the contact contour.
    def read(arr, prop, n=3):
        x = np.empty((len(arr), n), np.float32)
        arr.foreach_get(prop, x.ravel())
        return x
    def put(arr, prop, x):
        arr.foreach_set(prop, np.ascontiguousarray(x, dtype='f').ravel())
    p = (read(m.vertices,'co') - R.CENTRE)*1000
    x,y,z = p.T
    patina = m.attributes['STONE_Patina'].data
    rgb = read(patina,'vector')
    br = m.attributes['STONE_Break'].data
    power = read(br,'value',1)[:,0]
    smooth, field = R.smooth, R.field
    side = smooth(-176,-225,y)*smooth(73,8,x)*smooth(-15,45,z)
    side *= smooth(246,188,z)
    # Darker crushed matrix on the sheltered faces toward the interior.
    inside = smooth(-28,1,y)*smooth(88,23,y)*smooth(197,105,x)
    inside *= smooth(165,125,z)
    # Two fracture scales in the unlit south wall. Vary the mineral
    # reflectance with the fracture, using the same fields in the relief.
    big = field(p,32.,109)
    chips = field(p,9.7,147,True)
    fleck = field(p,3.9,728)
    ridge = z - .39*x + 5.*big + 1.4*chips + .67*fleck
    scar = ridge - 133.
    branch = x+.27*z+28.-3.*big-2.*chips-.75*fleck
    fork = smooth(110.,85.,z)*smooth(18.,46.,z)
    seam = np.exp(-(scar/3.7)**2)*smooth(-170.,-75.,x)
    seam += .84*fork*np.exp(-(branch/4.1)**2)
    fault = m.attributes['STONE_Cleavage'].data
    line = read(fault,'vector')
    d = np.where((fork>.04)&(abs(branch)<abs(scar)),branch,scar)
    on = side > .15
    line[on,0] = np.clip(d[on]/1.87,-2.5,2.5)
    line[on,1] = side[on]*np.where((d==branch)[on],fork[on],smooth(-172,-76,x[on]))
    put(fault,'vector',line)
    # A few chips have come away along a transverse parting.
    lip = R.stain(p,(-85,-226,95),(56.,62.,54.))
    step = smooth(-6.,2.,branch)*smooth(37.,3.,branch)*lip
    tear = smooth(-5.,4.,scar)*smooth(30.,3.,scar)
    pits = np.maximum(0.,-chips-.55)**1.5
    cut = 1.52*big + 1.66*chips + .69*fleck - 2.5*seam - 1.8*pits - 8.5*step + 4.7*tear
    pos = read(m.vertices,'co')
    pos[:,1] -= .001*side*cut
    put(m.vertices,'co',pos)
    put(br,'value',power + .39*side)
    hue = np.tanh(.85*big+.36*chips+.44*(power-.76))
    rgb *= (1. + hue[:,None]*np.array([.084,.006,-.084]))
    rgb *= (1. - .63*inside)[:,None]
    rgb *= (1. + side*np.clip(.68+.57*big+.46*chips+.25*fleck + .91*tear
                              -1.74*seam-.64*pits - .67*step,-.90,2.1))[:,None]
    put(patina,'vector',rgb)
    m.update()


def _fragments(scene):
    """Two outlying chips, split from the same basalt. Keep their survey
    centres, turn the inner chip down on its side, weather the outer cap."""
    talus = next((o for o in scene.objects if o.name.startswith('GRIT_Talus')),None)
    if not talus:
        return
    import region_grit as G
    v = talus.data.vertices
    start = 0
    for i,(part,faces) in enumerate(G.original_islands(talus.data)):
        if i in (G.RIGHT_INNER, G.RIGHT_OUTER):
            mid = .5*(part.max(0)+part.min(0))
            bed = B.height(*mid[:2])
            q = part-mid
            if i == G.RIGHT_INNER:
                rot = Matrix.Rotation(math.radians(58.),3,'Y')
                rot = Matrix.Rotation(math.radians(27.),3,'Z') @ rot
                q = (q @ np.array(rot).T)*(.65,.51,.47)
                mid[2] = bed-.008
            else:
                # A sloping plane of spallation across the high tip.
                q[:,2] -= .78*np.maximum(0., q[:,2]+q[:,0]*.88-q[:,1]*.33-.021)
                q *= (.89,.78,.61)
                mid[2] = bed-.002
            for j,pt in enumerate(q+mid):
                v[start+j].co = pt
        start += len(part)
        if i >= max(G.RIGHT_INNER,G.RIGHT_OUTER):
            break
    talus.data.update()


def _clearance(scene):
    # The camera can see the grains between it and the rock. Keep their
    # thin mean stratum out of the bounce paths, even in the long hold.
    sheet = B.ob(B.DUST)
    sheet.visible_diffuse = False
    sheet.visible_glossy = False
    # Leave the carrier in place. Its opacity depends on launch radius
    # and time. No visibility key takes away a partially cleared view.
    for ob in (sheet, scene.objects.get('LIFE_West')):
        if ob and ob.animation_data:
            act = ob.animation_data.action
            for fc in list(act.fcurves):
                if fc.data_path == 'hide_render':
                    act.fcurves.remove(fc)
            ob.hide_render = False
    tree = sheet.active_material.node_tree
    # The broad fan is at its very edge here. Retain the resolved
    # portion in LIFE, with only a weak mean optical depth above it.
    # Outward speed at this angle puts the first opening at played 27.
    for fc in tree.animation_data.action.fcurves:
        if 'Core.Clearance' in fc.data_path:
            fc.keyframe_points[-1].co.y = 50.5 - .5
            fc.update()
    mix = next(n for n in tree.nodes if n.type == 'MIX_SHADER')
    alpha = mix.inputs[0]
    scale = tree.nodes.new('ShaderNodeMath')
    scale.operation = 'MULTIPLY'
    scale.location = (mix.location.x-188,mix.location.y+214)
    scale.label = 'S4 Openings in high fan'
    tree.links.new(alpha.links[0].from_socket,scale.inputs[0])
    skim = next((n for n in tree.nodes if n.type == 'ATTRIBUTE' and
                 n.attribute_name.endswith('Skim')),None)
    if skim:
        # Let the crown stand clear. The film of grains closest to the
        # bed is interrupted by the actual wake of the rock.
        ratio = tree.nodes.new('ShaderNodeMath')
        ratio.operation = 'MULTIPLY_ADD'
        ratio.location = (scale.location.x-200,scale.location.y+100)
        tree.links.new(skim.outputs['Fac'],ratio.inputs[0])
        ratio.inputs[1].default_value = .032
        ratio.inputs[2].default_value = .004
        tree.links.new(ratio.outputs[0],scale.inputs[1])
    else:
        scale.inputs[1].default_value = .56
    tree.links.new(flight.distribution(tree, skim, scale.outputs[0]), alpha)

    west = scene.objects.get('LIFE_West')
    if west:
        a = west.data.attributes['LIFE_Weight'].data
        w = np.empty(len(a), np.float32)
        a.foreach_get('value',w)
        w *= .41
        a.foreach_set('value',w)


def _sprays(scene):
    """The last grains seen between the upper and lower sheets.

    Small bursts from the same annulus as LIFE, each on one ballistic path.
    Angles go north from west. Subtract flight time from each crossing
    to find the source position. Cut the supply at played 19.
    """
    west = scene.objects.get('LIFE_West')
    if not west or not west.active_material:
        return
    mat = west.active_material
    if not mat.node_tree or not any(getattr(nd, 'attribute_name', '') == 'LIFE_Weight'
                                    for nd in mat.node_tree.nodes):
        return

    g = B.GRAVITY_MOON
    source = scene.objects.get(B.DUST)
    anim = source.animation_data if source else None
    path = {}
    if anim and anim.action:
        path = {c.array_index: c for c in anim.action.fcurves if c.data_path == 'location'}
    cutoff = flight.CUT
    # Local crossing frame, radius in m, bearing and elevation in degrees,
    # speed in m/s, relative density. The comb rides below the main 2.6°
    # sheet, in the same band as LIFE's resolved upper concentrations.
    comb = ((-7, 17.1, 9.82, 1.62, 58., .6),
            (-4, 17.2, 9.49, 1.54, 57.5, .75),
            (-1, 17.05, 9.59, 1.56, 58., .92),
            (1, 17.02, 9.77, 1.54, 58.4, .57),
            (2, 17.06, 9.66, 1.52, 57.7, .74),
            (5, 17.17, 9.16, 1.68, 57.2, .89),
            (8, 17.03, 9.32, 1.53, 59., .60),
            (10, 17.15, 9.56, 1.68, 57.7, .89),
            (12, 16.97, 9.89, 1.54, 56.6, .63),
            (16, 17.09, 9.78, 1.62, 58.9, .72),
            (19, 17.19, 9.62, 1.61, 57., .69),
            (21, 17.09, 9.74, 1.57, 57.6, .96))
    wake = ((-6, 17.8, 9.92, .84, 39., .57),
            (-2, 17.6, 12.26, .91, 40., .68),
            (1, 17.77, 9.95, .75, 42., .9),
            (4, 17.68, 12.19, .91, 39., .72),
            (9, 17.91, 9.92, .82, 40., .81),
            (13, 17.65, 9.81, .87, 41., .72),
            (16, 17.8, 12.32, .86, 40., .8),
            (19, 17.67, 9.73, .92, 39., .87),
            (21, 17.84, 12.23, .79, 40., .88),
            (22, 17.71, 9.81, .91, 41.4, 1.),
            (23, 17.79, 12.22, .87, 40.1, .89),
            (24, 17.73, 9.82, .85, 40.6, 1.11),
            (25, 17.94, 10.02, .85, 38.8, .81))

    # The low population spreads on the ground side of the two lobes.
    # Short denser groups interspersed with exceptionally clear windows.
    def branches():
        rng = random.Random(1263)
        for f in range(-8,26):
            for j,axis in enumerate((9.65,12.93,10.36)):
                offset = .38*math.sin(.64*f+j) + rng.gauss(0.,.09)
                amp = (.43+.36*math.cos(.94*f+1.4*j)) * rng.uniform(.65,1.26)
                if f == 1 or f == 14 or f >= 21:
                    amp += .35
                yield (f, rng.uniform(17.60,18.10) if j != 2 else rng.uniform(17.24,17.52), axis+offset,
                       rng.uniform(.61,.84), rng.uniform(38.6,41.2), amp)

    coll = bpy.data.collections.new('S4_Ejecta')
    scene.collection.children.link(coll)
    profile = ((-.54, .02, 0.), (-.23, .91, .65), (.05, 1., 1.),
               (.36, .69, .6), (.56, .08, 0.))
    for low, groups in ((False, comb), (True, wake), (True, tuple(branches()))):
        for mark, r, bearing, angle, speed, gain in groups:
            # The event table is in the delivered source numbering.
            mark += cutoff - 14
            launch = mark - r * B.FPS / speed
            if launch > cutoff:
                continue
            name = ('S4_Skim ' if low else 'S4_Comb ') + str(mark)
            wide = low and groups is not wake
            rng = random.Random(20170357 + 100*low + mark + round(1000*bearing))
            u = rng.uniform
            theta = math.radians(bearing)
            lane = Vector((-math.cos(theta), math.sin(theta), 0.))
            across = Vector((-lane.y, lane.x, 0.))
            vz = speed * math.tan(math.radians(angle))
            origin = Vector(B.DUST_FINAL)
            for axis, curve in path.items():
                origin[axis] = curve.evaluate(launch)
            # Match the drop in the grazing population in shared.dust_sheet.
            if low:
                origin.z -= .092
            tangent = lane + Vector((0., 0., (vz - g*r/speed)/speed))
            verts, faces, weights = [], [], []
            for i in range(48 if wide else 17):
                side = rng.gauss(0., .041 if low else .032)
                drift = across*side + Vector((0., 0., rng.gauss(0., .014)))
                centre = tangent*rng.gauss(0., .162) + drift
                slope = tangent + drift/r + across*rng.gauss(0., .013)
                width = .00043 + .0032*rng.random()**2
                if wide and i%4 == 0:
                    width += u(.004,.013)
                length = .009+.139*rng.random()**1.8
                if width > .005:
                    length += u(.03,.17)
                tilt = u(-.38, .32)
                edge = across*math.cos(tilt)+Vector((0., 0., math.sin(tilt)))
                strength = gain * u(.06, .29) * math.exp(-260*side*side)
                if not low:
                    strength *= .48
                if width > .003:
                    strength *= .61
                if wide:
                    strength *= 1.24
                k = len(verts)
                for t, w, al in profile:
                    p = centre + slope*(length*t)
                    for s in (-1, 0, 1):
                        verts.append(p + edge*(w*s*width))
                        weights.append(strength*al if not s else 0.)
                for j in range(k, k+12, 3):
                    faces.extend(((j, j+3, j+4, j+1), (j+1, j+4, j+5, j+2)))
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(verts, [], faces)
            # Reuse the light and wake masks in the LIFE material. The
            # keys here apply only to these additional grains.
            weight = mesh.attributes.new('LIFE_Weight', 'FLOAT', 'POINT')
            weight.data.foreach_set('value', weights)
            skim = mesh.attributes.new('LIFE_Skim', 'FLOAT', 'POINT')
            skim.data.foreach_set('value', [float(low)] * len(verts))
            mesh.materials.append(mat)
            o = bpy.data.objects.new(name, mesh)
            coll.objects.link(o)
            o.parent = B.ob(B.STAGE)
            o.visible_shadow = False
            o.visible_diffuse = False
            for when,off in ((mark-2,True),(mark-1,False),(mark+1,False),(mark+2,True)):
                o.hide_render = off
                o.keyframe_insert('hide_render',frame=when)
            # Track through the shutter, entering and leaving out of view.
            for df in (-2., -1., -.125, 0., .125, 1., 2.):
                f = mark + df
                dt = (f-launch)/B.FPS
                o.location = origin + lane*(speed*dt) + Vector((0., 0., (vz-.5*g*dt)*dt))
                o.keyframe_insert('location', frame=f)
            o.animation_data.action.name = name+' trajectory'
            for fc in o.animation_data.action.fcurves:
                for kf in fc.keyframe_points:
                    kf.interpolation = 'LINEAR'


def _saltation(scene):
    """Coarse end of LIFE's near-ground stream. Angular aggregates break
    loose together, in patches, and spend their last skips in the lee of
    the fine ripples. Bake travel, landing and roll against the real bed.
    Times below are shot frames, with full continuation into the handles.
    """
    life = bpy.data.collections.get('LIFE')
    grit = scene.objects.get('GRIT_Coarse grains')
    if not life or not grit:
        return
    import bmesh
    rng = random.Random(3907)
    timings = random.Random(353)
    u = rng.uniform
    # A small family of flattish, fractured crumbs, reused in different
    # proportions. The angular edges catch the sun as the clods turn.
    chips = []
    for i in range(13):
        mesh = bpy.data.meshes.new('LIFE_S4 coarse fraction %02d'%i)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=.50)
        sy,sz = u(.61,.89),u(.46,.82)
        for v in bm.verts:
            x,y,z = v.co * u(.86,1.13)
            z = max(-.36+y*.14,min(z, .41+x*.34-y*.12))
            v.co = Vector((x+y*.18,sy*y,sz*z))*.008
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(grit.active_material)
        a = mesh.attributes.new('GRIT_Flour','FLOAT','POINT')
        for pt in a.data:
            pt.value = u(.28,.84)
        chips.append(mesh)

    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    floor = BVHTree.FromObject(B.ob(B.GROUND),dg)
    talus = BVHTree.FromObject(next(o for o in scene.objects if o.name.startswith('GRIT_Talus')),dg)
    worn = flight._spalls(chips,1)
    def surface(p):
        q,n,_,_ = floor.ray_cast((p.x,p.y,1.),(0,0,-1))
        return q,n

    # Endpoints along three low ripples. Avoid crossing the fixed talus
    # and leave a quiet expanse in front of the actual contact.
    pockets = ((.003,-.353,.054,.026,20,.77),(-.093,-.378,.026,.018,9,.68),
               (.319,.022,.037,.015,17,.73),(.388,.047,.032,.013,8,.57),
               (.114,.409,.082,.044,24,.89), (.040,.447,.043,.020,10,.74),
               (-.52,.681,.086,.041,18,.93))
    placed = []
    origin = Vector((*B.STONE_XY,0.))
    for x,y,wx,wy,count,scale in pockets:
        for i in range(count):
            size = scale*(.0019+.0109*rng.random()**1.34)
            for attempt in range(11):
                end = origin+Vector((rng.gauss(x,wx),rng.gauss(y,wy),0.))
                if all((end-other).length > .60*(d+size) for other,d in placed):
                    break
            else:
                continue
            placed.append((end,size))
            # Momentum is outward. The last two light skips and the slide
            # after them lose speed. No air resistance or hanging cloud.
            angle = math.atan2(end.y,end.x) + rng.gauss(0.,.098)
            lane = Vector((math.cos(angle),math.sin(angle),0.))
            axis = Vector((-lane.y,lane.x,0.))
            length = u(.078,.180)
            # Keep each original seed and resting place. One or two
            # shallow bounds carry the already moving clods on beyond
            # the last fast train. They lose speed at each contact.
            first = u(17.2,25.) + (flight.CUT - 14)
            span = u(14.,23.)
            stop = first + 3. + timings.uniform(0.,26.)**1.08
            start = stop - span
            back = math.ceil((start+10.)/8.)
            timeline = tuple((start-8.*i, -.69*i) for i in range(back, 0, -1))
            timeline += ((start,0.),(start+span*.36,.535),
                         (start+span*.65,.837),(stop,1.))
            # Choose an unobstructed approach to the same pocket. The
            # earlier strokes extend upstream beyond the delivered ones.
            for delta in (0.,.048,-.048,.092,-.092,.14,-.14):
                test = Vector((math.cos(angle+delta),math.sin(angle+delta),0.))
                first_pos = timeline[0][1]
                for frac in np.linspace(first_pos,1.,max(3,round((1.-first_pos)*length/.005))):
                    v = end+test*((frac-1.)*length)
                    v.z=surface(v)[0].z
                    if talus.ray_cast(v, (0,0,1.))[0] is not None:
                        break
                else:
                    lane=test
                    axis=Vector((-lane.y,lane.x,0.))
                    break
            obj = bpy.data.objects.new('LIFE_S4 leaping grit',rng.choice(worn if size>.004 else chips))
            life.objects.link(obj)
            obj.parent = B.ob(B.STAGE)
            obj.scale = (size/.008,)*3
            obj.rotation_mode = 'QUATERNION'
            rough = [v.co/.008 for v in obj.data.vertices]
            tumble = min(u(.20,.41)*length/size,9.)
            finish = Quaternion((0.,0.,1.),u(-math.pi,math.pi))
            def pose(frac):
                q,n = surface(end+(frac-1.)*length*lane)
                rot = Quaternion(axis,tumble*(frac-1.)) @ finish
                bottom = min(n.dot(rot @ v) for v in rough)
                q.z -= size*(bottom+.084)/max(.5,n.z)
                return q,rot
            for leg,((a,lo),(b,hi)) in enumerate(zip(timeline,timeline[1:])):
                p0 = pose(lo)[0]
                p1 = pose(hi)[0]
                steps = math.ceil(b-a)
                for j in range(steps+1):
                    t = j/steps
                    if leg == len(timeline)-2:
                        t *= 2.-t
                    q,rot = pose(lo+t*(hi-lo))
                    if leg < len(timeline)-2:
                        hop = .5*B.GRAVITY_MOON*((b-a)/B.FPS)**2*t*(1.-t)
                        q.z = max(q.z,p0.z*(1.-t)+p1.z*t+hop)
                    obj.location = q
                    obj.rotation_quaternion = rot
                    f = a+(b-a)*j/steps
                    obj.keyframe_insert('location',frame=f)
                    obj.keyframe_insert('rotation_quaternion',frame=f)
            B._linear(obj)


def _near_grains(scene):
    """Little friable clumps on the near bank. Use the bed's own texture."""
    fines = scene.objects.get('GRIT_Coarse grains')
    surface = scene.objects.get(B.GROUND)
    if not fines or not fines.active_material or not surface:
        return
    rng = random.Random(214701)
    u = rng.uniform
    verts, faces, flour = [], [], []
    # Silt built up unevenly at the two lobes. Layout distances in mm from
    # the shared survey mark. The banks and the broken edge stay put.
    pockets = (
        (140,   4,  8,  4, -.25, 25, .93),
        (172,  -6, 13,  9, -.28, 54, .94),
        (189,  -9, 14,  6,  .43, 32, .95),
        (198,  -1,  9,  5,  .39, 31, .87),
        (217,  11, 10,  5,  .72, 20, 1.01),
        (222, -29, 11,  8,  .85, 13, .86),
        (149, -169,  8, 12, -.14, 32,  .84),
        (121, -209,  5, 10, -.51, 33, 1.06),
        (118, -234,  7,  7,  .27, 21, .96),
        (126, -244, 13,  7, -.42, 17,  .86),
        (228,  36,  8,  6,  .46, 16,  .74),
        (234,  44,  6,  8, 1.17, 22,  .63),
    )
    used = []
    for x0, y0, rx, ry, phase, n, scale in pockets:
        cp, sp = math.cos(phase), math.sin(phase)
        for i in range(n):
            dx, dy = rng.gauss(0, rx), rng.gauss(0, ry)
            xm, ym = x0+cp*dx-sp*dy, y0+sp*dx+cp*dy
            rad = scale*(.37+1.71*rng.random()**3)
            if any((a-xm)**2+(b-ym)**2 < (.74*(rad+c))**2 for a, b, c in used):
                continue
            used.append((xm, ym, rad))
            x = B.STONE_XY[0] + xm*.001
            y = B.STONE_XY[1] + ym*.001
            hit, base, normal, _ = surface.ray_cast((x, y, 1.), (0, 0, -1))
            if not hit:
                continue
            tilt = normal.to_track_quat('Z', 'Y')
            count = rng.choice((5, 6, 6, 7, 8))
            rot = phase + u(-1.4, 1.4)
            co, si = math.cos(rot), math.sin(rot)
            rad *= .001
            narrow = u(.48, .98)
            high = rad*u(.24, .88)
            slope = u(-.3, .46)
            poly = []
            start = len(verts)
            for j in range(count):
                a = (j+u(-.3, .3))*math.tau/count
                v = u(.7, 1.18)
                poly.append((math.cos(a)*v, math.sin(a)*v*narrow))
            for size, z in ((.85, -.91), (1., .32), (.65, .88)):
                for ax, ay in poly:
                    r = rad*size*u(.87, 1.11)
                    h = high*(z+ax*slope+u(-.21, .18))
                    delta = Vector((r*(ax*co-ay*si), r*(ax*si+ay*co), h))
                    verts.append(base + tilt @ delta)
                    flour.append(u(.53, .99) if z < .7 else u(.19, .68))
            for j in range(count):
                for row in (0, count):
                    a, b = start+row+j, start+row+(j+1)%count
                    faces.append((a, b, b+count, a+count))
            faces.append(tuple(start+j for j in reversed(range(count))))
            faces.append(tuple(start+2*count+j for j in range(count)))
    mesh = bpy.data.meshes.new('S4_Near fines')
    mesh.from_pydata(verts, [], faces, shade_flat=False)
    mesh.attributes.new('GRIT_Flour', 'FLOAT', 'POINT').data.foreach_set('value', flour)
    mesh.materials.append(fines.active_material)
    obj = bpy.data.objects.new(mesh.name, mesh)
    obj.parent = surface
    scene.collection.objects.link(obj)
