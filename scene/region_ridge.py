"""North Spur, from the coal-black cut to the last cirque.
The horizontal survey is relative to the mid-S1 line of sight. SKYLINES
sets the major silhouettes and DEPTH the parallax. Higher x runs to camera
right. t is a normalized distance down a face in range_mesh, but distance
down the road in metres in the foreground functions. The bank lip follows
shoulder(t, side). Use surface(x, y) for new props after shelf().

All random fields are evaluated once at build time. The three cirques share a
strike, but differ in tooth size, relief, amount of snow and depth colour.
"""
import math
from math import sin, cos, pi, exp, sqrt
from random import Random
import numpy as np
import bpy
import base

SEED = 372140
FLOES=52
TALUS, PER_SLIDE = (17,25,24), 8
VARIANTS, CHIP_NESTS, CHIPS_PER_NEST = 24, 247, 29
BOULDERS, CLUSTERS, SHARDS, WINDROWS = 65, 284, 1652, 31
BRASH, DIRTY, SEDGE, FLAT = 230, 62, 39, 23
GOUGES = [(-1,.87,.26,.22),(-1,1.32,.21,.16),(-1,2.14,.32,.23),(-1,3.1,.4,.12),
          (1,.72,.28,.19),(1,1.13,.17,.18),(1,1.67,.36,.2),(1,4.36,.41,.27),(1,6.14,.24,.14)]
# Center, height at top seam, half width and depth, azimuth, grade, beds.
LEDGES = [
    (-.96,-10.87,.448,.392,.254,.19,-.29,5),
    (-.49,-11.11,.425,.32,.183,.095,-.33,4),
    (-.14,-11.44,.268,.224,.224,.27,-.29,3),
    (-.758,-11.24,.323,.261,.152,-.06,-.33,6),
    (-1.31,-10.72,.521,.249,.168,-.27,-.224,5),
    (.062,-12.09,.242,.278,.198,.31,-.194,4),
    (6.88,-11.57,.38,.29,.22,-.34,-.25,6),
    (7.22,-11.25,.425,.343,.252,-.52,-.234,5),
    (6.59,-11.904,.343,.209,.138,-.16,-.276,4),
    (-.296,-11.15,.551,.221,.142,.52,-.32,4),
    (-.709,-10.962,.586,.369,.23,.206,-.325,5),
    (6.864,-11.40,.489,.223,.159,.13,-.39,6)]

# Survey in the horizontal frame of the middle of CAM_S1's move.
EYE, AIM = np.array(base.CAM_PATHS['S1']).mean(axis=0)
LENS_RATIO = base.LENSES['S1']/base.SENSOR
FWD = AIM[:2]-EYE[:2]
FWD /= np.linalg.norm(FWD)
RIGHT = np.array([FWD[1],-FWD[0]])
XS, YS = base.YARD_X, base.YARD_Y
FRONT = YS[0]
# Each pair is bearing (0.5 on axis, 1 at the right frame) and rise/run.
# West horn and its hanging valley, col, twin chisels in the east.
SKYLINES = [
 [(-.15,.24),(-.054,.338),(.016,.31),(.073,.397),(.121,.358),(.157,.367),
  (.188,.41),(.195,.406),(.222,.439),(.232,.477),(.239,.484),(.254,.426),(.269,.414),(.285,.434),
  (.317,.391),(.336,.388),(.369,.338),(.4,.317),(.428,.347),(.444,.329),(.464,.332),
  (.487,.294),(.531,.235),(.574,.217),(.612,.206),(.632,.215),(.672,.167),
  (.729,.144),(.769,.137),(.822,.221),(.855,.236),(.886,.297),(.927,.261),
  (.968,.343),(1.027,.375),(1.078,.312),(1.13,.331),(1.22,.198)],
 [(-.17,.18),(-.02,.265),(.044,.345),(.083,.299),(.132,.305),(.187,.268),
  (.211,.278),(.28,.337),(.302,.332),(.345,.351),(.355,.322),(.372,.283),(.392,.311),
  (.421,.243),(.48,.206),(.536,.164),(.589,.155),(.656,.113),(.723,.128),
  (.757,.108),(.798,.157),(.824,.141),(.87,.226),(.906,.238),(.942,.312),
  (.98,.269),(1.06,.247),(1.16,.331),(1.27,.212),(1.355,.218),(1.39,.194),
  (1.446,.115),(1.521,.166),(1.553,.154),(1.61,.191),(1.686,.242),(1.703,.213),
  (1.742,.224),(1.774,.197),(1.91,.134),(1.972,.132)],
 [(-.17,.25),(-.03,.205),(.055,.151),(.094,.185),(.128,.159),(.163,.211),
  (.182,.202),(.21,.18),(.259,.151),(.292,.16),(.34,.144),(.379,.141),
  (.436,.091),(.511,.066),(.56,.085),(.611,.064),(.683,.03),(.738,.079),
  (.774,.066),(.83,.097),(.86,.152),(.906,.164),(.941,.145),(.989,.205),
  (1.032,.172),(1.105,.104),(1.158,.154),(1.26,.12),(1.34,.17),(1.41,.128),(1.48,.151),
  (1.56,.115),(1.601,.108),(1.686,.087),(1.749,.168),(1.785,.147),(1.878,.123),(1.982,.153)]
]
DEPTH = (303.,167.,78.)
GRIDS = ((936,42),(934,39),(788,35))
GULLIES = (14,13,11)
# Which chutes shed a skin of snow, start frame, drop to release point,
# length of channel in units of ridge depth, and net acceleration in m/s².
SLIPS = [{3:(12,.0,.075,5.4),6:(55,-.017,.094,6.6),13:(5,-.023,.078,4.3)},
         {0:(30,-.001,.103,5.7),2:(-3,-.014,.068,5.2),
          4:(39,.013,.119,5.93),11:(66,-.036,.096,6.3)},
         {1:(7,-.024,.079,5.43),10:(77,-.04,.081,4.6)}]
RIBS=(29,35,27)
FRACTURES=(9,11,8)
STAINS=(10,12,13)
FANS=(8,8,7)
FALLS=(6,7,6)
# Active sections of the rock at each distance.
FEATURES=[(.07,.19,.23,.26,.29,.38,.4,.46,.51,.96,1.01),
          (.042,.09,.152,.247,.298,.32,.365,.443,.53,.566,.86,.946,.98),
          (.066,.094,.14,.17,.195,.231,.267,.308,.36,.91,.969,1.024,1.19)]
COLS=[(.113,.269,.401,.611,.921),(.084,.193,.381,.741,.89),(.065,.13,.259,.428,.771,.94)]
CORNICES=(11,12,9)
GAPS=(4,4,4)
ISLANDS=(23,24,22)
ICE_FALLS=(9,8,6)
SPLITS=(4,6,5)

# Lighter stone in the far cirque, dark teeth on the next ridge.
STONE = [(.293,.346,.39),(.113,.128,.144),(.077,.067,.073)]
FIRN  = [(.81,.823,.836),(.72,.75,.778),(.558,.585,.612)]

def mesh(name, v, f, materials, smooth=False, indices=None, attrs=None):
    key='RIDGE_'+name
    me=bpy.data.meshes.new(key)
    me.from_pydata(v, [], f)
    me.update()
    for m in materials: me.materials.append(m)
    if indices is not None: me.polygons.foreach_set('material_index',np.array(indices,dtype=np.int32))
    if smooth: me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),dtype=np.bool_))
    for k,a in (attrs or {}).items():
        attr=me.attributes.new('RIDGE_'+k,'FLOAT','POINT')
        attr.data.foreach_set('value',np.asarray(a,dtype='f').ravel())
    ob=bpy.data.objects.new(key,me)
    COLL.objects.link(ob)
    return ob

def mat(name,rgb,rough=.78):
    m=bpy.data.materials.new('RIDGE_'+name)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*rgb,1)
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Specular IOR Level'].default_value=.25
    return m

def alpine_material(i):
    """Directional, eroded snowline. World space layers cross the joints
    between separate outcrops, the field of new snow and the older ice."""
    m=mat(['High Col','Broken arete','Limestone cirque'][i],STONE[i])
    nt=m.node_tree
    def node(t): return nt.nodes.new('ShaderNode'+t)
    def setval(slot,v):
        if isinstance(v,bpy.types.NodeSocket): nt.links.new(v,slot)
        else: slot.default_value=v
    def math2(op,a,b,clamp=False):
        n=node('Math'); n.operation=op; n.use_clamp=clamp
        setval(n.inputs[0],a);setval(n.inputs[1],b)
        return n.outputs[0]
    def offset(a,k,b=0.,clamp=False):
        n=node('Math');n.operation='MULTIPLY_ADD';n.use_clamp=clamp
        setval(n.inputs[0],a);setval(n.inputs[1],k);setval(n.inputs[2],b)
        return n.outputs[0]
    def attr(name):
        n=node('Attribute');n.attribute_name='RIDGE_'+name
        return n.outputs['Fac']
    def mix(f,a,b,kind='MIX'):
        n=node('MixRGB');n.blend_type=kind
        setval(n.inputs[0],f);setval(n.inputs[1],a);setval(n.inputs[2],b)
        return n.outputs[0]
    def vec(op,a,b):
        n=node('VectorMath');n.operation=op
        setval(n.inputs[0],a);setval(n.inputs[1],b)
        return n.outputs[0]
    def noise(v,scale,detail,r=.59,dist=0.):
        n=node('TexNoise')
        setval(n.inputs[0],v)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=r
        n.inputs['Distortion'].default_value=dist
        return n.outputs[0]
    def multidip(pos,axis,angle):
        n=node('VectorRotate');n.rotation_type='AXIS_ANGLE'
        setval(n.inputs['Vector'],pos)
        setval(n.inputs['Axis'],axis)
        setval(n.inputs['Angle'],angle)
        return n.outputs[0]
    def add(a,b):return math2('ADD',a,b)
    def times(a,b):return math2('MULTIPLY',a,b)
    p=nt.nodes.get('Principled BSDF')
    D=DEPTH[i]
    pos=node('NewGeometry').outputs['Position']
    # Slight vertical domain warp on top of a much slower geological fold.
    warp=noise(pos,64./D,4.,.62)
    dv=vec('MULTIPLY',warp,(.0021*D,.0026*D,.0042*D))
    deformed=vec('ADD',pos,dv)
    slope=multidip(deformed,(FWD[0],FWD[1],0),-.358)
    joint=multidip(deformed,(FWD[0],FWD[1],0),.312)
    bedding=noise(vec('MULTIPLY',slope,(.72,.85,5.51)),90./D,4.,.57)
    fissure=noise(vec('MULTIPLY',joint,(1.62,1.13,.27)),147./D,4.,.566)
    silt=noise(pos,392./D,3.,.626)
    # Frost on the narrow edges between fine layers of resistant rock.
    veins=noise(vec('MULTIPLY',slope,(.54,1.04,8.6)),133./D,2.6,.536)
    exposure=offset(add(veins,offset(fissure,.34,-.17)),7.13,-4.38,True)
    band=offset(attr('bedding'),317.,offset(warp,3.7,-.09))
    iron=offset(math2('SINE',band,0.),4.3,-3.12,True)
    # Broken striations on the faces, pockets behind upstanding ribs of stone.
    pocket=offset(bedding,1.69,-.845)
    split=offset(fissure,-1.33,.665)
    amount=add(attr('pack'),add(pocket,split))
    amount=add(amount,offset(silt,1.11,-.555))
    amount=add(amount,offset(warp,.76,-.38))
    # Dry avalanche debris is more exposed and has a finer-grained margin.
    amount=add(amount,times(attr('fall'),offset(silt,2.6,-1.19)))
    # Surface-bound sloughs. Each vertex encodes an arrival time based on
    # its downhill run. A streak of fresh grains passes, with a darker wake.
    frame=node('Value')
    frame.name='RIDGE_Downcut'
    for f in base.FRAMES:
        frame.outputs[0].default_value=float(f)
        frame.outputs[0].keyframe_insert(data_path='default_value',frame=f)
    action=nt.animation_data.action
    action.name='RIDGE_Snow shifts '+str(i)
    for fc in action.fcurves:
        for key in fc.keyframe_points:key.interpolation='LINEAR'
    time=math2('SUBTRACT',frame.outputs[0],attr('arrival'))
    time=add(time,offset(silt,12.,-6.))
    age=math2('ABSOLUTE',time,0.)
    advancing=times(attr('loose'),offset(age,-.128,1.23,True))
    tail=times(attr('loose'),offset(time,.063,-.23,True))
    amount=add(amount,offset(advancing,.51,times(tail,-.282)))
    # Most of the snow is perched on the shallow facets. Narrow horizontal
    # shelves pick it up on otherwise too-steep, wind-scoured walls.
    norm=node('NewGeometry').outputs['Normal']
    sep=node('SeparateXYZ');setval(sep.inputs[0],norm)
    # Patches of vertical splitting interrupt the bedding rather than
    # letting every bed form an unbroken bright stripe around the peak.
    fractured=offset(add(fissure,offset(warp,.73,-.365)),4.7,-2.13,True)
    weather=offset(add(fissure,offset(warp,.45,-.225)),6.51,-3.99,True)
    ledge=offset(add(bedding,times(veins,.36)),5.8,-3.96,True)
    ledge=times(ledge,offset(fractured,-.77,1.))
    bench=offset(add(sep.outputs[2],times(ledge,.68)),4.7,-2.72,True)
    amount=offset(amount,5.13,-2.04,True)
    amount=times(amount,offset(bench,.84,.16))
    amount=math2('MAXIMUM',amount,times(times(ledge,bench),(.73,.86,.61)[i]))
    channel=offset(add(attr('chute'),offset(fissure,1.35,-.675)),2.7,-.92,True)
    channel=times(channel,offset(bench,.48,.52))
    amount=math2('MAXIMUM',amount,channel)
    amount=times(amount,offset(weather,-.61,1.))
    amount=math2('MAXIMUM',amount,times(advancing,.89))
    amount=math2('MAXIMUM',amount,times(exposure,(.135,.214,.207)[i]))
    # The front crosses the wind-loaded upper terraces at 8.6 m/s.
    # A second, finer texture anchored to the rock breaks up the margin.
    transport=vec('ADD',deformed,vec('MULTIPLY',frame.outputs[0],(-.355,-.075,.048)))
    streaks=noise(vec('MULTIPLY',transport,(.31,1.16,2.17)),23./D,3.5,.573)
    spray=offset(add(streaks,offset(warp,.27,-.135)),6.84,-3.32,True)
    spume=times(attr('gust'),times(spray,offset(bench,.44,.56)))
    amount=math2('MAXIMUM',amount,times(spume,.97))
    # Weathered quartzite below the black crust in the narrow layers
    hue=offset(bedding,3.39,-1.23,True)
    s=STONE[i]
    hue=mix((.59,.29,.12)[i],hue,(.489,.489,.489,1.))
    rock=mix(hue,(s[0]*.65,s[1]*.701,s[2]*.798,1.),
                 (s[0]*1.46,s[1]*1.29,s[2]*1.16,1.))
    patina=mix(times(iron,.29),rock,(s[0]*1.45,s[1]*.936,s[2]*.71,1.))
    # The snow follows the direction of drift, not the strike of the stone.
    rib=noise(vec('MULTIPLY',deformed,(.516,2.31,2.38)),135./D,3.)
    snow=mix(1.,(*FIRN[i],1),offset(rib,.52,.73),'MULTIPLY')
    color=mix(amount,patina,snow)
    color=mix(times(attr('ice'),.36),color,(.266,.401,.446,1.))
    l=add(attr('light'),offset(silt,.49,-.245))
    l=add(l,times(amount,(.12,.11,.09)[i]))
    l=add(l,times(channel,.248))
    l=add(l,times(spume,.29))
    l=add(l,offset(advancing,.249,times(tail,-.133)))
    l=add(l,offset(fissure,.33,-.165))
    l=add(l,times(weather,-.184))
    l=add(l,times(offset(veins,.61,-.305),offset(amount,-.74,1.)))
    color=mix(1.,color,l,'MULTIPLY')
    setval(p.inputs['Base Color'],color)
    setval(p.inputs['Roughness'],add(offset(rib,.61,.381),times(attr('ice'),-.338)))
    # Sharp, irregular lips where fine ribbons of packed snow sit above rock
    n=node('Bump')
    bump=add(add(bedding,times(rib,.74)),add(times(veins,.426),times(amount,.173)))
    setval(n.inputs['Height'],bump)
    n.inputs['Distance'].default_value=.00094*D
    n.inputs['Strength'].default_value=.52
    # Wind-loaded steps face up towards the sky. Preserve the rough
    # normals of the exposed walls and sunken ice between the beds.
    drift=add(amount,times(channel,.83))
    drift=add(drift,times(spume,.82))
    sky=vec('ADD',n.outputs[0],vec('MULTIPLY',drift,(-.31,.0,.64)))
    # Diffuse sky return from the snowfields in the most distant cirque.
    if i==0:sky=vec('ADD',sky,(-.171,.03,.46))
    up=node('VectorMath');up.operation='NORMALIZE';setval(up.inputs[0],sky)
    setval(p.inputs['Normal'],up.outputs[0])
    return m

