"""F • bars 46–47. A hanging column, then the last few millimetres of travel."""

import math

import bpy
from mathutils import Matrix, Vector

import base
import filmlook


def _ease(t):
    t = max(0., min(1., t))
    return t * t * (3. - 2. * t)


def _camera(sc):
    cam = sc.camera
    lens = cam.data
    cam.animation_data_clear()
    lens.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    lens.dof.focus_object = None

    start = Vector((36.112, -.740, .346))
    end = Vector((37.570, -.340, -.090))
    spindle = Vector((38.013, -.018, .136))
    barrel = Vector((38.012, .038, .642))
    clutch = Vector((38.067, -.019, .133))
    prev = None

    # Extra keys outside the cut for the shutter. Bring the head down in
    # one pass. Ease out of most of the travel as the crank comes free.
    for f in range(115):
        travel = .666 * _ease((f+2)/58.) + .334 * _ease((f-20)/79.)
        tilt = _ease((f-7)/47.)
        settle = _ease((f-55)/39.)
        lens.lens = 28.65 + 6.35 * _ease(f/77.)
        lens.keyframe_insert('lens', frame=f)

        eye = start.lerp(end, travel)
        # Stay high enough to see the silver before it turns edge-on.
        # The last part of the descent follows the carrier to its stop.
        eye.z += .038 * math.sin(math.pi * travel)
        eye.z += .044 * _ease((f-12)/44.) * _ease((92-f)/32.)
        eye.y += .048 * math.sin(math.pi * travel)
        # Slip inboard at the stop to separate the grip from the mirror.
        eye.z += .025 * settle
        eye.y += .034 * settle
        # Less than a millimetre of drift per axis on the sliding mount.
        eye.x += .00048*math.sin(.196*f+.98) + .00026*math.cos(.277*f)
        eye.y += .00062*math.sin(.11*f-1.645) + .00025*math.cos(.241*f)
        eye.z += .00072*math.cos(.13*f) - .00041*math.sin(.235*f)

        # Offset the pan from the nominal spindle, leaving its own trim
        # visible against the racks. The selector moves towards frame centre.
        line = (spindle-eye).normalized()
        q = line.to_track_quat('-Z', 'Y')
        x = .049 + .028*tilt + .023*_ease((f-35)/51.) - .074*settle
        y = .396 - .413*tilt - .074*settle
        x += .00113*math.sin(.129*f+.32) + .00051*math.cos(.233*f)
        y += .00164*math.sin(.148*f) + .00067*math.cos(.204*f+2.72)
        aim = (line + q @ Vector((x*36/lens.lens, y*20.25/lens.lens, 0.))).normalized()
        orient = aim.to_track_quat('-Z', 'Y').to_matrix()
        roll = math.radians(-1.7 + 1.59*tilt - .18*settle)
        rot = orient @ Matrix.Rotation(roll, 3, 'Z')
        cam.location = eye
        cam.rotation_euler = rot.to_euler('XYZ', prev) if prev else rot.to_euler('XYZ')
        prev = cam.rotation_euler.copy()
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)

        lens.dof.focus_distance = (barrel.lerp(clutch, tilt)-eye).dot(aim)
        filmlook.dof(cam, 'medium', fstop=5.6 + 4*_ease((f-14)/48.))
        lens.keyframe_insert('dof.focus_distance', frame=f)
        lens.keyframe_insert('dof.aperture_fstop', frame=f)


