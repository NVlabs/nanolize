"""S-IC / S-II skirt, viewed from the aft bracket. Scene E.

One rigid assembly on the shared Ring.Datum. All section dimensions and
surface coordinates in metres in the rotating station frame. Front is +Z.
Only the rolled shoulder gets a polished finish. Its half-vector walks from
about 179 to 107 degrees around the real cut, no lighting/animation tricks.

The two cut stations, envelope and clearance come from the flight brief.
Interior manufacturing details below are reconstructions.
"""
import math
from math import tau, pi, sin, cos, atan2, radians
import random
import bpy
import base as b

SEED = 5061923
SECTORS, N_RIB = 16, b.STRINGERS
PITCH = tau/N_RIB
CHASE_Z, CHASE_H, CHASE_R = 45.07, 4.74, 4.79   # shared.saturn
# Shallow folded cover keeps even its keeper above r4.70 on the stationary
# engine axis through f62, including the keyed pre-clearance tilt.
LID_SCALE=.56
FACE_R=CHASE_R+.047-.0985*LID_SCALE
CHASE_A = tuple(a+.11 for a in b.MOTOR_A)
N_TURN = 12*N_RIB                         # 1152, 27 mm pitch, .018 mm sagitta
N_WEB = 8*N_RIB
R_OUT = min(5.03498, b.SKIN_R+.002)     # 20 μm margin for world transforms
R, RI, RO = b.LINER_R, b.HOOP_IN, b.HOOP_OUT
Z0, Z1, ZM = b.CUT, b.SEAM, b.RING_MID
ZHALF = b.HOOP_H/2
LOW, HIGH = b.HOOP_Z[0]+b.HOOP_H, b.HOOP_Z[-1]
BAYS = tuple((a+b.HOOP_H,c) for a,c in zip(b.HOOP_Z,b.HOOP_Z[1:]))
# These positions are tied to actual items, not to screen space.
BURNT = (5, 7, 11)
HALO_W = (.235, .37, .314, .28)
SHINED = (5, 25, 31, 32, 36, 44, 48, 51, 58, 63, 64, 80)
DULL = (10, 17)
PATCHES = ((47, 43.52, .38), (65, 44.88, .58))
STREAKS = ((31, 46.47, .37), (52, 43.9, .46), (62, 44.93, .51))
SMEARS = ((6, 43.77), (8, 44.91), (11, 46.38))
RUBS = (102, 123, 164, 176, 187, 230, 249)
SATIN = (57, 117, 139, 181, 237)
TURN_CHANGE = (3, 6, 8, 12)
N_SPLICES = 24
LAP_SHIFT = (3,-3,6,-5,3,-4)
RIM_JOINTS = tuple(i*pi/2+PITCH*LAP_SHIFT[-1] for i in range(4))
ATTACH_R = (RO+.009+R_OUT-.007)/2
BORE_D = .012
LINER_ROWS = 48
LID_LENGTHS = (.236,.177)
LID_Z = (43.424,46.924)
CHASE_LAPS = (43.91,45.24)
LAP_PINS = ((-.062,-.034),(.062,-.034),(-.062,.039),(.062,.039))
CLEAT_POSITIONS = ((1,1),(2,1),(3,-1),(4,-1))
BOND_STEPS = 32


def polar(r,a,z):
    return (r*cos(a),r*sin(a),z)


class Surface:
    """Principled metal or thermal coating. Coordinates follow the part."""
    def __init__(self,name,rgb,metal,rough):
        m=self.mat=bpy.data.materials.new('RING_'+name)
        m.diffuse_color=(*rgb,1.)
        m.metallic=metal
        m.roughness=rough
        m.use_nodes=True
        self.t=m.node_tree
        self.bs=self.t.nodes.get('Principled BSDF')
        self.bs.location=(990,200)
        self.t.nodes.get('Material Output').location=(1350,200)
        self.connect((*rgb,1),self.bs.inputs['Base Color'])
        self.connect(metal,self.bs.inputs['Metallic'])
        self.connect(rough,self.bs.inputs['Roughness'])
        self.rgb=rgb
        self.rows={}
        self.local=self.node('TexCoord',-7).outputs['Object']

    def node(self,kind,x=-2,label=''):
        n=self.t.nodes.new('ShaderNode'+kind)
        n.location=(460+205*x,450-self.rows.get(x,0))
        self.rows[x]=self.rows.get(x,0)+(480 if kind=='TexNoise' else 230)
        if label:n.label=label
        return n

    def connect(self,value,socket):
        if hasattr(value,'is_output'):
            self.t.links.new(value,socket)
        else: socket.default_value=value

    def op(self,mode,*args,x=-2):
        n=self.node('Math',x)
        n.operation=mode
        for sock,v in zip(n.inputs,args):self.connect(v,sock)
        return n.outputs[0]

    def vec(self,mode,a,other=None,x=-5):
        n=self.node('VectorMath',x)
        n.operation=mode
        self.connect(a,n.inputs[0])
        if other is not None:
            self.connect(other,n.inputs['Scale'] if mode=='SCALE' else n.inputs[1])
        return n.outputs[1 if mode in ('LENGTH','DOT_PRODUCT') else 0]

    def noise(self,xyz,freq,detail,rough=.54,x=-4,label=''):
        n=self.node('TexNoise',x,label)
        for k,v in (('Vector',xyz),('Scale',freq),('Detail',detail),('Roughness',rough)):
            self.connect(v,n.inputs[k])
        return n.outputs['Fac']

    def scale(self,v,gain,bias,x=-2):
        return self.op('MULTIPLY_ADD',v,gain,bias,x=x)

    def attr(self,name,x=-3):
        n=self.node('Attribute',x)
        n.attribute_name='RING_'+name
        return n.outputs['Fac']

    def finish(self,weight,rough,h=None,microns=0,base=None):
        rgb=self.rgb if base is None else base
        self.connect(self.vec('SCALE',rgb,weight,x=0),self.bs.inputs['Base Color'])
        self.connect(rough,self.bs.inputs['Roughness'])
        if h is not None and microns:
            n=self.node('Bump',0,'Surface tooth')
            self.connect(h,n.inputs['Height'])
            self.connect(microns*1.e-6,n.inputs['Distance'])
            self.connect(.32,n.inputs['Strength'])
            self.connect(n.outputs['Normal'],self.bs.inputs['Normal'])
        return self.mat


def alloy(label,rgb,metal,rough,*,stretch=(1,1,1),wear=.28,depth=30):
    """Etch and local handling at cm scale over millimetre tooth."""
    s=Surface(label,rgb,metal,rough)
    n=s.noise(s.local,5.6,3,x=-5,label='Clouds of oxide')
    g=s.noise(s.vec('MULTIPLY',s.local,stretch,x=-6),240,1.6,
              x=-5,label='Draw grain')
    lot=s.node('ObjectInfo',-5).outputs['Random']
    v=s.op('MULTIPLY_ADD',n,.69,s.scale(g,.31,0,x=-4),x=-3)
    w=s.op('MULTIPLY_ADD',v,wear*1.85,s.scale(lot,wear*.54,1-wear*1.195,x=-3),x=-2)
    return s.finish(w,s.scale(v,.36,rough-.18,x=-1),g,depth)


def pressed_cover():
    """Shallow draw in the cable cover, burnished at the turned edges.
    Each cover has its own draw lines. The material origin is at the
    centre of the extrusion. The drawing direction is local Z.
    """
    s=Surface('Cable cover',(.43,.405,.352),.76,.343)
    lot=s.node('ObjectInfo',-10).outputs['Random']
    uv=s.vec('ADD',s.local,s.vec('SCALE',(2.2,.87,4.2),lot,x=-9),x=-8)
    grain=s.noise(s.vec('MULTIPLY',uv,(1.,1.,.052),x=-7),325.,2.,
                  x=-6,label='Die lines')
    wash=s.noise(uv,9.,3.6,x=-6,label='Etch')
    cross=s.node('SeparateXYZ',-8)
    s.connect(s.local,cross.inputs[0])
    y=s.op('ABSOLUTE',cross.outputs[1],x=-7)
    d=s.op('ABSOLUTE',s.op('SUBTRACT',y,.044,x=-6),x=-5)
    edge=s.op('MAXIMUM',0.,s.scale(d,-161.,1.,x=-4),x=-3)
    polished=s.op('MULTIPLY',s.scale(wash,1.16,.28,x=-4),edge,x=-2)
    etch=s.op('MULTIPLY_ADD',wash,.82,s.scale(grain,.68,.25,x=-4),x=-3)
    weight=s.op('MULTIPLY_ADD',polished,.41,etch,x=-1)
    rough=s.op('MULTIPLY_ADD',polished,-.091,s.scale(etch,.196,.162,x=-2),x=-1)
    return s.finish(weight,rough,grain,62.)


def pressing(crown):
    """Drawn grain on individual hat sections, conversion film rubbed
    through along the arrises. The shafts are linked meshes. Offset the
    surface origin per extrusion so stock marks don't march across them.
    """
    s=(Surface('Pressing | crown',(.374,.352,.273),.68,.445) if crown else
       Surface('Pressing | back',(.176,.138,.106),.30,.674))
    lot=s.node('ObjectInfo',-11).outputs['Random']
    xyz=s.vec('ADD',s.local,s.vec('SCALE',(7.,11.,1.5),lot,x=-10),x=-9)
    grain=s.noise(s.vec('MULTIPLY',xyz,(1.,1.,.065),x=-8),159.,2.1,
                  x=-7,label='Draw lines')
    heat=s.noise(s.vec('MULTIPLY',xyz,(1.,1.,.225),x=-8),11.,3.4,
                 x=-7,label='Oxide blooms')
    abrasion=s.noise(xyz,4.4,3.5,x=-7,label='Scuffed flat')
    edge=s.attr('bent',x=-7)
    scratch=s.op('MULTIPLY_ADD',grain,.77,s.scale(abrasion,1.,-.91,x=-6),x=-5)
    wear=s.op('MULTIPLY',edge,s.op('MAXIMUM',.0,s.scale(scratch,4.2,.31,x=-4),x=-3),x=-2)
    wear=s.op('MINIMUM',1.,wear,x=-1)
    mix=s.op('MULTIPLY_ADD',heat,1.85,s.scale(lot,1.04,-.394,x=-5),x=-4)
    oxide=s.op('MAXIMUM',.35,mix,x=-3)
    value=s.op('MULTIPLY_ADD',wear,1.09 if crown else 1.45,oxide,x=-2)
    fall=s.scale(heat,-.24,.60 if crown else .81,x=-4)
    rough=s.op('MULTIPLY_ADD',wear,-.129,fall,x=-2)
    # Loss of the conversion layer along the formed corners also
    # exposes the more reflective metal on the shoulders.
    burnish=s.op('MULTIPLY_ADD',wear,.34 if crown else .26,.73,x=0)
    s.connect(s.op('MINIMUM',burnish,.94,x=1),s.bs.inputs['Metallic'])
    # A few pressings retain more of the silvery aluminium. Let the
    # broad variation survive tangential motion through the exposure.
    worn=s.op('MAXIMUM',.0,s.scale(lot,4.9,-3.96,x=-4),x=-3)
    muted=s.op('MAXIMUM',.0,s.scale(lot,-4.78,.89,x=-4),x=-3)
    value=s.op('MULTIPLY',value,s.op('MULTIPLY_ADD',worn,.65,s.scale(muted,-.47,1.,x=-3),x=-2),x=-1)
    return s.finish(value,rough,grain,114.)


def hoop_protection(edge=False):
    """Charred insulation on the ledge. Compressed, harder material at
    its lip. The four regions facing the outboard engines have more
    exposure. Keep the annular variation coherent across all six hoops.
    """
    if edge:
        s=Surface('Folded edging | oxidised',(.224,.209,.175),.52,.533)
    else:
        s=Surface('Hoop insulation',(.068,.045,.029),.036,.812)
    s.connect(.265 if edge else .19,s.bs.inputs['Specular IOR Level'])
    field=s.node('SeparateXYZ',-9)
    s.connect(s.local,field.inputs[0])
    # sin(2*azimuth)^2 at the hoop radius, 1 opposite a J-2.
    xy=s.op('MULTIPLY',field.outputs[0],field.outputs[1],x=-8)
    angle=s.op('MULTIPLY',xy,xy,x=-7)
    engine=s.scale(angle,4./RI**4,0.,x=-6)
    patch=s.noise(s.vec('MULTIPLY',s.local,(1.,1.,.35),x=-7),1.63,
                  4.1,x=-6,label='Insulation loss')
    grain=s.noise(s.local,63.,3.1,x=-5,label='Surface erosion')
    lot=s.node('ObjectInfo',-6).outputs['Random']
    temp=s.op('MULTIPLY_ADD',engine,-.61,s.scale(lot,.54,1.01,x=-5),x=-4)
    val=s.op('MULTIPLY_ADD',patch,2.36,s.scale(grain,.88,-.60,x=-4),x=-3)
    val=s.op('MAXIMUM',val,.24,x=-2)
    weight=s.op('MULTIPLY',temp,val,x=-1)
    rough=s.scale(val,-.09,.755 if edge else .91,x=-1)
    if edge:
        # Burnished returns at the stepped laps. At the narrow bend and
        # directly over a joint, the oxide gives way to rolled aluminium.
        mask=s.attr('abraded',x=-5)
        edge_wear=s.op('MULTIPLY',mask,s.scale(grain,1.06,.61,x=-3),x=-2)
        open_metal=s.op('MAXIMUM',0.,s.scale(patch,5.4,-2.82,x=-4),x=-3)
        weight=s.op('MULTIPLY_ADD',edge_wear,1.58,weight,x=0)
        weight=s.op('MULTIPLY_ADD',open_metal,.69,weight,x=0)
        rough=s.op('MULTIPLY_ADD',edge_wear,-.162,rough,x=0)
    return s.finish(weight,rough,grain,100. if edge else 420.)


