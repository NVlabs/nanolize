"""C • LC-39A. Quenching water, flash steam, and wet exhaust between the mouths.
All dimensions in the common pad space. Local time comes only from base.
"""
from math import pi, sin, cos, radians
import random
import bpy
from mathutils import Vector
import base as b
import shared as s

SEED = 39506
HEADS = b.NOZZLES
DECK = b.DECK_Z
ON = b.WATER_T
BEAD_RATE = 12
VALVE_COMMAND = 13.  # S1. 50 ms valve travel to T+2 = f15.4 at 48 fps.
STEAM_BOX = {'S1': ((-21., -15., -1.4), (17., 19., 14.5)),
             'S4': ((-53., -58., -13.), (53., 72., 41.))}
STEAM_RES = {'S1': 212, 'S4': 168}
LIP_DIST = b.LINER+.52
SECTORS = 12
WARM_S4 = 58
WEDGE_RES, CHANNEL_RES = 166, 177

def baffles():
    """Closed solver hulls over the webs, pads and lower mast bodies.
    The large permanent obstacles include the liner, stage and wedge.
    """
    k = s._Kit('SPRAY_Shadow')
    solids = []
    def block(pt,size,a):
        ob = k.box('Effector',pt,size,None,None,rot=(0,0,a))
        ob.hide_render = True
        ob.display_type = 'WIRE'
        solids.append(ob)
    for i in range(4):
        a = i*pi/2
        for r,z,w,d,h in [(8.2,.19,*b.CASTING,.38),(7.85,.98,1.95,1.37,1.72),
                           (6.72,1.94,1.95,.93,.91),(5.85,2.73,1.53,.95,.81)]:
            block((cos(a)*r,sin(a)*r,z+DECK),(w,d,h),a)
    for az,ls in zip(b.TAIL_AZ,(25,155,205)):
        a,t = radians(az),radians(ls)
        r = b.TAIL_RZ[0]
        block((r*cos(a)+2.63*cos(t),r*sin(a)+2.63*sin(t),DECK+.86),
              (1.36,1.16,1.72),t)
    return b.SOLIDS + tuple(solids)

