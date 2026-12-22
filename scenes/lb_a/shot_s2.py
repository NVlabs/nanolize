"""Still open | The pass. Ride up with the steam, find the bowl."""
import sys
import math
import bpy
from mathutils import Vector
import craft
import filmlook


def _track(sc):
    """A rolling start. Follow the cleared space between crock and spoon."""
    cam = sc.camera
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    d.lens = 28.
    d.dof.focus_object = None
    start = Vector((-1.337, -4.84, 1.024))
    end = Vector((-.243, -3.923, 1.465))
    for f in range(1,121):
        t = (f-1)/119
        u = t + .145*t*(1-t)
        eye = start.lerp(end,u)
        target = Vector((-.154+.141*u,0,1.386+.238*u+.024*u*(1-u)))
        ray = (target-eye).normalized()
        cam.location = eye
        cam.rotation_euler = ray.to_track_quat('-Z','Y').to_euler()
        d.dof.focus_distance = ray.dot(Vector((.14,-.23,1.09))-eye)
        cam.keyframe_insert('location',frame=f)
        cam.keyframe_insert('rotation_euler',frame=f)
        d.dof.keyframe_insert('focus_distance',frame=f)
        if f==1:
            craft.sway(cam,'rotation_euler',0,.00064,39,17)
            craft.sway(cam,'rotation_euler',2,.00052,31,23)
    for block in cam,d:
        anim = block.animation_data
        # Object and camera data can share an action in Blender 4.5.
        strip = anim.action.layers[0].strips[0]
        for curve in strip.channelbag(anim.action_slot).fcurves:
            for k in curve.keyframe_points:
                k.interpolation='LINEAR'
            curve.extrapolation='LINEAR'
            curve.update()
    sc.frame_set(1)
    filmlook.dof(cam,'medium',8.)


def apply():
    sc = bpy.context.scene
    _track(sc)
    # Keep the shared lens stack and path depths, and the assembly sample limit.
    cap = sc.cycles.samples
    filmlook.quality(sc,'medium')
    sc.cycles.samples = cap
    filmlook.motion_blur(sc,.5)
    sc.view_settings.exposure += .12
    _lighting(sc)
    _life(sc)


def _trim(name, power):
    ob = bpy.data.objects.get(name)
    if ob and ob.type == 'LIGHT':
        ob.data.exposure += math.log2(power)


