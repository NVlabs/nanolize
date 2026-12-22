"""The first beat. A small travelling macro over Perrin's running escapement."""
from math import radians, log2, sin, cos
import bpy
from mathutils import Vector, Quaternion
import base
import craft
import filmlook


def _linear(block):
    # Blender can put camera and lens keys in separate slots of one
    # action. Both need the same timing or the image drifts sideways.
    anim = block.animation_data
    for layer in anim.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(anim.action_slot)
            if bag:
                for fc in bag.fcurves:
                    for key in fc.keyframe_points:
                        key.interpolation = 'LINEAR'


def _camera(sc, lens=139, stop=24, span=67.2, centre=(-3.34,-7.45), roll=-28.45,
            tilt=(.133,-.062), offset=(-28,-150), height=13.96):
    cam = sc.camera
    cam.animation_data_clear()
    data = cam.data
    data.lens = lens
    filmlook.dof(cam, 'close', fstop=11)
    # The plane slopes down from the raised endstone towards the lower
    # engraved bridge. Leave the recessed perlage behind it.
    data.dof.aperture_fstop = stop
    data.dof.aperture_blades = 9
    anchor = Vector((*base.HEART[:2],base.TOP+height*.001))
    # Keep focus running from the high balance to the deeper train.
    # Off-axis framing lets us look in from the front without tipping the
    # focal plane away from the bridges. All local lengths here are mm.
    for f in (1,120):
        t = (f-1)/119-.5
        normal = Vector((*tilt,1.)).normalized()
        q = Vector((0,0,1)).rotation_difference(normal) @ Quaternion((0,0,1),radians(roll+t))
        x,y = (q @ Vector(axis) for axis in ((1,0,0),(0,1,0)))
        width = span-2.4*t
        dist = width*lens/data.sensor_width
        sx, sy = offset[0]+9.3*t, offset[1]+2.4*t
        aim = anchor + .001*((centre[0]-.84*t)*x + (centre[1]-.08*t)*y)
        cam.location = aim+.001*(normal*dist + sx*x + sy*y)
        cam.rotation_euler = q.to_euler()
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        data.shift_x = -sx/width
        data.shift_y = -sy/width
        data.dof.focus_distance = dist*.001
        for prop in ('shift_x','shift_y','dof.focus_distance'):
            data.keyframe_insert(prop, frame=f)
    for axis,amount,period in ((0,.00024,57),(1,.00018,42)):
        craft.sway(cam,'rotation_euler',axis,amplitude=amount,
                   frames_per_swing=period,seed=317+axis,frame=120)
    _linear(cam)
    _linear(data)


def _tint(rgb, amount):
    r,g,b = rgb[:3]
    grey = .2126*r + .7152*g + .0722*b
    return tuple(c + amount*(grey-c) for c in (r,g,b))


def _metals(scene):
    # Adjust the two ends of each alloy's grain ramp before the existing
    # patina, scratches and oil mask. Keep the ruby and blued steel intact.
    for name, amount in (('ormolu',.31), ('rose_gold',.23), ('brass',.28),
                         ('index_sector',.25), ('honey',.24), ('frost',.19),
                         ('lemon',.14), ('edge',.13), ('brightcut',.13)):
        mat = bpy.data.materials.get('HEART_'+name)
        if mat:
            for node in mat.node_tree.nodes:
                if node.type == 'VALTORGB':
                    for e in node.color_ramp.elements:
                        e.color = (*_tint(e.color,amount), 1.)
    # A burnished steel face on the moving fork picks up the casement.
    fork = scene.objects.get('HEART_Ancre')
    steel = bpy.data.materials.get('HEART_steel')
    if fork and steel:
        for slot in fork.material_slots:
            if slot.material.name == 'HEART_peacock':
                slot.material = steel


def _screw_heads(scene):
    # The two polished cheeks are the large, flat half-discs either side
    # of the driver slot. The smaller arcs are actual cuts in the model.
    # Give each large head a different last pass on the polishing wheel.
    for part, finish, degrees, pitch in (
        ('Rochet','blue',68,.76), ('Cliquet','storm',314,1.17),
        ('Pont_du_barillet','plum',137,.94), ('Coq_ajoure','indigo',201,1.24),
        ('Coq_ajoure','steel',102,.85), ('Pont_de_minuterie','blue',283,.89),
        ('Pont_de_minuterie','plum',35,1.15), ('Pont_des_secondes','storm',164,.80),
        ('Pont_des_secondes','straw',78,1.1), ('Pont_dechappement','steel',243,1.21),
        ('Pont_dechappement','blue',345,.83), ('Sautoir','storm',114,1.14),
        ('Sautoir','blue',227,.78)):
        ob = scene.objects.get('HEART_'+part)
        if ob is None:
            continue
        mesh = ob.data
        idx = mesh.materials.find('HEART_'+finish)
        if idx < 0:
            continue
        # A plain milled half has 57 vertices, one with tool nicks has 72.
        # The circular seat below both halves has 56.
        cheeks = [p for p in mesh.polygons if p.loop_total in (57,72)
                  and p.material_index == idx and p.normal.z > .999]
        if len(cheeks) != 2:
            continue
        mat = mesh.materials[idx].copy()
        mat.name = 'S3_Polish_' + part + '_' + finish
        tree = mat.node_tree
        for node in list(tree.nodes):
            if node.type == 'TEX_NOISE' and node.inputs['Scale'].default_value > 10:
                node.inputs['Scale'].default_value *= pitch
            if node.type == 'VECT_MATH' and node.operation == 'MULTIPLY':
                spin = tree.nodes.new('ShaderNodeVectorRotate')
                spin.location = (-1060,-200)
                spin.rotation_type = 'Z_AXIS'
                spin.inputs['Angle'].default_value = radians(degrees)
                tree.links.new(node.inputs[0].links[0].from_socket,spin.inputs['Vector'])
                tree.links.new(spin.outputs[0],node.inputs[0])
        mesh.materials.append(mat)
        for p in cheeks:
            p.material_index = len(mesh.materials)-1
        # Some turning lines have taken the blue again after re-tempering.
        # Only tint the raised facets within the head, preserving every cut.
        rim = [mesh.vertices[i].co for p in cheeks for i in p.vertices]
        x,y = ((min(v[j] for v in rim)+max(v[j] for v in rim))/2 for j in (0,1))
        z = rim[0].z
        r2 = max((v.x-x)**2+(v.y-y)**2 for v in rim)
        phase = radians(degrees)
        for face in mesh.polygons:
            if face.loop_total != 4:
                continue
            pt = face.center
            if not .0000005 < pt.z-z < .000007:
                continue
            dx,dy = pt.x-x,pt.y-y
            if dx*dx+dy*dy < r2 and (sin(3580*dx+phase) +
                    cos(5140*dy-phase) > .35+2*(pitch-1)):
                face.material_index = len(mesh.materials)-1