def steam_look():
    """Resolved scattering in the flow. Hot, saturated source voxels
    contain little condensed water. More appears at mixing fronts in
    colder air. Keep the same moving field for lighting and for shadows.
    """
    close=b.SID=='S1'
    m=s.exhaust_material('SPRAY_'+b.SID,'steam',color=(.986,.964,.937),
                        density=.248 if close else .39,anisotropy=.34 if close else .49)
    nt=m.node_tree
    d=next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME').inputs['Density']
    N,L=nt.nodes.new,nt.links.new
    def product(a,b,label):
        n=N('ShaderNodeMath')
        n.name=label
        n.operation='MULTIPLY'
        L(a,n.inputs[0])
        L(b,n.inputs[1])
        return n.outputs[0]
    def smooth(v,lo,hi,a,b,label):
        n=N('ShaderNodeMapRange')
        n.name=label
        n.interpolation_type='SMOOTHERSTEP'
        L(v,n.inputs[0])
        for i,x in enumerate((lo,hi,a,b),1):
            n.inputs[i].default_value=x
        return n.outputs[0]
    geo=N('ShaderNodeNewGeometry')
    sep=N('ShaderNodeSeparateXYZ')
    L(geo.outputs['Position'],sep.inputs[0])
    x,y,z=sep.outputs
    mass=d.links[0].from_socket
    if close:
        # The gas kit already reads the density grid on the linked input.
        # Don't multiply by the same grid a second time in the shader.
        # Thin curls at the leading edge should catch the light too.
        d.node.inputs['Density Attribute'].default_value=''
        temp=N('ShaderNodeAttribute')
        temp.attribute_name='temperature'
        scatter=smooth(temp.outputs['Fac'],.71,1.52,2.65,.16,'Cool mixing layer')
        cond=smooth(z,DECK+.23,DECK+1.99,1.26,.095,'Flash evaporation')
        pressure=N('ShaderNodeValue')
        pressure.name='Flash fraction'
        for time,fraction in ((ON,0.),(ON+.185,.164),(ON+.325,.36),
                              (ON+.55,.47),(ON+.765,.56),(ON+1.,.68)):
            pressure.outputs[0].default_value=fraction
            pressure.outputs[0].keyframe_insert('default_value',frame=b.frame_at(time))
        mass=product(mass,scatter,'Recondensation')
        mass=product(mass,cond,'Hot air')
        mass=product(mass,pressure.outputs[0],'Header pressure')
    else:
        # The hottest fraction escapes into transparent air. Thin the last
        # few metres of lofted spray and allow it to mix into both neighbours.
        # Dilute wisps contain a smaller fraction of the condensed water.
        # Where the sheet is packed and cold, the folds can shade each other.
        fraction=N('ShaderNodeAttribute')
        fraction.attribute_name='density'
        mass=product(mass,smooth(fraction.outputs['Fac'],.04,.36,.29,2.94,
                                 'Droplet fraction'),'Condensed mass')
        # The lowest, cool layer of spray is slower to evaporate.
        bottom=smooth(z,-.86,9.4,2.15,1.,'Entrained water at ground level')
        mass=product(mass,bottom,'Low wet layer')
        ext=STEAM_BOX['S4']
        for axis,v in enumerate((x,y,z)):
            a,c=ext[0][axis],ext[1][axis]
            if axis!=2:
                mass=product(mass,smooth(v,a,a+13.,0.,1.,'Dissipation'),'West or south')
            mass=product(mass,smooth(v,c-15.,c,1.,0.,'Dissipation'),'Dry edge')
    L(mass,d)
    return m

def impact(col):
    """The 29 heads, 4 liner slots and 12 outward sectors, one interacting field."""
    return s.launch_gas('SPRAY_'+b.SID+'_Deck',kind='steam',box=STEAM_BOX[b.SID],
            collection=col,obstacles=baffles(),res=STEAM_RES[b.SID],floor=False,hold=True,
            warm=0,swirl=.68,seed=SEED,
            look=steam_look(),**b.fx_args())

def hardware():
    """Static obstacles for the separate trench and deflector fields.
    The animated stage is above both fields even during S4 preroll.
    """
    return tuple(o for o in b.SOLIDS if not o.constraints)

def spillage(gas,sources):
    """The plume is wider than the well. Pressurised steam escaping over
    the two shoulders of the wet wedge shears under the mobile launcher.
    It meets the outgoing sheet *outside* the box girder. The trench jets
    themselves, with their hot component, remain in the channels domain.
    """
    gap=b.UNDERSIDE-b.APRON_Z
    mid=b.APRON_Z+.51*gap
    for sign in (-1,1):
        for y,dy,v,wet in [(-4.6,-.22,43.,.62),(4.1,.31,36.,.49)]:
            sources.append(gas.opening((sign*b.WEDGE[0]/2,y,mid),
                       (8.41,gap*.713),v,(sign,dy,.037),smoke=wet,heat=2.38,
                       spread=.31,start=b.frame_at(ON+.24),ramp=.82*b.SLOW))
        # Upturn in the separated layer just outside the east/west rim.
        # The broken edge of the support line leaves two unequal rolls.
        for y,dy,w,dz,v in [(-4.1,-.41,8.4,.64,27.),(11.7,.54,6.84,.87,21.)]:
            sources.append(gas.opening((sign*(b.DECK_X[1]+1.77),y,mid+.61),
                   (w,gap*.72),v,(sign*.82,dy,dz),smoke=.52,heat=2.1,spread=.32,
                   start=b.frame_at(ON+.83),ramp=.89*b.SLOW))

        # Turbulent detrainment where the longitudinal flow scrubs the
        # shoulder of the southern channel. Some gas rolls up out of it.
        sources.append(gas.opening((sign*7.42,-10.9,mid),
                 (7.45,gap*.706),36.+2.*sign,(sign*.42,-1.,.09),
                 smoke=.71,heat=2.53,spread=.28,
                 start=b.frame_at(ON+.37),ramp=.81*b.SLOW))
    for x,y,dx,dy,dz,w,v in [(11.75,-16.4,.49,-.67,.78,10.45,28.),
                            (21.7,22.41,.75,.48,.53,8.48,26.)]:
        sources.append(gas.opening((x,y,mid+.61),(w,gap*.718),
              v,(dx,dy,dz),smoke=.68,heat=2.58,spread=.28,
              start=b.frame_at(ON+.90),ramp=.79*b.SLOW))

    # Flow past the SE shoe sheds a weak, oblique roll into the gap
    # between the south turn and the two pressure jets on the east.
    shoe=next((x,y) for x,y in s.ML_PEDESTALS if x>0 and y<0)
    sources.append(gas.opening((shoe[0]+2.85,shoe[1]+1.24,mid+.66),
            (6.6,gap*.671),22.5,(.87,-.32,.686),smoke=.31,heat=1.74,
            spread=.35,start=b.frame_at(ON+.93),ramp=.83*b.SLOW))

