"""Panel 4. One different digit. All frames local to S2."""
from math import radians, sin
import bpy
from mathutils import Quaternion
import base, filmlook

# Camera in the DSKY frame, millimetres. x right, d outward (-y), z up.
# Follow the keyboard down from the high side. As the index comes up
# off ENTR the dolly flattens out. Keep the glass and the low bevel in
# frame for the read and let the repeated ENTR play inside that framing.
PRIME = 55.
EYE = [
    (-15,-220,355,216),
    (12,-195,383,164),
    (35,-161,408,76),
    (47,-152,410,55),
    (70,-106,361,116),
    (87,-94,353,130),
    (117,-80,356,145),
    (145,-61,319,139),
    (162,-50,303,134)]

# Head points on the glass (x, z), roll in degrees relative to Panel 4.
SIGHT = [
    (-15, 19,24,3.8),
    (10, 15,17,3.3),
    (25, 8,4,1.9),
    (40, 3,-13.8,.5),
    (48, 4,-14.6,0.),
    (55, 9,-7,-.2),
    (64,13,21,-.4),
    (71,15,25.6,-.6),
    (89,15,27.6,-.9),
    (106,15,26.7,-1.25),
    (117,15.5,26.4,-1.4),
    (139,18,34.5,-1.8),
    (162,19,36,-2.2)]

# Focus on the register bank, the rising rubber and then R1. These are
# positions, projected onto the lens axis at each sample.
FOCUS = [
    (-15,39,7,25), (22,39,7,21), (32,-4,48,5),
    (39,-53,34,-33), (50,-36,40,-42), (59,18,32,-24),
    (64,55,28,-30), (68,49,7,25), (99,52,7,19),
    (115,53,12,-6), (118,55,12,-11),
    (123,52,7,24), (144,42,7,33), (162,36,7,37)]

def sample(keys, f):
    """Ease the independent dolly, head and focus drives at reversals."""
    i = next(i for i in range(len(keys)-1) if f <= keys[i+1][0])
    a,b = keys[i:i+2]
    def tangent(i,j):
        if i==0 or i==len(keys)-1:
            return 0.
        u,v,w = keys[i-1:i+2]
        s1 = (v[j]-u[j])/(v[0]-u[0])
        s2 = (w[j]-v[j])/(w[0]-v[0])
        return 2*s1*s2/(s1+s2) if s1*s2>0 else 0.
    d = b[0]-a[0]
    t = (f-a[0])/d
    return [a[j]+(b[j]-a[j])*t*t*(3.-2.*t) +
            d*t*(1.-t)*((1.-t)*tangent(i,j)-t*tangent(i+1,j)) for j in range(1,len(a))]

def panel(x,d,z):
    return base.guide_pt((.001*x,-.001*d,.001*z))

def camera(sc):
    ob = sc.camera
    lens = ob.data
    ob.animation_data_clear()
    lens.animation_data_clear()
    ob.rotation_mode = 'QUATERNION'
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36.
    lens.lens = PRIME
    lens.shift_x = lens.shift_y = 0.
    lens.dof.aperture_blades = 9
    lens.dof.focus_object = None
    # Extend the kit's f/11 stop for this macro. PROG and the last 1 are
    # at different depths when the panel is seen from off axis.
    filmlook.dof(ob, 'close', 11)
    lens.dof.aperture_fstop = 18
    last = None
    for f in range(-10,153):
        x,d,h = sample(EYE,f)
        u,v,r = sample(SIGHT,f)
        # Submillimetre motion in the cabin mount.
        u += .14*sin(.235*f) + .07*sin(.54*f)
        v += .22*sin(.192*f+.1) + .06*sin(.63*f)
        r += .046*sin(.208*f)
        p = panel(x,d,h)
        to = (panel(u,7,v)-p).normalized()
        local = base.P4_ROT.transposed() @ to
        q = base.P4_ROT.to_quaternion() @ local.to_track_quat('-Z','Y') @ Quaternion((0,0,1),radians(r))
        if last is not None and last.dot(q)<0:
            q.negate()
        last = q.copy()
        ob.location = p
        ob.rotation_quaternion = q
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('rotation_quaternion',frame=f)
        lens.dof.focus_distance = (panel(*sample(FOCUS,f))-p).dot(to)
        lens.dof.keyframe_insert('focus_distance',frame=f)
    for data in (ob,lens):
        for curve in data.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
            curve.extrapolation = 'LINEAR'
            curve.update()

