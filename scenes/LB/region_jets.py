"""B · F-1 free jets from the lip plane to the deflector.

All five streams interact in a single collision domain. The six supersonic
components from shared are embedded in that flow at mainstage. No lights.
"""
from contextlib import contextmanager

import bpy
import base
import shared as s
from region_jets_film import Film

SEED = 506197
ENGINES = tuple(range(1, 6))
# kind, divisions, swirl, fraction of outside wind reaching the well
DETAIL = {'S2': ('close', 86, .68, .36),
          'S3': ('jet',   54, .62, .22),
          'S4': ('jet',   44, .57, .16),
          'S5': ('close', 84, .57, .0),
          'S6': ('close', 70, .57, .0)}
EXTENT = base.RIM + .77
STEADY_SECONDS = 3.0


def jets_material(kind):
    opt = dict(edge=(1.,.17,.009), heart=(1.,.78,.27))
    if kind=='close':
        # The annular heat calculation supplies the very faint cold-soot
        # term directly. Skip the redundant temperature-grid lookup, which
        # is also absent during ignition on the refined grid.
        opt.update(glow=0.)
    if base.SID == 'S2':
        opt.update(emission=1.83, density=1.65, flame_density=.23,
                   t_lo=1040., edge=(1.,.054,.003), heart=(1.,.19,.009))
    mat = s.exhaust_material('JETS_EMIT_Turbine',kind,stack=base.STACK,**opt)
    film = Film(mat)
    if base.SID=='S2':
        film.ignition()
    elif base.SID in ('S5','S6'):
        film.turbine()
    else:
        film.exterior()
    film.handover()
    if base.SID in ("S2","S5","S6"):
        film.black_soot()
    film.arrange()
    return mat


@contextmanager
def flow_stage():
    """Step only the shared animated roots during gas._matrices.

    Full set evaluation for each preroll frame would also resample every
    piece of ice, service cable and unrelated VDB. Use the same objects in a
    temporary scene. The visible grids are linked into the JETS collection.
    """
    main = bpy.context.scene
    frame = main.frame_current, main.frame_subframe
    sim = bpy.data.scenes.new("JETS_Integrate")
    sim.render.fps, sim.render.fps_base = main.render.fps, main.render.fps_base
    sim.collection.children.link(bpy.data.collections['BASE_RIG'])
    try:
        with bpy.context.temp_override(scene=sim,view_layer=sim.view_layers[0]):
            yield
    finally:
        bpy.data.scenes.remove(sim)
        main.frame_set(frame[0],subframe=frame[1])


def well(c):
    kind, res, swirl, wind = DETAIL[base.SID]
    # Leave an extra 1.28 m below the apex to solve impingement. Open
    # outflow below the wedge hands off to CHANNEL through the north/south cuts.
    box = ((-EXTENT,-EXTENT,base.APRON_Z-1.28), (EXTENT,EXTENT,3.8))
    a = int(base.frame_at(min(base.GLOW)))-2 if base.SID=='S2' else 0
    clock = base.window(a,base.N+1)
    if base.SID=='S5':
        # At 180 fps we measured the initial envelope only reaching
        # 9.5 m with the standard preroll. Start before main thrust rise.
        clock['warm'] = round(STEADY_SECONDS*base.RATE)
    if base.SID=='S2':
        # The solver integrates a two-frame delay from inflow to the first
        # visible density at this resolution. Keep onset at GLOW, including
        # the fractional offsets. Only the fluid integrator sees this lead.
        clock['T'] += 2/base.RATE
    root = s.launch_gas('JETS_'+base.SID,kind=kind,box=box,res=res,
                         stack=base.STACK,obstacles=base.SOLIDS,
                         look=jets_material(kind),seed=SEED,collection=c,
                         wind=tuple(wind*x for x in base.WIND),swirl=swirl,
                         threads=8, floor=False, detail=int(base.SID=='S2'), **clock)
    if base.SID=='S2':
        first=round(base.frame_at(min(base.GLOW)))
        for ob in list(root.children):
            if int(ob.name.rsplit('_',1)[1]) < first:
                grid=ob.data
                bpy.data.objects.remove(ob,do_unlink=True)
                if not grid.users: bpy.data.volumes.remove(grid)
    return root


def handoff(o):
    """End the free-jet emission at the handover to the impinging sheet.

    The shared Lip meshes extend 11.8 m from their luminous onset. During
    B the tips would otherwise reach the duct gas behind the wedge.
    """
    nt = o.data.materials[0].node_tree
    position = nt.nodes.new('ShaderNodeNewGeometry')
    height = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(position.outputs['Position'],height.inputs[0])
    ramp = nt.nodes.new('ShaderNodeMapRange')
    ramp.interpolation_type = 'SMOOTHERSTEP'
    ramp.label = 'Handover to CHANNEL'
    nt.links.new(height.outputs[2],ramp.inputs[0])
    ramp.inputs[1].default_value = base.APRON_Z
    ramp.inputs[2].default_value = base.APRON_Z+.71
    power = nt.nodes['Thrust'].inputs[0]
    fade = nt.nodes.new('ShaderNodeMath')
    fade.operation = 'MULTIPLY'
    nt.links.new(power.links[0].from_socket,fade.inputs[0])
    nt.links.new(ramp.outputs[0],fade.inputs[1])
    nt.links.new(fade.outputs[0],power)


def hearts():
    h = s.f1_core('JETS_Hot',stack=base.STACK,T=base.T0,slow=base.SLOW)
    for f,t in base.samples():
        s.set_f1_core(h,t,f)
    for i in ENGINES:
        handoff(h['Lip'+str(i)])
    for o in h.children:
        o.data.materials[0].name = 'JETS_EMIT_'+o.name.split('.')[-1]
    # The free-flight plume is never luminous on the pad.
    h['Lance'].hide_render=True
    if base.SID=='S2':
        for o in h.children:
            o.hide_render=True
    base.collect(h,'JETS')
    return h


def build():
    c = base.package('JETS')
    if base.SID not in DETAIL:
        return
    with flow_stage():
        well(c)
    hearts()