def supports(k):
    # Keep all supports in the same pressure field, including the row
    # behind the two-way split, and the narrow shoes either side of the cut.
    obstacles=[]
    gap=b.UNDERSIDE-b.APRON_Z
    for x,y in s.ML_PEDESTALS+s.ML_STIFFENERS:
        size=2.47 if abs(x)>15 else 1.74
        p=(x,y,b.APRON_Z+gap*.5)
        ob=k.box('Pedestal',p,(size,size,gap),None,None)
        ob.hide_render=True
        ob.display_type='WIRE'
        obstacles.append(ob)
    return obstacles

def far_impact(col):
    """Long lens version of launch_gas('steam'). The fine feed sources
    occupy <1 voxel at this scale. Combine each bank in the direction
    it flows and describe the broad, already aerated streams at the rim.
    The four curtain slots, deck fans and twelve impact sectors all share
    a single pressure solve. Time, source centres and directions in pad space.
    """
    gas=s._gas()
    sources=[]
    for i in range(4):
        x,y=cos(i*pi/2),sin(i*pi/2)
        bank=[pt for pt in HEADS if abs(x*pt[0]+y*pt[1]-10.45)<.01]
        for sign in (-1,1):
            # Group nearest neighbours on either side of the foot.
            chunk=[p for p in bank if sign*(p[1]*x-p[0]*y)>-.01]
            centre=sum((Vector(p) for p in chunk),Vector())/len(chunk)
            centre.z+=.93
            sources.append(gas.opening(centre,(2.22*len(chunk),2.94),26.,
                    (-centre.x,-centre.y,2.75),smoke=.48,heat=1.30,spread=.29,
                    start=b.frame_at(ON),ramp=.265*b.SLOW))
        # Align rectangular cross sections in the pitch of the jet.
        slot=(11.7,2.95) if i%2 else (2.95,11.7)
        sources.append(gas.opening((5.51*x,5.51*y,b.CURTAIN_Z-.96),slot,13.,
                        (-.064*x,-.064*y,-1.),smoke=.68,heat=.39,spread=.13,
                        start=b.frame_at(ON),ramp=.31*b.SLOW))
    # Cooled wall jets shear against the lip. Vary the angle of the roll
    # where the streams meet machinery. The strongest turn rises by the
    # tower legs. Do not let a hot mass develop over the cool edge.
    rng=random.Random(SEED)
    for i in range(SECTORS):
        a=i*2*pi/SECTORS+rng.uniform(-.088,.096)
        x,y=cos(a),sin(a)
        r=LIP_DIST/max(abs(x),abs(y))
        speed=rng.uniform(42.,58.)
        sources.append(gas.opening((r*x,r*y,DECK+2.04),
            (rng.uniform(5.68,7.15),rng.uniform(3.74,4.52)),speed,
            (x,y,rng.uniform(.068,.23)),heat=2.42,spread=.25,
            start=b.frame_at(ON+.094),ramp=.46*b.SLOW))
    # A pair of rolls where the north-moving sheet meets the tower base.
    # The supports turn only part of the forward momentum into lift.
    for sign in (-1,1):
        sources.append(gas.opening((sign*7.35,16.55,DECK+2.96),(6.4,5.62),
                    31. if sign==1 else 26.,(.23*sign,.63,.69),smoke=.72,
                    heat=2.3,spread=.32,start=b.frame_at(ON+.57),ramp=.46*b.SLOW))
    # Include the massive elevator core and pressure cases, no fine lattice.
    k=s._Kit('SPRAY_Shadow')
    spillage(gas,sources)
    extra=supports(k)
    for p,dim in [((0.,b.TOWER_XY[1]+1.62,18.),(4.85,3.68,31.)),
                  ((7.65,0.,4.02),(2.65,1.8,2.49)),
                  ((-7.65,0.,4.02),(2.65,1.8,2.49)),
                  ((0.,-7.65,4.02),(1.8,2.65,2.49)),
                  ((0.,7.65,4.02),(1.8,2.65,2.49))]:
        o=k.box('Effector',p,dim,None,None)
        o.hide_render=True
        o.display_type='WIRE'
        extra.append(o)
    return gas.simulate('SPRAY_S4_Deck.VDB',STEAM_BOX[b.SID],sources,
           collection=col,obstacles=b.SOLIDS+tuple(extra),
           res=STEAM_RES[b.SID],floor=False,hold=True,detail=1,warm=WARM_S4,slow=b.SLOW,wind=b.WIND,
           frames=(1,b.N),swirl=.774,buoyancy=4.96,fade=2.34,seed=SEED,
           look=steam_look())

