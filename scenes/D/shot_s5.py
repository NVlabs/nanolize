"""Nose to nose, S5 • The catch. Blue caught between the two flanges."""
import math

import bpy
from mathutils import Quaternion, Vector

import base
import filmlook

# Metres from Eagle's mating plane, 36 mm gate.
LENS = 76.
STOP = 12.


def _ring(frame, start, hz, decay):
    """Small angular return of the camera mount after a load on the tunnel."""
    t = max(0., (frame - start) / base.FPS)
    return math.exp(-t*decay) * math.sin(math.tau*hz*t)


def _marks(frame):
    t = (frame-1) / (base.FRAMES['S5']-1)
    drift = .58*t + .42*base.ease(t)
    draw = base.retract(frame)
    half = .5*base.gap(frame)
    # Stay just below the middle of the opening, coming dead level with the
    # mating plane as the last millimetres of sky disappear between the rims.
    az = -65.8 - 1.35*drift - 3.85*base.ease((frame-94.)/107.)
    radius = 1.605 - .012*drift + .027*base.ease((frame-104.)/99.)
    height = .167*(1.-.395*t-.605*draw)
    height -= .019*base.ease((frame-22.)/68.)*(1.-base.ease((frame-111.)/43.))
    p = base.polar(radius,az,height)

    # Bring the pin to centre and descend a little ahead of the upper
    # flange. The wire on Eagle comes in as the fork slips out of sight.
    offset = .155 + .026*draw
    lead = base.ease((frame-base.CAPTURE)/54.)*(1.-base.ease((frame-103.)/49.))
    mid = half - .013 + .001*draw - .022*lead
    aim = base.polar(.3+.107*draw,az,mid) + base.polar(offset,az+90,0.)
    kick = (.00069*_ring(frame,base.CAPTURE,4.15,5.5)
            + .00035*_ring(frame,base.LOCK,6.2,8.5))
    aim += Vector((.54*kick,0.,kick))
    q = base.view(p,aim,61.0 - 2.0*draw)

    # The focus marks are on the near cheek of the clevis, then the mating
    # land. Pull the focus as the clevis falls into the collar's shadow.
    reach = base.ease((frame-119.)/27.)
    knee = base.polar(.273,-36,.073+max(0.,base.CAPTURE-frame)*base.CONTACT_SPEED/base.FPS)
    land = base.polar(.500,-51,half)
    mark = knee.lerp(land,reach)
    focus = (mark-p).dot((aim-p).normalized())
    return p,q,focus


def _camera(scene):
    cam = scene.camera
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'QUATERNION'
    d.type = 'PERSP'
    d.lens, d.sensor_width, d.sensor_fit = LENS, 36., 'HORIZONTAL'
    d.shift_x = d.shift_y = 0.
    d.clip_start, d.clip_end = .005, 1.e9
    d.dof.focus_object = None
    filmlook.dof(cam,'close',fstop=STOP)
    # Stop down past the kit preset to cover the curve of the one-metre
    # rings at this distance. Sunlit stock still carries the highlights.
    d.dof.aperture_fstop = STOP
    for frame in range(-10,197):
        eye,rotation,focus = _marks(frame)
        base.keypose(cam,frame,eye,rotation)
        d.dof.focus_distance = focus
        d.keyframe_insert('dof.focus_distance',frame=frame)
    base.linear(cam)
    base.linear(d)


def _handles():
    # The set already plays through f217. Extend its two travelling roots back
    # before zero with the same approach and planet solutions as the set.
    ship = base.part('CSM.Root')
    planet = base.part('Earth')
    for f in range(-10,0):
        base.keypose(ship,f,*base.csm_pose('S5',f))
    for f in (-16,-8):
        base.keypose(planet,f,*base.earth_pose('S5',f))
    for ob in (ship,planet):
        for curve in ob.animation_data.action.fcurves:
            for k in curve.keyframe_points:
                if k.co.x < 0:
                    k.interpolation = 'LINEAR'

    # Continue the speck's incoming drift at the head. A fixed change of
    # attitude lets one soft glint reach this angle at f8, away from the fork.
    chip = bpy.data.objects.get('LIFE_Free.Sliver')
    if chip and chip.animation_data and chip.animation_data.action:
        action = chip.animation_data.action
        if action.name.startswith(chip.name + ' drift'):
            chip.delta_rotation_quaternion = Quaternion(
                (-.526,-.263,-.809), math.radians(13.3))
            for curve in action.fcurves:
                if curve.data_path in ('location','rotation_quaternion'):
                    curve.extrapolation = 'LINEAR'