def clip(v): return np.clip(v,0.,1.)
def interp(t): return t*t*(3.-2.*t)

def field(rng,x,y,ease=True):
    # A separately seeded lattice for each octave.
    a=rng.uniform(-1,1,(257,257))
    ix,iy=np.floor(x).astype(int),np.floor(y).astype(int)
    u,v=x-ix,y-iy
    if ease: u,v=interp(u),interp(v)
    ix,iy=ix%256,iy%256
    return (1-v)*((1-u)*a[iy,ix]+u*a[iy,ix+1])+v*((1-u)*a[iy+1,ix]+u*a[iy+1,ix+1])

def drainage(i):
    rng=Random(SEED+901+i)
    for j in range(GULLIES[i]):
        c=(j+rng.uniform(.04,.98))/GULLIES[i]
        start=rng.uniform(.014,.092)
        w=rng.uniform(.004,.012)
        a=rng.uniform(-.28,.31)
        b=rng.uniform(.031,.107)
        merge=rng.choice([-1,1])*rng.uniform(.33,.83)
        yield j,c,start,w,a,b,merge

def chute(c,a,v):
    return c+a*v+.003*sin(86*c)*np.sin(v*43+7*c)+.002*np.sin(v*87+2*c)

def gullies(x,t,i):
    """Cut branching snow couloirs. High narrow forks feed spreading aprons."""
    cut=x*0.
    fill=x*0.
    correspond=np.full_like(x,50.)
    loose=x*0.
    arrival=x*0.
    for j,c,start,w,a,b,merge in drainage(i):
        h=t-start
        path=chute(c,a,h)
        delta=np.abs(x-path)
        secondary=np.abs(x-path-(b-h)*merge)
        delta=np.where(h<b,np.minimum(secondary*1.37,delta),delta)
        width=w*(.55+clip(h*8)+clip((h-b-.045)*9)*1.45)
        f=clip(1.-delta/width)*clip(h*49)*clip((.295-h)*11)
        cut=np.maximum(cut,.76*w*f)
        fill=np.maximum(fill,1.24*f)
        if j in SLIPS[i]:
            # A little of the top layer comes loose on the steepest snow runs.
            # Keep the patch bound to the gully floor. There is no air geometry.
            when,shift,run,speed=SLIPS[i][j]
            down=h-shift
            track=clip(1.-abs(x-path)/(.61*width+.0015))*clip(down*118)*clip((run-down)*73)
            travel=np.sqrt(np.maximum(0.,down)*DEPTH[i]*2/speed)*base.FPS
            score=abs(x-path)+np.maximum(-down,0)+np.maximum(down-run,0)
            arrival=np.where(score<correspond,when+travel+delta*410.,arrival)
            correspond=np.minimum(correspond,score)
            loose=np.maximum(loose,track)
    return cut,fill,loose,arrival

def cirque_erosion(i,x,t,z,pack,illum,cliff):
    """Local landforms registered to the sloping terrain.
    Ridge bedding is cut into lenticular ledges, broken by dislocations.
    Dark rock in the col is scoured in several separate wind shadows.
    """
    rng=Random(SEED+19603+i)
    u=rng.uniform
    rand=np.random.default_rng(SEED+19703+i)
    seam=field(rand,x*43,z*29)
    shear=field(rand,x*141,z*69,False)
    # Strike varies slightly across a fold. Tiny joint offsets disrupt bedding.
    rise=z+.28*x+.005*seam+.0016*shear
    gash=0*x
    for j in range(FRACTURES[i]):
        place=rng.choice(FEATURES[i])
        x0=place+u(-.029,.027)
        plane=x-x0-t*u(-.49,.49)+shear*.0012+seam*.0024
        rise+=np.sign(plane)*u(.002,.007)
        gash+=clip(1-abs(plane)*498)*clip((.15-t)*21)
    # Outcrops follow the fold, with high dark bands tracing the exposed edges.
    wall=x*0
    for j in range(RIBS[i]):
        x0=rng.choice(FEATURES[i])+u(-.043,.039)
        t0=u(.012,.153)
        w=u(.012,.059)
        g=u(-.26,.27)
        dist=abs(x-x0)/w
        level=float(np.interp(x0,*np.transpose(SKYLINES[i])))-t0+.28*x0
        dh=rise-level+g*(x-x0)
        dz=u(.0027,.011)
        horn=clip((1.-dist**1.66-abs(dh/dz)**1.24)*1.75)
        if horn.max()<.25:
            # A narrow ledge can miss the grid on a near-vertical wall.
            # Retain its strike and recenter it on the nearest sampled face.
            r,c=np.unravel_index(np.argmin((x-x0)**2+.72*(t-t0)**2),x.shape)
            dh=dh-dh[r,c]
            horn=clip((1.-dist**1.66-abs(dh/dz)**1.24)*1.75)
        wall=np.maximum(horn,wall)
        # Accumulate snow at top and a second narrow vein under the shadow.
        pack+=clip((1.-dist-abs((dh-dz)*2/dz))*1.4)*.41
    pack-=.76*wall+.87*gash
    illum-=.114*wall+.29*gash
    cliff+=.0026*wall-.003*gash
    # channels of frozen runoff and black melt below the scar, not evenly spaced
    for j in range(STAINS[i]):
        x0=rng.choice(FEATURES[i])+u(-.039,.033)
        t0=u(.016,.109)
        v=t-t0
        track=x-x0-v*u(-.14,.36)-.0016*shear-.0025*seam
        stain=clip(1.-abs(track)/u(.0017,.0059))*clip(v*136)*clip((u(.046,.135)-v)*61)
        illum-=.39*stain
        pack-=.58*stain
    for x0 in COLS[i]:
        scrub=clip(1.-abs(x-x0)/.047-16*t)
        pack-=.94*scrub
    return rise

def avalanche_fans(i,x,t,pack,illum):
    """Terminal fans and fresh rockfalls below the gullies."""
    rng=Random(SEED+964+i)
    signs=list(drainage(i))
    streak=np.zeros_like(x)
    apron=np.zeros_like(x)
    for j in range(FANS[i]):
        _,c,start,w,a,b,_=signs[round(j*(len(signs)-1)/(FANS[i]-1))]
        v=t-start
        path=chute(c,a,v)
        d=abs(x-path)
        h=v-b
        fan=clip((h+.024)*35)*clip(1.-d/(w+.5*np.maximum(h,0)))*clip((.151-h)*25)
        apron=np.maximum(fan,apron)
        if j<FALLS[i]:
            g=path+rng.choice((-1,1))*(.36*h+w)
            rock=clip(1.-np.abs(x-g)/(.004+np.maximum(h,0.)*.102))*clip(1.-abs(h-.017)*11)
            streak=np.maximum(streak,rock)
    pack+=.52*apron-.79*streak
    illum-=.092*streak
    return streak

def summit_detail(name,i,b,material,snow,exposure,smooth=False):
    # Small islands share the local rock/snow shader and world-space fields.
    mesh(name+' '+str(i+1),b.v,b.f,[material],smooth,attrs={
      'pack':snow,'light':exposure,'fall':np.zeros(len(snow)),
      'ice':np.full(len(snow),float(name.startswith('Fractured'))),
      'bedding':np.array(b.v)[:,2]/DEPTH[i]})

def cornices(i,x,vs,material):
    """A lee-side overhang, built out from the crest itself. The lip
    gets a dark return. Several have broken off in the middle of the run."""
    rng=Random(SEED+1189+i); u=rng.uniform
    b=Batch();petals=[];light=[]
    for j in range(CORNICES[i]):
        cx=FEATURES[i][j%len(FEATURES[i])]+u(-.015,.011)
        ix=int(np.argmin(abs(x[0]-cx)))
        w=rng.randint(6,13)
        ix=max(w,min(len(x[0])-2-w,ix))
        cap=u(.00084,.0025)*DEPTH[i]
        gap=rng.randint(2,4)
        # Profile (along crest normal, height, snow depth, exposure)
        profile=((.0,-.23,.9,.69),(-.26,-.31,.56,.72),(-.49,-.23,.71,.8),
                (-.57,.27,.97,.86),(-.36,.68,1.23,.92),(.0,.91,1.31,.99),
                (.75,.44,.95,.94),(.77,-.32,.63,.70))
        n=len(profile);first=True
        for k in range(-w,w+1):
            if j<GAPS[i] and -gap<=k<1:
                first=True
                continue
            r=cap*(1-(k/(w+.16))**2)**.72*u(.76,1.22)
            root=vs[0,ix+k]
            steep=abs(vs[0,ix+k+1,2]-root[2])/(.0026*DEPTH[i])
            r*=u(.74,1.33)/(1.+steep*1.18)
            o=len(b.v)
            for delta,z,ice,tint in profile:
                pt=root.copy()
                pt[:2]+=delta*r*FWD
                pt[2]+=(z+u(-.079,.075))*r
                b.v.append(pt)
                petals.append(ice)
                light.append(tint)
            if first:b.face(range(o,o+n),0)
            else:b.strip(o,o-n,n,0)
            if k==w or (j<GAPS[i] and k==-gap-1):b.face(reversed(range(o,o+n)),0)
            first=False
    summit_detail('Overloaded lips',i,b,material,petals,light,True)

