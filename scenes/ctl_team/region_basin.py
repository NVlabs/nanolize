"""Last drops. All modelling below the root uses millimetres, still water at z=0.
The animated waveguide is a short line of vertices with keyed XYZ heights.
Geometry Nodes looks up those three channels for every point on the pool.
No cache or drivers. Paint is generated in region_basin_print and the mask
for the turned shell in region_basin_wear. Both helpers must travel with this.

Editing map
  vessel, wear, drawing, exterior   pressed steel and the two transfers
  leak, rivulets, waveguide         ballistics and radial height functions
  pool, wave_nodes                 polar mesh, normals and contact lines
  focus_pattern                    ray density on pigment, no lamp
  float_motion, flex, flowers       botanical geometry and its animation
  jetsam, skater, trapped_air       small movement in the negative space
The build order lets the surface collect contact geometry and the secondary
wave sources. Add new ripple origins to secondaries before calling pool().
"""
import math, random
from math import exp, sin, cos, pi, sqrt, hypot, atan2, tau
import bpy
import numpy as np
from mathutils import Vector, Quaternion
import base, craft

SEED=7853
WAVE_SEGMENTS=624
WAVE_ROWS=344
DROP_RADII=(3.65,3.1,4.32,3.34,3.95)
SPRAY=(11,8,15,9,12)
RIM_BEADS=339
FLORAL_DEW=(21,24,23,15,18,14,19)
BUBBLE_SATELLITES=(2,5,1,3,6,2,1,3,4,2,5,1)
BUBBLE_SEEDS=((-112,92),(102,95),(132,41),(21,114),(-116,-27),(-65,-111),
              (45,-117),(91,-38),(7,-31),(66,28),(-19,40),(128,-65))
AIR_SEED=3966
DRAG_ANGLES=(.48,1.16,1.42,2.32,2.88,3.4,3.98,4.67,5.25,6.03)
SKATER_STROKES=((22,26.,4.,.86),(54,18.,-8.,.77),(92,12.,-12.,.67))
WALL_DRIPS=((1.99,27,1.76),(.235,97,1.53),(1.68,53,1.37),(2.58,74,2.06),(.929,113,1.29))
MINOR_POINTS=480
PROFILE_END=412
PROFILE_SAMPLING=5
WALL_SEGMENTS=544
PETAL_ROWS=80
PETAL_COLS=35
LINT_PATCHES=21
AIR_FRAMES=(17,43,86,112)
SPOTS_PER_LEAF=16
AIR_RETURNS=(3,2,5,2,4)
GRIT=74
STROKE_VEINS=8
POLLEN=76
FIBRES=17
POCKS=25
DINGS=(.44,1.78,2.96,4.2,5.97,1.31,3.21)
X,Y,Z=base.STOOL
P=base.POOL_Z
A,B=[(v-u)*1000 for v,u in zip(base.HIT,(X,Y))]
H=(base.LEAK[2]-P)*1000
R=base.BASIN_R*1000
L=(base.RIM_Z-P)*1000
F=base.BASIN_FOOT_R*1000
FLOOR=(Z-P)*1000
WALL=162.67
N='BASIN_'
def obj(name,data=None,parent=None):
    o=bpy.data.objects.new(N+name,data)
    coll.objects.link(o)
    if parent is not None: o.parent=parent
    return o

def mesh(name,vs,fs,mat,parent=None,idx=None,smooth=True):
    me=bpy.data.meshes.new(N+name)
    me.from_pydata(vs,[],fs)
    if smooth: me.polygons.foreach_set('use_smooth',np.ones(len(fs),dtype=bool))
    if mat:
        for m in (mat if isinstance(mat,list) else [mat]):me.materials.append(m)
    if idx is not None: me.polygons.foreach_set('material_index',np.array(idx,dtype=np.int32))
    me.update()
    return obj(name,me,parent or root)

def key(o,f,*names):
    for n in names: o.keyframe_insert(data_path=n,frame=f)

def plain(name,c,rough=.38,coat=.0,metal=0):
    m=bpy.data.materials.new(N+name)
    m.use_nodes=True
    p=craft.principled(m)
    for k,v in [('Base Color',(*c,1)),('Roughness',rough),('Coat Weight',coat),('Coat Roughness',.155),('Metallic',metal)]:
        p.inputs[k].default_value=v
    return m

def texture(m,scale,amp,strength=.31):
    nt=m.node_tree
    p=craft.principled(m)
    n=craft._noise(nt,scale,3)
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=amp*.001
    bump.inputs['Strength'].default_value=strength
    nt.links.new(n.outputs[0],bump.inputs['Height'])
    for socket in ('Normal','Coat Normal'):
        nt.links.new(bump.outputs[0],p.inputs[socket])

def enamel(name,c,rough):
    m=plain(name,c,rough,.38)
    craft.vary(m,hue=.009,value=.14,rough=.125,scale=.061,seed=SEED%100)
    texture(m,.8,.041)
    return m

def glass(name,shine,rough):
    m=bpy.data.materials.new(N+name)
    m.use_nodes=True
    nt=m.node_tree
    new=nt.nodes.new
    link=nt.links.new
    nt.nodes.clear()
    g=new('ShaderNodeBsdfGlass')
    g.inputs['IOR'].default_value=1.333
    g.inputs['Roughness'].default_value=rough
    g.inputs['Color'].default_value=(.857,.971,.952,1) if 'Rain in' in name else (.961,.996,.995,1)
    gloss=new('ShaderNodeBsdfAnisotropic')
    gloss.inputs['Roughness'].default_value=.075
    mix=new('ShaderNodeMixShader')
    mix.inputs[0].default_value=shine
    link(g.outputs[0],mix.inputs[1]); link(gloss.outputs[0],mix.inputs[2])
    tr=new('ShaderNodeBsdfTransparent')
    tr.inputs[0].default_value=(.941,.976,.989,1) if name.startswith("Rain in") else (.46,.5,.49,1)
    shadow=new('ShaderNodeMixShader')
    path=new('ShaderNodeLightPath')
    link(craft._math(nt,'MAXIMUM',path.outputs['Is Shadow Ray'],path.outputs['Is Diffuse Ray']),shadow.inputs[0])
    link(mix.outputs[0],shadow.inputs[1]);link(tr.outputs[0],shadow.inputs[2])
    output=new('ShaderNodeOutputMaterial')
    link(shadow.outputs[0],output.inputs[0])
    if name.startswith('Rain in'):
        # Slight green cast with optical depth. Keep the sheen over the fish.
        g.inputs['Color'].default_value=(.969,.99,.994,1)
        absorption=new('ShaderNodeVolumeAbsorption')
        absorption.inputs['Color'].default_value=(.51,.891,.832,1)
        absorption.inputs['Density'].default_value=2.19
        link(absorption.outputs[0],output.inputs['Volume'])
        # Sub-millimetre wind texture crosses the circular wave packets.
        wind=new('ShaderNodeMapping')
        link(new('ShaderNodeTexCoord').outputs['Object'],wind.inputs['Vector'])
        soft=craft._noise(nt,.047,1.32,coords=wind.outputs[0],rough=.38)
        craft.drift(wind.inputs['Location'],'default_value',0,.42)
        craft.drift(wind.inputs['Location'],'default_value',2,.71)
        b=new('ShaderNodeBump')
        b.inputs['Distance'].default_value=.000175
        b.inputs['Strength'].default_value=.72
        link(soft.outputs[0],b.inputs['Height'])
        link(b.outputs[0],g.inputs['Normal'])
        link(b.outputs[0],gloss.inputs['Normal'])
    return m

def bridge(fs,n,start,rev=False):
    for i in range(n):
        a=start+i;b=start+(i+1)%n
        fs.append((a,a+n,b+n,b) if rev else (a,b,b+n,a+n))

def polar(a,r,z):return (r*cos(a),r*sin(a),z)
def dent(a):
    return sum(exp((cos(a-t)-1)*k)*d for t,d,k in zip(DINGS,[1.2,1.75,.9,1.55,1.16,2.42,2.81],[710,1280,220,515,1550,736,485]))
def turn(a,r,z):
    w=max(0,(z-3)/(L-3))
    d=dent(a)*w
    return polar(a,r+.09*sin(7*a)*w-d*.76,z-d-.21*sin(4*a)*w)

def stripe(a,r,z):
    # Uneven registration of wheel-thrown bands on the steep side wall
    if 7.1<z<16.25 and r<169:
        dz=.41*sin(3*a+.18*z)+.158*cos(9*a+.14*z)+.104*sin(25*a+.24*z)+.041*sin(106*a+.32*z)
    elif -54<z<-49 or -9<z<-3:
        dz=.46*cos(4*a+.115*z)+.19*cos(16*a)+.083*sin(89*a+.3*z)
    else: dz=0
    return turn(a,r+.372*dz,z+dz)

def vessel():
    global ivory,ruby
    ivory=enamel('Goose egg',(.78,.705,.527),.295)
    ruby=enamel('Oxblood rolled edge',(.42,.013,.009),.24)
    teal=enamel('Blue green line',(.024,.143,.132),.31)
    madder=enamel('Madder line',(.53,.055,.022),.29)
    mats=[ivory,ruby,teal,madder]
    # bottom outwards, folded return on lip, then inside to the centre
    path=[(6,FLOOR+4),(F-13,FLOOR+4),(F-10,FLOOR+3.6),(F-7,FLOOR+.7),(F-5,FLOOR),(F,FLOOR),
          (119,-94.4),(125,-92.3),(130,-89),(134,-84),(137,-77),(162, -10),
          (162.56,-8.5,2),(163.2,-6.8),(164.52,-3.3,3),(169.8,10.9),(170.5,12.8,3),(171.5,15.5),
          (172.6,17.4,1),(174,18.4,1),(175.3,18.7,1),
          (176.1,18,1),(176.2,16.8,1),(176.8,16,1),(178.4,15.5,1)]
    for a in np.linspace(-1.48,1.57,21):
        path.append((R-4.6+4.6*cos(a),L-4.6+4.6*sin(a),1))
    path.extend([(175.2,L,1),(173.2,L-.34,1),(171.3,L-1.2,1),(170,L-2.38,1),(169.1,L-4.1,1),(168.7,16.2,1)])
    for z,i in [(15,0),(13,3),(12.37,0),(10.46,2),(9.13,0),(7.9,2),(7.38,0),(-48,0),(-50,2),(-51,0),(-53,3),(-53.7,0),(-73,0)]:
        path.append((WALL+.372*z,z,i))
    path.extend([(134,-76),(132,-79.5),(129.2,-82.6),(126.8,-84.6),(123.2,-86.4),(119,-87.5),(116,-87.8),(112,-87.72),(109,-87.1),(105,-87),(6,-87)])
    vs=[]; fs=[]; idx=[];n=WALL_SEGMENTS
    for j,(r,z,*which) in enumerate(path):
        vs.extend(stripe(i*tau/n,r,z) for i in range(n))
        if j:
            bridge(fs,n,(j-1)*n)
            idx.extend([which[0] if which else 0]*n)
    fs.extend([tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))])
    idx.extend([0,0])
    o=mesh('Double happiness • pressed steel',vs,fs,mats,idx=idx)
    wear(o,path,n)
    return o

def build():
    global coll,root,water,dew,nectar,secondaries
    secondaries=[]
    coll=bpy.data.collections.new('BASIN')
    bpy.context.scene.collection.children.link(coll)
    root=obj('Metric')
    root.scale=(.001,)*3; root.location=(X,Y,P)
    water=glass('Rain in the bowl',.107,.017)
    dew=glass('Raindrop',.042,.021)
    nectar=craft.broth(N+'Dew lenses',depth_tint=0,oil=0,ripple=0,ior=1.333)
    npbs=craft.principled(nectar)
    npbs.inputs['Roughness'].default_value=.025
    npbs.inputs['Coat Weight'].default_value=.49
    npbs.inputs['Coat Roughness'].default_value=.062
    vessel()
    leak()
    flowers()
    drawing()
    exterior()
    patina()
    rivulets()
    jetsam()
    pool()
    focus_pattern()