def soft(sc, name, point, aim, power, size, color, tilt=0., spread=150.):
    """Small patches of reflected cabin light. Dimensions in mm."""
    data = bpy.data.lights.new('S2_'+name,'AREA')
    data.shape = 'ELLIPSE'
    data.size,data.size_y = size[0]*.001, size[1]*.001
    data.spread = radians(spread)
    data.energy = power
    data.color = color
    data.cycles.max_bounces = 1
    ob = bpy.data.objects.new('S2_'+name,data)
    sc.collection.objects.link(ob)
    ob.location = panel(*point)
    normal = (panel(*aim)-ob.location).normalized()
    local = base.P4_ROT.transposed() @ normal
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = base.P4_ROT.to_quaternion() @ local.to_track_quat('-Z','Y') @ Quaternion((0,0,1),radians(tilt))
    return ob

def light(sc):
    # Separate the window and brow returns over the black glove. Keep
    # the exposure animation inherited from the windows.
    trims = (('CDR',.125), ('LMP',.27), ('Port',.165),
             ('Starboard',.235), ('Chest',.275), ('Shoulder',.26))
    for name, gain in trims:
        lamp = bpy.data.lights.get('LOOK_'+name)
        if lamp:
            lamp.energy *= gain
    sc.view_settings.exposure -= .12
    soft(sc,'Brow',(-193,57,65),(-4,22,-74),.008,(104,29),(1,.69,.445),18,47)
    soft(sc,'Port edge',(147,46,105),(10,44,-49),.0072,(87,18),(.68,.85,1),-37,78)
    soft(sc,'Suit',(181,176,-14),(68,9,28),.0020,(115,17),(.76,.91,1),29)
    soft(sc,'Hatch return',(165,143,23),(247,-65,-69),.0085,(152,111),(.66,.76,1),-17,55)
    # Narrow green return on rubber and polished key rims. Only the
    # divider spill remains during a blank. Match the register cues in S2.
    glow=soft(sc,'Lower glass',(43,14,.2),(22,35,-55),.00017,(61,12),(.29,1,.44),0,85)
    for f, power in ((-10,.00043),(30,.000155),(66,.00054),(98,.00043),
                     (107,.000155),(119,.00054),(127,.00043),(135,.000155),(138,.00043)):
        glow.data.energy=power
        glow.data.keyframe_insert('energy', frame=f)
    for key in glow.data.animation_data.action.fcurves.find('energy').keyframe_points:
        key.interpolation='CONSTANT'

def reach():
    """Keep the baked pad pins. Change only the unloaded arcs in Panel 4."""
    touch = bpy.data.objects.get('QUERY_G.Touch')
    if not touch:
        return
    curves = touch.animation_data.action.fcurves
    # The compressed reach runs over the glass lip on the way to VERB.
    # Lift between caps and hover a moment after ENTR before retracting.
    arcs = [
        [(22,0.), (27,30.), (31,87.), (34,45.), (37,0.)],
        [(46.75,0.), (48,21.), (49.25,0.)],
        [(59.75,0.), (61.5,22.), (63.25,0.)]]
    release = [
        (66.5,68.61,-10.16,-45.4),
        (68,62.,-18.,-34.),
        (71,25.,-32.,-18.3),
        (73,23.,-42.,-20.5),
        (76,78.,-88.,-62.),
        (81,232.,-148.,-218.),
        (86,320.,-184.,-320.)]
    # Unload with a slight turn of the wrist about the raised pad.
    for f,angle in ((66.75,0.),(69,-4.),(72,-10.),(78,-3.),(83,0.)):
        touch.delta_rotation_euler.y=radians(angle)
        touch.keyframe_insert('delta_rotation_euler',index=1,frame=f)
    for j in range(3):
        fc=curves.find('location',index=j)
        for k in fc.keyframe_points:
            f=k.co.x
            if 66.5 < f < 86:
                k.co.y=.001*sample(release,f)[j]
            elif j==2:
                for arc in arcs:
                    if arc[0][0]<f<arc[-1][0]:
                        k.co.y+=.001*sample(arc,f)[0]
        fc.update()

def rubber():
    """Retain the rib and compression masks. Dull the worn pad and reduce
    the clear top reflection over the broad black pressure finger."""
    ob=bpy.data.objects.get('QUERY_G.Moulded finger')
    if not ob:
        return
    mat=ob.active_material
    tree=mat.node_tree
    inputs=tree.nodes['Principled BSDF'].inputs
    for name,value in [('Coat Weight',.068), ('Sheen Weight',.068),
                       ('Specular IOR Level',.45), ('Transmission Weight',0.)]:
        socket=inputs[name]
        for link in list(socket.links):
            tree.links.remove(link)
        socket.default_value=value
    # The pad is the most abraded region. Let it scatter more than the
    # glossy joint rolls. The seam and the ribs continue over the bends.
    rough=inputs['Roughness']
    polish=next(n for n in tree.nodes if n.type=='ATTRIBUTE' and n.attribute_name=='Polish')
    rub=tree.nodes.new('ShaderNodeMath')
    rub.operation='MULTIPLY_ADD'
    tree.links.new(polish.outputs['Fac'],rub.inputs[0])
    rub.inputs[1].default_value=.46
    tree.links.new(rough.links[0].from_socket,rub.inputs[2])
    tree.links.new(rub.outputs[0],rough)
    # Dark rubber is still visible through the abrasion.
    for a in ob.data.attributes['Polish'].data:
        a.value *= .49