def channels(col):
    """Sprays strike both slopes and the wet plume runs out to the mouth bakes."""
    s.launch_gas('SPRAY_S4_Wedge',kind='deflector',collection=col,
                 obstacles=hardware(),res=WEDGE_RES,hold=True,**b.fx_args())
    s.launch_gas('SPRAY_EMIT_S4_Channels',kind='trench',collection=col,
                 box=((-24.,b.MOUTHS[0]-6.,b.GRADE),(24.,b.MOUTHS[1]+6.,10.)),
                 obstacles=hardware(),res=CHANNEL_RES,swirl=.54,hold=True,**b.fx_args())

def water(col):
    drops = s.deck_drops('SPRAY_S1_Beads',seed=SEED,rate=BEAD_RATE,**b.fx_args())
    b.collect(drops,col)
    # The cue is the command to open in the shot contract. The common
    # range clock gates emission from the heads and the liner together.
    for f,x in ((VALVE_COMMAND-1.,0.),(VALVE_COMMAND,.01),(b.frame_at(ON),1.)):
        drops['valve_travel']=x
        drops.keyframe_insert('["valve_travel"]',frame=f)

def build():
    frame = bpy.context.scene.frame_current
    with b.active('SPRAY') as col:
        if b.SID not in STEAM_BOX: return
        if b.SID == 'S4':
            far_impact(col)
            channels(col)
        else:
            impact(col)
            # The resolved water carries the centimetre-scale highlights.
            # Give diffuse mist a slightly longer step than the 181 mm grid.
            for ob in col.objects:
                if ob.type=='VOLUME' and ob.name.startswith('SPRAY_S1_Deck.'):
                    ob.data.render.step_size=.245
            water(col)
            import region_spray_water
            region_spray_water.build(col)
        bpy.context.scene.frame_set(frame)
