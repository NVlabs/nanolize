"""Proved. A bolted camera sits just under the west rim of the working rail."""
import math
import bpy
from mathutils import Vector, Quaternion, Euler

import base
import filmlook
import shared


def _ease(a, b, f):
    t = max(0., min(1., (f-a)/(b-a)))
    return t*t*(3. - 2.*t)


def _mount(f):
    """Small, damped deflections of the bolted head as each impulse arrives."""
    bend = 0.
    for start, impulse in ((25, .00023), (46, -.00042), (54, .00078)):
        t = f - start
        if 0 < t < 15:
            bend += impulse * math.sin(t*1.18) * math.exp(-.316*t) * (1-_ease(9,15,t))
    return Quaternion((1., -.38, .19), bend)


def _camera(s):
    cam = s.camera
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    d.lens = 35.
    d.sensor_width = 36.
    d.sensor_fit = 'HORIZONTAL'
    d.clip_start, d.clip_end = .025, 1.e9
    d.dof.focus_object = None
    d.dof.aperture_blades = 9
    filmlook.dof(cam, 'close', fstop=10.5)

    # Arrive under the hook, ease forward and settle onto the shaft.
    for f in range(1, 70):
        travel = _ease(-12, 62, f)
        follow = _ease(16, 54, f)
        loc = Vector((-4.55, -5.324, 4.436)).lerp(Vector((-4.43, -5.313, 4.369)), travel)
        aim = Vector((-2.335, -4.200 - .058*travel, 4.487 - .059*follow))
        cam.location = loc
        cam.rotation_quaternion = (base.camera_rotation(loc, aim, (0,0,1))
                                   @ Quaternion((0,0,1), math.radians(3.3)) @ _mount(f))
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        d.dof.focus_distance = 2.40 - .118*travel - .061*_ease(48, 66, f)
        d.keyframe_insert('dof.focus_distance', frame=f)
    for owner in (cam, d):
        for curve in owner.animation_data.action.fcurves:
            for pt in curve.keyframe_points:
                pt.interpolation = 'LINEAR'


def _trim(name, fac):
    ob = bpy.data.objects.get(name)
    if ob and ob.type == 'LIGHT':
        ob.data.energy *= fac


def _reflection(s, name, origin, target, watts, size, color, cone, angle=0.):
    data = bpy.data.lights.new("S3_"+name, 'AREA')
    data.shape = 'RECTANGLE'
    data.energy = watts
    data.size, data.size_y = size
    data.spread = math.radians(cone)
    data.color = color
    data.cycles.max_bounces = 1
    ob = bpy.data.objects.new(data.name, data)
    s.collection.objects.link(ob)
    ob.location = origin
    ob.rotation_euler = (Vector(target)-Vector(origin)).to_track_quat('-Z','Y').to_euler()
    ob.rotation_euler.rotate_axis('Z', math.radians(angle))
    return ob


def _light(s):
    # Keep the door and roof floods from filling the throat. Let the
    # southwest work head and its reflected strips describe the joint.
    _trim('OPTICS_LAMP_Flood', .50)
    _trim('OPTICS_LAMP_Graze', .20)
    _trim('OPTICS_LAMP_Inspect', .64)
    _trim('LOOK_Guide lip', .78)
    _trim('LOOK_Cross rail', 1.43)
    _trim('LOOK_Louvre', .24)
    _trim('LOOK_Sill', .72)
    _trim('OPTICS_LAMP_Task', .29)
    pulse = bpy.data.objects.get('MO2_latch_pulse')
    if pulse:
        # Hide the direct image of the amber lamp behind the proof visor.
        pulse.location.z += .54
    _reflection(s, 'Upper louvre', (-3.89, -4.765, 5.53), (-2.185, -4.134, 4.54),
                1.54, (.09, .302), (1., .845, .71), 22., 18.)
    _reflection(s, 'Wire glint', (-3.089, -3.284, 4.377), (-2.686, -3.515, 4.36),
                .30, (.018, .44), (.89,.93,1.), 60., -16.)
    # The far jamb catches light thrown back by the opposite guide.
    _reflection(s, 'Far jamb', (.02,-4.08,4.83), (1.43,-2.75,4.63),
                5.8, (1.57,.53), (.58,.79,1.), 95., 85.)
    _reflection(s, 'Manifold lip', (-3.37,-3.08,4.52), (-2.765,-3.32,4.14),
                .69, (.06,.47), (1.,.839,.631), 58., 27.)
    _reflection(s, 'Leaf return', (-2.38,-3.60,3.723), (-1.96,-3.08,3.74),
                .82, (.42,.09), (.56,.76,1.), 98., 5.)
    _reflection(s, 'Lower lip', (-2.82,-4.04,3.73), (-2.23,-4.4,4.078),
                .35, (.64,.04), (.62,.78,1.), 55., 25.)
    _reflection(s, 'Signal slot', (-3.15,-4.56,4.712), (-2.41,-4.864,4.47),
                .054, (.18,.067), (1.,.85,.71), 21., -9.)
    # A faint return from the lit prisms grazes the inscription below
    # them. The glass itself is still switched by shared.proof_light.
    visor = Euler(base.PROOF_ROT).to_matrix()
    center = Vector(base.PROOF)
    glint = _reflection(s, 'Hood return', center + visor @ Vector((0,-.157,-.034)),
                        center + visor @ Vector((0,-.120,-.115)), .112, (.254,.018),
                        shared.linear(shared.SEA_MINT)[:3], 115.)
    glint.data.keyframe_insert('energy', frame=60)
    glint.data.energy = 0.
    glint.data.keyframe_insert('energy', frame=59)
    _reflection(s, 'Clevis return', (-2.655,-3.71,5.31), (-2.046,-4.047,4.43),
                .45, (.51,.028), (.72,.885,1.), 49., -34.)
    m = bpy.data.materials.get('HOOK_EMIT_Proof')
    if m and m.use_nodes:
        gain = m.node_tree.nodes.get('LOOK_Proof density')
        if gain:
            gain.inputs['Scale'].default_value = .315