def apply_tool_masks(g):
    """Broad angular wear fields on the real cut. No overlay geometry.
    Apply only to the forward joint. The finish node trees feather the
    edges with fine grain in the object frame. All dimensions metric.
    """
    import numpy as np
    x,y,_=np.asarray(g.v).T
    a=np.arctan2(y,x)%tau
    r=np.hypot(x,y)
    def arc(degree):
        return ((a-radians(degree)+pi)%tau-pi)*4.916
    # Rubbed during mating, with the wipe spanning 2-4 cm across the lip.
    rub=np.zeros_like(r)
    for degree,rr,w,h,slope in zip(RUBS,
            (4.9,4.938,4.913,4.884,4.921,4.891,4.933),
            (.118,.076,.118,.099,.082,.147,.103),
            (.026,.023,.023,.019,.022,.021,.022),
            (-2.5,1.3,-.7,1.68,1.55,-1.79,-.5)):
        d=arc(degree)+(r-rr)*slope
        rub+=np.maximum(0,1-(d/w)**2-((r-rr)/h)**2)
    # Localised changes of passivation from finishing the two lands.
    satin=np.zeros_like(r)
    for deg,dist,rad,w in zip(SATIN,(.35,.41,.56,.48,.295),
                               (4.964,4.87,4.995,4.922,4.902),(.10,.09,.12,.154,.135)):
        dx=arc(deg)+.7*(r-rad)
        satin+=np.exp(-((dx/dist)**4+((r-rad)/w)**4))
    # Reverse finishing passes leave four subtle changes of tool direction.
    lay=np.zeros_like(r)
    for s,turn in zip(TURN_CHANGE,(.026,-.032,.021,-.018)):
        d=arc((s+.42)*360/SECTORS)
        lay+=turn*np.exp(-(d/.656)**6)
    # Shadow marks left under the compressed seating rings, with a
    # different depth of fretting from one socket to the next.
    d=ATTACH_R*(a%PITCH-.5*PITCH)
    i=(np.floor(a/PITCH).astype(int))%N_RIB
    seat=np.hypot(d,r-ATTACH_R)
    rng=np.random.default_rng(SEED+17)
    ramp=rng.uniform(.12,.89,N_RIB)
    wear=ramp[i]*np.maximum(0.,1.-((seat-.024)/.013)**2)
    wear+=.54*np.maximum(0.,1.-abs(r-4.865)/.008)
    # Broken crescents at the first point of contact, ending at the
    # edge of the compressed land, varied around each nut's seat.
    az=np.arctan2(d,r-ATTACH_R)
    high=np.cos(az-rng.uniform(-pi,pi,N_RIB)[i])
    high=np.maximum(0.,high)*np.maximum(0.,1.-((seat-.027)/.005)**2)
    high*=rng.uniform(.14,1.,N_RIB)[i]
    # Fretting on the mating faces of the joint. Only the outer margin
    # of the roll still holds the residue.
    residue=np.zeros_like(r)
    for degrees,span in ((34,.24),(95,.34),(112,.14),(131,.27),(145,.12),
                         (190,.20),(216,.14),(223,.33),(242,.40),(286,.28)):
        d=arc(degrees)+.84*(r-4.945)
        residue+=np.exp(-(d/span)**4)
    residue*=np.clip((abs(r-4.916)-.017)*36,0.,1.)
    # Etch from chemical milling is mottled across one or two panel
    # widths. Keep the colour and the reflection of adjacent lands related.
    mill=rng.uniform(-.47,.49,SECTORS)
    angle=a*SECTORS/tau
    sector=np.floor(angle).astype(int)%SECTORS
    blend=np.clip((angle%1-.04)*10.,0.,1.)
    lot=mill[sector]*blend+mill[(sector-1)%SECTORS]*(1.-blend)
    for key,v in (('rub',rub),('satin',satin),('lay',lay),('fret',wear),
                  ('bedding',high),('mill',lot),('residue',residue)):
        g.attr[key]=v.astype('f')


def machining(s):
    # Rotate the short strokes in each sector with the true radial tangent.
    radial=s.vec('MULTIPLY',s.local,(1.,1.,0.),x=-9)
    world=s.node('VectorTransform',-8,'Radial tangent')
    world.vector_type='VECTOR'
    world.convert_from='OBJECT'; world.convert_to='WORLD'
    s.connect(radial,world.inputs[0])
    s.connect(world.outputs[0],s.bs.inputs['Tangent'])
    lay=s.attr('lay',x=-8)
    s.connect(lay,s.bs.inputs['Anisotropic Rotation'])
    # Spread the reflection slightly across the tool marks. Use XY as the
    # two long dimensions, third noise axis swept by the radius in metres.
    r=s.vec('LENGTH',radial,x=-8)
    depth=s.op('SUBTRACT',r,4.9,x=-7)
    z=s.vec('SCALE',(0,0,1),s.scale(depth,55.,.1,x=-6),x=-5)
    uvw=s.vec('ADD',radial,z,x=-4)
    tooth=s.noise(uvw,8.,2.,x=-3,label='Turned grain')
    return tooth,r


def scored(s):
    """Use only the measured scratch field, not the colour of the sample.
    Both parts lie in the joint plane. The same handling scores cross the
    rolled edge and flat seat. The map travels with the real metal."""
    if not b.AFT:return .0
    import os,assets
    path=os.path.join(assets.ROOT,'pbr/acg_metal007/rough.jpg')
    im=bpy.data.images.load(path,check_existing=True)
    im.name='RING_Fitting scratches'
    im.colorspace_settings.name='Non-Color'
    if not im.packed_file:im.pack()
    tex=s.node('TexImage',-8,'Fitting scratches')
    tex.image=im
    s.connect(s.vec('SCALE',s.local,.683,x=-9),tex.inputs[0])
    remap=s.node('MapRange',-7,'Hairlines')
    s.connect(tex.outputs[0],remap.inputs[0])
    s.connect(.129,remap.inputs[1]);s.connect(.375,remap.inputs[2])
    return remap.outputs[0]


def radial_strip(s,r,center,width):
    d=s.op('ABSOLUTE',s.op('SUBTRACT',r,center,x=-7),x=-6)
    return s.op('MAXIMUM',.0,s.scale(d,-1./width,1.,x=-5),x=-4)


def rolling_lip():
    """Satin conversion film. Exposed paths are cooler where rubbed thin.
    A continuous gold solar glint results from the metal BRDF and normals.
    """
    s=Surface('Rolled lip | conversion coat',(.362,.205,.093),.966,.108)
    g,r=machining(s)
    scratches=scored(s)
    lot=s.attr('mill',x=-5)
    # On the outside turn the coating is a little thinner. Evaluate it in
    # millimetres across the existing roll, never by time or camera view.
    fade=s.node('MapRange',-6,'Tool runout')
    fade.interpolation_type='SMOOTHSTEP'
    s.connect(r,fade.inputs[0])
    s.connect(4.925,fade.inputs[1]);s.connect(4.941,fade.inputs[2])
    outer=fade.outputs[0]
    # Across the outer turn the last pass follows the circumference,
    # spreading the solar reflection along the arc. The bearing itself
    # is satin and never sees this polish.
    ang=s.bs.inputs['Anisotropic Rotation']
    s.connect(s.op('MULTIPLY_ADD',outer,.25,ang.links[0].from_socket,x=-3),ang)
    s.connect(s.scale(outer,.088,.615,x=-4),s.bs.inputs['Anisotropic'])
    rub=s.attr('rub',x=-5)
    satin=s.attr('satin',x=-5)
    etch=s.noise(s.local,85.,3.,x=-4,label='Hand rub')
    polish=s.op('MULTIPLY',rub,
                s.op('MAXIMUM',s.scale(etch,3.18,-1.12,x=-4),.04,x=-3),x=-2)
    # Alclad showing through the conversion coat. Lighter at the two
    # margins where the tool runs off the rounded face.
    distance=s.op('ABSOLUTE',s.op('SUBTRACT',r,4.916,x=-7),x=-6)
    land=s.node('MapRange',-5,'Exposed margin')
    land.interpolation_type='SMOOTHSTEP'
    s.connect(s.op('MULTIPLY_ADD',g,.0027,distance,x=-6),land.inputs[0])
    s.connect(.019,land.inputs[1]);s.connect(.035,land.inputs[2])
    bare=land.outputs[0]
    film=s.vec('ADD',s.rgb,s.vec('SCALE',(.29,.094,.009),outer,x=-2),x=-1)
    base=s.vec('ADD',film,s.vec('SCALE',(.155,.222,.249),polish,x=-1),x=0)
    base=s.vec('ADD',base,s.vec('SCALE',(.08,.12,.16),bare,x=-1),x=1)
    haze=s.noise(s.local,3.2,4,x=-4,label='Satin wash')
    oxide=s.op('MULTIPLY_ADD',haze,1.03,s.scale(satin,-.223,.103,x=-3),x=-2)
    mask=s.op('MULTIPLY_ADD',g,.76,oxide,x=-1)
    mask=s.op('MULTIPLY',mask,s.scale(lot,.455,1.,x=-3),x=0)
    # Witness of two concentric tool passes and their narrow runout.
    stop=radial_strip(s,r,4.927,.00265)
    edge=radial_strip(s,r,4.889,.0049)
    cut=s.op('MULTIPLY_ADD',scratches,.205,s.scale(stop,.47,.0,x=-3),x=-2)
    mask=s.op('MAXIMUM',.15,s.op('SUBTRACT',mask,cut,x=0),x=1)
    mask=s.op('MULTIPLY_ADD',edge,.29,mask,x=1)
    r1=s.op('MULTIPLY_ADD',haze,.062,s.scale(g,.052,.026,x=-2),x=-1)
    rough=s.op('MULTIPLY_ADD',polish,.084,s.op('MULTIPLY_ADD',satin,.012,r1,x=0),x=1)
    rough=s.op('MULTIPLY_ADD',cut,.226,rough,x=0)
    tail=s.op('MULTIPLY_ADD',outer,-.014,rough,x=1)
    finish=s.op('MULTIPLY_ADD',bare,.035,tail,x=1)
    # The gasket peels away from the shoulder unevenly, leaving a few
    # short, dull runs under the outer roll. The crown stays bare.
    remnant=s.op('MULTIPLY',s.attr('residue',x=-5),s.scale(etch,1.93,.095,x=-4),x=-2)
    mask=s.op('MULTIPLY',mask,s.scale(remnant,-.51,1.,x=-1),x=1)
    finish=s.op('MULTIPLY_ADD',remnant,.185,finish,x=1)
    # A faint tool ripple keeps the solar track coherent while lending
    # individual grains different angles to the incoming sunlight.
    relief=s.op('MULTIPLY_ADD',etch,.32,s.op('MULTIPLY_ADD',scratches,.56,g,x=-1),x=0)
    return s.finish(mask,finish,relief,23.,base=base)


def shear_finish():
    s=Surface('Bearing | Alclad',(.105,.101,.094),.735,.59)
    s.connect(.21,s.bs.inputs['Anisotropic'])
    tooth,r=machining(s)
    scratches=scored(s)
    satin=s.attr('satin',x=-4)
    sweep=s.noise(s.local,7.8,4.1,x=-5,label='Conversion wash')
    stain=s.noise(s.local,33.,3.,x=-4,label='Shadows under seal')
    etch=s.op('MULTIPLY_ADD',sweep,.59,s.scale(stain,.41,0,x=-4),x=-3)
    factor=s.op('MULTIPLY_ADD',etch,.98,s.scale(tooth,.87,.015,x=-3),x=-2)
    w=s.op('MULTIPLY_ADD',satin,.261,factor,x=-1)
    lot=s.attr('mill',x=-3)
    w=s.op('MULTIPLY',w,s.scale(lot,.86,.945,x=-2),x=-1)
    rr=s.op('MULTIPLY_ADD',etch,-.36,s.scale(tooth,.225,.688,x=-3),x=-2)
    rough=s.op('MULTIPLY_ADD',satin,-.095,rr,x=-1)
    rough=s.op('MULTIPLY_ADD',lot,-.109,rough,x=0)
    fret=s.op('MULTIPLY',s.attr('fret',x=-3),s.scale(stain,1.27,.315,x=-3),x=-2)
    w=s.op('MULTIPLY',w,s.scale(fret,-.75,1.,x=-1),x=0)
    rough=s.op('MULTIPLY_ADD',fret,.245,rough,x=0)
    high=s.op('MULTIPLY',s.attr('bedding',x=-3),s.scale(stain,1.34,.30,x=-3),x=-2)
    w=s.op('MULTIPLY_ADD',high,.94,w,x=1)
    rough=s.op('MULTIPLY_ADD',high,-.275,rough,x=1)
    # Dark squeezed bead beside the inboard land, knife bright where
    # the contact band has actually flattened it.
    groove=radial_strip(s,r,4.844,.006)
    worn=radial_strip(s,r,4.850,.0031)
    w=s.op('MULTIPLY_ADD',groove,-.39,w,x=1)
    w=s.op('MULTIPLY_ADD',worn,.44,w,x=1)
    w=s.op('MAXIMUM',.098,s.op('MULTIPLY_ADD',scratches,.193,w,x=0),x=1)
    rough=s.op('MULTIPLY_ADD',scratches,-.084,rough,x=1)
    dirt=s.op('MULTIPLY',s.attr('residue',x=-4),s.scale(stain,.84,.516,x=-3),x=-2)
    w=s.op('MULTIPLY',w,s.scale(dirt,-.592,1.,x=0),x=1)
    rough=s.op('MULTIPLY_ADD',dirt,.15,rough,x=1)
    relief=s.op('MULTIPLY_ADD',scratches,-.66,tooth,x=0)
    return s.finish(w,rough,relief,99.)


