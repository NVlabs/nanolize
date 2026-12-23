"""D, S3. The turn back. All transforms are in the travelling S-IVB frame."""
from math import sin, cos
import bpy
from mathutils import Quaternion, Vector
import base
import filmlook
import shared

EYE = (Vector((2.46, -10.76, 48.23)), Vector((.025, -9.41, 48.77)))
AIM = (Vector((-1.53, 2.59, 28.21)), Vector((-1.18, 3.25, 28.31)))
LENS = 32.
CLIMB = -11.25
EARLIER_PITCH = 18.35
PITCH_AZIMUTH = .19
ROLL_LEAD = 32.6
TAKE = range(-8, 80)


def _eye(f):
    return EYE[0].lerp(EYE[1], (f-1)/69.)


def _take(camera):
    """A constant-velocity slide towards the plane of the pitch.
    Keep turning across both edits. The point of aim floats much less than
    the eye. Keep the collar high left. The probe swings down into line
    with the port as the Earth's limb clears the aft radiator.
    """
    d = camera.data
    camera.animation_data_clear()
    d.animation_data_clear()
    camera.constraints.clear()
    d.type = 'PERSP'
    d.lens = LENS
    d.sensor_width = 36.
    d.sensor_fit = 'HORIZONTAL'
    d.clip_start, d.clip_end = .02, 1.e9
    d.shift_x, d.shift_y = -.025, -.012
    d.dof.focus_object = None
    d.dof.focus_distance = 14.8
    d.dof.aperture_blades = 8
    filmlook.dof(camera, 'wide', fstop=4.5)
    for f in TAKE:
        eye = _eye(f)
        aim = AIM[0].lerp(AIM[1], (f-1)/69.)
        base.keypose(camera, f, eye, base.view(eye, aim, CLIMB))
    base.linear(camera)


def _coast():
    """Choose the portion of the long turn elided by the two cuts.

    Preserve the centre of mass and the existing check on the rates.
    The observed roll includes parallax as the camera crosses towards
    the plane of the pitch. Both jets clear the silhouette at the check.
    """
    craft = base.part('CSM.Root')
    pivot = Vector((0., 0., 3.30))
    pitch = base.rz(PITCH_AZIMUTH) @ base.rx(-EARLIER_PITCH)
    roll = base.rz(-ROLL_LEAD)
    # Transform the actual baked poses, leaving secondary offsets in place.
    # Read control points directly so modifiers are applied only once.
    action = craft.animation_data.action
    paths = {(fc.data_path, fc.array_index): {k.co.x: k.co.y for k in fc.keyframe_points}
             for fc in action.fcurves}
    for f in range(TAKE.start, 218):
        if f < 0:
            p, q = base.csm_pose('S3', f)
        else:
            p = Vector(tuple(paths['location', i][f] for i in range(3)))
            q = Quaternion(tuple(paths['rotation_quaternion', i][f] for i in range(4)))
        attitude = pitch @ q @ roll
        base.keypose(craft, f, p + q @ pivot - attitude @ pivot, attitude)
    base.linear(craft)
    # The original orbit & loose ribbon keys start at frame zero.
    for item in (base.part('Earth'), *base.collection('LIFE').objects):
        if item.hide_render or not item.animation_data or not item.animation_data.action:
            continue
        for curve in item.animation_data.action.fcurves:
            if curve.data_path in {'rotation_quaternion', 'location'}:
                curve.extrapolation = 'LINEAR'


def _valves():
    # Very short transparent jets, graded with the other RCS shots.
    for jet in ('A1', 'C3'):
        mat = bpy.data.materials.get('LIFE_EMIT_S3.RCS.' + jet)
        if mat and mat.use_nodes:
            gain = mat.node_tree.nodes.get('LOOK_Emitted colour')
            if gain:
                gain.inputs[1].default_value = tuple(1.75*v for v in gain.inputs[1].default_value)


