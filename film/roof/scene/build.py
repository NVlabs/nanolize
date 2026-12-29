"""Build the shot's Blender libraries from the film's F and G scene generators.

Run each stage in a fresh Blender process. The two sets both use a top-level
module called base and keep references to Blender data in their modules.
"""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from settings import folder, mode, root


def save(name, blocks):
    bpy.data.libraries.write(str(folder / f"{name}.blend"), set(blocks), compress=True)


def canopy():
    import region_liner as liner

    shell = liner.Set()
    for build in (
        liner.roof,
        liner.ceiling_fixings,
        liner.grille_service,
        liner.hardware,
        liner.shoulder_fittings,
    ):
        build(shell)
    for side in liner.SIDES:
        heights = liner.seq(0.538, liner.B.CEILING, 60)
        shell("Shoulder" + str(side)).grid(
            [
                [liner.skin(side, x, z, -0.001 * (j == 0)) for x in liner.ENDS]
                for j, z in enumerate(heights)
            ],
            ["lining"] * 54 + ["ShoulderCloth"] * 6,
            smooth=True,
            flip=side < 0,
        )
        liner.shoulder_seams(shell, side, heights)
        liner.ribbed_trim(shell, side)
        liner.strips(shell, side)
    shell.finish()
    save("canopy", [shell.col])


def station():
    import region_paris as paris

    shop = paris.Shop()
    stand = shop.add(None, "Instrument", (0, 0, 0))
    _, yaw, gyro, face = paris.mount_axes(shop, stand)
    paris.yoke(shop, yaw, gyro)
    paris.sector(shop, yaw, gyro)
    paris.gyro_can(shop, yaw)
    paris.receiver(shop, yaw)
    paris.leads(shop, yaw)
    paris.cell(shop, face)
    paris.flat(shop, face)
    shop.consolidate()
    bpy.context.scene.frame_set(155)
    for ob in shop.col.objects:
        if ob.animation_data:
            ob.animation_data_clear()
        if "silver" in [m.name.lower() for m in getattr(ob.data, "materials", [])]:
            ob.visible_glossy = False
    save("station", [shop.col])


def radiance():
    import shared
    import region_corona as corona

    sun = shared.eclipse(prefix=corona.PREFIX)
    layers = {o.name: o.data for o in sun.children}
    rim = corona._corona(layers[corona.PREFIX + ".corona"])
    corona._moon(layers[corona.PREFIX + ".moon"], rim)
    discs = [o for o in sun.children if o.name.endswith((".corona", ".moon"))]
    for ob in discs:
        tree = ob.data.materials[0].node_tree
        tree.animation_data_clear()
        tree.nodes["Root glare"].outputs[0].default_value = 0.18
    save("radiance", discs)


def exterior():
    import base
    import region_air
    import region_land as land

    base._aircraft()
    jet = base.jet()
    save("jet", [jet, *jet.children_recursive])
    region_air.build()
    save("air", [bpy.data.collections["AIR"]])

    # The earth is distant throughout this shot. Keep its curvature and
    # drainage, with a coarser sampling grid than for a ground close-up.
    land.SIZE = 640
    land.DX = land.SIDE / land.SIZE
    land.WEST_SIZE = 384
    land.NEAR = (*land.NEAR[:3], 384)
    land.RIDGE = (*land.RIDGE[:3], 384)
    land.ANGLE_BANDS = tuple((a, b, max(6, n // 3)) for a, b, n in land.ANGLE_BANDS)
    land.RADII = tuple((a, b, max(6, n // 3)) for a, b, n in land.RADII)
    land.build()
    save("land", [bpy.data.collections["LAND"]])


sets = {"canopy": canopy, "station": station, "radiance": radiance, "exterior": exterior}
scene = "F" if mode in ("canopy", "station") else "G"
sys.path.insert(2, str(root / "scenes" / scene))
bpy.ops.wm.read_factory_settings(use_empty=True)
sets[mode]()
