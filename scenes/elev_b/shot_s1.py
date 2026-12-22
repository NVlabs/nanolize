"""The other shift. The red shoulder rides the centre line."""
import math
from random import Random

import bpy
from mathutils import Vector

import base
import filmlook
import shared


def _slide(f):
    # Straight track with handles beyond each cut. The dolly loses about
    # one fifth of its speed while 07 slows. The near rail rides the dolly.
    t = (f - 1) / 83
    u = t + .115*t*(1.-t)
    return Vector((-55.12 + 1.97*u, 1.78 - 3.68*u, -25.23 - 1.05*u))


def _linear(ob):
    for curve in ob.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = 'LINEAR'


def _camera(cam):
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    cam.data.lens = 38.25
    cam.data.dof.focus_object = None
    cam.data.dof.aperture_blades = 7
    cam.data.dof.focus_distance = 57.
    filmlook.dof(cam, 'wide', 4.5)
    for f in range(86):
        t = (f - 1) / 83
        cam.location = _slide(f)
        # Pan on the ribbon itself. A little compliance in the tilting
        # head, less than two pixels, leaves the horizontal match exact.
        tilt = .019*math.sin(7.3*t) - .008*math.sin(12.4*t)
        target = (0, 0, 2.25 - 2.08*t - .25*t*(1.-t) + tilt)
        cam.rotation_quaternion = base.camera_rotation(cam.location, target, (0,0,1))
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
    _linear(cam)


