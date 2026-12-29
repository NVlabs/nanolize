"""Let the moving ice break around the airframe in the assembled views."""
from math import exp

import bpy


# Openings in metres in BASE_AIR. Each row gives north and height, the two
# radii, vertical slope along north, and peak reduction of optical depth.
# Leave the sunward shadow banks, distant shelf and last reflected curl alone.
_GAPS = {
    # S1 f85. Let the stripe disappear locally but retain the probe.
    'S1_Interruption':      ((3480, -176.9, 13, 2.1, -.098, .84),),
    'S1_Interruption_Fold': ((3489, -175.1, 17, 2.7, -.046, .75),),

    # S2 opening and f42. A glimpse of slate behind the outboard control.
    'S2_Portside':      ((3082, -192, 89, 9, -.014, .92),),
    'S2_Portside_Fold': ((3094, -187, 102, 8, -.004, .88),),
    'S2_Outer':         ((2500, -149, 86, 6.25, -.022, .96),),
    'S2_Outer_Fold':    ((2490, -153, 73, 7.6, -.084, .85),),

    # S3. Stagger the two layers over the high panes and side lights.
    'S3_Head':  ((1639, -80.04, 57, .99, -.028, .91),
                 (1559, -76.75, 60, .96, -.078, .83)),
    'S3_Split': ((1631, -77.16, 74, 1.47, -.04, .81),),
    'S3_Crown': ((1248, -59.34, 48, .90, -.035, .91),),
}


def finish():
    air = bpy.data.objects.get('BASE_AIR')
    if air is None:
        return
    for name, cuts in _GAPS.items():
        ob = bpy.data.objects.get('BREAK_' + name)
        if ob is None or ob.type != 'MESH' or ob.parent != air:
            continue
        mesh = ob.data
        profile = mesh.attributes.get('BREAK_profile')
        if not profile or profile.domain != 'POINT' or profile.data_type != 'FLOAT_VECTOR':
            continue
        # BREAK stores transverse position, optical depth, radiance per point.
        # Bake the holes once in the folded mesh so they travel with its parent.
        to_air = ob.matrix_parent_inverse @ ob.matrix_basis
        for vertex, field in zip(mesh.vertices, profile.data):
            p = to_air @ vertex.co
            for north, height, length, radius, slope, amount in cuts:
                dy = p.y - north
                dz = p.z - height - slope * dy
                field.vector.y *= 1 - amount * exp(-((dy / length)**2 + (dz / radius)**2))
        mesh.update()