def readout():
    """Use the stepped fields, including their leading zero and real
    five-cell pitch. Keep the final register where the sight line lands."""
    import shared,region_dsky
    root=bpy.data.objects.get('DSKY_D.Guidance')
    if not root:
        return
    # The alarm read remains through the GO and until the 47 degree
    # guidance refresh. On the final restart we see the guidance resume.
    for ob in root.children:
        if 'cell' not in ob:
            continue
        for curve in ob.animation_data.action.fcurves:
            keys=curve.keyframe_points
            change=next((k for k in keys if k.co.x==95),None)
            if change is not None:
                if any(k.co.x==98 for k in keys):
                    keys.remove(change)
                else:
                    change.co.x=98
                curve.update()
    # P64 N64, sight angle, sink rate in tenths and altitude from the
    # common log. Retain the last lamp. There is no extra query.
    i=base.I('S2',138)
    angle,sink,height=region_dsky.readings(i,region_dsky.APPROACH)
    remaining=round(region_dsky.REDESIGNATE_END-base.telemetry(i)[-1])
    fields=shared._fields('64','06','64',(f'{remaining:02d} {angle:02d}',f'-{sink:05d}',f'+{height:05d}'))
    # Modify only the data rows, preserving the lamp and all other cues.
    for ob in root.children:
        cell=ob.get('cell','')
        if cell.startswith('R'):
            off=cell[-1] not in shared._SEGS[fields[cell[:2]][int(cell[2])]]
            for c in ob.animation_data.action.fcurves:
                if c.data_path in {'hide_render','hide_viewport'}:
                    c.keyframe_points.insert(138,float(off)).interpolation='CONSTANT'
                    c.update()
    # A slight gradient of output across the well-used EL sandwich.
    falloff={'R1':(.85,.83,.93,.82,.81,1.),
             'R2':(.71,.71,.59,.58,.65,.72),
             'R3':(.64,.64,.66,.57,.62,.57)}
    for o in root.children:
        tag=o.get('cell','')
        if tag.startswith('R'):
            level=falloff[tag[:2]][int(tag[2])]
            for p in o.data.attributes['DSKY_Diffusion'].data:
                p.value *= level
    # Light leaking laterally into the idle electrodes keeps a very
    # faint trace of the five-cell matrix behind the narrow ones.
    ghost=bpy.data.materials['DSKY_Detail.Electrodes']
    b=ghost.node_tree.nodes['Principled BSDF'].inputs
    b['Emission Color'].default_value=(.64,.83,.31,1.)
    ghost.cycles.emission_sampling='NONE'
    bleed=b['Emission Strength']
    for f,strength in ((-10,.00145),(30,.00062),(66,.0018),(98,.00145),
                       (107,.00062),(119,.0018),(127,.00145),(135,.00062),(138,.00145)):
        bleed.default_value=strength
        bleed.keyframe_insert('default_value',frame=f)
    for key in ghost.node_tree.animation_data.action.fcurves.find(bleed.path_from_id('default_value')).keyframe_points:
        key.interpolation='CONSTANT'
    # Both vertical strokes respond together as the one comes up, then
    # settle. Keep the existing AC ripple separate from the attack.
    m=bpy.data.materials['DSKY_EMIT_Digits'].copy()
    m.name='S2_EMIT_Last cell'
    tree=m.node_tree
    tree.animation_data.action=tree.animation_data.action.copy()
    socket=tree.nodes['Principled BSDF'].inputs['Emission Strength']
    nominal=socket.default_value
    for f,k in ((65,1.),(66,1.3),(77,1.3),(86,1.08),(97,1.08),(98,1.)):
        socket.default_value=nominal*k
        socket.keyframe_insert('default_value',frame=f)
    for s in 'bc':
        mesh=bpy.data.objects['DSKY_D.R1.5'+s].data
        mesh.materials[0]=m
        # The narrow strokes leak a trace more light into the bond.
        scatter=mesh.attributes['DSKY_Diffusion'].data
        for j in {i for poly in mesh.polygons if poly.material_index==1 for i in poly.vertices}:
            scatter[j].value*=2.2

def apply():
    sc = bpy.context.scene
    c = sc.cycles
    samples = c.samples
    filmlook.quality(sc,'close')
    c.samples = samples
    # The filter is bonded, with the glints on a single surface.
    # One diffuse return from the panel and two specular reflections.
    c.max_bounces=3
    c.glossy_bounces=2
    c.diffuse_bounces=1
    filmlook.motion_blur(sc,.5)
    reach()
    rubber()
    readout()
    camera(sc)
    light(sc)
    sc.frame_set(sc.frame_current)