def _roof():
    """Use the sunlit coating to separate the roof from the deep well.
    The port, its shadow, the optical target and the Sun stay as built.
    """
    for mat in bpy.data.materials:
        name = mat.name
        if name.startswith(('EAGLE_Skin.5056', 'EAGLE_Skin.2024')):
            tint, metal = (1.29, 1.32, 1.25), .69
        elif name.startswith(('MOUNTS_SLA.Inner web', 'MOUNTS_SLA.Formed channel',
                              'MOUNTS_SLA.Primed fold')):
            tint, metal = (1.47, 1.42, 1.36), .87
        elif name.startswith(('FOIL_LM.Kapton 5mil', 'EAGLE_LM.Kapton 5mil',
                              'FOIL_Ply.Drawn Kapton', 'FOIL_Ply.Pressed face')):
            tint, metal = (1.13, 1.41, 1.09), .94
        else:
            continue
        tree = mat.node_tree
        bsdf = tree.nodes.get('Principled BSDF')
        if not bsdf:
            continue
        bsdf.inputs['Metallic'].default_value *= metal
        socket = bsdf.inputs['Base Color']
        if not socket.is_linked:
            socket.default_value = (*[v*a for v,a in zip(socket.default_value, tint)], 1.)
            continue
        source = socket.links[0].from_socket
        scale = tree.nodes.new('ShaderNodeVectorMath')
        scale.operation = 'MULTIPLY'
        scale.label = 'S3 | reflected light'
        scale.location = bsdf.location + Vector((-215., 350.))
        scale.inputs[1].default_value = tint
        tree.links.new(source, scale.inputs[0])
        tree.links.new(scale.outputs[0], socket)


def _radiators():
    """Carry the enamel lot changes out to the shoulders of each channel.
    Bake a slight straw cast at the seams into the existing crimp colours.
    """
    for ob in base.collection('SERVICE').objects:
        if not ob.name.startswith(('SERVICE_CSM.Heat tube', 'SERVICE_CSM.Forward cell')):
            continue
        attr = ob.data.attributes.get('SERVICE_Crimp')
        if not attr:
            continue
        columns = len(attr.data) // 8
        z = ob.data.vertices[0].co.z
        batch = .965 + .056*sin(21.8*z+1.7)
        for i,pt in enumerate(attr.data):
            row, j = divmod(i, columns)
            x = j / (columns-1)
            stain = (.20, .19, .054, .004, .0, .03, .12, .15)[row]
            stain *= .84 + .32*cos(16.*x + 63.*z) + .18*sin(5.*x+11.*z)
            r,g,b,a = pt.color
            pt.color = (r*batch*(1-.68*stain), g*batch*(1-stain),
                        b*batch*(1-1.48*stain), a)
    for mat in bpy.data.materials:
        if not mat.name.startswith('SERVICE_Flight.Radiator face '):
            continue
        factor = (1.04, .945, 1.06, .96, 1.025, .94)[int(mat.name[-1])]
        mapping = mat.node_tree.nodes.get('Map Range')
        if mapping:
            for i in (3, 4):
                mapping.inputs[i].default_value *= factor


