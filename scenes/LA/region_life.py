"""Cold air and the last hiss. Bakes at build time, keyed VDBs and glass at render.
Design values, in metres, apply to the two scene A clocks only.
"""
from pathlib import Path
from contextlib import contextmanager
import math
from math import pi, sin, cos, sqrt, exp
import random

import bpy
from mathutils import Vector, Matrix
import base
import shared as s
import gas

# Counts / controls for the next pass. Changing a shader never invalidates grids.
BLOW_SEED, SOCKET_SEED, BEAD_SEED = 107, 121, 390501
# local frame interval, speed, fraction condensed, slope, lateral cant
BLEEDS = (
    (-28, 17, 6.45, .56, -.27,  .026),
    ( 18, 39, 5.60, .48, -.19, -.053),
    ( 42, 61, 4.35, .40, -.25,  .058),
    ( 65, 91, 2.51, .26, -.30, -.082),
)
CARRIER_RES, BLEED_WARM = 166, 15
SHELTER = .435


# Pressure modulates the fraction of the simulated mist that scatters
# light. Abscissas are local emission frames (including warm handles).
# The strong pocket leaving at f46 rolls over the truss near A76.
BOIL = ((-82,.59),(-62,.27),(-47,.95),(-36,.29),(-23,1.46),
        (-10,.57),(1,1.09),(15,.115),(26,.018),(35,.049),(46,2.34),
        (52,1.84),(61,.236),(69,.069),(79,.56),(88,.285),(100,1.31),(113,.47))
# The smaller valve regulates independently. Its lull leads the LOX lull.
RELIEF = ((-82,.69),(-46,.18),(-31,1.06),(-15,.26),(-5,1.12),
          (6,.054),(23,.016),(29,.135),(34,.81),(41,1.17),
          (46,.46),(61,.198),(70,.211),(86,1.04),(97,.29),(113,.84))
MAIN_RES, MAIN_WARM = 136, 51
HIGH_RES, HIGH_WARM = 224, 54

# Separate, small stationary source on the checked skirt. Let the last
# exposed air unravel gently off the vacant receiver and go clear.
TRACE_PULSES = (
    (-29, 4, 1.92, -.13, .41),
    ( 10,25, 1.42, -.29, .30),
    ( 36,51,  .96, -.16, .25),
)
SOCKET_RES, WEDGE_RES = 187, 168

# A reduced domain for the film of air trapped at the mouth as the
# line settles. In the lee of the carrier, a fraction of the free wind.
SEEP_RES, SEEP_SEED = 112, 775

# Release frame, port index, radial offset in the lower quadrant (rad),
# position along the flange, wet diameter (mm), velocity added by the bleed.
# Staggered twins share a drainage line. A few thin necks split once more.
CONDENSATE = (
    ( 7.6, 1, -.133, .016, 5.6, .36),
    (15.9, 0,  .193, .005, 4.4, .14),
    (24.1, 1, -.026, .008, 6.5, .42),
    (25.6, 1, -.121, .017, 4.5, .58),
    (32.6, 2,  .309, .023, 5.3, .22),
    (43.8, 1,  .094, .006, 4.9, .41),
    (51.4, 1, -.179, .004, 6.7, .32),
    (53.8, 1, -.059, .003, 5.2, .51),
    (62.2, 0,  .164, .007, 6.1, .16),
    (70.6, 2, -.138, .006, 5.0, .09),
    (78.6, 1,  .187, .004, 6.9, .18),
    (80.4, 1,  .065, .007, 5.1, .23),
    (90.3, 0, -.201, .003, 5.8, .09),
    (98.8, 1, -.097, .003, 7.1, .12),
    # Small secondary beads on the high side of the same wet arcs.
    # The last ones are still draining as the shot ends.
    (64.9, 0,  .118, .003, 4.4, .29),
    (84.2, 2, -.172, .004, 6.3, .16),
    (94.8, 1, -.263, .005, 5.4, .23),
    (99.9, 1, -.031, .005, 4.2, .29),
    (103.8,0,  .064, .003, 6.4, .14),
    (106.6,1,  .191, .004, 6.1, .15),
)
SATELLITES = (2,6,10,12,13,15,16)
DROP_SIDES, DROP_LAT = 20, 14
DRAWN_NECKS = (6,8,10,11,12,13,15,16,17,18,19)

# Optics. Integrate weak angular deviations along the path from the hot
# far bank, about halfway along that path. No effect on any light source.
AIR_IOR = 1.00148
HEAT_ZONES = ((-49.,19.,.69),(-24.,10.,.84),(-8.,8.,.66),
              (6.,13.,.96),(36.,21.,.71))


