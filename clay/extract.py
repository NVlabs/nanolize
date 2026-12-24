"""Create the two local car rigs in a fresh Blender process."""

import bpy, sys
from pathlib import Path
from mathutils import Matrix

B = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
(B / "data").mkdir(exist_ok=True, parents=True)
bpy.context.preferences.filepaths.save_version = 0
s = bpy.context.scene
car = bpy.data.objects["RIG_car"]
objs = list(bpy.data.objects)


def inside(o):
    while o:
        if o == car:
            return True
        o = o.parent
    return False


keep = {
    o
    for o in objs
    if inside(o)
    or o.name.startswith(
        (
            "RIG_",
            "GLASS_",
            "wet_",
            ".wet_",
            "_wet",
            "RAIN_wave_",
            "RAIN_wash_drop",
            "RAIN_tongue",
            "RAIN_puff",
            "DRIVER_",
            "WHEEL_",
        )
    )
    or o.type == "ARMATURE"
    or o.name == "CAM_S1"
}


def depend(o):
    if o.parent:
        yield o.parent
    for con in o.constraints:
        if getattr(con, "target", None):
            yield con.target
    for m in o.modifiers:
        if getattr(m, "object", None):
            yield m.object
        if m.type == "NODES" and m.node_group:
            for n in m.node_group.nodes:
                for v in n.inputs:
                    val = getattr(v, "default_value", None)
                    if isinstance(val, bpy.types.Object):
                        yield val


for i in range(4):
    keep.update({q for o in list(keep) for q in depend(o)})
print("kept", len(keep), "of", len(objs), flush=True)
s.use_nodes = False
if s.node_tree:
    s.node_tree.nodes.clear()
s.render.use_compositing = False
s.render.use_sequencer = False
if s.sequence_editor:
    s.sequence_editor_clear()
s.world = None
s.animation_data_clear()
s.timeline_markers.clear()
motion = car.copy()
motion.name = "RIG_water_motion"
s.collection.objects.link(motion)
car.animation_data_clear()
car.matrix_world = Matrix.Identity(4)
for x in list(car.constraints):
    car.constraints.remove(x)
bpy.data.batch_remove(ids=[o for o in objs if o not in keep])
bpy.data.orphans_purge(do_recursive=True)
s.frame_set(650)
bpy.context.view_layer.update()
print("car", car.matrix_world, "num", len(bpy.data.objects), flush=True)
s.render.use_persistent_data = True
bpy.ops.wm.save_as_mainfile(filepath=str(B / "data/car_wet.blend"), compress=False, check_existing=False)
remove = [o for o in bpy.data.objects if o.name.startswith(("GLASS_", "wet_", ".wet_", "_wet", "RAIN_"))]
bpy.data.batch_remove(ids=remove)
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(B / "data/car.blend"), compress=False, check_existing=False)
print("done", len(bpy.data.objects), flush=True)
