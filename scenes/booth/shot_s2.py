"""The last wraps. A slow move down the working side of the live head."""
import math
import bpy
from mathutils import Vector
import base as b
import filmlook

LENS = 14.2
SHIFT = .057
STOP = 3.0
SHUTTER = .317
# Nodal position in the aisle, then the gate's fractions from left and top.
START = ((.513,-1.242,1.161), .631,.424)
END   = ((.433,-.935,1.055), .59,.408)


def _camera(cam):
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.shift_x, data.shift_y = SHIFT, 0.
    data.lens = LENS
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    gate = b.M(0,0,.014,.025)
    film = b.M(0,.025,.012,-.063)
    for frame, (pos,u,v) in ((1, START),(110, END)):
        # Pan and tilt to the gate through an off-centre point on the negative.
        # Keep the horizon level. The reels retain the head's own four degree tilt.
        d = (gate - Vector(pos)).normalized()
        h, k = (u+SHIFT-.5)*36/LENS, (.5-v)*20.25/LENS
        tilt = math.asin(d.z*math.sqrt(1+h*h/(1+k*k))) - math.atan(k)
        pan = math.atan2(-d.x,d.y) + math.atan2(h,math.cos(tilt)-k*math.sin(tilt))
        cam.location = pos
        cam.rotation_euler = (math.pi/2 + tilt, 0, pan)
        axis = cam.rotation_euler.to_matrix() @ Vector((0,0,-1))
        data.dof.focus_distance = (film-cam.location).dot(axis)
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_euler', frame=frame)
        data.dof.keyframe_insert('focus_distance', frame=frame)
    # Already in motion on the cut. Ease very slightly as we come to the arch.
    for owner in (cam,data):
        ad = owner.animation_data
        for layer in ad.action.layers:
            for strip in layer.strips:
                bag = strip.channelbag(ad.action_slot)
                if not bag:
                    continue
                for fc in bag.fcurves:
                    a,z = fc.keyframe_points
                    diff = (z.co - a.co)/3
                    a.interpolation = 'BEZIER'
                    a.handle_right_type = z.handle_left_type = 'FREE'
                    a.handle_right = a.co + Vector((diff.x,.77*diff.y))
                    z.handle_left = z.co - Vector((diff.x,.47*diff.y))
                    fc.update()
    filmlook.dof(cam,'medium',fstop=STOP)


def _balance(sc):
    sc.view_settings.exposure += .23
    # Flag the broad hot reflection on the carbon housing. Keep its luminous
    # seams visible. Leave the doorway and the cupboard in the second plane.
    for lamp, stops in {
        'ROOM_LAMP_stairs': -1.12,
        'ROOM_LAMP_indirect': -.32,
        'LOOK_landing wall': -1.52,
        'LOOK_opal return': -.93,
        'LOOK_east plaster': -.64,
        'LOOK_paper return': -.82,
        'ARC_LAMP_I_Side': -3.06,
        'ARC_LAMP_I_Back': -1.35,
        'LOOK_across the aisle': -1.25,
        'LOOK_cream enamel': -.95,
        'GATE_LAMP_thread_I': 1.02,
        'LOOK_aperture return': 1.38,
        'REELS_LAMP_I_observation': -.99,
        'REELS_LAMP_I_service': .18,
        'LOOK_motor return': .51,
        'LOOK_dirty port': .38,
    }.items():
        obj = bpy.data.objects.get(lamp)
        if obj and obj.type == 'LIGHT':
            obj.data.exposure += stops


def _bounce(name, pos, target, size, color, power, spread=120):
    lamp = bpy.data.lights.new('S2_'+name,'AREA')
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = size
    lamp.spread = math.radians(spread)
    lamp.energy, lamp.color = power, color
    lamp.cycles.max_bounces = 1
    obj = bpy.data.objects.new(lamp.name,lamp)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = b.M(0,*pos)
    obj.rotation_euler = (b.M(0,*target)-obj.location).to_track_quat('-Z','Y').to_euler()
    return obj