def _kit(coll):
    k = s._Kit('LIFE_Air')
    k.collection = coll
    return k


def _args(coll):
    # Live copies from other packages can sit inside out/live/.
    here = Path(base.__file__).resolve().parent
    return dict(collection=coll, preview=False, cache=__import__('os').environ['C2V_SIMCACHE'])


def _cold(label, kind, gain, anisotropy, power):
    """Expose the thin outer filaments with a density response on the solved grid."""
    m = s.exhaust_material('LIFE_'+label, kind, density=gain, anisotropy=anisotropy,
                           color=(.963,.979,.998))
    nt = m.node_tree
    pv = next(n for n in nt.nodes if n.type == 'PRINCIPLED_VOLUME')
    # The kit reads the density grid explicitly. Avoid the default second multiply.
    pv.inputs['Density Attribute'].default_value = ''
    gain_node = pv.inputs['Density'].links[0].from_node
    sigma = nt.nodes.new('ShaderNodeMath')
    sigma.operation = 'POWER'
    sigma.label = 'Fraction of condensed water'
    sigma.inputs[1].default_value = power
    nt.links.new(gain_node.inputs[0].links[0].from_socket, sigma.inputs[0])
    nt.links.new(sigma.outputs[0], gain_node.inputs[0])
    return m


@contextmanager
def _sample_arm(sources):
    """Only evaluate the carrier's ancestors when gas samples 118 poses.
    This is a temporary dependency graph, sharing actual set animation.
    Leave all the generated volumes linked to the original LIFE collection.
    """
    sc=bpy.context.scene
    original_layer=bpy.context.view_layer
    camera=sc.camera
    temp=bpy.data.scenes.new('LIFE_Sample carrier')
    try:
        temp.render.fps=sc.render.fps
        temp.render.fps_base=sc.render.fps_base
        temp.cycles.volume_bounces=sc.cycles.volume_bounces
        for ob in sources:
            while ob and ob.name not in temp.objects:
                temp.collection.objects.link(ob)
                ob=ob.parent
        bpy.context.window.scene=temp
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        # Keep the evaluated graph alive until the last matrix is read.
        yield
    finally:
        bpy.context.window.scene=sc
        bpy.context.window.view_layer=original_layer
        bpy.data.scenes.remove(temp)
        sc.camera=camera
        sc.frame_set(sc.frame_current,subframe=sc.frame_subframe)


def _optical_depth(mat, keys):
    """Vary the condensed fraction in the line, keyed on the local clock."""
    pv=next(n for n in mat.node_tree.nodes if n.type=='PRINCIPLED_VOLUME')
    gain=pv.inputs['Density'].links[0].from_node.inputs[1]
    for f,value in keys:
        gain.default_value=value
        gain.keyframe_insert('default_value',frame=f)
    mat.node_tree.animation_data.action.name=mat.name+' discharge'


def _condensate_grid(flow, coll):
    """Bake the optical transition to the free wake into the fine solve.

    Only the first few diameters move with the port. Beyond that, mix
    down to the independent wind-driven Bleed grid. Keep original VDBs
    intact and pack just the visible water, with one step size in metres.
    """
    import os
    import numpy as np
    import openvdb
    key=flow['gas']['key']+'-LIFE-wet1'
    dst=Path(_args(coll)['cache'])/key
    dst.mkdir(parents=True,exist_ok=True)
    water=None
    for ob in flow.children:
        v=ob.data
        path=dst/v['gas_file']
        if not path.is_file():
            # Sample the local fade once. All grids share this origin.
            if water is None:
                dx=flow['gas']['dx']
                origin=np.array(ob.location)
                lo=np.floor((np.array([-.178,-.452,-.313])-origin)/dx).astype(int)
                hi=np.ceil((np.array([.178,.020,.12])-origin)/dx).astype(int)
                ijk=tuple(lo.tolist())
                axes=np.ogrid[lo[0]:hi[0],lo[1]:hi[1],lo[2]:hi[2]]
                x,y,z=[(u*dx+p).astype(np.float32) for u,p in zip(axes,origin)]
                reach=np.sqrt((x*2.45)**2+y**2+(z*1.52)**2)
                def smooth(u):
                    u=np.clip(u,0.,1.)
                    return u*u*(3.-2.*u)
                mix=1.-smooth((reach-.085)/.343)
                mix*=smooth((.012-y)/.028)
                mix*=smooth((.107-z)/.078)
                water=np.empty(hi-lo,np.float32)
            src=openvdb.read(bpy.path.abspath(v.filepath),'density')
            src.copyToArray(water,ijk=ijk)
            # The dilute edge in the hot air no longer carries droplets.
            np.maximum(water-.010,0.,out=water)
            water*=np.sqrt(water)*1.97*mix
            water[water<.002]=0.
            grid=openvdb.FloatGrid()
            grid.copyFromArray(water,ijk=ijk)
            grid.gridClass=openvdb.GridClass.FOG_VOLUME
            grid.transform=openvdb.createLinearTransform(voxelSize=dx)
            grid.name='density'
            grid.saveFloatAsHalf=True
            grid.prune()
            tmp=path.with_suffix('.%d.tmp'%os.getpid())
            openvdb.write(str(tmp),grids=[grid])
            tmp.replace(path)
        v.filepath=str(path)
        v['gas_key']=key
        v.render.step_size=.015
    mb=sum(Path(ob.data.filepath).stat().st_size for ob in flow.children)/1e6
    flow['visible_water_mb']=mb
    print('LIFE_Throat visible water %.2f MB after mixing into the free wake'%mb)


