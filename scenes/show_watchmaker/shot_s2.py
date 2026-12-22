"""Interrupted repair | steady track across the tray to Perrin's watch."""
import math

import bpy
from mathutils import Vector

import base
import filmlook


LENS = 40.
STOP = 22.
START = (.388, -.858, 1.545)
END = (.139, -.833, 1.451)
AIM_IN = (-.047, -.068, 1.011)
AIM_OUT = (-.011, -.087, 1.024)


def _slide(sc):
    cam = sc.camera
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    d.lens = LENS
    d.dof.focus_object = None
    filmlook.dof(cam, 'medium', fstop=8.)
    # A close tabletop spans much more depth than the kit's medium preset
    # covers. Stop down to keep the tiny dial divisions and ticket legible.
    d.dof.aperture_fstop = STOP
    d.dof.aperture_blades = 9
    watch = Vector(base.SUBJECTS['S2'])

    # Carry the track through both cuts, with handles for shutter sampling.
    for frame in range(-1, 124, 2):
        t = (frame - 1) / 119
        pos = Vector(START).lerp(Vector(END), t)
        target = Vector(AIM_IN).lerp(Vector(AIM_OUT), t)
        # Floating head, under three pixels of drift on each axis.
        target.x += .00043*math.sin(.081*frame + .514) + .00012*math.sin(.171*frame)
        target.z += .00036*math.sin(.099*frame + 1.12) + .00010*math.sin(.157*frame)
        direction = (target - pos).normalized()
        cam.location = pos
        cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_euler', frame=frame)
        # Measure along the optical axis. Favour the far half of the plate.
        d.dof.focus_distance = (watch - pos).dot(direction) + .014
        d.keyframe_insert('dof.focus_distance', frame=frame)
    for block in (cam, d):
        for fc in block.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'


def _gain(name, factor):
    ob = bpy.data.objects.get(name)
    if ob and ob.type == 'LIGHT':
        ob.data.exposure += math.log2(factor)


def _aim(ob, target, roll):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()
    ob.rotation_euler.rotate_axis('Z', math.radians(roll))


def _card(col, name, pos, target, width, height, energy, color, spread, roll=0, swing=False):
    data = bpy.data.lights.new('S2_' + name, 'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = width, height
    data.energy, data.color = energy, color
    data.spread = math.radians(spread)
    data.cycles.max_bounces = 1
    ob = bpy.data.objects.new(data.name, data)
    col.objects.link(ob)
    ob.visible_volume_scatter = False
    ob.location = pos
    _aim(ob, target, roll)
    source = bpy.data.objects.get('LAMP_LAMP_Key')
    if swing and source and source.parent:
        # Rim datum is the shade's rest position. Keep its phase and damping.
        ob.parent = source.parent
        ob.location = Vector(pos) - Vector(base.SHADE)
    return ob


def _dust(sc, col):
    # Only the translucent fibres need this extra backscatter. Light linking
    # avoids washing out the vellum and the glass behind them.
    names = ('LIFE_Dust ', 'LIFE_Fibre ', 'LIFE_Catkin ', 'LIFE_Polishing lint ')
    bits = [o for o in sc.objects if o.name.startswith(names)]
    if not bits:
        return
    cloud = bpy.data.collections.new('S2_Backlit lint')
    for o in bits:
        cloud.objects.link(o)
        o.scale *= 1.59 if o.name.startswith('LIFE_Dust ') and o.scale.x < .0004 else 1.08
    ob = _card(col, 'Light through lint', (-.228, .108, 1.46), (-.064, -.208, 1.13),
               .153, .049, 14.5, (1., .765, .42), 64., -18, True)
    ob.light_linking.receiver_collection = cloud
    ob.visible_glossy = False


def _passage(col):
    """A warm reflection passes the window mullion in time with LOOK_Wet sill."""
    cool, warm = Vector((.57, .736, 1.)), Vector((1., .721, .458))
    target = (.072, -.211, .94)
    ob = _card(col, 'Window on nickel', (.59, -.027, 1.315), target,
               .069, .35, .465, cool, 75, 10)
    for f, weight, y in (
            (24, .00, -.027), (36, .15, -.024), (47, .78, -.021),
            (51, .74, -.019), (59, .08, -.022), (67, .84, -.029),
            (74, 1., -.041), (82, .46, -.053), (96, .00, -.060)):
        ob.location.y = y
        _aim(ob, target, 10)
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_euler', frame=f)
        w = weight * .36
        power = .465 + w
        ob.data.color = (.465*cool + w*warm) / power
        ob.data.energy = power
        ob.data.keyframe_insert('color', frame=f)
        ob.data.keyframe_insert('energy', frame=f)


def _light(sc):
    col = bpy.data.collections.new('S2')
    sc.collection.children.link(col)
    sc.view_settings.exposure += .11
    # Exchange broad spill for a swinging pool. Leave a darker band across
    # the satin silver so the fine cuts in the inscription return light.
    _gain('LOOK_Amber rim', .145)
    _gain('LOOK_Catch', .59)
    _gain('LOOK_Filament', 2.65)
    _gain('LOOK_Rim', 1.25)
    _gain('LOOK_Lip', .74)
    _gain('LOOK_Maple bounce', .86)
    _gain('LOOK_Stairwell', 1.19)
    _gain('LOOK_Wet sill', 1.55)
    _gain('LAMP_LAMP_Key', .89)
    _gain('LAMP_LAMP_Spill', .83)
    _gain('LOOK_Raking', 1.39)

    _dust(sc, col)
    _card(col, 'Casement on tea', (.235, .198, 1.059), base.TEA_LEVEL,
          .043, .004, .00021, (.59, .78, 1.), 64., -7).visible_diffuse = False
    _passage(col)
    _card(col, 'Reflected opal', (-.488, -.266, 1.165), (-.244, .077, 1.03),
          .024, .173, .203, (1., .794, .576), 61, 18, True)
    _card(col, 'Shade lip', (-.238, -.058, 1.087), (-.14, -.203, .954),
          .245, .011, .020, (.696, .97, .829), 87, 10, True).visible_diffuse = False
    _card(col, 'High window', (-.152, .168, 1.030), (-.238, .098, 1.036),
          .017, .153, .059, (.742, .882, 1.), 118., -6).visible_diffuse = False


def apply():
    sc = bpy.context.scene
    # Preserve the farm's sample cap and the shared stock and lens treatment.
    samples = sc.cycles.samples
    filmlook.quality(sc, 'medium')
    sc.cycles.samples = samples
    sc.cycles.filter_width = sc.render.filter_size = 1.08
    filmlook.motion_blur(sc, shutter=.15)
    _slide(sc)
    _light(sc)
    sc.frame_set(sc.frame_current)
