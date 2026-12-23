"""S3 · The fourth foot.  A slice of the inspection, 24 fps."""
import bpy
import numpy as np
from math import sin, cos, pi, exp
from mathutils import Vector, Quaternion
import base
import filmlook
import shared
import surface

EYE_IN = (-5.86, -12.98, 2.14)
EYE_OUT = (-4.54, -11.78, 3.99)
AIM_IN = (-8.38, -.65, -.85)
AIM_OUT = (-8.50, -.59, -.583)
ROLL_IN, ROLL_OUT = -31., -36.
LENS, STOP, FOCUS = 23., 4.5, 11.
FLASH_GAIN = 2.8


def camera_at(frame):
    t = (frame - 1.) / 87.
    # Let the limb overtake the aft foot, then follow its truss more
    # slowly. Both translation and pan continue past the two cuts.
    u = t + .375 * t * (1. - t)
    eye = Vector(EYE_IN).lerp(Vector(EYE_OUT), u)
    aim = Vector(AIM_IN).lerp(Vector(AIM_OUT), u)
    aim.z += .24 * u * (1. - u)
    roll = ROLL_IN + t * (ROLL_OUT - ROLL_IN)
    # Watch the gear as the limb gains on it. Anticipate the screen
    # left carry of the reverse angle by just over half a metre.
    pan = Quaternion(base.Y, .031-.062*t)
    return eye, base.orientation(eye, aim, base.Z, roll) @ pan


def tracking_light():
    # Expose the xenon tube for the sunlit plate, retaining the diffuser
    # and the two short discharges keyed by LIFE and base.
    strobe = bpy.data.materials.get(base.STROBE)
    if strobe and strobe.use_nodes:
        trim = strobe.node_tree.nodes.get('LOOK_Trim')
        if trim and trim.inputs.get('Scale'):
            gain = trim.inputs['Scale']
            if 'S3_original' not in trim:
                trim['S3_original'] = gain.default_value
            gain.default_value = trim['S3_original'] * FLASH_GAIN


def finish(mat):
    bs = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    return surface._Finish(mat, bs, mat.name.split('_')[0], 'Inspection')


def beacon_mount():
    """A thin glare shield under the pin circle. Form it to the actual
    spring of the two sheets, with clearance under the lens seat. The
    port, two little locators and the full flash aperture stay exposed.
    """
    import region_face as face
    lamp = base.obj('LIFE_Tracking light')
    k = base.kit('LIFE')
    stock = bpy.data.materials['FACE_F.2024 starboard blank'].copy()
    stock.name = 'LIFE_F.Beacon shield • anodised sheet'
    m = finish(stock)
    m.tint((.58, .60, .62))
    m.factor('Roughness', 1., .055)
    # A short swage into the shoulder, then a flat flange with the
    # corners sheared clear of the perimeter tabs on the brow.
    verts, faces = [], []
    steps = 96
    rings = [0., .061, .09, .127, .161, .19, .235, .29, .35, .43, .51,
             .59, .67, .75, .83, .90, .965, .992, 1.]
    for j,t in enumerate(rings):
        for i in range(steps):
            a = 2*pi*i/steps
            dx, dz = cos(a), sin(a)
            end = min(.352 / max(abs(dx)+dz*.084, .01),
                      .282 / max(abs(dz), .01), .564 / (abs(dx)+abs(dz)))
            r = .123 + (end-.123)*t
            x, z = dx*r, base.BEACON[2]+dz*r
            v = (z-face.BROW_LO)/(face.BROW_HI-face.BROW_LO)
            u = .5+x/(.98-.322*v)
            p = face.brow(x,z)
            depth = face.bow(p,u,v) + .00165
            depth += .010*exp(-((r-.130)/.018)**2)
            depth += .00027*sin(11*a+.3)*exp(-((r-.151)/.046)**2)
            if t == 1.:
                depth -= .0025
            verts.append(p+face.BROW_N*depth)
            if j:
                l = (j-1)*steps+i
                h = (j-1)*steps+(i+1)%steps
                faces.append((l,l+steps,h+steps,h))
    shield = k.mesh('Beacon mounting flange • folded return',
                    verts, faces, stock, lamp.parent, smooth=True)
    shield.data.set_sharp_from_angle(angle=.68)