def work_marks(P):
    """The separate assembly wipe is a packed CC0 mask.
    Keep the narrow specular track free of the wipe.
    """
    import os, assets
    file=assets.info('acg_surfaceimperfections003')['files']['opacity']
    path=os.path.join(assets.ROOT,file)
    im=bpy.data.images.load(path,check_existing=False)
    im.name='RING_Assembly wipe'
    im.colorspace_settings.name='Non-Color'
    im.pack()
    for key,metres,amount,darken in (('seat',.64,.081,.213),
                                     ('chase',.76,.164,.305),
                                     ('crown',1.48,.152,.355),
                                     ('channel',1.36,.147,.32)):
        # Coordinates are in metres on each repeated body, with an offset
        # from its object seed. Box projection, no stretched side faces.
        tree=P[key].node_tree
        bs=tree.nodes.get('Principled BSDF')
        def node(kind,x,y):
            n=tree.nodes.new('ShaderNode'+kind)
            n.location=x,y
            return n
        co=node('TexCoord',-1150,-1340)
        rnd=node('ObjectInfo',-1150,-1680)
        shift=node('VectorMath',-950,-1600)
        shift.operation='SCALE'; shift.inputs[0].default_value=(5.9,8.1,2.36)
        tree.links.new(rnd.outputs['Random'],shift.inputs['Scale'])
        scale=node('VectorMath',-950,-1340)
        scale.operation='SCALE';scale.inputs['Scale'].default_value=1./metres
        tree.links.new(co.outputs['Object'],scale.inputs[0])
        add=node('VectorMath',-730,-1340);add.operation='ADD'
        tree.links.new(scale.outputs[0],add.inputs[0])
        tree.links.new(shift.outputs[0],add.inputs[1])
        tex=node('TexImage',-530,-1340)
        tex.image=im;tex.projection='BOX';tex.projection_blend=.12
        tree.links.new(add.outputs[0],tex.inputs[0])
        wipe=node('MapRange',-195,-1340)
        tree.links.new(tex.outputs[0],wipe.inputs[0])
        wipe.inputs[1].default_value=.03
        wipe.inputs[2].default_value=.38
        wipe.clamp=True
        for sock in ('Base Color','Roughness'):
            inp=bs.inputs[sock]
            prev=inp.links[0].from_socket
            if sock=='Base Color':
                var=node('Math',25,-1300)
                var.operation='MULTIPLY_ADD'
                tree.links.new(wipe.outputs[0],var.inputs[0])
                var.inputs[1].default_value=-darken;var.inputs[2].default_value=1.07
                out=node('VectorMath',245,-1300);out.operation='SCALE'
                tree.links.new(var.outputs[0],out.inputs['Scale'])
                tree.links.new(prev,out.inputs[0])
            else:
                out=node('Math',245,-1550)
                out.operation='MULTIPLY_ADD'
                tree.links.new(wipe.outputs[0],out.inputs[0])
                out.inputs[1].default_value=amount
                tree.links.new(prev,out.inputs[2])
            tree.links.new(out.outputs[0],inp)


def finishes():
    return dict(
        shield=foil_material(),
        hem=alloy('Folded foil',(.776,.734,.578),.45,.372,wear=.72,depth=340),
        stitch=alloy('Sealed border',(.253,.182,.113),.39,.52,wear=.73,depth=336),
        fracture=alloy('Fractured web',(.238,.214,.169),.78,.425,wear=.62,depth=198),
        passive=alloy('Joint conversion film',(.185,.147,.101),.795,.568,wear=.57,depth=50),
        tin=alloy('Tinned aluminium',(.667,.622,.494),.425,.398,wear=.58,depth=43),
        braid=alloy('Glass braided sheath',(.69,.542,.308),.138,.643,wear=.5,depth=324),
        sleeve=alloy('Elastomer sheath',(.043,.035,.026),.09,.58,depth=125),
        lip=rolling_lip(),
        seat=shear_finish(),
        chamfer=alloy('Cut chamfers',(.262,.203,.137),.86,.435,depth=15),
        gasket=alloy('Graphite seal',(.029,.022,.017),.14,.77,depth=95),
        channel=alloy('Heat washed hoops',(.356,.332,.288),.78,.431,stretch=(1,1,3)),
        barrier=hoop_protection(),
        fold=hoop_protection(edge=True),
        return_=alloy('Folded web',(.162,.137,.118),.62,.548),
        toe=alloy('Cold drawn edge',(.31,.282,.245),.78,.46,stretch=(1,1,4)),
        rib=pressing(False),
        crown=pressing(True),
        liner=thermal_coating(),
        bond=alloy('Sealant bead',(.317,.182,.071),.24,.55,depth=131),
        patch=overbond(),
        cover=alloy('Stamped lids',(.445,.409,.341),.82,.325,stretch=(1,1,.2),wear=.41),
        bond_metal=alloy('Tinned bond',(.53,.477,.397),.81,.32,wear=.36),
        washer=alloy('Black oxide washer',(.087,.073,.065),.77,.58,depth=12),
        pin=alloy('Cadmium plate',(.122,.117,.101),.78,.58,wear=.73,depth=27),
        bright=alloy('Rubbed heads',(.359,.285,.163),.84,.343,wear=.47,depth=17),
        splice=alloy('Lap straps',(.282,.265,.239),.73,.41),
        splice_dull=alloy('Passivated straps',(.193,.179,.138),.54,.575),
        shoe=alloy('Chromated saddle',(.33,.287,.224),.68,.415,depth=18),
        chase=pressed_cover(),
        edge=alloy('Tumbled edges',(.654,.613,.53),.88,.334,stretch=(1,1,.2),depth=16),
    )


class Part:
    """One mesh with hard folds between smooth surface runs."""
    def __init__(self,palette):
        self.P=palette
        self.v=[]; self.f=[]; self.slots={}; self.mi=[]; self.sm=[]; self.hard=set()
        self.attr={}

    def face(self,row,mat,smooth=False):
        self.f.append(row)
        self.mi.append(self.slots.setdefault(mat,len(self.slots)))
        self.sm.append(smooth)

    def crease(self,i,j):
        self.hard.add((min(i,j),max(i,j)))

    def lathe(self,section,n=N_WEB,*,soft=(),closed=True):
        # CCW section viewed with r right, z up. Each row names the
        # surface from here to the next point. 'soft' joins adjacent slopes.
        off=len(self.v)
        cs=[(cos(i*tau/n),sin(i*tau/n)) for i in range(n)]
        for r,z,*_ in section:
            self.v.extend((r*c,r*s,z) for c,s in cs)
        for i,(r,z,*key) in enumerate(section):
            p=off+i*n; q=off+(i+1)%len(section)*n
            for j in range(n):
                k=(j+1)%n
                if key and key[0] and (closed or i!=len(section)-1):
                    self.face((p+j,p+k,q+k,q+j),key[0],True)
                if i not in soft:self.crease(p+j,p+k)
        return off

    def mesh(self,name):
        m=bpy.data.meshes.new('RING_'+name)
        m.from_pydata(self.v,[],self.f)
        for k in self.slots:m.materials.append(self.P[k])
        m.polygons.foreach_set('material_index',self.mi)
        m.polygons.foreach_set('use_smooth',self.sm)
        if self.hard:
            m.edges.foreach_set('use_edge_sharp',[e.key in self.hard for e in m.edges])
        for name,arr in self.attr.items():
            attr=m.attributes.new('RING_'+name,'FLOAT','POINT')
            attr.data.foreach_set('value',arr)
        m.update()
        return m


def bolt_on(name,data,angle=0,loc=(0,0,0)):
    ob=bpy.data.objects.new('RING_'+name,data)
    b.collection('RING').objects.link(ob)
    ob.parent=b.anchor('Ring')
    ob.location=loc
    ob.rotation_euler[2]=angle
    return ob


def replace(obj,data):
    old=obj.data
    obj.data=data
    if not old.users:bpy.data.meshes.remove(old)


def forward_return(ob,P):
    # Original first contact station and shallow shoulder of base.LIP_PROFILE.
    prof=[(r,Z1-d) for r,d in b.LIP_PROFILE]
    # Ease ~0.2 mm off the outer end of the roll. Keep the run-out near
    # ten degrees over the last 19 mm. The cut and the flat stay fixed.
    for i,depth in ((3,.00990),(4,.00842),(5,.00646)):
        prof[i]=(prof[i][0],Z1-depth)
    keys=['return_','return_','chamfer']+['lip']*6+['gasket','chamfer']
    section=[(*p,key) for p,key in zip(prof,keys)]
    section.extend([
        (*prof[11],'seat'),
        (4.871,Z1,'chamfer'),(4.869,Z1-.0016,'gasket'),
        (4.864,Z1-.0016,'seat'),(4.863,Z1,'seat'),
        (*prof[12],'chamfer'),(*prof[13],'channel'),
        (RI,Z1-.013,'return_'),(RI+.002,Z1-.018,'return_'),
        (RI+.002,Z1-.066,'channel'),(RI,Z1-.07,'channel'),
        (RI,Z1-.079,'toe')])
    g=Part(P)
    g.lathe(section,N_TURN,soft=(4,5,6,7,8))
    # Cut a narrow reveal in the *inner land* directly over each lap. The
    # outer shoulder remains continuous, as do its vertex normals. Draw two
    # adjacent meridians in to a 4 mm mouth, relieving the centre just 1.5 mm.
    # The inner bearing gasket is also relieved at the panel splits.
    # Do not re-space vertices on the polished part of the turn.
    for theta in RIM_JOINTS+tuple(k*tau/SECTORS for k in range(SECTORS)):
        j=round(N_TURN*theta/tau)
        for i,(r,z,_) in enumerate(section):
            if i<10 or i>17:continue
            for side in (-1,1):
                if i==15:
                    slot=g.slots.setdefault('washer',len(g.slots))
                    g.mi[i*N_TURN+(j+min(0,side))%N_TURN]=slot
                ix=i*N_TURN+(j+side)%N_TURN
                g.v[ix]=polar(r,theta+side*.00265/r,z)
            if 11<=i<=16:
                ix=i*N_TURN+j%N_TURN
                g.v[ix]=polar(r,theta,z-(.00055 if i==11 else .0015))
    apply_tool_masks(g)
    replace(ob,g.mesh('Rolled section | forward'))


def aft_return(ob,P):
    g=Part(P)
    g.lathe([(RI,Z0+.006,'chamfer'), (RI+.006,Z0,'seat'),
             (RO-.009,Z0,'chamfer'),(RO,Z0+.006,'return_'),
             (RO,LOW,'barrier'),(RI+.038,LOW,'fold'),
             (RI+.013,LOW-.003,'fold'),(RI+.005,LOW-.004,'toe'),
             (RI+.001,LOW-.008,'channel'),(RI,LOW-.012,'channel'),
             (RI,LOW-.022,'return_'),(RI+.003,LOW-.025,'return_'),
             (RI+.003,Z0+.019,'channel'),(RI,Z0+.016,'channel')],
             N_TURN,soft=(7,8,9))
    replace(ob,g.mesh('Rolled section | aft'))


