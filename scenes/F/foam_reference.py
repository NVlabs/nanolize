"""Keep the two textured knife cuts stable when BMesh enumerates new edges differently."""
import os
from pathlib import Path

import numpy as np


def match_cut(mesh, side):
    # All six shots use the same pair of pads. A different subdivision order
    # assigns the seeded chips to different vertices. Preserve the material
    # and modifiers on the generated object and restore the cut if necessary.
    name = 'port' if side < 0 else 'starboard'
    path = Path(os.environ['C2V_ASSETS']) / 'foam' / (name + '.npz')
    with np.load(path, allow_pickle=False) as data:
        arrays = {k: data[k] for k in data.files}
    fields = [
        (mesh.vertices, 'co', 'co'), (mesh.edges, 'vertices', 'edge'),
        (mesh.loops, 'vertex_index', 'corner'), (mesh.loops, 'edge_index', 'side'),
        (mesh.polygons, 'loop_start', 'start'), (mesh.polygons, 'material_index', 'material'),
        (mesh.polygons, 'use_smooth', 'smooth'),
    ]
    for attr in ('CAMERA_compression', 'CAMERA_skin oils', '.select_vert', '.select_edge', '.select_poly'):
        fields.append((mesh.attributes[attr].data, 'value', attr))

    def matches():
        for collection, key, field in fields:
            actual = np.empty_like(arrays[field])
            collection.foreach_get(key, actual)
            if not np.array_equal(actual, arrays[field]):
                return False
        return True

    if matches():
        print('Generated cut matches', name)
        return
    for collection, key, field in fields:
        actual = np.empty_like(arrays[field])
        collection.foreach_get(key, actual)
        if not np.array_equal(actual, arrays[field]):
            print('Restoring', field)
            collection.foreach_set(key, arrays[field])
    mesh.update()
    if not matches():
        raise RuntimeError('Could not restore cut on ' + name)
    print('Restored original cut on', name)
