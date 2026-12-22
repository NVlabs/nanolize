"""The last reel • S1. Come past the stool, towards the only machine still lit."""
import math
import bpy
from mathutils import Vector
import base as b
import filmlook
import look

# A short diagonal track off the end of the bench.
START = (1.970,-3.534,1.697)
END   = (1.386,-3.036,1.793)
IN    = (-.966,-1.162,.935)
OUT   = (-.848,-1.019,1.033)
FOCUS = (-.68,-.94,1.25)
LENS  = 23.5
STOPS = {
    'ROOM_LAMP_stairs': -1.22,
    'ROOM_LAMP_indirect': -.22,
    'LOOK_landing wall': -1.31,
    'LOOK_paper return': -1.6,
    'LOOK_opal return': -1.19,
    'LOOK_east plaster': -.76,
    'LOOK_across the aisle': -1.18,
    'BREAK_LAMP_Cue': -.64,
    'REELS_LAMP_I_observation': -.255,
    'REELS_LAMP_I_service': .19,
    'LOOK_dirty port': 1.15,
    'LOOK_motor return': 1.74,
    'ARC_LAMP_I_Side': .15,
    'ARC_LAMP_I_Back': -.14,
    'LOOK_vent spill': 1.39,
    'GATE_LAMP_thread_I': .46,
    'LOOK_cream enamel': .35,
    'MOTION_Street through stair': -.8,
}

TINTS = {
    'ROOM_LAMP_stairs': (.58,.913,.759),
    'LOOK_landing wall': (.599,1.,.821),
    'MOTION_Street through stair': (.68,.96,.76),
    'LOOK_east plaster': (.59,.725,1.),
    'LOOK_across the aisle': (.495,.654,1.),
    'LOOK_paper return': (1.,.652,.458),
    'ARC_LAMP_I_Side': (.565,.743,1.),
    'LOOK_motor return': (.551,.716,1.),
    'LOOK_vent spill': (.726,.81,1.),
}

def track(cam):
    cam.animation_data_clear()
    lens=cam.data
    lens.animation_data_clear()
    lens.lens=LENS
    lens.sensor_width=36.
    lens.dof.focus_object=None
    cam.rotation_mode='XYZ'
    for frame,pos,aim in ((1,START,IN),(150,END,OUT)):
        cam.location=pos
        direction=(Vector(aim)-Vector(pos)).normalized()
        cam.rotation_euler=direction.to_track_quat('-Z','Y').to_euler()
        for key in ('location','rotation_euler'):
            cam.keyframe_insert(key,frame=frame)
        lens.dof.focus_distance=direction.dot(Vector(FOCUS)-Vector(pos))
        lens.dof.keyframe_insert('focus_distance', frame=frame)
    for obj in (cam,lens):
        for fc in obj.animation_data.action.fcurves:
            # Cut in while already travelling past the bench. Keep the move
            # smooth and breathe out over the last two seconds as we reach I.
            start,end=fc.keyframe_points
            delta=end.co-start.co
            start.interpolation='BEZIER'
            start.handle_right_type=end.handle_left_type='FREE'
            start.handle_right=start.co+Vector((delta.x/3,delta.y*.241))
            end.handle_left=end.co-Vector((delta.x/3,delta.y*.027))
            if fc.data_path=='rotation_euler' and fc.array_index in (0,2):
                m=fc.modifiers.new('NOISE')
                m.strength=.00157
                m.scale=34+fc.array_index*9
                m.phase=14.2+fc.array_index*3.7
                m.depth=1
    filmlook.dof(cam,'wide',fstop=5.6)


def _scale_air(name,control,scale):
    mat=bpy.data.materials.get(name)
    if mat and mat.use_nodes:
        gain=mat.node_tree.nodes.get(control)
        if gain and gain.type=='VALUE':
            gain.outputs[0].default_value*=scale