def gear():
    # The farthest probe is on Eagle's +Y foot at this angle. The
    # shaded tape there catches very little of the lunar return.
    # Give the outer lap its paler metal backing, leaving the switch,
    # lock, thin edge of the tape and ferrules in their own finishes.
    stem = next(o for o in base.collection('FEET').objects
                if o.name.startswith('FEET_Probe stem') and
                o.parent.name.startswith('FEET_Aft'))
    slot = stem.material_slots['FEET_Probe film, light roll']
    mat = slot.material.copy()
    mat.name = 'FEET_Probe film • outer turn'
    slot.material = mat
    f = finish(mat)
    f.set('Base Color', shared._rgba('FFE2B2'))
    f.set('Metallic', .55)
    f.factor('Roughness', .91, .096)
    for mat in bpy.data.materials:
        if not mat.name.startswith(('FEET_', 'LEGS_', 'WRAP_')):
            continue
        if not mat.use_nodes or 'Probe' in mat.name:
            continue
        if not any(n.type=='TEX_IMAGE' and n.image and 'foil' in n.image.name.lower()
                   for n in mat.node_tree.nodes):
            continue
        red,green,blue = mat.diffuse_color[:3]
        if red > 2.1*blue and red > .25 and green > blue:
            f = finish(mat)
            f.factor('Roughness', 1., .08 if mat.name.startswith('FEET_') else .05)
            f.factor('Coat Roughness', 1., .047)


def underbody():
    # Reduce the broad return on the recessed sheets. Leave the
    # narrower exposed edge and bright laps alone.
    for name,level in (('Nickel blanket',.48), ('F.Crimped nickel',.52),
                       ('F.Gathered foil',.68), ('Kapton 5mil',.68),
                       ('F.Single lap',.62), ('F.Double lap',.72)):
        f = finish(bpy.data.materials['KEEL_'+name])
        f.tint((level,)*3)

    # Carry the polish a little farther round the lip on the *inside*
    # of the cold nozzle. Preserve the exit diameter and the outer wall.
    lip = base.obj('KEEL_DPS roll').data
    for v in lip.vertices:
        p = v.co
        radius = p.xy.length
        inset = .75-radius
        width = .4*inset*base.smooth((.019-p.z)/.010)
        p.xy = p.xy*(1.-width/radius)
    lip.update()
    attr = lip.attributes['KEEL_Roll']
    for item in attr.data:
        item.vector = tuple(min(1., .125+1.34*x) for x in item.vector)

    # Three high points on the nickel binding below the flag. Press
    # the existing pleats flatter on one side of each knife fold.
    # Their rake differs by a few degrees. As the spacecraft turns,
    # the image of the Sun passes from one to the next around f44.
    sheet = base.obj('KEEL_F.Binding 7').data
    if len(sheet.vertices) == 149*11:
        metal = bpy.data.materials['KEEL_F.Nickel binding'].copy()
        metal.name = 'KEEL_F.Nickel • pressed land'
        finish(metal).factor('Roughness', .30, .016)
        slot_id = len(sheet.materials)
        sheet.materials.append(metal)
        for i, count, slope, rake in ((21,2,.794,.085),(56,1,.807,.084),(98,2,.811,.078)):
            anchor = sheet.vertices[4*149+i].co.copy()
            for row in range(4,8):
                for col in range(i,i+count+1):
                    p = sheet.vertices[row*149+col].co
                    dx, dz = p.x-anchor.x, p.z-anchor.z
                    p.y = anchor.y+slope*dx+rake*dz+.22*dz*dz-.52*dx*dx
                    if row<7 and col<i+count:
                        poly = sheet.polygons[row*148+col]
                        poly.use_smooth = False
                        poly.material_index = slot_id
        sheet.update()


