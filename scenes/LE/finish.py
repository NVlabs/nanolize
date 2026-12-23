"""Registration of the eight BURST jets on BOOST during the last lit shutter."""
import bpy
import base as b


def _z_curve(obj):
    action = obj and obj.animation_data and obj.animation_data.action
    if action and hasattr(action, 'fcurves'):
        return action.fcurves.find('location', index=2)


def finish():
    if b.SID != 'S2' or any(bpy.data.collections.get('PROXY_' + name)
                            for name in ('BOOST', 'BURST')):
        return
    objects = bpy.data.objects
    stage = objects.get('BASE_Stage')
    booster = _z_curve(objects.get('BASE.SIC'))
    if stage is None or booster is None:
        return

    # shared.set_staging sends the last parcel ahead at 195 m/s from
    # +0.556 s. Its whole-frame keys round that corner early, pulling the
    # emitting roots ~0.51 m off the moving sockets at the end of f49.
    start = b.frame_at(b.FIRST_SPLIT)
    release = b.frame_at(b.FIRST_SPLIT + .556)
    left = int(release)
    speed = 195. / (b.FPS * b.SLOW)
    slope = (booster.evaluate(release + .01) - booster.evaluate(release - .01)) / .02
    prev_handle = (release - left) / 3.
    next_handle = (left + 1 - release) / 3.
    travel = speed * (left + 1 - release)
    for i in range(8):
        jet = objects.get('BURST_Retro' + str(i))
        curve = _z_curve(jet)
        if curve is None or jet.parent != stage or curve.modifiers or curve.sampled_points:
            continue
        offset = curve.evaluate(start) - booster.evaluate(start)
        contact = booster.evaluate(release) + offset
        # Leave changed rigs and previously corrected curves alone.
        if (abs(curve.evaluate(left) - booster.evaluate(left) - offset) > .0001 or
            abs(curve.evaluate(left+1) - booster.evaluate(left+1) - offset - travel) > .0001 or
            abs(curve.evaluate(release) - contact) < .001):
            continue
        key = curve.keyframe_points.insert(release, contact)
        key.handle_left_type = key.handle_right_type = 'FREE'
        key.handle_left = (release - prev_handle, contact - prev_handle*slope)
        key.handle_right = (release + next_handle, contact + next_handle*(slope + speed))
        curve.update()