def _return_light(obj, source, fraction):
    # The light leaking out of the arc varies independently of the film.
    # Sample the corresponding practical in *local* shot time. Baking the
    # ratios here also works when the assembly is reopened without scripts.
    ref = bpy.data.objects.get(source)
    if not ref or ref.type != 'LIGHT':
        return
    ad = ref.data.animation_data
    if not ad or not ad.action:
        return
    power = ad.action.fcurves.find('energy')
    if not power:
        return
    frames = range(0,112)
    levels = [power.evaluate(f) for f in frames]
    mean = sum(levels)/len(levels)
    if mean <= 0:
        return
    lamp = obj.data
    watts = lamp.energy
    for f,level in zip(frames,levels):
        lamp.energy = watts * (1. + fraction*(level/mean - 1.))
        lamp.keyframe_insert('energy', frame=f)


def _glints():
    # Cold moving reflection from the motor and service cover on the film pack.
    cover = _bounce('Service cover',(.295,.171,-.772),(.02,-.008,-.70),
                    (.053,.253),(.57,.739,.922),.061,84)
    _return_light(cover,'LOOK_motor return',.68)
    # Cool reflection from the open cover. The warm inspection bulb
    # casts moving shadows of both flanges onto the actual enamel.
    ret = _bounce('Enamel',(.257,.27,.485),(.021,.088,.423),
                  (.061,.24),(.61,.776,1.),.089,92)
    _return_light(ret,'LOOK_dirty port',.42)
    # Cold edge from the shutter slit and a sliver of port glass in the
    # nickel. As the camera advances, this crosses the face of the feed.
    lip = _bounce('Shutter lip',(.102,-.092,.088),(.008,.054,.015),
                  (.033,.042),(.62,.77,1.),.032,86)
    _return_light(lip,'ARC_LAMP_I_Side',.86)
    feed = _bounce('Gate',(.098,.133,-.111),(.016,.081,-.122),
                   (.013,.624),(.69,.813,1.),.034,68)
    _return_light(feed,'LOOK_dirty port',.78)
    feed.data.specular_factor = .48
    # The lip of the landing catches the stair tube and returns a
    # soft slice of light to the cans, falling away below the middle shelf.
    local = b.MATS[0].inverted()
    rack = _bounce('Landing jamb',local @ Vector((-2.46,-1.915,1.59)),
                   local @ Vector((-1.89,-3.24,1.12)),
                   (.46,.66),(.695,.875,1.),.78,61)
    rack.data.cycles.max_bounces = 0
    rack.visible_glossy = False
    # Quiet information below the lens. Warm service light on the sound
    # hatch, a broader bounce off the casting below the vented lamp bed.
    _bounce('Sound',(.295,-.184,-.356),(.031,-.106,-.248),
            (.143,.065),(1,.729,.482),.029,110)
    deck = _bounce('Deck',(.418,-.669,-.356),(.155,-.738,-.581),
                   (.295,.115),(.748,.811,.853),.112,84)
    _return_light(deck,'ARC_LAMP_I_Side',.84)


def _magazine_play():
    """A little play on the pins of the two unlatched covers in the draught."""
    for low in (False, True):
        tag = 'lower' if low else 'upper'
        door = bpy.data.objects.get('REELS_I_' + tag + '_door')
        if door is None or not door.parent or door.rotation_mode != 'XYZ':
            continue
        # Leave any motion supplied by a later version of the set alone.
        ancestor = door
        while ancestor and not ancestor.animation_data and not ancestor.constraints:
            ancestor = ancestor.parent
        if ancestor:
            continue
        centre = door.location.copy()
        pin = Vector((.040,.205,0))
        arm = centre - pin
        rest = door.rotation_euler.z
        if abs(rest-math.pi/2) > .01 or abs(arm.length-.210) > .005:
            continue
        for f in range(0,112):
            g = b.OFFSETS['S2'] + f
            t = g / b.FPS
            # Slow pressure changes from the extractor, then a much smaller
            # vibration at the speed of the shaft. Less travel at the repair.
            phase = math.tau * (-b.takeup_turns(g) if low else b.supply_turns(g))
            if not low:
                rotor = bpy.data.objects.get('REELS_I_upper_reel')
                if rotor and rotor.animation_data:
                    curve = rotor.animation_data.action.fcurves.find('rotation_euler',index=0)
                    if curve:
                        phase = curve.evaluate(f)
            pressure = (math.sin(2.62*t + (.6 if low else 0.))
                        + .58*math.sin(4.26*t + (1.12 if low else 2.8)))
            angle = (.0018 if low else .0030)*pressure + .00086*math.sin(phase)
            sn, cs = math.sin(angle), math.cos(angle)
            door.location.x = pin.x + cs*arm.x - sn*arm.y
            door.location.y = pin.y + sn*arm.x + cs*arm.y
            door.rotation_euler.z = rest + angle
            door.keyframe_insert('location',frame=f)
            door.keyframe_insert('rotation_euler',index=2,frame=f)