def _extension():
    """Run the existing grain down the welded gores of the cold bell.
    Use angle around the bell so marks follow its taper to the exit.
    """
    for mat in bpy.data.materials:
        if not mat.name.startswith(('SERVICE_Flight.Titanium sheet ',
                                    'SERVICE_Flight.Coated niobium ')):
            continue
        nt = mat.node_tree
        grain = nt.nodes['Vector Math']
        coord = grain.inputs[0].links[0].from_socket
        def op(kind, source, v, offset):
            n = nt.nodes.new('ShaderNodeVectorMath')
            n.operation = kind
            n.location = grain.location + Vector(offset)
            nt.links.new(source, n.inputs[0])
            if v is not None:
                if isinstance(v, tuple):
                    n.inputs[1].default_value = v
                else:
                    nt.links.new(v, n.inputs[1])
            return n.outputs[0]
        xy = op('MULTIPLY', coord, (1,1,0), (-690,-340))
        arc = op('NORMALIZE', xy, None, (-470,-340))
        height = op('MULTIPLY', coord, (0,0,1), (-470,-550))
        nt.links.new(op('ADD', arc, height, (-235,-340)), grain.inputs[0])
        grain.inputs[1].default_value = (89., 89., 4.)
        # Roughness shifts by up to twelve percent either way in the draw.
        mapping = nt.nodes['Map Range']
        mapping.inputs[1].default_value = .305
        mapping.inputs[2].default_value = .695
        mapping.inputs[3].default_value = mat.roughness*.88
        mapping.inputs[4].default_value = mat.roughness*1.12
        lo,hi = nt.nodes['Color Ramp'].color_ramp.elements
        lo.position,hi.position = .44,1.
        lo.color = (*[v*.78 for v in mat.diffuse_color[:3]], 1.)
        hi.color = (*[v*1.155 for v in mat.diffuse_color[:3]], 1.)


def _peel():
    """A single torn corner of tape closer to the lens than the LIFE shreds.

    Just under 5 cm. A strip of coating on one edge, a kink in the other.
    The middle fold takes the Sun at frame 19 and turns out of it again.
    """
    k = shared._Kit('S3_Tape')
    foil = k.mat('Aluminium', shared.DURAL, .84, .34)
    adhesive = k.mat('Bond', '998972', .47, .53)
    # Paired ragged edges, mm. Leave the central facet planar.
    rows = [
        ((-23,-6,3.1), (-19,6,5.3)), ((-18,-7.5,3), (-16,7,1.1)),
        ((-11,-9,0), (-8,10,0)), ((5,-9,0), (9,10.5,0)),
        ((12,-7,-1), (13,9,-.4)), ((21,-7,2), (18,7,1.4)),
        ((22,2,5.5), (23,5,4.3)),
    ]
    verts = [Vector(point)*.001 for row in rows for point in row]
    faces = [(i,i+2,i+3,i+1) for i in range(0,len(verts)-2,2)]
    tab = k.mesh('Corner', verts, faces, foil, None)
    tab.data.materials.append(adhesive)
    for i in (0,4):
        tab.data.polygons[i].material_index = 1
    cue = 19
    p = Vector((-.284, -6.313, 33.584))
    v = Vector((-.031, -.0605, .4685))
    n = (Vector(base.SUN_DIR) + (_eye(cue)-p).normalized()).normalized()
    face = n.to_track_quat('Z','Y') @ base.rz(-26.)
    spin = Vector((.16,.93,.27)).normalized()
    for f in TAKE:
        t = (f-cue)/base.FPS
        base.keypose(tab, f, p+v*t, face @ Quaternion(spin,2.19*t))
    base.linear(tab)


def apply():
    s = bpy.context.scene
    s.view_settings.exposure -= .15
    _take(s.camera)
    _coast()
    _valves()
    _peel()
    _roof()
    _radiators()
    _extension()
    # Trim only the existing print and highlight return.
    if s.use_nodes:
        shoulder = s.node_tree.nodes.get('FILM_stock_Shoulder')
        if shoulder:
            shoulder.inputs[1].default_value = -.367
        glow = s.node_tree.nodes.get('FILM_lens_halation')
        if glow:
            glow.inputs['Strength'].default_value = .49
            glow.inputs['Threshold'].default_value = .93
            glow.inputs['Tint'].default_value = (1., .63, .39, 1.)
        grade = s.node_tree.nodes.get('FILM_grade_sat')
        if grade:
            grade.inputs['Saturation'].default_value = 1.015
    ceiling = s.cycles.samples
    filmlook.quality(s, 'wide', threshold=.04)
    s.cycles.samples = ceiling
    filmlook.motion_blur(s, .5)
    s.frame_set(s.frame_current)