def _service_finishes():
    # Replace pigment only. Keep the photographed wear maps, bare flecks,
    # shaded fastener beds and all the variations in gloss.
    def tint(name, source, dest, gains):
        mat = bpy.data.materials.get(name)
        if not mat:
            return
        for n in mat.node_tree.nodes:
            if n.type != 'MIX_RGB':
                continue
            for sock in n.inputs[1:3]:
                if sock.is_linked:
                    continue
                for gain in gains:
                    a = tuple(gain*v for v in shared.linear(source)[:3])
                    if max(abs(v-w) for v,w in zip(sock.default_value,a)) < .0001:
                        sock.default_value = tuple(gain*v for v in shared.linear(dest)[:3]) + (1.,)

    tint('CAR_K2_Back yellow',shared.MARIGOLD,'#D48854',(1.,))
    tint('CAR_K2_Back yellow','#C08120','#9F5734',(1.,))
    tint('HOOK_rail','#E3A433','#CC8840',(1.02,.47))
    tint('HOOK_lug','#EBAB39','#D2BF98',(1.02,.47))
    # A lacquered inspection seal, a replacement oil plug.
    for name,col,metal,rough in (('Brass seal','#CC513B',.26,.44),
                                 ('Cap hex','#788D71',.46,.39)):
        ob = bpy.data.objects.get('HOOK_'+name)
        if ob:
            m = shared._surface('S3_'+name,col,metal,rough)
            ob.active_material = shared._finish(m,(5,3,7),.30,'#A6A094',.65)


def _seat():
    # Displaced lubricant on the flanks of the insert. The Z coordinate
    # runs along the axle. Reuse the two existing grain fields so the
    # irregular edges follow the actual machining marks.
    mat = bpy.data.materials.get('CAR_K2_Pickup burnish')
    if not mat:
        return
    from region_car import Finish
    f = Finish(None,mat)
    nodes = f.tree.nodes
    d = next(n for n in nodes if n.type=='SEPXYZ').outputs['Z']
    field, brush = [n.outputs['Fac'] for n in nodes if n.type=='TEX_NOISE'][:2]
    along = f.add(d,f.add(f.mul(.042,f.add(field,-.5)),f.mul(.013,f.add(brush,-.5))))
    bands = 0.
    for at,width in ((-.152,.024),(-.108,.009),(.139,.025)):
        radius = f.math('ABSOLUTE', f.add(along,-at))
        bands = f.add(bands, f.fit(radius,width*.28,width,1.,0.))
    mask = f.mul(bands, f.fit(f.add(brush,field),.68,1.15,.54,1.))
    base_color = f.p.inputs['Base Color'].links[0].from_socket
    gloss = f.p.inputs['Roughness'].links[0].from_socket
    metal = f.p.inputs['Metallic'].links[0].from_socket
    f.set('Base Color',f.mix(f.mul(mask,.79),base_color,'#51392B'))
    f.set('Roughness',f.add(gloss,f.mul(.15,mask)))
    f.set('Metallic',f.math('SUBTRACT',metal,f.mul(.36,mask)))


def _contact():
    # Extend the existing packed tooling map. Two places where the spanner
    # has slid around the shoulder, catching a lip of grease at the keeper.
    im = bpy.data.images.get('HOOK_forging bed')
    if im is None:
        return
    from region_hook import beds, arc
    bed = beds(True)
    _,y,z = base.SW
    for a,b,r,w in [(116,159,.317,.009), (123,152,.323,.0037), (67,81,.334,.006)]:
        path = arc(y,z,r,a,b,148)
        bed.sweep(0,path,w,.83,True)
        bed.sweep(2,arc(y,z,r+.6*w,a-1,b-4,148),w*.41,.98,True)
    if tuple(im.size) == (bed.w,bed.h):
        im.pixels.foreach_set(bed.data.ravel())
        im.update()
        im.pack()


