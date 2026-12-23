"""Far side of 39A, looking from across the lagoon.

In the wide view the eye should go from the low, black runout and turning
pink shoulder back to the white column. Keep clear air over the LUT.
S5 looks over the mouth and well south of all the high gas.

Both solves stay in pad coordinates. One packed VDB per exposure carries
two phases at their native cell sizes. No solver, script or cache reader
other than the standard gas restore is needed in the saved shot.
"""
import math
import os
import tempfile

import bpy
import base as b
import shared as s

SEED = 507
LIFT_SOURCES = 4                  # shared.launch_gas('north') staged sources
WARM_SECONDS = 4.5
RESOLUTION = 198
DETAIL = 1
BUOYANCY = .72
SWIRL = .78
FADE_SECONDS = 8.5
DENSITY = 1.03
ALBEDO = (.957, .786, .626)
SOOT = (.663, .429, .341)
BASAL = (.164, .12, .105)
PHASE = .171
BOUNCE_AXES = (.965, .615, .85)
COOL_EDGE = (1., .238, .023)
HOT_POCKET = (1., .52, .092)

# At the last two turns some of the wet blast continues along grade.
# Offsets from the north mouth at the invert, w, h, speed, direction,
# lag from the throat in seconds, smoke and residual heat.
SHEET_SEED = 389
SHEET_RES = 176
SHEET_DETAIL = 1
SHEET_DENSITY = .88
WIDE_STEP = 1.18  # metres before the scene multiplier, S4 only
SHEET_EDGES = (
    (( 7., 44., 8.0), 23., 11., 94., ( .295, .96, -.058), .68, .71, .84),
    ((-8., 56., 7.3), 18., 10., 82., (-.17, .98, -.061), .91, .88, 1.23),
)
MOUTH_START = -3.19 + .40
GRID = 'runout'
# Intermediate files need to span build() through pack_all()/save.
_PREPARED = []


def _north_cloud(col, mat):
    """One throat, four lifting heads and the common +0.4 s far-side lag."""
    y = b.MOUTHS[1]
    bounds = ((-117., y - 15., b.GRADE), (117., y + 310., 199.))
    # The trench walls are the only solids overlapping this domain.
    walls = tuple(o for o in b.SOLIDS if 'Wall' in o.name)
    return s.launch_gas('NORTH_' + b.SID + '_Bank', kind='north',
                        box=bounds, wind=b.WIND, obstacles=walls, seed=SEED,
                        warm=math.ceil(WARM_SECONDS*b.RATE), res=RESOLUTION,
                        detail=DETAIL, buoyancy=BUOYANCY, swirl=SWIRL,
                        fade=FADE_SECONDS, hold=True,
                        collection=col, look=mat, **b.fx_args())


def _wall_jet(col, mat):
    """Shallow solve for the two unequal edges of the cooler ground jet.

    Feed the underside at the last two lift stations. Trench and deck
    spray stay in SPRAY. No other opening in the concrete.
    """
    import gas
    y = b.MOUTHS[1]
    sources = []
    for (dx, dy, dz), w, h, speed, vec, lag, ash, heat in SHEET_EDGES:
        sources.append(gas.opening((dx, y+dy, b.GRADE+dz), (w, h), speed,
                                   direction=vec, heat=heat, smoke=ash,
                                   start=b.frame_at(MOUTH_START+lag),
                                   spread=.39, ramp=.22*b.SLOW))
    return gas.simulate('NORTH_' + b.SID + '_Runout.VDB',
                        ((-118., y+4., b.GRADE), (143., y+319., 99.)),
                        sources, frames=(1,b.N), slow=b.SLOW,
                        seed=SHEET_SEED, res=SHEET_RES, wind=b.WIND,
                        detail=SHEET_DETAIL,
                        warm=math.ceil(WARM_SECONDS*b.RATE),
                        buoyancy=1.45, swirl=.76, hold=True,
                        look=mat, collection=col)