# Gravity and capillary packets in mm, time in frames. The leading trough,
# rim, return jet and small oscillations reuse this profile between plinks.
EVENTS=((-32,.84),(-11,.86))+tuple(zip(base.IMPACTS,[1,.72,1.37,.825,1.1]))
def waveguide(f,r):
    amp=np.zeros_like(r)
    echo=amp.copy()
    flute=amp.copy()
    for impact,w in EVENTS:
        t=f-impact
        if t<0 or t>65:continue
        # The capillary component trails the broad leading swell.
        age=t+.25
        v=8.34
        q=r-v*age-8
        bloom=min(1.,t/2.)
        phase=(r-8.12*age-6)
        large=np.cos(phase*.173)*np.exp(-(q/(20+age*1.5))**2)
        little=np.cos(.272*(r-6.35*age+1))*np.exp(-((q+10+1.23*age)/(17+1.08*age))**2)
        third=np.cos(.403*(r-5.74*age+3))*np.exp(-((r-5.3*age)/(18+.64*age))**2)
        amp0=1.43/np.sqrt(.82+age*.211)*np.exp(-age*.021)
        # A chirped capillary train in the wake of the leading gravity wave.
        # The phase gradient relaxes with radius, 14 to 24 mm between crests.
        # Limit the trailing packet at the origin as the jet collapses.
        tail=r-8.01*age
        lag=np.minimum(tail,0)
        ray=.257*tail-.00073*lag*lag+.19
        packet=np.exp(-((tail+24)/(19+age*2.42))**2)
        packet*=np.exp(-(np.maximum(tail,0)/21)**2)
        capillary=(np.cos(ray)+.067*np.cos(2*ray+.28))*packet
        waves=.78*large+.19*little+.102*third+.342*capillary
        train=bloom*w*amp0*waves*np.clip(r/10,0,1)
        amp+=train
        echo+=.54*train
        def hill(at,width):
            return np.exp(-((r-at)/width)**2)
        if t<=10:
            front=r-(14+10.4*t)
            leading=.73*np.exp(-.21*t)*np.cos(.493*front)*np.exp(-(front/(8+1.36*t))**2)
            amp+=w*leading*np.clip((r-11)/7,0,1)
        if t==0:
            rim=hill(7.1,2.12)
            amp+=w*(5.93*rim-7.6*hill(0,3.75)-.74*hill(11.1,1.84))
            flute+=w*1.87*rim
        elif t==1:
            rim=hill(13,2.68)
            amp+=w*(8.68*rim-10.85*hill(0,7.5)-1.18*hill(18.7,2.12)+.93*hill(22.5,2.18))
            flute+=w*2.73*rim
        elif t==2:
            amp+=w*(15.8*np.exp(-(r/3.15)**3.41)+5.7*hill(0,7.3)-3.8*hill(9,4.8)+2*hill(20,4.7))
            flute+=w*1.52*hill(20,4)
        elif t==3:
            amp+=w*(7.9*hill(0,4.71)-2.2*hill(12,4))
        elif t==4:
            amp-=w*3.18*hill(0,6.3)
        elif t<9:
            amp+=w*cos((t-5.3)*2.6)*2.35*exp(-(t-5)*.49)*hill(0,6.8)
    return amp,echo,flute

def make_profile():
    r=np.arange(0.,PROFILE_END,1/PROFILE_SAMPLING)
    line=mesh('Radial function',[(0.,0.,0.)]*(len(r)+len(minor_waves(0))),[],None)
    line.shape_key_add(name='Rest')
    keys=line.data.shape_keys
    keys.name=N+'Wave trains'
    for f in range(0,122):
        arr=np.vstack([np.stack(waveguide(f,r),axis=-1),minor_waves(f)])
        k=line.shape_key_add(name='t%03d'%f,from_mix=False)
        k.data.foreach_set('co',arr.astype('f').ravel())
        for t,val in ((f-1,0),(f,1),(f+1,0)):
            k.value=val
            key(k,t,'value')
    keys.animation_data.action.name=N+'Travelling waves'
    for fc in keys.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation='LINEAR'
    return line

def wave_nodes(o,line):
    ng=bpy.data.node_groups.new(N+'Propagation','GeometryNodeTree')
    for k in ('INPUT','OUTPUT'):ng.interface.new_socket(name='Geometry',in_out=k,socket_type='NodeSocketGeometry')
    link=ng.links.new
    def new(typ,x,y):
        n=ng.nodes.new(typ);n.location=x,y
        return n
    def calc(op,a,b,x,y):
        n=new('ShaderNodeMath',x,y);n.operation=op
        link(a,n.inputs[0]);link(b,n.inputs[1])
        return n.outputs[0]
    def attribute(name,x,y):
        n=new('GeometryNodeInputNamedAttribute',x,y)
        n.data_type='FLOAT'
        n.inputs['Name'].default_value=name
        return n.outputs['Attribute']
    info=new('GeometryNodeObjectInfo',-1270,350)
    info.inputs['Object'].default_value=line
    pos=new('GeometryNodeInputPosition',-1250,80)
    def sample(name,y):
        # Use linear interpolation so quantisation cannot show in the normals.
        val=attribute(name,-1240,y)
        frac=new('ShaderNodeMath',-995,y-50);frac.operation='FRACT'
        link(val,frac.inputs[0])
        lo=new('ShaderNodeMath',-995,y-225);lo.operation='FLOOR'
        link(val,lo.inputs[0])
        hi=new('ShaderNodeMath',-995,y-412);hi.operation='ADD'
        link(lo.outputs[0],hi.inputs[0]);hi.inputs[1].default_value=1.
        mix=new('ShaderNodeMix',-511,y-100);mix.data_type='VECTOR'
        link(frac.outputs[0],mix.inputs[0])
        for i,ix in enumerate([lo,hi]):
            s=new('GeometryNodeSampleIndex',-760,y-250*i)
            s.data_type='FLOAT_VECTOR';s.domain='POINT';s.clamp=True
            link(info.outputs['Geometry'],s.inputs['Geometry'])
            link(pos.outputs[0],s.inputs['Value'])
            link(ix.outputs[0],s.inputs['Index'])
            link(s.outputs['Value'],mix.inputs[4+i])
        split=new('ShaderNodeSeparateXYZ',-300,y)
        link(mix.outputs[1],split.inputs[0])
        return split.outputs
    direct=sample('BASIN_out',-30); bounce=sample('BASIN_in',-700)
    # Each crown opens with a different phase and number of cusps.
    components=[]
    for j,angle in enumerate((0,pi/2)):
        val=new('ShaderNodeValue',-251,-1100-j*320)
        for f,phase in zip(base.IMPACTS,[.3,1.58,2.76,4.13,5.98]):
            val.outputs[0].default_value=cos(phase-angle)
            for frame in (f-1,f+3):key(val.outputs[0],frame,'default_value')
        weight=attribute(('BASIN_flute','BASIN_scallop')[j],-244,-1213-j*320)
        components.append(calc('MULTIPLY',val.outputs[0],weight,5,-1125-j*320))
    ng.animation_data.action.name=N+'Changing crowns'
    flute=calc('ADD',*components,200,-1210)
    crown=calc('MULTIPLY',direct[2],flute,-50,-255)
    rebound=calc('MULTIPLY',bounce[1],attribute('BASIN_strength',-275,-873),-50,-765)
    h=calc('ADD',calc('ADD',direct[0],crown,160,-70),rebound,360,-165)
    returns=[]
    for j in range(len(secondaries)):
        # The auxiliary packets are packed three at a time in XYZ.
        field=sample(N+'ring_%02d'%j,-1900-635*j)
        returns.append(field[j%3])
    while len(returns)>1:
        merged=[]
        for i in range(0,len(returns)-1,2):
            merged.append(calc('ADD',returns[i],returns[i+1],925-72*len(returns),-1900-i*7600/len(returns)))
        if len(returns)%2:merged.append(returns[-1])
        returns=merged
    h=calc('ADD',h,returns[0],443,-768)
    h=calc('MULTIPLY',h,attribute('BASIN_taper',318,-426),560,-165)
    xyz=new('ShaderNodeCombineXYZ',770,-170)
    link(h,xyz.inputs[2])
    # A gently overturning rim. Horizontal motion follows the crest alone.
    radial=new('GeometryNodeInputNamedAttribute',-30,510)
    radial.data_type='FLOAT_VECTOR';radial.inputs['Name'].default_value=N+'radial'
    flare=new('ShaderNodeMath',217,580)
    flare.operation='MULTIPLY_ADD'
    link(flute,flare.inputs[0])
    flare.inputs[1].default_value=.287
    flare.inputs[2].default_value=.928
    extent=calc('MULTIPLY',direct[2],flare.outputs[0],440,599)
    displacement=new('ShaderNodeVectorMath',690,590)
    displacement.operation='SCALE'
    link(radial.outputs['Attribute'],displacement.inputs[0]);link(extent,displacement.inputs['Scale'])
    total=new('ShaderNodeVectorMath',841,315);total.operation='ADD'
    link(displacement.outputs[0],total.inputs[0]);link(xyz.outputs[0],total.inputs[1])
    out=new('GeometryNodeSetPosition',980,40)
    link(new('NodeGroupInput',736,72).outputs[0],out.inputs[0])
    # The collapsing cavity pinches off a drop. Its neck folds back under
    # the drop and tips slightly with the asymmetry of the incoming front.
    pinch=new('GeometryNodeInputNamedAttribute',12,1030)
    pinch.data_type='FLOAT_VECTOR';pinch.inputs['Name'].default_value=N+'pinch'
    amount=new('ShaderNodeValue',12,800)
    for f in base.IMPACTS:
        for dt,t in ((1,0),(2,1),(3,.12),(4,0)):
            amount.outputs[0].default_value=t
            key(amount.outputs[0],f+dt,'default_value')
    neck=new('ShaderNodeVectorMath',289,960);neck.operation='SCALE'
    link(pinch.outputs['Attribute'],neck.inputs[0]);link(amount.outputs[0],neck.inputs['Scale'])
    offset=new('ShaderNodeVectorMath',824,815);offset.operation='ADD'
    link(total.outputs[0],offset.inputs[0]);link(neck.outputs[0],offset.inputs[1])
    link(offset.outputs[0],out.inputs['Offset'])
    # Surface tension climbs the actual moving leaves. Object Info is
    # relative to the pool, so distances stay in the same mm coordinate system.
    join=new('GeometryNodeJoinGeometry',1490,-450)
    contact=[ob for ob in coll.objects if ob.name.startswith(tuple(N+tag for tag in ('Foliage','Paper rose','Tattered','Broken spur')))]
    for i,ob in enumerate(contact):
        read=new('GeometryNodeObjectInfo',1170,-400-264*i)
        read.inputs['Object'].default_value=ob
        read.transform_space='RELATIVE'
        link(read.outputs['Geometry'],join.inputs['Geometry'])
    proximity=new('GeometryNodeProximity',1700,-445)
    link(join.outputs[0],proximity.inputs['Geometry'])
    def film(reach,level,y):
        falloff=new('ShaderNodeMapRange',1930,y)
        falloff.interpolation_type='SMOOTHERSTEP'
        link(proximity.outputs['Distance'],falloff.inputs[0])
        falloff.inputs['From Max'].default_value=reach
        falloff.inputs['To Min'].default_value=level
        falloff.inputs['To Max'].default_value=0
        return falloff.outputs[0]
    contactz=calc('ADD',film(3.61,1.429,-211),film(7.9,-.364,-560),2160,-302)
    puff=new('ShaderNodeCombineXYZ',2360,-221)
    link(contactz,puff.inputs[2])
    lip=new('GeometryNodeSetPosition',2570,45)
    link(out.outputs[0],lip.inputs[0]);link(puff.outputs[0],lip.inputs['Offset'])
    legs=[o for o in coll.objects if o.name.startswith(N+'Sculling leg')]
    end=lip.outputs[0]
    if legs:
        gather=new('GeometryNodeJoinGeometry',3055,-420)
        for i,leg in enumerate(legs):
            read=new('GeometryNodeObjectInfo',2750,-456-265*i)
            read.inputs['Object'].default_value=leg
            read.transform_space='RELATIVE'
            link(read.outputs['Geometry'],gather.inputs['Geometry'])
        proximity=new('GeometryNodeProximity',3240,-412)
        link(gather.outputs[0],proximity.inputs['Geometry'])
        shade=film(2.93,-.689,-300)
        shade.node.location.x=3450
        xyz=new('ShaderNodeCombineXYZ',3650,-220)
        link(shade,xyz.inputs[2])
        feet=new('GeometryNodeSetPosition',3890,45)
        link(end,feet.inputs['Geometry']);link(xyz.outputs[0],feet.inputs['Offset'])
        end=feet.outputs[0]
    link(end,new('NodeGroupOutput',4110,40).inputs[0])
    o.modifiers.new('Surface tension','NODES').node_group=ng

