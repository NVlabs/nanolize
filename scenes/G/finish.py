"""Fits between the G exterior, cabin, crew and guidance assemblies."""
import bpy
import base


def _spring_caps(get):
    # The finished glove sampled the five-knot spring as a Blender Bezier
    # curve. The finished caps were linearised for the *proxy* fingertip.
    # Retain the original frames, depths and flat bottom of each stroke.
    if get('GLOVE_IVA.Index moulding') is None:
        return
    for label, _ in base.PRESSES:
        cap = get('DSKY_LM.Key.' + label)
        anim = cap.animation_data if cap else None
        if not anim or not anim.action:
            continue
        for curve in anim.action.fcurves:
            if curve.data_path != 'location' or curve.array_index != 1:
                continue
            keys = curve.keyframe_points
            if len(keys) == 5 and all(k.interpolation == 'LINEAR' for k in keys):
                for k in keys:
                    k.interpolation = 'BEZIER'
                    k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
                curve.update()


def _floor_fit(get):
    # Reels reach x = +/-0.911. The old deck stopped at 0.821 and the
    # pressure return cut through the hoses and both loaded outer tethers.
    # Open only the two low chords. Keep the forward sill, deck Z, boots,
    # reel anchors and animated cables on their shared datums.
    if not (get('CREW_LMP.Reel') and get('CREW_CDR.Reel.001')):
        return
    deck = get('LINER_LM.Floor')
    shells = [get('LINER_Fit.Curved lower shell' + s) for s in ('', '.001')]
    mats = [get('LINER_Fit.Boot pile' + s) for s in ('', '.001')]
    parts = [deck, *shells, *mats]
    if not all(o and o.type == 'MESH' and o.data.users == 1 and
               not o.data.shape_keys for o in parts):
        return
    # Skip an already refitted deck, including replacements in later passes.
    if any(len(o.data.vertices) != size for o, size in
           zip(parts, (16, 30, 30, 8, 8))):
        return
    if abs(max(v.co.x for v in deck.data.vertices) - .821) > .0001:
        return
    for o in shells:
        for v in o.data.vertices:
            x, _, z = v.co
            if abs(z - 3.545) < .0001 and abs(x) > .805:
                v.co.x = .936 if x > 0 else -.936
            elif abs(z - 3.752) < .0001 and abs(x) > .882:
                v.co.x = .957 if x > 0 else -.957
    for v in deck.data.vertices:
        if abs(v.co.x) > .82:
            v.co.x = .951 if v.co.x > 0 else -.951
    for mat in mats:
        side = 1 if mat.location.x > 0 else -1
        for v in mat.data.vertices:
            if side * v.co.x > .35:
                v.co.x = side * .916 - mat.location.x
    for o in parts:
        o.data.update()


def _supports(get):
    # One detent down clears Aldrin's cuff and the rigid wrist bearing.
    pad = get('LINER_Fit.Elbow height.001')
    if pad and get('CREW_LMP.Right.Cuff') and abs(pad.location.z + .024) < .0001:
        pad.location.z -= .031

    # Seat the 46 mm projecting cheeks behind the 74.2 mm support webs.
    # Previously they crossed both the return loom and the starboard pivot.
    for suffix in ('', '.001'):
        gusset = get('LINER_Fit.Offset gusset' + suffix)
        cheek = get('LINER_Fit.Case cheek' + suffix)
        if (gusset and get('MOUNT_LM.Instrument support' + suffix)
                and cheek and cheek.parent == gusset
                and abs(gusset.location.y + 1.892) < .0001):
            gusset.location = base.face(-gusset.location.x, .1201, .043)
            gusset.rotation_euler.x = -base.DSKY_ROT[0]
            if suffix and get('MOUNT_LM.Saddle.001'):
                cheek.location.x += .0045

        # Recess the backing behind the rotating 54 mm attitude balls.
        # Retain the back face at 117.5 mm and leave 3 mm running clearance.
        frame = get('LINER_Fit.End frame' + suffix)
        if (frame and get('DIALS_LM.Hemispheres' + suffix)
                and abs(frame.location.y - .086) < .0001
                and abs(frame.scale.y - 1.) < .0001):
            frame.location.y = .09725
            frame.scale.y = .0405 / .063


def _shelf_clearance(get):
    # Only the free outboard corner of the foldout cuts the CDR's thigh.
    # Increase that corner radius by 7 mm and keep the existing rolled lip.
    # Sliding the whole shelf would put the binder rings into the controller.
    shelf = get('MOUNT_LM.Writing shelf')
    if not (get('CREW_CDR.Leg') and shelf and shelf.type == 'MESH'
            and shelf.data.users == 1 and not shelf.data.shape_keys):
        return
    corner = []
    for v in shelf.data.vertices:
        if v.co.x > .077 and v.co.z > .059:
            dx, dz = v.co.x - .0788, v.co.z - .0603
            radius = (dx * dx + dz * dz) ** .5
            if not .0027 < radius < .0039:
                return
            corner.append((v, dx / radius, dz / radius))
    if corner:
        for v, c, s in corner:
            v.co.x += .007 * (c - 1)
            v.co.z += .007 * (s - 1)
        shelf.data.update()


def finish():
    get = bpy.data.objects.get
    # Complete LINER's cutaway at the outer pressure core. The instrument
    # chassis penetrate ASCENT's opaque wall in S1. WINDOW stays on both
    # sides of the cut. setup_shot writes actual collection visibility.
    if get('ASCENT_LM.Pressure core'):
        for region in ('DIALS', 'MOUNT', 'DSKY'):
            if bpy.data.collections.get(region):
                base.SHOW[region] = ('S2', 'S3', 'S4', 'S5')
    _spring_caps(get)
    _floor_fit(get)
    _supports(get)
    _shelf_clearance(get)