def _north_mix():
    """Use the shared near-black layer and keyed throat bounce.

    Dilute edges turn rosy in sunlight. Dense parcels carry appreciably
    more soot. Extinction starts with the squared concentration from
    the shared gas material. Weight albedo by the optical thickness
    of each stream and let both turn orange inside the mouth.
    """
    m = s.exhaust_material('NORTH_EMIT_' + b.SID, 'north', density=DENSITY,
                           color=ALBEDO, anisotropy=PHASE)
    tree = m.node_tree
    new, link = tree.nodes.new, tree.links.new
    pv = next(n for n in tree.nodes if n.type == 'PRINCIPLED_VOLUME')
    bed = pv.inputs['Color'].links[0].from_node
    grade = bed.inputs[0].links[0].from_node
    height = grade.inputs[0].links[0].from_socket
    grade.inputs[1].default_value = b.GRADE - 11.
    grade.inputs[2].default_value = b.APRON_Z + 30.
    bed.inputs[1].default_value = (*BASAL, 1.)
    steam = next(n for n in tree.nodes if n.type == 'ATTRIBUTE'
                 and n.attribute_name == 'density').outputs['Fac']
    attr = new('ShaderNodeAttribute')
    attr.attribute_name = GRID
    ash = attr.outputs['Fac']

    def node(kind, label, *values):
        n = new(kind)
        n.label = label
        for pin, value in zip(n.inputs, values):
            if isinstance(value, bpy.types.NodeSocket):
                link(value, pin)
            elif isinstance(value, tuple):
                pin.default_value = (*value, 1.)
            else:
                pin.default_value = value
        return n

    def ramp(label, source, a, z, low=0., high=1.):
        n = node('ShaderNodeMapRange', label, source, a, z, low, high)
        n.interpolation_type = 'SMOOTHSTEP'
        return n.outputs[0]

    def math_node(op, label, x, y):
        n = node('ShaderNodeMath', label, x, y)
        n.operation = op
        return n.outputs[0]

    def mix(label, f, a, z):
        return node('ShaderNodeMixRGB', label, f, a, z).outputs[0]

    def soot_level(mass, spread, midpoint):
        """Dense eddies entrain more of the black layer at grade."""
        rise = node('ShaderNodeMath', 'Entrainment', mass, spread, -spread*midpoint)
        rise.operation = 'MULTIPLY_ADD'
        return math_node('SUBTRACT', 'Soot interface', height, rise.outputs[0])

    # The root of the flow receives light from the actual trench and FIRE
    # lamps. Keep the shared sub-grid return strongest inside dense folds.
    # Its reach is longest along the axis of the throat.
    distance = next(n for n in tree.nodes if n.type == 'VECT_MATH'
                    and n.operation == 'DISTANCE')
    source = tuple(distance.inputs[1].default_value)
    anisotropic = new('ShaderNodeVectorMath')
    anisotropic.operation = 'MULTIPLY'
    anisotropic.label = 'Hot gas travels along the trench'
    anisotropic.inputs[1].default_value = BOUNCE_AXES
    link(distance.inputs[0].links[0].from_socket, anisotropic.inputs[0])
    link(anisotropic.outputs[0], distance.inputs[0])
    distance.inputs[1].default_value = tuple(v*k for v,k in zip(source, BOUNCE_AXES))
    energy = pv.inputs['Emission Strength']
    # The same keyed pulse also lights the underside of the cooler
    # northward stream where it just catches the light from the trench.
    gain = energy.links[0].from_node
    scatter = gain.inputs[0].links[0].from_node
    hot = ramp('Wet rim and dense core', steam, .49, 1.34, .155, 1.86)
    load = ramp('Soot load', steam, .27, .84)
    link(mix('Entrained heat', ramp('Fresh blast', steam, .37, 1.12),
             COOL_EDGE, HOT_POCKET), pv.inputs['Emission Color'])
    link(soot_level(steam, 24., .82), grade.inputs[0])
    link(mix('Lifting folds', load, ALBEDO, SOOT), bed.inputs[2])

    # The dark strata at the base are carried by the dense fast flow.
    # Lighter wet seams tumble down between them, even at grade.
    fringe = ramp('Low tangential flow', soot_level(ash, 64., .45),
                  b.GRADE - 16., b.APRON_Z + 23.)
    low_tint = mix('Ash and droplets', ramp('Shear', ash, .27, .69),
                   (.673,.545,.467), (.359,.246,.188))
    lower = mix('Cool shadow', fringe, (.108,.076,.065), low_tint)

    above = math_node('MULTIPLY', 'Scattering in the head', steam,
                      pv.inputs['Density'].links[0].from_socket)
    # Where the flow mixes with clear air, droplets dissipate rapidly.
    # Keep the loose wisp over the dense rolling crest.
    cooled = soot_level(steam, 55., 0.)
    wet = ramp('Droplets remaining aloft', cooled, 44., 118., 1., .022)
    survive = ramp('Condensed droplets', steam, .23, .55, .295, 1.25)
    above = math_node('MULTIPLY', 'Wind-frayed veil', above,
                      math_node('MULTIPLY', 'Droplets surviving', survive,
                               math_node('MULTIPLY', 'Suspended water', wet, wet)))
    below = math_node('MULTIPLY', 'Scattering along grade', SHEET_DENSITY,
                      math_node('MULTIPLY', 'Runout', ash, ash))
    link(math_node('ADD', 'Both streams receive the mouth light',
                   math_node('MULTIPLY', 'Amber hollows', above, hot),
                   math_node('MULTIPLY', 'Ochre undercut', below, .34)),
         scatter.inputs[1])
    opacity = math_node('ADD', 'Total extinction', above, below)
    fraction = math_node('DIVIDE', 'Entrained fraction', below, opacity)
    pv.inputs['Density Attribute'].default_value = ''
    link(opacity, pv.inputs['Density'])
    link(mix('Salmon shoulder and brown bed', fraction, bed.outputs[0], lower),
         pv.inputs['Color'])
    _arrange(tree)
    return m