def craters():
    # Keep the original mapped heights relative to the mean sphere.
    # Strengthen the resolved bowls and the four smaller impact fields
    # under the very same high Sun as the vehicle.
    mesh = base.obj('MOON_Relief').data
    points = np.empty((len(mesh.vertices),3), dtype=np.float32)
    mesh.vertices.foreach_get('co',points.ravel())
    radius = np.linalg.norm(points.astype(np.float64),axis=1)
    points *= (1.+.35*(1.-base.MOON_R/radius))[:,None]
    mesh.vertices.foreach_set('co',points.ravel())
    mesh.update()
    mat = mesh.materials[0]
    # Give most of the contrast to the larger bowls, grading out to
    # nearly the supplied response at 670 m to keep the limb clean.
    for spacing, boost in ((16.10,1.48), (5.43,1.40), (1.84,1.16), (.67,1.06)):
        n = mat.node_tree.nodes['MOON_Simple impacts  %.2f km spacing'%spacing]
        weight = n.inputs['Strength'].links[0].from_node
        weight.inputs[0].default_value *= boost

    # Steep interior walls shade themselves. Compare incident light on
    # the local normal with that on level ground at this longitude.
    f = finish(mat)
    radial = f.node('VectorTransform',-10)
    radial.vector_type = 'VECTOR'
    radial.convert_from = 'OBJECT'
    radial.convert_to = 'WORLD'
    f.put(radial.inputs[0], f.coord(-11))
    reference = f.vec('NORMALIZE',-9,radial.outputs[0],(0,0,0))
    slope = f.vec('SUBTRACT',-8,f.read('Normal'),reference)
    incidence = f.node('VectorMath',-7)
    incidence.operation = 'DOT_PRODUCT'
    f.put(incidence.inputs[0],slope)
    f.put(incidence.inputs[1],base.SUN_DIR)
    f.tint(amount=f.vary(-6,incidence.outputs['Value'],-.4,.12,.315,1.28))


def print_light(sc):
    nodes = sc.node_tree.nodes if sc.use_nodes else {}
    if 'LOOK_Highlands' in nodes:
        nodes['LOOK_Highlands'].inputs[2].default_value = (.334,.305,.268,1.)
    if 'FILM_lens_halation' in nodes:
        halo = nodes['FILM_lens_halation'].inputs
        halo['Threshold'].default_value = 1.65
        halo['Strength'].default_value = .049


def flight_handles():
    # Extend the existing flight into the head. The tail runs past f96.
    for name in (base.LM, base.CSM, base.MOON, base.DISH):
        ob = bpy.data.objects.get(name)
        a = ob and ob.animation_data
        if not a or not a.action:
            continue
        for fc in a.action.fcurves:
            if fc.data_path in ('location', 'rotation_quaternion', 'rotation_euler'):
                fc.extrapolation = 'LINEAR'
            # Round the changes of slew speed without changing any radar
            # sighting. Only touch the linear schedule from base._time_parts.
            if name != base.DISH or fc.data_path != 'rotation_euler' or fc.array_index:
                continue
            keys = fc.keyframe_points
            if (not fc.modifiers and all(k.interpolation == 'LINEAR' for k in keys)
                    and [k.co.x for k in keys] == [0, 8, 19, 35, 53, 69, 80, 89, 217]):
                for k in keys:
                    k.interpolation = 'BEZIER'
                    k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
                fc.update()


def apply():
    sc = bpy.context.scene
    cam = sc.camera
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    d.lens = LENS
    d.shift_x, d.shift_y = .052, -.034
    d.dof.focus_object = None
    d.dof.focus_distance = FOCUS
    filmlook.dof(cam, 'medium', fstop=STOP)
    prev = None
    for f in range(-9, 100, 2):
        p, rot = camera_at(f)
        prev = base._key(cam, p, rot, f, prev)
    base._linear(cam)

    flight_handles()
    tracking_light()
    beacon_mount()
    gear()
    underbody()
    craters()
    print_light(sc)
    sc.view_settings.exposure = 1.85
    filmlook.motion_blur(sc, shutter=.5)
    samples = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.04)
    sc.cycles.adaptive_min_samples = 16
    sc.cycles.filter_width = 1.75
    sc.cycles.max_bounces = 5
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 3
    sc.cycles.samples = samples
    sc.frame_set(sc.frame_current)
