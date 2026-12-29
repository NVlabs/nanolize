from stage import Matrix, Vector, area, bpy, camera, cos, math, obj, radians, sc, sin
import eclipse
from path import track
from settings import folder

END = 123
SHUTTER = 0.3


def _hit(f):  # shock on the camera: zero at f96.5, gone by END
    k = max(0.0, f - 96.5)
    return k, 0.8 * math.exp(-k / 4) + 0.2 * math.exp(-k / 14)


def trajectory(f):
    L = math.log
    # unseen move f58-76: up, over the nose, down ahead of it; from f78 a steady 12.5 m/frame, nose overhead at f92
    x = track(f, [(58, 35.514545, 0), (78, -176, 12.5), (END, 386.5, 12.5)])
    y = track(f, [(58, 0.089173, 0), (76, -2.529, 0)])  # aircraft centreline crosses the eclipse
    z = track(f, [(58, 1.4553, 2), (63, 10, 0), (76, -36, 0)])
    # lens only opens from the cabin's 42 mm, then the ease to 35 mm after the pass
    mm = math.exp(track(f, [(58, L(42), 0), (80, L(16), 0), (99, L(16), 0), (END, L(35), 0)]))
    # s: height of the eclipse above frame centre, in mm on the sensor; tilt keys stretched 1.2x with the pass
    s = track(
        f, [(58, 0, 0), (82, 8, 0), (87.2, 8, 0), (92.6, 3.2, -1.433), (99, -0.85, 0), (END, 0, 0)]
    )
    k, a = _hit(f)
    el = 83 - math.degrees(math.atan(s / mm)) + 1.5 * a * sin(1.9 * k)
    az = 0.60908716 + radians(1.8) * a * sin(1.3 * k)
    return x, y, z, mm, el, az


def shift(f):
    k, a = _hit(f)
    return 0.008 * a * sin(2.3 * k), 0.0


sc.frame_start, sc.frame_end = 58, END

# Aircraft moving frame matches the interior reference at x=35.5. Turn the whole rig
# into the terrain coordinate system, with the course of the 1973 G sequence.
A = Matrix.Rotation(radians(-190), 3, "Z")


def xyz(p):
    return A @ Vector(p)


with bpy.data.libraries.load(str(folder / "jet.blend")) as (src, dst):
    dst.objects = list(src.objects)
for ob in dst.objects:
    sc.collection.objects.link(ob)
plane = bpy.data.objects["G_001.F-WTSS"]
for which in ("air", "land"):
    with bpy.data.libraries.load(str(folder / (which + ".blend"))) as (src, dst):
        dst.collections = [which.upper()]
    sc.collection.children.link(dst.collections[0])


# Let the zenith show the same sky scatter as in the cabin, blending below 60 degrees
# into the actual G atmosphere and its full reflected sunset band.
def blend_high_air():
    m = bpy.data.materials["AIR_EMIT_G.rim"]
    t = m.node_tree
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    orig = out.inputs[0].links[0].from_socket
    node = lambda name: t.nodes.new("ShaderNode" + name)
    link = t.links.new
    coord = node("TexCoord").outputs["Object"]
    direction = node("VectorMath")
    direction.operation = "NORMALIZE"
    link(coord, direction.inputs[0])
    xyz = node("SeparateXYZ")
    link(direction.outputs[0], xyz.inputs[0])
    strength = node("MapRange")
    strength.interpolation_type = "SMOOTHERSTEP"
    link(xyz.outputs[2], strength.inputs[0])
    strength.inputs[1].default_value = 0.46
    strength.inputs[2].default_value = 0.91
    mix = node("MixShader")
    link(strength.outputs[0], mix.inputs[0])
    link(orig, mix.inputs[1])
    link(node("BsdfTransparent").outputs[0], mix.inputs[2])
    link(mix.outputs[0], out.inputs[0])


blend_high_air()


# Diffuse sky, copper rim and cool opposite bounce; keep sources outside the flight path.
def sunlight(name, incoming, power, c, angle):
    d = bpy.data.lights.new(name, "SUN")
    d.energy = power
    d.color = c
    d.angle = radians(angle)
    o = obj(name, d, xyz(incoming) * 100)
    o.rotation_euler = (-xyz(incoming)).to_track_quat("-Z", "Y").to_euler()
    return o


sunlight("Blue vault", (0.23, -0.20, 1.0), 1.14, (0.60, 0.74, 1), 16)
sunlight("Raking amber", (-0.55, 0.79, 0.28), 2.75, (1.0, 0.65, 0.33), 4.2)
sunlight("Bounce", (-0.37, -0.89, 0.11), 0.72, (0.69, 0.78, 1.0), 14.0)
for name, src, tgt, sz, ht, w, clr in [
    ("Glaze", (42, 36, -3), (36, 0, -0.6), 36, 2, 4400, (0.37, 0.68, 1.0)),
    ("Ember", (10, -36, -3), (14, 0, -0.6), 32, 1.3, 2500, (1.0, 0.62, 0.38)),
]:
    o = area(name, xyz(src), xyz(tgt), w, sz, clr)
    o.data.shape = "RECTANGLE"
    o.data.size_y = ht
    o.data.diffuse_factor = 0.08
    o.visible_glossy = True
Z = Vector((0, 0, 1))
F = Vector((0.82, 0.572, 0)).normalized()
R = F.cross(Z).normalized()
u = Z * cos(radians(7)) + F * sin(radians(7))
START = Vector((35.5, 0.09, 1.362)) + u * 0.55 + R * 0.009
cam = camera(xyz(START), xyz(START + u), 740)
cam.rotation_mode = "QUATERNION"
cam.data.clip_start = 0.01
for f in range(58, END + 1):
    x, y, z, mm, el, az = trajectory(f)
    go = Vector((cos(az), sin(az), 0))
    right = go.cross(Z)
    look = cos(radians(el)) * go + sin(radians(el)) * Z
    cam.location = xyz((x, y, z))
    cam.rotation_quaternion = (
        A @ Matrix((right, right.cross(look), -look)).transposed()
    ).to_quaternion()
    cam.data.lens = mm
    cam.data.shift_x, cam.data.shift_y = shift(f)
    cam.data.keyframe_insert("shift_y", frame=f)
    cam.data.keyframe_insert("shift_x", frame=f)
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_quaternion", frame=f)
    cam.data.keyframe_insert("lens", frame=f)
solar, luna = eclipse.align(folder, xyz(u), 58, 1600, exterior=True)
cam.data.clip_end = 1200000
sc.frame_set(58)
cam.name = "CAM_S3"