def islands(i,x,vs,pack,material):
    """Fractured ledge rock in long, dipping rafts. Smaller remnants
    exposed at either end and snow remnant on the top of each."""
    rng=Random(SEED+235+i); u=rng.uniform
    b=Batch();snow=[];light=[]
    for j in range(ISLANDS[i]):
        cx=rng.choice(FEATURES[i])+u(-.022,.024)
        row=rng.randint(3,15)
        col=int(np.argmin(abs(x[row]-cx)))
        # prefer the margins of snowfields
        col=max(10,min(len(x[row])-12,col))
        col+=int(np.argmin(abs(pack[row,col-8:col+8]-.38)))-8
        radius=DEPTH[i]*u(.00089,.0037)
        angle=u(-.51,-.055)
        for k in range(rng.randint(2,5)):
            rr=row+rng.randint(-1,1)
            pt=vs[rr,col+k].copy()
            pt[:2]+=.39*radius*FWD
            a=radius*u(.72,1.32)
            h=a*u(.59,1.09)
            first=len(b.v)
            fragment(b,rng,*pt,a,a*u(.5,.94),h*.73,u(-.29,.12),0,angle,rng.randint(5,7))
            tint=u(.63,.96)
            for p in b.v[first:]:
                snow.append(-.07+u(.0,.64)+.38*(p[2]-pt[2])/h)
                light.append(tint+u(-.081,.081))
    summit_detail('Strata remnants',i,b,material,snow,light)

def talus(i,vs,rocks,pack,material):
    """Recent fragments around the active lines of fall, partly buried.
    Choose an edge of the actual grid to keep them embedded in the face."""
    rng=Random(SEED+3297+i); u=rng.uniform
    b=Batch(); snow=[]; light=[]
    sources=np.where((rocks>.29) & (pack>-.03) & (pack<.97))
    sites=list(zip(sources[0],sources[1]))
    if not sites:return
    for j in range(TALUS[i]):
        row,col=rng.choice(sites)
        phi=u(-.75,.09)
        for k in range(PER_SLIDE):
            a=min(max(row+rng.randint(-1,1),1),len(vs)-2)
            c=min(max(col+rng.randint(-3,3),1),len(vs[0])-2)
            d=rng.randint(0,1)
            pos=vs[a,c]+u(.14,.92)*(vs[a+d,c+1-d]-vs[a,c])
            radius=DEPTH[i]*(.000321+(.00178 if not k else .00094)*rng.random()**2)
            first=len(b.v)
            fragment(b,rng,*pos,radius*1.25,radius*u(.59,1.09),radius*u(.49,1.03),
                     phi,0,u(-.56,.31),rng.randint(3,5))
            remnant=u(.017,.43)
            for p in b.v[first:]:
                snow.append(remnant+.22*(p[2]-pos[2])/radius)
                light.append(u(.59,.89))
    summit_detail('Rockfall fans',i,b,material,snow,light)

def runnels(i,x,vs,material):
    """Blue-grey hanging strips of waterfall ice. The core follows the
    gully in short stepped lengths. Broken sheets expose the dark stone."""
    rng=Random(SEED+881+i); u=rng.uniform
    b=Batch();snow=[];light=[]
    for j in range(ICE_FALLS[i]):
        cx=FEATURES[i][j]+u(-.017,.017)
        col=int(np.argmin(abs(x[0]-cx)))
        row=rng.randint(2,8);span=rng.randint(6,11)
        width=DEPTH[i]*u(.00047,.00195)
        breakat=rng.randint(2,span-3)
        first=True
        for k in range(span):
            if j<SPLITS[i] and k==breakat:
                first=True;continue
            h=k/(span-1)
            v=vs[row+k,col]
            r=width*(1.14-h*.78)*u(.68,1.47)
            o=len(b.v)
            for a in range(6):
                p=v.copy()
                t=pi*a/3+u(-.18,.18)
                p[:2]+=r*(RIGHT*cos(t)-FWD*(-.245-.68*sin(t)))
                p[2]+=r*(.29*sin(t)+u(-.15,.15))
                b.v.append(p)
                snow.append(.62+u(-.27,.29))
                light.append(.65+.155*sin(t)+u(-.03,.17))
            if first:b.face(range(o,o+6),0)
            else:b.strip(o,o-6,6,0)
            if k==span-1 or (j<SPLITS[i] and k==breakat-1):b.face(reversed(range(o,o+6)),0)
            first=False
    summit_detail('Fractured cascades',i,b,material,snow,light,True)

def scarps(i,x,vs,material):
    """Clusters of split buttresses and snow shelves. Local Z stays vertical.
    The strata continue from instance to instance in terrain space."""
    rng=Random(SEED+40001+i)
    u=rng.uniform
    D=DEPTH[i]
    lib=Batch();pack=[];light=[]
    for j in range(12):
        # An undercut at the bottom of a broken column, a resistant bed,
        # a second break and a rolled tongue of snow on the lee shoulder.
        n=rng.randint(7,10)
        dip=u(-.23,.03)
        run=u(-.24,.13)
        edge=[]
        for k in range(n):
            t=2*pi*(k+u(-.24,.22))/n
            edge.append((cos(t)*u(.83,1.14),sin(t)*u(.71,1.22),u(-.12,.12)))
        for l,(h,w,s,v) in enumerate(((-1.32,.76,.1,.61),(-.24,1.,-.28,.76),
                                       (.19,.97,-.17,.64),(.24,1.09,.36,.97),
                                       (.63,.86,-.2,.75),(.76,.81,.17,.89),
                                       (.89,.9,.99,1.),(1.,.58,1.3,1.11))):
            start=len(lib.v)
            for dx,dy,dz in edge:
                r=w*u(.82,1.16)*(1.04-.46*h)
                lib.v.append((r*dx+run*h,r*dy+u(-.069,.08),
                              h+dip*dx+dz+u(-.041,.041)))
                pack.append(s+u(-.17,.13));light.append(v+u(-.08,.08))
            if l:lib.strip(start-n,start,n,0)
            else:lib.face(reversed(range(start,start+n)),0)
        lib.face(range(start,start+n),0)
    loc=[];scale=[];angle=[];pick=[]
    yaw=math.atan2(RIGHT[1],RIGHT[0])
    def place(p,a,b,h,tilt):
        loc.append(tuple(p))
        scale.append((a,b,h))
        angle.append((u(-.14,.09),tilt,yaw+u(-.41,.36)))
        pick.append(rng.randrange(12))
    # Build the irregular teeth in little families. Leave space on both
    # sides of the dish and the existing cuts through the col.
    teeth=((.162,.202,.218,.227,.235,.245,.257,.274,.284,.289,.298,
            .346,.362,.423,.437,.466,.481,.49,.603,.88,.917,.956,.983,.998),
           (.026,.049,.062,.108,.136,.202,.238,.262,.273,.28,.299,.321,
            .331,.343,.351,.369,.39,.415,.458,.49,.85,.926,.933,.945,.962,.978),
           (.008,.037,.066,.095,.119,.14,.155,.172,.186,.213,.229,.257,
            .28,.301,.321,.344,.363,.392,.4,.851,.865,.891,.915,.956,.98))[i]
    for j,c in enumerate(teeth):
        col=int(np.argmin(abs(x[0]-c)))
        height=D*u(.0026,.0072)
        if i==0 and j==5:height*=.29
        if i==0 and j in (3,7,9,13):height*=1.18
        for k in range(rng.randint(2,5)):
            a=col+rng.randint(-3,3)
            p=vs[0,a]
            h=height*u(.44,1.17)
            place(p-(0.,0.,h*.31),h*u(.26,.63),h*u(.34,.69),h,u(-.36,.11))
    # Ledges on the principal faces. Move across the actual surface in
    # local bands of nearly constant stratigraphic height.
    anchors=((.208,.232,.237,.25,.262,.282,.29,.314,.429,.452,.476,.95),
             (.056,.144,.223,.246,.27,.287,.294,.315,.34,.355,.939,.976),
             (.035,.082,.156,.179,.209,.261,.308,.366,.868,.924,.98))[i]
    for j in range((32,26,17)[i]):
        c=anchors[j%len(anchors)]+u(-.009,.012)
        col=int(np.argmin(abs(x[0]-c)))
        row=rng.randint(4,22)
        level=vs[row,col,2]+D*.31*x[row,col]
        w=D*u(.0017,.0056)
        for k in range(rng.randint(4,10)):
            a=col+2*k
            dz=vs[:,a,2]+D*.31*x[:,a]-level
            r=int(np.argmin(abs(dz)))
            if abs(dz[r])>.008*D or r<3:continue
            p=vs[r,a]
            width=w*u(.68,1.26)
            place(p,width,width*u(.51,1.23),width*u(.19,.74),u(.14,.34))
    # Smaller splinters pierce the sharp breaks in the ridgeline.
    # Each is set into the crest so the step reads as eroded bedrock.
    for c in teeth:
        col=int(np.argmin(abs(x[0]-c)))
        for k in range(rng.randint(3,8)):
            a=col+rng.randint(-6,6)
            h=D*u(.00091,.00315)
            p=vs[0,a]
            place(p-(0.,0.,h*.16),h*u(.32,.69),h*u(.46,.91),h,u(-.36,.25))
    extra=len(loc)
    attrs={'pack':pack+[0.]*extra,'light':light+[0.]*extra}
    chips('Split buttresses '+str(i+1),lib,loc,scale,angle,pick,[material],attrs)


def spines(i,vs,pack,light,fall,bedding,loose,arrival):
    """Subdivide only the skyline. Weather back the summit shoulder and
    run it down the back side so the lip reads as a chipped solid edge."""
    ny,n=vs.shape[:2]
    rng=np.random.default_rng(SEED+8204+i)
    ids=np.arange(n-1)
    count=n*ny
    j=np.arange(n,(ny-1)*n).reshape(ny-2,n)[:,:-1].flatten()
    f=np.stack((j,j+n,j+n+1,j+1),axis=1).tolist()
    fine=count+ids
    back=count+n-1+ids
    on_right=vs[0,1:]; on_left=vs[0,:-1]
    peak=rng.uniform(.31,.69,len(ids))[:,None]
    tips=on_left+(on_right-on_left)*peak
    tooth=rng.uniform(-.00145,.00139,len(ids))*DEPTH[i]
    tips[:,2]+=tooth*(1.-.58*clip(pack[0,1:]))
    toes=vs[0].copy()
    toes[:,:2]+=(toes[:,:2]-EYE[:2])*.026
    toes[:,2]-=DEPTH[i]*rng.uniform(.038,.045,(n,))
    for ring in [(ids,ids+n,fine),(fine,ids+n,ids+n+1,ids+1),
                 (ids,fine,ids+1,back+1,back)]:
        f.extend(np.stack(ring,axis=1).tolist())
    def extend(attr,spread=0.):
        a=attr[0]
        mid=a[:-1]+(a[1:]-a[:-1])*peak[:,0]+rng.uniform(-spread,spread,n-1)
        return np.concatenate((attr.ravel(),mid,a))
    return (np.concatenate((vs.reshape(-1,3),tips,toes)).tolist(),f,
            {'pack':extend(pack,.22),'light':extend(light,.043),
             'fall':extend(fall),'bedding':extend(bedding,.0007),
             'loose':extend(loose),'arrival':extend(arrival)})