# Near the throat the material moves with the bore. This inset solve
# covers the first few diameters while the long one handles separated air.
# Local coordinates, metres. The clear hole is .084 m wide. Drainage
# collects along its lower edge, shifting the final trickle down and off axis.
THROAT = (
    # first, last, lateral, z, width, height, speed, cant, drop, moisture, rise
    (-13, 19, -.004,-.008, .056,.049, 3.95, .069,-.211,.248,.23),
    ( 16, 40,  .007,-.012, .053,.040, 3.41,-.127,-.208,.190,.16),
    ( 40, 63, -.008,-.014, .051,.039, 3.06, .134,-.312,.223,.24),
    ( 61, 89,  .009,-.018, .043,.034, 2.38, .123,-.474,.180,.31),
    ( 84,109, -.007,-.024, .034,.026, 1.54,-.272,-.542,.151,.32),
    # Momentary asymmetry across the strainer as the pressure falls.
    (  7, 16,  .019,-.009, .025,.025, 2.74, .318,-.095,.126,.17),
    ( 33, 49, -.018,-.018, .026,.024, 2.11,-.254,-.496,.113,.19),
    ( 68, 87, -.018,-.014, .028,.025, 1.63,-.202,-.374,.129,.28),
    ( 94,104,  .009,-.018, .027,.024, 1.33, .194,-.826,.094,.15),
)


def _throat_grid(coll, shot, mat):
    jets = []
    for a,b,x,z,w,h,speed,cant,fall,fraction,rise in THROAT:
        inlet = gas.opening((x,base.FACE_Y-.002,z), (w,h), speed, (cant,-1.,fall),
                            heat=-.39, smoke=fraction, spread=.375, core=1.10,
                            start=a,stop=b,ramp=rise)
        inlet['shape']='disc'
        jets.append(inlet)
    return gas.simulate('LIFE_Throat', ((-.264,-.68,-.391),(.256,.107,.17)),
                        jets,frames=shot['frames'],warm=9,slow=shot['slow'],res=101,detail=1,
                        threads=8,seed=629,floor=False,buoyancy=.78,swirl=.82,fade=.165,
                        look=mat,**_args(coll))


def throat(coll,shot):
    """Resolve the narrow, wet air stream coming through the strainer."""
    carrier=base.lut('Carrier2')
    look=_cold('Air through strainer', 'relief', 19.,.11,1.0)
    _optical_depth(look, ((-3,19.1),(13,18.3),(30,22.6),(48,29.5),(55,30.0),
                          (71,29.8),(82,26.1),(94,35.3),(103,43.4)))
    flow=_throat_grid(coll,shot,look)
    flow.parent=carrier
    _condensate_grid(flow,coll)
    return flow


