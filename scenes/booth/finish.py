"""Assembly clearances. All checks target the first build's local dimensions."""
import bpy
import bmesh
import math
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


def part(name, pos, size=None):
    """Match a static first-round part. Positions and sizes here are in mm."""
    ob = bpy.data.objects.get(name)
    if ob is None or (ob.location * 1000 - Vector(pos)).length > .05:
        return None
    if size is None and ob.type != 'EMPTY':
        return None
    if size is not None:
        if ob.type != 'MESH' or ob.data.shape_keys or ob.animation_data:
            return None
        if any(m.type not in {'BEVEL','WEIGHTED_NORMAL'} for m in ob.modifiers):
            return None
        if (ob.dimensions * 1000 - Vector(size)).length > .1:
            return None
    return ob


def worktop():
    top = bpy.data.objects.get('BENCH_Worn varnish')
    if top is None or top.type != 'MESH' or not top.data.polygons:
        return
    level = max((top.matrix_world @ Vector(v)).z for v in top.bound_box)
    if abs(level - .890) > .00002:
        return
    pencil = part('BREAK_Short pencil', (930, -3214, 893.48))
    bead = bpy.data.objects.get('BREAK_Ferrule bead')
    flat = bpy.data.objects.get('BREAK_Carpenter yellow')
    if (pencil and bead and flat and bead.parent == flat.parent == pencil
            and flat.type == bead.type == 'MESH' and pencil.parent is None and not pencil.animation_data
            and abs(pencil.rotation_euler.y-math.pi/2)<.0001):
        # Tilt about the flat at the sharpened end so the crimp sits on
        # the wood. The 8.46 mm bead was 0.75 mm inside the varnish.
        flat_r = .00394 * math.cos(math.pi/6)
        pitch = math.atan2(.00423-flat_r, .04485+.038)
        pencil.rotation_euler.y = math.pi/2-pitch
        pencil.location.z = level + flat_r*math.cos(pitch) + .038*math.sin(pitch)

    # A few points on the underside of the bread and a crumb project
    # through the wax paper into the timber. Compress only the underside.
    sheet = bpy.data.objects.get('BREAK_Unfolded wax paper')
    if not sheet or sheet.type != 'MESH' or not sheet.data.polygons:
        return
    paper = BVHTree.FromPolygons([sheet.matrix_world @ v.co for v in sheet.data.vertices],
                                  [p.vertices[:] for p in sheet.data.polygons])
    for name in ('BREAK_Torn sandwich bread', 'BREAK_Shed crumb'):
        ob = bpy.data.objects.get(name)
        if not ob or ob.type != 'MESH' or not ob.data.vertices or ob.data.users != 1 or ob.data.shape_keys:
            continue
        mat = ob.matrix_world
        inv = mat.inverted_safe()
        if min((mat @ v.co).z for v in ob.data.vertices) >= level:
            continue
        for v in ob.data.vertices:
            q = mat @ v.co
            if abs(q.z-level) > .003:
                continue
            hit = paper.ray_cast((q.x,q.y,level+.004), (0,0,-1), .004)[0]
            if hit is not None and 0 < hit.z-q.z < .0015:
                hit.z -= .000025
                v.co = inv @ hit
        ob.data.update()


def seat(jobs, parts, axis, centre, radius, length):
    """Mill a cylindrical seat through fixed metalwork and bake the result.
    Cutter and stock share the same parent's millimetre datums."""
    if not all(parts) or len({ob.parent for ob in parts}) != 1:
        return
    bm = bmesh.new()
    orient = Matrix.Rotation(math.pi/2, 4, 'Y' if axis == 'X' else 'X')
    bmesh.ops.create_cone(bm, cap_ends=True, segments=64,
                          radius1=radius*.001, radius2=radius*.001, depth=length*.001,
                          matrix=Matrix.Translation(Vector(centre)*.001) @ orient)
    tool = bpy.data.meshes.new('ASSEMBLY_mill')
    bm.to_mesh(tool)
    bm.free()
    cutter = bpy.data.objects.new(tool.name,tool)
    bpy.context.scene.collection.objects.link(cutter)
    cutter.parent = parts[0].parent
    jobs.append((parts, cutter))


def fit_all(jobs):
    """Evaluate all static cuts together, then discard all cutters."""
    mods = {}
    try:
        for parts, cutter in jobs:
            for ob in parts:
                mod = ob.modifiers.new('Assembly clearance','BOOLEAN')
                mods[ob] = mod
                mod.operation = 'DIFFERENCE'
                mod.solver = 'EXACT'
                mod.object = cutter
        if not mods:
            return
        dg = bpy.context.evaluated_depsgraph_get()
        baked = [(ob, bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg))
                 for ob in mods]
    finally:
        for ob, mod in mods.items():
            ob.modifiers.remove(mod)
        for parts, cutter in jobs:
            tool = cutter.data
            bpy.data.objects.remove(cutter, do_unlink=True)
            bpy.data.meshes.remove(tool)
    for ob, mesh in baked:
        if len(mesh.polygons) > len(ob.data.polygons) and not mesh.validate():
            mesh.name = ob.name + ' fitted'
            ob.modifiers.clear()
            ob.data = mesh
        else:
            bpy.data.meshes.remove(mesh)


def projector(jobs, unit):
    gate = 'GATE_' + unit + '_'
    head = 'HEAD_' + unit + '_'
    reel = 'REELS_' + unit + '_lower_'
    # The raised edge of the chamber ran into the rear of the lens and
    # its two retaining bands. Relieve the lining under the 91 mm clamp.
    if part(head+'Clamp band',(0,92,0),(91.24,8,91.24)):
        liner = part(gate+'enamel',(-42.49,32,20),(4.58,211,358))
        lip = part(gate+'rolled edge.001',(-38,134,20),(12,9,357))
        seat(jobs, [liner, lip], 'Y', (0,119,0), 46.2, 64)

    # The upper sheave touched the underside of the sound head at the
    # top of each turn. Keep the keyed belt, axle and splice in place.
    socket = part(head+'Belt socket',(-128,-16,-452),(59,112,9))
    pad = part(head+'Belt throat',(-128,-16,-453.72),(44,96,5.9))
    shaft = part(reel+'sheave.001',(0,0,237))
    foot = part(reel+'motor_foot',(-4,0,258.5),(40,54,5))
    bracket = part(reel+'motor_bracket',(-14,0,243),(13,42,36))
    if socket and pad and shaft and foot and bracket and shaft.parent == bracket.parent == foot.parent:
        seat(jobs, [pad], 'X', (-128,-16,-479), 24.45, 22)
        # Carry the mounting leg beside the spinning flange, on the arbor.
        bracket.location.x = -.0178
        foot.location.x = -.018
        foot.scale.x = .35


def finish():
    bpy.context.view_layer.update()
    worktop()
    jobs = []
    for unit in ('I','II'):
        projector(jobs, unit)
    fit_all(jobs)