def _loop():
    # A jacketed jumper hanging in the gap below the west rail. Both glands
    # sit on the underside of the flange. Only the near bend enters frame.
    g = shared._Build('S3_', 'Lamp jumper', (0,0,0), (0,0,0))
    rubber = shared._surface('S3_Boot', '#14191D', .025, .668)
    cover = shared._surface('S3_Wrap', '#242A2F', .14, .47)
    nickel = shared._surface('S3_Dark nickel', '#717678', .81, .30)
    a = (-3.928,-5.449,4.19)
    b = (-3.48,-5.585,4.19)
    for x,y,z in (a,b):
        for dz, radius, h, mat, n in ((.004,.041,.012,nickel,28),(.014,.035,.017,cover,6),
                                      (.027,.031,.011,nickel,28),(.038,.024,.018,rubber,32)):
            g.cyl('Gland', (x,y,z-dz), radius, h, mat, bevel=.001, n=n)

    def bez(start,p,q,end,n):
        a,b,c,d = map(Vector, (start,p,q,end))
        for i in range(n):
            t=i/n
            u=1.-t
            yield a*(u**3)+b*(3*t*u*u)+c*(3*t*t*u)+d*t**3

    knee = (-3.854,-5.272,4.069)
    low = (-3.585,-5.094,3.808)
    route = [*bez((-3.928,-5.449,4.158),(-3.928,-5.449,4.122),
                  (-3.889,-5.326,4.12),knee,28),
             *bez(knee,(-3.796,-5.163,3.967),(-3.766,-5.023,3.798),low,32),
             *bez(low,(-3.365,-5.241,3.83),(-3.48,-5.585,3.93),(-3.48,-5.585,4.163),40),
             Vector(b)]
    cord=shared._Fittings(g)
    cord.tube(rubber,route,.021,24)
    for i,j,r,m in [(10,14,.022,cover),(11,12,.0226,nickel),(22,23,.0216,cover),
                    (24,28,.0225,cover),(29,30,.0224,cover),(81,86,.0223,cover)]:
        cord.tube(m,route[i:j+1],r,24)
    cord.done()


def _interlock():
    """Brake the load jaw clear of the pin until N confirms the far pair.

    Keep every builder pose. Resample the same linkage for the pull rod and
    both pressure lines, including the blend between hose shapes. Leave the
    pilot, dog, prove switch and post-contact recoil on their own clocks.
    """
    parts = [bpy.data.objects.get('HOOK_' + name) for name in
             ('Capture','Cylinder axis','Gland follower','Pressure hose','Return hose')]
    if not all(parts):
        return
    owners = parts[:3] + [ob.data.shape_keys for ob in parts[3:]]
    if not all(o and o.animation_data and o.animation_data.action for o in owners):
        return
    actions = [o.animation_data.action for o in owners]
    hinge = actions[0].fcurves.find('rotation_euler', index=0)
    if not hinge or tuple(hinge.range()) != (27.,54.):
        return
    open_angle, ready, home = [hinge.evaluate(f) for f in (27,46,54)]
    if not open_angle > ready > home:
        return

    def pose_time(frame):
        if frame <= 27 or frame >= 54:
            return frame
        if 46. <= frame <= 48.25:
            return 46.
        angle = (open_angle + (ready-open_angle)*_ease(27.,46.,frame)
                 + (home-ready)*_ease(48.25,54.,frame))
        lo, hi = 27., 54.
        for _ in range(18):
            mid = (hi+lo)*.5
            if hinge.evaluate(mid) > angle:
                lo = mid
            else:
                hi = mid
        return (hi+lo)*.5

    times = [(f/4, pose_time(f/4)) for f in range(108,217)]
    for index, action in enumerate(actions):
        channel = ('rotation_euler', 'rotation_euler', 'location', 'key_blocks["Bow ', 'key_blocks["Bow ')[index]
        for curve in action.fcurves:
            if not curve.data_path.startswith(channel):
                continue
            if curve.range()[0] > 54 or curve.range()[1] < 27:
                continue
            keys = curve.keyframe_points
            keep = [tuple(k.co) for k in keys if k.co.x < 27 or k.co.x > 54]
            values = [(f,curve.evaluate(t)) for f,t in times]
            # Retain just the ends of flat stretches on the hose channels.
            keep.extend((f,v) for i,(f,v) in enumerate(values)
                        if i in (0,len(values)-1) or v != values[i-1][1] or v != values[i+1][1])
            keys.clear()
            keys.add(len(keep))
            for pt,co in zip(keys,sorted(keep)):
                pt.co = co
                pt.interpolation = 'LINEAR'
            curve.update()


def apply():
    s = bpy.context.scene
    samples = s.cycles.samples
    filmlook.quality(s, 'close')
    s.cycles.samples = samples
    # The gasket and casing are opaque. Keep the dock's path limits.
    s.cycles.max_bounces = 6
    s.cycles.glossy_bounces = 3
    filmlook.motion_blur(s, .5)
    _camera(s)
    _light(s)
    _service_finishes()
    _seat()
    _contact()
    _loop()
    _interlock()
    s.frame_set(s.frame_start)