def carrier_bleed(coll, shot):
    k = _kit(coll)
    carrier = base.lut('Carrier2')
    # Work in the frame of the moving air. A constant translation, never
    # a rotation with the returning arm. This leaves shed plumes in the
    # wind and fits almost twice as many voxels across the centre port.
    import craft
    start = shot['frames'][0]-BLEED_WARM
    air = k.empty('Local wind')
    for i, v in enumerate(base.WIND):
        if v:
            craft.drift(air,'location',i,SHELTER*v/(base.FPS*shot['slow']),frame=start)
    feeds = []
    for i,(start, stop, speed, amount, down, side) in enumerate(BLEEDS):
        at = k.empty('Cold outlet %d' % (i+1), (0,base.FACE_Y-.004,-.028), parent=carrier)
        at.empty_display_size = .032
        feed = gas.opening(at, (.159,.147), speed, (side,-1.,down),
                           heat=-.65, smoke=amount, spread=.28, start=start, stop=stop,
                           ramp=(.145,.245,.178,.31)[i], inherit=.82, core=1.68)
        feed['shape'] = 'disc'
        feeds.append(feed)
    look = _cold('Conditioned air', 'relief', 1.1, .25, 2.19)
    _optical_depth(look, ((-1,.69),(13,.373),(20,.70),(28,1.26),(34,1.47),
                          (43,2.45),(52,4.15),(65,3.98),(76,2.78),(85,2.59),
                          (98,1.31),(104,1.09)))
    with _sample_arm([air]+[f['at'] for f in feeds]):
        field=gas.simulate('LIFE_Bleed', ((-10.65,4.85,38.52),(-3.0,11.83,42.45)), feeds,
             frames=shot['frames'], slow=shot['slow'], warm=BLEED_WARM, res=CARRIER_RES, detail=1, threads=8,
             floor=False, buoyancy=.88, swirl=.78, fade=.75, follow=air,
             seed=BLOW_SEED, look=look, **_args(coll))
    # The secondary flow has its fine structure from the solve. March
    # it at a longer interval than the small, optically denser bore.
    for ob in field.children:
        ob.data.render.step_size=.040
    # Keep the existing correction for three-cell vertical spread.
    field.scale.z=.45
    field.location.z=(base.RECEIVERS[1][2]-.028)*(1.-field.scale.z)
    return field


def socket_trace(coll, shot):
    x,y,z = base.RECEIVERS[1]
    streams = []
    for start,stop,speed,down,smoke in TRACE_PULSES:
        feed = gas.opening((x,y+.041,z-.019),(.145,.153),speed,(-.07,1.,down),
                           heat=-.58, smoke=smoke, ramp=.212, start=start, stop=stop,
                           spread=.39)
        feed['shape'] = 'disc'
        streams.append(feed)
    look = _cold('Vacant seal','relief',8.9,.29,1.05)
    return gas.simulate('LIFE_Socket', ((-1.7,y-.46,z-1.96),(1.32,y+4.35,z+1.08)),
             streams,frames=shot['frames'],slow=shot['slow'],warm=18,res=SOCKET_RES,
             seed=SOCKET_SEED,floor=False,swirl=.78,buoyancy=.6,fade=.67,
             wind=tuple(.22*v for v in base.WIND),look=look,**_args(coll))


def deflector(coll, shot):
    """34 spray heads, below the launcher and out of shot. Dry air above."""
    root=s.flow_solids('LIFE_Trench')
    # Give the bake the dark wedge and the two sidewalls. The launcher
    # lips are wholly above this domain, so keep them out of the solve.
    wet = sorted(root.children,key=lambda ob:ob.name)
    for ob in [root]+wet:
        if coll not in ob.users_collection:
            coll.objects.link(ob)
        for c in list(ob.users_collection):
            if c != coll:
                c.objects.unlink(ob)
        ob.hide_set(True)
    inside = [ob for ob in wet if '.Wall' in ob.name or '.Black wedge' in ob.name]
    first = math.floor(base.frame_at(base.DEFLECTOR_ON))-1
    return s.launch_gas('LIFE_Quench', kind='deflector', T=base.time_at(first),
                         frames=(first,shot['frames'][1]),slow=shot['slow'],
                         res=WEDGE_RES,warm=0,obstacles=inside,**_args(coll))