def _accents(sc):
    sc.view_settings.exposure += .36
    # Less blue veiling light at the far station. Keep detail down into
    # the toe of the stock, without raising print black with the midtones.
    nodes = sc.node_tree.nodes
    if 'LOOK_Distance' in nodes:
        nodes['LOOK_Distance'].inputs[2].default_value = (.081,.111,.149,1.)
    if 'LOOK_Shadow' in nodes:
        nodes['LOOK_Shadow'].inputs[2].default_value = (.0046,.0051,.0061,1.)
    # Keep the housing nearly black, the glass cool and the rim of the
    # square back just warm enough to pick up the colour of the windows.
    for name, ev in [('IAP_rack', -.65), ('Seat_return', -.34), ('IAP_forward', -.59),
                     ('IAP_port', -.66), ('IAP_index', -.15), ('IAP_reflex', -.77),
                     ('IAP_horizon', -1.39), ('Last_station', 1.33), ('IAP_lip', -.49),
                     ('IAP_barrel', 1.12), ('Hood', .19), ('IAP_bounce', -.45)]:
        ob = bpy.data.objects.get('LOOK_'+name)
        if ob and ob.type == 'LIGHT':
            ob.data.exposure += ev

    for name, tint in [('IAP_horizon', (1., .37, .142)), ('IAP_reflex', (1., .48, .212)),
                       ('IAP_forward', (1.,.745,.58)), ('IAP_bounce', (.494,.589,.912)),
                       ('Hood', (.73,.814,1.)), ('IAP_rack', (.89,.94,.812)),
                       ('IAP_pads', (.672, .954, .998)), ('IAP_index', (.57, .839, 1.))]:
        ob = bpy.data.objects.get('LOOK_'+name)
        if ob and ob.type == 'LIGHT':
            ob.data.color = tint

    rig = bpy.data.collections.get('CAMERA')

    def glint(name, pos, target, size, watts, rgb, spread, *, parent=None, receiver=rig, bounces=1):
        light = bpy.data.lights.new('S5_'+name, 'AREA')
        lamp = bpy.data.objects.new(light.name, light)
        sc.collection.objects.link(lamp)
        lamp.parent = parent
        lamp.visible_transmission = False
        lamp.location = pos
        lamp.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        light.energy = watts
        light.shape = 'ELLIPSE'
        light.size, light.size_y = size
        light.color = rgb
        light.spread = math.radians(spread)
        light.cycles.max_bounces = bounces
        if receiver:
            lamp.light_linking.receiver_collection = receiver

    # The pale edge of the real flat turns behind the crank. Confine the
    # returned light to the optical parts so it never draws on the glass.
    box = bpy.data.objects.get('CAMERA_Fold')
    mirror = bpy.data.objects.get('CAMERA_Mirror')
    if box and mirror and mirror.children:
        panes = bpy.data.collections.new('S5_Reflector')
        for piece in mirror.children_recursive:
            panes.objects.link(piece)
        glint('Pupil', (-.014,-.084,.017), (-.014,-.066,.017), (.093,.022), .016,
              (.43,.84,1.), 135, parent=box, receiver=panes, bounces=3)
        glint('Fresnel', (.018,-.085,-.034), (.018,-.065,-.034), (.072,.015), .0043,
              (.41,.819,.95), 134, parent=box, receiver=panes, bounces=3)
        _hood(sc,box,glint)
        # First the front catches the slim port light. Beyond edge-on,
        # the polished back reflects the interior of the light trap.
        trap = _throat(box,sc)
        face = bpy.data.collections.new('S5_Front')
        face.objects.link(bpy.data.objects['CAMERA_Silvering'])
        glint('Lead', (.081,.069,.028), (.0,-.028,0.), (.073,.011), .00081,
              (.48,.815,1.), 154, parent=box, receiver=face)
        glint('Trail', (-.090,.011,-.088), (-.046,.080,-.075), (.066,.047), .029,
              (.52,.91,1.), 112, parent=box, receiver=trap,bounces=2)

    glint('Barrel_line', (38.421,-.493,.813), (38.034,.015,.706), (.038,.29), .58,
          (.615,.837,1.), 33)
    glint('Trunnion', (38.39,-.306,1.104), (37.947,-.133,1.147), (.123,.028), .175,
          (.7,.866,1.), 40)
    glint('Jacket', (38.23,-.218,.026), (37.974,-.086,-.051), (.13,.028), .078,
          (.35,.65,1.), 36)
    # A low return from the port slits, raking the seams over the servo.
    glint('Canopy', (39.905,-1.113,.406), (40.52,.152,1.205), (.69,.177), .856,
          (.49,.714,1.), 96, receiver=None)