def _arrange(tree):
    """Lay out the two channels from left to right for later adjustment."""
    sinks = [node for node in tree.nodes if node.type == 'OUTPUT_MATERIAL']
    columns = {}
    def visit(node, level):
        if level <= columns.get(node, -1):
            return
        columns[node] = level
        for sock in node.inputs:
            for link in sock.links:
                visit(link.from_node, level+1)
    for node in sinks:
        visit(node, 0)
    for col in range(max(columns.values())+1):
        row = [node for node, depth in columns.items() if depth == col]
        for i, node in enumerate(row):
            node.width = 205.
            node.location = (1600. - col*273., 400.*((len(row)-1)*.5 - i))


def _mixing_front(grid, gain):
    """Recover contrast in rolling folds lost to coarse-grid diffusion.

    The support and both scales of the curl come from the simulation.
    Apply a bounded correction against the adjacent coarse samples, with
    much less contrast aloft, where the steam disperses. Reduce the
    correction close to the ground, where the wall constrains the solver.
    """
    import numpy as np
    lo, hi = grid.evalActiveVoxelBoundingBox()
    floor = lo[2] in (1, 2)
    if floor:
        lo = (lo[0], lo[1], 0)
    src = np.empty(tuple(last-first+1 for first,last in zip(lo,hi)), np.float32)
    grid.copyToArray(src, ijk=lo)
    dx = grid.transform.voxelSize()[2]
    if floor:
        src[:,:,0] = src[:,:,1]
    if floor and src.shape[2] > 20 and dx < 1.5:
        # The thin jet hugging the ground has only a few coarse cells
        # across its depth. Suppress stair steps at the wall by mixing in
        # the plunging upwind curls, retaining the stronger northward
        # momentum. Local to the first ~10 m over the invert.
        wall = src[:,:,:20].copy()
        layer = src[:,:,:11]
        layer *= .12
        weights = (.08, .10, .13, .14, .15, .13, .09, .06)
        for dz,weight in enumerate(weights,1):
            # Spread the return around the centre of the current.
            above = wall[:,:,dz:dz+11]
            near = dz//2
            far = dz + 1
            layer[:,near:] += (.48*weight)*above[:,:above.shape[1]-near]
            layer[:,far:] += (.52*weight)*above[:,:-far]
        t = np.clip((np.arange(11,dtype=np.float32)-3.)/7.,0.,1.)
        layer += (wall[:,:,:11]-layer)*(t*t*(3.-2.*t))
        src[:,:,0] = .5*(src[:,:,0]+src[:,:,1])
    # One coarse cell spans two cells of the packed density grid.
    edge = np.zeros_like(src)
    for axis in range(3):
        a = src.swapaxes(axis, 0)
        e = edge.swapaxes(axis, 0)
        diff = a[2:] - a[:-2]
        e[2:] += diff
        e[:-2] -= diff
    z = (np.arange(src.shape[2],dtype=np.float32)+lo[2])*dx
    detail = np.interp(z,[0.,12.,74.,127.],[.24,1.,1.,.20]).astype(np.float32)
    edge *= (gain / 6.) * detail
    src += np.clip(edge, -.42*src, .158)
    grid.copyFromArray(src, ijk=lo, tolerance=0.)