def _lagged(mat, origins, curve, slow, relief=False):
    """Thin and thicken packets only where the vorticity solve put them.

    Estimate age along the jet from its speed at the port, then take
    longer to cover each metre as the gas mixes and crosses the arms.
    """
    nt=mat.node_tree
    N,L=nt.nodes.new,nt.links.new
    pv=next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME')
    def mathnode(op,a,b):
        n=N('ShaderNodeMath')
        n.operation=op
        for i,val in enumerate((a,b)):
            if isinstance(val,(int,float)):
                n.inputs[i].default_value=val
            else:
                L(val,n.inputs[i])
        return n.outputs[0]
    xyz=N('ShaderNodeNewGeometry').outputs['Position']
    distance=None
    for origin in origins:
        d=N('ShaderNodeVectorMath')
        d.operation='DISTANCE'
        L(xyz,d.inputs[0])
        d.inputs[1].default_value=origin
        u=d.outputs['Value']
        distance=u if distance is None else mathnode('MINIMUM',distance,u)
    delay=mathnode('ADD', .144 if relief else .062,
                   mathnode('MULTIPLY',distance,.015 if relief else .0076))
    frames=mathnode('MULTIPLY',mathnode('MULTIPLY',distance,delay), base.FPS*slow)
    t=N('ShaderNodeValue')
    t.label='Release clock'
    t.outputs[0].default_value=1.
    import craft
    craft.drift(t.outputs[0],'default_value',None,1.)
    nt.animation_data.action.name=mat.name+' pressure'
    # Different streamlines feed the roll at different times. Offset the
    # pressure wave by a few frames, in the frame of the outside wind.
    travel=N('ShaderNodeVectorMath')
    travel.operation='ADD'
    L(xyz,travel.inputs[0])
    for i,v in enumerate(base.WIND):
        if v:
            craft.drift(travel.inputs[1],'default_value',i,-v/(base.FPS*slow))
    eddy=N('ShaderNodeTexNoise')
    eddy.label='Mixing time in the lee of the steel'
    L(travel.outputs[0],eddy.inputs['Vector'])
    eddy.inputs['Scale'].default_value=.65 if relief else .36
    eddy.inputs['Detail'].default_value=1.5
    eddy.inputs['Roughness'].default_value=.57
    jitter=mathnode('SUBTRACT',eddy.outputs[0],.5)
    dispersion=mathnode('MINIMUM',frames,36.)
    frames=mathnode('ADD',frames,mathnode('MULTIPLY',dispersion,jitter))
    birth=mathnode('SUBTRACT',t.outputs[0],frames)
    a,b=curve[0][0],curve[-1][0]
    phase=mathnode('MULTIPLY',mathnode('SUBTRACT',birth,a),1./(b-a))
    r=N('ShaderNodeValToRGB')
    r.label='Condensed fraction at emission'
    ramp=r.color_ramp
    ramp.interpolation='EASE'
    ramp.elements.remove(ramp.elements[1])
    for i,(f,p) in enumerate(curve):
        e=ramp.elements.new((f-a)/(b-a)) if i else ramp.elements[0]
        e.color=(p,p,p,1.)
    L(phase,r.inputs[0])
    gain=r.outputs['Color']
    # Fade the very dilute trailing edge as it mixes with unsaturated
    # air, so late scraps cannot meet a hard boundary of the VDB.
    axes=N('ShaderNodeSeparateXYZ')
    L(xyz,axes.inputs[0])
    def mixout(direction, full, gone):
        m=N('ShaderNodeMapRange')
        m.interpolation_type='SMOOTHSTEP'
        L(direction,m.inputs[0])
        m.inputs[1].default_value=full
        m.inputs[2].default_value=gone
        m.inputs[3].default_value=1.
        m.inputs[4].default_value=0.
        return m.outputs[0]
    x,y=axes.outputs[0],axes.outputs[1]
    if relief:
        tail=mixout(y,15.1,19.72)
    else:
        span=mathnode('MAXIMUM',x, mathnode('MULTIPLY',x,-1.))
        tail=mathnode('MULTIPLY',mixout(y,22.9,27.1),mixout(span,18.1,20.95))
    gain=mathnode('MULTIPLY',gain,tail)
    sig=pv.inputs['Density']
    L(mathnode('MULTIPLY',sig.links[0].from_socket,gain),sig)
    return mat


def _baffles(coll, upper=False):
    """Closed aerodynamic envelopes on the fixed S1 set. The hollow parts
    of the tower stay open. Use real hoistway and swing-arm datums."""
    k=_kit(coll)
    x,y=base.TOWER_XY
    q=base.TOWER_HALF
    arm=6 if upper else 1
    hinge=Vector(base.HINGES[arm])
    shoe=Vector(base.RECEIVERS[arm])
    center=(hinge+shoe)*.5-Vector((0,0,1.22))
    yaw=-math.atan2(hinge.x,hinge.y-shoe.y)
    if upper:
        solids=[k.cyl('Upper skin',(0,0,82.),s.SV_PORTS[7][1]-.20,11.,None,None,n=48)]
    else:
        solids=[k.cyl('LOX tank',(0,0,35.),base.RADIUS,24.,None,None,n=56),
                k.box('Lift shaft',(x,y+1.62,35.),(4.83,3.68,24.),None,None)]
        for d in (-1,1):
            solids.append(k.box('Column',(d*q,y-q,39.),(.86,.86,14.),None,None))
        level=min(base.LEVELS,key=lambda h:abs(h-base.VENTS[0][2]))
        solids.append(k.box('Edge girder',(0,y-q,level-.34),(2*q,.88,.86),None,None))
    solids.append(k.box('Walkway',center,(1.86,(hinge-shoe).length,.49 if upper else .88),
                        None,None,rot=(0,0,yaw)))
    for ob in solids:
        ob.hide_render=True
        ob.display_type='WIRE'
        ob.hide_set(True)
    return solids


