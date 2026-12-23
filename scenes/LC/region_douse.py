"""C • Arm quench and residual condensation. Metres, range seconds.

Only effects belong here. ARMS builds the solid header at QUENCH_LOCAL.
The hero inserts look away from the parked arms. In particular do not put
an extended mist volume around the arm 2 camera in S3.
"""
from math import ceil
from contextlib import contextmanager
import bpy
import region_douse_water as water
import base as b
import shared as s

SEED = 50619
HEADS = 6
HEADER_M3_MIN = 28.
DISCONNECT = s.LUT_START[3]
# Residual line pressure after valve closure. The SM air lines
# get the smallest breath. The S-IVB transfer head is markedly colder.
# arm : plug x, puff width, speed, t shut, veil speed, veil t shut, loading
CHARGES = {
    4: (-.31, 1.03, 6.98, 1.03, 7.656, 3.08, .68),
    5: ( .31,  .95, 4.93,  .93, 3.72, 3.26, .54),
    6: ( .00, 1.15, 7.14, 1.21, 7.546, 3.71, .79),
    7: (-.31,  .97, 5.70,  .98, 3.52, 3.49, .59),
    8: ( .31,  .92, 4.59,  .78, 3.14, 3.02, .49),
}
# Independent local domains around the low feed, the two mid-level
# carriers and the two high ones. The first impulse is in the preroll.
# arms, southern and northern limits, voxel count along the longest side.
DOMAINS = (((4,), 2., 24., 237), ((5,6), .65, 24., 212), ((7,8), 0., 22., 224))
BLEED = {4:(.41,-.73,-1.),5:(-.28,-.43,-.96),6:(.21,-.47,-1.),
         7:(.44,-.58,-1.),8:(-.22,-.80,-1.)}
# Optical weights for the expelled residue in each domain. The two
# S-II interfaces are running down, the S-IVB cold head lingers.
# Extinction at the outlet, then in the cold air below the steel. As
# coolant mixes with humid Florida air the condensation grows downstream.
# Two pairs occupy shared grids, but each has its own optical depth.
BLEED_EXTINCTION = {4:(.67,1.62), 5:(2.84,3.72), 6:(.67,2.20),
                    7:(2.40,5.84), 8:(7.56,10.71)}
RES_SPRAY = {'S2':106, 'S4':108, 'S5':138}
# Relative spray returned to the air below the flanges on each arm.
# The long lens resolves the separate droplets. Keep the
# broader scatter in the VDB behind the individual streaks there.
MIST_GAIN = (.93, 1.29, .82, 1.38, 1.02, 1.42, .84, .40)
MIST_EXTINCTION = .113
# Only the upper edge of 3 is near the lower matte of S2.
SEEN = {'S1':(), 'S2':(3,), 'S3':(), 'S4':tuple(range(1,8)), 'S5':(7,8)}


def _plug(col, i, name, x, pre):
    """Sample the post-ejection stub, including the negative preroll frames.
    Gas reads the world matrices and the *local* exit direction at bake time.
    Keep both handles on the moving face, independent of the ship's motion.
    """
    ob = bpy.data.objects.new('DOUSE_%s_Plug%02d_%s' % (b.SID, i, name), None)
    col.objects.link(ob)
    ob.empty_display_size = .09
    ob.parent = b.carrier(i)
    ob.location = (x, -.018, 0.)
    # A small relaxation of the released seal is over before the first frame.
    for t, y in ((b.time_at(1-pre),-.018),(DISCONNECT,-.018),(.51,-.044),(.68,-.026),(b.END_T+.1,-.026)):
        ob.location.y = y
        ob.keyframe_insert('location',frame=b.frame_at(t))
    return ob


@contextmanager
def _sample_only(sources):
    """Use the real keyed hierarchy, but do not step the entire set 141 times
    when gas.simulate samples each matrix to compute the cache key.
    No rig copies, no changes to the scene kept for the farm.
    """
    ctx = bpy.context
    original = ctx.scene
    if not ctx.window:
        yield
        return
    sample = bpy.data.scenes.new('DOUSE_Sample')
    try:
        sample.cycles.volume_bounces = original.cycles.volume_bounces
        sample.render.fps = original.render.fps
        sample.render.fps_base = original.render.fps_base
        for src in sources:
            ob = src['at']
            while ob and ob.name not in sample.collection.objects:
                sample.collection.objects.link(ob)
                ob = ob.parent
        ctx.window.scene = sample
        ctx.view_layer.update()
        ctx.evaluated_depsgraph_get()
        yield
    finally:
        ctx.window.scene = original
        bpy.data.scenes.remove(sample)
        ctx.view_layer.update()


