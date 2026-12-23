"""Fit the commander's inboard window return to Eagle's upper skin."""

import bpy
from mathutils import Vector


def _fit_corner(surround, adjoining, start, offset):
    """Move both sides of a known joint or neither if the assembly changed."""
    objects = bpy.data.objects
    part = objects.get(surround)
    if part is None or part.type != 'MESH' or part.hide_render:
        return
    corner = Vector(start)
    ends = []
    for name in ("CABIN_C.Mask", adjoining):
        panel = objects.get(name)
        if panel is None or panel.type != 'MESH' or panel.data.users != 1:
            return
        matches = [v for v in panel.data.vertices if (v.co - corner).length < .0001]
        if len(matches) != 1:
            return
        ends.append((panel.data, matches[0]))
    for mesh, vertex in ends:
        vertex.co = corner + Vector(offset)
        mesh.update()


def finish():
    # S5 ends looking up along the metal arc. Tuck the point of the
    # black return 6 mm behind its lit edge.
    _fit_corner("HULL_E.Upper arc", "CABIN_C.Mask.002",
                (.369, -2.114, 5.547), (0, -.006, 0))
    # S4 sees daylight between the square lower corner and the rounded
    # casting. Seat the return 5 mm higher against the back of the seal.
    _fit_corner("LEFT_W.Deep set", "CABIN_C.Mask.001",
                (.480, -1.677, 4.740), (0, 0, .005))