def recesses(g,inside,outside,z,up):
    """Through the land between two circular rails, cut a true counterbore
    on each longeron centre line. All coordinates in the bearing's mesh.
    up is +1 forward, -1 aft. Last ring closes on the recessed socket floor.
    """
    each=N_TURN//N_RIB
    n=2*(each+2)
    def winding(row):
        return row if up>0 else tuple(reversed(row))
    def ring(k):return k%N_TURN
    def rim(rail,i):return rail+ring(i)
    def mid(i):return middle[ring(i)//each]
    middle=[]
    for k in range(N_RIB):
        midpt=polar(ATTACH_R,k*PITCH,z)
        middle.append(len(g.v));g.v.append(midpt)
    for k in range(N_RIB):
        a=(k+.5)*PITCH
        s=k*each
        t=s+each
        # Unrolled border, CCW from inboard, left of the hole.
        border=[rim(inside,s),mid(s)]
        border.extend(rim(outside,j) for j in range(s,t+1))
        border.append(mid(t))
        border.extend(rim(inside,j) for j in range(t,s,-1))
        assert len(border)==n
        # Map to a round edge. Small quads at the sides of the bore, larger
        # on the flat extension. No fans in the visible area.
        for r,d,m in ((.0314,0,'seat'),(.0285,0,'seat'),(.027,.00013,'seat'),
                      (.0255,0,'seat'),(.0238,.00023,'seat'),
                      (.0218,.002,'chamfer'),
                      (.0218,BORE_D,'gasket')):
            ids=[]
            for j in range(n):
                v=(j-1)*tau/n-pi/2
                ids.append(len(g.v))
                g.v.append(polar(ATTACH_R+r*cos(v),a+r*sin(v)/ATTACH_R,z-up*d))
            for j in range(n):
                l=(j+1)%n
                g.face(winding((border[j],border[l],ids[l],ids[j])),m)
            border=ids
        g.face(winding(border),'gasket')


def pin(P,r=.0177,rise=.009,polished=False,sub=12,name='Shear stud'):
    # Captive flanged head, rolled rim and dark hex socket. Built in +Z,
    # local mounting face z=0. Smaller version for brackets and cover shoes.
    g=Part(P)
    k='bright' if polished else 'pin'
    f='chamfer' if polished else 'washer'
    profile=[(1.06,-.07,'washer'),(1.06,.24,f),(.97,.32,f),(.84,.32,k),
             (.84,.81,k),(.79,.94,k),(.72,1.,k),(.42,1.,f)]
    if sub==24:
        # A narrow rolled edge and wider keyway on the captive studs.
        # Leave dark iron beneath the cadmium at the bottom of the socket.
        profile=[(1.06,-.09,'washer'),(1.06,.27,f),(.96,.355,'washer'),(.84,.355,k),
                 (.84,.85,k),(.795,.944,'edge'),(.752,1.,k),(.532,1.,f)]
    g.lathe([(r*u,rise*v,m) for u,v,m in profile],sub,soft=(4,5,6),closed=False)
    g.face(tuple(reversed(range(sub))),'washer')
    start=len(g.v)-sub
    keyway=.472 if sub==24 else .36
    for rr,h,m in ((keyway,.84,f),(keyway,.24,'gasket')):
        offset=len(g.v)
        for j in range(6):g.v.append(polar(rr*r,j*tau/6,rise*h))
        for j in range(6):
            a=(j+1)%6
            run=tuple(start+q%sub for q in range(sub*j//6,sub*(j+1)//6+1))
            g.face((*run,offset+a,offset+j),m)
        start=offset;sub=6
    g.face(tuple(range(start,start+6)),'gasket')
    return g.mesh(name+(' | rubbed' if polished else ''))


def end_attachments(P):
    rng=random.Random(SEED+1)
    heads=[pin(P,polished=brite,sub=24) for brite in (False,True)]
    size_rng=random.Random(SEED+64)
    for sign,datum,tag in [(1,Z1-.021,'F'),(-1,Z0+.008,'A')]:
        z=datum-sign*(BORE_D+.001)
        for i in range(N_RIB):
            a=(i+.5)*PITCH
            bright=(sign==1 and i in SHINED)
            o=bolt_on('Retainer '+tag+'%02d'%i,heads[bright],
                      rng.random()*tau,polar(ATTACH_R,a,z))
            f=size_rng.uniform(.927,1.068)
            o.scale=(f,f,size_rng.uniform(.90,1.164))
            if sign<0:o.rotation_euler.x=pi


def bearing(ob,P,forward):
    # The outer bearing is behind the shoulder, into the bottom of a step.
    datum=Z1-.021 if forward else Z0+.008
    step=-1 if forward else 1
    profile=[(RO-.001,.011,'return_'),(RO+.001,.005,'gasket'),
             (RO+.006,.005,'seat'),(RO+.009,.001,None),
             (R_OUT-.007,.001,'chamfer'),(R_OUT-.004,.004,'channel'),
             (R_OUT,.004,'return_'),(R_OUT,.066,'return_'),
             (R_OUT-.007,.070,'return_'),(RO-.001,.070,'return_')]
    rows=[(r,datum+step*z,k) for r,z,k in profile]
    if forward:
        rows=[(*rows[i][:2],rows[i-1][2]) for i in reversed(range(len(rows)))]
    g=Part(P)
    g.lathe(rows,N_TURN)
    inner,outer=(6,5) if forward else (3,4)
    recesses(g,inner*N_TURN,outer*N_TURN,datum+step*.001,-step)
    if forward:apply_tool_masks(g)
    replace(ob,g.mesh('Shear seat | '+('forward' if forward else 'aft')))


def channel(ob,P,z,idx):
    # A return-flange C profile with an inset web and dark toe reveal.
    g=Part(P)
    profile=[(RI,.004,'channel'),(RI+.004,0,'return_'),
             (RO,0,'return_'),(RO,b.HOOP_H,'barrier'),
             (RI+.031,b.HOOP_H,'fold'),(RI+.022,b.HOOP_H-.0016,'gasket'),
             (RI+.018,b.HOOP_H-.0016,'fold'),
             (RI+.015,b.HOOP_H,'fold'),(RI+.004,b.HOOP_H,'fold'),
             (RI,b.HOOP_H-.004,'channel'),(RI,b.HOOP_H-.014,'toe'),
             (RI+.003,b.HOOP_H-.017,'return_'),
             (RI+.027,b.HOOP_H-.017,'return_'),(RI+.032,b.HOOP_H-.022,'return_'),
             (RI+.032,.023,'return_'),(RI+.027,.018,'return_'),
             (RI+.002,.018,'channel'),(RI,.016,'channel')]
    g.lathe([(r,z+d,k) for r,d,k in profile],soft=(8,9,13,14))
    import numpy as np
    x,y,h=np.asarray(g.v).T
    a=np.arctan2(y,x)
    # Four joints at each channel, centred over the corresponding plates.
    u=(a-PITCH*LAP_SHIFT[idx])/(.5*pi)
    quadrant=np.rint(u).astype(int)%4
    off=RI*(u-np.rint(u))*(.5*pi)
    widths=np.random.default_rng(SEED+idx).uniform(.122,.235,4)
    rub=np.exp(-(off/widths[quadrant])**4)
    g.attr['abraded']=rub.astype('f')
    replace(ob,g.mesh('Flanged hoop %d'%idx))


def channels(factory,P):
    rows=sorted((min(v.co.z for v in o.data.vertices),o) for o in factory if o.name.startswith('RING_Channel'))
    assert len(rows)==8
    for z,o in rows:
        if o.get('forward_return'):forward_return(o,P)
        elif abs(z-Z0)<.0001:aft_return(o,P)
        elif any(abs(z-h)<.0001 for h in b.HOOP_Z[1:-1]):
            channel(o,P,z,min(range(6),key=lambda i:abs(z-b.HOOP_Z[i])))
        else:bearing(o,P,z>ZM)


def thermal_coating():
    s=Surface('Bonded phenolic | hot face',(.175,.131,.096),.11,.60)
    s.connect(1.415,s.bs.inputs['IOR'])
    col=s.noise(s.vec('MULTIPLY',s.local,(4.2,4.2,.8),x=-6),2.26,4.3,
                rough=.6,x=-5,label='Thermal wash, axial')
    grit=s.noise(s.local,145.,2.1,x=-5,label='Bond')
    temp=s.attr('heat',x=-4)
    soot=s.scale(temp,-1.23,1.39,x=-3)
    density=s.op('MULTIPLY_ADD',col,1.55,s.scale(grit,.39,.045,x=-4),x=-3)
    w=s.op('MULTIPLY',soot,density,x=-2)
    # Resin between the ribs still reflects the water at grazing angles,
    # but the most ablated regions have a fine matt, porous surface.
    rough=s.op('MULTIPLY_ADD',temp,.315,s.scale(col,.35,.24,x=-2),x=-1)
    tooth=s.noise(s.local,18.6,4.2,x=-3,label='Impression of backing')
    lifted=s.op('MULTIPLY_ADD',tooth,.92,s.scale(grit,.08,0,x=-2),x=-1)
    tint=s.node('Attribute',-3)
    tint.attribute_name='RING_panel'
    # Unevenly eroded binder. Pale strands are most visible on the
    # margins of a hot streak, where they have just become exposed.
    transition=s.op('ABSOLUTE',s.scale(temp,1.,-.456,x=-4),x=-3)
    band=s.op('MAXIMUM',0.,s.scale(transition,-3.28,1.,x=-2),x=-1)
    worn=s.op('MULTIPLY_ADD',col,7.2,s.scale(tooth,1.59,-4.64,x=-2),x=-1)
    worn=s.op('MULTIPLY',band,s.op('MAXIMUM',0.,worn,x=0),x=1)
    base=s.vec('ADD',tint.outputs['Color'],
               s.vec('SCALE',(.23,.158,.081),worn,x=-1),x=0)
    rough=s.op('MULTIPLY_ADD',worn,.119,rough,x=0)
    return s.finish(w,rough,lifted,2700.,base=base)


def liner(ob,P):
    """Sector heating, darker at the aft edge. The four buried chases have
    unequal tanned margins. A few hot streaks sit between the longerons.
    """
    import numpy as np
    n=N_WEB
    rows=LINER_ROWS
    g=Part(P)
    zs=np.linspace(HIGH+.012,LOW-.012,rows+1)
    profile=[(R,z,'liner') for z in zs]
    profile.extend([(R+.007,zs[-1],'gasket'),(R+.007,zs[0],'gasket')])
    g.lathe(profile,n,soft=range(1,rows))
    a=np.arange(n)*tau/n
    u=a*SECTORS/tau
    section=np.floor(u).astype(int)%SECTORS
    margin=(u%1)-.5
    h=(zs[:,None]-Z0)/b.RING_H
    dist=lambda a0: R*((a-a0+pi)%tau-pi)
    run=np.random.default_rng(SEED).uniform(-.085,.105,SECTORS)
    heat=.13+.18*(1-h)+run[section]+.26*np.exp(-7*h)
    heat+=.43*np.isin(section,BURNT)*np.maximum(1.-(2*margin)**6,0.)
    for t,width,peak in zip(CHASE_A,HALO_W,(.35,.52,.59,.4)):
        heat+=peak*np.exp(-(dist(t)/(width*(1.48-h*.51)))**2)
    for key,z,width in STREAKS:
        # Irregular plume-side pointing. Streaks sit inside a single bay.
        dy=zs[:,None]-z
        heat+=.54*np.exp(-((dist(key*PITCH)-.021*dy)/.061)**2-(dy/width)**2)
    # Aft-running stains, in the lee of individual ribs. Thin oxide is
    # slightly darker either side of each contact with a folded foot.
    rng=np.random.default_rng(SEED+418)
    for j in (8,12,13,23,26,29,33,35,39,43,45,49,53,54,56,60,61,66,68,69):
        bay=rng.integers(1,4)
        z=BAYS[bay][1]-rng.uniform(.03,.33)
        length=rng.uniform(.28,.63)
        d=dist(PITCH*(j+rng.choice([.22,.8])))
        v=(z-zs[:,None])/length
        heat+=rng.uniform(.31,.69)*np.exp(-((d+.035*v)/.045)**2-((v-.37)/.47)**4)
    heat+=.124*np.exp(-(((a/PITCH%1)-.5)/.169)**2)
    # Local puckering of bonded sheet. Ends and contact lands stay seated.
    dr=np.zeros_like(heat)
    for idx,(k,cell) in enumerate(((1,44),(1,50),(1,64),(2,32),(3,28),
               (2,60),(3,61),(3,66),(3,67),(2,83))):
        z0,z1=BAYS[k]
        z=rng.uniform(z0+.33,z1-.33)
        v=(zs[:,None]-z)
        d=dist(PITCH*cell)
        window=np.maximum(0.,1.-(d/.118)**4)*np.maximum(0.,1.-(v/.322)**4)
        dr+=window*rng.uniform(.004,.011)*np.exp(-((d+.22*v)/.058)**2)
    for j in np.flatnonzero(dr):
        i=j%n
        g.v[j]=polar(R-dr.flat[j],a[i],zs[j//n])
    g.attr['heat']=np.pad(np.clip(heat,0.,1.),((0,2),(0,0)),mode='edge').flatten().astype('f')
    mesh=g.mesh('Liner | backed thermal panels')
    # Lay-up by panel, with seams hidden by the flanges and longerons.
    # Assign on faces to avoid bleeding across a joint. Six zinc-primed
    # replacement sheets, in two lots, sit among the brown phenolic.
    lots=rng.uniform(.78,1.22,(len(BAYS),N_RIB,1))*rng.uniform(.92,1.08,(len(BAYS),N_RIB,3))
    palette=np.asarray((.175,.131,.096))*lots
    for i,(k,cell) in enumerate(((1,48),(1,57),(3,64),(1,67),(2,30),(3,35))):
        palette[k,cell]=(.298,.269,.142) if i%3 else (.345,.324,.287)
    bays=np.searchsorted(np.array(b.HOOP_Z[1:-1])+ZHALF,.5*(zs[:-1]+zs[1:]))
    cells=(np.floor((a+.5*tau/n)/PITCH+.5).astype(int))%N_RIB
    tint=np.ones((len(g.f),4),dtype='f')
    tint[:rows*n,:3]=palette[bays[:,None],cells[None,:]].reshape(-1,3)
    mesh.attributes.new('RING_panel','FLOAT_COLOR','FACE').data.foreach_set('color',tint.ravel())
    replace(ob,mesh)


def extrusion(g,profile,zlo,zhi,cap,*,soft=(),rad=0.,angle=0.):
    # Small rolled extrusions running down the axis of the vehicle.
    # Positive section area in local xy, rows (radial,tangential,finish).
    n=len(profile)
    off=len(g.v)
    c=cos(angle);s=sin(angle)
    for z in (zlo,zhi):
        for x,y,m in profile:
            x+=rad
            g.v.append((x*c-y*s,x*s+y*c,z))
    for j,(_,_,m) in enumerate(profile):
        p=off+j; q=off+(j+1)%n
        g.face((p,q,q+n,p+n),m,True)
        if j not in soft:g.crease(p,p+n)
        g.crease(p,q);g.crease(p+n,q+n)
    g.face(tuple(range(off+n-1,off-1,-1)),cap)
    g.face(tuple(range(off+n,off+2*n)),cap)


def swage(g,prof,zlo,zhi):
    """Roll the inboard edge out into the foot on top of each hoop. The
    buried end follows the section of the hoop, like a pressed flared end.
    """
    start=len(g.v)
    n=len(prof)
    # z from the top of the flange / fraction of full die travel.
    levels=((-.002,1.),(.012,.985),(.049,.56),(.084,.13),(.111,0.),(zhi-zlo+.002,0.))
    rounded=(0,1,2,4,5,10,11,13,14,15)
    for row,(h,k) in enumerate(levels):
        for i,(x,y,m) in enumerate(prof):
            front=(.049-x)/.0965
            g.v.append((b.STRINGER_R+x-.0212*k*front,
                        y*(1+.33*k*front),zlo+h))
            if not row:continue
            p=start+(row-1)*n+i
            q=start+(row-1)*n+(i+1)%n
            g.face((p,q,q+n,p+n),m,True)
            if i not in rounded:g.crease(p,p+n)
            if row==1:g.crease(p,q)
            if row==len(levels)-1:g.crease(p+n,q+n)
    stop=start+n*(len(levels)-1)
    g.face(tuple(range(start+n-1,start-1,-1)),'rib')
    g.face(tuple(range(stop,stop+n)),'rib')


def longerons(ob,P):
    # Pressed section with bent feet, two webs and a rolled crown.
    # Keep the root almost flush. The deeper shadow is under the two toes.
    g=Part(P)
    prof=[(-.0475,-.014,'crown'),(-.0467,-.018,'toe'),
          (-.043,-.021,'rib'),(.039,-.028,'rib'),(.041,-.031,'rib'),
          (.041,-.043,'channel'),(.043,-.046,'return_'),(.049,-.046,'gasket'),
          (.049,.046,'return_'),(.043,.046,'channel'),(.041,.043,'rib'),
          (.041,.031,'rib'),(.039,.028,'rib'),(-.043,.021,'toe'),
          (-.0467,.018,'crown'),(-.0475,.014,'crown'),
          (-.0475,.0032,'rib'),(-.0464,.0018,'rib'),
          (-.0464,-.00165,'crown'),(-.0475,-.003,'crown')]
    plain=Part(P)
    for zlo,zhi in BAYS:
        extrusion(plain,prof,zlo-.002,zhi+.002,'rib',rad=b.STRINGER_R,
                  soft=(0,1,2,4,5,10,11,13,14,15))
        swage(g,prof,zlo,zhi)
    # The dies scrape the crown at the bend. Data is in cross-section
    # order for each successive ring, including the swaged portions.
    import numpy as np
    bend=(.76,1.,.73,0.,0.,.44,.59,0.,0.,.53,.44,0.,0.,.79,1.,.71,.06,0.,0.,.06)
    for part in (g,plain):
        part.attr['bent']=np.resize(np.asarray(bend,dtype='f'),len(part.v))
    bent=g.mesh('Longerons | rolled foot')
    fixed=plain.mesh('Longerons | bracketed')
    replace(ob,fixed)
    ob.rotation_euler[2]=PITCH*.5
    rng=random.Random(SEED+385)
    for j in range(N_RIB):
        # The two sides of a panel join are locked with a gusset in place
        # of the stamped flare. Leave the bearing under each gusset flat.
        offset=j%(N_RIB//SECTORS)
        data=fixed if offset in (0,N_RIB//SECTORS-1) else bent
        # Wider stock under the panel clamps, with a tighter pitch beside
        # the reinforced members. Only free pressings can shift sideways.
        yaw=rng.uniform(-.002,.002)
        if j in (3,15,25,32,39,49,56,61,68,86):
            yaw+=rng.choice((-1,1))*rng.uniform(.019,.028)
        if data==fixed:yaw=0.
        item=bolt_on('Longerons.%03d'%j,data,(j+.5)*PITCH+yaw/R) if j else ob
        item.scale.y=(1.61 if offset==0 else 1.)*rng.uniform(.91,1.095)


def panel_seams(P):
    # The mating line of two insulation sectors, under a thin folded strap.
    g=Part(P)
    section=[(-.004,-.016,'return_'),(-.001,-.022,'gasket'),
             (.002,-.022,'gasket'),(.002,.022,'gasket'),
             (-.001,.022,'return_'),(-.004,.017,'bond'),
             (-.004,.002,'gasket'),(-.0025,.001,'gasket'),
             (-.0025,-.001,'gasket'),(-.004,-.002,'bond')]
    for low,high in BAYS:
        extrusion(g,section,low-.001,high+.001,'bond',rad=R)
    strip=g.mesh('Backing strap | seam')
    for i in range(SECTORS):
        bolt_on('Sealed sector join %02d'%i,strip,i*tau/SECTORS)


def applied_strip(P,a,z,length,w,key,tag,rng,*,depth=.004,steps=45,smear=False):
    # Hand trimmed heat barrier. Wavy edges squeezed to thin returns with a
    # slightly raised middle, so even edge-on it catches light and casts.
    g=Part(P)
    n=13
    welt=[]
    lean=rng.uniform(-.041,.041)
    for j in range(steps+1):
        t=j/steps
        envelope=math.sqrt(max(0.,1.-(2*t-1)**2)) if smear else 1-.16*abs(2*t-1)**24
        left=(.5+rng.uniform(-.08,.12) if smear else .5+rng.uniform(-.016,.016))*envelope
        right=(.5+rng.uniform(-.09,.07) if smear else .5+rng.uniform(-.024,.02))*envelope
        wob=rng.uniform(-.00055,.00055)
        for k in range(n):
            u=k/(n-1)
            taper=min(1.,j,steps-j,k,n-k-1)
            s=(u*(left+right)-left)*w+(t-.5)*length*lean
            dz=(t-.5)*length+.006*(u-.5)+.002*rng.random()
            bump=depth*(.87+.27*envelope)+wob+rng.uniform(-.00028,.00026)
            welt.append(1. if k in (0,1,n-2,n-1) or j<=1 or steps-j<=1 else .0)
            if smear:bump+=.0042
            else:
                # The adhesive has set on a slight diagonal wrinkle in
                # the reinforcing tape. The selvage is rolled inboard.
                bump+=.002*math.exp(-((u-.81)/.12)**2)
                bump+=.0047*math.exp(-((t-.56+.19*u)/.076)**2)
                bump+=.0014*math.exp(-((t-.22-.08*u)/.041)**2)
            r=R-bump*taper+.0014*(1.-taper)
            g.v.append(polar(r,a+s/R,z+dz))
            if k and j:
                v=len(g.v)-1
                g.face((v-n-1,v-1,v,v-n),key,True)
    # Close the squeezed edges just inside the lining.
    border=list(range(n-1,-1,-1))
    border.extend(j*n for j in range(1,steps+1))
    border.extend(steps*n+k for k in range(1,n))
    border.extend(j*n+n-1 for j in range(steps-1,0,-1))
    mid=len(g.v)
    g.v.append(polar(R+.004,a,z))
    g.attr['welt']=welt+[.0]
    for k,p in enumerate(border):
        q=border[(k+1)%len(border)]
        g.face((q,p,mid),key)
        g.crease(p,q)
    return bolt_on(tag,g.mesh(tag))


def repairs(P):
    rng=random.Random(SEED+11)
    for i,(cell,z,length) in enumerate(PATCHES):
        applied_strip(P,cell*PITCH,z,length,(.119,.125)[i],'patch','Overbond %d'%i,rng)
    for i,(seam,z) in enumerate(SMEARS):
        applied_strip(P,seam*tau/SECTORS+.016/R,z,.173+.043*i,.022,'bond',
                      'Squeeze out %d'%i,rng,depth=.0011,steps=26,smear=True)


def radial_head(tag,data,r,a,z,rng):
    """Socket faces into the opening, with its land just under the lip."""
    from mathutils import Euler, Matrix
    ob=bolt_on(tag,data,a,polar(r,a,z))
    ob.rotation_euler=(Euler((0.,-pi*.5,a)).to_matrix() @
                       Matrix.Rotation(rng.uniform(0.,tau),3,'Z')).to_euler()
    return ob


def rounded_plate(g,r0,r1,w,h,corner,bevel,key,*,y=0,z=0,curved=False,edge='channel'):
    """Round corners and rolled leading arris, optional cylindrical seat.
    r0 faces into the engine bay. y is measured round the circumference.
    A curved seat is split in two halves to hold the centre at the
    mounting radius even on the long plates.
    """
    outline=[]
    for i,(uc,vc) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for j in range(4):
            t=pi/2*(i+j/3)
            outline.append((uc*(w*.5-corner),vc*(h*.5-corner),cos(t),sin(t)))
        if i in (0,2):
            outline.append((0,vc*(h*.5-corner),0,vc))
    n=len(outline)
    start=len(g.v)
    layers=((r0,bevel),(r0+bevel*.29,bevel*.29),(r0+bevel,0),(r1,0))
    for i,(r,off) in enumerate(layers):
        for u,v,c,s in outline:
            a=y+u+c*(corner-off); b0=z+v+s*(corner-off)
            g.v.append(polar(r,a/r0,b0) if curved else (r,a,b0))
        if not i:continue
        base=start+(i-1)*n
        for j in range(n):
            p=base+j; q=base+(j+1)%n
            g.face((p,q,q+n,p+n),edge if i<3 else key,True)
    for i in (0,3):
        base=start+i*n
        halves=((4,5,6,7,8,9,10,11,12,13),(13,14,15,16,17,0,1,2,3,4))
        for inds in halves:
            row=tuple(base+j for j in inds)
            g.face(row if i else tuple(reversed(row)),key)
            for p,q in zip(row,row[1:]):g.crease(p,q)


def splices(P):
    """Four short fishplates let into each annular web, between webs of the
    pressings. Stagger the lap at each station. Two pairs of socket heads.
    """
    rng=random.Random(SEED+7)
    screw=pin(P,.0073,.0045,sub=12,name='Fishplate socket')
    plates={}
    assert N_SPLICES==4*len(b.HOOP_Z)
    for idx in range(N_SPLICES):
        j,quadrant=divmod(idx,4)
        end=j in (0,len(b.HOOP_Z)-1)
        r=RI+(.002 if end else .032)-.0047
        z=b.HOOP_Z[j]+ZHALF
        a=quadrant*pi/2+PITCH*LAP_SHIFT[j]
        k='splice_dull' if idx in DULL else 'splice'
        if (r,k) not in plates:
            g=Part(P)
            rounded_plate(g,r,r+.006,.208,.038,.007,.0012,k,curved=True,edge='toe')
            plates[r,k]=g.mesh('Recessed lap | '+k)
        bolt_on('Fishplate %02d'%idx,plates[r,k],a,(0,0,z))
        for s in (-1,1):
            for y in (.044,.083):
                radial_head('Splice socket',screw,r,a+s*y/r,z,rng)


def stiffener_shoes(P):
    """End fittings at panel boundaries. The outside foot straddles the
    crown. Paired studs clamp the curved foot of the fitting to the sheet.
    """
    rng=random.Random(SEED+13)
    head=pin(P,.010,.006,sub=12,name='Shoe stud')
    g=Part(P)
    rounded_plate(g,RI+.008,RI+.031,.081,.121,.014,.003,'shoe',z=.058,edge='crown')
    rounded_plate(g,RI+.004,RI+.12,.13,.036,.008,.002,'return_',z=.015)
    # Two tapered side gussets. Positive y/z contours extruded along x
    # would describe a prism. Here the long taper follows the axial load.
    for sign in (-1,1):
        j0=len(g.v)
        for y in (sign*.032-.0035,sign*.032+.0035):
            for x,z in ((.022,.027),(.094,.027),(.093,.038),(.03,.107),(.022,.107)):
                g.v.append((RI+x,y,z))
        for i in range(5):
            p=j0+i;q=j0+(i+1)%5
            g.face((p,p+5,q+5,q),'return_')
        g.face(tuple(j0+j for j in range(5)),'shoe')
        g.face(tuple(j0+9-j for j in range(5)),'shoe')
    piece=g.mesh('Gusseted heel')
    for sector in range(SECTORS):
        a=(sector*N_RIB/SECTORS+.5)*PITCH
        for j,(z,sign) in enumerate(((LOW,1),(HIGH,-1))):
            shoe=bolt_on('Crown shoe.%02d.%d'%(sector,j),piece,a,(0,0,z))
            if sign<0:shoe.rotation_euler.x=pi
            for dz in (.056,.095):
                radial_head('Heel stud',head,RI+.008,a,z+sign*dz,rng)


def conduit(P):
    # Small radii on the folded edges. Two stopped grooves at the centre of
    # the lid. A separate dark rubber seating seam runs along the side.
    g=Part(P)
    prof=[(-.047,-.076,'toe'),(-.045,-.081,'chase'),(-.036,-.087,'chase'),
          (.016,-.094,'chase'),(.02,-.094,'gasket'),(.02,-.09,'gasket'),
          (.025,-.09,'return_'),(.025,-.095,'return_'),(.047,-.095,'gasket'),
          (.047,.095,'return_'),(.025,.095,'return_'),(.025,.09,'gasket'),
          (.02,.09,'gasket'),(.02,.094,'chase'),(.016,.094,'chase'),
          (-.036,.087,'chase'),(-.045,.081,'toe'),(-.047,.076,'toe'),
          (-.047,.071,'rib'),(-.043,.066,'rib'),(-.043,.054,'chase'),
          (-.049,.048,'edge'),(-.0515,.043,'chase'),(-.0515,-.043,'edge'),
          (-.049,-.048,'chase'),(-.043,-.054,'rib'),(-.043,-.066,'rib'),
          (-.047,-.071,'toe')]
    prof=[(.047+(x-.047)*LID_SCALE,y,mat) for x,y,mat in prof]
    extrusion(g,prof,-CHASE_H/2,CHASE_H/2,'washer',
              soft=(0,1,2,3,14,15,16,17,20,21,22,23,24,25))
    return g.mesh('Formed conduit')


def cover_laps(P,head):
    """Two transverse lap joints along the sheet covering each raceway.
    Thin sheet follows the raised centre of the pressing. Domed pins sit
    in the two low flats either side of it. Keep both folds below the
    keeper's height. Section is across the cover looking down the Z axis.
    """
    rng=random.Random(SEED+45)
    g=Part(P)
    # Offset from FACE_R to each point on the two pressed wings.
    path=[(.041,0.),(.044,.0005),(.049,.0022),(.054,.00475),
          (.069,.00475),(.074,.0025),(.08,.0031),(.084,.0061),
          (.087,.010),(.088,.019)]
    path=[(-y,x) for y,x in reversed(path)]+path
    # Closed cross section of the overlap including the seating rubber,
    # turned arris at the front and shallow reinforcing crease.
    fold=[(-.058,.0007,'washer'),(-.058,-.0012,'gasket'),
          (-.054,-.0012,'cover'),(-.054,-.003,'edge'),
          (-.052,-.0045,'cover'),(-.009,-.0045,'edge'),
          (-.006,-.006,'cover'),(-.003,-.0063,'cover'),
          (.004,-.0063,'edge'),(.008,-.0045,'cover'),
          (.056,-.0045,'edge'),(.058,-.003,'washer'),
          (.058,.0007,'gasket')]
    n=len(path)
    for i,(z,offset,key) in enumerate(fold):
        for y,x in path:
            g.v.append((FACE_R+x+offset,y,z))
    for i,(z,offset,key) in enumerate(fold):
        for j in range(n-1):
            a=i*n+j; c=((i+1)%len(fold))*n+j
            g.face((a,c,c+1,a+1),key,True)
            if i not in (4,6,7,8,10):g.crease(a,a+1)
    g.face(tuple(i*n for i in reversed(range(len(fold)))),'washer')
    g.face(tuple(i*n+n-1 for i in range(len(fold))),'washer')
    data=g.mesh('Raceway lap')
    for a in CHASE_A:
        for z in CHASE_LAPS:
            h=z+rng.uniform(-.009,.009)
            bolt_on('Lapped cover',data,a,(0.,0.,h))
            for y,dz in LAP_PINS:
                p=polar(FACE_R+.00025,a,h+dz)
                ob=bolt_on('Lap pin',head,a,(p[0]-y*sin(a),p[1]+y*cos(a),p[2]))
                ob.rotation_euler.y=-pi/2


def cleat_section(P,end):
    g=Part(P)
    # In section the presswork wraps the entire lip of the cable cover,
    # returns to the hoop on both sides and leaves the fasteners clear.
    half=.034 if end else .016
    face=FACE_R
    low=face-(.011 if end else .006)
    prof=[(low,-.074,'toe'),(low+.002,-.081,'crown'),(low+.014,-.093,'channel'),
          (RI-.019,-.105,'channel'),(RI-.013,-.111,'channel'),
          (RI-.013,-.14,'toe'),(RI-.01,-.143,'channel'),(RI+.008,-.143,'shoe'),
          (RI+.008,-.096,'return_'),(RI-.014,-.096,'return_'),
          (face+.01,-.083,'channel'),(face+.002,-.072,'washer'),
          (face+.002,.072,'channel'),(face+.01,.083,'return_'),
          (RI-.014,.096,'return_'),(RI+.008,.096,'shoe'),
          (RI+.008,.143,'channel'),(RI-.01,.143,'toe'),(RI-.013,.14,'channel'),
          (RI-.013,.111,'channel'),(RI-.019,.105,'channel'),
          (low+.014,.093,'crown'),(low+.002,.081,'toe'),(low,.074,'shoe' if end else 'channel')]
    extrusion(g,prof,-half,half,'channel',soft=(0,1,2,3,4,19,20,21,22,23))
    if end:
        rounded_plate(g,low-.004,low+.001,.089,.039,.009,.002,'crown',edge='shoe')
    return g.mesh('End keeper' if end else 'Web clip')


def chases(factory,P):
    rng=random.Random(SEED+5)
    body=conduit(P)
    rail=[cleat_section(P,i) for i in (False,True)]
    head=pin(P,.0086,.0057,name='Clamp rivnut')
    cap=pin(P,.012,.006,name='Conduit end screw')
    g=Part(P)
    # A turned-down folded plate guards the terminal, with a shallow
    # inset face and a seal between the two clamping lugs.
    rounded_plate(g,FACE_R-.002,RI+.011,.186,.032,.007,.002,
                  'shoe',edge='toe')
    rounded_plate(g,FACE_R-.003,FACE_R-.001,.153,.016,.003,.0009,
                  'return_',edge='channel')
    endplate=g.mesh('Termination')
    p=Part(P)
    for sign in (-1,1):
        rounded_plate(p,RI+.006,RI+.034,.055,.04,.004,.0015,
                      'return_',y=sign*.119,curved=True)
    spacer=p.mesh('Web cleat spacer')
    r=Part(P)
    z_top=CHASE_Z+CHASE_H/2-.049
    rounded_plate(r,RI-.009,RI+.009,.287,HIGH-z_top+.045,.009,
                  .002,'return_',z=(z_top+HIGH)/2-.009,curved=True)
    bridge=r.mesh('Cleat backing')
    for ob in (o for o in factory if o.name.startswith('RING_Raceway')):
        a=atan2(ob.location.y,ob.location.x)%tau
        assert min(abs(a-q) for q in CHASE_A)<.0001
        ob.rotation_euler[2]=a
        ob.modifiers.clear()
        replace(ob,body)
        for idx,z0 in enumerate(b.HOOP_Z):
            end=idx in (0,5)
            z=z0+ZHALF
            if end:
                z=(CHASE_Z-CHASE_H/2+.049 if idx==0 else CHASE_Z+CHASE_H/2-.049)
                # Stepped aluminium bracket across to the nearest hoop.
                if idx:
                    bolt_on('Top saddle',bridge,a)
            if not end:
                # Spacer fills the recessed face of this C section under
                # the clip ears. Seat just into the web, clear of the toes.
                bolt_on('Clip seat',spacer,a,(0,0,z))
            bolt_on(('Keeper' if end else 'Clip')+'.%d'%idx,rail[end],a,(0.,0.,z))
            for s in (-1,1):
                radial_head('Anchor',head,RI-.012,a+s*.125/RI,z,rng)
            if end:
                sign=-1 if not idx else 1
                base_z=CHASE_Z+sign*CHASE_H/2
                bolt_on('Cable closeout',endplate,a,(0,0,base_z+sign*.005))
                for s in (-1,1):
                    pt=polar(FACE_R+.0153,a,base_z+sign*.021)
                    o=bolt_on('Closure socket',cap,rng.uniform(0,tau),
                              (pt[0]-s*.057*sin(a),pt[1]+s*.057*cos(a),pt[2]))
                    if sign<0:o.rotation_euler.x=pi


def solid_head(P):
    # Shallow driven pan heads in the straps. Origin at the seating face.
    g=Part(P)
    g.lathe([(.009,-.001,'washer'),(.009,.001,'washer'),(.007,.001,'pin'),
             (.0063,.0028,'bright'),(.004,.0041,'bright')],12,soft=(2,3),closed=False)
    g.face(tuple(reversed(range(12))),'washer')
    g.face(tuple(range(48,60)),'pin')
    return g.mesh('Pressed head')


def sector_clips(P,button):
    """Gusset straps are turned over where the end of each panel meets
    a channel flange. Keep them to the sector joins and centre hoops.
    """
    rng=random.Random(SEED+19)
    g=Part(P)
    # Bent 3 mm pressed strip seen in radial/axial section. The tab beds
    # onto the inner face of a longeron. Its foot hooks under the toe.
    fold=[(.024,.103,'gasket'),(.021,.106,'channel'),(.020,.103,'crown'),
          (.020,.018,'toe'),(.017,.012,'toe'),(.012,.007,'channel'),
          (-.001,.004,'channel'),(-.002,.002,'return_'),(-.002,-.0015,'gasket'),
          (.014,-.0015,'shoe'),(.021,.009,'shoe'),(.025,.017,'gasket'),
          (.025,.103,'channel')]
    # Rotate xy plane of extrusion onto xz.
    extrusion(g,fold,-.014,.014,'rib',rad=RI,soft=(1,2,3,4,5,9,10,11))
    g.v=[(x,-z,y) for x,y,z in g.v]
    data=g.mesh('Panel cleat')
    for j in range(SECTORS):
        for i,(index,side) in enumerate(CLEAT_POSITIONS):
            # Alternate the two boundary pressings at the middle flanges.
            a=tau*j/SECTORS+(.5 if i%2 else -.5)*PITCH
            z=b.HOOP_Z[index]+(b.HOOP_H if side>0 else 0)
            ob=bolt_on('Sector cleat',data,a,(0,0,z))
            if side<0:ob.rotation_euler.x=pi
            radial_head('Cleat pin',button,RI+.020,a,z+side*.048,rng)
            radial_head('Cleat pin',button,RI+.020,a,z+side*.085,rng)


def service_lids(P,head):
    """Pair of gasketed joint covers near each cable termination. Tucked
    inside the pressed edges, no layer protrudes past the end keeper.
    """
    rng=random.Random(SEED+23)
    # Local y transverse to the chase. Keep the cutouts and face on a
    # flat, close-fitting cover with a cold-rolled return.
    for idx,length in enumerate(LID_LENGTHS):
        g=Part(P)
        rounded_plate(g,FACE_R-.0023,FACE_R+.0006,.088,length+.009,.016,
                      .0013,'gasket',edge='washer')
        rounded_plate(g,FACE_R-.0055,FACE_R-.0018,.081,length,.015,
                      .002,'cover',edge='toe')
        rounded_plate(g,FACE_R-.0066,FACE_R-.005,.031,length-.067,.011,
                      .0008,'chase',edge='channel')
        lid=g.mesh('Inspection plate | %d'%idx)
        station=LID_Z[idx]
        for a in CHASE_A:
            z=station+rng.uniform(-.007,.007)
            bolt_on('Cable joint cover',lid,a,(0,0,z))
            for s in (-1,1):
                for side in (-1,1):
                    radial_head('Cover head',head,FACE_R-.0052,a+side*.026/FACE_R,
                                z+s*(length/2-.016),rng)


def bonding(P):
    """Short formed bonding strips from the chase to the second hoop.
    A pressed S bend rises over the edge of the clip. Both palms are fixed.
    """
    rng=random.Random(SEED+29)
    eye=pin(P,.0091,.0058,name='Bond eye')
    z0=b.HOOP_Z[1]+ZHALF
    n=BOND_STEPS
    foot=Part(P)
    rounded_plate(foot,RI-.004,RI+.033,.045,.038,.005,.002,
                  'cover',curved=True)
    landing=foot.mesh('Foot')
    for i,a in enumerate(CHASE_A):
        sign=1 if i%3 else -1
        run=.224+rng.uniform(-.011,.011)
        length=.136+rng.uniform(-.005,.005)
        g=Part(P)
        side_width=.020
        # Spline across the lap. End faces seat flush on the cover and
        # landing pad. The 2.4 mm strip is a fixed spring, not loose wire.
        def point(t,offset,thickness):
            u=min(1.,max(0.,(t-.13)/.74))
            blend=(3.-2.*u)*u*u
            rng_u=math.sqrt(length**2+run**2)
            y=t*run+offset*(length/rng_u)
            z=z0+(1-t)*length+offset*(run/rng_u)
            r=FACE_R+.0006+(RI-.004-FACE_R)*blend-.014*16*(u-u*u)**2-thickness
            return polar(r,a+sign*y/FACE_R,z)
        for j in range(n+1):
            t=-.065+1.13*j/n
            for dy,h in ((-1,0),(-1,.0024),(1,.0024),(1,0)):
                g.v.append(point(t,dy*.5*side_width,h))
            if j:
                v=len(g.v)-8
                for k in range(4):
                    p=v+k; q=v+(k+1)%4
                    row=(p,q,q+4,p+4)
                    g.face(row if sign>0 else tuple(reversed(row)),
                           'bond_metal' if k==1 else 'toe',True)
                    g.crease(p,p+4)
        first=tuple(range(4))
        last=tuple(range(4*n,4*n+4))
        g.face(tuple(reversed(first)) if sign>0 else first,'channel')
        g.face(last if sign>0 else tuple(reversed(last)),'channel')
        bolt_on('Jumper | %d'%i,g.mesh('Pressed jumper %d'%i))
        foot_angle=a+sign*run/FACE_R
        bolt_on('Jumper foot',landing,foot_angle,(0,0,z0))
        radial_head('Bond stud',eye,FACE_R-.0017,a,z0+length,rng)
        radial_head('Bond stud',eye,RI-.0058,foot_angle,z0,rng)


# The small components below are inboard of the webs, on the same datum.
# Rooms for the covers and clamps are set by the clearance to the engines
# during release. Maximum stand-off of any of these parts is 51 mm.
LEAD_R=RI-.026
LOOMS=((0,1,36.,2),(1,1,125.,2),(2,-1,160.,1),(3,-1,232.,3))


def sweep(g,path,width,finish,n=10):
    """Capped tube, with a transported section. Input is radius, angle,
    height. Constant radius, or one radius and finish per station for
    the shoulders and reliefs of a connector."""
    from mathutils import Vector
    pts=[Vector(polar(*xyz)) for xyz in path]
    stations=len(pts)
    off=len(g.v)
    prev=Vector((pts[0].x,pts[0].y,0.)).normalized()
    circle=[(cos(tau*j/n),sin(tau*j/n)) for j in range(n)]
    for i,pt in enumerate(pts):
        tangent=(pts[min(i+1,stations-1)]-pts[max(i-1,0)]).normalized()
        y=tangent.cross(prev).normalized()
        prev=y.cross(tangent)
        r=width[i] if isinstance(width,(list,tuple)) else width
        for u,v in circle:g.v.append(tuple(pt+r*(u*prev+v*y)))
        if not i:continue
        mat=finish[i-1] if isinstance(finish,(list,tuple)) else finish
        for j in range(n):
            p=off+(i-1)*n+j;q=off+(i-1)*n+(j+1)%n
            g.face((p,q,q+n,p+n),mat,True)
            if i==1 or isinstance(width,(list,tuple)):g.crease(p,q)
            if i==stations-1:g.crease(p+n,q+n)
    end=len(g.v)-n
    g.face(tuple(range(off+n-1,off-1,-1)),'washer')
    g.face(tuple(range(end,end+n)),'washer')


def loom_clip(P):
    """Insulated saddle over three bound wires with folded aluminium ears.
    Cross section in XZ. The end pads bury in the lips of the C channel.
    """
    g=Part(P)
    fold=[(-.031,-.041,'edge'),(-.015,-.046,'shoe'),(.011,-.046,'washer'),
          (.011,-.033,'gasket'),(-.017,-.033,'gasket'),(-.032,-.029,'gasket'),
          (-.035,-.010,'gasket'),(-.035,.021,'gasket'),(-.029,.029,'gasket'),
          (-.014,.031,'washer'),(.011,.031,'gasket'),(.011,.044,'toe'),
          (-.024,.044,'shoe'),(-.037,.034,'edge'),(-.041,.022,'tin'),
          (-.041,-.018,'edge'),(-.038,-.033,'cover')]
    extrusion(g,fold,-.015,.015,'tin',rad=RI,soft=(0,1,5,6,7,8,12,13,14,15,16))
    g.v=[(x,-z,y) for x,y,z in g.v]
    return g.mesh('Loom saddle')


def junction(P,small):
    g=Part(P)
    w,h=(.167,.194) if small else (.224,.265)
    rounded_plate(g,RI-.008,RI+.041,w+.038,h*.62,.018,.004,'return_',curved=True)
    rounded_plate(g,RI-.033,RI+.003,w,h,.019,.004,'shoe',edge='toe')
    rounded_plate(g,RI-.038,RI-.032,w+.002,h+.005,.016,.0015,'gasket',edge='washer')
    rounded_plate(g,RI-.043,RI-.037,w+.006,h+.004,.018,.0024,'tin',edge='edge')
    if not small:
        rounded_plate(g,RI-.0475,RI-.042,.067,.166,.012,.003,'splice',y=.013,z=.02,edge='edge')
        rounded_plate(g,RI-.049,RI-.047,.047,.067,.006,.0007,'washer',y=.013,z=.047,edge='toe')
    else:
        for side in (-1,1):
            rounded_plate(g,RI-.046,RI-.042,.013,.123,.006,.001,'toe',y=side*.024,edge='edge')
    return g.mesh('Instrument trunk | '+('tap' if small else 'termination')),w,h


def gland(g,a,z,sign,across=True,r=LEAD_R):
    # Packing, turned flange, two flats and a rubber boot.
    section=((-.007,.021,'washer'),(.004,.021,'edge'),(.006,.018,'shoe'),
             (.019,.018,'washer'),(.022,.016,'gasket'),(.029,.018,'edge'),
             (.036,.018,'tin'),(.043,.016,'washer'),(.051,.015,'gasket'),
             (.077,.013,'pin'),(.081,.012,'pin'))
    pts=[(r,a+sign*x/r,z) if across else (r,a,z+sign*x) for x,_,_ in section]
    sweep(g,pts,[v for _,v,_ in section],[m for _,_,m in section],12)


def flying_leads(P,button):
    """Reconstructed shielded trunks. Carry the short exposed sections
    along the channels, secured at intervals and with a little free length
    between clips. Each bundle ends inside a gasketed terminal cover.
    """
    rng=random.Random(SEED+212)
    clip=loom_clip(P)
    plates=[junction(P,x) for x in (False,True)]
    for i,(which,sign,target,j) in enumerate(LOOMS):
        # Power and return to the local raceway. Loop round the cover
        # screws. Keep exposed cables above the deeper channel groove.
        start=CHASE_A[which]+sign*.245/RI
        end=radians(target)
        z=b.HOOP_Z[j]+ZHALF
        g=Part(P)
        for side,angle in enumerate((start,end)):
            mesh,w,h=plates[1-side]
            name='Sealed junction %d.%d'%(i,side)
            bolt_on(name,mesh,angle,(0.,0.,z))
            for u in (-1,1):
                for v in (-1,1):
                    radial_head('Junction rivet',button,RI-.0428,angle+u*(w*.5-.017)/RI,
                                z+v*(h*.5-.017),rng)
            a=angle+sign*(1-2*side)*w/2/LEAD_R
            for dz in (-.022,.022):gland(g,a,z+dz,sign*(1-2*side))
            if not side:a0=a
            else:a1=a
        pitch=abs(a1-a0)*LEAD_R
        spans=max(3,round(pitch/.327))
        points=[a0]
        for k in range(1,spans):
            a=a0+(a1-a0)*(k+rng.uniform(-.076,.076))/spans
            points.append(a)
            clamp=bolt_on('Loom ferrule',clip,a,(0.,0.,z))
            clamp.scale.y=rng.uniform(.89,1.21)
            # Woven binding just visible at either side of the saddle.
            sweep(g,[(LEAD_R,a+t/LEAD_R,z) for t in (-.022,.022)],.013,'washer',8)
        points.append(a1)
        slack=[rng.uniform(-.013,.021) for _ in range(spans)]
        for lane,(off,diam,mat) in enumerate(((-.022,.010,'braid'),(0.,.011,'sleeve'),(.022,.0096,'hem'))):
            path=[]
            for k,(left,right) in enumerate(zip(points,points[1:])):
                s=.002+rng.uniform(.0005,.004)
                for step in range(6):
                    t=step/6
                    u=(4*t*(1-t))**2
                    radius=LEAD_R-s*u
                    height=z+off+u*(slack[k]+(lane-1)*.002)
                    path.append((radius,left+t*(right-left),height))
            path.append((LEAD_R,a1,z+off))
            sweep(g,path,diam,mat,9)
        # A short branch from the tap into the side of the spine.
        for dz,r,mat in ((.026,.012,'sleeve'),(-.022,.009,'braid')):
            run=[]
            for n in range(10):
                t=n/9
                dist=.170-.112*t
                run.append((LEAD_R-.010*t,CHASE_A[which]+sign*dist/RI,
                            z+dz+dz*1.12*t*(1.-t)))
            sweep(g,run,r,mat)
        bolt_on('Bound leads %d'%i,g.mesh('Bound leads %d'%i))
    instrument_lines(P,button,rng)


def instrument_lines(P,button,rng):
    """Bent conduit from two terminals to the exposed separation joint.
    Real ferrules and retaining straps, with a short dogleg at the top
    bringing the socket to the space between two stringers."""
    clip=Part(P)
    rounded_plate(clip,RI-.021,RI+.037,.104,.064,.012,.003,'shoe',curved=True)
    rounded_plate(clip,RI-.041,RI-.018,.043,.053,.010,.004,'tin',edge='edge')
    strap=clip.mesh('Conduit strap')
    body=Part(P)
    rounded_plate(body,RI-.033,RI+.005,.146,.092,.011,.003,'return_',edge='tin')
    rounded_plate(body,RI-.043,RI-.031,.125,.064,.008,.002,'tin',edge='edge')
    foot=body.mesh('Forward coupler')
    for i in (1,3):
        _,sign,target,j=LOOMS[i]
        z=b.HOOP_Z[j]+ZHALF
        a=radians(target)
        zend=HIGH-.012
        ae=round(a/PITCH)*PITCH
        bolt_on('Terminal flange',foot,ae,(0,0,zend))
        for side in (-1,1):
            radial_head('Flange rivet',button,RI-.0426,ae+side*.046/RI,zend,rng)
        g=Part(P)
        gland(g,a,z+.132,1,False)
        gland(g,ae,zend-.046,-1,False)
        stops=[z+.129]
        for h in b.HOOP_Z[j+1:-1]:
            zc=h+ZHALF
            stops.append(zc)
            bolt_on('Conduit saddle',strap,a,(0,0,zc))
            for side in (-1,1):
                radial_head('Saddle stud',button,RI-.0206,a+side*.036/RI,zc,rng)
        stops.append(zend-.04)
        # Both lines share the supports, but have individual bends.
        for dy,thickness,mat in ((0.,.0139,'hem'),(-.019,.006,'braid')):
            path=[]
            for k,(lo,hi) in enumerate(zip(stops,stops[1:])):
                for n in range(20):
                    t=n/20.
                    u=t*t*(3.-2*t)
                    bend=16*(t*(1.-t))**2
                    offset=(.086 if i==3 else -.047)*bend
                    if k+2==len(stops):offset=.017*bend+(ae-a)*LEAD_R*u
                    path.append((LEAD_R-.007*bend,a+(offset+dy)/LEAD_R,lo+(hi-lo)*t))
            path.append((LEAD_R,ae+dy/LEAD_R,stops[-1]))
            sweep(g,path,thickness,mat)
            if not dy:
                bind_pair(g,path,stops,rng)
        bolt_on('Branch conduit %d'%i,g.mesh('Branch conduit %d'%i))


def bind_pair(g,path,stops,rng):
    """Pair the loose leads between mountings. Each short wrap follows
    the actual conduit curve. Turn the edge under at either end and
    leave an overlapping wind around the centre."""
    for k,(lo,hi) in enumerate(zip(stops,stops[1:])):
        span=hi-lo
        centres=(.46,) if span<.6 else (.24,.62,.82) if k==0 else (.28,.73)
        for i,centre in enumerate(centres):
            mid=centre+rng.uniform(-.043,.043)
            width=rng.uniform(.050,.094)
            wrap=[]
            for cut in (-.5,-.465,-.026,.005,.042,.473,.5):
                u=(mid+cut*width/span)*20
                j=int(u)
                f=u-j
                n=k*20+j
                r,a,z=[v+(w-v)*f for v,w in zip(path[n],path[n+1])]
                wrap.append((r,a-.0057/LEAD_R,z))
            radius=(.0192,.021,.021,.022,.022,.0216,.0197)
            key='hem' if (k+i)%3==0 else 'braid'
            sweep(g,wrap,radius,('stitch',key,'stitch','hem',key,'stitch'),12)



def cut_edge(P):
    """Frangible web beside the recessed shear studs. The cut in the
    web sits lower than the rolled shoulder. Local folds in the little
    exposed lip catch light on one side and show a black root on the other.
    Fixed after the two bearing surfaces part.
    """
    import numpy as np
    rng=np.random.default_rng(SEED+8)
    g=Part(P)
    n=N_RIB*20
    u=np.arange(n)
    def variation(step):
        values=rng.standard_normal(n//step)
        return np.interp(u,np.arange(0,n+1,step),np.r_[values,values[:1]])
    # 1-3 mm of material pulled up into the kerf. A few larger local
    # bends coincide with the joints between the original curved sections.
    seam=(u+60)%120-60
    folds=np.exp(-(seam/3.75)**2)
    burr=variation(1)
    wander=variation(7)
    height=np.clip(.0015*wander+.0011*burr+.0033*folds,-.0036,.0058)
    radial=np.clip(.00086*variation(2)+.00114*variation(13),-.0021,.0025)
    profile=[(5.0226,.025,0,'washer'),(5.032,.025,0,'gasket'),
             (5.032,.015,0,'washer'),(5.029,.014,1,'fracture'),
             (5.024,.012,1,'fracture'),(5.022,.014,1,'washer'),
             (5.0226,.019,0,'gasket')]
    for k,(r,d,amp,key) in enumerate(profile):
        for j in range(n):
            z=Z1-d+amp*height[j]
            radius=r+amp*radial[j]
            if k==4:z+=.00068*burr[(j+5)%n]
            g.v.append(polar(radius,j*tau/n,z))
    for k,(_,_,_,key) in enumerate(profile):
        for j in range(n):
            m=k*n
            o=(k+1)%len(profile)*n
            p=(j+1)%n
            mat=key
            if key=='fracture' and (wander[j]<-.67 or folds[j]>.77):
                mat='washer' if k==3 else 'pin'
            g.face((m+j,m+p,o+p,o+j),mat,k not in (3,4))
            g.crease(m+j,m+p)
    bolt_on('Sheared flange',g.mesh('Sheared flange'))


def retainers(P,button):
    """Capped splices at the joint of the bearing sectors. Angular
    alignment corresponds to the widened panel pressings. A pin bridging
    each split is contained below the mating plane even on the high side.
    """
    ret=[]
    for wide,key in enumerate(('passive','shoe','pin')):
        g=Part(P)
        width=(.107,.143,.084)[wide]
        # Tool-clearance flats on top of the graphite gasket.
        rounded_plate(g,-.0026,.001,width+.007,.048,.007,.001,'gasket',edge='washer')
        rounded_plate(g,-.007,-.002,width,.042,.006,.0015,key,edge='toe')
        rounded_plate(g,-.009,-.006,.018,.042,.003,.001,'return_',edge='toe')
        g.v=[(ATTACH_R+z,y,-x) for x,y,z in g.v]
        ret.append((g.mesh('Web splice '+str(wide)),width))
    rng=random.Random(SEED+773)
    for i in (0,2,3,4,5,6,7,8,9,10,11,12,14,15):
        a=i*tau/SECTORS
        k=(1,2,0,0,1,0,2,1,2,0,1,0,2,2,1,0)[i]
        ob,w=ret[k]
        z=Z1-.022
        bolt_on('Joint keeper %02d'%i,ob,a,(0.,0.,z))
        for side in (-1,1):
            xy=side*(w*.5-.015)
            p=polar(ATTACH_R,a,z+.0067)
            o=bolt_on('Web rivet',button,rng.uniform(0,tau),
                      (p[0]-xy*sin(a),p[1]+xy*cos(a),p[2]))
            o.scale.z=rng.uniform(.84,1.16)



# Local boots protecting the wiring bays. The foil and its seam are
# captured at the corners on the tops of the two adjacent hat sections.
# Cell number, axial location and finished height.
BOOTS=((28,45.10,.44),(34,46.36,.38),(46,43.87,.45),(52,44.98,.51),
       (59,46.54,.37),(64,43.58,.53),(68,46.68,.38),(81,44.95,.42))
BOOT_R=4.839


def quilt(P,rng,index,cell,z,h):
    """A fitted, insulated panel with a pressed border. Intermittent
    diagonal folds run out from the clips. The blanket has a back, four
    hemmed margins and its own layer of dust and scorched varnish."""
    import numpy as np
    g=Part(P)
    w=.368
    ky,kz=16,23
    noise=np.random.default_rng(SEED+index)
    wr=noise.uniform(-.0019,.0019,(kz+1,ky+1))
    crease=noise.uniform(-.63,.68,4)
    hand=noise.uniform(-.003,.003,ky+1)
    for row in range(kz+1):
        v=(row/kz-.5)
        for col in range(ky+1):
            u=(col/ky-.5)
            s=u*w
            t=v*h
            edge=min(row,col,ky-col,kz-row)
            dent=0.
            for k,sign in enumerate((-1,1,-1,1)):
                side=-1 if k<2 else 1
                f=(s-.156*sign)
                offset=t-side*(h/2-.042)+f*crease[k]
                dent+=.008*math.exp(-((offset+.016)/.035)**2-(f/.148)**2)
                dent-=.004*math.exp(-((offset-.012)/.018)**2-(f/.17)**2)
            r=BOOT_R
            if edge>1:
                loft=.027*(1.-(2*u)**4)*(1.-(2*v)**4)+wr[row,col]+dent
                if index in (0,2,3,5):
                    # The batting is pressed flat under the free binding.
                    # Taper back to full thickness beyond the clamp.
                    side=1 if index%2 else -1
                    a=min(1.,max(0.,(.132-(h*.5-t))/.068))
                    c=min(1.,max(0.,(s*side+.099)/.090))
                    loft*=1.-.94*a*a*(3.-2.*a)*c*c*(3.-2.*c)
                r-=loft
                t+=.0031*math.sin(u*4.+index)
            elif edge==1:
                r+=.0012
            else:
                r-=.0015
                t+=hand[col]
            g.v.append(polar(r,s/BOOT_R,z+t))
            if row and col:
                a=len(g.v)-1
                border=min(row-1,col-1,ky-col,kz-row)
                key=('hem' if border==0 else 'stitch' if border==1 else
                     'shield' if index not in (1,4,7) else 'patch')
                g.face((a-ky-2,a-1,a,a-ky-1),key,True)
    # Draw in the seam to the far side of the rolled seam bead.
    nx=ky+1
    ids=list(range(nx))+[i*nx+ky for i in range(1,kz+1)]
    ids+=list(range(nx*kz+ky-1,nx*kz-1,-1))
    ids+=[i*nx for i in range(kz-1,0,-1)]
    n=len(ids)
    off=len(g.v)
    for j in ids:
        x,y,t=g.v[j]
        g.v.append(polar(BOOT_R+.011,atan2(y,x),t))
    m=len(g.v)
    g.v.append((BOOT_R+.011,0,z))
    for i,j in enumerate(ids):
        q=(i+1)%n
        g.face((j,ids[q],off+q,off+i),'rib')
        g.face((off+i,off+q,m),'rib')
        g.crease(j,ids[q])
    return g.mesh('Heat shield %02d'%index)


def loose_end(P,rng,cell,z,side,length,idx):
    """Free end of aluminized binding caught beneath a ferrule. A short
    recoil when the joint opens. Settle against the blanket. Bending
    changes curvature along the free end and leaves the clamp stationary.
    """
    g=Part(P)
    w=rng.uniform(.038,.061)
    crimp=rng.uniform(.0014,.0029)
    n=15
    y0=side*.158
    # Material has been snipped across the roll with a slight bias.
    skew=[rng.uniform(-.004,.005) for i in range(5)]
    def shape(lift):
        points=[]
        for j in range(n+1):
            t=j/n
            rad=BOOT_R-.002-.009*min(t*7,1.)-t*t*(.024+.026*lift)
            y=y0-side*(length*(t-(.07*lift+.018)*t**3))
            for k in range(5):
                f=(k-2)*.5
                r=rad-(crimp*abs(f)+f*.008*t*t)*min(1.,5*t)
                s=y+skew[k]*t**8
                h=z+f*w/2.+.010*t+.0025*t*lift
                points.append(polar(r,s/BOOT_R,h))
            for k in range(4,-1,-1):
                x,yb,zz=points[10*j+k]
                points.append((x+.0016,yb,zz))
        return points
    g.v=shape(0.)
    for j in range(n):
        for k in range(10):
            p=j*10+k
            q=j*10+(k+1)%10
            face=(p,q,q+10,p+10)
            g.face(face if side<0 else tuple(reversed(face)),'hem' if k<4 else 'rib',True)
            if k in (0,4,5,9):g.crease(p,p+10)
    a=tuple(range(10));c=tuple(range(n*10,n*10+10))
    g.face(tuple(reversed(a)) if side<0 else a,'bond')
    g.face(c if side<0 else tuple(reversed(c)),'toe')
    ob=bolt_on('Binding end %02d'%idx,g.mesh('Binding end %02d'%idx),cell*PITCH)
    ob.shape_key_add(name='RING_At rest')
    key=ob.shape_key_add(name='RING_Spring back')
    ob.data.shape_keys.name='RING_Binding flex %02d'%idx
    for p,v in zip(key.data,shape(1.)):p.co=v
    lag=rng.uniform(.81,1.14)
    key.slider_min=-.22
    for t,val in ((0.,0.),(1.7,.96),(4.,-.15),(6.7,.46),(10.1,.012),
                  (14.,.183),(20.,.056),(30.,.094),(40.,.078)):
        key.value=val
        key.keyframe_insert(data_path='value',frame=19.+t*lag)
    action=ob.data.shape_keys.animation_data.action
    action.name='RING_Binding flex %02d'%idx


def blankets(P,button):
    rng=random.Random(SEED+498)
    g=Part(P)
    rounded_plate(g,BOOT_R-.006,BOOT_R+.001,.045,.067,.009,.002,'tin',edge='edge')
    rounded_plate(g,BOOT_R-.007,BOOT_R-.005,.030,.024,.008,.001,'washer',edge='shoe')
    clamp=g.mesh('Blanket clamp')
    for i,(cell,z,h) in enumerate(BOOTS):
        bolt_on('Thermal boot %02d'%i,quilt(P,rng,i,cell,z,h),cell*PITCH)
        for side in (-1,1):
            a=(cell+side*.5)*PITCH
            for end in (-1,1):
                pos=z+end*(.5*h-.035)
                bolt_on('Binding clamp',clamp,a,(0.,0.,pos))
                radial_head('Binding stud',button,BOOT_R-.0067,a,pos,rng)
        if i in (0,2,3,5):
            loose_end(P,rng,cell,z+.5*h-.035,1 if i%2 else -1,
                      (.184 if i==2 else rng.uniform(.126,.178)),i)


def foil_material():
    """Covered glass cloth, dull at folds, with soot collecting in
    patches on its face. Slight yellow cast from the bond primer."""
    s=Surface('Hot face | covered glass cloth',(.573,.457,.291),.28,.514)
    lot=s.node('ObjectInfo',-9).outputs['Random']
    xyz=s.vec('ADD',s.local,s.vec('SCALE',(4.1,9.1,.71),lot,x=-8),x=-7)
    mottled=s.noise(xyz,5.39,4.,x=-6,label='Baked residue')
    wr=s.noise(xyz,28.,3.3,x=-5,label='Creases')
    oxidation=s.op('MULTIPLY_ADD',mottled,2.25,s.scale(lot,.41,-.44,x=-4),x=-3)
    var=s.op('MAXIMUM',.27,oxidation,x=-2)
    sheen=s.op('MULTIPLY_ADD',wr,.3,s.scale(mottled,-.38,.49,x=-3),x=-2)
    # The folds catch reflected light where the coating has rubbed thin.
    high=s.op('MAXIMUM',.0,s.scale(wr,4.76,-2.41,x=-4),x=-3)
    brightness=s.op('MULTIPLY_ADD',high,.49,var,x=-1)
    sheen=s.op('MULTIPLY_ADD',high,-.215,sheen,x=-1)
    return s.finish(brightness,sheen,wr,6400.)



# Where the deeper local attachments put high loads into the flanges
# there is a separate shoe over the thinner pressing. A few of these
# saddles are replacements, without the darker conversion coating.
DOUBLERS=((1,(7,23,27,37,40,45,53,63,64,67,80,86)),
          (2,(12,33,36,46,48,51,57,58,66,70,79)),
          (3,(9,21,25,27,28,35,41,43,47,56,68,78,90)),
          (4,(17,26,31,38,48,57,58,64,70,84)))


def bridge_pieces(P,button):
    """Pressed heel against the web. A bent finger beds on the narrower
    longeron crown and the wide foot fits directly against the flange.
    Three gauges, all attached to the actual longeron axes."""
    rng=random.Random(SEED+144)
    variants=[]
    for idx,(w,h,key) in enumerate(((.066,.204,'shoe'),(.081,.295,'tin'),(.060,.173,'splice'))):
        g=Part(P)
        prof=[(-.011,-.004,'tin'),(-.011,.040,'edge'),(-.007,.067,key),
              (.013,.117,'hem'),(.016,.128,key),(.016,h-.008,'edge'),
              (.019,h-.002,'toe'),(.023,h,'shoe'),(.028,h-.003,'shoe'),
              (.028,.114,'return_'),(.016,.068,'washer'),(.012,.036,'washer'),
              (.012,.020,'shoe'),(.068,.020,'toe'),(.074,.016,'return_'),
              (.074,-.004,'gasket')]
        # Local plane is XZ, clockwise. Reverse the section for extrusion.
        prof=[(*prof[i][:2],prof[i-1][2]) for i in reversed(range(len(prof)))]
        extrusion(g,prof,-w*.5,w*.5,key,rad=RI,soft=(8,9,10,11,12,13,14))
        # Trim the side edges of the tab where the shoe fits the pressing.
        g.v=[(x,-y*(1.29-.64*min(1.,max(0.,z/.128))),z) for x,z,y in g.v]
        rounded_plate(g,RI-.014,RI-.010,w*.98,.031,.007,.002,'washer',z=.021,edge='toe')
        variants.append((g.mesh('Formed heel %d'%idx),h))
    members=[ob for ob in b.owned('RING') if ob.name.startswith('RING_Longerons')]
    members.sort(key=lambda ob:ob.rotation_euler.z%tau)
    assert len(members)==N_RIB
    for i,indices in DOUBLERS:
        z=b.HOOP_Z[i]+b.HOOP_H
        for index in indices:
            a=members[index].rotation_euler.z
            # Leave the cable cover, clamp flanges and repaired bays clear.
            if (i==1 and index%6==5) or (i==2 and index%6==0):continue
            if min(abs(a-start)*R for start in CHASE_A)<.19:continue
            if any(abs(index+.5-k)<.56 and zz-h/2.-z<.30 and zz>z for k,zz,h in BOOTS):
                continue
            variant=rng.choice((0,0,1,2)) if i<4 else 2
            piece,length=variants[variant]
            ob=bolt_on('Heel doubler %02d.%d'%(index,i),piece,a,(0,0,z))
            ob.scale.y=rng.uniform(.93,1.1)
            for r,dz in ((RI-.0137,.021),(RI+.0162,length-.036)):
                radial_head('Doubler fastener',button,r,a,z+dz,rng)


def overbond():
    # A dark worn strip cut from the glass-cloth stock, distinct from
    # the smoother phenolic. The frayed edges hold more of the binder.
    s=Surface('Secondary bond',(.398,.299,.169),.24,.57)
    p=s.vec('MULTIPLY',s.local,(1.9,1.9,.39),x=-7)
    streak=s.noise(p,21.,3.3,x=-5,label='Impression of cloth')
    seal=s.noise(s.local,8.2,4.,x=-5,label='Binder')
    edge=s.attr('welt',x=-5)
    weight=s.op('MULTIPLY_ADD',seal,1.41,s.scale(streak,.94,-.181,x=-4),x=-3)
    weight=s.op('MULTIPLY',s.scale(edge,-.55,1.,x=-4),weight,x=-2)
    rough=s.op('MULTIPLY_ADD',edge,-.11,s.scale(seal,.35,.42,x=-3),x=-2)
    return s.finish(weight,rough,streak,3100.)


def build():
    # The two distant views see only paint, gas and the outside band.
    # Keep the original factory interior for their contact and shadows.
    if b.SID in ('S1','S2'):return
    factory=b.owned('RING')
    P=finishes()
    if b.AFT:work_marks(P)
    channels(factory,P)
    end_attachments(P)
    panel_seams(P)
    repairs(P)
    splices(P)
    stiffener_shoes(P)
    chases(factory,P)
    button=solid_head(P)
    cover_laps(P,button)
    service_lids(P,button)
    sector_clips(P,button)
    bonding(P)
    if b.AFT:
        flying_leads(P,button)
        cut_edge(P)
        retainers(P,button)
        blankets(P,button)
    for o in factory:
        if o.name.startswith('RING_Longerons'):longerons(o,P)
        if o.name.startswith('RING_Burn face'):liner(o,P)
    if b.AFT:bridge_pieces(P,button)