def _hood(sc,box,glint):
    # Shielded scale light. A black phenolic brow leaves just the bottom
    # of the amber diffuser visible to a low eye. Power enters through
    # the two-hole base inside the casting.
    base = bpy.data.objects.new('S5_Scale lamp',None)
    sc.collection.objects.link(base)
    base.parent = box
    base.location = (.046,-.092,.134)
    base.rotation_euler.y = .283
    base.scale = (.88,.93,.885)
    base.empty_display_size = .01
    amb = bpy.data.materials.new('S5_Amber')
    amb.use_nodes = True
    ps = amb.node_tree.nodes['Principled BSDF']
    ps.inputs['Base Color'].default_value = (.20,.044,.012,1.)
    # A frosted cover over a grain-of-wheat lamp. Only the middle
    # of the glass approaches filament colour.
    t = amb.node_tree
    coord = t.nodes.new('ShaderNodeTexCoord')
    fall = t.nodes.new('ShaderNodeVectorMath')
    fall.operation = 'DISTANCE'
    fall.inputs[1].default_value = (.54,.46,.08)
    t.links.new(coord.outputs['Generated'],fall.inputs[0])
    ramp = t.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = .04
    ramp.color_ramp.elements[0].color = (1.,.52,.208,1.)
    ramp.color_ramp.elements[1].position = .64
    ramp.color_ramp.elements[1].color = (.045,.006,.002,1.)
    ramp.color_ramp.elements.new(.32).color = (.412,.107,.023,1.)
    ramp.color_ramp.interpolation = 'B_SPLINE'
    t.links.new(fall.outputs['Value'],ramp.inputs[0])
    t.links.new(ramp.outputs[0],ps.inputs['Emission Color'])
    ps.inputs['Emission Strength'].default_value = 1.45
    ps.inputs['Roughness'].default_value = .285
    amb.cycles.emission_sampling = 'NONE'

    def shoe(name,xyz,dim,finish,r=.25):
        x,y,z = [k*.0005 for k in dim]
        me = bpy.data.meshes.new('S5_'+name)
        me.from_pydata([(a*x,b*y,c*z) for c in (-1,1)
                        for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]], [],
                       [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
        me.materials.append(bpy.data.materials['CAMERA_'+finish] if finish else amb)
        me.update()
        ob = bpy.data.objects.new(me.name,me)
        ob.parent = base
        sc.collection.objects.link(ob)
        ob.location = Vector(xyz)*.001
        m = ob.modifiers.new('Roundover','BEVEL')
        m.width,m.segments,m.harden_normals = r*.001,3,True
        return ob

    shoe('Escutcheon',(0,-1,0),(40.5,2.6,16),'oxide',1.18)
    shoe('Lamp body',(0,-7.5,0),(26,11.4,13.5),'ebon',1.49)
    shoe('Retainer',(0,-13.7,.35),(26.1,1.9,13.1),'tarnish',.6)
    shoe('Brow',(0,-20.5,2.8),(24,12.7,9.4),'case',1.72)
    shoe('Welt',(0,-26.,.1),(24.6,2,12.1),'ebon',.81)
    # Removable cap, one recessed screw from the same stock as the scale.
    fastener = next((o for o in box.children if o.name.startswith('CAMERA_Slotted')
                     and o.location.y < -.098), None)
    if fastener:
        screw = bpy.data.objects.new('S5_Cap screw',fastener.data)
        sc.collection.objects.link(screw)
        screw.parent = base
        screw.rotation_euler = fastener.rotation_euler.copy()
        screw.location = (.0003,-.027,.0001)
        screw.scale = (.46,)*3
    shoe('Window',(0,-19.7,-3.6),(19.7,11,5.9),None,1.53)
    for x in (-7.,-4.,-1.,2.,5.,8.):
        shoe('Prism',(x,-19.78,-6.45),(.42,10.76,.36),None,.15)
    for side in (-1,1):
        shoe('Cheek',(11*side,-19.8,-2.8),(2,11.4,7.5),'ebon',.61)
        shoe('Flute',(11.93*side,-20.2,2.9),(.54,7.3,.72),'gunmetal',.15)
        stud = bpy.data.objects.get('CAMERA_Peened rivet')
        if stud:
            o = bpy.data.objects.new('S5_Peen',stud.data)
            o.parent = base
            o.location = (.0166*side,-.00226,.0001)
            o.rotation_euler = stud.rotation_euler.copy()
            sc.collection.objects.link(o)
    glint('Scale', (0,-.020,-.0075), (.007,.019,-.071), (.018,.008), .0084,
          (1.,.387,.134), 125, parent=base)


def _throat(box, sc):
    # Two machined lands on the inner shoulder of the black light trap.
    trap = bpy.data.collections.new('S5_Throat')
    sc.collection.children.link(trap)
    profile = [(-22,86.5),(-22,85),(-18,84),(-16,83.5),(-14,82.2),
               (-9,81.7),(-7,82.3),(-5,83),(-4,83),(-4,85),
               (-2,85),(-2,80),(3,78.3),(4,78.1),(9,78),(11,78.4),
               (12,79),(13,84),(16,84),(16,82),(17,82),(18,84),(18,86.5)]
    strips = ['oxide','ebon','oxide','track','satin','stock alloy','oxide',
              'ebon','oxide','stop','dural','satin','stock alloy','bright',
              'satin','dural','track','ebon','gunmetal','nickel','ebon','ebon']
    v,f,ids = [],[],[]
    x,z,theta,length = -37,-78,-2.11,102
    u,w = math.cos(theta),math.sin(theta)
    for offset in (-length/2,length/2):
        for r,y in profile:
            v.append((.001*(x+u*r-w*offset),.001*y,.001*(z+w*r+u*offset)))
    n=len(profile)
    for i in range(n-1):
        f.append((i,i+1,i+1+n,i+n))
        ids.append(i)
    f.extend([tuple(range(n-1,-1,-1)),tuple(range(n,2*n))])
    ids.extend([0,0])
    me = bpy.data.meshes.new('S5_Labyrinth')
    me.from_pydata(v, [], f)
    for key in strips:
        me.materials.append(bpy.data.materials['CAMERA_'+key])
    for p,idx in zip(me.polygons,ids):
        p.material_index = idx
    me.update()
    baffle = bpy.data.objects.new(me.name,me)
    baffle.parent = box
    trap.objects.link(baffle)
    return trap


def _mirror():
    # Relieve the solid mounting bed between the two spring retainers.
    # Seen through this opening, the reverse of the flat can pick up
    # the reflection even after the front has gone edge-on.
    bed = bpy.data.objects.get('CAMERA_Mirror bed')
    flat = bpy.data.objects.get('CAMERA_Optical flat')
    silver = bpy.data.materials.get('CAMERA_slide')
    if not (flat and bed and silver):
        return
    dims = ((.0665,.068),(.044,.061))
    verts = [(x*a,y*b,z) for a,b in dims for z in (-.003,.003)
             for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    faces = []
    for i in range(4):
        j = (i+1)%4
        faces.extend([(i,j,j+4,i+4),(i+8,i+12,j+12,j+8),
                      (i,i+8,j+8,j),(i+4,j+4,j+12,i+12)])
    bed.data.clear_geometry()
    bed.data.from_pydata(verts, [], faces)
    bed.data.update()
    flat.data.materials.append(silver)
    for face in flat.data.polygons:
        if face.normal.z < -.99:
            face.material_index = len(flat.data.materials)-1


def _finishes():
    # The little sealed adjustment plate and the tape binding on the motor lead.
    for item, name, colour in [('Adjustment plate', 'Green enamel', (.026,.051,.029,1.)),
                               ('Binder wrap', 'Waxed linen', (.26,.316,.196,1.))]:
        pieces = [o for o in bpy.data.objects if o.name.startswith('CAMERA_'+item)]
        if not pieces:
            continue
        stock = pieces[0].data.materials[0].copy()
        stock.name = 'S5_'+name
        ps = stock.node_tree.nodes['Principled BSDF']
        c = ps.inputs['Base Color']
        if c.is_linked:
            stock.node_tree.links.remove(c.links[0])
        c.default_value = colour
        for part in pieces:
            part.data.materials[0] = stock
    # Tint the stock under the existing handling marks, preserving patina.
    for name, rgb in [('ALAMOS_Display.rack', (1.13,1.12,.73)),
                      ('ALAMOS_panel', (1.08,1.14,.776)),
                      ('ALAMOS_drawer', (1.03,1.098,.838)),
                      ('CAMERA_paper tape', (1.46,1.29,.854))]:
        mat = bpy.data.materials.get(name)
        if not mat:
            continue
        tree = mat.node_tree
        col = tree.nodes['Principled BSDF'].inputs['Base Color']
        if col.is_linked:
            tint = tree.nodes.new('ShaderNodeMixRGB')
            tint.blend_type = 'MULTIPLY'
            tint.inputs[0].default_value = 1.
            tint.inputs[2].default_value = (*rgb,1.)
            tree.links.new(col.links[0].from_socket, tint.inputs[1])
            tree.links.new(tint.outputs[0], col)
    monitor = bpy.data.materials.get('ALAMOS_EMIT_Fringes')
    if monitor:
        monitor.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value *= 1.85


def _trim():
    # Bring the trim forward while the pads can still be seen. The bearings
    # and the control loom share key times. Keep the lag in the free loop,
    # the angle at the stop, the selector timing and the later exposure.
    names = ('Outer bearing', 'Inner bearing', 'Service loop', 'Slack')
    group = [bpy.data.objects.get('CAMERA_'+name) for name in names]
    if not all(group):
        return
    for name, ob in zip(names, group):
        line = name == 'Service loop'
        tail = name == 'Slack'
        src = ob.data if line else ob
        ad = src.animation_data
        if not ad or not ad.action:
            continue
        for fc in base.action_curves(ad.action):
            if tail:
                if fc.data_path != 'rotation_axis_angle' or fc.array_index != 0:
                    continue
            elif line:
                if not fc.data_path.endswith('.co'):
                    continue
            elif fc.data_path != 'rotation_euler':
                continue
            rest = fc.evaluate(99)
            for k in fc.keyframe_points:
                f, y = k.co
                if not -20 <= f < 80:
                    continue
                if tail:
                    k.co_ui = (f, 1.52*y)
                else:
                    ahead = 10 * _ease((f+7)/37) * _ease((59-f)/28)
                    k.co_ui = (f-ahead, rest+1.66*(y-rest))
            fc.update()


def apply():
    sc = bpy.context.scene
    cap = sc.cycles.samples
    # The direct canopy return provides the fill. Spend the remaining
    # paths on glass and reflected metal, keeping the scene's sample cap.
    filmlook.quality(sc, 'medium', threshold=.05)
    sc.cycles.samples = cap
    sc.cycles.diffuse_bounces = 1
    sc.cycles.max_bounces = 5
    sc.cycles.glossy_bounces = 3
    filmlook.motion_blur(sc, .48)
    _camera(sc)
    _mirror()
    _accents(sc)
    _finishes()
    _trim()
    sc.frame_set(1)
