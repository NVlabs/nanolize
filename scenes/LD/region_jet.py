"""D / JET. Hot, optically thin mixing gas immediately aft of the five F-1s.

The body follows the shared trajectory. All lengths in metres in lip axes.
BAND owns the dark turbine gas. CORE owns all straight supersonic gas.
Each field uses one Mantaflow bake. At each exposure the active grid
also selects the matching strip in a packed table of small eddy motions.
"""
from unittest.mock import patch
import base as b
import shared as s
import gas
import craft
import region_jet_shear as shear_layer

# Long dimension in cells, real-time preroll frames, fine pass, solver seed
DOMAINS = {'S1': (228, 38, 0, 506), 'S3': (128, 25, 1, 1106)}
# Mixing speeds, local richness and fan-out at the five curtain boundaries
EXITS = ((111.,1.11,.12), (107.,1.02,.15), (114.,1.08,.16),
         (109.,1.15,.14), (126.,1.16,.08))
# Same pressure schedule as set_f1_core()
OPENING = ((30.,1.), (60.,1.19), (83.,1.65), (90.,2.))
# Estimated aft speed within the *visible* turbulent fringe, m/s.
SHUTTER_SPEED = {"S1": 58., "S3": 51.}
# Upper-rim radiant scale, extinction in the optically thin cooler filaments
POWER = {"S1": 69., "S3": 72.}
EXTINCTION = {"S1": .88, "S3": .48}
# Exposure of the fringe as separate exhaust streams entrain air.
# In S3 we look further into the exhaust and see across all front lobes.
LIFT = {"S1": (3.28, 13., .09), "S3": (3.42, 10.9, .046)}
EDGE_GAIN = {"S1": 4.1, "S3": 3.9}


def lip_streams(sid):
    """The fringe of hot gas emerging beneath the dark turbine curtains."""
    opening = s._interp(OPENING, b.time_at(sid,36))
    for (x,y), (speed,fuel,spread) in zip(b.F1_XY, EXITS):
        outward = (.042 + .28*(opening-1.)) / s.SV_F1_RING
        yield gas.nozzle((x, y, -b.DARK), b.LIP_D, speed,
                         direction=(outward*x, outward*y, -1.),
                         fuel=fuel, smoke=.16, spread=spread,
                         core=.75, flicker=.23)


def stations(sid, sources):
    """Keep only the shared energy deposition stations inside this field."""
    opening = s._interp(OPENING, b.time_at(sid,36))
    for src in sources:
        depth = -src['at'][2]
        if depth + 16 > -b.JET_BOX[sid][0][2]:
            continue
        d = src['size'][0]*opening
        if sid == 'S3' and depth == 10:
            # At this scale resolve the transition within a few metres.
            d *= .855
            yield dict(src, size=(d,d), core=.235, speed=129., spread=.18)
        else:
            yield dict(src, size=(d,d), core=.48)


def shear(sid, look):
    """Resolve the first five flows in the shared rim before the solver runs."""
    res, warm, detail, seed = DOMAINS[sid]
    simulate = gas.simulate

    def near_field(name, box, sources, **opts):
        feeds = [*lip_streams(sid), *stations(sid, sources)]
        return simulate(name, box, feeds, **opts)

    # launch_gas has no sources keyword. Adapt only this single build call.
    with patch.object(gas, 'simulate', near_field):
        return s.launch_gas('JET_EMIT_'+sid, kind='rim', stack=b.body(sid),
                            obstacles=(), box=b.JET_BOX[sid], look=look, warm=warm,
                            res=res, detail=detail, seed=seed, swirl=.71, **b.clock(sid))