def boiloff(coll, shot):
    look=_lagged(_cold('LOX','vent',1.14,.16,1.47),base.VENTS,BOIL,shot['slow'])
    return s.launch_gas('LIFE_Vent',kind='vent',warm=MAIN_WARM,res=MAIN_RES,
            box=((-21.9,-6.2,26.),(21.1,27.4,45.6)),detail=1,threads=8,
            obstacles=_baffles(coll),swirl=.85,buoyancy=1.09,fade=2.36,
            look=look,**shot,**_args(coll))


def relief(coll, shot):
    look=_lagged(_cold('Relief','relief',6.35,.22,.90),
                 ((.61,3.72,83.72),),RELIEF,shot['slow'],True)
    return s.launch_gas('LIFE_Relief',kind='relief',warm=HIGH_WARM,res=HIGH_RES,
            box=((-2.,1.25,78.),(9.85,20.,87.)),obstacles=_baffles(coll,True),
            swirl=.86,buoyancy=.76,fade=1.54,look=look,**shot,**_args(coll))


def gasket(coll, shot):
    """Last, cooler seep from the lower lip as Carrier2 comes to rest."""
    k=_kit(coll)
    port=k.empty('Lip of centre bore',(.008,base.FACE_Y-.006,-.059),
                 parent=base.lut('Carrier2'))
    port.empty_display_size=.017
    feed=gas.opening(port,(.051,.049),2.35,(-.06,-1.,-.73),smoke=.33,
                     spread=.31,heat=-.49,ramp=.239,start=84,stop=100,inherit=1.)
    feed['shape']='disc'
    look=_cold('Weep','relief',10.4,.245,1.19)
    with _sample_arm([port]):
        return gas.simulate('LIFE_Lip',((-9.03,14.97,40.25),(-7.66,16.07,41.33)),[feed],
                    frames=(82,shot['frames'][1]),slow=shot['slow'],res=SEEP_RES,
                    floor=False,buoyancy=1.28,fade=.48,swirl=.77,threads=8,
                    wind=tuple(.075*u for u in base.WIND),seed=SEEP_SEED,look=look,**_args(coll))


def _smooth(x):
    x = min(1.,max(0.,x))
    return x*x*(3.-2.*x)


def _lens(k, water, tiny=False):
    """Pendulous capillary profile, the narrow neck pointing up at the rim."""
    n, steps = (12,9) if tiny else (DROP_SIDES,DROP_LAT)
    vert = [(0,0,-1.)]
    faces = []
    for j in range(1,steps):
        u = pi*j/steps
        h = -cos(u)
        w = sin(u)*(1.-.066*h)
        for t in range(n):
            a = 2*pi*t/n
            vert.append((w*cos(a),w*sin(a),h))
            q, r = 1+(j-1)*n+t, 1+(j-1)*n+(t+1)%n
            if j==1:
                faces.append((0,r,q))
            else:
                faces.append((q-n,r-n,r,q))
            if j==steps-1:
                faces.append((q,r,1+(steps-1)*n))
    vert.append((0,0,1.))
    return k._geo('Capillary satellite' if tiny else 'Condensate', vert, faces, water, True)


def _port_pos(shot, frame, local):
    """Sample the same hinge and piston as Carrier2, even between frames."""
    t = shot['T']+(frame-shot['frames'][0])/(base.FPS*shot['slow'])
    p,yaw = base.carrier_pose(t)
    return Vector(p) + Matrix.Rotation(yaw,3,'Z') @ Vector(local)


def _draw_out(ob, when, arc):
    """A narrowing meniscus before detachment, then a nearly round bead.
    Use a keyed neck for the drops resolved near the lens."""
    ob.data=ob.data.copy()
    ob.data.name=ob.name+' skin'
    ob.shape_key_add(name='LIFE_Free')
    sk=ob.shape_key_add(name='LIFE_Neck')
    ob.data.shape_keys.name=ob.name+' ligament'
    for v in sk.data:
        u=v.co.z
        t = _smooth((u+.14)/1.06)
        # Displace liquid back toward the bulb. Leave the high point of
        # the wetting neck bedded into the lower edge of the flange.
        factor=1.074 - .625*t
        v.co.x = v.co.x*factor - (1.-u*u)*arc*.72
        v.co.y = v.co.y*factor + (1.-u*u)*.12
    for rel, amt in ((-3.45,0.),(-1.44,.22),(-.08,1.),(.34,.67),(.88,0.)):
        sk.value=amt
        sk.keyframe_insert('value',frame=when+rel)
    ob.data.shape_keys.animation_data.action.name=ob.name+' separation'