def disconnects(col):
    """An initial blowdown, then the last liquid flashing from an exposed line.
    The drifts remain in pad space as the trucks rotate out from under them.
    """
    import gas
    handles = ceil((b.T0 - DISCONNECT) * b.RATE) + 2
    name = 'DOUSE_' + b.SID + '_Breakaway'
    by_arm = {}
    for i, (x, w, speed, vent_end, drain, end, load) in CHARGES.items():
        d = -1 if i in (4,7) else 1
        a = _plug(col,i,'Release',x,handles)
        c = _plug(col,i,'Remnant',.31 if x<=0 else 0.,handles)
        sources = by_arm[i] = []
        sources.append(gas.opening(a, (w, .94*w), speed, (.43*d, -.16, -.98),
            smoke=load, heat=-.68, spread=.53, start=b.frame_at(DISCONNECT),
            ramp=.11*b.SLOW, stop=b.frame_at(vent_end), inherit=.54))
        if i in (4,6):
            sources.append(gas.opening(c, (.71*w,.63*w), speed=drain,
                direction=BLEED[i], smoke=.76*load, heat=-.61, spread=.55,
                start=b.frame_at(vent_end-.14), ramp=.17*b.SLOW, stop=b.frame_at(end), inherit=.73))
        else:
            sources.append(gas.source(c, radius=.49*w, speed=drain,
                direction=BLEED[i], smoke=.75*load, heat=-.56, spread=.50,
                start=b.frame_at(vent_end-.18), ramp=.20*b.SLOW, stop=b.frame_at(end), inherit=.79))
    with _sample_only([src for pair in by_arm.values() for src in pair]):
        # While the isolated source rig is active, take the transformations
        # of the five cold fittings for the wet separation, including preroll.
        path = {i:[] for i in by_arm}
        first = int(b.frame_at(min(row[0][0] for row in water.SHED.values())))-2
        for frame in range(first,b.N+1):
            bpy.context.scene.frame_set(frame)
            for i, pair in by_arm.items():
                path[i].append(pair[1]['at'].matrix_world.copy())
        for arms, south, north, res in DOMAINS:
            box = ((-11.15, south, b.ARM_Z[arms[0]-1]-8.15),
                   (5.0, north, b.ARM_Z[arms[-1]-1]+2.95))
            pair = [src for i in arms for src in by_arm[i]]
            fine_grid = arms[0] in (4,5)
            mist = s.exhaust_material(name+str(arms[0]), 'relief',
                density=1., anisotropy=.105)
            _optical(mist)
            _condensation(mist,arms)
            gas.simulate(name+str(arms[0]), box, pair, frames=(1,b.N), slow=b.SLOW,
                warm=handles, res=res, detail=int(fine_grid), seed=SEED+arms[0], wind=b.WIND, fade=1.41,
                buoyancy=.60, swirl=.79, floor=False, look=mist, collection=col, threads=8)
    water.condensate(col,path,first,SEED)


def _optical(m):
    # The kit already wires the VDB density grid to the density input.
    # In 4.5 Principled Volume multiplies that input by the grid *again*
    # by default. Use the simulated fraction once, preserving thin edges.
    v = next(n for n in m.node_tree.nodes if n.type=='PRINCIPLED_VOLUME')
    v.inputs['Density Attribute'].default_value = ''


