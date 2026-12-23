"""H • The room listens. A short rising track in the visitors' gallery."""
import math
import bpy
from mathutils import Vector
import base
import filmlook


def _track(sc):
    cam = sc.camera
    d = cam.data
    cam.constraints.clear()
    cam.animation_data_clear()
    d.animation_data_clear()
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    d.lens = 36.85
    d.shift_x = d.shift_y = 0.
    cam.rotation_mode = 'XYZ'
    d.dof.focus_object = None
    d.dof.aperture_blades = 8
    # Join a lift already underway. Feather the brake as the third man
    # takes the loop, with a trace of carriage travel after the cut.
    p = Vector((-.61,-32.41,8.956))
    q = Vector((.015,-32.16,9.332))
    # The track is part of a longer ease. Frame 1 falls a third of the
    # way through it. Leave two per cent of the motion at constant speed.
    for f in range(-8,72):
        t = min(1.,max(0.,(f+25.)/78.))
        u = t*t*(3-2*t)
        u = (u-7/27)/(20/27)
        u = .98*u+.02*(f-1)/61
        cam.location = p.lerp(q,u)
        # Let the rank nearest the audience fall away. The clock hardly
        # moves, so an exposure of the reticle reads against the grid.
        dip = math.atan2(cam.location.z-base.GET_POS[2], -cam.location.y)
        yaw = math.atan2(cam.location.x, -cam.location.y)
        cam.rotation_euler = (math.radians(80.69+.152*u)-dip,0.,yaw)
        axis = cam.rotation_euler.to_matrix() @ Vector((0,0,-1))
        d.dof.focus_distance = (Vector(base.SUBJECT['S2'])-cam.location).dot(axis)
        cam.keyframe_insert(data_path='location',frame=f)
        cam.keyframe_insert(data_path='rotation_euler',frame=f)
        d.dof.keyframe_insert(data_path='focus_distance',frame=f)
    for owner in (cam,d):
        for fc in owner.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
    sc.frame_set(sc.frame_current)
    filmlook.dof(cam,'wide',4.5)


def _lead_in():
    """Continue the plot's seven-frame gate back through the head handle."""
    for part, tip in (('Cross',base.pen), ('HeightScatter',base.pen),
                      ('Velocity',base.speed_pen), ('SpeedScatter',base.speed_pen)):
        ob = bpy.data.objects.get('PLOT_'+part)
        if not ob or not ob.animation_data or not ob.animation_data.action:
            continue
        for curve in ob.animation_data.action.fcurves:
            if curve.data_path != 'location' or not curve.keyframe_points:
                continue
            if curve.keyframe_points[0].co.x < 0.:
                continue
            for f in (-10,-3):
                v = tip(f,'S2')[curve.array_index]
                k = curve.keyframe_points.insert(f-.5,v)
                k.interpolation = 'CONSTANT'
            curve.update()


def _trim(name, stops):
    ob = bpy.data.objects.get(name)
    if ob and ob.type=='LIGHT':
        ob.data.exposure += stops


def _projectors():
    # Trim the projector lamps upstream of the diffuser. Preserve their
    # keyed refresh and the colour differences from lamp to lamp.
    gain = {'WINGS_EMIT_State':.535, 'WINGS_EMIT_Trajectory':.53,
            'WINGS_EMIT_Descent':.52, 'WINGS_EMIT_Range':.56,
            'PLOT_EMIT_Cross':2.5, 'PLOT_EMIT_HeightScatter':4.3,
            'BOARD_EMIT_GMT_Digits':1.35,'BOARD_EMIT_GMT_Dots':1.35}
    for m in bpy.data.materials:
        if not m.use_nodes or not m.users:
            continue
        name = m.name
        value = gain.get(name)
        if name.startswith('SCOPES_EMIT_') and name.endswith(('_L','_R')):
            role = name.removeprefix('SCOPES_EMIT_')[:-2]
            value = {'CAPCOM':.87, 'CAP_M':.66, 'CAP_L':.76,
                     'FLIGHT':.64, 'GUIDO':.79, 'MGR':.51,
                     'PAO':.55, 'DIR':.49, 'OPS':.52}.get(role,.51)
        if name.startswith('BOARD_EMIT_GMT_Step'):
            value = 1.35
        if value is None:
            continue
        nt = m.node_tree
        for n in list(nt.nodes):
            if n.type not in {'EMISSION','BSDF_PRINCIPLED'}:
                continue
            col = n.inputs['Color' if n.type=='EMISSION' else 'Emission Color']
            if col.is_linked:
                old = col.links[0].from_socket
                mult = nt.nodes.new('ShaderNodeVectorMath')
                mult.name = 'S2_Trim'
                mult.location = n.location + Vector((-200,-210))
                mult.operation = 'SCALE'
                mult.inputs['Scale'].default_value = value
                nt.links.new(old,mult.inputs[0])
                nt.links.new(mult.outputs[0],col)
            else:
                col.default_value = (*[c*value for c in col.default_value[:3]],col.default_value[3])