def _drop(k, meshes, shot, index, rng, satellite=False):
    when, port, arc, depth, mm, push = CONDENSATE[index]
    radius = .0005*mm
    sub = rng.uniform(.30,.47)
    slip = rng.uniform(-.045,.052)
    elongation = rng.uniform(2.05,2.87)
    # The sub-millimetre seating tolerance lets the meniscus wet the rim.
    u = base.PLUG_X[port]
    R = base.FLANGE_R
    x, z = u + R*sin(arc), -R*cos(arc)+.00075
    offset = Vector((x, depth, z))
    if satellite:
        # Pinch off at the top just after release, between the following tip
        # and the metal. Use the parent's drainage line and initial velocity.
        when += .24
        radius *= sub
        push *= .49
    fps = base.FPS*shot['slow']
    tag = ('Pinch' if satellite else 'Bead')+' %02d' % (index+1)
    ob = k._obj(tag, meshes[int(satellite)],(0.,0.,0.),(0.,0.,0.),None)
    if index in DRAWN_NECKS and not satellite:
        _draw_out(ob,when,arc)
    ob['release_T'] = shot['T'] + (when-shot['frames'][0])/fps
    ob['wet_diameter_mm'] = 2000*radius
    ob['port'] = port
    # Relative speed includes hinge rotation away from the contact shoulder.
    yaw = base.carrier_pose(ob['release_T'])[1]
    rotor = Matrix.Rotation(yaw,3,'Z')
    v = (_port_pos(shot,when+.12,offset)-_port_pos(shot,when-.12,offset))*(fps/.24)
    v += rotor @ Vector((slip,-push,-.050 if satellite else -.177))
    drag = .24 * sqrt(.0028/radius)
    far_v = Vector(base.WIND)*.47 + Vector((0.,0.,-9.80665/drag))
    anchor = _port_pos(shot,when,offset)
    stretch = elongation if not satellite else 1.36
    axis = rng.uniform(.954,1.084)
    start = anchor - Vector((0,0,radius*stretch))
    def key(f, position, sc, aspect):
        transverse = sc/sqrt(aspect)
        ob.location = position
        ob.scale = (axis*transverse, transverse/axis, sc*aspect)
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('scale',frame=f)
    # Cushion, swell, draw out. The bead has been travelling with the arm.
    length = .38 if satellite else rng.uniform(10.7,18.8)
    steps = 3 if satellite else math.ceil(length*2.)
    for j in range(steps):
        u = j/steps
        f = when-length*(1-u)
        r = radius*max(.0001, _smooth(u)**.58)
        a = .72+(stretch-.72)*_smooth(u**3.85)
        p = _port_pos(shot,f,offset)
        p.z -= r*(a-.31*(1-u))
        key(f,p,r,a)
    # Exact gravity and linear drag trajectory, keyed through the shutter.
    # The ligament recoils on release. Preserve droplet volume as it relaxes.
    end = max(when + 1., min(shot['frames'][1]+2.,when+fps*1.31))
    for j in range(1+math.ceil((end-when)*3)):
        f = when+j/3.
        dt = (f-when)/fps
        p = start + far_v*dt + (v-far_v)*(-math.expm1(-drag*dt)/drag)
        shape = 1. + (stretch-1.)*exp(-dt*58.) - .13*math.exp(-((dt-.039)/.021)**2)
        shape -= min(.18,.34*dt)
        # The field of view ends several metres before the track does.
        key(f,p,radius*max(.0001,1.-_smooth((dt-1.22)/.09)),shape)
    return ob


def beads(coll, shot):
    k = _kit(coll)
    m = k.mat('Water','F5FAFF',rough=.022)
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Transmission Weight'].default_value = .81
    p.inputs['Specular IOR Level'].default_value = .62
    p.inputs['IOR'].default_value = 1.333
    meshes = (_lens(k,m),_lens(k,m,True))
    for i in range(len(CONDENSATE)):
        _drop(k,meshes,shot,i,random.Random(BEAD_SEED+i))
        if i in SATELLITES:
            _drop(k,meshes,shot,i,random.Random(BEAD_SEED+i),True)