def _wind():
    """Allow for the dark sleeve under the final wraps. Fit the outgoing
    web to the new tangent while retaining its pitch travel and weave."""
    roll = bpy.data.objects.get('REELS_I_upper_wind')
    stock = bpy.data.objects.get('REELS_I_upper_travelling_stock')
    if not roll or not stock:
        return
    sleeve = .0128
    def radius(frame):
        length=(b.RELEASE-b.OFFSETS['S2']-frame)*b.FRAME_PITCH
        return math.sqrt((b.HUB_R+sleeve)**2 + length*b.FILM_T/math.pi)
    for v in roll.data.vertices:
        r = math.hypot(v.co.y, v.co.z)
        if r > b.HUB_R:
            v.co.y *= 1 + sleeve/r
            v.co.z *= 1 + sleeve/r
    roll.data.update()
    # Both tangencies move. The lower end is fixed at the fire trap.
    roller = Vector((b.ENTRY[1]-b.UPPER[1]-.0123, -.229))
    def tangent(r):
        a = math.atan2(roller.y,roller.x) - math.acos((r+.0123)/roller.length)
        n = Vector((math.cos(a), math.sin(a)))
        return roller-.0123*n, r*n
    r = b.pack_radius(1) + .0001
    start,end = tangent(r)
    # The existing travel keys already subtract the change in radius
    # on the original spool. Compensate for the thinner layer on the sleeve.
    lift = radius(55) - b.pack_radius(b.OFFSETS['S2']+55)
    low,high = tangent(r+lift)
    key = stock.shape_key_add(name='S2 sleeve tangent',from_mix=False)
    for point in key.data:
        u = (point.co.z-start.y)/(end.y-start.y)
        if u > 0:
            delta = (low-start).lerp(high-end,min(1.,u))
            point.co.y += delta.x
            point.co.z += delta.y
    key.value=1.
    # The larger sleeve needs fewer turns to pay out the same 19 mm per
    # frame. Match the phase coming out of the wide shot. Key the reflected
    # spokes at the same rate as the metal.
    spindle=roll.parent
    fc=spindle.animation_data.action.fcurves.find('rotation_euler',index=0)
    base_angle=fc.evaluate(1)
    def angle(frame):
        return base_angle + math.tau*(radius(1)-radius(frame))/b.FILM_T
    channels=[fc]
    m=bpy.data.materials.get('MOTION_Flange light upper')
    if m and m.node_tree.animation_data:
        channels += list(m.node_tree.animation_data.action.fcurves)
    for curve in channels:
        for k in curve.keyframe_points:
            if -12 <= k.co.x <= 124:
                k.co.y=angle(k.co.x)
                k.interpolation='LINEAR'
        curve.update()
    for curve in roll.animation_data.action.fcurves:
        if curve.data_path=='scale' and curve.array_index in (1,2):
            for k in curve.keyframe_points:
                if -16 <= k.co.x <= 128:
                    k.co.y=radius(k.co.x)/(r-.0001+sleeve)
            curve.update()


def _tint_socket(nt, socket, rgb):
    """Filter the existing texture, including its moving highlights."""
    if socket.is_linked:
        source=socket.links[0].from_socket
        n=nt.nodes.new('ShaderNodeVectorMath')
        n.operation='MULTIPLY'
        n.inputs[1].default_value=rgb
        n.location=socket.node.location + Vector((-180.,50.))
        nt.links.new(source,n.inputs[0])
        nt.links.new(n.outputs[0],socket)
    else:
        socket.default_value=(*(k*v for k,v in zip(rgb,socket.default_value)),1.)