def range_mesh(i):
    D=DEPTH[i]
    nx,ny=GRIDS[i]
    N=nx+1
    rng=np.random.default_rng(SEED+i)
    # Spend most of our vertices on the visible angle and upper slopes.
    a=np.linspace(0,1,N)
    # Beyond the field of S1 the two lower spurs wrap far enough east
    # to continue behind the tower for the whole move of S2.
    a=np.interp(a,[0,.036,.937,.95,1.],
      [SKYLINES[i][0][0],-.028,1.046,(1.082,1.117,1.136)[i],SKYLINES[i][-1][0]])
    b=np.linspace(0,1,ny+1)
    b=np.interp(b,[0,.16,.56,.84,.93,1.],[0,.019,.103,.211,.30,(.592,.516,.433)[i]])
    x,t=np.meshgrid(a,b)
    x+=rng.uniform(-.27,.27,x.shape)*np.gradient(x,axis=1)
    t+=rng.uniform(-.21,.21,t.shape)*np.gradient(t,axis=0)*(t>0)
    def n(x,y,sm=True): return field(rng,x,y,sm)
    # Resistant spine. Convolve the crest by ever wider kernels away from
    # the summit, where walls break into buttresses, then terminal scree fans.
    wave=n(x*11,t*8)
    wind=n(x*4,t*2)
    u=x-t*(.23+.28*wind)+.004*wave+.0014*n(x*48,t*25)
    h=clip(t*22)
    crest=np.interp(x,*np.transpose(SKYLINES[i]))
    skirt=sum(np.interp(x+t*k*.167,*np.transpose(SKYLINES[i])) for k in range(-3,4))/7
    crest=crest*(1-h)+skirt*h
    crest+=.008*n(u*53,t*19,False)+.005*n(u*151,t*41,False)+.0024*n(u*410,t*89,False)+.0011*n(u*805,t*144,False)
    rise=crest-t
    cut,fill,loose,arrival=gullies(x,t,i)
    # Beds are oblique to the valley and broken into strips by inclined joints.
    bed=rise+.40*x+.009*n(x*29,t*12)
    block=n(u*23,t*8,False)
    ramp=n(u*85,t*28,False)
    shelf=n(u*35,bed*59,False)
    tooth=n(u*227,bed*112,False)
    fault=abs(n(u*34,t*10,False))
    cliff=.029*block-.018*fault+.008*ramp+.005*shelf+.002*tooth-cut
    # Limit lateral folding where the view grazes the east and west faces.
    edge=clip((abs(x-.5)-.36)*6.3)
    lee=interp(clip(1-abs(x-.012)*14))*clip(1.-t*3.)
    amplitude=(1.-.51*edge)*(1.-.91*lee if i==1 else 1.)
    relief=.018*wave-cliff
    d=1.-.98*t+relief*amplitude
    z=rise+.008*block+.003*ramp+.003*shelf-cut-.002*abs(n(u*110,bed*74,False))
    z-=.0017*n(u*337,bed*128,False)
    # On the west, a broad hanging field fills the gully between the cliff teeth.
    if i==1:
        z=.57*lee*(.315+.96*(x-.012)-t+.004*block+.0019*shelf)+z*(1-.57*lee)
    # Keep the upper crest unfolded in bearing, especially on the steep horns.
    # The lower slopes can still overlap each other in broader buttresses.
    lateral=(x-.5)/LENS_RATIO*(1-.78*t+relief*amplitude*(.45+.55*np.maximum(clip(1-t*26),edge)))+t*(.17+.28*wind)+.005*clip(30*t)*wave
    p=EYE[:2]+D*(lateral[...,None]*RIGHT+d[...,None]*FWD)
    vs=np.dstack((p,np.maximum(-101.+wave,EYE[2]+D*z)))
    # Estimate exposure, catchment and connected areas of packed snow.
    normal=np.cross(np.gradient(vs,axis=0),np.gradient(vs,axis=1))
    normal/=np.maximum(np.linalg.norm(normal,axis=2,keepdims=True),1e-6)
    slope=normal[:,:,2]
    pack=.42+.74*(slope-.55)+.32*n(x*19,t*9)+.15*tooth+fill-.21*block
    pack+=.58*clip(1-t*38)+.41*clip(t*8-.79)+(.163,.078,.013)[i]
    # Streamers of snow collect in the lee of each peak and run
    # off into the col. The scoured windward broad faces stay exposed.
    breeze=n(x*9.-t*4.1,t*6.6)
    bowl=n(u*14+t*8,t*11)
    pack+=.215*breeze+.13*bowl
    # Small tributary couloirs enter at an angle, under a lip of darker rock.
    # A few broader hanging snowfields interrupt the joints either side.
    flutes=np.random.default_rng(SEED+8721+i)
    for k in range((29,24,13)[i]):
        c=FEATURES[i][k%len(FEATURES[i])]+flutes.uniform(-.023,.029)
        v=t-flutes.uniform(.0,.064)
        d=x-c-v*flutes.uniform(-.17,.5)-.0021*ramp-.0014*wave
        w=flutes.uniform(.0024,.0096)
        strip=clip(1-abs(d)/(w*(.38+.78*clip(v*14))))*clip(v*91)*clip((flutes.uniform(.053,.19)-v)*36.)
        pack+=strip*1.04
        cliff-=strip*.0042
        # Compacted chutes are made up of shallow steps in the rock.
        illum_step=strip if k==0 else np.maximum(illum_step,strip)
    if i==1:pack+=.221*lee
    illum=.82-.211*normal[:,:,0]+.135*slope+.089*block+.061*shelf
    illum+=.101*breeze+.076*wind+.29*illum_step
    # A lower spur of bedrock emerges at the foot of the nearest wall.
    if i==2:
        shoulder=clip((t-.056+.034*wave+.021*block)*22)
        illum*=1.-.29*shoulder
        pack-=.22*shoulder
    streak=avalanche_fans(i,x,t,pack,illum)
    face=cirque_erosion(i,x,t,z,pack,illum,cliff)
    vs[:,:,:2]=EYE[:2]+D*(lateral[...,None]*RIGHT+(1.-.98*t+(.018*wave-cliff)*amplitude)[...,None]*FWD)
    k=(.467,.706,.687)[i]
    illum=(1.08,.901,.775)[i]+(illum-1.)*k
    if i==0:
        # Snow in the broad hanging basin on the high divide. Its
        # eastern margin falls behind the next knife edge.
        basin=clip(1.35-abs(x-.284-.23*t)/.141-abs(t-.111)/.124+.235*wave)
        illum+=.25*basin
        pack+=.37*basin
    verts,faces,attr=spines(i,vs,pack,illum,streak,face,loose,arrival)
    # Track the snow-filled low channels separately from ledge dust.
    d=np.maximum(illum_step,clip(fill))
    if i==0:d=clip(d+.54*basin)
    attr['chute']=np.concatenate((d.ravel(),(d[0,:-1]+d[0,1:])*.5,d[0]))
    # Seven zones of wind erosion. Actual surface deposition only,
    # concentrated just below the lip, feathered down the lee slope.
    a=np.zeros_like(x)
    for c,w,h in (((.237,.119,.094),(.437,.096,.052),(.932,.086,.081)),
                  ((.32,.122,.068),(.926,.084,.066)),
                  ((.18,.124,.046),(.892,.104,.067)))[i]:
        a=np.maximum(a,clip(1.26-abs(x-c)/w-abs(t-.009+.006*ramp)/h))
    attr['gust']=np.concatenate((a.ravel(),(a[0,:-1]+a[0,1:])*.5,a[0]))
    mineral=alpine_material(i)
    scarps(i,x,vs,mineral)
    cornices(i,x,vs,mineral)
    islands(i,x,vs,pack,mineral)
    talus(i,vs,streak,pack,mineral)
    runnels(i,x,vs,mineral)
    ob=mesh(['High divide','Hanging valley','North buttress'][i],verts,
         faces,[mineral],True,attrs=attr)
    for poly in ob.data.polygons[-nx:]:poly.use_smooth=False

# --- CUT THROUGH THE SPUR -------------------------------------------------
def smooth(a): return interp(max(0.,min(1.,a)))

def ground(x,y):
    a=max(0.,abs(x)-XS[1])
    b=max(0.,y-YS[1])
    c=max(0.,FRONT-y)
    r=a+b
    breaks=.29*sin(x*1.4+y*.9)+.51*sin(x*.84-y*1.19)+.72*sin(y*.56+.23*x)
    return base.grade(x,y)-.53*a*a/(a+1.)-.41*b*b/(b+1.)-.035*c+smooth(r/3.)*breaks

def road(t):
    # Leave room to turn at the gate. The road narrows downhill.
    return (sum(base.GATE)/2.+.78+3.32*math.tanh(.129*t),3.24-.65*math.tanh(t*.24))

def shoulder(t,side):
    c,w=road(t)
    return c+side*w+.063*sin(4.*t+side)+.059*sin(7.3*t-1.5*side)

def drift(x,y):
    t=FRONT-y
    z=ground(x,y)
    if t<=0: return z,0.
    c,w=road(t)
    s=1 if x>c else -1
    m=x-c
    dx=(x-shoulder(t,s))*s
    taper=smooth(t/.55)
    rut=exp(-((abs(m)-base.WHEEL_Y)/.155)**2)
    roadbed=exp(-(abs(m)/(w-.51))**8) if abs(m)<10 else 0.
    comb=sin(12*y-2.4*x+1.58*sin(3*y+.85*x))
    crack=sin(36*y-8.2*x+2.8*sin(7*x+8*y))
    h=.031*comb+.014*crack+.029*sin(x*4.7+y*4.)+.009*sin(42*x-20*y)
    h=h*(1.-.74*roadbed)-.039*rut
    mud=roadbed*(.115+.34*rut)
    if -2.<dx<3.:
        width=.87+.12*cos(2.15*t-3*s)+.085*sin(3.7*t)
        bulk=(.84+.092*sin(4.14*t+2.5*s)+.113*sin(1.8*t-.94*s)+.027*crack)
        # Plough blade face inside, slumped cap and feathered drifts outside.
        bank=math.exp(-abs(dx/(width*(.64 if dx<0 else 1.19)))**2.53)
        brash=exp(-((dx+.49)/.36)**2)
        g=0.
        for ss,t0,r,h0 in GOUGES:
            if ss==s and abs(t-t0)<r:
                g+=h0*sqrt(1-((t-t0)/r)**2)*exp(-((dx+.36)/.34)**2)
        windslab=.115*exp(-((dx-.52)/.86)**2)*exp(-((t-1.96)/1.21)**2)
        if s==1:
            # a scoop cut into the near crest
            bulk-=.094*exp(-((t-1.32)/.28)**2)
            windslab+=.092*exp(-((dx-1.01)/.43)**2)*exp(-((t-.85)/.88)**2)
        h+=windslab+bulk*bank+(.065*comb+.033*crack)*brash-g
        mud+=brash*(.32+.207*sin(4.31*t)+.14*crack)+.04*bank+g
    camfade=1.-.63*smooth((t-3.6)*.78)
    return z+h*taper*camfade*smooth((53.-t)*.20),min(.94,mud)*taper