def _return(scene):
    # Model the thin streak bounced off the sunlit aluminium near the mouth
    # of the funnel. Its path goes dark as the collar covers the land.
    if bpy.data.objects.get('LOOK_Sun') is None:
        return
    scene.view_settings.exposure -= .15
    # Slightly open the toe for the blue-black telescoping sleeve. Keep
    # zero at zero and let the falloff hold the white edges of the rings.
    if scene.node_tree:
        nodes = scene.node_tree.nodes
        if 'FILM_lens_fall' in nodes:
            nodes['FILM_lens_fall'].inputs[1].default_value = -.46
        if 'FILM_stock_Speed' in nodes:
            nodes['FILM_stock_Speed'].inputs[0].default_value = .019
    name = 'S5_Return from mating land'
    data = bpy.data.lights.new(name,'AREA')
    lamp = bpy.data.objects.new(name,data)
    scene.collection.objects.link(lamp)
    lamp.location = base.polar(.422,-92,.036)
    lamp.rotation_euler = (Vector((.024,-.032,.073))-lamp.location).to_track_quat('-Z','Y').to_euler()
    data.shape = 'RECTANGLE'
    data.size, data.size_y = .559, .072
    data.color = (.733,.834,1.)
    data.cycles.max_bounces = 1
    for f in range(60,161):
        data.energy = (.130 + .335*base.ease((f-68)/48))*base.ease((base.gap(f)-.032)/.050)
        data.keyframe_insert('energy',frame=f)
    base.linear(data)


def _finishes():
    # Knock down the broad glint on the outside diameters and keep the
    # narrow bright lands on either side of the black wiper. Vary the
    # tooling by workpiece, retaining the local wipe and tool damage.
    def stock(name, gain, pitch, bite):
        m = bpy.data.materials.get(name)
        if not m or not m.node_tree:
            return
        for n in m.node_tree.nodes:
            if n.label == 'Alloy' and n.type == 'VECT_MATH':
                tint = n.inputs[1]
                tint.default_value = tuple(x*y for x,y in zip(tint.default_value,gain))
            if n.label == 'Feed per metre':
                n.inputs[1].default_value[2] *= pitch
            if n.label in ('Ground finish','Interrupted grain'):
                n.inputs[1].default_value *= bite
                n.inputs[2].default_value *= bite

    for label, rgb, pitch, bite in (
            ('band',(.60,.54,.45),1.46,.57),
            ('skin',(.84,.81,.77),.76,.82),
            ('skin2',(.87,.77,.64),.9,.72),
            ('plate',(.81,.76,.69),1.16,.56),
            ('arris',(1.08,1.03,.97),1.,.84)):
        stock('DROGUE_LM.Finish '+label,rgb,pitch,bite)
    stock('PROBE_CSM.Running land | worn anodise',(.68,.74,.83),.79,.67)
    stock('PROBE_CSM.Forged 2024',(.86,.9,.93),1.13,.76)
    stock('PROBE_CSM.Bearing bronze',(1.27,1.08,.84),1.,.86)
    stock('PROBE_CSM.Cold worked slot',(1.1,1.1,1.08),1.,.79)

    # Carry the polish one facet farther around the rolled shoulder.
    for mesh in bpy.data.meshes:
        if mesh.name.startswith('PROBE_CSM.Clevis | cheek') and len(mesh.materials) == 3:
            for face in mesh.polygons:
                if face.material_index == 0 and .0297 < abs(face.center.y) < .0301:
                    face.material_index = 1

    # Only the flexible outer return is carbon black at the join.
    seal = bpy.data.objects.get('DROGUE_LM.Ring lip • outboard return')
    if seal:
        for slot in seal.material_slots:
            rubber = slot.material.copy()
            rubber.name = 'S5_Wiper ' + slot.material.name.split()[-1]
            slot.link = 'OBJECT'
            slot.material = rubber
            p = rubber.node_tree.nodes['Principled BSDF']
            p.inputs['Specular IOR Level'].default_value = .085
            color = p.inputs['Base Color']
            if color.is_linked:
                n = color.links[0].from_node
                if n.type == 'VECT_MATH' and n.operation == 'SCALE':
                    n.inputs[0].default_value = (.004,.005,.006)
            else:
                color.default_value = (.004,.005,.006,1)

    # Embossing across the fine longitudinal ripples of the bonded strips.
    tape = bpy.data.materials.get('MIRROR_CM.SiO over aluminised film')
    if tape:
        tree = tape.node_tree
        detail = next(n for n in tree.nodes if n.type == 'BUMP')
        xyz = next(n for n in tree.nodes if n.type == 'TEX_COORD')
        ripple = tree.nodes.new('ShaderNodeTexNoise')
        ripple.location = (-940,-1130)
        ripple.inputs['Scale'].default_value = 48.
        ripple.inputs['Detail'].default_value = 2.
        tree.links.new(xyz.outputs['Object'],ripple.inputs['Vector'])
        press = tree.nodes.new('ShaderNodeBump')
        press.location = (-545,-960)
        press.inputs['Distance'].default_value = .00053
        press.inputs['Strength'].default_value = .75
        tree.links.new(ripple.outputs['Fac'],press.inputs['Height'])
        tree.links.new(press.outputs['Normal'],detail.inputs['Normal'])


def apply():
    scene = bpy.context.scene
    _handles()
    _camera(scene)
    _return(scene)
    _finishes()
    samples = scene.cycles.samples
    filmlook.quality(scene,'close',threshold=.035)
    scene.cycles.glossy_bounces = 4
    scene.cycles.samples = samples
    filmlook.motion_blur(scene,.5)
    scene.frame_set(scene.frame_current)
