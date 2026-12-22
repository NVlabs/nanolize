"""First weighing. Clear only the grounded scraps caught in other builders' feet."""
import bpy
import numpy as np


def _clear(batch, moves):
    """Static QUAY batches use world metres. Never cut a connected mesh island."""
    obj = bpy.data.objects.get('QUAY_' + batch)
    if not obj or obj.type != 'MESH' or obj.parent or obj.animation_data:
        return
    mesh = obj.data
    if not mesh or mesh.users != 1 or mesh.shape_keys or not mesh.edges:
        return
    points = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    mesh.vertices.foreach_get("co", points.ravel())
    edges = np.empty((len(mesh.edges), 2), dtype=np.int32)
    mesh.edges.foreach_get("vertices", edges.ravel())
    x, y, z = points.T
    changed = False
    for peer, bounds, count, step in moves:
        other = bpy.data.objects.get(peer)
        if other is None or other.type != 'MESH':
            continue
        left, right, front, back = bounds
        keep = (x > left) & (x < right) & (y > front) & (y < back)
        if keep.sum() != count or (keep[edges[:, 0]] != keep[edges[:, 1]]).any():
            continue
        points[keep, :2] += step
        changed = True
    if changed:
        mesh.vertices.foreach_set("co", points.ravel())
        mesh.update()


def finish():
    # Contacts measured on evaluated meshes. Use small local windows so a
    # changed scatter or topology in round two leaves new dressing alone.
    # Each tuple gives the obstruction, XY limits, vertex count and XY offset.
    _clear('Wrapping', [
        ('BANK_Galvanised pail', (-2.31,-2.20,-.30,-.17), 153, (.174,0)),
        ('BENCH_paper_chip.005', (.24,.33,-.40,-.305), 153, (0,-.068)),
        ('TOOLS_Socket', (1.19,1.29,.21,.312), 153, (0,.055)),
        ('GEAR_bow shackle 0', (2.05,2.21,-.94,-.78), 153, (0,.104)),
        ('GEAR_ash cheek block 1', (2.20,2.25,-1.95,-1.83), 153, (0,-.065)),
    ])
    # Keep the frayed ends of each piece of twine attached to the strand.
    _clear('PackingCord', [
        ('BANK_Herring box.004', (-2.50,-2.25,2.63,2.86), 318, (.58,0)),
        ('BANK_Herring box', (-3.8,-3.67,-.39,-.2), 318, (0,.074)),
        ('BENCH_floorboard.022', (.20,.43,.15,.36), 636, (0,.31)),
        ('BENCH_floorboard.024', (.465,.68,-.05,.19), 318, (0,-.071)),
    ])
    _clear('SmashedShell', [
        ('BENCH_floorboard.014', (-.64,-.61,.17,.2), 48, (0,-.184)),
        ('BENCH_floorboard.002', (-.28,-.24,-.23,-.18), 36, (0,-.219)),
    ])
    # Slide the wrack along its original drain lip. The moving blade has a
    # separate pinned origin and keyed rotation about that origin.
    _clear('SieveWrack', [
        ('HALL_Pier_08', (1.55,1.94,-.71,-.32), 465, (0,.054)),
        ('BENCH_foot_shim', (.75,1.14,-.55,-.15), 465, (0,.095)),
    ])
    blade = bpy.data.objects.get('QUAY_LooseKelp_04')
    if (blade and blade.type == 'MESH' and not blade.parent
            and bpy.data.objects.get('BENCH_foot_shim')
            and abs(blade.location.x-.973) < .001 and abs(blade.location.y+.347) < .001):
        blade.location.y += .095