def _tube(sc, label, source, aim, size, power, color, spread):
    name = 'S2_'+label
    data = bpy.data.lights.new(name,'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.spread = math.radians(spread)
    data.energy = power
    data.color = color
    data.cycles.max_bounces = 1
    ob = bpy.data.objects.new(name,data)
    sc.collection.objects.link(ob)
    ob.location = source
    ob.rotation_euler = (Vector(aim)-ob.location).to_track_quat('-Z','Y').to_euler()
    return ob


def _light(sc):
    for tag, stops in {
        'Strip_1':-.83, 'Strip_2':-.90, 'Strip_3':-1.38, 'Strip_4':-1.33,
        'Pool':-1.29, 'Trench':-.59, 'Vest':-.97,
    }.items():
        _trim('ROOM_LAMP_'+tag,stops)
    for tag, stops in {
        'Crosslight':-.94, 'Backs':-2.55, 'GlassReturn':-1.18,
        'StripRear':-.90, 'StripSouth':-.81, 'SillBounce':-.02,
        'Landing':-.22, 'Screen0':-.91, 'Screen1':-.81, 'Screen4':-.75,
        'Cove-1':-.61, 'Cove1':-1.05, 'WallReturn':-.12,
    }.items():
        _trim('LOOK_'+tag,stops)
    for ob in sc.objects:
        if ob.name.startswith('LOOK_Wash'):
            _trim(ob.name,-.73)
        elif ob.name.startswith(('LOOK_CRT_', 'LOOK_Cowl_')):
            _trim(ob.name,-1.3 if ob.location.y < -12. else -.58)
    for name,stops in {
        'SCOPES_LAMP_MGR':-.42, 'RACKS_LAMP_FLIGHT':-.29,
        'GALLERY_LAMP_Right_spill':.82, 'GALLERY_LAMP_Aisle_return':.73,
        'GALLERY_LAMP_Head_bounce':1.04, 'LOOK_Cowl_FAO':-.65,
        'LOOK_Cowl_OPS':.63, 'LOOK_Cowl_MGR':-.40, 'LOOK_CRT_DIR':1.80,
        'LOOK_CRT_PAO':1.43, 'LOOK_CRT_PROCED':.47, 'LOOK_Cowl_INCO':.52,
        'LOOK_CRT_EECOM':.46, 'LOOK_Cowl_CONTROL':.45, 'LOOK_CRT_RETRO':.54
    }.items():
        _trim(name,stops)
    _projectors()
    # One clear length in a bank of recessed fluorescents. A long soft
    # edge on the shirt, a narrower line along the headband and knit.
    _tube(sc,'Cotton',(-6.37,-10.56,6.78),(-3.05,-7.785,1.08),
          (2.15,.225),16.5,(1.,.79,.59),15.3)
    _tube(sc,'Edge',(-.87,-7.08,6.37),(-2.61,-7.63,1.37),
          (.99,.215),8.0,(.56,.86,1.),12)
    _tube(sc,'Waistcoat',(3.09,-7.12,6.32),(1.27,-10.89,1.48),
          (1.05,.17),4.15,(.67,.91,1.),16)
    # Just the edge of the side trough on BOOSTER's turned chair.
    # The dark tubes and the writing lamp there stay off.
    _tube(sc,'Vacant',(-11.02,-5.48,3.8),(-3.48,-3.82,1.065),
          (1.46,.28),3.1,(.79,.91,1.),13)
    _tube(sc,'Aisle',(-6.42,-20.41,4.96),(-3.83,-20.98,3.15),
          (1.50,.24),7.2,(1.,.58,.32),59)
    _tube(sc,'Headband',(-4.80,-3.85,5.88),(-2.14,-7.47,1.445),
          (.67,.15),9.1,(1.,.80,.59),11)
    sc.view_settings.exposure += .315


def _rehearse(sc):
    """Re-solve the original captures with a wider weight transfer. Keep
    the same bodies, contact targets, rig, props, garments and floor."""
    if not bpy.data.objects.get('CREW_CAPCOM_Rig'):
        return
    import numpy as np
    import region_crew as c
    import figures

    # A motion straight towards the wall projects almost to a point.
    # Let each man shift onto one elbow as he comes forward. The vest
    # rolls off the other shoulder, the last pair incline together.
    stances = {
        'GUIDO':(16,-13, 2,-6,-14,'HT'),
        'FLIGHT':(16,12,-6, 8,10,'TT'),
        'CAPCOM':(20,-8, 5,-3,-7,'TP'),
        'RUST':(44,-11,31,-4, 6,'BD'),
        'SURGEON':(42,18,27,12,16,'TC'),
        'EECOM':(28,19,6, 8,-12,'TS'),
        'INCO':(28,-18, 7, -6, 12,'TS'),
        'NETWORK':(12,-16,-6,-9, 18,'ST'),
        'PAO':(38,16,34,9,13,'CT'),
        'OPS':(47,-9,37,-9,-10,'TK'),
        'DIR':(27,-15,18,-11,8,'ST'),
    }
    response = {
        'GUIDO': (27,29, 9,23,18,16),
        'FLIGHT':(26,-29,-8,25,-18,-18),
        'CAPCOM':(24,24, 5,21,17,13),
        'RUST':  (18,22, 6,24,14,10)
    }
    timing = {'GUIDO':(4,19), 'FLIGHT':(17,35), 'CAPCOM':(30,48), 'RUST':(37,53)}
    old = c.STANCES,c.RESPONSES,c.LISTEN
    c.STANCES = {**c.STANCES,**stances}
    c.RESPONSES = response
    c.LISTEN = timing
    try:
        grip = c.chair_grip()
        # people_of returned these rigs sorted by the library's role names.
        order = sorted(base.CREW, key=lambda r:'PEOPLE_'+r+'_00')
        for block,_ in base.people_batches():
            role = block['roles'][0]
            r = role['id']
            if r not in stances:
                continue
            prefix = 'CREW_'+r+'_'
            arm = bpy.data.objects[prefix+'Rig']
            # Restore source keys (Performance writes its overlay into
            # them), including the take's original start offset and speed.
            rand = np.random.RandomState(block['seed'])
            rand.uniform(*role['height'])
            rand.randint(0,24)
            speed = float(rand.uniform(*role['speed']))
            figures.set_action(arm,arm['people_action'],arm['people_start'],speed)
            take = c.Performance(arm,order.index(r),grip)
            print('S2',r,'arm reach shortfall (mm)',round(take.worst*1000,3))
            _drape(c,take,prefix)
    finally:
        c.STANCES,c.RESPONSES,c.LISTEN = old
    sc.frame_set(sc.frame_current)


def _drape(c,take,prefix):
    # Recut only the posed parts. The vest, hairstyle, wristwatch and
    # pencil already ride the correct bones. Keep the integrator's fingers.
    import json
    ob = bpy.data.objects
    garment = {'RUST':'Knit', 'CAPCOM':'Pinstripe'}.get(take.role,'Shirt')
    take.shape = json.loads(take.arm['people_shape'])
    take.shirt = ob[prefix+garment].data.materials[0]
    take.skin = ob[prefix+'Body'].data.materials[0]
    take.ear_side = 1 if take.role in c.LEFT_EAR else -1
    # Centre of the last ring of the little strain relief at the earpiece.
    take.jack = sum((v.co for v in ob[prefix+'Headset'].data.vertices[-8:]),Vector())/8.
    items = [garment,'Forearm_L','Forearm_R','Loop_cord']
    if take.role != 'CAPCOM':
        items.append('Socket')
    for label in items:
        o = ob[prefix+label]
        mesh = o.data
        bpy.data.objects.remove(o,do_unlink=True)
        if not mesh.users:
            bpy.data.meshes.remove(mesh)
    c.shirt(take)
    for side in 'LR':
        c.forearm(take,side)
    c.cord(take)


def _pickup(sc):
    """Carry the incoming breath through frame zero. Ease the local tangent
    out over the short handle, with the same time map for cloth and bones.
    At the other end the ensemble deliberately holds its last pose while
    the independent dolly, projector and clock continue."""
    def continue_in(curve):
        if not curve.keyframe_points or curve.keyframe_points[0].co.x!=0:
            return
        v=curve.evaluate(0.)
        step=curve.evaluate(1.)-v
        if not step: return
        for f in range(-1,-10,-1):
            k=curve.keyframe_points.insert(f,v+2.0*step*(math.exp(.5*f)-1))
            k.interpolation='LINEAR'
        curve.update()

    for ob in sc.objects:
        if not ob.name.startswith('CREW_'): continue
        if ob.type=='ARMATURE' and ob.animation_data:
            for fc in ob.animation_data.action.fcurves:
                continue_in(fc)
        if ob.type=='MESH' and ob.data.shape_keys:
            keys=ob.data.shape_keys
            if not keys.animation_data: continue
            first=keys.key_blocks[1]
            first.slider_min=-2.
            fc=keys.animation_data.action.fcurves.find(first.path_from_id('value'))
            if fc: continue_in(fc)
    sc.frame_set(sc.frame_current)


def _papers(sc):
    # The reference has fanfold and tabulations spilt forward over the
    # brows. Use the set's existing paper stock, ink plates and book forms.
    if 'DESKS_Bond' not in bpy.data.materials:
        return
    import region_desks as desks
    import random
    stock = {m.name[6:]: m for m in bpy.data.materials if m.name.startswith('DESKS_')}
    rng = random.Random(1187)
    def place(page,bay,x,y,level='T',yaw=0):
        label = 'S2_'+bay+'_'+str(round(x*1000))
        pos = base.local(bay,x,y,base.TOP if level=='T' else base.DESK)
        page.place(sc.collection,stock,label,pos,yaw)

    # Printed face turns through the radius at the front of the shelf.
    # Shorter leaves curl away from it, lifting one corner of the fold.
    def overhang(bay,x,width,drop,style,stock,skew):
        g = desks.Piece()
        for k in range(2):
            w = width-7*k
            reach = drop - 17*k
            r = 16.0 + k*2.1
            def path(u,v,thickness=False):
                a = (1-v)*(314 + reach) - 314 + 9*k + (u-.5)*skew
                phi = min(math.pi*.5, max(0.,a/r))
                if thickness:
                    return (0.,-.31*math.sin(phi),.31*math.cos(phi))
                lift = .55*k+.37
                dx = (u-.5)*w+(a+100)*skew/w+13*k
                arc = max(0.,a-r*math.pi*.5)
                twist = ((7+2*k)*math.sin(u*4+1.7*k)+4*u+9*k+7)*(arc/max(1.,reach))**2
                y = -76-min(a,0.)-r*math.sin(phi)-twist
                z = lift-r*(1-math.cos(phi))-arc
                z += v**5*(4*u**3+k*(8+3*math.cos(3*u)))
                return dx,y,z
            # A few extra section lines around the curved edge.
            vs = sorted({0.,1.,.45,.61,.77,.92,*[i*.011 for i in range(40)]})
            g.leaf(path,stock[k],style[k],us=8,vs=vs,t=lambda u,v:path(u,v,True))
        place(g,bay,x,0.)

    overhang('R4B1',.10,260,138,(7,1),('Buff','Bond'),20)
    overhang('R4B5',-.16,207,73,(4,6),('Grey','Ledger'),-23)
    overhang('R3C2',.17,227,101,(0,3),('Ivory','Buff'),-15)
    for bay,x,y,level,angle,kind,args in (
            ('R4B1',-.23,.198,'T',-14,'Printout',(8,41)),
            ('R4B1',-.18,-.418,'D',13,'Chart',(1,)),
            ('R4B1',.34,-.477,'D',-24,'Coffee',(3,)),
            ('R4B5',.12,.198,'T',8,'Volume',(2,66)),
            ('R4B5',.458,.190,'T',-8,'Printout',(2,29)),
            ('R4A2',-.48,.212,'T',6,'Printout',(6,45)),
            ('R4A1',.366,-.412,'D',-9,'Printout',(4,20)),
            ('R3B3',.15,.207,'T',-18,'Printout',(9,52)),
            ('R3A3',.12,.192,'T',15,'Volume',(3,36)),
            ('R2B2',.37,.214,'T',-6,'Chart',(3,)),
            ('R2A4',-.30,.173,'T',-12,'Printout',(3,33)),
            ('R2A4',-.053,.17,'T',2,'Cup',(1,))):
        g = desks.Piece()
        desks.BUILDERS[kind](g,rng,*args)
        place(g,bay,x,y,level,angle)


def _banks():
    # A mixture of populated and blank selector banks, following LOOK 30.
    # Relamp the existing moulded faces while keeping their printed legends.
    states = {
        'R4B2_R':{'Amber':(1,7,17,18), 'Tired':(2,24), 'Ivory':(12,)},
        'R4B4_R':{'Green':(10,11,12), 'Tired':(22,27,34,41)},
        'R4A2_L':{'Tired':(7,8,11,12,13,15), 'Amber':(23,)},
        'R4C1_R':{'Green':(19,24,34), 'Tired':(22,29)},
        'R3A1_L':{'Green':(0,1), 'Amber':(5,8,11,16), 'Ivory':(15,20)},
        'R3C3_R':{'Amber':(2,4,8,12,14), 'Tired':(7,16,24)},
        'R2B4_L':{'Tired':(2,3,7), 'Amber':(14,19)},
    }
    for bay,groups in states.items():
        o=bpy.data.objects.get('KEYSETS_Matrix_'+bay)
        if not o or o.data.users!=1:
            continue
        m=o.data
        faces=[f for f in m.polygons if f.normal.z>.99 and f.center.z>.015 and .00039<f.area<.00047]
        for gel,lamps in groups.items():
            paint=bpy.data.materials.get('KEYSETS_EMIT_'+gel)
            if not paint: continue
            if paint.name not in m.materials:
                m.materials.append(paint)
            for index in lamps:
                if index<len(faces):
                    faces[index].material_index=m.materials.find(paint.name)


def _returns(sc):
    # The page change precedes the elbow settling. Carry a short recovery
    # of the tube onto the hood and shirt, leaving the last six frames calm.
    for role,frame,after in [('GUIDO',8,.74),('FLIGHT',30,.72),('CAPCOM',45,1.04)]:
        for side in ('L','R'):
            m=bpy.data.materials.get('SCOPES_EMIT_'+role+'_'+side)
            if not m: continue
            trim=m.node_tree.nodes.get('S2_Trim')
            if not trim: continue
            sock=trim.inputs['Scale']
            power=sock.default_value
            tick=frame+(1 if side=='L' else 0)
            for dt,gain in [(-4,1.),(-1,.58),(0,.53),(2,1.32),(6,after)]:
                sock.default_value=power*gain
                sock.keyframe_insert('default_value',frame=tick+dt)
        lamp=bpy.data.objects.get('SCOPES_LAMP_'+role)
        if lamp:
            # Energy follows the calibrated trace in SCOPES, exposure
            # the gain setting above.
            d=lamp.data
            stops=d.exposure
            for dt,gain in [(-4,1.),(0,.56),(2.5,1.28),(6,after)]:
                d.exposure=stops+math.log2(gain)
                d.keyframe_insert('exposure',frame=frame+dt)

def _stock(sc):
    # Keep some blue and straw in the whites of the peripheral shirts.
    for r,rgb in {
        'EECOM':(.32,.38,.44), 'PAO':(.415,.361,.27),
        'NETWORK':(.27,.355,.42), 'OPS':(.31,.38,.47),
        'MGR':(.40,.351,.273), 'DIR':(.45,.442,.385),
        'INCO':(.322,.371,.399), 'RUST':(.306,.060,.024)
    }.items():
        m=bpy.data.materials.get('CREW_'+r+'_shirt')
        if m and m.use_nodes:
            for n in m.node_tree.nodes:
                if n.type=='MIX_RGB':
                    n.inputs[1].default_value=(*rgb,1.)
    # Let the console builders' paint batches differ more visibly across
    # the broad top surfaces. Use the existing per-sheet variation.
    for m in bpy.data.materials:
        if not m.name.startswith('RACKS_') or not m.use_nodes:
            continue
        for n in m.node_tree.nodes:
            if n.type!='HUE_SAT' or not all(n.inputs[s].is_linked for s in ('Hue','Value')):
                continue
            for inp,factor in (('Hue',1.85),('Saturation',1.8),('Value',1.65)):
                if not n.inputs[inp].is_linked: continue
                src=n.inputs[inp].links[0].from_node
                if src.type!='MATH' or src.operation!='MULTIPLY_ADD': continue
                if inp=='Value' and src.inputs[2].is_linked:
                    src=src.inputs[2].links[0].from_node
                if src.type=='MATH' and src.operation=='MULTIPLY_ADD' and not src.inputs[1].is_linked:
                    src.inputs[1].default_value*=factor
    if sc.use_nodes:
        fall=sc.node_tree.nodes.get('FILM_lens_fall')
        if fall: fall.inputs[1].default_value=-.22


def apply():
    sc = bpy.context.scene
    _track(sc)
    _lead_in()
    _rehearse(sc)
    _pickup(sc)
    _papers(sc)
    _banks()
    _light(sc)
    _returns(sc)
    _stock(sc)
    # Preserve the film's farm budget and the albedo-only guide for the
    # smoked clock glass. The shared look has already applied lens and air.
    samples = sc.cycles.samples
    filmlook.quality(sc,'wide')
    sc.cycles.samples = samples
    sc.cycles.max_bounces = 6
    sc.cycles.glossy_bounces = 3
    sc.cycles.denoising_input_passes = 'RGB_ALBEDO'
    filmlook.motion_blur(sc)
    import shot_s2_displays
    shot_s2_displays.retime(sc)