def cut_material(name,rgb,shade,rough,scale,amplitude,soil=False,ice=False):
    """Crushed grain, loose mottling and a second roughness scale."""
    m=mat(name,rgb,rough)
    nt=m.node_tree
    def node(t):return nt.nodes.new('ShaderNode'+t)
    def connect(s,t):nt.links.new(s,t)
    bs=nt.nodes.get('Principled BSDF')
    pos=node('NewGeometry')
    vec=node('VectorMath');vec.operation='MULTIPLY'
    connect(pos.outputs['Position'],vec.inputs[0])
    vec.inputs[1].default_value=(.84,1.14,1.43 if soil or rough>.74 or rough==.55 else 2.66)
    def mottling(scale,detail):
        f=node('TexNoise')
        connect(vec.outputs[0],f.inputs['Vector'])
        f.inputs['Scale'].default_value=scale
        f.inputs['Detail'].default_value=detail
        f.inputs['Roughness'].default_value=.613
        return f.outputs[0]
    broad=mottling(scale,5.)
    grit=mottling(scale*10,2.9)
    mask=node('Math');mask.operation='MULTIPLY_ADD'
    connect(broad,mask.inputs[0]);mask.inputs[1].default_value=2.54;mask.inputs[2].default_value=-.83
    mix=node('MixRGB')
    mix.inputs[1].default_value=(*rgb,1);mix.inputs[2].default_value=(*shade,1)
    connect(mask.outputs[0],mix.inputs[0])
    color=mix.outputs[0]
    if soil:
        a=node('Attribute');a.attribute_name='RIDGE_sand'
        dust=node('Math');dust.operation='MULTIPLY'
        connect(a.outputs['Fac'],dust.inputs[0]);connect(mask.outputs[0],dust.inputs[1])
        fac=node('Math');fac.operation='MULTIPLY';fac.inputs[1].default_value=1.54
        connect(dust.outputs[0],fac.inputs[0])
        stains=node('MixRGB');stains.inputs[2].default_value=(.113,.093,.073,1.)
        connect(fac.outputs[0],stains.inputs[0]);connect(color,stains.inputs[1])
        color=stains.outputs[0]
    # Rust, oil and old snow compressed in the shear planes. The
    # streaks run out into patches of rougher, pale dry snow.
    if name in ('Wind slab','Crushed corn snow','Sand and salt','Shale','Blasted dolomite','Wet slate'):
        plane=node('VectorRotate');plane.rotation_type='Y_AXIS'
        connect(pos.outputs['Position'],plane.inputs['Vector'])
        plane.inputs['Angle'].default_value=-.246
        lam=node('VectorMath');lam.operation='MULTIPLY'
        connect(plane.outputs[0],lam.inputs[0])
        lam.inputs[1].default_value=(.81,1.35,7.8)
        line=node('TexNoise');connect(lam.outputs[0],line.inputs[0])
        line.inputs['Scale'].default_value=5.21
        line.inputs['Detail'].default_value=4.1
        line.inputs['Distortion'].default_value=.46
        scar=node('Math');scar.operation='MULTIPLY_ADD';scar.use_clamp=True
        connect(line.outputs[0],scar.inputs[0])
        scar.inputs[1].default_value=9.
        scar.inputs[2].default_value=-5.12
        pockets=node('Math');pockets.operation='MULTIPLY'
        connect(scar.outputs[0],pockets.inputs[0])
        connect(mask.outputs[0],pockets.inputs[1])
        fleck=node('MixRGB')
        connect(pockets.outputs[0],fleck.inputs[0])
        connect(color,fleck.inputs[1])
        if rough>.71 or name in ('Sand and salt','Crushed corn snow'):
            fleck.inputs[2].default_value=(.191,.148,.107,1.)
        else:fleck.inputs[2].default_value=(.425,.354,.281,1.)
        color=fleck.outputs[0]
    # Grit at the millimetre scale. The darker inclusions concentrate
    # on blade-compressed faces, never on a clean crest or smooth ice.
    if not ice:
        speckle=mottling(scale*5.26,3.7)
        bite=node('Math');bite.operation='MULTIPLY_ADD';bite.use_clamp=True
        connect(speckle,bite.inputs[0]);bite.inputs[1].default_value=-10.2;bite.inputs[2].default_value=3.89
        dark=node('MixRGB');dark.blend_type='MULTIPLY'
        connect(bite.outputs[0],dark.inputs[0])
        connect(color,dark.inputs[1])
        dark.inputs[2].default_value=(.61,.604,.596,1.) if soil else (.407,.369,.324,1.)
        color=dark.outputs[0]
    fine=node('Math');fine.operation='MULTIPLY_ADD'
    connect(grit,fine.inputs[0]);fine.inputs[1].default_value=.757;fine.inputs[2].default_value=.63
    pearl=node('MixRGB');pearl.blend_type='MULTIPLY';pearl.inputs[0].default_value=1.
    connect(color,pearl.inputs[1]);connect(fine.outputs[0],pearl.inputs[2])
    connect(pearl.outputs[0],bs.inputs['Base Color'])

    change=node('Math');change.operation='MULTIPLY_ADD'
    connect(grit,change.inputs[0]);change.inputs[1].default_value=.632;change.inputs[2].default_value=rough-.316
    connect(change.outputs[0],bs.inputs['Roughness'])
    for f,d,strength in ((broad,amplitude,.53),(grit,amplitude*.11,.43)):
        b=node('Bump')
        b.inputs['Distance'].default_value=d
        b.inputs['Strength'].default_value=strength
        connect(f,b.inputs['Height'])
        if f==grit:connect(previous,b.inputs['Normal'])
        previous=b.outputs[0]
    # The top crust is a scattering coat on the mud, with some diffuse
    # return from the upper hemisphere in the shadow of the blade cut.
    if ice or soil or name in ('Crushed corn snow','Sand and salt'):
        lift=node('VectorMath');lift.operation='ADD'
        connect(previous,lift.inputs[0])
        lift.inputs[1].default_value=(-.07,.08,.22 if ice else .28)
        rotate=node('VectorMath');rotate.operation='NORMALIZE'
        connect(lift.outputs[0],rotate.inputs[0])
        previous=rotate.outputs[0]
    connect(previous,bs.inputs['Normal'])
    if ice:
        bs.inputs['IOR'].default_value=base.ICE_IOR
        bs.inputs['Specular IOR Level'].default_value=.53
        bs.inputs['Coat Weight'].default_value=.51
        bs.inputs['Coat Roughness'].default_value=.154
        bs.inputs['Coat IOR'].default_value=1.369
    return m

def palette():
    return [cut_material('Wind slab',base.SNOW_RGB,(.6,.62,.647),.79,9.1,.026,True),
            cut_material('Crushed corn snow',base.CRUST_RGB,(.696,.725,.749),.67,10.5,.014),
            cut_material('Sand and salt',(.207,.167,.136),(.718,.69,.626),.55,16,.013),
            cut_material('Shale',(.043,.039,.044),(.156,.141,.152),.67,8.5,.022),
            cut_material('Blasted dolomite',(.124,.134,.147),(.275,.248,.211),.69,7.5,.014),
            cut_material('Wet slate',(.021,.022,.024),(.079,.091,.087),.42,11.,.021),
            cut_material('Glacier glass',(.233,.271,.287),(.533,.588,.61),.236,6.3,.008,ice=True),
            cut_material('Frost split',(.42,.55,.60),(.76,.795,.823),.355,14.,.005,ice=True),
            mat('Sedge straw',(.258,.157,.066),.78),mat('Sedge ochre',(.412,.311,.147),.83),
            mat('Spent catkin',(.087,.052,.029),.74),
            cut_material('Ironstone',(.067,.038,.022),(.267,.147,.081),.498,17.,.012),
            cut_material('Lime seams',(.263,.218,.16),(.698,.714,.66),.539,22.,.008),
            cut_material('Rain crust',(.122,.192,.19),(.531,.661,.712),.18,10.,.004,ice=True),
            mat('Old seeds',(.369,.204,.071),.68)]

def shelf():
    # A single mesh around the hole. Include every breakpoint in grade().
    xs=[-87,-51,-33,-23,-18,-14,XS[0],-10.5,-8,-5,-3]
    xs+=list(np.linspace(-2.25,1.04,77))+list(np.linspace(1.17,4.73,24))+list(np.linspace(4.85,7.89,73))
    xs+=[8.32,9.,9.5,10.,10.5,XS[1],14,18,23,33,51,87]
    ys=[-67,-49,-40,-34,-30,-27,-24,-22,-20,-19,-18,-17,-16,-15.5,-15,-14.6,-14.3]
    ys+=list(np.interp(np.linspace(0.,1.,85),[0.,.14,.86,1.],[FRONT-4.,FRONT-2.61,FRONT-.54,FRONT]))+[-7.5,9.,YS[1],11,13,16,19,24,35,58]
    v=[]; idx={}; sand=[]; f=[]
    rng=Random(SEED+663)
    for j,y in enumerate(ys):
        for i,x in enumerate(xs):
            if XS[0]<x<XS[1] and FRONT<y<YS[1]: continue
            t=max(0,FRONT-y)
            offset=road(t)[0]-road(0.)[0]
            xx=x+offset*smooth((XS[1]-abs(x))/5.7)
            yy=y
            if .47<t<3.51 and -2.32<xx<8.83:
                xx+=rng.uniform(-.0085,.0085)
                yy+=rng.uniform(-.0069,.0069)
            z,mud=drift(xx,yy)
            idx[j,i]=len(v)
            v.append((xx,yy,z));sand.append(mud)
    for j,y in enumerate(ys[:-1]):
        for i,x in enumerate(xs[:-1]):
            if XS[0]<=x<XS[1] and FRONT<=y<YS[1]:continue
            f.append((idx[j,i],idx[j,i+1],idx[j+1,i+1],idx[j+1,i]))
    from mathutils.bvhtree import BVHTree
    global GROUND_TREE
    GROUND_TREE=BVHTree.FromPolygons(v,f)
    mesh('Cut and shoulder',v,f,[PALETTE[0]],True,attrs={'sand':sand})

class Batch:
    """Many distinct fragments, one batch per job. Points in world space."""
    def __init__(self):
        self.v=[]; self.f=[]; self.mi=[]
    def face(self,ids,m):
        self.f.append(tuple(ids))
        self.mi.append(m)
    def strip(self,a,b,n,m,closed=True):
        for j in range(n if closed else n-1):
            k=(j+1)%n
            self.face((a+j,a+k,b+k,b+j),m)
    def finish(self,name,smooth=False):
        return mesh(name,self.v,self.f,PALETTE,smooth,self.mi)

def fragment(batch,r,x,y,z,a,b,c,theta,m,tilt=0.,n=5,cap=None):
    # angular, with break across the dip. c is the height exposed.
    u=r.uniform
    o=len(batch.v)
    h=sin(theta); k=cos(theta)
    ring=[]
    for i in range(n):
        t=(i+u(-.22,.22))*2*pi/n
        ring.append((a*cos(t)*u(.83,1.2),b*sin(t)*u(.83,1.16)))
    dx=u(-.35,.35)*a; dy=u(-.28,.28)*b
    upper=u(.22,.88)
    def pt(px,py,pz):
        batch.v.append((x+k*px-h*py,y+h*px+k*py,z+pz+px*tilt))
    for px,py in ring:pt(px,py,-1.22*c)
    for px,py in ring:
        pt(px*upper+dx,py*upper+dy,c*(1+u(-.23,.16)))
    batch.strip(o,o+n,n,m)
    batch.face(reversed(range(o,o+n)),m)
    if cap is None:
        batch.face(range(o+n,o+2*n),m)
    else:
        for px,py in ring:
            pt(px*upper*u(.9,1.38)+dx,py*upper*u(.9,1.34)+dy,c*u(1.14,1.43))
        batch.strip(o+n,o+2*n,n,cap)
        pt(dx,dy,c*1.6)
        for i in range(n):batch.face((o+n*2+i,o+n*2+(i+1)%n,o+3*n),cap)

def sedge():
    """Tufted sedges on exposed shale. Two independent gust responses.
    For the farm, the response is baked directly to relative shape keys.
    """
    rng=Random(SEED+921);u=rng.uniform
    b=Batch()
    bends=[[],[]]
    # At the lip of the two scarps and down along the blade scrape
    anchors=[(-1,.78,.132),(1,1.08,-.04),(-1,1.45,-.16),(-1,1.55,.16),
             (1,.89,-.34),(-1,2.22,.34),(1,1.49,-.08),(-1,.75,-.84)]
    for j in range(SEDGE):
        if j<len(anchors):s,t,offset=anchors[j]
        else:s,t,offset=rng.choice((-1,1)),u(1.94,15.),u(.25,1.03)
        x=shoulder(t,s)+offset
        y=FRONT-t
        flat=j<FLAT
        for k in range(rng.randint(17,31) if j<len(anchors) else rng.randint(6,10)):
            xx=x+u(-.071,.071);yy=y+u(-.067,.067)
            z=surface(xx,yy)-.024
            group=rng.randint(0,1)
            h=u(.059,.249)
            dx=u(.26,1.09)*h if flat else u(-.37,.46)*h
            dy=u(-.42,.69)*h
            dz=u(.37,.92)*h if flat else h
            seed=rng.random()<.17
            matnum=rng.choice((8,8,9,10))
            width=u(.0015,.0048)
            bend=u(.27,.85)
            phase=u(-2.1,2.1)
            def point(a,r):
                ang=cos(a*1.62+phase)
                o=len(b.v)
                tip=h*a**2*(.32 if group else .277)
                for k in range(3):
                    th=2*pi*k/3+ang
                    p=(xx+dx*a**1.56+r*cos(th),yy+dy*a**1.34+r*sin(th),
                       z+dz*(a+bend*sin(a*2.49)*.34))
                    b.v.append(p)
                    bends[group].append((len(b.v)-1,tip))
                return o
            segs=5 if j<len(anchors) else 3
            for k in range(segs+1):
                a=k/segs
                o=point(a,width*(1.-.89*a))
                if k:b.strip(o-3,o,3,matnum)
            if seed:
                base0=point(.79,width*.55)
                for a,w in [(.86,1.73),(.96,1.4),(1.01,.22)]:
                    o=point(a,width*w)
                    b.strip(o-3,o,3,10 if a<.9 else 9)
    ob=b.finish('Gust bent sedge')
    ob.shape_key_add(name='RIDGE_Calm')
    for group,lst in enumerate(bends):
        sk=ob.shape_key_add(name='RIDGE_Bend %d'%group)
        for ind,tip in lst:
            p=sk.data[ind].co
            p.x+=tip*base.WIND[0]
            p.y+=tip*(base.WIND[1]+group*.29)
            p.z-=tip*(.72+.23*group)
        for f in range(1,124,3):
            a=f-2.32*group
            w=sum((.58 if i!=1 else .76)*exp(-((a-g)/6.72)**2) for i,g in enumerate(base.GUSTS))
            sk.value=max(.0,min(1.,.143+.079*sin(a*.74)+.061*sin(a*1.87)+w))
            sk.keyframe_insert(data_path='value',frame=f)

    ob.data.shape_keys.name='RIDGE_Culms'
    ob.data.shape_keys.animation_data.action.name='RIDGE_Weather through sedge'