def _card(name,xyz,aim,rgb,power,w,h,angle,*regions):
    ld = bpy.data.lights.new('S2_'+name,'AREA')
    ld.energy, ld.color = power, rgb
    ld.shape = 'RECTANGLE'
    ld.size, ld.size_y = w,h
    ld.spread = math.radians(angle)
    ld.cycles.max_bounces = 1
    ob = bpy.data.objects.new(ld.name,ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = xyz
    ob.rotation_euler = (Vector(aim)-Vector(xyz)).to_track_quat('-Z','Y').to_euler()
    if regions:
        rec = bpy.data.collections.new(ob.name+' receivers')
        for region in regions:
            col = bpy.data.collections.get(region)
            if col:
                rec.children.link(col)
        if rec.children:
            ob.light_linking.receiver_collection = rec
        else:
            ob.hide_render = True
    return ob


def _lighting(sc):
    # Let the warm pass lead. Keep the paper date and rear vanes readable.
    for label,power in [('Enamel sky',2.05), ('High vent',1.57), ('Skimmer',1.65),
                        ('Tin bounce',2.05), ('Dusk on china',1.15), ('Broth silk',1.35),
                        ('Opposite transom',.86), ('Shaded gold',1.18),
                        ('Bounce off flags',1.6), ('West silver',1.24)]:
        _trim('LOOK_'+label,power)
    for obj in sc.objects:
        if obj.name.startswith('KITCHEN_LAMP_') and 'task' in obj.name.lower():
            _trim(obj.name,.55)
    _card('Bowl return',(-.29,-.79,1.24),(.18,-.29,.945),
          (1,.766,.497),1.21,.137,.27,58,'BOWL')
    _card('Silver on tin',(-1.91,-.78,1.68),(-.69,.23,1.31),
          (.49,.78,1),3.1,.13,1.03,72,'FIRE','PASS')
    _card('Lamp on boards',(.47,-.87,1.96),(.16,-.28,.89),
          (1,.596,.316),1.75,.22,.17,40,'STALL')
    _card('Street through rain',(2.32,-2.57,2.3),(-.46,-.41,1.47),
          (.423,.66,1),12,1.23,1.84,98,'STALL','SEATS','LIFE')


def _life(sc):
    # The shared rain and breath use emissive scatter. Add glints without
    # changing actual drop widths, source positions or timing.
    _wet_bounce(_card('West pool',(-.55,-1.26,.043),(-1.5,-.17,.50),
                      (1,.51,.217),.84,.115,.056,87,'STALL','WEST'),3.8)
    _wet_bounce(_card('East pool',(1.34,-1.31,.046),(.62,-.14,.54),
                      (1,.58,.312),.71,.097,.069,91,'STALL','SEATS'),19.3)
    for ob in sc.objects:
        if ob.name.startswith('LIFE_visitor '):
            ob.scale *= 1.26
        if ob.name.startswith('LIFE_blanch '):
            ob.scale.x *= 1.16
            ob.scale.z *= 1.17
    for mat in bpy.data.materials:
        if not mat.name.startswith('LIFE_EMIT_') or not mat.use_nodes:
            continue
        gain = 1.
        if 'tin glints' in mat.name: gain=1.82
        if 'blanch ' in mat.name: gain=1.02
        if gain==1.: continue
        tree = mat.node_tree
        for lamp in [n for n in tree.nodes if n.type=='EMISSION']:
            strength = lamp.inputs['Strength']
            if strength.is_linked:
                feed = strength.links[0].from_socket
                op = tree.nodes.new('ShaderNodeMath')
                op.operation = 'MULTIPLY'
                op.name = 'S2_Raking light'
                op.location = lamp.location + Vector((-160,-260))
                op.inputs[1].default_value = gain
                tree.links.new(feed,op.inputs[0])
                tree.links.new(op.outputs[0],strength)
    board=bpy.data.objects.get('STALL_Menu_pivot')
    if board:
        # A little play between the two hook eyes on the return swing.
        for f in range(-4,128,3):
            a = math.tau*(f+16)/91.2
            board.rotation_euler.y = .0066*math.sin(a+.32)+.0016*math.sin(2.17*a)
            board.rotation_euler.z = .009*math.sin(a-.31)
            for axis in (1,2):
                board.keyframe_insert('rotation_euler',index=axis,frame=f)
    sc.frame_set(1)


def _wet_bounce(ob,phase):
    """Reflections from disturbed shallow water on the worn apron.
    Stretch the caustics across the planks. Keep them below the sill."""
    ob.visible_glossy=False
    ld = ob.data
    ld.use_nodes=True
    nt=ld.node_tree
    emit=next(n for n in nt.nodes if n.type=='EMISSION')
    incoming=nt.nodes.new('ShaderNodeNewGeometry')
    incoming.location=(-995,195)
    scale=nt.nodes.new('ShaderNodeVectorMath')
    scale.location=(-782,195)
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=(3.3,6.2,11.2)
    nt.links.new(incoming.outputs['Incoming'],scale.inputs[0])
    wave=nt.nodes.new('ShaderNodeTexNoise')
    wave.location=(-573,195)
    wave.noise_dimensions='4D'
    wave.inputs['Scale'].default_value=1.
    wave.inputs['Detail'].default_value=1.65
    wave.inputs['Roughness'].default_value=.39
    wave.inputs['Distortion'].default_value=.31
    wave.inputs['W'].default_value=phase
    craft.drift(wave.inputs['W'],'default_value',None,.073)
    nt.links.new(scale.outputs[0],wave.inputs['Vector'])
    glint=nt.nodes.new('ShaderNodeMapRange')
    glint.location=(-321,195)
    glint.inputs['From Min'].default_value=.44
    glint.inputs['From Max'].default_value=.69
    glint.inputs['To Min'].default_value=.035
    glint.inputs['To Max'].default_value=2.9
    nt.links.new(wave.outputs['Fac'],glint.inputs[0])
    nt.links.new(glint.outputs[0],emit.inputs['Strength'])