def entrainment(nt, sid, math_node, ease, flame, outer):
    """Carry colour and optical depth through the same small rolls.

    Opposite sectors of the plume can turn over independently. Their
    interface is inclined, following local combustion and the skew of
    the flow emerging from the cluster. Axial travel within each exposure
    is in grid coordinates, so the rolls stay locked to the moving gas.
    """
    new, put = nt.nodes.new, nt.links.new
    nx, ny, dx, dy = shear_layer.SECTIONS[sid]
    count = b.N[sid]
    obj = new('ShaderNodeObjectInfo')
    obj.label = 'VDB frame in red'
    row = new('ShaderNodeSeparateColor')
    put(obj.outputs['Color'],row.inputs[0])
    coords = new('ShaderNodeTexCoord')
    xyz = new('ShaderNodeSeparateXYZ')
    put(coords.outputs['Object'],xyz.inputs[0])
    # Local origin of each VDB is halfway into the first cell.
    low, high = b.JET_BOX[sid]
    res, _, detail, _ = DOMAINS[sid]
    half = (high[2]-low[2])/(2*res*(detail+1))
    x, y, z = (math_node('ADD','In grid',v,lo+half) for v,lo in zip(xyz.outputs,low))
    across = ease('Sector blend',x,-4.,4.,0.,1.)
    phase = math_node('MULTIPLY_ADD','Exit skew',x,.105,shear_layer.UPSTREAM-.43)
    phase = math_node('MULTIPLY_ADD','Tilt',y,-.114,phase)
    phase = math_node('MULTIPLY_ADD','Mixing front',flame,1.34,phase)
    ahead = math_node('SUBTRACT','Metres from source',phase,z)
    u = math_node('MULTIPLY','Axial lookup',ahead,1./(nx*dx))
    edge = math_node('ADD','Shear centre',outer,1.32)
    shift = math_node('MULTIPLY','Cross flow',edge,1./(ny*dy))
    shift = math_node('MAXIMUM','Inner limit',shift,-.48)
    shift = math_node('MINIMUM','Outer limit',shift,.48)
    v = math_node('MULTIPLY_ADD','Current gas frame',shift,1./count,row.outputs[0])
    uv = new('ShaderNodeCombineXYZ')
    put(u,uv.inputs[0])
    put(v,uv.inputs[1])
    table = new('ShaderNodeTexImage')
    table.image = shear_layer.pack(sid,count,SHUTTER_SPEED[sid],b.FPS*b.SLOW)
    table.extension = 'EXTEND'
    table.label = 'Transverse transport'
    put(uv.outputs[0],table.inputs['Vector'])
    sides = new('ShaderNodeSeparateColor')
    put(table.outputs[0],sides.inputs[0])
    neg,pos = sides.outputs[:2]
    diff = math_node('SUBTRACT','Circumferential gradient',pos,neg)
    sweep = math_node('MULTIPLY_ADD','Fluid displacement',across,diff,neg)
    limit = shear_layer.LIMIT
    return math_node('MULTIPLY_ADD','Radial travel (m)',sweep,2*limit,-limit)