def polar_samples(x,y):
    r=np.hypot(x,y)
    d=np.hypot(x-A,y-B)
    theta=np.arctan2(y-B,x-A)
    # Circles wrinkle towards the wall. Mirror the source in local tangents.
    m=np.arctan2(y,x)
    path=np.hypot((2*WALL-r)*np.cos(m)-A,(2*WALL-r)*np.sin(m)-B)
    var=(.82*np.sin(4*theta)+1.05*np.cos(2*theta)+.53*np.cos(9*theta)+.36*np.sin(14*theta))
    d1=d+var*np.minimum(d/90,1)
    d1+=np.exp(-((d-13)/9)**2)*np.minimum(d/11,1)*(.56*np.sin(theta*5)+.87*np.sin(3*theta+.8)+.63*np.sin(10*theta+1.8)+.19*np.sin(theta*19+.31)+.123*np.cos(33*theta))
    edge=np.clip((WALL-.7-r)/6,0,1)
    fade=edge*edge*(3-2*edge)
    return (d1,path+var,np.sin(8*theta+.8+.98*np.sin(3*theta))+.67*np.sin(13*theta+3)+.51*np.sin(5*theta)+.31*np.cos(2*theta+.86),np.minimum(r/111,1)**1.44,fade)

def pool():
    # Dense polar fan near the cavity, stretching to 1mm steps in the far field
    n=WAVE_SEGMENTS
    ang=np.arange(n)*tau/n
    c,s=np.cos(ang),np.sin(ang)
    dot=A*c+B*s
    span=np.sqrt((WALL+1.68)**2-(A*A+B*B)+dot**2)-dot
    close=np.linspace(.046,23,72)[:,None]
    far=np.linspace(0,1,WAVE_ROWS-len(close)+1)[1:,None]
    dist=np.vstack([close+ang*0,23+(span-23)*far])
    x,y=A+dist*c,B+dist*s
    r=np.hypot(x,y)
    m=np.arctan2(y,x)
    tension=.27*np.sin(23*m)+.17*np.sin(87*m)+.12*np.sin(145*m)
    z=(2.68+tension)*np.exp(-np.maximum(0,WALL+.86-r)/(1.96+.72*tension))
    vs=list(zip(x.ravel(),y.ravel(),z.ravel()))
    fs=[tuple(range(n))]
    for j in range(WAVE_ROWS-1):bridge(fs,n,j*n,True)
    # Immerse edge of surface in the steel. Lower shell recessed behind enamel.
    for rad,level in [(WALL+1.,0.),(136.6,-74),(130,-84),(122,-89),(115,-90),(10,-90)]:
        bridge(fs,n,len(vs)-n,True)
        vs.extend(zip(x[-1]*rad/r[-1],y[-1]*rad/r[-1],ang*0+level))
    fs.append(tuple(reversed(range(len(vs)-n,len(vs)))))
    o=mesh('Water table',vs,fs,water)
    fields=polar_samples(x,y)
    for name,z,sc in zip(['out','in','flute','strength','taper'],fields,[PROFILE_SAMPLING,PROFILE_SAMPLING,1,1,1]):
        a=o.data.attributes.new(N+name,'FLOAT','POINT')
        a.data.foreach_set('value',np.pad((sc*z).ravel(),(0,len(vs)-z.size)).astype('f'))
    def extra(name,val):
        attr=o.data.attributes.new(N+name,'FLOAT','POINT')
        attr.data.foreach_set('value',np.pad(val.ravel(),(0,len(vs)-val.size)).astype('f'))
    t=np.arctan2(y-B,x-A)
    radial=o.data.attributes.new(N+'radial','FLOAT_VECTOR','POINT')
    shift=np.zeros((len(vs),3),'f')
    shift[:t.size,0]=np.cos(t.ravel())
    shift[:t.size,1]=np.sin(t.ravel())
    radial.data.foreach_set('vector',shift.ravel())
    crest_beads(x,y,t,fields)
    pinch=o.data.attributes.new(N+'pinch','FLOAT_VECTOR','POINT')
    q=dist.ravel()
    off=.861*np.exp(-((q-1.6)/1.21)**2)-1.568*np.exp(-((q-3.18)/.94)**2)
    shift[:t.size,:2]*=(off*np.clip(q/1.34,0,1))[:,None]
    shift[:t.size,:2]+=np.exp(-(q[:,None]/4)**2)*np.array([1.56,.665])
    pinch.data.foreach_set('vector',shift.ravel())
    extra('scallop',np.sin(6*t+.86*np.cos(4*t))+.71*np.sin(11*t+.92)+.28*np.sin(13*t+2)+.37*np.sin(3*t+1.2))
    for j,(_,u,v,_) in enumerate(secondaries):
        radial=np.minimum(MINOR_POINTS-1,PROFILE_SAMPLING*np.hypot(x-u,y-v))
        extra('ring_%02d'%j,PROFILE_END*PROFILE_SAMPLING+(j//3)*MINOR_POINTS+radial)
    wave_nodes(o,make_profile())

class Batch:
    """Merge small details of one assembly. Tube has tapered radii."""
    def __init__(self):
        self.v=[]; self.f=[]; self.i=[]
    def ball(self,p,r,mat=0,n=10,m=7,axis=None,tilt=0,pear=0):
        start=len(self.v)
        k=len(self.f)
        if isinstance(r,(int,float)):r=(r,)*3
        rx,ry,rz=r
        q=Vector(axis).to_track_quat('Z','Y') if axis is not None else None
        if tilt:q=(q or Quaternion())@Quaternion((0,0,1),tilt)
        x,y,z=p
        for j in range(1,m):
            lat=j*pi/m
            a=-cos(lat);s=sin(lat)*(1.-pear*a)
            for i in range(n):
                u,v,w=rx*s*cos(tau*i/n),ry*s*sin(tau*i/n),rz*a
                if q:u,v,w=q@Vector((u,v,w))
                self.v.append((x+u,y+v,z+w))
            if j>1:bridge(self.f,n,len(self.v)-2*n)
        for a in [-1,1]:
            u,v,w=(q@Vector((0,0,rz*a))) if q else (0,0,rz*a)
            b=start if a<0 else start+n*(m-2)
            self.v.append((x+u,y+v,z+w))
            for i in range(n):
                self.f.append((b+i,len(self.v)-1,b+(i+1)%n) if a<0 else (b+i,b+(i+1)%n,len(self.v)-1))
        self.i.extend([mat]*(len(self.f)-k))
    def tube(self,pts,radii,mat=0,n=6):
        k=len(self.f);first=len(self.v)
        pts=list(map(Vector,pts))
        side=Vector((0,0,1))
        for j,p in enumerate(pts):
            d=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
            if abs(d.dot(side))>.99:side=Vector((1,0,0))
            x=d.cross(side).normalized(); side=x.cross(d).normalized()
            r=radii if isinstance(radii,(int,float)) else radii[j]
            self.v.extend(tuple(p+float(r)*(side*cos(i*tau/n)+x*sin(i*tau/n))) for i in range(n))
            if j:bridge(self.f,n,len(self.v)-2*n)
        self.f.extend([tuple(reversed(range(first,first+n))),tuple(range(len(self.v)-n,len(self.v)))])
        self.i.extend([mat]*(len(self.f)-k))
    def finish(self,name,mats,parent=None):
        return mesh(name,self.v,self.f,mats,parent,self.i)

def unitdrop(name,n=12,m=9,pear=.0):
    b=Batch()
    b.ball((0,0,0),1,n=n,m=m,pear=pear)
    return b.finish(name,dew)

def locate(o,f,pos,scale):
    o.location=pos
    o.scale=scale if isinstance(scale,tuple) else (scale,)*3
    key(o,f,'location','scale')

def leak():
    rr=random.Random(SEED+3)
    for j,(f,r) in enumerate(zip(base.IMPACTS,DROP_RADII)):
        for i in range(2 if j==2 else 1):
            rad=r*(.72 if i else 1)
            o=unitdrop('Runoff %d_%d'%(j,i),20,16,.244)
            # Surface oscillation flattens one cheek and pinches the neck.
            for vertex in o.data.vertices:
                z=vertex.co.z
                vertex.co.x*=1.+.047*sin(7*z+j)
                vertex.co.y*=1.-.062*cos(6*z+j+.45)
                vertex.co.x+=.043*z*z*sin(j+1.1)
            o.data.update()
            t0=f-15.36+.655*i
            dx=-i*4.15
            # When the pair comes down, it has been pooling during the prior release
            for age,s,elong in [(-8,.001,.1),(-4,.7,1.12),(-1,.94,1.77),(0,1,2.19)]:
                locate(o,t0+age,(A+dx,B,H-.51-rad*elong*s),(.94*rad*s,rad*s,rad*elong*s))
            for k in range(math.ceil(t0),f+1):
                t=(k-t0)/14.83
                stretch=1.42+.75*cos(7*t)**2+2.91*t
                z=H-rad*2.19-(H-rad*2.19-rad*1.38)*min(t,1.)**2
                if not i and k==f:
                    # Contact penetrates the descending centre of the dimple.
                    stretch=2.05
                    z=-.82*rad
                if i and k==f: stretch*=.81
                locate(o,k,(A+dx*(1-.71*t),B+i*1.2*t,z),(rad*.84,rad*.88,rad*stretch))
            locate(o,f+.4+i*.31,(A+dx*.29,B,-4),.001)
        candidates=[]
        # Ballistic spray, bead pinched from the return jet, one or two satellites
        for i in range(SPRAY[j]):
            o=unitdrop('Pearl %d_%02d'%(j,i),18 if not i else 13,13 if not i else 9,.09 if i else .154)
            a=tau*i/SPRAY[j]+.15*j+rr.uniform(-.41,.41)
            t0=f+(2.034 if i==0 else rr.uniform(-.13,.69))
            radius=r*(.611 if i==0 else rr.uniform(.117,.393))
            ux=rr.uniform(.85,2) if i==0 else rr.uniform(8.75,23.2)
            vz=(29 if i==0 else rr.uniform(15,34))*(r/3.65)**.5
            z0=21.5*EVENTS[j+2][1] if i==0 else rr.uniform(2.5,6.1)
            o.rotation_euler=(.15*sin(a),.29*cos(a),a)
            if i:
                duration=(vz+sqrt(vz*vz+4*8.516*z0))/(2*8.516)
                d=6+ux*duration
                candidates.append((t0+duration,A+cos(a)*d,B+sin(a)*d,radius*.167))
            for t in np.arange(-.27,6.62,.27):
                d=(0 if i==0 else 6)+ux*t
                z=z0+vz*t-8.516*t*t
                sz=radius*min(1.,max(.001,1+t/.27),max(.001,1.+z/(radius*1.6)))
                # Normal of each flying bead trails the launch velocity.
                if not i:
                    d+=1.56
                    sz*=min(1.,max(.012,(t+.04)*2.43))
                if i:
                    o.rotation_euler=(.078*sin(t*3+i),1.51-math.atan2(vz-17*t,ux),a)
                    key(o,t0+t,'rotation_euler')
                locate(o,t0+t,(A+cos(a)*d,B+sin(a)*d,z),(sz,sz,sz*(1+.009*abs(vz-17*t)+(.27*exp(-t*t) if i else .07))))
                if z<-radius*1.6 and t>1:break
        secondaries.extend(sorted(candidates,key=lambda k:-k[-1])[:2])

def float_motion(name,x,y,twist,spin,dx,dy,level=.05,phase=0,rock=1,size=13):
    """Fit rigid floating detail to a local tangent on the travelling surface."""
    o=obj(name,None,root)
    frames=np.arange(0,123,2 if size>=10 else 3)
    for f in frames:
        t=f/120-.5
        pulse=sin(f*.075+phase)-sin(4.5+phase)
        u=x+dx*t+2.4*pulse
        v=y+dy*t+2*sin(f*.094+phase*.82)
        ex=np.array([0,size,-size,0,0])
        ey=np.array([0,0,0,size,-size])
        d,echo,crown,power,fade=polar_samples(u+ex,v+ey)
        def heights(at):
            a,_,fl=waveguide(at,d)
            _,b,_=waveguide(at,echo)
            return (a+fl*crown+b*power)*fade
        h=(heights(f)+heights(f-1)*.35)/1.35
        z=(h[0]*.6+.4*h.mean())
        tilt=(h[3]-h[4])/(2*size)
        roll=-(h[1]-h[2])/(2*size)
        o.location=(u,v,z+level)
        q=Quaternion((1,0,0),rock*(tilt+.025*sin(f*.36+phase)))@Quaternion((0,1,0),rock*(roll+.023*sin(f*.27+phase)))@Quaternion((0,0,1),twist+t*spin+.069*pulse+.025*sin(f*.32+phase))
        o.rotation_euler=q.to_euler()
        key(o,f,'location','rotation_euler')
    return o

def petal_skin(name,mid,pale,dark,leaf=False):
    m=plain(name,mid,.395,.37 if leaf else .19)
    nt=m.node_tree
    n=nt.nodes.new;link=nt.links.new
    p=craft.principled(m)
    fac=craft._noise(nt,.185,4.3,seed=3).outputs[0]
    att=n('ShaderNodeAttribute');att.attribute_name='BASIN_flush'
    field=craft._math(nt,'ADD',att.outputs['Fac'],craft._math(nt,'SUBTRACT',fac,.53))
    ramp=n('ShaderNodeValToRGB');link(field,ramp.inputs[0])
    cr=ramp.color_ramp
    cr.elements[0].position=.08;cr.elements[0].color=(*dark,1)
    cr.elements[1].position=.89;cr.elements[1].color=(*pale,1)
    cr.elements.new(.47).color=(*mid,1)
    # Major veins are raised geometry. A finer anastomosing network runs in
    # the substance of the blade, elongated and branching towards the point.
    def op(code,a,b,clamp=False):
        return craft._math(nt,code,a,b,clamp=clamp)
    blade=n('ShaderNodeAttribute'); blade.attribute_name=N+'lamina'
    tc=blade.outputs['Vector']
    coords=n('ShaderNodeVectorMath'); coords.operation='ADD'
    crease=craft._noise(nt,.77,2.8,coords=tc)
    warp=n('ShaderNodeVectorMath');warp.operation='SCALE'
    link(crease.outputs[1],warp.inputs[0]);warp.inputs['Scale'].default_value=1.16
    link(tc,coords.inputs[0]);link(warp.outputs[0],coords.inputs[1])
    cells=n('ShaderNodeTexVoronoi');cells.feature='DISTANCE_TO_EDGE'
    cells.inputs['Scale'].default_value=.81
    link(coords.outputs[0],cells.inputs['Vector'])
    edge=op('SUBTRACT',1.,op('MULTIPLY',cells.outputs[0],11.),True)
    # Thin, washed out streaks alternate with short dark wrinkles
    fresh=op('MULTIPLY',edge,op('ADD',.19,op('MULTIPLY',fac,.35)))
    striation=op('MULTIPLY',op('SUBTRACT',crease.outputs[0],.53),.74)
    dried=n('ShaderNodeAttribute');dried.attribute_name=N+'margin'
    fiber=op('ADD',op('ADD',fresh,striation),op('MULTIPLY',dried.outputs[2],.64),True)
    ink=craft._mix_color(nt,op('MULTIPLY',fiber,.71),ramp.outputs[0],(.32,.42,.065) if leaf else (.986,.174,.311))
    spot=n('ShaderNodeAttribute');spot.attribute_name=N+'blight'
    pits=craft._noise(nt,3.73,3.6,seed=5).outputs[0]
    foxing=craft._math(nt,'MULTIPLY',spot.outputs['Fac'],craft._math(nt,'ADD',pits,.48))
    rim=craft._math(nt,'MULTIPLY',foxing,2.6,True)
    ink=craft._mix_color(nt,rim,ink,(.419,.225,.018) if leaf else (.43,.059,.061))
    chip=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',foxing,.38),5.2,True)
    ink=craft._mix_color(nt,chip,ink,(.073,.022,.005) if leaf else (.115,.019,.009))
    link(ink,p.inputs['Base Color'])
    link(craft._math(nt,'ADD',.19,craft._math(nt,'MULTIPLY',fac,.36)),p.inputs['Roughness'])
    p.inputs['Subsurface Weight'].default_value=.23 if leaf else .154
    p.inputs['Subsurface Scale'].default_value=.00019
    p.inputs['Subsurface Radius'].default_value=(1.,.55,.68)
    link(op('ADD',.055,op('MULTIPLY',fac,.33)),p.inputs['Coat Roughness'])
    link(op('MULTIPLY',op('SUBTRACT',.68,fac,True),1.44 if leaf else .9),p.inputs['Coat Weight'])
    bump=n('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.000102
    bump.inputs['Strength'].default_value=.66
    link(op('ADD',op('MULTIPLY',edge,.32),op('ADD',crease.outputs[0],op('MULTIPLY',pits,.43))),bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal']); link(bump.outputs[0],p.inputs['Coat Normal'])
    light=n('ShaderNodeBsdfTranslucent')
    link(ink,light.inputs[0])
    mix=n('ShaderNodeMixShader')
    mix.inputs[0].default_value=.24 if leaf else .37
    link(p.outputs[0],mix.inputs[1]);link(light.outputs[0],mix.inputs[2])
    # The wafer thin back surface passes some of the light to the front.
    # Keep separate the outer and inner faces so a pointed edge still shows.
    shadow=n("ShaderNodeMixShader")
    tr=n('ShaderNodeBsdfTransparent')
    tr.inputs[0].default_value=(.33,.48,.11,1) if leaf else (.86,.265,.52,1)
    link(n("ShaderNodeLightPath").outputs["Is Shadow Ray"],shadow.inputs[0])
    link(mix.outputs[0],shadow.inputs[1])
    link(tr.outputs[0],shadow.inputs[2])
    link(shadow.outputs[0],nt.nodes.get('Material Output').inputs[0])
    return m

def blade(parent,i,at,angle,l,w,rise,curl,skew,skin):
    # A triangular, corrugated blade rolled around a slanted midrib.
    leaf=i in (3,6)
    rr=random.Random(SEED+100+i)
    a=Vector((cos(angle),sin(angle),0));b=Vector((-sin(angle),cos(angle),0))
    basept=Vector(at)
    phase=rr.uniform(0,tau)
    bite=rr.uniform(.31,.81)
    side=(-1 if i%2 else 1)
    def pos(t,q):
        t=min(1,max(0,t))
        breadth=(.006+max(sin(pi*t),0)**(.76 if leaf else .66))*(1.48-1.05*t)
        if t>.67:breadth*=1-1.75*(t-.67)
        rip=.051*sin(27*t+phase+2*q)+.021*sin(49*t+phase)+.014*sin(107*t+q)
        notch=max(0,1-abs(t-bite)*53)*(.27 if i%3 else .13) if side*q>0 else 0
        y=(q*w*breadth*(1+abs(q)**2*(rip-notch)+.067*q))
        x=l*t+.14*y*cos(t*5+phase)+abs(q)**3*.54*sin(t*11+phase)
        mid=skew*sin(pi*t)+1.13*t*sin(t*6+phase)
        fold=abs(y)*(.279+.19*sin(t*7+phase)+.076*sin(t*22+phase+q))
        tissue=(.374*sin(36*t-6*abs(q)+phase)+.159*sin(71*t+7*q)+.13*sin(7*q+phase))*abs(q)**.66
        z=rise*t+curl*sin(pi*t)+fold+tissue+.38*sin(pi*t*3+phase)*t
        z+=y*(.23*sin(t*6+phase)+.08*sin(q*5+phase))+.77*q*q*sin(11*t+phase)
        z-=.185*exp(-q*q*80)
        z+=.095*sin(109*t+5*q-8*abs(q))*abs(q)**.75
        z+=.15*sin(21*q+phase+4*t)*sin(pi*t)
        if leaf:
            z+=1.1*sin(7*t+phase)*q*q-.6*sin(5*t)*q
        if not leaf:
            # A waterlogged corner curls into the surface, opposite edge shrivels.
            if i in (2,4,5):
                z-=2.65*exp(-((t-.63)/.23)**2)*max(0,q)**1.5
            z+=1.84*sin(6*t+phase)*q**3+.63*q*q*sin(t*17+phase)
            z+=.16*sin(84*t-14*abs(q)-7*q*q)*sin(t*pi)**.5
        return basept+a*x+b*(y+mid)+Vector((0,0,z))
    rows=PETAL_ROWS;cols=PETAL_COLS
    vs=[];fs=[];tone=[];lamina=[];margin=[]
    for j in range(rows+1):
        t=j/rows
        for k in range(cols):
            q=k/(cols-1)*2-1
            vs.append(tuple(pos(t,q)))
            lamina.append((l*(t-.12*abs(q)-.094*q*q)+.38*sin(24*t+5*q),q*w*(.55+.63*sin(t*pi)),phase))
            margin.append((abs(q)**17)*(.59+.24*sin(38*t+phase)+.17*sin(67*t-q*3)))
            tone.append(.27+.29*t+.15*abs(q)+.13*sin(4*t+phase)+.082*sin(32*t-6*abs(q))+.19*exp(-q*q*100))
            if k and j:
                p=j*cols+k
                fs.append((p-cols-1,p-1,p,p-cols))
    count=len(vs)
    # Slightly thicker at the midrib. The thickness tapers unevenly at the margin.
    vs.extend([(x,y,z-(.29 if leaf else .237)*(1-.34*margin[k])) for k,(x,y,z) in enumerate(vs[:])])
    fs.extend([tuple(k+count for k in reversed(f)) for f in fs[:]])
    border=list(range(0,count,cols))+list(range(count-cols+1,count))+list(range(count-cols-1,0,-cols))+list(range(cols-2,0,-1))
    for u,v in zip(border,border[1:]+border[:1]): fs.append((u,u+count,v+count,v))
    o=mesh(('Foliage' if leaf else 'Paper rose')+str(i),vs,fs,skin,parent)
    o.data.attributes.new(N+'flush','FLOAT','POINT').data.foreach_set('value',np.array(tone*2,'f'))
    o.data.attributes.new(N+'lamina','FLOAT_VECTOR','POINT').data.foreach_set('vector',np.array(lamina*2,'f').ravel())
    o.data.attributes.new(N+'margin','FLOAT','POINT').data.foreach_set('value',np.array(margin*2,'f'))
    veins=Batch()
    ts=np.linspace(0,.982,42)
    veins.tube([pos(t,0)+Vector((0,0,.024)) for t in ts],[.033+.159*(1-t)**1.63 for t in ts],n=7)
    for sign in [-1,1]:
        for j in range(STROKE_VEINS):
            t0=.07+j*.102+rr.uniform(-.024,.015)
            k=rr.uniform(.16,.285)*(1.13-t0*.6)
            def rib(s):
                return t0+k*(s*.51+s*s*.49),sign*s*(1.02-.08*s**3)
            ss=np.linspace(.02,.98,15)
            veins.tube([pos(*rib(s)) for s in ss],[.029+.071*(1-s)*(1-t0/2) for s in ss],1,5)
            for branch in [.36,.64]:
                t1,q1=rib(branch)
                veins.tube([pos(t1+k*.18*s,q1+(.25*s+.069*sin(4*s))*sign) for s in np.linspace(0,1,6)],[.051,.048,.039,.035,.032,.022],1,4)
    ribs=veins.finish('Venation',greenrib if leaf else rosevein,parent)
    beads=Batch()
    drops_rng=random.Random(SEED+211*i)
    for j in range(FLORAL_DEW[i]):
        t=rr.uniform(.16,.79);q=rr.uniform(-.77,.77)
        normal=(pos(t+.004,q)-pos(t-.004,q)).cross(pos(t,q+.018)-pos(t,q-.018)).normalized()
        r=.18+.88*rr.random()**2 if j>=3 else rr.uniform(.89,1.58)
        if j<3:
            # Tiny beaded edges of a receding wet patch
            for k in range(drops_rng.randrange(3,9)):
                az=drops_rng.random()*tau
                d=r*drops_rng.uniform(1.17,2.35)
                u=t+d*cos(az)/l;v=min(.97,max(-.97,q+d*sin(az)/w))
                rad=drops_rng.uniform(.113,.36)
                beads.ball(pos(u,v)+normal*(rad*.15),(rad,rad*.86,rad*.76),n=7,m=5,axis=normal)
        p=pos(t,q)+normal*(r*.116)
        beads.ball(p,(r,r*rr.uniform(.82,1.27),r*rr.uniform(.56,1.02)),n=18 if r>.84 else 10,m=12 if r>.84 else 6,axis=normal)
    drops=beads.finish('Nectar and rain',nectar,parent)
    flex((o,ribs,drops),i,angle,at,l)
    sliding_dew(o,pos,i)
    spots=np.zeros(count)
    xy=np.array(vs[:count])
    for j in range(SPOTS_PER_LEAF if leaf else 4):
        t=rr.uniform(.12,.92);q=rr.choice([1,-1])*rr.uniform(.75,1.04)
        rad=rr.uniform(.22,1.23 if leaf else .68)
        distance=np.sum(((xy-pos(t,q))/rad)**2,axis=1)
        spots=np.maximum(spots,(1.33 if leaf else 1.1)*np.exp(-distance*1.04))
    if i in (4,6):
        # The browned curl is strongest right at the margin; the line
        # breaks into golden flecks along the inside of the blade.
        grid=np.linspace(-1,1,cols)[None,:]
        t=np.linspace(0,1,rows+1)[:,None]
        scar=np.clip((grid+.084*np.sin(38*t)+.034*np.cos(73*t)-.67)*4.2,0,1)
        scar*=np.exp(-((t-.51)/.212)**4)
        spots=np.maximum(spots,scar.ravel())
    o.data.attributes.new(N+'blight','FLOAT','POINT').data.foreach_set('value',np.tile(spots,2).astype('f'))
    return pos

def florets(parent):
    """Faintly ridged perianth tubes, flaring into folded ivory stars."""
    rr=random.Random(SEED*17)
    vs=[];faces=[];flush=[]
    pollen=Batch()
    for j,(x,y,z,tilt) in enumerate([(-4.47,.4,12.4,-.38),(1.78,3.53,15.34,.08),(3.2,-2.4,10.7,.54)]):
        yaw=rr.uniform(-pi,pi)
        turn=Quaternion((0,1,0),tilt)@Quaternion((1,0,0),[.25,-.22,.48][j])@Quaternion((0,0,1),yaw)
        tip=Vector((x,y,z))
        def pt(x,y,z):return tip+turn@Vector((x,y,z))
        # One folded mesh from stem to the notch on each petal and back
        # down the throat. Close the split apex where the bracts meet.
        rings=[(.3,.52),(.55,.87),(1.65,.99),(2.6,1.04),(3.63,.763),(4,.592),(z*.56,.53),(z*.73,.6),(z-2.1,.64),(z-1.6,.81),(z-1.2,.89),(z-.8,.925),(z-.55,1.05)]
        lip=[(1.32,-.27,.04),(1.86,-.06,.14),(2.53,.15,.32),(2.93,.38,.59),(3.23,.65,.73),(3.32,.84,.83),(3.26,.96,.84),(3.06,1.04,.78),(2.62,.87,.57),(2.14,.62,.39),(1.67,.41,.28),(1.26,.20,.125),(.95,-.02,0),(.64,-.43,0),(.29,-.63,0),(.008,-.73,0)]
        segments=50
        for k in range(len(rings)+len(lip)):
            for i in range(segments):
                a=tau*i/segments
                ripple=sin(5*a+.52*sin(3*a+j)+.08*cos(9*a))
                groove=.081*sin(a*10+.27*j)+.021*sin(17*a-.21*j)
                if k<len(rings):
                    h,r=rings[k];t=h/z
                    base=pt(0,0,-.55)
                    stem=Vector((x*.11,y*.064,.0)).lerp(base,(h/(z-.55))**.85)
                    delta=Vector((1.4*sin(t*pi+j*2)*sin(t*pi),-.79*sin(t*5)*sin(t*pi),0))
                    at=stem+delta
                    axis=Quaternion((0,1,0),.25*x/z+tilt*t*t)@Quaternion((1,0,0),-.66*y/z*(1-t)+[.25,-.22,.48][j]*t)@Quaternion((0,0,1),yaw)
                    vs.append(at+axis@Vector(polar(a,r*(1.+groove),0)))
                    flush.append(.06+t*.58+groove*1.24+.03*ripple)
                else:
                    r,h,amount=lip[k-len(rings)]
                    lobes=.61*ripple-.075*sin(10*a+.23*j)-.205*cos(15*a)
                    r*=[.88,1.09,1.0][j]
                    r+=amount*(lobes+.11*cos(7*a)+.09*sin(a*2+j))
                    h+=amount*(.38*sin(2*a+.43*j)+.342*sin(5*a+j)+.21*cos(11*a))
                    vs.append(pt(*polar(a,r,h)))
                    flush.append(.48+.44*min(1,(r-.8)/1.77)+groove*1.62-.132*ripple)
            if k:
                bridge(faces,segments,len(vs)-2*segments)
        # Narrow filaments with a dusting of split yellow pollen sacs
        for k in range(6):
            a=k*tau/6+j*1.58
            r=rr.uniform(.47,1.06)
            head=pt(*polar(a,r,rr.uniform(.53,1.27)))
            stalk=[pt(*polar(a,.27,-.53)),pt(*polar(a,r*.78,.44)),head]
            pollen.tube(stalk,[.098,.073,.045],0,5)
            for sign in (-1,1):
                anther=head+turn@Vector((.084*sign*cos(a),.084*sign*sin(a),.022*sign))
                pollen.ball(anther,(.144,.201,.23),rr.choice([1,2]),7,5,turn@Vector((0,.35,.7)),a)
        pollen.tube([pt(.0,.0,-.6),pt(-.04,.057,.92),pt(.14,.153,1.36)],[.105,.066,.069],0,6)
        pollen.ball(pt(.14,.153,1.38),(.107,.154,.11),0,8,6)
    m=plain('Gilt throat',(.79,.64,.27),.41,.21)
    nt=m.node_tree;n=nt.nodes.new
    attr=n('ShaderNodeAttribute');attr.attribute_name=N+'honey'
    pal=n('ShaderNodeValToRGB')
    cr=pal.color_ramp
    cr.elements[0].color=(.256,.103,.018,1)
    cr.elements[1].color=(.99,.967,.84,1)
    for u,c in [(.13,(.61,.08,.049)),(.27,(.614,.214,.061)),(.41,(.53,.515,.061)),(.52,(.89,.631,.133)),(.61,(1,.839,.34)),(.75,(1,.953,.711))]:
        cr.elements.new(u).color=(*c,1)
    nt.links.new(attr.outputs['Fac'],pal.inputs[0])
    nt.links.new(pal.outputs[0],craft.principled(m).inputs['Base Color'])
    craft.principled(m).inputs['Subsurface Weight'].default_value=.35
    craft.principled(m).inputs['Subsurface Scale'].default_value=.00026
    texture(m,2.43,.083,.43)
    o=mesh('Perianths',vs,faces,m,parent)
    o.data.attributes.new(N+'honey','FLOAT','POINT').data.foreach_set('value',np.array(flush,'f'))
    for j in range(29):
        x,y,z=vs[rr.randrange(13*50,24*50)+1450*rr.randrange(3)]
        pollen.ball((x,y,z+.04),(.069,.089,.103),rr.choice([1,2]),6,4)
    pollen.finish('Split anthers',[plain('Primrose',(.93,.785,.315)),plain('Anther',(.79,.262,.019)),plain('Saffron',(.99,.569,.034))],parent)

def flowers():
    global greenrib,rosevein
    rosevein=[plain('Rose midrib',(.787,.112,.19),.44),plain('Vein',(.834,.112,.239),.46)]
    greenrib=[plain('Lime',(.318,.379,.068)),plain('Green network',(.14,.228,.032))]
    rose=petal_skin('Raspberry',(.783,.009,.153),(1,.087,.247),(.287,.001,.042))
    blush=petal_skin('Camellia',(.807,.019,.249),(.997,.135,.391),(.33,.003,.061))
    wine=petal_skin('Mulberry',(.69,.007,.115),(.87,.041,.178),(.215,.002,.036))
    green=petal_skin('Jade',(.065,.189,.021),(.297,.416,.032),(.015,.048,.006),True)
    faded=petal_skin('Withering',(.17,.239,.021),(.47,.454,.06),(.038,.092,.011),True)
    old=petal_skin('Bleached by rain',(.863,.104,.19),(.981,.427,.386),(.42,.006,.068))
    x,y,z=base.BLOSSOM
    sprig=float_motion('Borne on water',(x-X)*1000,(y-Y)*1000,.045,-.693,29,-13,(z-P)*1000-.28,.8,1.23,14)
    blade(sprig,0,(1.2,.7,.05),.66,38,12.65,6,-1.47,3.8,blush)
    blade(sprig,1,(-1,1,.47),2.50,34,13.48,10,1.04,-1,rose)
    blade(sprig,2,(0,-1,.2),4.65,34,11.85,1.15,-1.44,-2.1,wine)
    blade(sprig,3,(-17,-10,-.47),3.34,41,11.5,3.1,-1.4,3.5,green)
    twig=Batch()
    twig.tube([(0,0,.3),(-4,-4,.04),(-16,-10,.02),(-20,-11,.18),(-24,-14,-.82),(-32,-25,-2.12)],[1.22,1.51,1.32,1.26,.96,1.12],0,9)
    twig.ball((-17.3,-10,.17),(2.1,1.63,1.52),1,10,8)
    twig.tube([(-21,-12,.12),(-21.6,-16,1.32),(-20,-17.73,2.64)],[.83,.69,.05],1,7)
    # Narrow torn sepals and a split stalk in the shadow of the bracts.
    for j in range(7):
        phi=1.83+j*2.399
        twig.ball(polar(phi,1.34,1.),(.67,.48,1.68+.52*sin(j*7)),2+j%2,10,7,polar(phi,.81,1),pear=.37)
    for j in range(5):
        phi=j*tau/5
        twig.tube([(x,y+.98*cos(phi),h+.98*sin(phi)) for x,y,h in [(-1,-1,.18),(-5,-4,.07),(-12,-8,.01),(-16,-10,.1)]],[.183,.305,.21,.156],(0,2,1,3,0)[j],6)
    wood=[plain('Soft olive',(.162,.184,.033)),plain('Bark',(.15,.061,.013)),plain('Burr green',(.258,.282,.046)),plain('Crushed red',(.399,.025,.048))]
    for k,m in enumerate(wood):
        craft.vary(m,scale=.64,hue=.026,value=.41,seed=k+10)
        texture(m,1.52,.131,.56)
    twig.finish('Broken spur',wood,sprig)
    florets(sprig)
    for i,(x,y,angle,dx,dy,rad,length,width,col) in enumerate([(80,66,-.4,11,-10,.28,29,10.6,old),(-71,-78,2.43,10,4,-.54,23,9,blush),(115,-56,-1.48,-6,-11,.68,39,9.51,faded)]):
        bit=float_motion('Windfall',x,y,angle,rad*1.45,dx*1.55,dy*1.46,.13,2.1*i+2)
        blade(bit,4+i,(-length*.41,0,.05),0,length,width,[1.6,2,2.2][i],[-1.1,-.7,-2][i],2,col)

def drawing():
    import region_basin_print as art
    # Local coordinates in mm. Twist the transfer a little under the ripples.
    image=bpy.data.images.new(N+'Fish among lotus',width=art.SIZE,height=art.SIZE,alpha=False)
    image.pixels.foreach_set(art.transfer().ravel())
    image.update()
    image.pack()
    nt=ivory.node_tree
    n=nt.nodes.new;link=nt.links.new
    tc=n('ShaderNodeTexCoord')
    xform=n('ShaderNodeMapping')
    xform.inputs['Location'].default_value=(.5,.5,0)
    xform.inputs['Rotation'].default_value[2]=-.43
    xform.inputs['Scale'].default_value=(1/art.SPAN,)*3
    link(tc.outputs['Object'],xform.inputs[0])
    tex=n('ShaderNodeTexImage');tex.image=image;tex.extension='EXTEND'
    link(xform.outputs[0],tex.inputs[0])
    # Limit to the inside bottom, avoiding projection up the sides
    sep=n('ShaderNodeSeparateXYZ')
    link(tc.outputs['Object'],sep.inputs[0])
    clip=craft._math(nt,'LESS_THAN',sep.outputs[2],-86.25)
    top=craft._math(nt,'GREATER_THAN',sep.outputs[2],-89.5)
    region=craft._math(nt,'MULTIPLY',top,clip)
    hs=next(n for n in nt.nodes if n.type=='HUE_SAT')
    link(craft._mix_color(nt,region,(.78,.705,.527),tex.outputs[0]),hs.inputs['Color'])

def wear(o,path,n):
    import region_basin_wear as grime
    heights,px=grime.make(path,DINGS,POCKS)
    image=bpy.data.images.new(N+'Loss of glaze',width=grime.WIDTH,height=grime.HEIGHT,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(px.ravel())
    image.update();image.pack()
    me=o.data
    uv=me.uv_layers.new(name=N+'Rolled glaze')
    values=np.zeros((len(me.loops),2),'f')
    strip=values[:-2*n].reshape((len(path)-1,n,4,2))
    strip[:,:,:,0]=(np.arange(n)[:,None]+np.array([0,1,1,0]))/n
    strip[:,:,0:2,1]=heights[:-1,None,None]
    strip[:,:,2:4,1]=heights[1:,None,None]
    uv.data.foreach_set('uv',values.ravel())
    # A feathered edge in the direction across each hand-painted band.
    edges=np.zeros(len(me.loops),'f')
    edges[:-n*2]=np.tile([0.,0.,1.,1.],(len(path)-1)*n)
    me.attributes.new(N+'stripe','FLOAT','CORNER').data.foreach_set('value',edges)
    for m in me.materials:
        nt=m.node_tree
        nnode=nt.nodes.new
        link=nt.links.new
        tex=nnode('ShaderNodeTexImage');tex.image=image
        split=nnode('ShaderNodeSeparateColor');link(tex.outputs[0],split.inputs[0])
        loss,oxidation,dirt=split.outputs[:3]
        p=craft.principled(m)
        steel=nnode('ShaderNodeValToRGB')
        cr=steel.color_ramp
        cr.elements[0].color=(.024,.029,.033,1)
        cr.elements[1].color=(.815,.68,.414,1)
        for t,c in [(.26,(.062,.039,.026)),(.51,(.134,.033,.006)),(.79,(.418,.094,.012)),(.86,(.51,.243,.075))]:
            cr.elements.new(t).color=(*c,1)
        link(oxidation,steel.inputs[0])
        basecol=craft._source(nt,p.inputs['Base Color'])
        if m not in (ivory,ruby):
            def op(code,a,b,clamp=False):
                return craft._math(nt,code,a,b,clamp=clamp)
            row=nnode('ShaderNodeAttribute');row.attribute_name=N+'stripe'
            x=row.outputs['Fac']
            edge=op('MINIMUM',x,op('SUBTRACT',1.,x))
            pigment=craft._noise(nt,1.83,2.61,seed=33).outputs[0]
            soft=op('SUBTRACT',op('MULTIPLY',pigment,1.85),op('MULTIPLY',edge,7),True)
            ground=op('MULTIPLY',op('SUBTRACT',pigment,.53),1.21,True)
            scrub=op('ADD',op('MULTIPLY',soft,.47),op('MULTIPLY',ground,.78),True)
            basecol=craft._mix_color(nt,scrub,basecol,(.745,.579,.326))
        dirty=craft._mix_color(nt,craft._math(nt,'MULTIPLY',dirt,1.33,clamp=True),basecol,(.164,.074,.021))
        link(craft._mix_color(nt,loss,dirty,steel.outputs[0]),p.inputs['Base Color'])
        raw=craft._source(nt,p.inputs['Roughness'],'VALUE')
        link(craft._math(nt,'ADD',raw,craft._math(nt,'MULTIPLY',craft._math(nt,'ADD',dirt,loss),.33),clamp=True),p.inputs['Roughness'])
        link(craft._math(nt,'SUBTRACT',.4,craft._math(nt,'ADD',dirt,loss),clamp=True),p.inputs['Coat Weight'])
        link(craft._math(nt,'MULTIPLY',loss,craft._math(nt,'SUBTRACT',.89,oxidation,clamp=True)),p.inputs['Metallic'])
        b=nnode('ShaderNodeBump')
        b.invert=True;b.inputs['Strength'].default_value=.65;b.inputs['Distance'].default_value=.00029
        link(craft._math(nt,'ADD',loss,craft._math(nt,'MULTIPLY',dirt,.26)),b.inputs['Height'])
        link(p.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
        link(b.outputs[0],p.inputs['Normal']);link(b.outputs[0],p.inputs['Coat Normal'])

def patina():
    # Beads flattened where they wet the glaze. Most hang under the near
    # roll or collect on the exposed inside face opposite the camera.
    rr=random.Random(SEED*7)
    bead=Batch()
    for i in range(RIM_BEADS):
        a=rr.random()*tau
        r=.29+rr.random()**2*(1.61 if i<268 else 2.04)
        if i%4==0:
            a=rr.uniform(.08,3.7)
        if i>=268:
            a=[.97,1.59,2.147,3.028,1.19,5.79][i%6]+.082*sin(i*6.9)
        if i%3==0:
            q=rr.uniform(-.79,1.76)
            rad=R-4.58+4.6*cos(q);h=L-4.6+4.6*sin(q)
            normal=polar(a,cos(q),sin(q))
        elif i%4==1:
            rad=rr.uniform(172.15,178.35)
            h=L-.11*max(0,175.2-rad)**1.47
            normal=polar(a,-.09*max(0,175.2-rad),1)
        else:
            inner=(sin(a)>.1 or i%3==1)
            h=rr.uniform(3,16.7) if inner else rr.uniform(-76,13.5)
            rad=WALL+.372*h+(0 if inner else 3)
            normal=polar(a,-1 if inner else 1,.372 if inner else -.372)
        norm=Vector(normal).normalized()
        pt=Vector(turn(a,rad,h))+norm*(.071*r)
        bead.ball(pt,(r,r*rr.uniform(.79,1.77),r*rr.uniform(.72,1.08)),0,14 if r>1 else 8,9 if r>1 else 6,norm)
        if rr.random()<.42:
            tang=Vector((-sin(a),cos(a),0))
            d=r*rr.uniform(.17,.49)
            bead.ball(pt+tang*(r*1.7)+norm*(.074*r),(d,d*1.2,d*.88),0,8,5,norm)
    # Long runs ending in gravid drops and a chain of tiny beads.
    for i,a in enumerate(DRAG_ANGLES):
        inner=i<6
        sign=-1 if inner else 1
        z0=rr.uniform(2.45,6) if inner else rr.uniform(-66,-21)
        path=[];width=[]
        rnd=random.Random(6831+i)
        for k in range(19):
            t=k/18
            z=z0+(16-z0)*t
            phi=a+(.0039*sin(t*7+i)+.0013*sin(t*17+i))*t+.002*sin(t*4)
            p=turn(phi,WALL+.372*z+(0 if inner else 3.),z)
            path.append(p)
            width.append((.79+1.27*exp(-7*t)-.41*t+.144*sin(18*t+i)+rnd.uniform(-.11,.18)))
            if k in (2,4,7,9,11,12,16,18):
                r=rnd.uniform(.12,.44)
                dist=width[-1]+rnd.uniform(.05,1.2)
                loc=Vector(p)+Vector((-sin(phi),cos(phi),0))*dist*rnd.choice([-1,1])
                bead.ball(loc,(r,r*rnd.uniform(.76,1.55),r*.76),0,8,5,polar(phi,sign,-sign*.372))
        # Receding liquid leaves a thin flattened film rather than a wire.
        run=Batch()
        run.tube(path,width,0,8)
        axis=Vector(polar(a,sign,-sign*.372)).normalized()
        basepoint=Vector(path[0])
        for v in run.v:
            pt=Vector(v)
            bead.v.append(tuple(pt-.842*(pt-basepoint).dot(axis)*axis))
        off=len(bead.v)-len(run.v)
        bead.f.extend(tuple(v+off for v in face) for face in run.f)
        bead.i.extend(run.i)
        r=rnd.uniform(1.01,2.06)
        bead.ball(path[0],(r,r*rnd.uniform(1.19,1.78),r*.89),0,15,9,axis,pear=.11)
    bead.finish('Clinging drops on roll and wall',nectar)

def foam():
    # A second Fresnel return from the underside of a thin bubble.
    m=bpy.data.materials.new(N+'Soap traces')
    m.use_nodes=True
    nt=m.node_tree;link=nt.links.new;n=nt.nodes.new
    tr=n('ShaderNodeBsdfTransparent')
    tr.inputs[0].default_value=(.985,.992,.989,1.)
    mirror=n('ShaderNodeBsdfAnisotropic')
    mirror.inputs['Roughness'].default_value=.061
    fr=n('ShaderNodeFresnel')
    fr.inputs[0].default_value=1.333
    mix=n('ShaderNodeMixShader')
    power=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',fr.outputs[0],.68),.104)
    link(power,mix.inputs[0])
    link(tr.outputs[0],mix.inputs[1]);link(mirror.outputs[0],mix.inputs[2])
    link(mix.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])
    return m

def ride(name,x,y,drift,angle,phase,radius=1.,elevation=0):
    # Small debris follows the same profile as the main surface at every frame.
    o=obj(name,None,root)
    for f,(main,echo,_) in enumerate(wave_cache):
        t=f/120-.5
        u=x+drift[0]*t+1.72*sin(f*.142+phase)
        v=y+drift[1]*t+.92*cos(f*.118-phase)
        s=max(1.,radius)
        d,ref,_,strength,fade=polar_samples(u+np.array([0,s,0]),v+np.array([0,0,s]))
        r=np.arange(len(main))/PROFILE_SAMPLING
        h=(np.interp(d,r,main)+np.interp(ref,r,echo)*strength)*fade
        h+=1.48*np.exp(-np.maximum(0,WALL+.85-np.hypot(u,v))/1.85)
        o.location=(u,v,h[0]+elevation)
        q=Quaternion((1,0,0),float((h[2]-h[0])/s))@Quaternion((0,1,0),float((h[0]-h[1])/s))@Quaternion((0,0,1),angle+.43*t+.14*sin(f*.087+phase))
        o.rotation_euler=q.to_euler()
        key(o,f,'location','rotation_euler')
    return o

def jetsam():
    global wave_cache
    rr=random.Random(SEED+88)
    wave_cache=[waveguide(f,np.arange(0.,412.,1/PROFILE_SAMPLING)) for f in range(122)]
    air=foam()
    # Clusters with a large central film and close packing of satellite cells.
    seeds=BUBBLE_SEEDS
    for j,(x,y) in enumerate(seeds):
        parent=ride('Foam raft',x,y,(rr.uniform(-8,11),rr.uniform(-8,7)),rr.random()*tau,j*3,1.75)
        radius=rr.uniform(.562,2.18)
        batch=Batch()
        if j%3==1:
            blister=Batch()
            blister.ball((0,0,-.24),(radius,radius,radius*.84),0,20,13)
            bubble=blister.finish('Film giving way',air,parent)
            f=AIR_FRAMES[j//3]
            for k,scale in [(f-1,1.),(f,1.07),(f+.4,.001)]:
                bubble.scale=(scale,)*3
                key(bubble,k,'scale')
        else:
            batch.ball((0,0,-.19),(radius,radius,radius*(.82+.18*sin(j))),0,16,10)
        for i in range(BUBBLE_SATELLITES[j]):
            a=i*1.03+rr.random()*.16
            r=rr.uniform(.26,.72)*min(1.32,radius*.75)
            batch.ball(polar(a,r+radius-.05,-.063),(r,r,r*.92),0,12,7)
        # Siblings stay rafted at a contact edge as the larger bubble pops.
        rr2=random.Random(227+j)
        if j in (0,2,5,7,10,11):
            for k in range(rr2.randint(3,8)):
                ang=rr2.uniform(-.24,1.35)
                r=rr2.uniform(.132,.447)
                batch.ball(polar(ang,radius+rr2.uniform(.97,2.56),-.03),(r,r,r*.86),0,9,5)
        batch.finish('Trailing bubbles',air,parent)
    grit=[plain('Ochre tips',(.52,.206,.023)),plain('Tea fibre',(.153,.047,.009)),plain('Old silk',(.48,.305,.136)),plain('Charcoal speck',(.046,.035,.015)),plain('Seed husk',(.39,.337,.072)),plain('Red ticket',(.378,.021,.023))]
    for j in range(LINT_PATCHES):
        a=rr.random()*tau; d=rr.uniform(64,148)
        x,y,z=polar(a,d,0)
        bit=ride('Silt',x,y,(rr.uniform(-11,9),rr.uniform(-8,7)),rr.random()*tau,j,1.35)
        dust=Batch()
        for i in range(j,POLLEN,LINT_PATCHES):
            r=rr.uniform(.21,.73)
            dust.ball((rr.gauss(0,1.77),rr.gauss(0,1.25),.05),(r*rr.uniform(.53,2.8),r*.71,r*.44),rr.randrange(5),7,5,tilt=rr.random()*pi)
        if j<FIBRES:
            points=[(t*6-3,.43*sin(t*5+j)+.113*sin(t*16),.12+.11*cos(j+4*t)) for t in np.linspace(0,1,16)]
            dust.tube(points,[.041+.041*sin(t*pi) for t in np.linspace(0,1,16)],rr.choice([1,2,3,5]),5)
        dust.finish('Husks and lint',grit,bit)
    # A rolled tea leaf, one wisp of grass and an old red paper tear.
    for j,(x,y,a,l,w,m) in enumerate([(-132,51,.88,13,2.34,1),(5,124,-.38,21,1.25,4),(129,26,2.41,9,2.47,5)]):
        bit=ride('Lane scrap',x,y,(5,-7),a,j*2,4.1)
        vs=[];fs=[];idx=[]
        for k in range(22):
            t=k/21
            for h in range(6):
                q=(h-2.5)/2.5
                edge=(.87+.16*rr.random()) if j==2 else max(.03,sin(t*pi)**.66)
                vs.append(((t-.5)*l+(.67*rr.random() if k in [0,21] else 0),q*w*edge+1.2*sin(t*4),-.14+.39*q*q+.4*sin(5*t+j)+.21*q*sin(8*t)))
                if k and h:
                    u=len(vs)-1
                    fs.append((u-7,u-1,u,u-6))
                    idx.append(m if j!=2 or h!=3 or k>13 else 2)
        o=mesh('Tattered',vs,fs,grit,bit,idx)
        o.modifiers.new('Rolled edge','SOLIDIFY').thickness=.13
        if j==1:
            straw=[plain('Dry straw',(.445,.223,.035),.51),plain('Burr',(.18,.058,.008)),plain('Silken tips',(.85,.619,.27),.35),plain('Ochre seed',(.579,.312,.047))]
            grass_seed(bit,straw)
    surface_bits(grit,air)
    bottom=Batch()
    for j in range(GRIT):
        a=rr.random()*tau;d=rr.uniform(33,107)
        r=rr.uniform(.1,.59)
        bottom.ball(polar(a,d,-86.96),(r*.72,r*1.3,r*.59),rr.choice([0,1,3]),8,5,tilt=a)
    bottom.finish('Grit under water',grit)
    shore(air)
    trapped_air(air)
    skater()
    wave_cache.clear()

def focus_pattern():
    """Approximate the moving caustic pattern that no-caustics Cycles loses.
    Forward project incident rays through each annular section, splat on the
    floor, blur by the angular size of the source. This only modulates diffuse
    pigment reflectance. No emission, no new light. Phase is in the file."""
    size=1152
    width=288
    scale=size/width
    rows=122
    r=np.arange(0.,width,.05)
    pixels=np.ones((rows,size,4),'f')
    bins=np.linspace(0,width,size+1)
    for frame in range(rows):
        h,_,_=waveguide(frame,r)
        slope=np.gradient(h,.05)
        for k,(depth,blur) in enumerate([(87,1.32),(62,2.86)]):
            tilt=np.arctan(slope)
            distance=r+(depth+h)*np.tan(tilt-np.arcsin(np.sin(tilt)/1.333))
            power=np.histogram(np.abs(distance),bins,weights=r+.1)[0]
            norm=np.histogram(r,bins,weights=r+.1)[0]
            x=np.arange(-45,46)/scale
            kernel=np.exp(-.5*(x/blur)**2)
            kappa=np.convolve(power,kernel,'same')/np.maximum(np.convolve(norm,kernel,'same'),.001)
            pixels[frame,:,k]=.5+.5*np.tanh((kappa-1)*1.3)
    image=bpy.data.images.new(N+'Refracted irradiance',width=size,height=rows,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(pixels.ravel())
    image.update();image.pack()
    nt=ivory.node_tree;n=nt.nodes.new;link=nt.links.new
    pos=n('ShaderNodeTexCoord').outputs['Object']
    xyz=n('ShaderNodeSeparateXYZ')
    link(pos,xyz.inputs[0])
    def op(code,a,b,clamp=False):
        return craft._math(nt,code,a,b,clamp=clamp)
    time=n('ShaderNodeValue')
    time.label='Frame centres'
    for f in (0,121):
        time.outputs[0].default_value=(f+.5)/rows
        key(time.outputs[0],f,'default_value')
    action=nt.animation_data.action
    action.name=N+'Focus of refracted light'
    for fc in action.fcurves:
        for kp in fc.keyframe_points:kp.interpolation='LINEAR'
    def sample(x,y,slot):
        dx=op('SUBTRACT',xyz.outputs['X'],x);dy=op('SUBTRACT',xyz.outputs['Y'],y)
        radius=op('POWER',op('ADD',op('MULTIPLY',dx,dx),op('MULTIPLY',dy,dy)),.5)
        uv=n('ShaderNodeCombineXYZ')
        link(op('DIVIDE',radius,width),uv.inputs[0])
        link(time.outputs[0],uv.inputs[1])
        tex=n('ShaderNodeTexImage')
        tex.image=image;tex.extension='EXTEND';link(uv.outputs[0],tex.inputs[0])
        sep=n('ShaderNodeSeparateColor');link(tex.outputs[0],sep.inputs[0])
        return op('SUBTRACT',sep.outputs[slot],.5)
    # Displaced centres from bulb and sky
    axis=Vector(base.HIT)-Vector(base.BULB)
    axis.z=0;axis.normalize()
    bulb=sample(A+axis.x*61,B+axis.y*61,0)
    sky=sample(A-6,B+26,1)
    pattern=op('ADD',op('MULTIPLY',bulb,.85),op('MULTIPLY',sky,.61))
    z=xyz.outputs['Z']
    mask=op('MULTIPLY',op('MULTIPLY',op('SUBTRACT',-16.,z),.022,True),op('GREATER_THAN',z,-89))
    # Inside surface of the pressed bowl only. Avoid projecting onto the foot.
    normal=n('ShaderNodeNewGeometry').outputs['Normal']
    vertical=n('ShaderNodeSeparateXYZ');link(normal,vertical.inputs[0])
    mask=op('MULTIPLY',mask,op('GREATER_THAN',vertical.outputs['Z'],0.))
    light=op('ADD',.955,op('MULTIPLY',mask,pattern))
    sock=craft.principled(ivory).inputs['Base Color']
    mult=n('ShaderNodeVectorMath');mult.operation='SCALE'
    link(sock.links[0].from_socket,mult.inputs[0])
    link(light,mult.inputs['Scale'])
    link(mult.outputs[0],sock)

def exterior():
    import region_basin_print as art
    pixels=art.plum_bough()
    img=bpy.data.images.new(N+'Plum bough',width=pixels.shape[1],height=pixels.shape[0],alpha=False)
    img.pixels.foreach_set(pixels.ravel());img.update();img.pack()
    nt=ivory.node_tree
    link=nt.links.new;n=nt.nodes.new
    coords=n('ShaderNodeTexCoord')
    z=n('ShaderNodeSeparateXYZ')
    link(coords.outputs['Object'],z.inputs[0])
    def op(k,x,y):
        return craft._math(nt,k,x,y)
    theta=.34
    x=op('ADD',op('MULTIPLY',z.outputs[0],cos(theta)),op('MULTIPLY',z.outputs[1],sin(theta)))
    uv=n('ShaderNodeCombineXYZ')
    link(op('ADD',.5,op('DIVIDE',x,128)),uv.inputs['X'])
    link(op('DIVIDE',op('ADD',z.outputs[2],77),64),uv.inputs['Y'])
    tex=n('ShaderNodeTexImage');tex.image=img;tex.extension='CLIP'
    link(uv.outputs[0],tex.inputs[0])
    normal=n('ShaderNodeSeparateXYZ')
    link(n('ShaderNodeNewGeometry').outputs['True Normal'],normal.inputs[0])
    facing=op('MULTIPLY',op('LESS_THAN',normal.outputs[1],-.46),op('LESS_THAN',z.outputs[1],-50.))
    clip=op('MULTIPLY',op('MULTIPLY',tex.outputs[1],facing),.92)
    hs=next(k for k in nt.nodes if k.type=='HUE_SAT')
    link(craft._mix_color(nt,clip,hs.inputs['Color'].links[0].from_socket,tex.outputs[0]),hs.inputs['Color'])

# A rivulet holds, slips, hangs again and finally merges with the waterline.
# The two returns register as small off-axis wave packets, between the plinks.
def rivulets():
    for i,(a,f,r) in enumerate(WALL_DRIPS):
        o=unitdrop('Creeping bead',18,12,.18)
        o.rotation_euler=Vector(polar(a,.372,1)).to_track_quat('Z','Y').to_euler()
        for t,z,size,elong in [(-31,19,.1,.86),(-24,17,.7,.97),(-18,15.4,1.,1.29),(-15,14.7,1.02,1.03),(-9,14.1,1.04,1.18),(-5,12.4,1.12,1.38),(-3,10.7,1.17,1.26),(-1,6.6,1.2,1.92),(0,2.8,.93,1.61),(1,.49,.51,.87),(2,-.1,.001,1.)]:
            rr=r*size
            pt=turn(a+.0015*sin(z*.42)-.00031*z,WALL+.372*z-.24*rr,z)
            locate(o,f+t,pt,(rr*.91,rr,rr*elong))
        off=polar(a,WALL-1.87,0)
        secondaries.append((f,off[0],off[1],.27))

def minor_waves(frame):
    rr=np.arange(MINOR_POINTS,dtype='f')/PROFILE_SAMPLING
    out=np.zeros((MINOR_POINTS*((len(secondaries)+2)//3),3),'f')
    for j,(f,x,y,w) in enumerate(secondaries):
        age=frame-f
        if age<0 or age>17:continue
        p=rr-(4.2 if w<.12 else 5.46)*age-2
        s=w*np.cos(.414*p)*np.exp(-(p/(6+.83*age))**2-age*.16)
        s*=np.clip((91-rr)/14,0,1)*np.clip(rr/4.1,0,1)
        off=(j//3)*MINOR_POINTS
        out[off:off+MINOR_POINTS,j%3]=s
    return out

def flex(parts,i,angle,at,length):
    """Bend veins, tissue and clinging dew as one, without a live deformer."""
    frames=range(0,123,2)
    phase=(i+1)*1.639
    # Vary the response by the length, exposure and delay to the wave front
    distance=[82,132,112,148,100,128,83][i]
    def bend(f):
        breeze=sum(exp(-((f-peak)/9.)**2) for peak in (33,96))
        h=.28*sin(.16*f+phase)+.14*sin(f*.297+phase)+breeze*.46*sin(.21*f+phase)
        for k,w in EVENTS:
            t=f-k-distance/8.34
            h+=.48*w*sin(1.04*t+phase)*exp(-(t/5.6)**2)
        return max(-1.,min(1.,h))
    vals=[bend(f) for f in frames]
    for o in parts:
        co=np.empty(len(o.data.vertices)*3,dtype='f')
        o.data.vertices.foreach_get('co',co)
        points=co.reshape((-1,3))
        x=points[:,0]-at[0];y=points[:,1]-at[1]
        t=np.clip((x*cos(angle)+y*sin(angle))/length,0,1.1)
        q=y*cos(angle)-x*sin(angle)
        points[:,2]+=(t**1.75)*(1.7 if i in [0,1,3] else 1.24)+q*.093*t
        points[:,0]-=.49*cos(angle)*t**2
        points[:,1]-=.49*sin(angle)*t**2
        o.shape_key_add(name='Rest')
        keys=o.data.shape_keys
        keys.name=o.name+' fold'
        sk=o.shape_key_add(name='Flex',from_mix=False)
        sk.data.foreach_set('co',co)
        sk.slider_min=-1.
        for f,val in zip(frames,vals):
            sk.value=val;key(sk,f,'value')
        keys.animation_data.action.name=o.name+' flutter'

# A pond skater, on the far side of the caught rain. The middle legs pull
# against the surface, the long hind pair trail and steer. Contacts drive very
# local dimples through the same node tree as the floating flower.
def skater():
    pivot=obj('Pond skater',None,root)
    mats=[plain('Chestnut black',(.033,.018,.012),.23,.21),
          plain('Bronze wing case',(.087,.054,.029),.38,.28,.29),
          plain('Silver stripe',(.57,.412,.179),.32,.2,.18),
          plain('Compound eyes',(.014,.007,.005),.145,.41),
          plain('Joint',(.201,.068,.015),.32,.18)]
    b=Batch()
    b.ball((-.92,0,1.89),(3.18,.57,.46),0,14,9)
    b.ball((1.04,0,2.02),(1.96,.804,.66),1,16,10)
    b.ball((3.13,0,1.89),(.719,.66,.53),0,16,9)
    b.tube([(3.51,0,1.84),(3.35,0,1.17),(2.24,0,1.24)],[.196,.14,.03],4,7)
    for sign in [-1,1]:
        b.ball((3.18,sign*.57,2.),(.375,.274,.376),3,13,9)
        b.tube([(3.53,sign*.33,1.94),(4.36,sign*.57,2.16),(5.23,sign*1.15,2.53),(6.1,sign*2.18,2.39),(6.98,sign*2.87,2.26)],[.117,.088,.08,.068,.038],0,7)
        b.ball((-.83,sign*.32,2.33),(2.93,.37,.29),1,14,9,tilt=.049*sign)
        b.tube([(2.57,sign*.48,2.34),(1.11,sign*.65,2.42),(-.236,sign*.635,2.46),(-2.18,sign*.5,2.35),(-3.48,sign*.29,2.29)],[.08,.129,.087,.068,.014],2,7)
        b.tube([(2.14,sign*.11,2.59),(.664,sign*.075,2.61),(-1.32,sign*.069,2.42),(-3.41,sign*.108,2.37)],[.062,.086,.042,.009],0,6)
        for j in range(6):
            b.tube([(-j*.53,sign*.11,2.542),(-j*.53-.38,sign*.4,2.59),(-j*.53-.51,sign*.51,2.52)],[.036,.059,.023],0,4)
    b.finish('Velvet backed skater',mats,pivot)
    legs=[]
    for j,(x,l,a) in enumerate([(2.12,5.32,.58),(.19,13.87,1.69),(-.82,12.64,2.67)]):
        for sign in (-1,1):
            leg=Batch()
            points=[(0,0,0),(.14*l,.13,.29),(.43*l,0,1.13),(.52*l,-.165,.91),(.79*l,-.21,-1.65),(.88*l,0,-1.93),(l,.146,-1.96)]
            leg.tube(points,[.18,.146,.135,.11,.107,.094,.046],0,7)
            leg.ball(points[2],.174,4,8,5)
            leg.ball(points[4],.112,4,8,5)
            leg.tube([(.09*l,.12,.253),(.24*l,.12,.712),(.424*l,.07,1.246)],[.072,.061,.029],2,5)
            ob=leg.finish('Sculling leg',mats,pivot)
            ob.location=(x,.45*sign,1.88)
            legs.append((ob,x,l,a,j,sign))
    def ht(x,y):
        d,back,_,power,fade=polar_samples(x,y)
        return (np.interp(d,r,main)+np.interp(back,r,echo)*power)*fade
    r=np.arange(0.,412.,1/PROFILE_SAMPLING)
    for f,(main,echo,_) in enumerate(wave_cache):
        x=49+.9*sin(.12*f)
        y=90+.84*cos(.085*f)
        yaw=2.9+.12*sin(.16*f)
        row=0
        for t,dx,dy,swing in SKATER_STROKES:
            advance=1-exp(-max(0,f-t)/3.5)
            x-=dx*advance
            y+=dy*advance
            yaw+=.51*(.5+.5*math.tanh((f-t+4)/3)) if t>22 else 0.
            row+=swing*(exp(-((f-t-2)/2.25)**2)-.77*exp(-((f-t+1.27)/1.65)**2))
        z=ht(x,y)
        pivot.location=(x,y,z)
        pivot.rotation_euler.z=yaw
        key(pivot,f,'location','rotation_euler')
        for ob,x0,l,angle,j,side in legs:
            d=angle+row*[.11,.88,-.128][j]+.044*sin(f*.27+side)
            u=x0+l*.93*cos(d)
            v=side*(.45+l*.93*sin(d))
            h=ht(x+u*cos(yaw)-v*sin(yaw),y+u*sin(yaw)+v*cos(yaw))
            if j==1 and any(f==stroke[0]+2 for stroke in SKATER_STROKES):
                secondaries.append((f,x+u*cos(yaw)-v*sin(yaw),y+u*sin(yaw)+v*cos(yaw),.115))
            lift=.36*max(0.,-row) if j==1 else 0
            ob.rotation_euler=(0,(z-h+.162-lift)/l,d*side)
            key(ob,f,'rotation_euler')

def trapped_air(material):
    # The cavity traps a little air. It comes back up behind the capillary jet,
    # drifts out and bursts. Keep these specks clear of the approaching drop.
    rr=random.Random(AIR_SEED)
    for j,(hit,count) in enumerate(zip(base.IMPACTS,AIR_RETURNS)):
        for k in range(count):
            drop=Batch()
            radius=rr.uniform(.52,1.29)
            drop.ball((0,0,0),(radius,radius,radius*.92),0,13,9)
            obj=drop.finish('Entrained air',material)
            born=hit+rr.randint(2,4)
            pop=born+rr.randint(6,17)
            a=rr.uniform(1.76,5.69)
            d=rr.uniform(5.2,12.4)
            push=rr.uniform(3.,14.)
            for f in range(born-1,pop+2):
                age=f-born
                r=d+push*(1-exp(-max(0,age)*.35))
                x=A+cos(a)*r+sin(age*.29)
                y=B+sin(a)*r-.11*age
                profile=wave_cache[min(121,f)][0]
                h=profile[round(hypot(x-A,y-B)*PROFILE_SAMPLING)]
                z=h-.13-min(9.,max(0.,2-age)**2*1.66)
                scale=.001 if f<born or f>pop else (.68 if age==0 else (1.09 if f==pop else 1.))
                locate(obj,f,(x,y,z),scale)


def shore(air):
    # Water waves pile fragments of foam up at the high side of the meniscus.
    # Walk along a narrow curved band, accepting only non-overlapping bubbles.
    rr=random.Random(1232)
    for j,(start,extent,n) in enumerate([(1.23,34,31),(1.973,17,14),(2.6,27,19),(.64,27,21),(-1.64,33,22),(-.39,15,12)]):
        cells=[]
        batch=Batch()
        for k in range(n*6):
            x=rr.gauss(0,extent*.295)
            d=rr.uniform(.19,1.52)*(.55 if k>6 else 1)
            y=.27+d+rr.expovariate(1.)*1.48
            if y>7.5 or abs(x)>extent/2: continue
            if any((u-x)**2+(v-y)**2<.93*(d+h)**2 for u,v,h in cells):continue
            cells.append((x,y,d))
            a=start+x/WALL
            z=2.47*exp(-(y+.7)/2.)-.12*d
            batch.ball(polar(a,WALL-y,z),(d,d,d*.927),0,12 if d>.84 else 8,7 if d>.84 else 5)
            if len(cells)>=n:break
        film=batch.finish('Shored foam',air)
        for f in range(0,125,4):
            film.rotation_euler.z=.012*sin(.039*f+j)+.004*sin(.16*f+3*j)
            film.location.z=.083*sin(j+f*.257)
            key(film,f,'location','rotation_euler')

def grass_seed(pivot,straw):
    # A grass spikelet and its pale guard hairs, caught on the yellow blade.
    rnd=random.Random(21371)
    grain=Batch()
    def shaft(u,side=0,h=0):return (21*u-10.5,1.2*sin(4*u)+side,.03+.4*sin(5*u+1)+h)
    grain.tube([shaft(u,0,.095) for u in np.linspace(-.22,.92,16)],[.169-i*.008 for i in range(16)],2,6)
    for side in [-1,1]:
        grain.tube([shaft(u,side*sin(pi*u)*.68,.126) for u in np.linspace(.08,.98,16)],.064,0,4)
    for j in range(9):
        u=.46+j*.057
        sign=-1 if j%2 else 1
        y=sign*(1-u+.57)
        d=rnd.uniform(1.14,2.03)
        a=sign*rnd.uniform(.22,.72)
        r=rnd.uniform(.31,.548)
        grain.ball(shaft(u,y,.33),(d,r,r),rnd.choice([0,1,3]),10,6,tilt=a)
        grain.tube([shaft(u+t*d/21*cos(a),y+t*d*sin(a),.28+r*(1-abs(t)**2)) for t in [-.82,-.21,.32,.98]],[.043,.084,.066,.042],2,4)
        for k in range(3):
            width=rnd.uniform(.4,.96); l=rnd.uniform(3.,6.3)
            grain.tube([shaft(u+(d*.45+l*t)/21,y+(d*.44+l*t)*sin(a)*width+.13*sin(7*t+j),.42+.4*t*sin(t*4+j)) for t in [0,.31,.61,.82,1]],[.087,.072,.061,.049,.019],rnd.choice([0,1,2]),4)
    grain.finish('Awns',straw,pivot)

def surface_bits(grit,air):
    rr=random.Random(863)
    # Small loose skeins of a frayed cotton towel
    for j,(x,y,a) in enumerate([(-99,58,.46),(64,85,1.83),(-24,119,1.15),(-2,-126,2.5)]):
        o=ride('Flotsam',x,y,(-7.,8.),a,1.9*j,5)
        b=Batch()
        for i in range(3):
            v=np.linspace(0,1,26)
            ts=v*(1-.05*i)
            def fiber(t):
                return (t*11+1.9*cos(9*t+j),2.1*sin(6*t+j)+(.152+.13*i)*sin(21*t+i),.047+.12*sin(19*t+i))
            b.tube([fiber(t) for t in ts],[.013+.064*sin(pi*t)**.33 for t in v],(1,2,5)[(i+j)%3],4)
        for i in range(5):
            p=Vector(fiber(rr.uniform(.2,.91)))
            d=rr.uniform(.12,.298)
            b.ball(p,(d*1.6,d,d*.87),rr.choice([0,2,4]),7,4,tilt=rr.uniform(0,3))
        b.finish('Threads and pollen',grit,o)
    # Drifting bubble patches hugging the last leaves
    for j,(x,y) in enumerate([(-70,-13),(-91,18),(89,49),(99,-72),(-86,-84)]):
        parent=ride('Surface tension',x,y,[(21,-11),(17,-11),(15,-13),(-9,-13),(14,7)][j],rr.random()*tau,j,2.1)
        b=Batch()
        for i in range(8):
            r=rr.uniform(.27,.82) if i else 1.51
            p=polar(i*.78,rr.uniform(1.68,3.07) if i else 0,-r*.13)
            b.ball(p,(r,r,r*.89),0,9 if i else 15,6 if i else 8)
        b.finish('Clinging froth',air,parent)


def crest_beads(x,y,t,fields):
    rr=random.Random(72473)
    # Find the strongest local cusps. Let the detached beads keep the velocity
    # of the expanding lip for a further two or three frames, then fall back.
    n=90
    d,_,flute,_,_=fields
    sc=np.sin(6*t+.86*np.cos(4*t))+.71*np.sin(11*t+.92)+.28*np.sin(13*t+2)+.37*np.sin(3*t+1.2)
    for j,(f,phase) in enumerate(zip(base.IMPACTS,[.3,1.58,2.76,4.13,5.98])):
        ribs=flute[:n]*cos(phase)+sc[:n]*sin(phase)
        amp,echo,dr=waveguide(f+1,d[:n])
        z=amp+dr*ribs
        h=z.max(axis=0)
        peaks=np.flatnonzero((h>np.roll(h,-1))&(h>np.roll(h,1)))
        for k in sorted(peaks,key=lambda k:-h[k])[:[3,2,4,2,3][j]]:
            row=int(z[:,k].argmax());a=t[row,k]
            r=rr.uniform(.51,1.13)
            o=unitdrop('Breaking lace',12,8,.133)
            o.rotation_euler=(0,.39,a)
            dx=dr[row,k]*(.928+.287*ribs[row,k])
            p=Vector((x[row,k]+dx*cos(a),y[row,k]+dx*sin(a),h[k]-.13))
            vx=rr.uniform(5.,9.3);vz=rr.uniform(7.,16.)
            for dt in (-.67,-.21,0,.35,.61,1,1.42,2,2.4,3,3.4):
                pt=p+Vector(polar(a,dt*vx,dt*(vz-8.516*dt)))
                sz=r*max(.001,min(1.,(dt+.67)*2.4,(pt.z+r)/r))
                locate(o,f+1+dt,pt,(sz,sz,sz*(1.05+.43*exp(-(dt/.23)**2))))
                if pt.z<-r and dt>0:break

def sliding_dew(blade,point,i):
    # Track the local surface with the blade's own flex shape key. These
    # four drops hang in a crease until a wave shakes them loose.
    if i not in (0,1,3,4):return
    t0,u0,t1,u1,beg,end,radius={
        0:(.764,-.39,.415,-.065,46,72,1.59),
        1:(.665,.47,.196,.282,13,39,1.22),
        3:(.482,-.81,.399,-.018,82,111,1.16),
        4:(.707,-.724,.451,-.128,56,71,1.37)
    }[i]
    drop=Batch()
    drop.ball((0,0,0),(1.,1.09,.83),0,18,12,pear=.154)
    b=drop.finish('Slipping dew',nectar,blade.parent)
    shape=blade.data.shape_keys
    fc=shape.animation_data.action.fcurves[0]
    for f in range(0,123,2):
        travel=0.;speed=0.
        for when,power,width in [(.18,.17,.052),(.49,.27,.125),(.86,.56,.086)]:
            d=((f-beg)/(end-beg)-when)/width
            h=math.tanh(d)
            travel+=power*(.5+.5*h)
            speed+=power*(1-h*h)
        t=t0+(t1-t0)*travel
        u=u0+(u1-u0)*travel+.063*sin(5*travel)
        p=point(t,u)
        a=(point(t+.005,u)-point(t-.005,u)).normalized()
        c=(point(t,u+.019)-point(t,u-.019)).normalized()
        normal=a.cross(c).normalized()
        v=round(t*PETAL_ROWS)*PETAL_COLS+round((u+1)*.5*(PETAL_COLS-1))
        delta=shape.key_blocks[1].data[v].co-shape.key_blocks[0].data[v].co
        b.location=p+normal*(radius*.27)+delta*fc.evaluate(f)
        b.rotation_mode='QUATERNION'
        b.rotation_quaternion=normal.to_track_quat('Z','Y')
        b.scale=(radius*(1-.17*speed),radius*(1+.51*speed),radius*(1-.16*speed+.046*sin(f*.85+i)))
        key(b,f,'location','rotation_quaternion','scale')
