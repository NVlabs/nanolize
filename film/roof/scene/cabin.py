from stage import (
    Matrix,
    Vector,
    area,
    bpy,
    camera,
    cos,
    empty,
    mat,
    mesh,
    pi,
    radians,
    sc,
    sin,
    tau,
)
from observer import surface
from path import pose, N, EXIT, CLOSE
from bpy_extras.object_utils import world_to_camera_view
import optics, eclipse, sleeve
from instruments import place
from settings import folder

# Local instance of the F ceiling. Model and texture coordinates stay aircraft-relative.
with bpy.data.libraries.load(str(folder / "canopy.blend")) as (src, dst):
    dst.collections = ["LINER"]
liner = dst.collections[0]
liner.instance_offset = (35.5, 0, 0)
inst = empty("Flight cabin")
inst.instance_type = "COLLECTION"
inst.instance_collection = liner
crown = optics.build()
Z = Vector((0, 0, 1))
port = Vector((0, 0.09, 1.362))
F = Vector((0.82, 0.572, 0)).normalized()
R = F.cross(Z).normalized()
u = Z * cos(radians(7)) + F * sin(radians(7))
V = R.cross(u).normalized()
place(folder, port, R, F, V, u, Z)
# Camera travels through the clear optical path. Preserve the other three window glazings.
bpy.context.view_layer.update()
for ob in crown.children_recursive:
    if "IR.Optic" in ob.name:
        centre = ob.matrix_world @ (sum((Vector(p) for p in ob.bound_box), Vector()) / 8)
        if (centre.xy - port.xy).length < 0.01:
            bpy.data.objects.remove(ob, do_unlink=True)
            continue
    if "IR.Ferrule" in ob.name:
        # End the inner ferrule just above the original shoulder, before the deep sleeve starts.
        for vert in ob.data.vertices:
            if vert.co.z > 1.377:
                vert.co.z = 1.366
for m in bpy.data.materials:
    if m.name == "Crown.zns":
        next(n for n in m.node_tree.nodes if n.type == "MIX_SHADER").inputs[0].default_value = 0.010
finishes = {
    key: surface(mat("Port." + key, c, r, m), 155, 0.105, 0.000061)
    for key, c, r, m in [
        ("satin", (0.205, 0.253, 0.327), 0.318, 0.81),
        ("graphite", (0.021, 0.024, 0.032), 0.40, 0.56),
        ("nickel", (0.59, 0.604, 0.632), 0.244, 0.84),
        ("seal", (0.008, 0.011, 0.017), 0.62, 0.06),
        ("brass", (0.53, 0.248, 0.084), 0.30, 0.80),
    ]
}


def ring(name, finish, profile):
    # Densify azimuth for macro work, keep a crisp profile on the milled parts.
    n = 288
    vs = [
        (0.001 * r * cos(j * tau / n), 0.001 * r * sin(j * tau / n), 0.001 * z)
        for r, z in profile
        for j in range(n)
    ]
    fs = [
        (k * n + j, (k + 1) * n + j, (k + 1) * n + (j + 1) % n, k * n + (j + 1) % n)
        for k in range(len(profile) - 1)
        for j in range(n)
    ]
    ob = mesh("Sleeve." + name, vs, fs, finishes[finish], smooth=True)
    ob.parent = mount
    for e in ob.data.edges:
        if e.vertices[0] // n == e.vertices[1] // n:
            e.use_edge_sharp = True


for i in range(4):
    mount = empty(
        "Inspection sleeve", (0.09 * sin(i * pi / 2), 0.09 * cos(i * pi / 2), port.z + 0.004)
    )
    sleeve.sleeve(ring)
    if i == 0:
        hero = mount


# Cold spill through the outer lip and reflected amber console light. Static sources.
def soft(name, loc, aimpoint, energy, size, col, height=None):
    o = area(name, loc, aimpoint, energy, size, col)
    if height:
        o.data.shape = "RECTANGLE"
        o.data.size_y = height
    o.visible_glossy = True
    return o


soft("Cool strip", port - R * 0.41 - F * 0.05 - Z * 0.38, port, 1.7, 0.45, (0.50, 0.73, 1.0), 0.063)
soft("Console", port + R * 0.28 + F * 0.25 - Z * 0.48, port, 0.93, 0.28, (1, 0.57, 0.29), 0.075)
soft("Cabin cove", (-0.7, 0.23, 0.58), (0, -0.25, 1.24), 2.5, 0.64, (0.53, 0.69, 1.0), 0.16)
soft("Cabin return", (0.13, -0.74, 0.43), (0.14, -0.2, 1.18), 1.8, 0.48, (1.0, 0.69, 0.45))
soft("Dawn", port + 0.21 * R + Z * 0.30, port, 0.44, 0.26, (0.63, 0.82, 1.0), 0.084)
soft(
    "Rim light",
    port - 0.126 * R - F * 0.044 + Z * 0.183,
    port + Z * 0.071,
    0.114,
    0.104,
    (1.0, 0.72, 0.46),
    0.018,
)
cam = camera(port - u, port, 46)
cam.rotation_mode = "QUATERNION"
cam.data.clip_start = 0.00036
cam.data.clip_end = 500
for f in range(1, N + 1):
    d, mm, tilt = pose(f)
    a = radians(tilt)
    ray = u * cos(a) + V * sin(a)
    cam.location = port + u * d + R * 0.009
    cam.rotation_quaternion = Matrix((R, R.cross(ray), -ray)).transposed().to_quaternion()
    cam.data.lens = mm
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_quaternion", frame=f)
    cam.data.keyframe_insert("lens", frame=f)
solar, moon = eclipse.align(folder, u)
# Measure the visible path of the lunar centre, including the closing distance to both edges.
bpy.context.view_layer.update()
lip = max((o.matrix_world @ p.co).z for o in hero.children for p in o.data.vertices)
assert abs(lip - 1.454) < 0.00001
print("OUTER HEIGHT", lip, flush=True)
stats = []
clear = []

for f in range(1, N + 1):
    sc.frame_set(f)
    eye = cam.matrix_world.translation
    axis = (moon.matrix_world.translation - eye).normalized()
    uv = world_to_camera_view(sc, cam, moon.matrix_world.translation)
    rr = max((eye + axis * (z - eye.z) / axis.z - port).xy.length for z in (port.z, port.z + 0.092))
    block = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), eye, axis, distance=3.0)
    # Verify the whole lunar limb against the actual evaluated cabin and sleeve.
    hits = []
    for j in range(12):
        v = (axis + 0.00494 * (R * cos(tau * j / 12) + V * sin(tau * j / 12))).normalized()
        probe = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), eye, v, distance=3.0)
        if probe[0]:
            hits.append(probe[4].name)
    clear.append([f, 1000 * (eye.z - lip), cam.data.lens, eye.x, eye.y, eye.z, hits])
    assert not hits and not block[0], (f, block[4], hits)
    stats.append(
        [f, *pose(f), uv.x, 1 - uv.y, (0.049 - rr) * 1000, block[4].name if block[0] else None]
    )
first = next(k[0] for k in clear if k[1] > 0)
print("EXIT", first, clear[first - 2 : first + 1], flush=True)
assert first == EXIT and all(abs(t[2] - 42.0) < 0.0001 for t in clear[:first])
assert all(t[2] >= p[2] for t, p in zip(clear[1:], clear[:-1]))
assert all(abs(t[2] - 740.0) < 0.0001 for t in clear[CLOSE - 1 :])
print("Minimum radial clearance in mm", min(i[6] for i in stats), flush=True)
sc.frame_set(1)