def mantle(sid):
    """Colour from the hot grids and the shared axial afterburn curve.

    Efficient combustion needs both heat and entrained air. Suppress excess
    light in the oxygen-poor central stream and cool off the dilute exterior.
    Use the advected flame and density fields to set the radiance. Fine
    folds transport the dilution boundary within that reaction zone.
    """
    m = s.exhaust_material('JET_EMIT_'+sid, kind='rim', stack=b.body(sid),
                           emission=POWER[sid], edge=(1.,.547 if sid=='S1' else .45,.001),
                           heart=(1.,.857 if sid=='S1' else .804,.008), t_lo=810., flame_gamma=1.54,
                           glow=0.)
    nt = m.node_tree
    put = nt.links.new
    def math_node(op, name, *args):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation, n.label = op, name
        for i,x in enumerate(args):
            if isinstance(x, (int,float)):
                n.inputs[i].default_value = x
            else:
                put(x, n.inputs[i])
        return n.outputs[0]

    def ease(label, x, a, b, c, d):
        n = nt.nodes.new('ShaderNodeMapRange')
        n.interpolation_type, n.label = 'SMOOTHSTEP', label
        for i,v in enumerate((a,b,c,d),1):
            n.inputs[i].default_value = v
        put(x, n.inputs[0])
        return n.outputs[0]

    def mul(label, a, b):
        return math_node('MULTIPLY',label,a,b)

    pv = next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME')
    out = next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    flame = next(n for n in nt.nodes if n.type=='ATTRIBUTE' and
                 n.attribute_name=='flame').outputs['Fac']
    r = next(n for n in nt.nodes if n.bl_idname=='ShaderNodeVectorMath' and
             n.operation=='LENGTH').outputs['Value']
    z = next(n for n in nt.nodes if n.type=='SEPXYZ').outputs['Z']

    # Allow the five lobes to join progressively, avoiding an abrupt jump
    # in diameter where the unresolved plume starts to replenish the flow.
    open_mid = s._interp(OPENING, b.time_at(sid,36))
    r_lip = s.SV_F1_RING + b.LIP_D*.5
    r_hot = b.LANCE_D*.5*open_mid
    target = ease('Pressure expansion', z, -27.,-4., r_hot-.52,r_lip-.24)
    offset = math_node('SUBTRACT','Mixing layer',r,target)
    offset = math_node('MULTIPLY_ADD','Entrainment',z,.008,offset)
    hot = ease('Rich centre',offset,-4.7,-1.45,.085,1.)
    # The resolved annulus starts thin. Let entrainment grow over
    # several diameters, across the first replenishment station at 10 m.
    span = ease('Penetration of air',z,-36.,-5.,2.26 if sid=='S1' else 1.74,.45)
    outer = math_node('SUBTRACT','Cold side of shear',offset,span)
    shift = entrainment(nt,sid,math_node,ease,flame,outer)
    local = math_node('MULTIPLY_ADD','Air entrainment',shift,-1.27,outer)
    cool = ease('Dilution',local,-2.1,-.48,1.,0.)
    # The outer folds cool as they separate from the white stream.
    thin = ease('Heat lost to ambient air',offset,.15,3.35,1.,.055)
    window = mul('Radial cooling',mul('Inner mixing',hot,thin),cool)
    throat = ease('Curtain',z,-b.DARK-1.23,-b.DARK+.29,1.,0.)
    start, end, strength = LIFT[sid]
    follow = ease('Emerging from turbine gas',z,-end,-start,1.,strength)
    throat = mul('Delayed combustion',throat,follow)
    # Flame is advected. An extra knee gives the coolest torn sheets a
    # chance to break up into pockets instead of a uniform soft halo.
    burn = ease('Quenching',flame,.32 if sid=='S1' else .29,.53,.004,1.)
    response = mul('Reacting gas',burn,mul('Lip falloff',window,throat))
    # Reacting pockets carry the bright edge. The cooler fuel-rich
    # side is less transparent, too.
    after = ease('Secondary combustion',flame,.52,.90,EDGE_GAIN[sid],1.)
    carbon = next(n for n in nt.nodes if n.type=='ATTRIBUTE' and
                  n.attribute_name=='density').outputs['Fac']
    if sid == 'S1':
        # At lower altitude a little of the cooler, torn soot is luminous
        # while it still borders the hot gas. Use the solver's smoke fraction
        # for this part of the edge, which is less correlated with flame.
        available = ease('Soot concentration',carbon,.046,.091,.02,1.)
        rich = ease('Fuel rich interior',carbon,.097,.136,1.,.03)
        eff = mul('Reburn zone',available,rich)
        coefficient = math_node('MULTIPLY_ADD','Reburn',eff,2.32,.46)
        after = mul('Flame and soot',after,coefficient)
    flux = mul('Mixing',response,after)
    radiance = mul('Rim radiance',flux,pv.inputs['Emission Strength'].links[0].from_socket)
    # Carbon mixed in the shear can still radiate between patches
    # of active combustion. Quench before the outer rolls.
    lo, hi, power = (.038,.094,.29) if sid=='S1' else (.080,.178,.14)
    particles = ease('Hot particles',carbon,lo,hi,0.,1.)
    heated = ease('Heated from within',local,-2.45,-1.22,1.,0.)
    ash = mul('Incandescent carbon',mul('Residual heat',particles,heated),
              mul('Hot skin',window,throat))
    ash = mul('Pressure loss',ash,nt.nodes['Afterburn'].outputs[0])
    radiance = math_node('MULTIPLY_ADD','Entrained carbon light',ash,power,radiance)
    e = nt.nodes.new('ShaderNodeEmission')
    put(pv.inputs['Emission Color'].links[0].from_socket,e.inputs[0])
    put(radiance,e.inputs[1])
    # Thin carbon-bearing gas preferentially attenuates the blue sky.
    # No plume of scattering smoke on this side of the cut.
    if EXTINCTION[sid]:
        ab = nt.nodes.new('ShaderNodeVolumeAbsorption')
        ab.inputs['Color'].default_value = (.96,.921,.002,1.)
        opacity = ease('Carbon',flame,.4,.9,(1.68 if sid=='S1' else 2.1)*EXTINCTION[sid],EXTINCTION[sid])
        sigma = mul('Blue extinction',mul('Burning soot',response,flame),opacity)
        sigma = math_node('MULTIPLY_ADD','Particle extinction',ash,.72*power,sigma)
        # Like CORE, omit optically negligible absorption. In Cycles,
        # near-zero extinction can leave a dark seam through a much
        # brighter overlapping emitter. Keep emission continuous.
        visible = math_node('GREATER_THAN','Finite extinction',sigma,.0003)
        put(mul('Resolved absorption',sigma,visible),ab.inputs['Density'])
        combine = nt.nodes.new('ShaderNodeAddShader')
        put(e.outputs[0],combine.inputs[0])
        put(ab.outputs[0],combine.inputs[1])
        e = combine
    put(e.outputs[0],out.inputs['Volume'])
    m.cycles.emission_sampling = 'NONE'
    m.cycles.volume_step_rate = 1.73 if DOMAINS[sid][2] else .92
    layout(m)
    return m


