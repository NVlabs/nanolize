"""Zero clearance. Six beats from the inboard side of the starboard truck.

I 85–168. Camera and focus keys have the shot clock. The landing rig and
the smoke keep their existing timing. All distances are in metres.
"""
import math

import bpy

import base
import filmlook


def ramp(f, start, finish):
    return base.smooth((f - start) / (finish - start))


def pose(f):
    F = f + base.OFFSET['S2']
    # In this reference frame the runway comes up to the tyres. Follow
    # its final 124 mm through the rocking of the truck. Ease the abrupt
    # changes in vertical velocity over one frame either side of each hit.
    settle = ramp(f, -7, 28)
    axle = sum(base.surface(max(base.REAR, F + k)) - base.surface(base.REAR)
               for k in (-1, 0, 0, 0, 1)) / 5.
    push = ramp(f, 35, 79)
    lift = ramp(f, 34, 76)
    tilt = ramp(f, 40, 71)
    u = (f - 1) / 83
    eye = base.rw(2.16 - .28*u - 1.767*push,
                  1.02 + .17*u + 1.39*push,
                  .941 - .716*settle + axle + .679*lift)

    # Keep space beneath the two footprints until the stroke has finished.
    # Then lead the dolly up to the joint, allowing a full beat on the oil.
    release = 1 - ramp(f, 43, 62)
    aim = base.rw(.235 - .172*push - .048*ramp(f, 28, 42)*release,
                  3.82 - .09*push,
                  .567 + .012*settle + .98*axle + .664*tilt
                  - .040*ramp(f, 33, 42)*release)
    # The head takes a small, damped impulse at each axle.
    for hit, strength in ((29., .008), (33., .006)):
        t = max(0., f - hit)
        aim.z += strength * math.sin(t*1.26) * math.exp(-t/5.1)
    aim.z += .002 * math.sin(.151*f)
    aim.x += .0028 * math.sin(.104*f + .76)
    aim.y += .0021 * math.cos(.137*f)

    # Pull from the face of the stationary wheel to just in front of
    # the scraper. Use axial distance so the off-centre hose stays sharp.
    face = base.rw(.815, 3.384, .507)
    lip = base.WIPER - base.LOAD + base.extension(F)
    wiper = base.piston(F, 'S', .007, -.181, lip)
    focus = face.lerp(wiper, ramp(f, 30, 55))
    return eye, aim, (focus - eye).dot((aim - eye).normalized())


def camera(scene):
    cam = scene.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    data.lens = 29.
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    filmlook.dof(cam, 'close', 5.6)

    # One frame past either cut for the centred shutter.
    for f in range(0, 86):
        eye, aim, focus = pose(f)
        cam.location = eye
        cam.rotation_euler = (aim - eye).to_track_quat('-Z', 'Y').to_euler()
        data.dof.focus_distance = focus
        cam.keyframe_insert(data_path='location', frame=f)
        cam.keyframe_insert(data_path='rotation_euler', frame=f)
        data.dof.keyframe_insert(data_path='focus_distance', frame=f)
    for ob in (cam, data):
        for fc in ob.animation_data.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = 'LINEAR'


def patch(scene, name, pos, aim, sides, colour, power, diffuse, objects):
    """A patch of reflected sky or sunlit paving in level runway axes."""
    name = 'S2_' + name
    lamp = bpy.data.lights.new(name, 'AREA')
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = sides
    lamp.color = colour
    lamp.energy = power
    lamp.diffuse_factor = diffuse
    lamp.volume_factor = 0.
    lamp.cycles.max_bounces = 1
    ob = bpy.data.objects.new(name, lamp)
    scene.collection.objects.link(ob)
    ob.location = base.rw(*pos)
    ob.rotation_euler = (base.rw(*aim) - ob.location).to_track_quat('-Z', 'Y').to_euler()
    receivers = bpy.data.collections.new(name + ' receivers')
    for item in objects:
        if item.type in {'MESH', 'CURVE'}:
            receivers.objects.link(item)
    ob.light_linking.receiver_collection = receivers


def light(scene):
    scene.view_settings.exposure -= .07
    for name, gain in [('LOOK_Sunlit edge', 1.22), ('LOOK_Across smoke', 1.03),
                       ('LOOK_Paving', .80), ('LOOK_Sky slot', .80), ('LOOK_Underwing', .84)]:
        lamp = bpy.data.objects.get(name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.energy *= gain

    # The fixed unions cross a dark pivot in the last few frames.
    # Let the same strips of light pick out their bevels against the pin.
    gear = base.part('Gear.S').children_recursive
    fittings = [o for o in gear
                if o.name.startswith(('LINES_S_Fixed_swages', 'LINES_S_Supply'))]

    # Two bright bands from the strip. One runs around the spinning
    # casting. The higher one grazes the outside of the rubber.
    rear = list(base.part('Wheel.S.A.I').children_recursive) + fittings
    patch(scene, 'Pale shoulder', (3.05, 2.2, .30), (.82, 3.49, .51),
          (2.3, .34), (1., .89, .77), 22., .19, rear)
    patch(scene, 'Spill', (3.45, 4.85, 2.15), (.81, 3.52, .71),
          (3.0, .64), (1., .91, .79), 35., .50, rear)

    # A narrow view of the bright pavement between axles brings the
    # grooves and the brake feed just clear of the core of the shadow.
    gap = [o for o in gear
           if o.name.startswith(('BOGIE_Beam.', 'BOGIE_Feed.', 'BOGIE_Pickup.'))]
    for side in ('I', 'O'):
        gap.extend(base.part('Wheel.S.F.' + side).children_recursive)
    patch(scene, 'Between axles', (.145, 3.00, .18), (-.20, 3.74, .48),
          (.88, .39), (1., .93, .84), .84, .54, gap)

    # Separate the copper-coloured trace of oil from the cooler rod.
    mirror = bpy.data.collections.get(base.CATCH)
    gland = (o for o in gear
             if o.name.startswith(('OLEO_', 'LINES_')) and
             (not mirror or o.name not in mirror.objects))
    patch(scene, 'Skirt', (-.18, 2.12, .928), (0, 3.72, 1.43),
          (1.80, .26), (1., .88, .70), 13.25, .45, gland)
    if mirror:
        patch(scene, 'High cloud', (-1.04, 1.20, 2.53), (.08, 3.72, 1.44),
              (.385, .93), (.74, .89, 1.), 6.45, 0., list(mirror.objects) + fittings)

    # Low return from the bright side of the strip. It reaches into
    # the wing shadow until the descending tyre cuts it off at f29.
    asphalt = bpy.data.collections.get('LOOK_Asphalt')
    if asphalt:
        patch(scene, 'Far white', (-1.51, 5.53, .73), (.49, 3.94, 0.),
              (2.7, .6), (1., .93, .85), 41., 1., asphalt.objects)


def apply():
    scene = bpy.context.scene
    camera(scene)
    light(scene)
    filmlook.motion_blur(scene, shutter=.124)
    filmlook.quality(scene, 'close')
    scene.frame_set(1)
    bpy.context.view_layer.update()