def _strip(scene, name, pos, aim, power, color, size, spread, roll=0):
    name = 'S1_' + name
    data = bpy.data.lights.new(name, 'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.energy = power
    data.spread = math.radians(spread)
    data.color = color
    data.cycles.max_bounces = 1
    lamp = bpy.data.objects.new(name, data)
    scene.collection.objects.link(lamp)
    lamp.location = pos
    lamp.rotation_euler = (Vector(aim)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    lamp.rotation_euler.rotate_axis('Z', math.radians(roll))
    return lamp


def _light(scene):
    scene.view_settings.exposure += .15
    for label, ratio in (
        ('OPTICS_LAMP_Inspect', .785),
        ('OPTICS_LAMP_Graze', 2.08),
        ('LOOK_West boom', .92),
        ('LOOK_Gantry', 1.26),
        ('LOOK_Lower plate', 1.71),
        ('LOOK_Flood skirt', 1.55),
    ):
        lamp = scene.objects.get(label)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.energy *= ratio

    # Trim colour so the show's animated eclipse irradiance stays intact.
    sun = scene.objects.get('LOOK_SUN')
    if sun and sun.type == 'LIGHT':
        sun.data.color = tuple(.84*c for c in sun.data.color)
    if scene.world and scene.world.use_nodes:
        bounce = scene.world.node_tree.nodes.get('SKY_bg_return')
        if bounce:
            bounce.inputs[0].default_value = (.281, .43, .681, 1.)

    # The working parts pick up short bright reflections off the near rail.
    _strip(scene, 'Guide return', (-6.55, -3.74, 2.45),(-2.37,-5.21,4.23),
           66,(1.,.76,.48),(1.32,.15),67,24)
    _strip(scene, 'North return', (-6.78, 3.54, 2.22),(-1.92,5.28,4.17),
           89,(.69,.85,1.),(1.58,.23),62,-14)
    # Reflected band off the transfer bogie, below the idle door.
    _strip(scene, 'Fork return', (-8.,15.6,-3.72),(-3.31,19.1,-2.9),
           21,(.54,.70,.88),(3.14,.46),61,-18)
    _strip(scene, 'South bounce', (-6.46,-8.18,5.35),(-4.1,-13.6,4.61),
           83,(.62,.79,1.),(1.47,.35),56,12)
    _strip(scene, 'Shutter lip', (-5.45,-8.06,4.9),(-2.37,-10.4,3.84),
           29,(1.,.86,.73),(1.4,.19),42)
    _strip(scene, 'West rail', (-6.04,6.8,1.6),(-3.42,3.08,-4.28),
           192,(.58,.748,1.),(2.67,.32),46,17)
    _strip(scene, 'Inspection skirt', (-5.61,-5.95,2.98),(-3.86,-3.5,-3.94),
           107,(1.,.691,.52),(1.25,.43),56,-34)
    _strip(scene, 'Reel flange', (-5.0,-15.49,4.79),(-4.29,-14.37,4.59),
           5.3,(1.,.82,.62),(.53,.09),53,79)
    # Keep the inspector rigidly mounted on its animated gimbal.
    lamp = scene.objects.get('OPTICS_LAMP_Inspect')
    if lamp and lamp.type == 'LIGHT' and lamp.data.type == 'SPOT':
        lamp.data.spot_size = math.radians(38.)
        lamp.data.spot_blend = .785
        lamp.data.color = (.751, .785, .94)


def _marks():
    # Broken runs of return tape along the two inner flange undersides.
    # Leave the split at each sliding way and the cutaway for the inspector.
    b = shared._Build('S1_', 'Approach', (0,0,0), (0,0,0))
    tape = shared._finish(b.mat('EMIT_Return tape',shared.MARIGOLD,.16,.34),
                          (1.1,2.3,1),.31,'#655B41',.59)
    tape.cycles.emission_sampling = 'NONE'
    nt = tape.node_tree
    p = nt.nodes.get('Principled BSDF')
    nt.links.new(p.inputs['Base Color'].links[0].from_socket,p.inputs['Emission Color'])
    p.inputs['Emission Strength'].default_value = .53
    for s in (-1,1):
        runs = [(-7.75,-6.18), (-4.55,-2.78),(-1.19,-.09),(.06,1.20),
                (2.83,4.32),(4.43,6.68),(6.83,7.74)]
        if s>0:
            runs.insert(1,(-6.06,-4.64))
        for left,right in runs:
            b.box('Inboard tape',((left+right)*.5,s*5.41,4.188),
                  (right-left,.050,.004),tape,.001)
        # Short transverse flags on the end plates either side of each guide.
        for x in (-2.721,-1.281,1.279,2.719):
            b.box('Way index',(x,s*5.53,4.313),(.005,.23,.05),tape,.001)
    # The same width of tape on the two sighting marks of the lower
    # chord, straight over the door corners. Follow its variable section.
    import region_frame as frame
    for a,d in ((-3.21,-3.10),(-3.04,-2.74),(-2.63,-2.02),
                (2.02,2.84),(2.93,3.04),(3.09,3.20)):
        verts=[]
        for y in (a,d):
            for (y0,w0,_),(y1,w1,_) in zip(frame.WEST_STATIONS,frame.WEST_STATIONS[1:]):
                if y0<=y<=y1:
                    x=frame.anchor(-1,y,frame.LOW)[0]-.69*(w0+(w1-w0)*(y-y0)/(y1-y0))
                    verts.extend([(x-.001,y,frame.LOW+h) for h in (-.045,.005)])
                    break
        b.mesh('Alignment',verts,[(0,1,3,2)],tape)


def _traveller(scene):
    # Restore the motion pass's free-flyer to the clear quadrant above
    # the watch. Keep its speed, rotation and double strobe timing.
    tug = scene.objects.get('MO2_tug')
    if not tug: return
    tug.delta_location.z = -77.
    beacon = scene.objects.get('MO2_tug_strobe')
    if beacon:
        beacon.scale = (.082,)*3
        em = next(n for n in beacon.active_material.node_tree.nodes if n.type=='EMISSION')
        em.inputs['Color'].default_value=(.078,.076,.067,1.)
    # At this angle it spans about 72 pixels. Cap the bus, support the
    # two thin wings on axles and separate the cells from the white body.
    b = shared._Build('S1_', 'Tug trim', (0,0,0), (0,0,0))
    b.root.parent = tug
    panel=b.mat('Wafers','#33405B',.39,.36)
    metal=b.mat('Dural','#8E938E',.6,.4)
    foil=b.mat('Insulation','#AD7344',.43,.4)
    dark=b.mat('Aperture','#33353E',.44,.39)
    tug.data.materials.append(panel)
    for f in tug.data.polygons:
        if abs(f.center.y)>1.1: f.material_index=1
    bevel=tug.modifiers.new('S1_Case radius','BEVEL')
    bevel.width=.11
    bevel.segments=2
    bevel.limit_method='ANGLE'
    for s in (-1,1):
        b.rod('Spar',(0,.73*s,0),(0,s*4.61,0),.059,metal)
        for k in range(4):
            y=s*(1.+1.20*k)
            b.rod('Battens',(-.9,y,-.09),(.9,y,.09),.029,metal,8)
        b.rod('Roll end',(-.9,s*1.0,-.09),(-.9,s*4.6,-.09),.038,foil,8)
        b.box('Bus band',(.57*s,0,0),(.15,1.635,1.644),foil,.038)
    for x,r,l,m in ((-1.11,.70,.13,metal),(-1.23,.48,.21,dark),
                    (-1.35,.55,.08,foil),(-1.40,.4,.045,dark)):
        b.cyl('Collar',(x,0,0),r,l,m,'X',.02,16)
    b.cyl('Strobe foot',(0,0,-.86),.105,.18,metal,n=12)


def _watch(scene):
    for name in ('Amber','Bridge','Upper'):
        m = bpy.data.materials.get('WATCH_EMIT_'+name)
        if m:
            p=m.node_tree.nodes['Principled BSDF']
            p.inputs['Emission Strength'].default_value *= 1.92
    work = scene.objects.get('WATCH_LAMP_Work')
    if work:
        # Gain on the filter, leaving the existing keyed dips intact.
        work.data.color = tuple(c*1.88 for c in work.data.color)


def _wings(scene):
    # Measured in the plane of each articulated blanket. In this view the
    # north wing reflects the cool gantry, the south has an amber cast.
    m = bpy.data.materials.get('SOLAR_EMIT_Silicon and amber film')
    if not m: return
    rng = Random(4207)
    for ob in scene.objects:
        if not (ob.name.startswith('SOLAR_') and 'silicon field' in ob.name): continue
        south = ob.parent.name.startswith('SOLAR_S_')
        mesh = ob.data
        a = mesh.attributes.new('S1_film','FLOAT_COLOR','FACE')
        layers = []
        for bay in range(16):
            r = rng.uniform(.88,1.12)
            q = rng.uniform(.82,1.21)
            if south:
                v = math.exp(-((bay-5.5)/3.7)**2)*rng.uniform(.57,1.23)
                layers.append(((1.57+2.1*v)*q,(1.15+.77*v)*q,(.96+.24*v)*q,r))
            else:
                layers.append((q*.94,q*1.19,q*1.53,r))
        for face in mesh.polygons:
            j = max(0,min(15,int((face.center.x-.4)/2.08)))
            a.data[face.index].color = layers[j]
    nt = m.node_tree
    attr = nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name='S1_film'
    p = nt.nodes['Principled BSDF']
    # The S2 glint shader only transmits on views of the rear. The camera
    # here remains on the active side, so this angular term is zero throughout.
    for name in ('Emission Strength','Emission Color'):
        for link in list(p.inputs[name].links):
            nt.links.remove(link)
    p.inputs['Emission Strength'].default_value=0
    attr.location = (p.location.x-590,p.location.y-410)
    for name,output,kind in [('Base Color','Color','VectorMath'),('Roughness','Alpha','Math')]:
        v = nt.nodes.new('ShaderNode'+kind)
        v.operation='MULTIPLY'
        v.location=(p.location.x-210,p.location.y-(220 if kind=='Math' else 0))
        nt.links.new(p.inputs[name].links[0].from_socket,v.inputs[0])
        nt.links.new(attr.outputs[output],v.inputs[1])
        nt.links.new(v.outputs[0],p.inputs[name])


def _negative(scene):
    nt = scene.node_tree
    lens = nt.nodes.get('FILM_lens_halation')
    if lens:
        lens.inputs['Threshold'].default_value=.49
        lens.inputs['Size'].default_value=.775
        lens.inputs['Strength'].default_value=.174
        # Keep a very little density under the grain, including over black.
        dst = lens.inputs[0]
        src = dst.links[0].from_socket
        fog = filmlook._mix(nt,'S1_Print base','ADD',src,(.0027,.0034,.0047,1),
                            x=lens.location.x-172,y=lens.location.y+135)
        nt.links.new(fog,dst)
        nt.nodes['FILM_grade_sat'].inputs['Saturation'].default_value=1.078


def _boom(scene, cam):
    """End of the travelling inspection platform, just past the lens shade.
    The pan head points at the line while the foot follows the straight slide.
    """
    scene.frame_set(42)
    b = shared._Build('S1_', 'Headstock', cam.location, cam.rotation_quaternion.to_euler())
    for f in range(86):
        b.root.location = _slide(f)
        b.root.keyframe_insert('location',frame=f)
    _linear(b.root)
    scene.frame_set(1)
    rail = shared._surface('S1_Angle anodised', '#546071',.51,.356)
    collar = shared._surface('S1_Collar','#4D5864',.65,.331)
    silver = shared._surface('S1_Fittings','#5B5A57',.66,.34)
    keeper = shared._surface('S1_Keeper','#965B27',.51,.42)
    cable = shared._surface('S1_Hose','#363838',.14,.42)
    # Axis projects down across the lower left corner. Local Z faces the lens.
    axis = Vector((1,-.7,-.31)).normalized()
    normal = Vector((.7,1,0)).normalized()
    p = Vector((-.616, -.312, -1.454))
    def rod(name,start,end,radius,mat,n=24):
        return b.rod(name,start,end,radius,mat,n=n)
    def ring(offset,width,radius,mat,n=32):
        rod('Ferrule',p+(offset-width/2)*axis,p+(offset+width/2)*axis,radius,mat,n)
    rod('Rail',p-.46*axis,p+.9*axis,.0335,rail,32)
    for u,w,r,m in ((-.104,.010,.034,keeper),(-.092,.003,.0345,keeper),
                    (0,.086,.039,collar),(-.041,.008,.042,silver),(.041,.008,.042,rail),
                    (.052,.006,.037,silver),(.090,.017,.034,keeper)):
        ring(u,w,r,m)
    for u in (-.028,.025):
        ring(u,.007,.0412,cable)
    q=p+.022*normal+Vector((0,0,.022))
    rod('Ear',q,q+.035*normal,.020,collar,24)
    q+=.036*normal
    rod('Nut',q-.024*axis,q+.024*axis,.022,silver,6)
    rod('Cable guide',q-.027*axis,q+.027*axis,.016,cable)
    for u in (-.026,.026):
        rod('Roll crimp',q+(u-.0045)*axis,q+(u+.0045)*axis,.014,keeper,24)
    rod('Gland',q-.083*axis,q+.073*axis,.012,cable)
    for u in (-.073,-.060,-.047,.041,.059):
        rod('End rings',q+(u-.0025)*axis,q+(u+.0025)*axis,.013,rail,24)
    lead=bpy.data.curves.new('S1_Servo lead','CURVE')
    lead.dimensions='3D'
    lead.bevel_depth=.0083
    lead.bevel_resolution=3
    lead.resolution_u=16
    path=lead.splines.new('BEZIER')
    pts = [(-.41,.012),(-.15,.007),(-.037,0),(.038,0),(.143,.011),(.216,.002),(.42,.026),(.86,.011)]
    path.bezier_points.add(len(pts)-1)
    for (u,v),pt in zip(pts,path.bezier_points):
        pt.co=q+axis*u+normal*v
        pt.handle_left_type=pt.handle_right_type='AUTO'
    lead.materials.append(cable)
    b._obj('Servo lead',lead,(0,0,0),b.root)


def apply():
    scene = bpy.context.scene
    _camera(scene.camera)
    _boom(scene, scene.camera)
    _light(scene)
    _marks()
    _watch(scene)
    _wings(scene)
    _traveller(scene)
    _negative(scene)
    # The common grade, glare and grain are already in the CPU compositor.
    filmlook.motion_blur(scene)
    count = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.04)
    # Long stretches of vacuum converge early. Keep the sample ceiling
    # for the glazed receivers, and the full transparent path for WATCH.
    scene.cycles.adaptive_min_samples = 24
    scene.cycles.max_bounces = 5
    scene.cycles.samples = count
    scene.frame_set(1)