def layout(mat):
    """Leave only the active branch, arranged from grids to radiance."""
    nt = mat.node_tree
    sink = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    ranks = {}
    def visit(node, level):
        if ranks.get(node, -1) >= level:
            return
        ranks[node] = level
        for socket in node.inputs:
            for link in socket.links:
                visit(link.from_node, level+1)
    visit(sink, 0)
    for node in list(nt.nodes):
        if node not in ranks:
            nt.nodes.remove(node)
    for d in set(ranks.values()):
        column = [n for n in ranks if ranks[n] == d]
        for j, node in enumerate(column):
            node.location = (-250*d, (len(column)-1-2*j)*198.)
            node.width = 190.
            if node.type == 'ATTRIBUTE':
                node.label = 'VDB | '+node.attribute_name


def shutter(grid, sid):
    """One baked field per frame. Supply the shutter's fractional travel.

    gas keeps scalar grids only. Use mean edge convection for the fraction
    of a frame that the shutter sees. Each grid crosses its measured position
    exactly at its own frame. This adds no extra distance between frames.
    """
    f = int(grid.data['gas_file'].split('_')[-1].split('.')[0])
    # Centre row of this frame's strip in the packed transport table.
    grid.color = ((f-.5)/b.N[sid],0.,0.,1.)
    z = grid.location.z
    for df in (-1,0,1):
        grid.location.z = z - df*SHUTTER_SPEED[sid]/(b.FPS*b.SLOW)
        grid.keyframe_insert('location',index=2,frame=f+df)
    for curve in craft.curves(grid):
        if curve.data_path == 'location':
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
    grid.location.z = z


def opening(root, sid):
    """Register the field with CORE as static pressure falls over the take."""
    mat = root.children[0].data.materials[0]
    for n in mat.node_tree.nodes:
        if n.type == 'TEX_COORD' and n.object == b.body(sid):
            n.object = root
    w = s._interp(OPENING, b.time_at(sid,36))
    for f,t in b.samples(sid):
        q = s._interp(OPENING, t)/w
        root.scale = (q,q,1.)
        root.keyframe_insert(data_path='scale', frame=f)


def build():
    for sid in b.views(*DOMAINS):
        with b.package('JET', sid):
            root = shear(sid, mantle(sid))
            opening(root,sid)
            for grid in root.children:
                grid.visible_diffuse = grid.visible_glossy = False
                grid.visible_shadow = grid.visible_volume_scatter = False
                # Integration intervals tested on the overlapping volumes
                # at 4K. Only set the step on the mixing layer. The finer
                # fields at the lips keep their own integration rate.
                grid.data.render.step_size = 1.82 if sid == 'S1' else .75
                shutter(grid,sid)