def _area(name,pos,aim,size,color,power,degrees,projection=0.):
    ld=bpy.data.lights.new("S1_"+name, 'AREA')
    ld.shape='RECTANGLE'
    ld.size,ld.size_y=size
    ld.color=color
    ld.energy=power
    ld.spread=math.radians(degrees)
    ld.cycles.max_bounces=1
    ob=bpy.data.objects.new(ld.name,ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location=pos
    ob.rotation_euler=(Vector(aim)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    if projection:
        # The shot starts with global frame one. The return follows picture density.
        b.projected_level(ld,'energy',power,exponent=projection)
    return ob

def _follow_practical(light,source,contrast=1.):
    # Bake just the reflected light, using the practical's existing timing.
    leak=bpy.data.objects.get(source)
    if not leak or leak.type!='LIGHT': return
    ad=leak.data.animation_data
    if not ad or not ad.action: return
    curve=ad.action.fcurves.find('energy')
    if not curve: return
    frames=range(-2,157,2)
    mean=sum(curve.evaluate(f) for f in frames)/len(frames)
    if mean<=0.: return
    power=light.data.energy
    for f in frames:
        light.data.energy=power*max(.4,1+contrast*(curve.evaluate(f)/mean-1))
        light.data.keyframe_insert('energy',frame=f)

def spill():
    # The landing tube sees the worn floor through a changing slit past the door.
    w=_area('Landing return',(-3.85,-1.084,1.925),(-1.82,-1.82,.0),
            (.107,.116),(.419,.944,.772),4.1,46)
    w.visible_glossy=False
    _follow_practical(w,'ROOM_LAMP_stairs')
    # Glazing and its light-painted reveal, rim on the mechanism and wall behind.
    _area('Nickel',(-1.09,-.265,1.46),(-.67,-.95,1.35),
          (.117,.273),(.61,.74,1.),8.2,123,.76)
    _area('High return',(-.667,-.728,1.356),(-1.24,-.13,1.645),
          (.066,.131),(.54,.728,1.),7.1,97,.88)
    # Unfiltered leakage from opposite sides of the lamphouse.
    under=_area('Under the lip',(-.245,-1.145,.973),(-.683,-1.36,.45),
                (.28,.092),(.79,.858,1.),.435,96)
    back=_area('Far louvres',(-1.053,-1.199,1.46),(-1.82,.0,1.84),
               (.386,.057),(.807,.815,1.),1.58,91)
    # The open lid throws a sliver of port light onto the spinning face.
    hub=b.M(0,*b.UPPER)
    glint=_area('Inside the lid',hub+Vector((.144,.151,-.069)),hub,
                (.032,.198),(.903,.925,1.),.166,93,.57)
    glint.rotation_euler.rotate_axis('Z',.38)
    aisle=bpy.data.objects.get('LOOK_across the aisle')
    if aisle:
        _follow_practical(aisle,'ARC_LAMP_I_Side',2.1)
    for bounce in (under,back):
        _follow_practical(bounce,'ARC_LAMP_I_Side',2.35)

def _accentuate_arc():
    # Emphasise movement of the light across the painted steel. Keep both
    # original timings and shield against a revised or already boosted curve.
    for name in ('ARC_LAMP_I_Side','ARC_LAMP_I_Back'):
        ob=bpy.data.objects.get(name)
        if not ob or ob.type!='LIGHT': continue
        ad=ob.data.animation_data
        if not ad or not ad.action: continue
        fc=ad.action.fcurves.find('energy')
        if not fc or not fc.keyframe_points or fc.modifiers: continue
        values=[p.co.y for p in fc.keyframe_points]
        mean=sum(values)/len(values)
        if mean<=0 or min(values)<.75*mean or max(values)>1.25*mean: continue
        for p in fc.keyframe_points:
            p.co.y=mean+(p.co.y-mean)*1.52
        fc.update()

def _surface_notes():
    # Spread each pair of nib edges on the curved sheet, retaining the
    # original broken line, the taper of each stroke and its radial offset.
    mark=bpy.data.objects.get('ARC_I_Chalk_number')
    if mark:
        mesh=mark.data
        for face in mesh.polygons:
            a,c,d,e=[mesh.vertices[i] for i in face.vertices]
            for left,right in ((a,c),(e,d)):
                extra=(left.co-right.co)*.175
                left.co+=extra
                right.co-=extra
        mesh.update()
        ink=mark.active_material.node_tree.nodes['Principled BSDF']
        ink.inputs['Base Color'].default_value=(.681,.596,.391,1.)

    # A faded blue shop rag on the tray. Leave the existing oil stains.
    for name,dye in [('STAND_rag',(.042,.122,.287,1.)),
                     ('STAND_selvage',(.029,.076,.186,1.))]:
        cloth=bpy.data.materials.get(name)
        if cloth:
            for ramp in cloth.node_tree.nodes:
                if ramp.type=='VALTORGB':
                    ramp.color_ramp.elements[-1].color=dye

    # Show the mottling and the passing reflections in the lid lining.
    for where in ('upper','lower'):
        lid=bpy.data.materials.get('MOTION_Flange light '+where)
        if lid:
            enamel=lid.node_tree.nodes['Principled BSDF']
            ramp=enamel.inputs['Base Color'].links[0].from_node
            if ramp.type=='VALTORGB':
                for el,k in zip(ramp.color_ramp.elements,(.82,1.09)):
                    el.color=(*(c*k for c in el.color[:3]),1.)
            look._strength(lid,enamel,1.45)

    # Keep local colour in the box and label when the eye adapts to the
    # arc. Work on the original textured colours, preserving age and grime.
    for name,ratios in (
            ('POWER_caseFinish',(1.69,.93,.82)),
            ('POWER_ruby',(1.69,.93,.82)),
            ('POWER_transfer',(1.24,1.21,1.14)),
            ('REELS_label',(1.14,.98,.38)),
            ('REELS_old_tape',(1.25,1.19,.61)),
            ('BENCH_blue',(1.12,1.24,1.66)),
            ('ARC_bakelite',(1.83,.74,.92)),
            ('BREAK_Tobacco yarn',(1.60,1.42,1.55)),
            ('BREAK_Rib knit',(1.55,1.36,1.49))):
        mat=bpy.data.materials.get(name)
        if not mat: continue
        tree=mat.node_tree
        base=tree.nodes['Principled BSDF'].inputs['Base Color']
        if base.is_linked:
            gain=tree.nodes.new('ShaderNodeVectorMath')
            gain.operation='MULTIPLY'
            gain.inputs[1].default_value=ratios
            tree.links.new(base.links[0].from_socket,gain.inputs[0])
            tree.links.new(gain.outputs[0],base)

def illumination(scene):
    for name,stops in STOPS.items():
        lamp=bpy.data.objects.get(name)
        if lamp and lamp.type=='LIGHT':
            look.trim(lamp,stops)
    for name,color in TINTS.items():
        lamp=bpy.data.objects.get(name)
        if lamp and lamp.type=='LIGHT':
            lamp.data.color=color
    glass=bpy.data.materials.get('PORT_EMIT_I_glazing')
    if glass and glass.use_nodes:
        for node in glass.node_tree.nodes:
            if node.type=='EMISSION':
                look._strength(glass,node,.95)
    for name,degrees in (('REELS_LAMP_I_service',119),('REELS_LAMP_I_observation',127)):
        lamp=bpy.data.objects.get(name)
        if lamp and lamp.type=='LIGHT' and lamp.data.type=='AREA':
            lamp.data.spread=math.radians(degrees)
    _scale_air('LIFE_EMIT_I_muzzle_air','Booth air gain',2.18)
    _scale_air('LIFE_EMIT_I_glints','Fleck gain',1.5)
    _scale_air('LIFE_EMIT_I_projected_air','House air gain',.46)
    spill()
    _accentuate_arc()
    scene.view_settings.exposure+=.47
    fall=scene.node_tree.nodes.get('FILM_lens_fall')
    if fall: fall.inputs[1].default_value=-.235

def apply():
    sc=bpy.context.scene
    track(sc.camera)
    # A single 23 mm fastener on the back of the parked magazine catches
    # a white square in the otherwise dark right edge. Keep its shadow.
    nut=bpy.data.objects.get('REELS_II_upper_nut')
    if nut and nut.type=='MESH' and max(nut.dimensions)<.03:
        nut.visible_camera=False
    _surface_notes()
    illumination(sc)
    cap=sc.cycles.samples
    filmlook.quality(sc,'wide',threshold=.042)
    sc.cycles.samples=cap
    filmlook.motion_blur(sc,.167)
    sc.frame_set(sc.frame_current)