def _pack_fields(bank, sheet):
    """Co-locate the two native grids in one medium, without resampling.

    Distinct volume boundaries within a dense, scattering mass can show up
    as straight seams. Only their two density channels need to leave the
    build process. The originals in simcache are read-only here.
    """
    import openvdb as vdb

    files = tempfile.TemporaryDirectory(prefix='NORTH_' + b.SID + '_')
    _PREPARED.append(files)
    bank['runout'] = sheet['gas'].to_dict()
    key = 'NORTH_R2_' + bank['gas']['key'] + '_' + sheet['gas']['key']
    heads = sorted(bank.children, key=lambda o: o.name)
    toes = sorted(sheet.children, key=lambda o: o.name)
    if len(heads) != b.N or len(toes) != b.N:
        raise RuntimeError('NORTH needs both pressure fields for the full shot')
    total = 0
    for head, toe in zip(heads, toes):
        a, bdata = head.data, toe.data
        if a['gas_file'] != bdata['gas_file']:
            raise RuntimeError('NORTH fields have different sample times')
        grid = vdb.read(a.filepath, 'density')
        bottom = vdb.read(bdata.filepath, 'density')
        _mixing_front(grid, .785)
        _mixing_front(bottom, 1.14)
        bottom.name = GRID
        bottom.transform.postTranslate(tuple(toe.location - head.location))
        target = os.path.join(files.name, a['gas_file'])
        vdb.write(target, grids=[grid, bottom])
        total += os.path.getsize(target)
        a.filepath = target
        # The bank is a kilometre from the lagoon mount. Preserve both
        # native grids and spend fewer samples on their diffuse interior.
        a.render.step_size = WIDE_STEP
        a['gas_key'] = key
        action = toe.animation_data.action
        bpy.data.objects.remove(toe, do_unlink=True)
        bpy.data.volumes.remove(bdata)
        if not action.users:
            bpy.data.actions.remove(action)
    bpy.data.objects.remove(sheet, do_unlink=True)
    print('NORTH %s two fields in %d volumes, %.1f MB' %
          (b.SID, len(heads), total/1.e6), flush=True)
    # Extend the first sample across the opening shutter. hold=True
    # extends the last, also allowing safe evaluation up through f216.
    for prop in ('hide_viewport', 'hide_render'):
        heads[0].keyframe_delete(prop, frame=0)


def build():
    with b.active('NORTH') as col:
        if b.SID != 'S4':
            return
        scene = bpy.context.scene
        start, sub = scene.frame_current, scene.frame_subframe
        mat = _north_mix()
        bank = _north_cloud(col, mat)
        mat.node_tree.animation_data.action.name = 'NORTH_' + b.SID + '_Throat'
        sheet = _wall_jet(col, mat)
        _pack_fields(bank, sheet)
        scene.frame_set(start, subframe=sub)