def _patina():
    for name, tint in [('PORT_I_Picture_Lid',(.74,1.33,2.13)),
                       ('PORT_I_Picture_Cast',(.74,1.33,2.13)),
                       ('POWER_Paper title R3',(1.,.28,.28)),
                       ('REELS_I_upper_torn_r6',(.79,.93,1.16))]:
        obj=bpy.data.objects.get(name)
        if not obj or not obj.material_slots:
            continue
        slot=obj.material_slots[0]
        m=slot.material.copy()
        m.name='S2_'+name
        slot.link='OBJECT'
        slot.material=m
        p=m.node_tree.nodes.get('Principled BSDF')
        _tint_socket(m.node_tree,p.inputs['Base Color'],tint)
    for mname, amount in [('ARC_EMIT_slit',.37),('ARC_EMIT_warm',.58)]:
        m=bpy.data.materials.get(mname)
        if m:
            p=m.node_tree.nodes.get('Principled BSDF')
            _tint_socket(m.node_tree,p.inputs['Emission Color'],(amount,)*3)


def _film():
    m=bpy.data.materials.get('GATE_I positive • acetate and dyed gelatin')
    if m:
        nt=m.node_tree
        # Let the clear rebate carry the grazing light around the bends.
        # The redeveloped silver soundtrack and dye image stay dense.
        uv=nt.nodes.new('ShaderNodeTexCoord')
        axis=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(uv.outputs['UV'],axis.inputs[0])
        rim=nt.nodes.new('ShaderNodeMath')
        rim.operation='GREATER_THAN'
        rim.inputs[1].default_value=.934
        nt.links.new(axis.outputs[0],rim.inputs[0])
        tr=next(n for n in nt.nodes if n.type=='BSDF_TRANSLUCENT')
        active=tr.inputs[0].links[0].from_socket
        color=nt.nodes.new('ShaderNodeMixRGB')
        color.inputs[1].default_value=(.24,.27,.34,1)
        color.inputs[2].default_value=(2.1,2.7,3.1,1)
        nt.links.new(rim.outputs[0],color.inputs[0])
        filt=nt.nodes.new('ShaderNodeVectorMath')
        filt.operation='MULTIPLY'
        nt.links.new(active,filt.inputs[0])
        nt.links.new(color.outputs[0],filt.inputs[1])
        for n in nt.nodes:
            if n.type in {'BSDF_TRANSLUCENT','BSDF_TRANSPARENT'} and n.inputs[0].is_linked:
                nt.links.new(filt.outputs[0],n.inputs[0])
        p=nt.nodes.get('Principled BSDF')
        edge=nt.nodes.new('ShaderNodeMixRGB')
        nt.links.new(rim.outputs[0],edge.inputs[0])
        nt.links.new(p.inputs['Base Color'].links[0].from_socket,edge.inputs[1])
        edge.inputs[2].default_value=(.58,.75,.84,1)
        nt.links.new(edge.outputs[0],p.inputs['Base Color'])
    m=bpy.data.materials.get('REELS_edge')
    if m:
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=(.62,.84,.89,1)


def _dust():
    # Retain the dirt fixed on the glass, but let the moving grains
    # closer to the lamp carry the highlights along the length of the air.
    m=bpy.data.materials.get('PORT_EMIT_I_glazing')
    if m:
        nt=m.node_tree
        em=next(n for n in nt.nodes if n.type=='EMISSION')
        _tint_socket(nt,em.inputs[0],(.098,)*3)
    for ob in bpy.data.objects:
        if ob.name.startswith(('LIFE_I_Muzzle_', 'LIFE_I_Warm_air_')):
            ob.scale *= 1.28
            ob.color[3] *= 1.39


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _balance(sc)
    _glints()
    _wind()
    _film()
    _patina()
    _dust()
    _magazine_play()
    cap = sc.cycles.samples
    filmlook.quality(sc,'medium',threshold=.04)
    sc.cycles.samples = cap
    filmlook.motion_blur(sc,SHUTTER)
    sc.frame_set(sc.frame_current)