def _condensation(m,arms):
    """Keep the carrier legible within the moving residual cloud. Only
    modulate extinction, without displacing or extending the simulation.
    """
    nt = m.node_tree
    node, link = nt.nodes.new, nt.links.new
    vol = next(v for v in nt.nodes if v.type=='PRINCIPLED_VOLUME')
    density = vol.inputs['Density']
    grid = density.links[0].from_socket
    pos = node('ShaderNodeSeparateXYZ')
    link(node('ShaderNodeNewGeometry').outputs['Position'], pos.inputs[0])
    z = pos.outputs['Z']
    def grade(top,bottom,hi,lo):
        g = node('ShaderNodeMapRange')
        g.interpolation_type = 'SMOOTHSTEP'
        link(z,g.inputs[0])
        for pin,x in zip(list(g.inputs)[1:5],(top,bottom,hi,lo)):
            if isinstance(x,(float,int)):
                pin.default_value = x
            else:
                link(x,pin)
        return g.outputs[0]
    k = None
    for i in arms:
        h = b.ARM_Z[i-1]+b.ARM_DZ[i-1]
        weight = grade(h-.40,h-2.54,*BLEED_EXTINCTION[i])
        k = weight if k is None else grade(h-3.56,h-5.91,weight,k)
    gain = node('ShaderNodeMath')
    gain.operation = 'MULTIPLY'
    link(k,gain.inputs[0])
    link(grid,gain.inputs[1])
    link(gain.outputs[0],density)
    water.layout(nt)


def _atomisation(m, i):
    """Few free droplets right at the nozzle. Pick up the mist present in
    the simulated grid as the streams collide and break up under the truck.
    """
    nt = m.node_tree
    n = nt.nodes.new
    link = nt.links.new
    vol = next(v for v in nt.nodes if v.type=='PRINCIPLED_VOLUME')
    density = vol.inputs['Density']
    incoming = density.links[0].from_socket
    geom = n('ShaderNodeNewGeometry')
    height = n('ShaderNodeSeparateXYZ')
    growth = n('ShaderNodeMapRange')
    growth.interpolation_type = 'SMOOTHSTEP'
    z = b.QUENCH[i][0][2]
    # The heavier drains put up a cloud at the girder itself. The upper
    # arms have more room for the ribbons of water to break in free air.
    breakup = (2.96,2.48,3.13,2.21,2.97,2.32,3.12,3.33)[i-1]
    for j,x in enumerate((z-.13,z-breakup,.076,1.),1):
        growth.inputs[j].default_value = x
    link(geom.outputs['Position'], height.inputs[0])
    link(height.outputs['Z'], growth.inputs[0])
    gain = n('ShaderNodeMath')
    gain.operation = 'MULTIPLY'
    link(growth.outputs[0],gain.inputs[0])
    link(incoming,gain.inputs[1])
    # Mist carried all the way to the tower has lost droplets on steel.
    # Take the remaining optical weight to zero in the final two metres.
    carry = n('ShaderNodeMapRange')
    carry.interpolation_type = 'SMOOTHSTEP'
    y = b.ARM_PIVOTS[i-1][1]
    for j,x in enumerate((y+4.45,y+6.72,1.,0.),1):
        carry.inputs[j].default_value = x
    link(height.outputs['Y'],carry.inputs[0])
    shelter = n('ShaderNodeMath')
    shelter.operation = 'MULTIPLY'
    link(gain.outputs[0],shelter.inputs[0])
    link(carry.outputs[0],shelter.inputs[1])
    link(shelter.outputs[0],density)
    water.layout(nt)


def quench(col, i):
    assert len(b.QUENCH[i]) == HEADS
    name = 'DOUSE_%s_Quench%02d' % (b.SID,i)
    mat = s.exhaust_material(name,'quench',density=MIST_EXTINCTION*MIST_GAIN[i-1],anisotropy=.28)
    _optical(mat)
    _atomisation(mat,i)
    root = s.launch_gas(name, kind='quench', arm=i, res=RES_SPRAY[b.SID],
        collection=col, look=mat, threads=8, detail=int(i==8), **b.fx_args())
    if b.SID=='S4':
        # In the wide shot a metre is only six pixels. Fine detail comes
        # from the water mesh, so march the thin aerosol more coarsely.
        for child in root.children:
            if child.type=='VOLUME':
                child.data.render.step_size = .32
    return root


def build():
    sc = bpy.context.scene
    frame = sc.frame_current
    try:
        with b.active('DOUSE') as col:
            if b.SID == 'S2':
                disconnects(col)
            for i in SEEN[b.SID]:
                quench(col,i)
            water.waterworks(col,SEEN[b.SID],SEED,HEADER_M3_MIN)
    finally:
        sc.frame_set(frame)