def winter_sedge(tree):
    """Frost-rimmed panicles and broken flag leaves on the two exposed
    crests. Bend by integrating the changing tangent along each stalk.
    The roots and the first snowbound joint are stationary."""
    from mathutils import Matrix,Vector
    rng=Random(SEED+630);u=rng.uniform
    patches=[
      (-.78,1.108,.19),(-.639,1.224,.094),(-.346,1.238,.112),
      (-.163,1.466,.135),(-.135,1.56,.217),(-.041,.871,.308),
      (-.033,.897,.167),(.202,1.41,.131),(.28,1.154,.147),
      (.65,1.938,.185),(.876,2.346,.255),
      (5.844,1.103,.088),(6.05,1.152,.126),(6.201,1.233,.248),
      (6.245,1.266,.128),(6.391,1.423,.244),(6.828,1.714,.183),(7.1,1.165,.227)]
    b=Batch()
    bends=[[],[],[],[]]
    for j,(x,t,size) in enumerate(patches):
        heft=u(.68,1.19)
        yaw=u(-.41,.17)
        for k in range(rng.randint(6,9)):
            xx=x+u(-.043,.038);yy=-10.-t+u(-.024,.033)
            # Emerge through the crust rather than the buried rubble.
            anchor=tree.ray_cast((xx,yy,2.),(0,0,-1))[0]
            if not anchor:continue
            anchor.z-=.028
            group=(j+rng.choice([0,0,0,1,2]))%4
            has_seed=k==0 or rng.random()<.122
            length=size*(u(.93,1.28) if has_seed else u(.43,1.13))
            bearing=yaw+u(-.74,.73)
            tilt=u(.03,.58) if has_seed else u(-.49,.89)
            bend=u(.47,1.12) if has_seed else u(.39,1.82)
            curl=u(-.42,.62)
            radius=u(.0016,.0027) if has_seed else u(.002,.005)
            rind=rng.choice((8,8,9,9,10,14))
            width=.76 if has_seed else .39
            phase=u(0.,pi)
            power=.71*heft*u(.72,1.34)
            p=anchor.copy(); windy=anchor.copy()
            shape=[(0.,1.),(.24,.93),(.51,.77),(.75,.58),(1.,.05)]
            if has_seed:
                shape=[(0.,1.),(.27,.84),(.54,.77),(.76,.66),(.814,2.5),(.887,3.22),(.959,2.5),(1.,.27)]
            for l,(a,w) in enumerate(shape):
                h=(a+shape[l-1][0])*.5
                th=tilt+h*bend
                az=bearing+h*curl
                tangent=Vector((cos(az)*sin(th),sin(az)*sin(th),cos(th)))
                sway=Matrix.Rotation(power*h**1.24,3,Vector((-.21,1.,.0)))
                if l:
                    distance=length*(a-shape[l-1][0])
                    p+=tangent*distance
                    windy+=(sway@tangent)*distance
                frame=tangent.to_track_quat('Z','Y')
                o=len(b.v)
                for z in range(3):
                    phi=2*pi*z/3+phase+h*.62
                    r=radius*w*u(.77,1.16)
                    delta=frame@Vector((r*cos(phi),width*r*sin(phi),0))
                    b.v.append(tuple(p+delta))
                    bends[group].append((o+z,windy+sway@delta))
                if l:
                    for z in range(3):
                        nxt=(z+1)%3
                        mi=rind
                        if has_seed and a>=.814:
                            mi=14 if z!=1 else 9
                            if z==2 and rng.random()<.69:mi=7
                        elif z==2 and rng.random()<.13:mi=1
                        b.face((o-3+z,o-3+nxt,o+nxt,o+z),mi)
                if l==len(shape)-1:b.face(range(o,o+3),mi)
    ob=b.finish('Iced seed heads',True)
    ob.shape_key_add(name='RIDGE_Still')
    for group,joints in enumerate(bends):
        sk=ob.shape_key_add(name='RIDGE_Whip '+str(group))
        for idx,co in joints:sk.data[idx].co=co
        for f in range(-3,126,2):
            t=f-group*1.37
            gust=sum(w*exp(-((t-g)/6.5)**2) for w,g in zip((.66,.78,.65),base.GUSTS))
            w=.178+.106*sin(t*.509+group)+.052*sin(t*1.059)+gust
            sk.value=max(.01,min(.998,w))
            sk.keyframe_insert(data_path='value',frame=f)
    ob.data.shape_keys.name='RIDGE_Spikelets'
    ob.data.shape_keys.animation_data.action.name='RIDGE_Wind across the cut'


def surface(x,y):
    hit=GROUND_TREE.ray_cast((x,y,3.),(0,0,-1))[0]
    return hit.z if hit else drift(x,y)[0]

def pillow(batch,rng,x,y,z,a,b,h,theta,m):
    """Snow spatters with broken rims, often fused to the lip of a rut."""
    o=len(batch.v);u=rng.uniform
    n=rng.randint(6,9)
    cx=cos(theta);sy=sin(theta)
    tilt=u(-.41,.41)
    vx=u(-.29,.29);vy=u(-.34,.34)
    for i,(height,w) in enumerate(((-1.64,.71),(-.08,1.09),(.57,.885),(.94,.49))):
        for j in range(n):
            t=2*pi*(j+u(-.125,.125))/n
            d=w*u(.854,1.102)
            px=a*(d*cos(t)+vx*height)
            py=b*(d*sin(t)+vy*height)
            batch.v.append((x+px*cx-py*sy,y+py*cx+px*sy,z+h*(height+u(-.12,.11))+px*tilt))
        if i:batch.strip(o+(i-1)*n,o+i*n,n,m)
    batch.face(range(o+3*n,o+4*n),m)
    batch.face(reversed(range(o,o+n)),m)


def boulders():
    rng=Random(SEED+320);u=rng.uniform
    b=Batch()
    for j in range(BOULDERS):
        s=rng.choice((-1,1));t=u(2.92,5.26) if j<12 else u(4.4,23)
        x=shoulder(t,s)+s*u(.29,1.74);y=FRONT-t
        z=surface(x,y)
        size=u(.11,.376)
        fragment(b,rng,x,y,z-.08,size,size*u(.54,.83),size*u(.54,1.25),
                 u(-.43,.44),rng.choice((3,3,4,5)),u(-.45,.18),rng.randint(5,8),rng.choice((0,1,1,None)))
    b.finish('Bedding blocks')