def heat(coll, shot):
    import craft
    eye = Vector(base.MOUNTS['S1'])
    n = Vector((eye.x,eye.y,0.)).normalized()
    along = Vector((-n.y,n.x,0.))
    middle = Vector((*base.shore(sum(base.BANK_R)*.5,-43.), base.GRADE))
    reach = (eye-middle).dot(n)*.457
    origin = eye-n*reach
    verts = [origin+along*d+Vector((0,0,z)) for d,z in
             ((-83.,-4.1),(83.,-4.1),(83.,1.75),(-83.,1.75))]
    m = bpy.data.materials.new('LIFE_Refractive gradient')
    m.use_nodes=True
    nt=m.node_tree
    nt.nodes.clear()
    N,L=nt.nodes.new,nt.links.new
    def connect(x,sock):
        if isinstance(x,(tuple,float,int)):
            sock.default_value=x
        else:
            L(x,sock)
    def vec(op,a,b=None):
        v=N('ShaderNodeVectorMath')
        v.operation=op
        connect(a,v.inputs[0])
        if b is not None:
            connect(b,v.inputs[3 if op=='SCALE' else 1])
        return v.outputs[1 if op in ('DOT_PRODUCT','LENGTH') else 0]
    def scalar(op,a,b):
        v=N('ShaderNodeMath')
        v.operation=op
        connect(a,v.inputs[0])
        connect(b,v.inputs[1])
        return v.outputs[0]
    def fade(x,a,b):
        v=N('ShaderNodeMapRange')
        v.interpolation_type='SMOOTHSTEP'
        L(x,v.inputs[0])
        v.inputs[1].default_value=a
        v.inputs[2].default_value=b
        return v.outputs[0]
    geo=N('ShaderNodeNewGeometry')
    incoming = geo.outputs['Incoming']
    pos = vec('SUBTRACT',geo.outputs['Position'],tuple(origin))
    # Five uneven banks of heat, fixed to the land. Two sizes of eddy have
    # distinct inclinations and ripple speeds as the base of the air lifts.
    d=vec('DOT_PRODUCT',pos,tuple(along))
    amp=.20
    for c,width,strength in HEAT_ZONES:
        offset=scalar('SUBTRACT',d,c)
        weight=fade(scalar('MULTIPLY',offset,offset),width**2,0.)
        amp=scalar('MAXIMUM',amp,scalar('MULTIPLY',weight,strength))
    def cells(scale, speed, climb, turnover):
        a=N('ShaderNodeVectorMath')
        a.operation='ADD'
        L(pos,a.inputs[0])
        fps=base.FPS*shot['slow']
        for i,v in enumerate((base.WIND[0]*speed,base.WIND[1]*speed,climb)):
            craft.drift(a.inputs[1],'default_value',i,-v/fps)
        q=N('ShaderNodeTexNoise')
        q.noise_dimensions='4D'
        q.inputs['Scale'].default_value=scale
        q.inputs['Detail'].default_value=1.55
        q.inputs['Roughness'].default_value=.54
        craft.drift(q.inputs['W'],'default_value',None,turnover/fps)
        L(vec('MULTIPLY',a.outputs[0],(1.,1.,.69)),q.inputs['Vector'])
        return vec('SUBTRACT',q.outputs['Color'],(.5,.5,.5))
    slopes = vec('ADD',cells(2.58,.156,.21,.42),vec('SCALE',cells(6.9,.093,.13,.24),.44))
    # S1 looks almost level from 1.15 m over water. Incoming elevation
    # is negative on the taller scrub and positive on its wet roots.
    # The lower limit is above the quiet water. Cut before the sky rays.
    el = vec('DOT_PRODUCT',incoming,(0.,0.,1.))
    window = scalar('MULTIPLY',fade(el,-.0074,-.0021),fade(el,.0104,.0071))
    amplitude = scalar('MULTIPLY',window,amp)
    disturb = vec('SCALE',vec('MULTIPLY',slopes,(.46,.46,.92)),amplitude)
    ref=N('ShaderNodeBsdfRefraction')
    ref.inputs['Color'].default_value=(1.,1.,1.,1.)
    ref.inputs['Roughness'].default_value=0.
    ref.inputs['IOR'].default_value=AIR_IOR
    L(vec('NORMALIZE',vec('ADD',incoming,disturb)),ref.inputs['Normal'])
    mix=N('ShaderNodeMixShader')
    L(window,mix.inputs[0])
    L(N('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
    L(ref.outputs[0],mix.inputs[2])
    L(mix.outputs[0],N('ShaderNodeOutputMaterial').inputs['Surface'])
    nt.animation_data.action.name='LIFE_Bank convection'
    ob = _kit(coll).mesh('Bank shimmer',verts,[(0,1,2,3)],m,None)
    for key in ('shadow','diffuse','glossy','transmission','volume_scatter'):
        setattr(ob,'visible_'+key,False)
    ob.display_type='WIRE'
    return ob


def build():
    """Build only the flows visible on this side of the cut."""
    coll = base.collection('LIFE')
    shot=base.shot_args()
    if base.shot_id()=='S1':
        boiloff(coll, shot)
        relief(coll, shot)
        heat(coll, shot)
    else:
        carrier_bleed(coll, shot)
        throat(coll,shot)
        gasket(coll, shot)
        socket_trace(coll, shot)
        deflector(coll, shot)
        beads(coll, shot)
