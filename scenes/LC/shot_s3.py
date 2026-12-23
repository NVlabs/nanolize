"""A single letter. Fixed tower port by arm 2, looking south."""
import bpy
from mathutils import Vector
import base
import shared
import filmlook
import craft

MOUNT = (-1.493, 14.122, 41.514)
AIM = (-2.33, 5.28, 40.21)
LENS = 24.
FOCUS = 8.75
IRIS = 7.1
EV = .93


def _port(cam):
    # The shell slides up the left and the fin comes up the right.
    # The safety-wired bolt on the shield is level with the B at f36.
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    cam.delta_rotation_euler = (0., 0., 0.)
    cam.delta_location = (0., 0., 0.)
    cam.location = MOUNT
    cam.rotation_euler = (Vector(AIM) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    d = cam.data
    d.sensor_width = 36.
    d.sensor_fit = 'HORIZONTAL'
    d.shift_x = d.shift_y = 0.
    d.lens = LENS
    d.dof.focus_object = None
    d.dof.focus_distance = FOCUS
    d.dof.aperture_blades = 8
    print('S3 port', filmlook.dof(cam,'close',fstop=IRIS))
    f = -7
    jiggle = shared.pad_shiver(cam,base.N+16,base.time_at(f),first_frame=f,
                               slow=base.SLOW,site='tower',seed=508)
    print('S3 shiver', jiggle['say'])


def _ice_handles():
    # The free plates are sampled only over the cut. Keep airborne plates
    # moving through the extra eight frames. Do not touch releases, impacts
    # or any part of the trajectory seen through the production shutter.
    for ob in bpy.context.scene.objects:
        if not ob.name.startswith('LIFE_') or 'release_T' not in ob:
            continue
        curves = craft.curves(ob)
        size = [fc for fc in curves if fc.data_path == 'scale']
        track = [fc for fc in curves if fc.data_path in ('location', 'rotation_quaternion')]
        if len(size) != 3 or len(track) != 7 or any(fc.modifiers for fc in size + track):
            continue
        z = next((fc for fc in track if fc.data_path == 'location' and fc.array_index == 2),None)
        for side, cut, step in ((0, 1, -1), (-1, base.N, 1)):
            if z is None or not 27. < z.evaluate(cut) < 55.:
                continue
            if side == 0 and ob['release_T'] > base.time_at(-8):
                continue
            # Only move an existing end fade that guards this shot boundary.
            if any(len(fc.keyframe_points) < 2 for fc in size + track):
                continue
            end = [fc.keyframe_points[side] for fc in size]
            on = [fc.keyframe_points[side-step] for fc in size]
            if not all(abs(k.co.x-(cut+step*.98)) < .01 and k.co.y == 0 for k in end):
                continue
            if not all(abs(k.co.x-(cut+step*.51)) < .01 and k.co.y > 0 for k in on):
                continue
            if any(abs(fc.evaluate(cut)-k.co.y) > 1.e-6 for fc,k in zip(size,on)):
                continue  # an actual break-up is already in progress
            if any((fc.keyframe_points[side].co.x-cut)*step < .25 for fc in track):
                continue
            for fc,a,b in zip(size,end,on):
                a.co.x += 8*step
                b.co.x += 8*step
                fc.update()
            for fc in track:
                p,q = (fc.keyframe_points[i].co.copy() for i in (side,side-step))
                f = cut+9*step
                if (f-p.x)*step > 0 and abs(p.x-q.x) > .001:
                    v = p.y + (f-p.x)*(p.y-q.y)/(p.x-q.x)
                    fc.keyframe_points.insert(f,v).interpolation = 'LINEAR'
                    fc.update()


def _gas_handles():
    # The bakes have exactly N grids. Outside the shutter interval carry
    # the first/last fields with their sources. Use the same shear rate
    # inside the column and continue the south bank's ambient drift.
    for mat in bpy.data.materials:
        if mat.use_nodes and mat.name.startswith('FIRE_EMIT_'):
            for fc in craft.curves(mat.node_tree):
                if '["Shear time' in fc.data_path and not fc.modifiers:
                    fc.extrapolation = 'LINEAR'
    for prefix in ('FIRE_S3_Column.VDB_', 'SOUTH_S3_Ramp.VDB_'):
        for end, step in ((1, -1), (base.N, 1)):
            ob = bpy.data.objects.get(prefix+f'{end:04d}')
            adj = bpy.data.objects.get(prefix+f'{end-step:04d}')
            if ob is None or adj is None or ob.type != 'VOLUME':
                continue
            if any('location' in fc.data_path for fc in craft.curves(ob)):
                continue
            if end == 1:
                for prop in ('hide_render','hide_viewport'):
                    setattr(ob,prop,False)
                    ob.keyframe_insert(data_path=prop,frame=0)
            drift = ob.location - adj.location
            dz = shared.rise(base.time_at(end))
            start = ob.delta_location.copy()
            for n in (.25,*range(1,10)):
                f = end + step*n
                offset = drift*n
                if prefix.startswith('FIRE'):
                    offset.z = shared.rise(base.time_at(f)) - dz
                ob.delta_location = start if n < 1 else start + offset
                ob.keyframe_insert(data_path='delta_location',frame=f)
            for fc in craft.curves(ob):
                if fc.data_path == 'delta_location':
                    for pt in fc.keyframe_points:
                        pt.interpolation = 'LINEAR'


def _handles():
    # Base samples the trajectory through two shutter frames already.
    # Keep the same trajectory and moving return light on a longer tail.
    for f in range(base.N+3,base.N+10):
        shared.set_stack(base.STACK,base.time_at(f),f)
    rig = bpy.data.objects.get('FIRE_Wash.Bounce')
    if rig and all(rig.get(k) for k in ('Ridge','Lips','North','South','Impact','Column')):
        for f in (*range(-8,0), *range(base.N+2,base.N+10)):
            shared.set_flame_light(rig,base.time_at(f),f)
    _ice_handles()
    _gas_handles()
    # The cable's spring solve already spans the shutter. Reflect just
    # the few extra samples at either end if the cut runs longer.
    cable = bpy.data.shape_keys.get('STEEL_Captive braid')
    if cable:
        for fc in craft.curves(cable):
            if not fc.modifiers and fc.range()[0] < 0 and fc.range()[1] > base.N:
                c = fc.modifiers.new('CYCLES')
                c.mode_before = c.mode_after = 'MIRROR'
                c.cycles_before = c.cycles_after = 1


def _light(sc):
    # A fixed exposure through protective glass. Hold the light between
    # the jackets down a little. Let spill come from the rising plume.
    sc.view_settings.exposure = EV
    lips = bpy.data.objects.get('FIRE_LAMP_Lips')
    if lips and lips.type == 'LIGHT':
        lips.data.exposure -= .4
    if sc.use_nodes and sc.node_tree:
        veil = sc.node_tree.nodes.get('LOOK.Veil')
        if veil is not None:
            veil.inputs['Strength'].default_value *= 1.12
            veil.inputs['Size'].default_value = .399
        halo = sc.node_tree.nodes.get('LOOK.FILM_lens_halation')
        if halo is not None:
            halo.inputs['Strength'].default_value = .047


def apply():
    sc = bpy.context.scene
    f, sub = sc.frame_current, sc.frame_subframe
    _port(sc.camera)
    _handles()
    _light(sc)
    cap = sc.cycles.samples
    filmlook.quality(sc,'close')
    sc.cycles.samples = cap
    filmlook.motion_blur(sc,shutter=base.SHUTTER['S3'])
    sc.frame_set(f,subframe=sub)