def _lighting(scene):
    # Keep the shared practical's colour and motion. Take some width out
    # of its reflection with a little negative fill on the room side.
    for name, gain in (
        ('LAMP_LAMP_Key', .44), ('LAMP_LAMP_Spill', .38),
        ('LOOK_Silk', .21), ('LOOK_Filament', .60), ('LOOK_Amber rim', .29),
        ('LOOK_Lip', .28), ('LOOK_Raking', .90), ('LOOK_Catch', .29),
        ('LOOK_Kick', .7), ('LOOK_Stairwell', .61), ('LOOK_Skylight', .82),
        ('LOOK_Maple bounce', .30), ('LOOK_Rim', 1.15), ('LOOK_Ceiling', .52)):
        obj = scene.objects.get(name)
        if obj is not None and obj.type == 'LIGHT':
            obj.data.exposure += log2(gain)
    for tag in ('Silk','Opal bounce','Rim','Blue hour','Lace','Skylight','Stairwell','Ceiling'):
        lamp = scene.objects.get('LOOK_'+tag)
        if lamp:
            lamp.data.color = _tint(lamp.data.color,.5 if tag in ('Silk','Opal bounce') else .30)
    scene.view_settings.exposure -= .25
    group = bpy.data.collections.new('S3_Reflections')
    scene.collection.children.link(group)

    def strip(name, pos, size, watts, colour, angle, gloss=False,
              aim=(0,-6,0), spread=180):
        light = bpy.data.lights.new('S3_'+name, 'AREA')
        light.color = colour
        light.energy = watts
        light.shape = 'RECTANGLE'
        light.size, light.size_y = [x*.001 for x in size]
        light.spread = radians(spread)
        light.cycles.max_bounces = 1
        ob = bpy.data.objects.new(light.name,light)
        ob.visible_volume_scatter = False
        ob.visible_diffuse = not gloss
        group.objects.link(ob)
        ob.location = Vector(base.SUBJECTS['S3'])+.001*Vector(pos)
        ob.rotation_euler = ((Vector(aim)-Vector(pos)).to_track_quat('-Z','Y')
                             @ Quaternion((0,0,1),radians(angle))).to_euler()
        return ob

    # A reflected, moving sliver of the shade follows the real suspension.
    lip = strip('Jade lip', (25,38,82), (4,36), .0073, _tint((.135,1.,.675),.55), 37, True)
    pivot = scene.objects.get('LAMP_Hook pivot')
    if pivot is not None:
        lip.parent = pivot
        lip.location -= pivot.location
    # Casement and the glint of light it throws back off the near steel.
    strip('Casement', (77,19,26), (46,6), .111, _tint((.26,.48,1.),.30), -22)
    strip('Steel', (11,61,102), (24,8), .015, _tint((.36,.58,1.),.30), -26, True)
    strip('Points', (53,16,79), (4,21), .0027, _tint((.6,.78,1.),.30), -38, True, aim=(17,-22,0))
    # A warmer line on the rim and a short highlight on the ruby.
    strip('Porcelain', (14,33,59), (20,4), .0058, (1.,.81,.59), 10, True)
    strip('Opal', (-72,-24,27), (4,13), .0127, (1.,.717,.52), 19,
          aim=(0,-12,1), spread=24)


def apply():
    scene = bpy.context.scene
    samples = scene.cycles.samples
    # Allow for a wider cone of rays on the out-of-focus bench.
    filmlook.quality(scene,'close', threshold=.034)
    scene.cycles.samples = samples
    # A narrow shutter resolves the fast timing screws. The beat and the
    # spring's deformation still run at the same speed as on the bench.
    filmlook.motion_blur(scene, shutter=1/200)
    _camera(scene)
    _metals(scene)
    _screw_heads(scene)
    _lighting(scene)
    scene.frame_set(scene.frame_current)