def ledge_rime(seams,points,offset,n,rng):
    """Broken comb of white salt and frost on the protruding face of a bed."""
    u=rng.uniform
    # Follow actual vertices of the upper break in the ring.
    length=rng.randint(3,6)
    head=rng.randint(n//2,n-2)
    nring=4
    for j in range(2*length+1):
        index=(head+j//2)%n
        p=np.array(points[offset+2*n+index])
        up=np.array(points[offset+3*n+index])
        e=np.array(points[offset+2*n+(index+1)%n])-p
        if j%2:
            frac=u(.26,.77)
            p+=e*frac
            up+=(np.array(points[offset+3*n+(index+1)%n])-up)*frac
        e/=max(np.linalg.norm(e),.001)
        side=np.cross(e,np.array((0.,0.,1.)))
        side/=max(.001,np.linalg.norm(side))
        k=len(seams.v)
        size=u(.001,.010)*(.12+.83*sin(pi*j/(length*2)))
        for l in range(nring):
            theta=2*pi*l/nring
            q=p+(up-p)*u(.025,.72)+size*(side*(cos(theta)+.015)+np.array((0,0,sin(theta))))*u(.77,1.29)
            seams.v.append(q)
        if j:seams.strip(k-nring,k,nring,rng.choice((0,1,1,6,7)))
        else:seams.face(reversed(range(k,k+nring)),1)
    seams.face(range(k,k+nring),1)

def road_ledges():
    """Blasted and freeze-spalled rock at two different levels on the bend.
    Contours are common to each stack. The seams open as the faces weather.
    """
    b=Batch();cap=Batch();ice=Batch();seams=Batch()
    weather=Random(SEED+7189)
    rng=Random(SEED+7192); u=rng.uniform
    for j,(x,y,top,a,w,theta,dip,layers) in enumerate(LEDGES):
        A=cos(theta);B=sin(theta)
        n=rng.randint(13,21)
        ring=[]
        for k in range(n):
            t=(k+u(-.23,.23))*2*pi/n
            d=u(.85,1.12)
            rx=math.copysign(abs(cos(t))**.74,cos(t))*a*d
            ry=math.copysign(abs(sin(t))**.71,sin(t))*w*d
            ring.append((rx,ry,u(-.034,.019)*a/.34))
        radd=u(-.095,.095)
        def pt(rx,ry,dz):
            return (x+A*rx-B*ry,y+B*rx+A*ry,top+rx*dip+ry*radd+dz)
        z=0.
        for i in range(layers):
            thick=u(.026,.076) if i<layers-1 else .43
            m=rng.choice((3,3,4,5,3))
            dx=u(-.029,.029)+z*.33
            dy=u(-.019,.013)+.023*sin(7.4*i+j)
            start=len(b.v)
            for idx,(h,f) in enumerate(((-1.05,.89),(-.83,1.),(-.176,1.),(.0,.93))):
                o=len(b.v)
                for rx,ry,q in ring:
                    v=f*u(.939,1.09)*(1.+.105*sin(21*rx+i*.57))
                    b.v.append(pt(dx+rx*v,dy+ry*v,z+q+thick*(h+u(-.083,.04))))
                if idx:b.strip(o-n,o,n,5 if idx==1 and i>0 else m)
            b.face(reversed(range(start,start+n)),5)
            b.face(range(start+3*n,start+4*n),m)
            if i<layers-1:ledge_rime(seams,b.v,start,n,weather)
            z-=thick*.95
        # Feathery weather cap with a short overhang on the downwind edge
        cap_h=u(.046,.108)
        for i,(h,f) in enumerate(((-.48,.89),(.038,1.039),(.37,1.06),(.76,.97),(.98,.74),(1.11,.41))):
            o=len(cap.v)
            for k,(rx,ry,q) in enumerate(ring):
                v=f*(1.+.061*sin(k*2*pi/n*3+.42*j))+.026*cos(ry*21.+i*.61)
                cap.v.append(pt(rx*v+.04*h,ry*v,cap_h*h+q*(1.-.79*h)+.007*cos(21*rx-i*.49)))
            if i:cap.strip(o-n,o,n,0 if i>=2 else 1)
            else:cap.face(reversed(range(o,o+n)),1)
        cap.face(range(o,o+n),0)
        # Short broken icicles and pale rime just below the forward edge
        for k in range(n//2,n-1):
            if rng.random()>.46:continue
            rx,ry,q=ring[k]
            for _ in range(rng.randint(1,4)):
                length=u(.038,.125)
                radius=u(.005,.014)
                px,py,pz=pt(rx+u(-.031,.031),ry*.94,q+.027)
                for sec,(drop,f) in enumerate(((1.,.18),(.58,.59),(.32,.74),(.04,1.37))):
                    o=len(ice.v)
                    for l in range(5):
                        t=2*pi*l/5+drop*.48
                        r=radius*f*u(.86,1.17)
                        ice.v.append((px+r*cos(t)+.013*drop,py+r*sin(t)-.019*drop,pz-length*drop))
                    if sec:ice.strip(o-5,o,5,6 if sec<3 else 7)
                    else:ice.face(reversed(range(o,o+5)),6)
                ice.face(range(o,o+5),7)
    seams.finish('Joint deposits',True)
    b.finish('Spalled slate')
    cap.finish('Weather ledges',True)
    ice.finish('Rime fingers',True)

def comb_ice():
    """A returning lip and pendant chandeliers on the undercut slate.
    Sample the actual overhang, along the front contour of its cap."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    rng=Random(SEED+294)
    u=rng.uniform
    cap=COLL.objects.get('RIDGE_Weather ledges').data
    tree=BVHTree.FromPolygons([v.co[:] for v in cap.vertices],[tuple(f.vertices) for f in cap.polygons])
    lip=Batch();ice=Batch()
    for j,(xx,span,z) in enumerate(((-.567,.394,.89),(-.958,.328,.9),(6.579,.341,.971))):
        # Trace the advancing edge as a set of intersecting downward rays.
        path=[]
        count=26
        for k in range(count):
            x=xx+span*k/(count-1)
            for y in np.arange(-11.68 if j==2 else -11.53,-10.75,.008):
                p=tree.ray_cast((x,y,z),(0,0,-1),.44)[0]
                if p is not None and p.z>.501:
                    path.append(p)
                    break
        first=True
        for k,p in enumerate(path):
            if first or (path[k-1]-p).length>.092:
                if not first:lip.face(reversed(range(o,o+n)),1)
                first=True
            profile=[(-.04,-.018,1),(-.042,.009,6),(-.039,.018,13),
                     (-.041,.028,7),(-.034,.044,0),(-.017,.05,0),
                     (.014,.045,0),(.048,.014,0),(.045,-.043,1),(-.005,-.072,1)]
            o=len(lip.v);n=len(profile)
            a=k/max(len(path)-1,1)
            scale=(.52+.54*sin(a*pi)+.23*sin(a*24+j)+u(-.15,.18))
            for ix,(dy,dz,mi) in enumerate(profile):
                lip.v.append((p.x+u(-.002,.002),p.y+dy*scale+u(-.004,.003),
                              p.z+dz*scale+u(-.004,.004)))
                if not first:
                    nxt=(ix+1)%n
                    lip.face((o-n+ix,o+ix,o+nxt,o-n+nxt),mi)
            if first:lip.face(range(o,o+n),1)
            first=False
            if rng.random()<.53:
                r=u(.0045,.011)
                length=u(.03,.094)*(1.+.26*sin(k*.47))
                root=Vector(lip.v[o+1])
                root.y+=.006
                for h,(frac,width) in enumerate(((1.,.11),(.89,.38),(.62,.61),(.23,.87),(.1,1.2),(-.19,1.41))):
                    e=len(ice.v)
                    for c in range(5):
                        theta=c*1.257+frac*.351
                        radius=r*width*u(.78,1.21)
                        ice.v.append((root.x+radius*cos(theta)+frac*.013,
                                      root.y+radius*sin(theta)-frac*.005,
                                      root.z-frac*length+u(-.002,.002)))
                    if h:ice.strip(e-5,e,5,13 if h<3 else rng.choice([6,6,7,7]))
                    else:ice.face(reversed(range(e,e+5)),6)
                ice.face(range(e,e+5),7)
        if not first:lip.face(reversed(range(o,o+n)),1)
    lip.finish('Returned lip',True)
    ice.finish('Underlip glaze',True)


def rubble():
    rng=Random(SEED+34);u=rng.uniform
    b=Batch();snow=Batch()
    debris=Batch()
    rr=Random(SEED+683)
    loc=[];sizes=[];angles=[];index=[]
    for j in range(36):
        fragment(debris,rr,0,0,0,1.,1.,1.,0,(3,4,5)[j%3],0,3+(j//3)%3)
    for j in range(CLUSTERS):
        s=rng.choice((-1,1))
        t=u(.56,2.42) if j<124 else u(1.38,18.7)
        x=shoulder(t,s)+s*rng.choice([u(-.88,-.20),u(.36,1.53)])
        y=FRONT-t
        for k in range(SHARDS//CLUSTERS+(j<SHARDS%CLUSTERS)):
            xx=x+u(-.115,.115);yy=y+u(-.128,.128)
            z=surface(xx,yy)
            size=.006+.031*rng.random()**2.8
            wid=size*u(.35,.89);height=size*u(.38,.88)
            yaw=u(-2.2,2.7);shade=rng.choice((3,3,4,4,5));dip=u(-.44,.16)
            sides=rng.randint(3,5)
            # Keep the more unusual spalls on the visible crest unique.
            # Repeat the less visible gravel with shared geometry instead.
            if (-.94<xx<1.05 and yy>-12.86) or (5.61<xx<7.32 and yy>-12.51):
                proto=b
            else:
                proto=Batch()
                loc.append((xx,yy,z-size*.12));sizes.append((size,wid,height))
                angles.append((0,-dip,yaw))
                index.append(shade-3+3*(sides-3)+9*rr.randrange(4))
            fragment(proto,rng,xx,yy,z-size*.12,size,wid,height,yaw,shade,dip,sides)
    chips('Scattered slate fines',debris,loc,sizes,angles,index)
    for j in range(BRASH):
        s=rng.choice((-1,1)); t=u(.7,3.8) if j<BRASH*.8 else u(3,13.)
        x=shoulder(t,s)+s*u(-.67,.3)
        y=FRONT-t
        z=surface(x,y)
        a=.009+.04*rng.random()**2.35
        pillow(snow,rng,x,y,z-a*.07,a,a*u(.54,1.04),a*u(.57,1.05),
                 u(-1.9,2.),2 if j<DIRTY else rng.choice([0,1,1,1,2]))
    b.finish('Slide gravel')
    snow.finish('Blade spill',True)

def plough_crust():
    """A blade pushes together thin sheets of refrozen road crust. The
    front half flakes off, the rounded edge stays packed with new snow."""
    rng=Random(SEED+1317);u=rng.uniform
    b=Batch()
    for j in range(FLOES):
        side=rng.choice([-1,1])
        t=u(.74,2.37)
        x=shoulder(t,side)+side*u(-.51,.24); y=FRONT-t
        # Oriented roughly with the hill, back broken into several lips.
        theta=u(-.77,.32) if side<0 else u(-.15,.62)
        z=surface(x,y)
        a=u(.045,.168)
        w=a*u(.34,.81)
        thickness=u(.031,.085)
        px=cos(theta);py=sin(theta)
        tilt=side*u(-.32,.21)
        lift=u(-.55,.25)
        for i in range(10):
            k=i/9.
            d=(k-.5)*2*a
            h=thickness*(.17+.86*sin(pi*k))*u(.74,1.15)
            wid=w*(.19+sin(pi*k)**.39)*u(.81,1.12)
            off=.18*sin(k*3.6)
            o=len(b.v)
            # fall through a thin wet basal seam, dirty strata and powder
            section=[(-.62,-1.4),(-1.02,-.29),(-1.06,.041),(-.88,.17),
                     (-.92,.46),(-.76,.59),(-.69,.79),(-.17,.95),(.61,.56),(.88,-.72)]
            for s,(p,q) in enumerate(section):
                f=wid*(p+off+u(-.096,.075))
                x1=x+d*px-f*py
                y1=y+d*py+f*px
                base_z=surface(x1,y1)
                fold=z+tilt*d+lift*f
                z1=base_z+max(-.028,min(.034,(fold-base_z)*.46))+h*(q+u(-.104,.116))-.013
                if q<-.62:z1=min(z1,base_z-.018)
                b.v.append((x1,y1,z1))
            n=len(section)
            if i==0:b.face(range(o,o+n),1)
            if i==9:b.face(reversed(range(o,o+n)),1)
            if i:
                for m,shade in enumerate((1,2,6,1,1,7,0,0,1,2)):
                    nxt=(m+1)%n
                    b.face((o-n+m,o+m,o+nxt,o-n+nxt),shade)
    b.finish('Blade scales',True)

def windridges():
    rng=Random(SEED+185);u=rng.uniform
    batch=Batch()
    for j in range(WINDROWS):
        s=rng.choice((-1,1));t=u(.94,4.18)
        x=shoulder(t,s)+u(-1.11,1.35)
        length=u(.43,1.25); wid=u(.064,.21); height=u(.027,.077)
        yaw=u(.08,.35)
        for i in range(11):
            a=i*.1
            xx=x+length*(a-.5)
            yy=FRONT-t+length*(a-.5)*yaw+sin(a*4.)*.051
            o=len(batch.v)
            for cross,k in [(-1.,-.28),(-.29,.48),(.22,1),(.39,.85),(1.,-.36)]:
                y=yy+cross*wid
                z=surface(xx,y)+height*(k*sin(pi*a)-.26)
                batch.v.append((xx,y,z))
            if i:batch.strip(o,o-5,5,0,False)
    batch.finish('Sastrugi',True)

def chips(name,variants,locations,scales,angles,choices,materials=None,attrs=None):
    """A compact in-mesh instance library, plus points, in one object.
    The prototypes feed Split to Instances. They are never realized, and
    stay in this collection even when the package is appended on its own.
    """
    k=len(variants.v)
    v=[(x,y-20,z-10) for x,y,z in variants.v]+locations
    ob=mesh(name,v,variants.f,materials or PALETTE,False,variants.mi,attrs)
    me=ob.data
    def field(name,kind,values):
        a=me.attributes.new('RIDGE_'+name,kind,'POINT')
        numpy_type={'BOOLEAN':np.bool_,'INT':np.int32,'FLOAT_VECTOR':np.float32}[kind]
        a.data.foreach_set('vector' if kind=='FLOAT_VECTOR' else 'value',np.array(values,dtype=numpy_type).ravel())
    field('library','BOOLEAN',[True]*k+[False]*len(locations))
    field('pick','INT',[0]*k+choices)
    field('orient','FLOAT_VECTOR',[(0,0,0)]*k+angles)
    field('chip_size','FLOAT_VECTOR',[(0,0,0)]*k+scales)
    nt=bpy.data.node_groups.new('RIDGE_'+name,'GeometryNodeTree')
    nt.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    nt.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    def node(kind,x,y):
        n=nt.nodes.new(kind);n.location=(x,y)
        return n
    def named(s,kind,x,y):
        n=node('GeometryNodeInputNamedAttribute',x,y)
        n.data_type=kind
        n.inputs['Name'].default_value='RIDGE_'+s
        return n.outputs['Attribute']
    l=nt.links.new
    gi=node('NodeGroupInput',-960,440);go=node('NodeGroupOutput',300,390)
    sep=node('GeometryNodeSeparateGeometry',-690,415)
    l(gi.outputs[0],sep.inputs[0])
    l(named('library','BOOLEAN',-960,230),sep.inputs[1])
    source=node('GeometryNodeSplitToInstances',-382,615)
    island=node('GeometryNodeInputMeshIsland',-658,706)
    origin=node('GeometryNodeTransform',-538,1011)
    origin.inputs['Translation'].default_value=(0.,20.,10.)
    l(sep.outputs['Selection'],origin.inputs[0])
    l(origin.outputs[0],source.inputs['Geometry'])
    l(island.outputs[0],source.inputs['Group ID'])
    inst=node('GeometryNodeInstanceOnPoints',0,389)
    inst.inputs['Pick Instance'].default_value=True
    l(sep.outputs['Inverted'],inst.inputs['Points'])
    l(source.outputs[0],inst.inputs['Instance'])
    l(named('pick','INT',-247,187),inst.inputs['Instance Index'])
    l(named('chip_size','FLOAT_VECTOR',-261,-41),inst.inputs['Scale'])
    rot=node('FunctionNodeEulerToRotation',-285,-243)
    l(named('orient','FLOAT_VECTOR',-524,-246),rot.inputs[0])
    l(rot.outputs[0],inst.inputs['Rotation'])
    l(inst.outputs[0],go.inputs[0])
    ob.modifiers.new('RIDGE_In situ','NODES').node_group=nt
    return ob

def road_spalls():
    """Blade scars expose tilted slate, splintered blue ice and calcareous
    crust. Shape families vary in deposition, outline and lamination."""
    from mathutils import Vector, Euler
    from mathutils.bvhtree import BVHTree
    rng=Random(SEED+329); u=rng.uniform
    lib=Batch()
    # Blocks are rough columns with recessed wet cleavage planes, a band
    # of pale ice growing out of the split, and dirty snow on the shoulders.
    for j in range(24):
        n=rng.randint(9,15)
        outline=[]
        for k in range(n):
            a=(k+u(-.34,.34))*2*pi/n
            r=u(.81,1.16)
            px=math.copysign(abs(cos(a))**.61,cos(a))*r
            py=math.copysign(abs(sin(a))**.69,sin(a))*r
            if k==n//2+1 and j%3:py*=.64
            outline.append((px,py,u(-.16,.16),u(-.13,.13)))
        lean=u(-.36,.27)
        pitch=u(-.48,.46)
        stone=rng.choice((3,4,4,5,11))
        if j<10:
            profile=[(-1.25,.7,5),(-.36,.96,5),(-.12,1.02,stone),(.17,.95,stone),
                     (.23,.85,5),(.26,.84,6),(.32,1.01,12),(.51,1.,stone),
                     (.68,.94,stone),(.76,.87,4),(.82,.82,2),(.92,.77,1),(1.,.48,0)]
        elif j<17:
            profile=[(-1.42,.84,2),(-.51,.91,2),(-.37,1,6),(.23,.99,6),
                     (.34,.96,13),(.41,1,7),(.61,.96,13),(.69,.89,7),
                     (.76,.79,1),(.95,.67,0),(1.,.33,0)]
        else:
            profile=[(-1.13,.7,2),(-.33,.95,2),(-.08,1,2),(.3,.98,12),
                     (.43,.89,2),(.61,.92,1),(.77,.86,2 if j%2 else 7),(.97,.72,1),(1.08,.43,0)]
        # Local snow and hoar are broken across the dry face.
        for idx,(z,w,m) in enumerate(profile):
            o=len(lib.v)
            for x,y,h,k in outline:
                r=w+u(-.059,.053)+k*sin(z*4.2)*.68
                zz=z+h+u(-.052,.047)
                if j<10 and z>.76:
                    zz-=max(0.,z-.76)*max(.05,x+.25)*.79
                lib.v.append((r*x+lean*zz*.56,r*y+pitch*zz*.47,zz+pitch*x))
            if idx:
                for a in range(n):
                    c=(a+1)%n
                    mi=m
                    if m in (12,7) and u(0,1)<.32:mi=6 if j>=10 else stone
                    if m==1 and u(0,1)<.26:mi=2
                    lib.face((o-n+a,o-n+c,o+c,o+a),mi)
            else:lib.face(reversed(range(o,o+n)),m)
        lib.v.append((.21*lean,0.,1.14))
        for a in range(n):lib.face((o+a,o+(a+1)%n,o+n),0 if j%5 else 1)
    # Lower and upper bank sites surveyed in metres, not in image space.
    loc=[];sc=[];ang=[];choice=[]
    def place(v,span,width,h,xrot,yrot,zrot,j):
        loc.append(tuple(v))
        sc.append((span,width,h));ang.append((xrot,yrot,zrot));choice.append(j)
    # Sites where the blade caught the bedrock. Keep the centre low,
    # leave pockets between the block ends for loose, refrozen chips.
    sites=[(-.74,1.27,.193,.11,.114,.28),(-.45,1.39,.143,.093,.089,.1),
           (-.235,1.414,.164,.081,.106,-.21),(-.086,1.55,.108,.071,.051,.07),
           (.167,1.27,.111,.07,.069,-.31),(.264,1.155,.13,.069,.071,-.21),
           (.33,.93,.113,.094,.064,-.26),(.424,1.184,.112,.056,.083,-.04),
           (.68,1.95,.179,.11,.097,.28),(.97,2.63,.13,.12,.107,.08),
           (5.801,1.18,.166,.105,.071,-.11),(5.96,1.34,.138,.088,.075,.18),
           (6.106,1.42,.121,.08,.108,.014),(6.23,1.457,.113,.061,.067,.23),
           (6.44,1.705,.126,.101,.084,-.09),(6.51,1.74,.132,.085,.085,.13),
           (6.54,1.92,.144,.069,.079,.21),(6.72,1.61,.12,.088,.08,-.04),
           (6.88,1.79,.124,.095,.089,.13),(7.02,1.69,.165,.09,.08,.37)]
    for idx,(x,t,a,b,h,yaw) in enumerate(sites):
        # Cut the new rock into the bank face below the main weather cap.
        z=surface(x,-10-t)
        tilt=u(.10,.39)
        rx=u(-.28,.13)
        place((x,-10-t,z-.56*h),a*.94,b*.84,h,rx+.12,tilt,yaw,idx%10)
        if idx%3!=2:
            x1=x+u(-.46,.66)*a
            y1=-10-t-u(.64,1.21)*b
            z1=surface(x1,y1)
            place((x1,y1,z1-.36*h),a*u(.39,.67),b*u(.5,.87),h*u(.33,.7),
                  rx+u(-.6,.48),tilt+u(-.7,.52),yaw+u(-1.37,.83),rng.randrange(10))
    # A broken ice sheet under the snow, pushed out of the road in curls.
    # Collect the small pieces around the jagged nose of each broken edge.
    arcs=[(-.215,1.218,.142,-.19),(-.038,1.328,.109,.42),(.119,1.409,.127,-.31),
          (.065,.839,.096,.41),(.289,.95,.111,-.52),(.421,1.386,.117,-.2),
          (.737,1.81,.124,-.61),(.86,2.52,.131,.32),
          (5.93,1.14,.11,.66),(6.18,1.335,.152,-.18),(6.35,1.4,.084,-.38),
          (6.437,1.223,.09,.35),(6.395,1.725,.078,.06),(6.714,1.85,.135,-.04),
          (6.855,1.273,.15,.46),(7.19,1.64,.083,.21)]
    for idx,(x,t,a,theta) in enumerate(arcs):
        h=u(.024,.052)
        z=surface(x,-10-t)
        pitch=u(-.29,.37)
        roll=u(-.52,.25)
        # Tilt the broken crust toward the local snow surface, leaving
        # some corners turned up and others buried in the cut.
        n=GROUND_TREE.ray_cast((x,-10-t,2.4),(0,0,-1))[1]
        e=Euler((roll*.77,pitch,theta)).to_quaternion()
        if n:
            e=Vector((0.,0.,1.)).rotation_difference((n+Vector((0,0,.45))).normalized())@e
        # One snapped corner sticks partly out at the upper right.
        amount=.68 if idx==9 else .82
        place((x,-10-t,z-.31*h),a*amount,a*u(.33,.58),h*.79,*e.to_euler(),10+idx%7)
        for k in range(rng.randint(5,12)):
            phi=theta+u(-1.6,1.3)
            c=u(.012,.045)
            xx=x+a*cos(phi)*u(.41,1.32)
            yy=-10.-t-a*sin(phi)*u(.47,1.01)
            place((xx,yy,surface(xx,yy)-c*.09),c,c*u(.42,.88),c*u(.39,.99),
                  roll+u(-.44,.69),pitch+u(-.4,.49),phi,17+rng.randrange(7))
    # Raycast to catch clinging frost on the lips of blocks themselves.
    # Use the same transformed profiles as in the instance library.
    # One connected island per variant. Collect rings by the downward caps.
    first=[i for i,f in enumerate(lib.f) if len(f)>4]+[len(lib.f)]
    v=[];f=[]
    for ob in COLL.objects:
        if ob.name[6:] in ('Cut and shoulder','Blade spill','Blade scales','Weather ledges','Sastrugi','Spalled slate'):
            o=len(v)
            v.extend(p.co[:] for p in ob.data.vertices)
            f.extend(tuple(o+j for j in p.vertices) for p in ob.data.polygons)
    # Frost collects in the cleavage crack and at the scoured snow lip.
    # Start patches between actual vertices of the joint and grow them
    # upwards and sideways, interrupted where the rock face is wet.
    frost=Batch();seed=Random(SEED+984)
    pts=[];radii=[];rots=[];nums=[]
    for k in range(12):
        if k<7:
            pillow(frost,seed,0.,0.,0.,1.,seed.uniform(.58,1.03),
                   seed.uniform(.44,.86),0.,[1,0,0,7,0,1,2][k])
        else:
            fragment(frost,seed,0.,0.,0.,1.,.58,.72,0.,
                     [7,1,6,7,1][k-7],-.21,seed.randint(4,6))
    for origin,scale,angle,j in zip(loc,sc,ang,choice):
        part=lib.f[first[j]:first[j+1]]
        start=min(part[0]);stop=max(part[-1])+1
        rot=Euler(angle).to_matrix()
        off=Vector(origin)
        o=len(v)-start
        v.extend(tuple(off+rot@Vector((x*scale[0],y*scale[1],z*scale[2]))) for x,y,z in lib.v[start:stop])
        f.extend(tuple(o+k for k in face) for face in part)
        n=len(part[0])
        if scale[0]<.05:continue
        for k in range(seed.randint(6,17)):
            ring=seed.choice((5,6,9,10,11)) if j<10 else seed.choice((4,5,6,7,8))
            seg=seed.randrange(n)
            size=seed.uniform(.0038,.017)
            base=o+start+ring*n
            off=seed.uniform(0,1)
            for l in range(seed.randint(4,17)):
                step=seg+seed.gauss(off,.33)
                frac=step%1.
                vi=base+int(math.floor(step))%n
                vj=base+int(math.floor(step)+1)%n
                q=Vector(v[vi]).lerp(Vector(v[vj]),frac)
                d=size*seed.uniform(.35,1.11)
                q.z+=seed.uniform(-.39,.33)*d
                pts.append(tuple(q))
                radii.append((d,d*seed.uniform(.43,1.),d*seed.uniform(.31,.95)))
                rots.append((seed.uniform(-.45,.59),angle[1]+seed.uniform(-.31,.34),
                             seed.uniform(-1.15,1.2)))
                nums.append(seed.randrange(12))
    rime=chips('Frost in joints',frost,pts,radii,rots,nums)
    for poly in rime.data.polygons:
        if len(poly.vertices)==4 and poly.material_index in (0,1,2):
            poly.use_smooth=True
    tree=BVHTree.FromPolygons(v,f)
    total=len(loc)
    for k in range(134):
        if k<55:
            x,y,z=loc[k%total]
            x+=u(-.1,.12); y+=u(-.08,.07)
        else:
            x=rng.choice([u(-.65,.46),u(5.75,6.7)])
            y=u(-11.77,-10.86)
        a=u(.023,.113)
        for j in range(rng.randint(6,19)):
            xx=x+rng.gauss(0.,a)
            yy=y+rng.gauss(0.,a*.49)
            hit,n,_,d=tree.ray_cast((xx,yy,2.),(0,0,-1))
            if hit is None:continue
            if n.z<0:n.negate()
            q=n.to_track_quat('Z','Y')@Euler((u(-.4,.41),u(-.28,.27),u(-pi,pi))).to_quaternion()
            r=.0028+.015*rng.random()**3.
            pick=rng.randrange(10) if k%6==0 else rng.randint(10,23)
            place(hit-n*r*u(.06,.36),r,r*u(.43,1.37),r*u(.26,.9),*q.to_euler(),pick)
    # A scatter of broken, shiny frost scales on the new crust.
    for k in range(39):
        x=rng.choice((u(-.62,.37),u(5.88,6.62)))
        y=u(-11.6,-10.85)
        for h in range(rng.randint(8,26)):
            xx=x+rng.gauss(0.,.043);yy=y+rng.gauss(0.,.044)
            p,n,_,_=tree.ray_cast((xx,yy,2.),(0,0,-1))
            if p is None:continue
            a=u(.0035,.011)
            place(p,a,a*u(.53,.91),a*u(.34,.74),u(-.29,.33),u(-.38,.39),u(-2.6,2.8),rng.randrange(10,17))
    chips('Ice and slate spalls',lib,loc,sc,ang,choice)
    return tree


def chip_scatter():
    from mathutils import Euler
    from mathutils.bvhtree import BVHTree
    rng=Random(SEED+992);u=rng.uniform
    b=Batch()
    # Eight variants each of plough gravel, cemented corn and ice chips
    for j in range(VARIANTS):
        if j<8:
            fragment(b,rng,0,0,0,1.,u(.38,.93),u(.43,.80),0,
                     (2,3,4,5)[j%4],u(-.63,.29),rng.randint(3,6))
        elif j<16:
            pillow(b,rng,0,0,0,1.,u(.64,1.23),u(.51,.95),0,(0,0,1,1,2,1,7,0)[j-8])
        else:
            fragment(b,rng,0,0,0,u(.58,1.05),u(.35,.86),u(.52,1.42),0,
                     rng.choice([6,7,1,0]),u(-.55,.23),rng.randint(4,7))
    # Catch the fragments on the upper surface, including over the lip
    v=[];f=[]
    for ob in COLL.objects:
        if ob.name[6:] in ('Weather ledges','Cut and shoulder','Blade spill','Blade scales','Sastrugi','Spalled slate'):
            k=len(v)
            v.extend(vert.co[:] for vert in ob.data.vertices)
            f.extend(tuple(k+j for j in p.vertices) for p in ob.data.polygons)
    tree=BVHTree.FromPolygons(v,f)
    loc=[];sc=[];ang=[];which=[]
    for i in range(CHIP_NESTS):
        s=rng.choice((-1,1))
        t=u(.62,2.62) if s<0 else u(.60,2.11)
        rock=rng.random()<.33
        off=u(-.66,.04) if rock else u(-.5,1.04)
        x=shoulder(t,s)+s*off
        y=FRONT-t
        spread=u(.045,.21)
        for j in range(CHIPS_PER_NEST):
            xx=x+rng.gauss(0.,spread)
            yy=min(FRONT-.17,y+rng.gauss(0.,spread*.65))
            hit,n,_,_=tree.ray_cast((xx,yy,2.4),(0,0,-1))
            if hit is None:continue
            # The smallest sand grains remain clustered tighter to the bank.
            r=(.0026+.0215*rng.random()**3.8)*(.76 if rock else 1.15)
            if n.z<0:n.negate()
            q=n.to_track_quat('Z','Y') @ Euler((u(-.51,.4),u(-.46,.46),u(-pi,pi))).to_quaternion()
            loc.append(tuple(hit-n*r*u(.08,.44)))
            sc.append((r,r*u(.73,1.34),r*u(.65,1.33)))
            ang.append(tuple(q.to_euler()))
            pick=rng.random()
            which.append(rng.randint(0,7) if (rock and pick<.81) or pick<.059 else rng.randint(8,VARIANTS-1))
    chips('Plough grit',b,loc,sc,ang,which)

def layout(nt):
    """Lay out the generated material so it can be inspected in Blender."""
    level={}
    def walk(node,h):
        if level.get(node,-1)>=h:return
        level[node]=h
        for socket in node.inputs:
            for link in socket.links:walk(link.from_node,h+1)
    for n in nt.nodes:
        if n.type=='OUTPUT_MATERIAL':walk(n,0)
    rows={}
    for n,d in level.items():
        y=rows.get(d,0)
        n.location=(650-262*d,y)
        if n.type=='ATTRIBUTE':n.label=n.attribute_name
        elif n.type=='TEX_NOISE':n.label='Scale %.2f'%n.inputs['Scale'].default_value
        elif n.type=='VALUE':n.label='Travel through snow tongues'
        rows[d]=y-(486 if n.type in ('TEX_NOISE','NEW_GEOMETRY','VECT_ROTATE') else 325)


def build():
    global COLL, PALETTE, GROUND_TREE
    COLL=bpy.data.collections.new('RIDGE')
    bpy.context.scene.collection.children.link(COLL)
    for i in range(len(SKYLINES)): range_mesh(i)
    PALETTE=palette()
    shelf()
    boulders()
    road_ledges()
    comb_ice()
    rubble()
    plough_crust()
    windridges()
    sedge()
    chip_scatter()
    weather_tree=road_spalls()
    winter_sedge(weather_tree)
    GROUND_TREE=None
    for m in {mat for ob in COLL.objects for mat in ob.data.materials}:
        layout(m.node_tree)

