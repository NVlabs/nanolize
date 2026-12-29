"""001 / centre board.  Small amber PPI and opal microfilm projector.

Coordinates in the shop functions are mm (depth aft of PX, y starboard, z up).
Local optical coordinates are (right,up) from the clear aperture centre.
The tube and wear fields are computed here. The map uses one height sample
area from the supplied GEBCO map. All textures stay packed in the scene.
No handlers, runtime assets or external fonts.

Look controls: PHOSPHOR_GAIN and TRACE_RGB in display(), BLUE_GAIN in
cold_light(), MAP_INK and OPAL_FILL in microfilm(). All powers are
unsampled surface radiance. The four corner lamps are unlit.
"""
import math
import random
from math import sin, cos, radians, pi, tau
import bpy
from mathutils import Matrix
import numpy as np
import base
import shared
import craft

P = 'SCOPES_'
SEED = 37604
RR, MR = base.RADAR_R*1000, base.MAP_R*1000
RADAR_SAG, MAP_SAG = 7.3, 4.86
RADAR_LINES = (34.8, 59.6, 84.4, 109.2)
APEX = -56.
LIMIT = radians(56)
SCAN = base.SCAN_FRAMES
TURN_EASE = .092
# Reversal at the right stop on beat two. Camera picks up the preceding
# pass in progress; its crossing of the centre is just before the cut in.
RIGHT_STOP = base.BEATS['S1'][1]
CROSSING = RIGHT_STOP - SCAN/2
LAST_FRAME = 216
PHOSPHOR_GAIN = 2.5
# Scene-linear phosphor mixtures. The beam and the lingering arcs are
# almost the same amber. AgX brings up blue in the brightest cores.
TRACE_RGB = (1., .590, .023)
BEAM_RGB = (1., .474, .014)
BLUE_GAIN = .95
PPI_SIZE, MAP_SIZE = 768, 896
MAP_SCALE = 2.1
MAP_INK = .96
OPAL_FILL = .138
OPAL_REFLECT = .08
SPECKS = ((-47,2,43),(29,32,31),(46,-9,58))
RADAR_KNOBS = ((-66,76,-.716),(71,76,.459),(-73.5,-71.5,-2.598),(77,-70,2.47))
KNOB_RADII = (10.4,10.1,10.65,9.73)
KNOB_FLUTES = (14,19,13,10)
MODE_STOPS = (.91,5.71,11)
MODE_ROLL = MODE_STOPS[0]+7*(MODE_STOPS[1]-MODE_STOPS[0])/(MODE_STOPS[2]-1)-pi/2
MODE_Z = -213.2
KEYS = ('25','50','100','200','300')
TOGGLES = ((-225.,-174.,.55),(-202.,-174.,-.661),(-178.,-174.,-.521))
LEGENDS = ('GAIN','SITE','LUM','REP')
WORN = (1,8,17)
N_FASTENERS = 24
DUST_PER_SIDE = 86
N_LENS_RIBS = 5
N_SEAL_FLAKES = 49
KNIFE_NICKS = ((3.948,-.038),(4.034,.26))
MAP_KNOBS = ((-109.,-113.,10.,.59),(115.,-111.,18.5,1.5))
TINTS = ((.555,.554,.48),(.546,.394,.196),(.64,.63,.555),(.47,.49,.461),(.50,.516,.522))
WIPE_LINES = 24
PIT_COUNT = 142
N_RADIAL = 160
N_RETAINER = 640
SPANNER = (radians(38.7),radians(108.4)) # receiver, projector
CLAMP_D = (25.,27.9)

def deck(p):
    return round((p.x-base.PX)*1000,3), round(p.y*1000,3), round(p.z*1000,3)

RX, RY, RZ = deck(base.RADAR)
MX, MY, MZ = deck(base.MAP)
LEFT, RIGHT, LOW, HIGH = (1000*x for x in base.SCOPE_RECT)
def world(d,y,z):
    return (base.PX + d*.001, y*.001, z*.001)

def link(tag, data, p, mats=()):
    ob = bpy.data.objects.new(P+tag,data)
    group.objects.link(ob)
    ob.location = world(*p)
    data.name = ob.name
    for m in mats:
        data.materials.append(m if not isinstance(m,str) else mat[m])
    return ob

def solid(tag, p, v, f, m, smooth=False, bevel=0):
    me=bpy.data.meshes.new(P+'stock')
    me.from_pydata([(a*.001,b*.001,c*.001) for a,b,c in v],[],f)
    me.update()
    ob=link(tag,me,p,m if isinstance(m,list) else [m])
    if smooth:
        me.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
    if bevel:
        craft.bevel(ob,bevel*.001,segments=3)
    return ob

def slab(tag,d,y,z,w,h,t,m,b=.45,roll=0):
    # d at visible face
    v=[(a,i*w*.5,j*h*.5) for a in (-t,0.) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    f=[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    ob=solid(tag,(d,y,z),v,f,m,bevel=b)
    ob.rotation_euler.x=roll
    return ob

def lathe(tag, y, z, profile, m, n=64, edge=None, roll=0, wiggle=0):
    """Profile (radius,depth) from back to front, outer wall first.
    A last radius zero caps the part. Optional amplitude and frequency of flutes.
    """
    v=[]; f=[]
    rings=profile[:-1] if profile[-1][0]==0 else profile
    for row, (r,x,*amp) in enumerate(rings):
        for i in range(n):
            a=tau*i/n
            k=r + (amp[0]*cos(a*edge) if amp else 0) + wiggle*(sin(a*3+1)+.47*cos(a*7)+.32*sin(a*13+2))
            v.append((x,k*cos(a),k*sin(a)))
            if row:
                j=(row-1)*n
                f.append((j+i,j+(i+1)%n,j+n+(i+1)%n,j+n+i))
    if profile[-1][0]==0:
        j=len(v)-n
        v.append((profile[-1][1],0,0))
        f.extend((j+i,j+(i+1)%n,len(v)-1) for i in range(n))
    o=solid(tag,(0,y,z),v,f,m,smooth=True)
    o.rotation_euler.x=roll
    return o

def disk(tag,x,y,z,r,h,m,n=40,b=.28):
    b=min(h*.4,b)
    return lathe(tag,y,z,[(r,x-h),(r,x-b),(r-b*.26,x-b*.32),(r-b,x),(r-1.25*b,x),(0,x)],m,n)

def edge_drop(rho,small):
    # Radius of the tool changes near the seal. Keep this in register
    # with the lint resting on top of the glass.
    if small:
        return .73*max(0.,(rho+6.-RR)/6.)**2.21
    return 1.82*max(0.,(rho+10.-MR)/10.)**2.45

def pane(tag, x,y,z,r,sag,m, nr=16, n=N_RADIAL):
    """Spherical cap. Collimated, planar u,v so the CRT field follows glass."""
    roc=.5*(r*r/sag+sag)
    if tag in ('Projector glass','Weather glass'):
        # Heat-formed return into the gasket. Keep the central figure
        # unchanged, rolling only the last few mm to catch the cabin.
        small=tag=='Weather glass'
        width=6 if small else 10
        steps=[r-i*.5 for i in range(width*2)]+[(r-width)*i/24 for i in range(24,0,-1)]
        prof=[(w,x+math.sqrt(roc*roc-w*w)-roc-edge_drop(w,small))
              for w in steps]+[(0,x)]
        n=208 if small else 256
    else:
        prof=[(w,x+math.sqrt(roc*roc-w*w)-roc) for w in [r*i/nr for i in range(nr,0,-1)]] + [(0,x)]
    o=lathe(tag,y,z,prof,m,n)
    me=o.data
    uv=me.uv_layers.new(name=P+'Aperture')
    coords=np.empty(3*len(me.vertices),dtype='f')
    me.vertices.foreach_get('co',coords)
    idx=np.empty(len(me.loops),dtype='i')
    me.loops.foreach_get('vertex_index',idx)
    uv.data.foreach_set('uv',(coords.reshape((-1,3))[idx,1:]*(500/r)+.5).ravel())
    return o


# ---- Finishes and data maps -------------------------------------------------

def paint(tag, rgb, rough, metal=0, emit=0, vary=False):
    m=bpy.data.materials.new(P+('EMIT_' if emit else '')+tag)
    m.diffuse_color=(*rgb,1)
    m.use_nodes=True
    bs=craft.principled(m)
    bs.inputs['Base Color'].default_value=(*rgb,1)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    if emit:
        bs.inputs['Emission Color'].default_value=(*rgb,1)
        bs.inputs['Emission Strength'].default_value=emit
        m.cycles.emission_sampling='NONE'
    if vary:
        craft.vary(m,hue=.008,value=.18,rough=.25,scale=65.,seed=len(mat)*.271)
    mat[tag]=m
    return m

def finishes():
    mat['rack']=shared.finish('rack',P)
    mat['paper']=shared.finish('paper',P)
    paint('face',(.229,.26,.285),.46,.10)
    paint('mask',(.176,.196,.202),.44,.065)
    paint('frame',(.067,.081,.089),.36,.36,vary=True)
    paint('joint',(.007,.008,.011),.7)
    paint('baffle',(.011,.012,.014),.52,.25,vary=True)
    paint('grain',(.027,.026,.025),.44,.04,vary=True)
    paint('polish',(.026,.026,.027),.29,.09,vary=True)
    paint('bead',(.173,.16,.125),.33,.78,vary=True)
    paint('edge',(.315,.322,.312),.34,.56,vary=True)
    paint('nickel',(.186,.166,.144),.34,.51,vary=True)
    paint('lacquer',(.437,.069,.03),.32)
    paint('steel',(.281,.30,.315),.34,.79,vary=True)
    paint('pin',(.148,.141,.137),.34,.63,vary=True)
    paint('beech',(.541,.424,.224),.42,.04,vary=True)
    paint('ivory',(.576,.579,.487),.39,.03,vary=True)
    paint('type',(.616,.610,.519),.51,emit=.047)
    paint('ink',(.031,.036,.039),.53)
    paint('adhesive',(.113,.079,.039),.55)
    paint('lint',(.267,.22,.153),.77)
    paint('primer',(.299,.234,.143),.54,.29)
    paint('bright',(.583,.558,.471),.31,.61)
    paint('felt',(.074,.069,.061),.75)
    paint('keypad',(.245,.274,.294),.44,.09)
    paint('ruby',(.183,.018,.012),.31,.18)
    paint('bluegrey',(.026,.057,.103),.28,.16)
    paint('screen',(.519,.494,.426),.47,emit=.018)
    paint('jade',(.028,.115,.094),.28,.12)
    paint('opal',(.195,.219,.207),.57,0,OPAL_FILL)
    paint('cut edge',(.501,.486,.452),.239,.83,vary=True)
    paint('inner land',(.367,.356,.323),.238,.88,vary=True)
    paint('phenolic',(.041,.034,.032),.298,.02,vary=True)
    paint('rubbed rubber',(.057,.058,.061),.303,.01,vary=True)
    paint('switch chrome',(.573,.596,.612),.264,.76,vary=True)
    paint('agate',(.089,.071,.052),.218,.19,vary=True)
    paint('french black',(.027,.029,.034),.276,.16,vary=True)
    paint('worn crest',(.107,.099,.082),.197,.14,vary=True)
    paint('knurl recess',(.015,.014,.012),.466,.07,vary=True)
    paint('tarnished rib',(.166,.135,.104),.231,.413,vary=True)
    paint('cellulose',(.272,.187,.103),.51,.04,vary=True)
    paint('casein rim',(.393,.35,.262),.354,.03,vary=True)
    paint('scored ivory',(.703,.62,.421),.238,.079,vary=True)
    paint('stamped',(.06,.058,.046),.55,.1,vary=True)
    paint('oxblood',(.182,.032,.017),.274,.03,vary=True)

def graph(name):
    m=bpy.data.materials.new(P+'EMIT_'+name)
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    nt=m.node_tree
    nt.nodes.clear()
    return m,nt

def node(t, typ, *args, name=None):
    n=t.nodes.new('ShaderNode'+typ)
    if name:
        n.name=n.label=name
    for i,a in enumerate(args):
        if isinstance(a,bpy.types.NodeSocket):
            t.links.new(a,n.inputs[i])
        elif a is not None:
            n.inputs[i].default_value=a
    return n

def mathnode(t, op, *a, clamp=False):
    n=node(t,'Math',*a)
    n.operation=op
    n.use_clamp=clamp
    return n.outputs[0]

def packed(name,r,g,b):
    h,w=r.shape
    im=bpy.data.images.new(P+name,width=w,height=h,alpha=False,float_buffer=True)
    im.colorspace_settings.name='Non-Color'
    data=np.ones((h,w,4),dtype=np.float32)
    data[:,:,0],data[:,:,1],data[:,:,2]=r,g,b
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    return im

def sample(t,im,coords=None):
    n=node(t,'TexImage',coords,name=im.name)
    n.image=im
    n.extension='EXTEND'
    return tuple(node(t,'SeparateXYZ',n.outputs[0]).outputs)

def keyed(t, name, keys, linear=False):
    v=node(t,'Value',name=name).outputs[0]
    for f,k in keys:
        v.default_value=k
        v.keyframe_insert(data_path='default_value',frame=f)
    action=t.animation_data.action
    if not action.name.startswith(P):
        action.name=P+name+' motion'
    if linear:
        for pt in action.fcurves[-1].keyframe_points:
            pt.interpolation='LINEAR'
    return v

def field(n,r):
    a=np.linspace(-r+r/n,r-r/n,n,dtype=np.float32)
    return np.meshgrid(a,a)

def gauss(x):
    return np.exp(-x*x)
def sat(x):
    return np.clip(x,0,1)
def soft(x):
    x=sat(x)
    return x*x*(3.-2.*x)
def mottled(n,rng,freq):
    # bilinear value noise, in texture space
    k=rng.normal(size=(freq+1,freq+1)).astype(np.float32)
    i=np.arange(n,dtype=np.float32)*freq/n
    a=i.astype('i')
    b=soft(i-a)
    t=k[:,a]*(1-b)+k[:,a+1]*b
    return t[a,:]*(1-b[:,None])+t[a+1,:]*b[:,None]


# ---- Tube, afterglow and protective glass -----------------------------------

def phosphor_plate():
    """Encode independent crossing time, persistent trace and new returns.
    Coordinates in the phosphor plane. The far arc has a slightly tired middle.
    """
    n=PPI_SIZE
    rng=np.random.default_rng(SEED)
    u,v=field(n,RR)
    r0=np.hypot(u,v)
    vignette=.126+.874*soft((RR+1.-r0)/13.)
    gain=.943+.124*mottled(n,rng,7)+.052*mottled(n,rng,58)+.095*mottled(n,rng,430)
    # Irregular sensitivity of the ageing PPI coating, some phosphor grains
    # too slow to relight, others holding on between antenna traversals.
    rng2=np.random.default_rng(SEED+115)
    tooth=mottled(n,rng2,164)
    soot=mottled(n,rng2,72)
    grain=mottled(n,rng2,365)
    crystals=np.clip(1.+.244*tooth+.227*soot+.248*grain,.091,1.653)
    # A little barrel error and astigmatism at the ends of the deflection.
    h=u+.72+.015*v
    k=v-APEX+.024*u+.68*(u/64.)**2
    r=np.hypot(h,k)
    ang=np.arctan2(h,k)
    off=(LIMIT-np.abs(ang-.008)) * r + .16*np.sin(.4*r)
    # Range blanking feathers out into the first ring. Slightly more of
    # the unblanked spot shows on the port side of the tube.
    leg=soft((r-30.96-.047*h)/6.36)
    # Defocus at the outer edge of the usable tube. A hard range gate
    # leaves a square cap on the moving beam in an oblique view.
    limits=leg*soft((124.5-r)/10.6)
    lines=np.zeros_like(r)
    for i,rad in enumerate(RADAR_LINES):
        q=r-rad-.17*np.sin(ang*14+i)-.09*np.sin(ang*69.2+.41*i)
        q+=.079*tooth+.105*soot
        w=(1.03,.929,.855,.75)[i]*(1-.204*np.sin(ang*5.3+.85*i)-.092*np.sin(ang*11+1.2*i))
        mask=soft((off+1.22-.77*ang)/2.1) * (.93-.322*np.sin(ang*6.42+i*.92))
        if i==3:
            mask*=.011+.973*soft((np.abs(ang-.053)-.095)/.202)
        # Short trains of weak pulses at particular bearings. Never drop
        # the entire arc even where the coating is tired.
        mask*=1.-.685*gauss((ang-(.456,-.56,.285,-.384)[i])/.041)
        # The hot centre of a range pip carries a weak, wider skirt
        # in the red glass. Slight loss of focus towards deflection limits.
        lines+=mask*(1.237*crystals*gauss(q/w)+.081*gauss(q/(w*2.15))+.013*gauss(q/5.5))
    # Keep the tiny near-zero stroke whole as the broad spot crosses it.
    apex=.571*gauss((r-9.6+.065*soot)/1.09)*soft((.79-np.abs(ang))/.28)
    lines+=limits*(.245*crystals*gauss(off/.93)+.027*gauss(off/2.7))
    base_trace=gain*vignette*lines
    # Two decay constants in the material. Range mottling and rare returns
    # stay registered to a point on the glass on both scan directions.
    flecks=np.zeros_like(u)
    # Weak land clutter breaks into short tangential streaks along
    # range gates. Each group has a different bearing and extent.
    for group,(y,z,count) in enumerate(SPECKS):
        bearing=math.atan2(y,z-APEX)
        span=(7.26,9.45,4.17)[group]
        fall=(.41,-.14,.79)[group]
        weight=(.71,.47,.79)[group]
        for _ in range(count):
            s0=rng.normal(0,span)
            q0=rng.normal(0,(1.22,.87,2.07)[group])
            q0+=fall*s0-.024*s0*s0+1.64*sin(.43*s0+group)
            a=s0*cos(bearing)+q0*sin(bearing)
            b=q0*cos(bearing)-s0*sin(bearing)
            # limit each spot to a small tile
            i,j=int((y+a+RR)*n/(RR*2)),int((z+b+RR)*n/(RR*2))
            s=np.s_[max(0,j-14):j+15,max(0,i-14):i+15]
            du,dv=u[s]-y-a,v[s]-z-b
            # Echoes are long across the beam and sharply located in range.
            theta=math.atan2(y+a,z+b-APEX)
            across=du*cos(theta)-dv*sin(theta)
            radial=du*sin(theta)+dv*cos(theta)
            level=weight*rng.uniform(.14,1.03)
            spot=gauss(across/rng.uniform(.58,2.04))*gauss(radial/rng.uniform(.21,.54))
            veil=gauss(across/2.46)*gauss(radial/1.31)
            flecks[s]+=level*(spot+.064*veil)
    flecks=.877*np.tanh(flecks*crystals/.877)
    ripple=mottled(n,rng,162)
    # Slight banding from uneven dwell of the motor and the range gain law.
    deflection=ang+.00087*np.sin(.54*r+ang*4)+.00072*np.sin(.24*r+ang*15)
    dwell=.809+.145*np.sin(deflection*413)+.148*np.sin(deflection*57.44-.59)+.146*np.sin(deflection*186.)
    drop=(.233+.153*soft((94-r)/32)+.06*mottled(n,rng,19)+.118*ripple+.085*grain)*dwell
    drop*=1.+.082*np.sin(.35*r+2*np.sin(4.3*ang))+.115*mottled(n,rng,41)
    # The fan narrows to a fine writing spot. Reduce the video pedestal
    # above the last range mark, where only the leading ray should read.
    drop*=.48+.52*soft((120.-r)/19.)
    # More charge near the ends of travel. The edge of the trace scatters
    # into the red filter, especially when the sweep changes direction.
    halt=gauss(off/8.62)
    scatter=gauss(off/3.6)*(.130+.043*ripple)
    write=np.maximum(.073,drop+lines*.34)*(1.+.817*halt)
    fresh=vignette*gain*limits*(soft((off+2.13)/3.32)*write+scatter)
    # Nearly constant-speed mechanical traverse with radiused turnarounds.
    # The inverse gives scan time from azimuth. Phase runs from zero to two.
    a=sat(.5+.5*deflection/LIMIT)
    e=TURN_EASE
    travel=np.where(a<e,np.sqrt(4*e*a),np.where(a>1-e,1+2*e-np.sqrt(4*e*(1-a)),a+e))/(1+2*e)
    # A tiny secondary return in the red filter, diffracted toward the edge.
    ghost=np.roll(lines,(-12,-5),(0,1))*.010
    ground=(.019+.009*soft((r-20)/32)+.005*soft((v+34)/92)+ghost)*vignette*gain
    # The selective red filter is thickest at the edge. Previous scans
    # leave very faint angular bands in the dark field under the main lobe.
    ground*=.7+.24*soft((RR-r0)/44.)+.10*soft((14-u)/99.)
    ground+=.0043*limits*soft((off+3)/4)*dwell*vignette
    flecks*=vignette*gain*limits*soft((off+2)/3)
    # Damage and grain remain registered to the tube when the sweep reverses.
    retention=np.clip(.976+.195*mottled(n,rng2,21)+.124*soot,.425,1.42)
    # A few adjacent receiver bins tend to fluctuate together.
    seed=3.1*mottled(n,rng2,41)+1.32*mottled(n,rng2,121)+.36*grain
    return (packed('Range gain and travel',travel,base_trace,fresh),
            packed('Tube tint',ground,apex*vignette*gain,deflection),
            packed('Weather returns',flecks,retention,seed))

def beam_angle(frame):
    """Invert the plate's time-of-crossing law. Stop on the beat even
    when the ends of the antenna travel land between film frames."""
    frac=(frame-RIGHT_STOP)/SCAN
    x=abs((frac+1.)%2.-1.)
    e=TURN_EASE
    k=min(x,1-x)*(1+2*e)
    p=k*k/(4*e) if k<2*e else k-e
    return LIMIT*(1.-2.*p)*(1. if x<.5 else -1.)

def display():
    data,tube,returns=phosphor_plate()
    m,t=graph('PPI')
    phase=keyed(t,'Antenna',[(f,.5+(f-CROSSING)/SCAN) for f in (1,LAST_FRAME)],True)
    a,trace,fresh=sample(t,data)
    ground,apex,azimuth=sample(t,tube)
    specks,retention,seed=sample(t,returns)
    # Angular width of the actual spot, independent of motor speed. This
    # keeps the spot rounded at the ends of travel. Time alone would put
    # an entire stripe of phosphor outside the fan at the same scan age.
    angle=keyed(t,'Spot angle',[(i*.5,beam_angle(i*.5)) for i in range(2*LAST_FRAME+3)],True)
    def op(key,*x): return mathnode(t,key,*x)
    diff=op('SUBTRACT',azimuth,angle)
    d2=op('MULTIPLY',diff,diff)
    spot=op('EXPONENT',op('MULTIPLY',d2,-2450.))
    fuzz=op('EXPONENT',op('MULTIPLY',d2,-156.))
    # Allow the trail to accumulate through the slow part of the swing.
    edge=op('MINIMUM',a,op('SUBTRACT',1.,a))
    tail_rate=op('ADD',-16.6,op('MULTIPLY',7.5,op('EXPONENT',op('MULTIPLY',edge,-6.))))
    def echo(delta):
        # Time elapsed since the ray passed, wrapped with a narrow Gaussian
        # leading edge before the next pass. Never switch a sector on at once.
        age=op('SUBTRACT',op('FRACT',op('ADD',op('MULTIPLY',delta,.5),1.1)),.1)
        lead=op('MINIMUM',0.,op('MULTIPLY',age,154.))
        pre=op('EXPONENT',op('MULTIPLY',lead,op('MULTIPLY',lead,-1)))
        after=op('MAXIMUM',0.,age)
        fast=op('MULTIPLY',op('EXPONENT',op('MULTIPLY',after,-72.)),.409)
        slow=op('MULTIPLY',op('EXPONENT',op('MULTIPLY',after,tail_rate)),.475)
        store=op('EXPONENT',op('MULTIPLY',after,op('MULTIPLY',retention,-10.4)))
        # Re-sample the backscatter on each pass. Hold the charge at
        # each bearing until the next pulse, including during a reversal.
        passed=op('SUBTRACT',phase,op('MULTIPLY',age,2.))
        sample_phase=op('ADD',seed,op('MULTIPLY',passed,2.27))
        fluctuating=op('ADD',.748,op('MULTIPLY',.667,op('SINE',sample_phase)))
        burn=op('MULTIPLY',pre,store)
        return op('MULTIPLY',pre,op('ADD',fast,slow)),burn,op('MULTIPLY',burn,fluctuating)
    to_right,burn_right,scatter_r=echo(op('SUBTRACT',phase,a))
    to_left,burn_left,scatter_l=echo(op('ADD',phase,a))
    heat=op('ADD',op('MULTIPLY',spot,1.07),op('MULTIPLY',fuzz,.114))
    decay=op('ADD',heat,op('MAXIMUM',to_right,to_left))
    persistence=op('MAXIMUM',burn_right,burn_left)
    trace=op('ADD',apex,op('MULTIPLY',trace,op('ADD',.269,op('MULTIPLY',persistence,.86))))
    # Radar video and calibration pips are written independently. The
    # weaker second time constant puts fainter returns behind the wedge.
    echo_time=op('ADD',op('MAXIMUM',scatter_r,scatter_l),op('MULTIPLY',decay,.718))
    clutter=op('MULTIPLY',specks,echo_time)
    # Broad, short-lived amber emission gives way to a deeper orange
    # afterglow. The two components share one continuous traversal.
    tail=op('MULTIPLY',fresh,op('MAXIMUM',to_right,to_left))
    current=op('ADD',op('MULTIPLY',fresh,heat),clutter)
    # Three percent ripple on the receiver, varying more on new returns.
    seq=random.Random(SEED+34)
    pulse=keyed(t,'Video gain',[(f,1.+.019*sin(1.37*f)+seq.uniform(-.012,.012))
                                 for f in range(0,LAST_FRAME+2)],True)
    current=op('MULTIPLY',current,pulse)
    channels=[op('ADD',op('ADD',op('MULTIPLY',ground,filt),op('MULTIPLY',tail,residual)),
                 op('ADD',op('MULTIPLY',trace,base_mix),op('MULTIPLY',current,active_mix)))
              for filt,residual,base_mix,active_mix in zip((1.,.209,.089),(1.,.342,.006),TRACE_RGB,BEAM_RGB)]
    rgb=node(t,'CombineXYZ',*channels)
    light=node(t,'Emission',rgb.outputs[0],PHOSPHOR_GAIN,name='PPI intensity')
    node(t,'OutputMaterial',light.outputs[0])
    pane('Weather phosphor',RX-3.8,RY,RZ,RR,RADAR_SAG,m)
    return m

def cold_light(t):
    """A long thin aperture in the reflection vector of the domed glass.
    Align the blue with the selected 26 mm opening sightline. The angle of the new
    eye and the curvature of the actual glass also affect the returning ray.
    """
    from mathutils import Vector
    roc=.5*(RR*RR/RADAR_SAG+RADAR_SAG)
    _,cy,cz=deck(base.RADAR_BLUE)
    # Centre the bright sill inside the slit, between the two far pips,
    # accounting for the raked jamb and the offset of the blue peak.
    h0,k0=cy-RY+5.,cz-RZ+2.
    d=math.sqrt(roc*roc-h0*h0-k0*k0)
    normal=Vector((d,h0,k0)).normalized()
    # Fixed aperture direction. Once established this stays in world
    # space and follows the reflection vector of any alternative camera.
    eye=Vector((8.313,.112,.571))-Vector(world(RX+d-roc,RY+h0,RZ+k0))
    target=eye.normalized().reflect(normal)
    per_mm=2/roc+.001/eye.length

    u,v=field(640,RR)
    # Raked side jamb and an internal return in the rear of the filter.
    # Upper sky is deeper cobalt, the lower edging catches a pale line.
    def opening(a,b):
        b=b-.047*a+.0032*a*a
        hi=4.62-.074*a
        lo=-3.31+.056*a
        rect=soft((b-lo+.72)/1.63)*soft((hi-b+2.25)/4.6)
        rect*=soft((48-a-1.14*b)/8)*soft((a+35.+.44*b)/9)
        jamb=.077+.923*soft((np.abs(a-10.3-.56*b)-.96)/2.43)
        sky=rect*jamb*(.82-.066*b)*gauss((a+6)/25.)
        lip=gauss((b-lo-.61)/1.16)*rect*jamb*gauss((a+4)/21.)
        return sky,lip
    sky,lip=opening(u,v)
    second,ghost=opening(u+1.75,v+4.68)
    spill=(.108*gauss(v/8.4)+.061*gauss((v+2.4)/15.))*gauss((u+6)/29.)
    blue=sky+.113*second+.160*ghost+spill
    im=packed('Cold aperture',blue*.067+.301*lip,blue*.363+.572*lip,blue+.77*lip)
    shift=keyed(t,'Window parallax',[(-4,-.25),(1,0),(9,.62),(20,.965),(31,1.),(70,1.05)])
    amp=keyed(t,'Sky in glass',[(f,G*BLUE_GAIN) for f,G in ((1,1.),(5,.92),(15,.282),(21,.118),(31,.101),(70,.080))])
    def op(key,*args): return mathnode(t,key,*args)
    geom=node(t,'NewGeometry')
    ray=node(t,'VectorMath',geom.outputs['Incoming'],geom.outputs['Normal'])
    ray.operation='REFLECT'
    _,h,k=node(t,'SeparateXYZ',ray.outputs[0]).outputs
    x=op('MULTIPLY',op('SUBTRACT',target.y,h),1/per_mm)
    z=op('MULTIPLY',op('SUBTRACT',target.z,k),1/per_mm)
    x=op('SUBTRACT',x,op('MULTIPLY',shift,11.2))
    z=op('MULTIPLY',op('SUBTRACT',z,op('MULTIPLY',shift,3.86)),op('ADD',1.,op('MULTIPLY',shift,.51)))
    def unit(c): return op('ADD',.5,op('MULTIPLY',c,.5/RR))
    uv=node(t,'CombineXYZ',unit(x),unit(z),0.)
    tex=node(t,'TexImage',uv.outputs[0])
    tex.image=im
    tex.extension='CLIP'
    return tex.outputs[0],amp

def glass_wear(small):
    """Variation of polish and reflectance from two wipes of a greasy cloth.
    The rough little fans of striations follow an arc, not a noise field.
    """
    rng=np.random.default_rng(SEED+73+small)
    n=640
    r=RR if small else MR
    u,v=field(n,r)
    scale=r/RR
    x=u/scale
    y=v/scale
    grime=soft((np.hypot(x,y)-61)/7)
    film=mottled(n,rng,17)*.22+mottled(n,rng,127)*.18
    patch=gauss((x-43)/17)*gauss((y+24)/10) if not small else .0
    # Base optical polish. The edge retains the last, unswept rim of
    # haze, with more dust below the lip at the bottom of the glass.
    edge=np.hypot(x,y)
    lower=soft((-y-38)/23.)
    skirt=gauss((edge-66.)/1.82)
    lip=(.26+.56*lower)*skirt*sat(.74+film)
    # Centre of thumb sweep well outside the apparent arc
    pivot=(-68,-75) if small else (69,-103)
    a,b=pivot
    dist=np.hypot(x-a,y-b)
    mark=dist-(117 if small else 93)
    longitudinal=gauss((x+33)/20)*soft((y+8)/24) if small else gauss((x-39)/17.8)*soft((y+49)/29)
    striae=np.zeros_like(u)
    for _ in range(WIPE_LINES):
        k=rng.normal(0,3.4)
        striae+=rng.uniform(-.34,.83)*gauss((mark+k)/rng.uniform(.18,.78))
    if not small:
        # Uneven finger pressure, especially where the thumb comes free.
        # Stagger the ends of the individual traces over the chart.
        pressure=gauss((x-38-3.4*mark)/18.)
        striae*=.44+.56*pressure
    wipe=longitudinal*(striae+.5*gauss(mark/8))*(.81+.68*film)
    dust=np.maximum(0,mottled(n,rng,437)-1.61)*(.14+grime*.35)
    scratches=np.zeros_like(u)
    for i in range(9):
        dx=x-rng.uniform(-53,53)
        dy=y-rng.uniform(-60,60)
        a=rng.uniform(.0,pi)
        scratches+=gauss((dx*cos(a)-dy*sin(a))/.126)*gauss((dx*sin(a)+dy*cos(a))/rng.uniform(2,12))*.386
    # A broken trail is visible both in the reflected aperture and in
    # transmission over the print. Use the same mask for both effects.
    trail=np.clip(wipe,.0,1.68)
    streak=trail*(.85 if small else .57)+patch*.39+grime*.24+scratches+dust+lip
    # Very fine scratches are most visible close to specular sources.
    # Old adhesive at the seal masks the outer millimetre of each window.
    fog=soft((edge-67.52+.38*film)/1.07)
    rough=np.clip((.051 if small else .045)+film*.049+streak*.175,.028,.42)
    return_gain=.98 if small else (1.+.44*gauss((x+19)/39)*soft((y-6)/29))
    reflection=(.079 if small else OPAL_REFLECT)*np.clip(return_gain+streak*.84+.25*film,.46,2.74)
    clarity=np.clip(.995+.04*film-.183*streak-.38*fog,.43,1)
    if small:
        rolled=soft((edge-63.6)/4.41)
        reflection+=rolled*(.114+.022*film)
        rough=rough*(1-.35*rolled)
    else:
        # The pressed shoulder is fire-polished. Its band of moving
        # speculars is broken by the two ends of the dry seal.
        roll=soft((edge-63.6)/3.82)
        reflection+=roll*(.104+.032*film)
        rough=rough*(1-.49*roll)+.014*roll
    return packed(('Filter' if small else 'Opal')+' rubs',rough,reflection,clarity)

def glass(small):
    r=RR if small else MR
    x,y,z=deck(base.RADAR if small else base.MAP)
    m,t=graph('Tube glass' if small else 'Map glass')
    if not small:
        m.name=P+'Map glass'
    rough,refl,clear=sample(t,glass_wear(small))
    tr=node(t,'BsdfTransparent',clear)
    gl=node(t,'BsdfAnisotropic')
    t.links.new(rough,gl.inputs['Roughness'])
    mix=node(t,'MixShader',refl,tr.outputs[0],gl.outputs[0]).outputs[0]
    if small:
        sky,amt=cold_light(t)
        sheen=mathnode(t,'MULTIPLY',amt,mathnode(t,'DIVIDE',.96,mathnode(t,'ADD',.813,mathnode(t,'MULTIPLY',rough,3.))))
        light=node(t,'Emission',sky,sheen)
        mix=node(t,'AddShader',mix,light.outputs[0]).outputs[0]
    node(t,'OutputMaterial',mix)
    o=pane('Weather glass' if small else 'Projector glass',x,y,z,r,RADAR_SAG if small else MAP_SAG,m)
    o.visible_shadow=False


# ---- Projection optics ------------------------------------------------------

def relief(lon,lat):
    """Old chart tint from the terrain under 001. Read the public-domain
    GEBCO elevation asset once to obtain plate contour levels. No map object
    or source image remains. The scanned area is only about 120 DEM samples.
    """
    import assets
    rock=bpy.data.images.load(assets.path('earth_topo_8k'),check_existing=False)
    try:
        rock.name=P+'DEM'
        rock.colorspace_settings.name='Non-Color'
        nx,ny=rock.size
        rgba=np.empty(nx*ny*4,dtype=np.float32)
        rock.pixels.foreach_get(rgba)
        field=rgba.reshape((ny,nx,4))[:,:,0]
        x=(lon/360+.5)*nx-.5
        y=(lat/180+.5)*ny-.5
        i=x.astype(np.int32)
        j=y.astype(np.int32)
        u,v=(x-i).astype('f'),(y-j).astype('f')
        z=255*((1-u)*((1-v)*field[j,i]+v*field[j+1,i])+
                u*((1-v)*field[j,i+1]+v*field[j+1,i+1]))
    finally:
        bpy.data.images.remove(rock)
    # Smooth the hand of the draughtsman between samples.
    for step in (1,2,2):
        for axis in (0,1):
            z=.25*(np.roll(z,step,axis)+2*z+np.roll(z,-step,axis))
    return z

def survey_figures(lat,lon):
    """Small plate numbers beside alternate degree crossings. Print these
    in chart coordinates so their angle and motion match the ruled lines.
    Coordinates and stroke widths below are in mm in the projected image.
    """
    paths={
        '0':[(.0,-1.62),(-.64,-1.36),(-.95,-.6),(-.96,.59),(-.68,1.38),(0.,1.62),(.67,1.38),(.94,.59),(.93,-.6),(.61,-1.36),(.0,-1.62)],
        '1':[(-.68,1.),(.05,1.56),(.05,-1.6)],
        '2':[(-.9,.94),(-.66,1.39),(.0,1.63),(.63,1.48),(.99,1.03),(.91,.35),(.54,-.14),(-.85,-1.55),(1.,-1.55)],
        '8':[(0.,.01),(.75,.53),(.78,1.18),(.47,1.54),(0.,1.65),(-.61,1.5),(-.83,1.13),(-.76,.57),(.02,0.),
             (.87,-.45),(.94,-1.05),(.63,-1.54),(0.,-1.65),(-.72,-1.52),(-.95,-1.),(-.86,-.42),(.01,.0)],
        '9':[(-.79,-1.28),(-.18,-1.62),(.44,-1.45),(.89,-.74),(.95,.36),(.79,1.12),(.34,1.57),(-.41,1.54),(-.92,1.),(-.85,.25),(-.35,-.14),(.35,-.15),(.83,.24)]
    }
    # On the track-up film the meridians run almost horizontally.
    north=np.rint(lat)
    west=-np.rint(lon)
    x=(north-lat)*52.94
    y=(west+lon)*49.6
    print_ink=np.zeros_like(x)
    for latitude in (False,True):
        num=north if latitude else west
        a,b=(-y,x) if latitude else (x,y)
        zone=(a>1.) & (a<12.) & (b>1.) & (b<7.) & ((north+west)%2==1)
        u,v,n=a[zone]-3.46,b[zone]-3.79,num[zone].astype(int)
        density=np.zeros_like(u)
        shift=(n>=10)*3.07
        for digit,path in paths.items():
            for offset,mask in ((0,(n>=10) & (n//10==int(digit))),(shift,n%10==int(digit))):
                if not np.any(mask): continue
                d=np.zeros_like(u)
                for (x0,y0),(x1,y1) in zip(path,path[1:]):
                    h,k=u-offset-x0,v-y0
                    tx,ty=x1-x0,y1-y0
                    s=sat((h*tx+k*ty)/(tx*tx+ty*ty))
                    d=np.maximum(d,gauss(np.hypot(h-s*tx,k-s*ty)/.307))
                density=np.maximum(density,d*mask)
        degree=gauss((np.hypot(u-shift-2.19,v-1.28)-.49)/.246)
        print_ink[zone]=np.maximum(degree,density)
    return print_ink

def chart_key(u,v,z):
    """Draughtsman's single-stroke lettering on the projection print.
    Site names, terrain names and spot heights. One local unit is 1 mm.
    """
    # Each pair (x,y) locates one vertex on a four by six ruling.
    glyphs={
        'A':'002640 1232','B':'00063645342303 2333413000','C':'4536160501103041',
        'D':'00062645412000','E':'46060040 0333','F':'000646 0333',
        'G':'45361605011030414323','H':'0006 0343 4046','I':'2026',
        'J':'4641201001','K':'0006 4602 1340','L':'060040',
        'M':'0006234640','N':'00064046','O':'011030414536160501',
        'P':'00063645443303','Q':'011030414536160501 2240',
        'R':'00063645443303 2340','S':'453616050413334241301001',
        'T':'0646 2620','U':'060110304146','V':'062046','W':'0610233046',
        'X':'0640 0046','Y':'062320 2346','Z':'06460040',
        '0':'011030414536160501','1':'152620','2':'05163645440040',
        '3':'0646234241301001','4':'3036 360242','5':'4606033342413010',
        '6':'4536160501103041423303','7':'064610','8':'13040516364544331302011030414233',
        '9':'0110304145361605041343',
    }
    mask=np.zeros_like(u)
    sz=u.shape[0]/(2*(MR+5))
    def stroke(a,b,w,d):
        # Stamp only the paper crossed by this stroke. Thick, slightly
        # diffuse line profile includes the film grain and projector focus.
        x,y=a
        dx,dy=b[0]-x,b[1]-y
        def span(a,b):
            lo=int((min(a,b)-2*w+MR+5)*sz)
            hi=int((max(a,b)+2*w+MR+5)*sz)+1
            return slice(max(0,lo),max(0,hi))
        s=span(y,b[1]),span(x,b[0])
        x0,y0=u[s]-x,v[s]-y
        k=sat((x0*dx+y0*dy)/max(1.e-6,dx*dx+dy*dy))
        mask[s]=np.maximum(mask[s],d*gauss(np.hypot(x0-k*dx,y0-k*dy)/w))
    def label(x,y,word,h,angle,value,tracking=.98):
        co,si=cos(angle),sin(angle)
        for j,ch in enumerate(word):
            for sub in glyphs.get(ch,'').split():
                last=None
                for ix,iy in zip(sub[0::2],sub[1::2]):
                    dx=h*((j-.5*(len(word)-1))*tracking+(int(ix)-2)*.154)
                    dy=h*(int(iy)-3)/6
                    p=(x+dx*co-dy*si,y+dy*co+dx*si)
                    if last is not None: stroke(last,p,.337+.043*(h-2.3),value)
                    last=p
    # Small settlement symbols at their approximate track-up positions.
    for x,y,tag,dx,dy in ((-14,-83,'OUADANE',-14,-.9),
            (15,-117,'CHINGUETTI',6,6.3),(106,36,'TICHIT',-11.8,-.5)):
        ring=[(x+1.55*cos(a*pi/6),y+1.55*sin(a*pi/6)) for a in range(13)]
        for a,b in zip(ring,ring[1:]): stroke(a,b,.48,.55)
        stroke((x-.53,y),(x+.53,y),.51,.58)
        label(x+dx,y+dy,tag,3.08,.034,.53,.931)
    for x,y,tag,a in ((-29,-69,'RICHAT',-.27),(-45,-94,'ADRAR',-.36),
        (37,-67,'OUARANE',.52),(85,-42,'TAGANT',-.26),(-56,72,'EL DJOUF',-.21),
        (-77,-58,'MAQTEIR',.82),(78,69,'HODH',.2),(-52,33,'MAJABAT',-.32)):
        label(x,y,tag,2.97,a,.34,1.31)
    for x,y in ((-79,8),(-41,-12),(-50,-52),(-72,-22),(-88,49),(-25,60),
               (-15,-25),(13,41),(36,79),(55,-33),(60,17),(40,-5),(48,-86),
               (38,-48),(86,-8)):
        i,j=[int((q+MR+5)*sz) for q in (y,x)]
        metres=round(z[i,j]*6400/255)
        stroke((x-.2,y),(x+.2,y),.82,.67)
        label(x+5.63,y,str(metres),2.58,.045,.425,.98)
    return mask


def chart_route(u,v,rng):
    """Wax pencil at the plotting desk before rephotography. Preserve
    the three-minute distance to the upper fix, and the one-minute bars.
    """
    # A ruler reset at the start of the observing leg. Rough edges where
    # it has been lifted, a faint second pass, three loops and one cross.
    x=u+.009*v+1.61+.14*np.sin(v*.083)+.07*np.sin(v*.41)
    x+=np.minimum(v+56.7,0.)*.206
    noise=mottled(MAP_SIZE,rng,172)
    grain=mottled(MAP_SIZE,rng,466)
    w=.58+noise*.138+.085*np.sin(v*.148)
    line=gauss((x+.11*noise)/np.maximum(w,.32))+.23*gauss((x-1.03)/.64)
    bar=gauss(((v+8.1)%16.2-8.1+.04*x)/.44)*gauss(x/3.81)
    route=np.maximum(line*.56,bar*.56)
    for j,f in enumerate((-56.7,-16.2,48.6,97.2)):
        dy=v-f
        xx=x+.41*cos(j*3.2)+.103*dy
        ring=np.hypot(xx,dy*(1.17-.08*j))-.162*np.sin(1.19*xx)
        if j==1:
            hit=gauss((dy-.64*xx)/.54)*gauss(xx/4.13)
        else:
            hit=gauss((ring-(3.88+.57*sin(j*1.91)))/(.57+.063*j))
        route=np.maximum(route,.627*hit)
        route=np.maximum(route,.54*gauss((dy+.14*xx)/.55)*gauss(xx/6.81))
    return sat(route*(1.+.21*grain+.12*noise))


def chart_plate():
    """Staged track-up projection. 2.1 km/mm, lines at whole degrees.
    Heading is a few degrees south of east. First film position is three
    minutes' ground travel back along the track from the meeting.
    """
    n=MAP_SIZE
    rng=np.random.default_rng(SEED+131)
    # Leave margin beyond the projector gate for the advance.
    u,v=field(n,MR+5)
    hd=radians(base.TRACK)
    north=MAP_SCALE*(v*cos(hd)-u*sin(hd))
    east=MAP_SCALE*(v*sin(hd)+u*cos(hd))
    from_meeting=180*base.GROUND_SPEED/1000
    lat=20.414+(north-from_meeting*cos(hd))/111.18
    meanlat=(20.414+lat)*(pi/360)
    lon=-9.013+(east-from_meeting*sin(hd))/(111.18*np.cos(meanlat))
    z=relief(lon,lat)
    def grid_distance(a): return np.abs((a+.5)%1-.5)
    # Very faint rules, small transverse registration ticks every ten minutes.
    dx=grid_distance(lon)*49.6
    dy=grid_distance(lat)*52.94
    lines=gauss(dx/.389)+gauss(dy/.389)
    marks=gauss(dx/1.63)*gauss(grid_distance(lat*6)/.043)+gauss(dy/1.63)*gauss(grid_distance(lon*6)/.047)
    halves=gauss(dx/2.96)*gauss(grid_distance(lat*2)/.018)+gauss(dy/2.96)*gauss(grid_distance(lon*2)/.018)
    # Closely spaced elevation tints. Step is in data-map code values.
    # Index contours and lighter intermediate rules. Derive width in
    # the projected chart rather than darkening whole constant-height flats.
    # A hand-interpolated line passes between the approximately 25 m levels.
    relief_rng=np.random.default_rng(SEED+224)
    smooth=z+.046*mottled(n,relief_rng,42)+.017*mottled(n,relief_rng,112)
    gy,gx=np.gradient(smooth)
    slope=np.sqrt(gx*gx+gy*gy)
    stroke=.017+1.38*slope
    index=gauss((((smooth-.214)%4-2)/stroke))
    minor=gauss((((smooth+1.845)%4-2)/(.834*stroke)))
    contour=(index+.677*minor)*soft((.83-slope)/.57)
    hill=.5*soft((z-12)/4)+.47*soft((z-16)/2)
    ink=np.clip(1.08+.098*mottled(n,rng,5)+.106*mottled(n,rng,59),.52,1.32)
    # The high, pale values of the projection survive the room's blue wash.
    # Tinted steps, hatch-like crests and a separate overprint for the track.
    terrain=hill+.31*np.tanh(5.6*(gx-gy))
    stain=1.-.079*terrain-.238*contour
    stain*=1.-.215*lines-.27*marks-.129*halves
    stain*=1.-.478*survey_figures(lat,lon)
    stain*=1.-chart_key(u,v,z)
    plate=np.clip(1-(1-stain)*ink,.11,1.13)
    # Tangent to the film gate, a short edge of the neighbouring frame.
    gate=114.6-v+.087*u-.00026*u*u
    plate*=1.-.43*soft((.77-gate)/1.55)-.31*gauss((gate-1.4)/.68)
    plate*=1.-.18*gauss((gate-3.66)/.53)+.13*gauss((gate+.67)/.74)
    route=chart_route(u,v,rng)
    # A hair stuck on the print at upper right and the corner of a
    # register mark at the edge of the film, just inside the aperture.
    hair=u-63+.27*(v-88)-.022*(v-88)**2-.56*np.sin(.56*v)
    plate*=1.-(.33*gauss(hair/.42)+.072*gauss(hair/1.1))*gauss((v-88)/5.8)
    plate*=1.-.33*gauss((gate-4.)/.55)*soft((u+32)/.7)*soft((-23-u)/.76)
    plate*=1.-.38*gauss((u+30.2)/.56)*soft((gate-.2)/.55)*soft((8.1-gate)/.9)
    tint=terrain+.48*contour
    return packed('Survey print',plate*(1+.078*tint)*(1.-.43*route),
            plate*(1.-.89*route),plate*(1.-.135*tint)*(1.-.84*route))


def microfilm():
    n=MAP_SIZE
    rng=np.random.default_rng(SEED+1)
    u,v=field(n,MR)
    r=np.hypot(u,v)
    # Dim field stop and scattered light in an aged ground glass.
    # The lamp's brightest region lies slightly port of the centre
    # wire. Its transmission changes colour across the screened aperture.
    hot=gauss((u+24)/70)*gauss((v-7)/74)
    side=gauss((u+67)/55)*gauss((v+53)/74)
    stop=MR-np.hypot(u+1.26,v+2.07)
    d=(.709+.576*hot+.124*side)*(.24+.76*soft((stop+.9)/16))
    # Soft reflection off one inside wall of the optical port.
    d+=.069*gauss((stop-4.4)/1.92)*soft((-v+11)/68.)
    d*=1+.017*mottled(n,rng,9)+.023*mottled(n,rng,135)+.036*mottled(n,rng,458)
    d*=1-.255*gauss((u-75)/39)*gauss((v+37)/29)
    d*=1-.096*gauss((u-53)/2.1)*gauss((v+77)/38)
    # The faint score of a film guide, running in and out of focus.
    d*=1.-.132*gauss((u-53.+.019*v)/.38)*gauss((v+37)/72)
    d*=1.+.097*gauss((u-53.68+.019*v)/.52)*gauss((v+37)/71)
    # A little emulsion loss and fibre dirt within the projection gate.
    for _ in range(PIT_COUNT):
        i,j=rng.integers(16,n-16,2)
        s=np.s_[i-16:i+16,j-16:j+16]
        spot=gauss((u[s]-u[i,j])/rng.uniform(.18,.71))*gauss((v[s]-v[i,j])/rng.uniform(.23,1.1))
        d[s]*=1.+rng.uniform(-.43,.21)*spot
    m=mat['opal']
    t=m.node_tree
    bs=craft.principled(m)
    # Projected print advances very slowly underneath the fixed reticle.
    advance=base.GROUND_SPEED/(1000*MAP_SCALE*base.FPS*2*(MR+5))
    travel=keyed(t,'Film run',[(1,0),(LAST_FRAME,(LAST_FRAME-1)*advance)],True)
    mag=MR/(MR+5)
    offset=5/(2*(MR+5))
    shift=node(t,'CombineXYZ',offset,mathnode(t,'ADD',travel,offset),0.)
    uv=node(t,'TexCoord').outputs['UV']
    project=node(t,'VectorMath',uv,(mag,mag,mag))
    project.operation='MULTIPLY'
    track=node(t,'VectorMath',project.outputs[0],shift.outputs[0])
    track.operation='ADD'
    chart=node(t,'TexImage',track.outputs[0],name='Chart')
    chart.image=chart_plate()
    glass=node(t,'TexImage',name='Scattering')
    # Cooler opal edges and slightly warm tungsten at the focal spot.
    glass.image=packed('Opal falloff',d*(.170+.051*hot),d*(.214+.019*hot),
                       d*(.241-.031*hot+.019*side))
    blend=node(t,'MixRGB',MAP_INK,glass.outputs[0],chart.outputs[0],name='Ink density')
    blend.blend_type='MULTIPLY'
    for i in ('Base Color','Emission Color'):
        t.links.new(blend.outputs[0],bs.inputs[i])
    pane('Microfilm',MX-4,MY,MZ,MR,MAP_SAG,m)
    # Engraved centre on reverse of glass, lies stationary over print.
    lathe('Centre wire',MY,MZ,[(6.,MX-1.2),(6.,MX-.9),(5.25,MX-.9),(5.25,MX-1.2)],'ink',64)
    for a in range(4):
        slab('Fiducial',MX-.78,MY+6.75*cos(a*pi/2),MZ+6.75*sin(a*pi/2),4.5,.62,.3,'ink',.08,a*pi/2)
    disk('Map centre',MX-1.05,MY,MZ,.95,.4,'ink',20)


# ---- Chassis and clamping hardware ------------------------------------------

class Metalwork:
    """Batch pieces sharing a mechanical function, keep individual finishes."""
    def __init__(self):
        self.v=[]; self.f=[]
        self.mi=[]; self.sm=[]; self.slots=[]
    def polygon(self,indices,m,sm=False):
        self.f.append(tuple(indices))
        if m not in self.slots: self.slots.append(m)
        self.mi.append(self.slots.index(m))
        self.sm.append(sm)
    def patch(self,points,m,sm=False):
        j=len(self.v)
        self.v.extend(points)
        self.polygon(range(j,len(self.v)),m,sm)
    def turn(self,rings,materials,sm=True,closed=True):
        """Sweep a profile through several loops of equal point count."""
        j=len(self.v)
        n=len(rings[0])
        self.v.extend(rings[0])
        for row,ring in enumerate(rings[1:]):
            self.v.extend(ring)
            m=materials[row] if isinstance(materials,list) else materials
            smooth=sm[row] if isinstance(sm,list) else sm
            for i in range(n if closed else n-1):
                b=(i+1)%n
                self.polygon((j+i,j+b,j+n+b,j+n+i),m,smooth)
            j+=n
    def turned(self,y,z,profile,m,n=36):
        self.turn([[(d,y+r*cos(tau*i/n),z+r*sin(tau*i/n)) for i in range(n)]
                   for r,d in profile],m)
    def dash(self,p,length,width,angle,m):
        x,y,z=p
        h,k=cos(angle),sin(angle)
        self.patch([(x,y+.5*(length*i*h-width*j*k),z+.5*(length*i*k+width*j*h)) for i,j in
                    ((-1,-1),(1,-1),(1,1),(-1,1))],m)
    def finish(self,tag):
        ob=solid(tag,(0,0,0),self.v,self.f,self.slots)
        ob.data.polygons.foreach_set('material_index',np.asarray(self.mi,dtype='i'))
        ob.data.polygons.foreach_set('use_smooth',np.asarray(self.sm,dtype=bool))
        return ob

def pierced_panel(small):
    """Rolled return on each side of the removable face, with a bored opening.
    Three corners on the receiver were dressed down further with a file.
    """
    _,y,z=deck(base.RADAR if small else base.MAP)
    w,h,cz=(104.,99.5,z) if small else (146.,145.,z-7)
    radii=(8.92,7.54,10.76,2.84) if small else (3.4,3.4,6.21,3.65)
    r=(RR if small else MR)+7.42
    skin='mask' if small else 'face'
    slab('Housing',10.6,y,cz,w*2+1.5,h*2+1.7,7.2,'joint',1.55)
    b=Metalwork()
    def rectangle(inset,d):
        pts=[]
        for i,rad in enumerate(radii):
            cy=y+round(1.414*cos(i*pi/2+.785))*(w-rad)
            cv=cz+round(1.414*sin(i*pi/2+.785))*(h-rad)
            p=[]
            for j in range(7):
                a=(i+j/6)*pi/2
                p.append((d,cy+(rad-inset)*cos(a),cv+(rad-inset)*sin(a)))
            pts+=p
            a=(i+1)*pi/2
            ey=y+round(1.414*cos(a+.785))*(w-radii[(i+1)%4])+(radii[(i+1)%4]-inset)*cos(a)
            ev=cz+round(1.414*sin(a+.785))*(h-radii[(i+1)%4])+(radii[(i+1)%4]-inset)*sin(a)
            for j in range(1,40):
                pts.append((d,p[-1][1]+(ey-p[-1][1])*j/40,p[-1][2]+(ev-p[-1][2])*j/40))
        return pts
    rims=[rectangle(k,d) for k,d in ((0,9.9),(0,11.58),(.12,12.24),(.43,12.62),(.82,12.89),(1.24,13.),(2.33,13.))]
    bore=[math.atan2(v-z,u-y) for _,u,v in rims[-1]]
    rims+=[[(d,y+(r+k)*cos(a),z+(r+k)*sin(a)) for a in bore] for k,d in ((.77,13.),(.31,12.97),(0,12.65),(0,10.1))]
    b.turn(rims,[skin,skin,'edge',skin,skin,skin,skin,skin,'frame','baffle'])
    # A filed corner exposes aluminium under the paint. It follows the
    # rolled edge right round the shoulder, down into the seam.
    start=0 if small else 92
    for row,materials in enumerate((
        ('frame','nickel','edge','pin','edge','frame'),
        ('nickel','edge','cut edge','edge','nickel','edge'),
        ('edge','cut edge','cut edge','nickel','cut edge','edge'),
        ('primer','edge','edge','primer','cut edge',skin),
        (skin,'primer','edge','edge','primer',skin),
        (skin,skin,skin,'nickel',skin,skin))):
        for k,m in enumerate(materials):
            if m not in b.slots: b.slots.append(m)
            b.mi[(row+1)*len(rims[0])+start+k]=b.slots.index(m)
    b.finish('Receiver mask' if small else 'Microfilm mask')
    ring(small)

def mounting():
    slab('Carrier',4.,0.,(HIGH+LOW)*.5,RIGHT-LEFT-.6,HIGH-LOW-.6,3.99,'frame',1.2)
    slab('Bridge',10.,RY,-152.1,208.3,8.5,6.3,'rack',1.35)
    for sign in (-1,1):
        slab('Slide',7.,sign*(RIGHT-9.45),-92.,16.,299.,4.,'rack',1.7)
    for small in (True,False): pierced_panel(small)
    slab('Mode panel',13.,RY,-199.5,207.,83.,10.,'keypad',2.1)
    slab('Key bank',15.,RY+24.,-218.,124.,29.,2.5,'frame',.8)

def retainer(small, y, z, r, j):
    """Two opposed spanner cuts through the high shoulder of the clamp.
    Bare metal where the tool went in and in patches along the turned edge.
    """
    # Offsets from clear radius, projection below the high point, and
    # material of the cut from the preceding course.
    profile=((9.23,12.31-j,None), (9.20,13.70-j,'frame'), (8.75,14.22-j,'frame'),
        (7.90,14.60-j,'pin'),(7.40,15.60-j,'frame'),(7.40,16.14-j,'frame'),
        (7.,16.32-j,'frame'),(6.98,16.84-j,'joint'),(7.10,17.32-j,'joint'),
        (6.98,-3.31,'frame'),(6.63,-2.46,'frame'),(6.21,-1.23,'pin'),
        (5.44,-.62,'edge'),(4.94,-.43,'cut edge'),(4.06,-.42,'edge'),
        (3.77,-.54,'pin'),(3.52,-.93,'frame'),(3.,-1.6,'frame'),
        (2.3,-1.8,'joint'),(2.18,11.75-j,'frame'))
    a0=SPANNER[0 if small else 1]
    rand=random.Random(SEED+251+int(small))
    b=Metalwork()
    angles=[tau*i/N_RETAINER for i in range(N_RETAINER)]
    def point(i,a):
        w,d,_=profile[i]
        edge=abs(sin(a))*r
        # Flat bottom with gently broken edges.
        fall=max(0.,min(1.,(3.26-edge)/1.28))
        if 9<=i<=18:
            d+=(min(d,-3.27)-d)*fall
        a+=a0
        if small and 10<=i<=16:
            for nick,tilt in KNIFE_NICKS:
                off=(a-nick)*r-(w-4.6)*tilt
                d-=max(0.,1-abs(off)/1.39)**1.4*.77
        # A buckled shoulder at 2 o'clock. The bright land never
        # changes the circular clear opening, only the turned lip.
        bend=math.exp(-((a-(1.04 if small else 2.43))/.113)**2)
        if 9<=i<=16: d-=.43*bend
        q=r+w+.136*(sin(a*3+1)+.47*cos(a*7)+.32*sin(a*13+2))-.25*bend
        return (d+j,y+q*cos(a),z+q*sin(a))
    b.turn([[point(i,a) for a in angles] for i in range(len(profile))],
           [row[2] for row in profile[1:]])
    for i,a in enumerate(angles):
        k=a+pi/N_RETAINER
        distance=abs(sin(k))*r
        if distance<4.1:
            for row in range(10,18):
                b.mi[row*N_RETAINER+i]=b.slots.index('joint' if distance<2.1 else 'pin')
            continue
        rub=.34+.33*cos(5*k+1.1)+.29*sin(11*k)+.255*sin(27*k+1.3)
        if sin(k+a0)<-.73: rub+=.13
        if distance<9.: rub+=.5
        for row in (11,12,13,14):
            chip=rub-.26*abs(row-12.7)+rand.uniform(-.12,.18)
            coating='frame' if chip<-.09 else ('pin' if chip<.16 else 'cut edge' if chip>.53 else 'edge')
            if row==13 and chip<.13: coating='joint'
            if small:
                for nick,tilt in KNIFE_NICKS:
                    off=(k+a0-nick)*r-(profile[row][0]-4.6)*tilt
                    if abs(off)<.65: coating='joint'
                    elif abs(off)<1.65: coating='cut edge'
            b.mi[row*N_RETAINER+i]=b.slots.index(coating)
    b.finish('Clamp rim')

def ring(small):
    _,y,z=deck(base.RADAR if small else base.MAP)
    radius=RR if small else MR
    # Two-piece stepped retainer. A slightly raised bright line is cut
    # through the lacquer where the locking ring has been turned.
    j=CLAMP_D[0 if small else 1]
    retainer(small,y,z,radius,j)
    # A reveal between the filter and the phosphor. At the low edge of
    # the glass it reflects a compressed sliver of the actual moving scan.
    b=Metalwork()
    b.turned(y,z,[(radius+2.75,12.7),(radius+2.78,j-.65),(radius+2.18,j-.19),
        (radius+1.29,j-.15),(radius+1.02,j-.29),(radius+.68,j-.86),
        (radius+.21,j-1.88),(radius-.10,j-3.13),(radius-.15,j-4.65),
        (radius-.19,15.4),(radius+.2,12.95)],
        ['baffle','baffle','baffle','pin','baffle','inner land','inner land',
         'inner land','inner land','baffle'],N_RADIAL)
    b.finish('Black baffle')
    # Fine turned groove catches reflections only in rake
    lathe('Spun groove',y,z,[(radius+7.1,16.48),(radius+7.29,16.65),
            (radius+7.25,16.91),(radius+7.,17.08)],'bead',N_RADIAL,wiggle=.09)
    disk('Dark well',13.33,y,z,radius+.4,3.46,'joint',N_RADIAL,.15)

def fastener_sites():
    pts=[(7.,s*265.,z) for s in (-1,1) for z in (46.,-45.,-146.,-227.)]
    pts.extend((13.,RY+s*95.,RZ+v) for s in (-1,1) for v in (91.,56.,-90.))
    pts.extend((13.,RY+s*94.,v) for s in (-1,1) for v in (-167.,-232.))
    pts.extend((13.,MY+s*136.,MZ+v) for s in (-1,1) for v in (128.,-63.,-142.))
    return pts

def service_screw(b,d,y,z,r,a,m):
    """Two cross-recess replacements. True dark socket in a turned head,
    punch mark resting in a delaminating dot of red locking paint.
    """
    rings=[]
    for rad,h in ((r,.12),(r,.74),(r-.22,1.29),(r-.62,1.76),
                  (r-.86,1.93),(.75*r,1.995)):
        rings.append([(d+h,y+rad*cos(a+i*tau/32),z+rad*sin(a+i*tau/32))
                     for i in range(32)])
    for l,t,h in ((.651,.229,2.04),(.584,.168,1.89),
                  (.456,.126,.96),(.26,.086,.29)):
        loop=[]
        for i in range(32):
            k=tau*i/32
            # One arm of the punch is radial, the rest forms a throat.
            q=(i+4)%8-4
            rad=r*min(l/max(abs(cos(tau*q/32)),.01),t/max(.01,abs(sin(tau*q/32))))
            loop.append((d+h,y+rad*cos(a+k),z+rad*sin(a+k)))
        rings.append(loop)
    b.turn(rings,['pin','edge',m,m,m,m,'bright','pin','joint'],
           [True,True,True,True,True,True,False,False,False])
    b.polygon(reversed(range(len(b.v)-32,len(b.v))),'joint')
    yy,zz=cos(a+.735),sin(a+.735)
    fleck(b,d+1.98,y+yy*(r-1.),z+zz*(r-1.),1.51,2.23,a+.74,'oxblood')
    fleck(b,d+.56,y+yy*(r+1.),z+zz*(r+1.),2.22,1.66,a+.72,'lacquer')


def fasteners():
    """Captive fasteners with struck slots, burrs and real recessed washers."""
    pts=fastener_sites()
    assert len(pts)==N_FASTENERS
    b=Metalwork()
    for j,(d,y,z) in enumerate(pts):
        worn=j in WORN
        a=rnd.uniform(0,pi)
        big=j>=8 and j%3==0
        r=(4.65 if big else 3.75)+rnd.uniform(-.16,.16)
        nickel='switch chrome' if worn else rnd.choice(['pin','nickel','pin'])
        if j in (11,15,16,20):
            nickel='edge'
        k=rnd.uniform(.45,.79)
        b.turned(y,z,[(r+1.66,d-.26),(r+1.62,d+.14),(r+1.37,d+.46),
                     (r+.55,d+.5),(r+.17,d+.32),(r+.13,d+.13),(r-.4,d+.13)],
                 ['frame','edge','pin','joint','joint','joint'],24)
        # recessed floor behind the strike
        b.patch([(d+.11,y+(r+.3)*cos(tau*i/24),z+(r+.3)*sin(tau*i/24)) for i in range(24)],'joint')
        if j in (9,21):
            service_screw(b,d,y,z,r,a,'switch chrome' if j==9 else 'bright')
            continue
        for side in (0,pi):
            head=[]
            for idx,(radius,h,extra) in enumerate(((r,d+.10,0),(r,d+k,0),(r-.18,d+k+.4,.02),
                           (r-.55,d+k+.69,.12),(r-.87,d+k+.82,.22),(r-1.45,d+k+.92,.26))):
                half=(.89 if worn else .485)+extra
                start=math.asin(half/radius)
                curve=[]
                for i in range(15):
                    t=a+side+start+(pi-2*start)*i/14
                    burr=rnd.uniform(-.39,.36) if worn and i in (0,14) and idx>2 else 0
                    curve.append((h+burr*.6,y+(radius+burr)*cos(t),z+(radius+burr)*sin(t)))
                # close each semicircle along the screwdriver cut
                for s in (1,0,-1):
                    x0=(curve[-1][1]+curve[0][1])/2
                    z0=(curve[-1][2]+curve[0][2])/2
                    offset=(rnd.uniform(.05,.43) if worn and idx>2 else 0)*(-1 if side else 1)
                    curve.append((h,x0-s*.47*radius*cos(a+side)-offset*sin(a),z0-s*.47*radius*sin(a+side)+offset*cos(a)))
                head.append(curve)
            b.turn(head,['pin',nickel,'steel' if worn else nickel,nickel,nickel])
            if worn:
                # Peened crowns and the tool's bright scallop along one lip.
                if 'cut edge' not in b.slots: b.slots.append('cut edge')
                for i in (14,15,17,32,33):
                    b.mi[i%18-18*(1+i//18)]=b.slots.index('cut edge')
            b.polygon(range(len(b.v)-len(head[-1]),len(b.v)),nickel)
        if j in (10,13,22):
            b.dash((d+.53,y+cos(a+.84)*(r+1.),z+sin(a+.84)*(r+1.)),1.36,1.3,a+.84,'lacquer')
    b.finish('Captive screws')


# ---- Controls and markings --------------------------------------------------

def lettering(tag,x,y,z,body,size,m='type',roll=0):
    f=bpy.data.curves.new(P+'letter','FONT')
    f.body=body
    f.resolution_u=3
    f.size=size*.001
    f.align_x=f.align_y='CENTER'
    o=link(tag,f,(x,y,z),[m])
    o.rotation_euler=(Matrix.Rotation(roll,3,'X')@Matrix(((0,0,1),(1,0,0),(0,1,0)))).to_euler()
    return o

def recent_bush(b,y,z,r):
    """A new, larger cadmium-plated bush over a brown fibre washer.
    Six shallow flats, edge chamfers and a thin keyed tab underneath.
    """
    rows=[]
    for radius,h,blend in ((15.04,12.9,0),(15.,13.44,0),(14.57,13.81,0),
        (13.95,13.85,.36),(14.94,14.25,1),(14.94,16.98,1),(14.29,17.38,.9),
        (12.77,17.89,.1),(12.35,18.,0),(11.69,18.,0),(11.4,17.74,0),
        (11.21,17.15,0),(r-.63,17.,0),(r-.91,15.22,0)):
        pts=[]
        for i in range(72):
            a=i*tau/72+.359
            da=((i+6)%12-6)*tau/72
            k=radius*(1.-blend*(1.-cos(pi/6)/cos(da)))
            pts.append((h,y+k*cos(a),z+k*sin(a)))
        rows.append(pts)
    metals=['felt','primer','baffle','edge','switch chrome','nickel','bright',
            'cut edge','bright','nickel','baffle','nickel','joint']
    b.turn(rows,metals,[i not in (3,4,5) for i in range(len(metals))])
    b.dash((13.9,y+11.8,z+8.1),4.27,3.12,.62,'bead')
    # Lock lacquer cracks across the outer flat.
    fleck(b,17.95,y+10.91,z+6.73,3.18,2.8,.68,'lacquer')


def head_inlay(tag,y,z,r,h,roll,variant,nickel):
    """The plastic index follows the two small steps cut into the cap.
    Entry end of the 3rd control has become ochre with age.
    """
    if variant is None:
        slab(tag+' inlay',h-.06,y-r*.435*sin(roll),z+r*.435*cos(roll),1.63,r*.78,1.42,
             'beech' if nickel else 'screen',.25,roll)
        return
    b=Metalwork()
    w=(1.93,1.36,2.17,1.72)[variant]
    v0=(.81,1.12,1.18,2.44)[variant]
    # Shallow trough leading from the round field over the shoulder.
    edges=[(v0,.14,.56),(v0+.5,.09,.98),(r-5.33,.17,1.),(r-4.53,.222,1.),
           (r-4.,.376,1.),(r-3.82,.47,1.),(r-3.48,.98,1.),(r-3.13,.97,1.),
           (r-2.88,.57,1.),(r-2.27,.52,1.),(r-1.71,.636,.98),(r-.95,1.18,.87),
           (r-.44,2.37,.585)]
    color=('screen','ivory','beech','screen')[variant]
    strips=[]
    for u,drop,k in edges:
        pts=[]
        for s,dx in ((-.54,-.14),(-.41,.04),(.41,.04),(.54,-.14)):
            right=s*w*k
            pts.append((h-drop+dx,y+right*cos(roll)-u*sin(roll),z+u*cos(roll)+right*sin(roll)))
        strips.append(pts)
    b.turn(strips,color,True,False)
    if variant==3:
        b.turned(y,z,[(2.,h-.21),(1.9,h+.08),(1.64,h+.29),(1.26,h+.5),
                       (.18,h+.51)],['joint','bead','pin','pin'],24)
        b.dash((h+.54,y,z),2.44,.59,-.72,'baffle')
    b.finish(tag+' inlay')


def dial(y,z,r,roll,tag,new=False,*,flutes=16,nickel=False,depth=None,variant=None):
    """Moulded flutes roll away to polished lips, inset round face & pin."""
    h=31.+r*.68 if depth is None else depth
    material='nickel' if nickel else 'grain'
    shiny='steel' if nickel else 'rubbed rubber'
    b=Metalwork()
    collar='nickel' if tag=='Mode' else 'steel'
    if new:
        recent_bush(b,y,z,r)
    else:
        b.turned(y,z,[(r+3.8,12.6),(r+3.6,13.33),(r+3.1,13.68),(r+2.6,13.7),
                      (r+2.48,14.12),(r+2.32,15.9),(r+1.8,16.6),(r+1.2,16.7),
                      (r+.98,16.57),(r-.41,16.5),(r-.54,15.9),(r-.8,15.36)],
                 ['baffle','pin','joint',collar,collar,collar,'switch chrome',collar,collar,'pin','joint'],56)
    b.turned(y,z,[(r-.81,15.29),(r-.8,17.),(r-.2,17.65),(r+.13,18.4),
                  (r+.08,19.),(r-.3,19.66),(r-1.,19.86)],'baffle',52)
    b.finish(tag+' gland')
    if tag=='Mode':
        return mode_handle(y,z,r,roll,h)
    # The bottom rim keeps the fingers just clear of the seal underneath.
    rings=[(r-.9,19.12),(r,20.12,.25),(r+.31,21.,.59),
           (r-.22,h-5,.80),(r-.51,h-2.7,.74),
           (r-1.,h-1.46,.51),(r-1.71,h-.79,.21),
           (r-2.27,h-.60),(r-2.88,h-.64),(r-3.06,h-.91),
           (r-3.19,h-1.06),(r-3.48,h-1.09),(r-3.82,h-.55),(r-4.,h-.41),
           (r-4.53,h-.28),(r-5.21,h-.23),(0,h-.12)]
    if variant is not None:
        material=('grain','phenolic','grain','french black')[variant]
        shiny=('rubbed rubber','agate','polish','french black')[variant]
        amp=(.98,.655,1.17,1.186)[variant]
        rings=[(q[0],q[1],q[2]*amp) if len(q)==3 else q for q in rings]
    n=flutes*8
    o=lathe(tag,y,z,rings,[material,shiny,'baffle','worn crest','knurl recess',
        'tarnished rib','pin'],n,edge=flutes,roll=roll,wiggle=.041)
    wear=random.Random(round(3118*y))
    # Polish length follows the ridge of the casting. Leave alternate
    # valleys practically black. One wedge of the most used rim has gone
    # through its black enamel to the underlying zinc alloy.
    ridge=[wear.uniform(.34,1.22) for _ in range(flutes)]
    indices=[]
    for i in range(len(rings)-1):
        for j in range(n):
            mt=1 if 4<=i<=6 or i>=13 else 0
            if 8<=i<11: mt=2
            if 1<=i<=6:
                face=((j+4)//8)%flutes
                a=(j+.5)*tau/n+roll
                raked=ridge[face]+.26*sin(3*a)+.16*sin(7*a-.67)
                crest=(j+4)%8-4
                if -2<=crest<2:
                    mt=1 if raked<.71 else 3
                    if raked>1.04 and 2<=i<=5 and -1<=crest<1: mt=5
                    if 3<=i<=5 and variant==0 and face in (4,5,6) and crest==0: mt=6
                elif i<5: mt=4
                if nickel: mt=1 if -2<=crest<2 else 0
            if i in (6,7,8) and variant==3 and (j+6)%9<6: mt=5
            indices.append(mt)
    o.data.polygons.foreach_set('material_index',np.array(indices,dtype='i'))
    # Flush line in the rubber (the transport has a separate bar).
    if tag!='Map transport':
        head_inlay(tag,y,z,r,h,roll,variant,nickel)
    return h

def mode_handle(y,z,r,roll,h):
    """Moulded pointer with a broad heel and a ridge along the nose.
    The white index follows the sloping front of the grip to the tip.
    """
    lathe('Mode skirt',y,z,[(r-.93,19.04),(r+.63,19.75),(r+.74,20.49),
        (r+.44,21.72),(r-.39,22.4),(r-2.,22.95),(0,22.97)],'phenolic',68)
    # A section across the grip. Width, depth and top radius vary from
    # heel to nose. Build the rolling shoulder before rounding the ridge.
    sections=((-11.,.54,h-5.),(-10.48,3.,h-2.9),(-9.32,5.3,h-1.31),
        (-7.1,7.03,h-.37),(-4.3,7.93,h+.36),(-1.13,7.67,h+.74),
        (1.36,7.,h+.67),(4.1,5.78,h+.32),(7.13,4.55,h-.37),
        (10.42,3.1,h-1.82),(12.85,2.4,h-2.98),(13.85,1.56,h-4.32),
        (14.18,.45,h-5.17))
    b=Metalwork()
    # Trace each shoulder and reverse the winding for the outward normals.
    def side(v,w,top):
        lo=21.46+max(0,v-8)*.26
        return [(d,zp,v) for d,zp in ((lo+.55,w*.93),(lo+1.91,w),
              (top-3.18,w*.93),(top-1.43,w*.804),(top-.66,w*.64),
              (top-.21,w*.44),(top,w*.23),(top,-w*.23),(top-.25,-w*.46),
              (top-.6,-w*.64),(top-1.32,-w*.811),(top-3.06,-w*.94),
              (lo+1.35,-w),(lo+.21,-w*.91),(lo,-w*.6),(lo,w*.61))]
    loops=[side(*q)[::-1] for q in sections]
    b.turn(loops,'phenolic')
    n=len(loops[0])
    b.polygon(reversed(range(n)),'phenolic')
    b.polygon(range(len(b.v)-n,len(b.v)),'phenolic')
    # The ivory inlay tapers over the nose.
    ruled=[[(top+.04,-w*.202,v),(top+.04,w*.201,v)]
           for v,w,top in sections[5:-1]]
    b.turn(ruled,'screen',False,False)
    grip=b.finish('Mode')
    grip.location=world(0,y,z)
    grip.rotation_euler.x=roll
    return h

def graduation(b,y,z,r,start,stop,count):
    # Silkscreen broken at the detents
    for j in range(count):
        a=start+(stop-start)*j/(count-1)
        major=j in (0,count//2,count-1)
        length=(3.53 if major else 1.91) * (.98+.07*rnd.random())
        rho=r+.41*length
        u,v=y+rho*cos(a),z+rho*sin(a)
        b.dash((13.05,u,v),length,.93 if major else .59,a,'type' if major else 'screen')
        if j==count-1: continue
        pts=[[(13.043,y+k*cos(t),z+k*sin(t)) for t in (a+.019,(a+(stop-start)/(count-1)-.021))]
              for k in (r-.25,r-.74)]
        b.turn(pts,'screen',False,False)

def plate_controls():
    b=Metalwork()
    for i,(u,v,a) in enumerate(RADAR_KNOBS):
        y,z=RY+u,RZ+v
        dial(y,z,KNOB_RADII[i],a,'Receiver control',i==3,flutes=KNOB_FLUTES[i],
             depth=(35.3,35.94,32.02,30.88)[i],variant=i)
        # room for the legend toward the lens
        s=1 if u<0 else -1
        label_z=z+(2.35 if i<2 else -2.5)
        lean=(.031,-.024,-.012,.048)[i]
        slab('Legend strip',13.68,y+s*26.2,label_z,19.6,7.7,1.,'frame',.32,lean)
        lettering('Function',13.72,y+s*26.2,label_z,LEGENDS[i],5.06,roll=lean)
        start,stop=((.52,2.63),(.59,2.62),(3.98,5.96),(3.4,5.27))[i]
        graduation(b,y,z,16.47 if i<2 else 17.52,start,stop,9)
    # Replacement glass filter ID beneath a tapered aluminium clip
    slab('Filter plate',14.,RY,40.8,19.,17.,1.5,'frame',.52)
    slab('Filter',15.,RY,40.8,15.6,14.,1.3,'ivory',.44)
    slab('Filter clip',15.68,RY,46.8,17.5,2.32,1.08,'edge',.29)
    lettering('Filter type',15.06,RY,40.3,'WX',6.5,'ink')
    b.finish('Gain and site graduations')

def push_key(j,key,y,z,d,roll):
    """Two-shot moulding with a foot, a parting line, and a slight
    thumb dish. The numeral is in the flat centre of the depression.
    """
    w,h=((8.54,9.11),(9.,9.38),(8.98,9.29),(9.03,9.17),(8.85,9.06))[j]
    rad=(2.12,2.84,2.17,2.4,1.87)[j]
    used=j in (1,2,3)
    dip=(.52,.77,.89,.82,.47)[j]
    def profile(k,t,a):
        ring=[]
        for i in range(4):
            angle=i*pi/2
            c=cos(angle+pi/4)>0
            q=sin(angle+pi/4)>0
            for j in range(8):
                b=angle+j*pi/14
                ring.append((t,((w-k-a)*(1 if c else -1)+a*cos(b)),
                             ((h-k-a)*(1 if q else -1)+a*sin(b))))
        return ring
    crown=key+' cap'
    b=Metalwork()
    # Skirt inside the rail, rounded shoulder over an oxidised seam.
    edge='cellulose' if j==1 else 'casein rim'
    rings=[(.71,16.5-d,rad),(.67,-3.36,rad),(.25,-3.31,rad),
           (.16,-3.,rad),(.18,-2.96,rad),(.30,-2.77,rad),(.09,-2.6,rad),
           (.0,-2.43,rad),(.025,-1.29,rad),(.22,-.68,rad-.14),(.62,-.19,rad-.36),
           (1.07,.008,rad-.48),(1.69,-.035,rad-.64),(2.49,-.25*dip,1.45),
           (3.21,-.82*dip,1.19),(3.79,-dip,.96)]
    shades=['felt','bead',edge,'stamped',edge,edge,crown,crown,crown,
            crown,crown,crown,crown,crown,crown]
    geometry=[profile(*row) for row in rings]
    b.turn(geometry,shades)
    b.polygon(range(len(b.v)-32,len(b.v)),crown,False)
    if used:
        b.slots.append('scored ivory')
        for row in (9,10,11):
            for l in range(3*j,3*j+5):
                if (l+j+row)%3: b.mi[row*32+l]=len(b.slots)-1
    ob=b.finish('Range key')
    ob.location=world(d,y,z)
    ob.rotation_euler.x=roll
    lettering('Nautical miles',d-dip+.058,y+.11*cos(j*1.3),z+(.1 if j!=4 else -.13),key,
              6.91 if j!=4 else 6.59,'stamped' if j in (0,2) else 'ink',roll)


def selector_bank():
    for j,key in enumerate(KEYS):
        y=RY-22.+j*23.+(.17,-.24,.27,.43,-.17)[j]
        z=-218.22+(.33,-.26,.09,-.28,.36)[j]
        # The depressed key sits inside the throat of the guide. The
        # other four show the darker moulded skirt above the key face.
        d=20.42 if j==3 else (29.41,31.07,30.6,0.,30.76)[j]
        slab('Recess',16.,y,z,22.,24.,1.5,'joint',.6)
        slab('Range plunger',17.13,y,z,15.5,16.1,2.,'polish',.65)
        # Darker supporting stock and a lighter rounded, replaceable cap
        push_key(j,key,y,z,d,(.015,-.043,.006,.026,-.029)[j])
    dial(RY-62.,MODE_Z,12.7,MODE_ROLL,'Mode',depth=35.35)
    b=Metalwork()
    graduation(b,RY-62.,MODE_Z,19.25,*MODE_STOPS)
    b.finish('Mode detents')
    # Bluing rubbed through on the pressed guide. Hollow rivets at
    # both ends hold the two rails to the black fibre end cheeks.
    slab('Key bank upper guide',22.53,RY+24.,-204.49,120.,2.78,8.38,'pin',.86)
    slab('Key bank lower guide',22.,RY+24.,-231.6,120.,2.62,7.54,'frame',.71)
    b=Metalwork()
    for j in range(4):
        y=RY-10.5+j*23.
        slab('Key separator',21.64,y,-218.,1.75,24.52,7.,'baffle',.53)
        if j in (0,2,3):
            slab('Spring leaf',21.98,y,-218.64,1.35,13.75,.68,'nickel' if j==2 else 'pin',.27)
    for sign in (-1,1):
        y=RY+24.+sign*59.02
        slab('Guide cheek',23.21,y,-218.,4.95,29.57,8.82,'grain',1.17)
        for z in (-207.82,-228.34):
            b.turned(y,z,[(2.08,23.),(1.93,23.62),(1.45,23.96),(.89,23.91),
                (.67,23.5),(.58,23.22),(.01,23.22)],
                ['pin','nickel','edge','bead','baffle','joint'],22)
    tool=random.Random(SEED+118)
    for centre,extent in ((-27,6),(24,8.7),(45,3.6)):
        for i in range(9):
            b.dash((22.56+.006*i,RY+24+tool.gauss(centre,extent),-204.43+tool.uniform(-.41,.35)),
                   tool.uniform(.71,4.15),tool.uniform(.18,.52),tool.uniform(-.13,.13),
                   tool.choice(('frame','cut edge','edge','bead')))
    b.finish('Guide rivets and rubs')
    range_card()

def range_card():
    """Paper from a narrow label roll. Torn ends, lifted edge and an old
    adhesive stain along the underside. Ink stays on the fully bonded area."""
    y,z=RY+22.84,-196.62
    state=random.Random(SEED+20)
    a=.0541
    h,k=cos(a),sin(a)
    v=[]; f=[]
    cols=[-52.,-51.45,-50.2,-49.,-47.,-45.,-43.,-42.]+[i*2. for i in range(-20,21)]+[42.,44.,46.,48.,49.,50.,51.,51.77]
    rows=14
    for col,u in enumerate(cols):
        for j in range(rows):
            b=j/(rows-1)
            x=13.29
            # One detached corner curls away from its old varnish.
            lift=max(0.,(b-1.+(1-(u+52.)/7.4))*.99)
            x+=2.89*lift**2+.087*math.sin(u*2.+b)*lift
            x+=.27*math.sin(u*1.43+b)*math.exp(-((u-49.)/4.27)**2)
            x+=.12*(2*b-1)**8
            yc=u+(state.uniform(-.77,.67) if col==0 else state.uniform(-.42,.15) if col==len(cols)-1 else 0)
            yc+=lift*lift*1.47+abs(u)*.006*(b-.5)
            zc=(b-.5)*7.47+state.uniform(-.16,.12)-1.22*lift*lift+.13*math.sin(u*.22)
            v.append((x,yc*h-zc*k,yc*k+zc*h))
            if col and j:
                t=len(v)-1
                f.append((t-rows-1,t-1,t,t-rows))
    ob=solid('Range card',(0,y,z),v,f,'paper',smooth=True)
    rim=ob.modifiers.new('Stock','SOLIDIFY')
    rim.thickness=.00017
    # glue has darkened at the edges where it can see the light
    b=Metalwork()
    b.dash((13.07,y-.39,z-.37),105.4,7.96,a-.0051,'adhesive')
    b.dash((13.111,y-47,z-2.38),10.72,7.96,a+.103,'adhesive')
    # Narrow fibres and flakes just where the old edge has come up.
    for i in range(17):
        s=state.uniform(-51.26,-39.36)
        fleck(b,13.135,y+s,z+3.91+s*k+state.uniform(-.62,.45),
              state.uniform(.31,2.93),state.uniform(.37,.94),state.uniform(-.54,.18),
              state.choice(('lint','adhesive','felt')))
    b.finish('Dried glue')
    lettering('Legend',13.36,y-.91,z-.032,'D I S T A N C E     N M',5.56,'ink',a-.004)
    # Mottled shellac stain mostly at the torn ends, fading toward the type.
    t=mat['paper'].node_tree
    p=craft.principled(mat['paper'])
    tc=node(t,'TexCoord').outputs['Generated']
    u=node(t,'SeparateXYZ',tc).outputs[1]
    n=node(t,'TexNoise',tc)
    n.inputs['Scale'].default_value=13.
    n.inputs['Detail'].default_value=3.
    x=mathnode(t,'ABSOLUTE',mathnode(t,'SUBTRACT',u,.5))
    age=mathnode(t,'ADD',x,mathnode(t,'MULTIPLY',n.outputs[0],.226))
    age=mathnode(t,'MULTIPLY',mathnode(t,'SUBTRACT',age,.447),4.2,clamp=True)
    src=p.inputs['Base Color']
    original=src.links[0].from_socket if src.is_linked else tuple(src.default_value)
    toned=node(t,'MixRGB',age,original,(.227,.136,.067,1))
    t.links.new(toned.outputs[0],src)

def toggles():
    for i,(y,z,a) in enumerate(TOGGLES):
        disk('Ring',16.,y,z,6.8,3.3,'pin',32)
        nut=disk('Bush',18.,y,z,5.84,2.6,'switch chrome',6)
        nut.rotation_euler.x=(.41,.08,-.22)[i]
        for face in nut.data.polygons[:6]:
            face.use_smooth=False
        disk('Socket',19.,y,z,3.54,2.,'joint',24)
        stick=lathe('Bat',y,z,[(2.91,0),(2.97,1.4),(2.23,3.3),(1.8,4.2),(1.66,5.06),
                    (1.8,6.64),(2.75,15.45),(2.77,17.2),(2.58,18.27),(2.23,18.81),(1.63,19.04),(0,19.18)],
                    'switch chrome',28)
        stick.location=world(17.3,y,z)
        stick.rotation_euler.y=a
        stick.rotation_euler.z=(.029,-.016,.023)[i]
        # Dark, oxidised lever neck and a warm replacement toggle.
        stick.data.materials.append(mat['pin'])
        stick.data.materials.append(mat['nickel'])
        stick.data.materials.append(mat['bright'])
        for poly in stick.data.polygons:
            row=poly.index//28
            poly.material_index=1 if row in (1,2,3) else (2 if row in (0,4,5) else (3 if i==2 else 0))
        lettering('Lever ident',13.045,y-(11.75 if i==0 else 0),z-(11.55 if i==0 else 12.5),('M/A','STAB','REP')[i],5.46)
    for j,y in enumerate((RY+19,RY+55)):
        guarded_contact(y,j)
        lettering('Check',13.044,y,-188.,('TEST','EFF')[j],5.26)

def guarded_contact(y,j):
    """Push contacts behind a rolled nickel shroud, with a dark split
    between the plunger and its sleeve."""
    z=-174.1
    b=Metalwork()
    b.turned(y,z,[(8.69,12.7),(8.64,13.73),(8.,14.45),(7.58,14.55),(7.22,14.6),
         (7.16,15.13),(7.58,16.09),(7.45,19.04),(7.31,20.),(6.93,20.74),
         (6.19,21.1),(5.73,21.12),(5.32,20.74),(5.29,15.12),(4.68,14.78)],
        ['pin','edge','pin','joint','baffle','steel','nickel','edge',
         'switch chrome','steel','pin','pin','joint','joint'],48)
    b.finish('Test surround')
    d=21.54 if j else 22.32
    lathe('Press test',y,z,[(4.72,14.28),(4.83,d-1.65),(4.75,d-1.),
        (4.37,d-.45),(3.8,d-.2),(2.69,d-.031),(1.27,d),(0,d)],
        'oxblood' if j else 'phenolic',48)
    slab('Push index',d+.08,y,z+1.14,4.82,1.38,1.,'ivory',.19,.058 if j else -.017)

def key_resin():
    """Thermoset key caps, darker in the crease and polished at the middle.
    One older cap has discoloured, the centre two see more use.
    """
    for j,(key,col) in enumerate(zip(KEYS,TINTS)):
        cap=paint(key+' cap',col,.36,.0)
        t=cap.node_tree
        p=craft.principled(cap)
        p.inputs['Coat Weight'].default_value=.26
        p.inputs['Coat Roughness'].default_value=.207
        pos=node(t,'TexCoord').outputs['Generated']
        xyz=node(t,'SeparateXYZ',pos)
        uv=node(t,'CombineXYZ',xyz.outputs[1],xyz.outputs[2],.5)
        dist=node(t,'VectorMath',uv.outputs[0],(.465+.04*sin(j),.526-.025*j,.5))
        dist.operation='DISTANCE'
        n=node(t,'TexNoise',pos)
        n.inputs['Scale'].default_value=8.
        n.inputs['Detail'].default_value=4.
        n.inputs['Roughness'].default_value=.69
        def op(key,*x): return mathnode(t,key,*x)
        grit=op('MULTIPLY',op('SUBTRACT',n.outputs[0],.5),.31)
        d=op('ADD',dist.outputs['Value'],grit)
        edge=mathnode(t,'MULTIPLY',op('SUBTRACT',d,.335),1.95,clamp=True)
        stain=node(t,'MixRGB',edge,(*col,1.),(.176,.119,.067,1.))
        t.links.new(stain.outputs[0],p.inputs['Base Color'])
        rough=op('ADD',.225 if j in (1,2,3) else .28,op('MULTIPLY',d,.401))
        t.links.new(rough,p.inputs['Roughness'])
        bump=node(t,'Bump')
        bump.inputs['Strength'].default_value=.64
        bump.inputs['Distance'].default_value=.000046
        t.links.new(n.outputs[0],bump.inputs['Height'])
        t.links.new(bump.outputs[0],p.inputs['Normal'])

def status_windows():
    """Two pairs of dark filament indicators, each in an inset black carrier.
    Raised lens ridges over a coloured diffuser. The visible lamps are OFF.
    """
    b=Metalwork()
    for side in (-1,1):
        y,z=MY+side*113,MZ+110.
        slab('Status gasket',14.65,y,z,32.3,29.95,2.0,'frame',1.13)
        slab('Status bank',17.,y,z,30.7,28.8,3.,'baffle',1.55)
        for sign in (-1,1):
            k=z+sign*6.43
            tint='ruby' if side<0 else ('jade' if sign>0 else 'bluegrey')
            slab('Lamp seat',17.52,y,k,27.42,11.96,1.12,'joint',.45)
            # Concave silver cup and the milky end of the miniature bulb.
            b.turned(y,k,[(4.7,17.),(4.55,18.08),(4.,18.31),(2.86,17.93),(1.7,17.81)],
                     ['pin','bead','edge','nickel'],32)
            disk('Indicator bulb',18.54,y,k,2.76,1.12,'ivory',28,.51)
            slab('Tell-tale',20.32,y,k,26.,10.91,1.6,tint,.65)
            for j in range(-(N_LENS_RIBS//2),N_LENS_RIBS//2+1):
                v=k+j*1.56
                sections=[[(20.18,y+dy,v-.56),(20.63,y+dy,v-.05),
                           (20.69,y+dy,v+.072),(20.26,y+dy,v+.56)]
                          for dy in (11.46,-11.46)]
                b.turn(sections,tint,False,False)
            # spring-wire clips catch a thin glint at either end
            for s in (-1,1):
                yp=y+s*12.66
                slab('Lens crimp',20.56,yp,k,.85,6.92,3.76,'pin',.27)
    b.finish('Indicator cups and prisms')
    for tag in ('ruby','jade','bluegrey'):
        m=mat[tag]
        t=m.node_tree
        bs=craft.principled(m)
        bs.inputs['Coat Weight'].default_value=.29
        bs.inputs['Coat Roughness'].default_value=.195
        tint=(.9,.23,.14,1.) if tag=='ruby' else (.173,.664,.59,1.) if tag=='jade' else (.107,.284,.646,1.)
        tr=node(t,'BsdfTransparent',tint)
        mix=node(t,'MixShader',.33,bs.outputs[0],tr.outputs[0])
        t.links.new(mix.outputs[0],t.nodes.get('Material Output').inputs[0])

def map_controls():
    status_windows()
    b=Metalwork()
    (u,v,r,roll),(x,z,rt,at)=MAP_KNOBS
    dial(MY+u,MZ+v,r,roll,'Map focus',flutes=18,nickel=True,depth=31.75)
    end=dial(MY+x,MZ+z,rt,at,'Map transport',flutes=20,depth=39.)
    slab('Map bar',end+7.,MY+x,MZ+z,37.,8.1,10.,'polish',2.,-.09)
    slab('Map witness',end+7.1,MY+x,MZ+z,29.,1.63,.76,'screen',.26,-.09)
    graduation(b,MY+u,MZ+v,15.,pi*.35,pi*1.56,9)
    graduation(b,MY+x,MZ+z,23.7,-.49,1.41,7)
    b.finish('Film advance scale')


# ---- Surface history --------------------------------------------------------

def mask_finish(which):
    """Baked enamel wear maps in panel millimetres. Each fitting shadows
    and protects the paint immediately under it. Between those zones the
    hand and the mechanic's tool move in different arcs.
    """
    radar=which=='receiver'
    selector=which=='selector'
    if radar:
        w,h,y,z=208.,199.,RY,RZ
        knobs=[(a,b,r) for (a,b,_),r in zip(RADAR_KNOBS,KNOB_RADII)]
        metal='mask'
    elif selector:
        w,h,y,z=207.,83.,RY,-199.5
        knobs=[(-62.,MODE_Z-z,12.7)]+[(u-y,v-z,4.6) for u,v,a in TOGGLES]
        metal='keypad'
    else:
        w,h,y,z=292.,290.,MY,MZ-7
        knobs=[(a,b+7.,r) for a,b,r,_ in MAP_KNOBS]
        metal='face'
    nx,ny=round(w*2.75),round(h*2.75)
    rng=np.random.default_rng(SEED+nx+ny)
    u,v=np.meshgrid((np.arange(nx,dtype='f')+.5)*w/nx-w*.5,
                    (np.arange(ny,dtype='f')+.5)*h/ny-h*.5)
    def noise(n):
        return mottled(nx,rng,n)[:ny]
    grit=noise(round(nx*.82))
    pattern=noise(80)
    grain=.22*grit+.41*pattern+.31*noise(34)
    edge=np.minimum(w*.5-np.abs(u),h*.5-np.abs(v))
    bare=soft((.9-edge)*1.9+.72*pattern+.76*grit-1.41)*soft(.35+noise(25))
    dirt=.35*gauss((edge-1.94)/1.76)*soft(.48-.53*grain)
    buff=gauss((edge-1.2)/2)*.27
    scratch=np.zeros_like(grit)
    if not selector:
        lip=np.hypot(u,v- (0 if radar else 7))-(RR if radar else MR)-8.72
        dirt+=gauss((lip-.25)/2.22)*(.55+.24*pattern)
        buff+=gauss((lip-4.85)/2.1)*(.16+.11*grain)
    else:
        # Dark fur at lower step of the latching pushbutton bank.
        dirt+=soft((21-v)/43)*gauss((u-25)/52)*.43
        dirt+=gauss((v+33)/2.8)*gauss((u-24)/61)*.39
    for k,(a,b,r) in enumerate(knobs):
        radius=np.hypot(u-a,v-b)
        collar=radius-r-3.25
        ang=np.arctan2(v-b,u-a)
        dirt+=.65*gauss(collar/1.84)
        wd=3.8 if not selector else 2.08
        contact=gauss((collar-wd)/(wd*1.35))*(.74+.21*pattern)
        buff+=contact
        dirt+=contact*(.41+.38*np.sin(ang*2+k))
        for i in range(6):
            da=rng.uniform(0,tau)
            taper=gauss((1-np.cos(ang-da))/.135)
            arc=gauss((collar-rng.uniform(0,6)+.7*np.sin(ang-da))/rng.uniform(.17,.46))
            scratch+=arc*taper
        bare+=gauss((collar-.63)/1.35)*soft(.943*grit+.75*grain-1.22)*soft(.55+.63*np.sin(ang*3+k))
    if not selector:
        # Elongated spall left by an earlier fitting on one edge only.
        if radar:
            chip=gauss((u-84)/11)*gauss((v-97.34)/1.28)
            chip+=gauss((u+101.67)/1.32)*gauss((v+77.4)/6.34)
        else:
            chip=gauss((u+119)/9.26)*gauss((v+142.6)/1.56)
            chip+=gauss((u-143.)/1.59)*gauss((v+86.1)/3.7)
        chip=soft(chip*1.62-.35+.114*grit+.134*pattern)
        bare+=chip
        dirt+=.32*chip
    for d,sy,sz in fastener_sites():
        a,b=sy-y,sz-z
        if abs(a)>w/2 or abs(b)>h/2: continue
        distance=np.hypot(u-a,v-b)-5.2
        dirt+=gauss((distance-.35)/1.75)*(.68+grain*.25)
        bare+=gauss((distance-1.08)/1.35)*soft(.86*grit+.54*pattern-.86)
    for i in range(16):
        a,b=rng.uniform(0,tau),rng.uniform(2.1,6.9)
        dx,dy=u-rng.uniform(-w/2,w/2),v-rng.uniform(-h/2,h/2)
        scratch+=gauss((dx*cos(a)+dy*sin(a))/b)*gauss((dy*cos(a)-dx*sin(a))/rng.uniform(.1,.41))
    bare=sat(bare+scratch*(.6+.4*grit))
    tone=np.clip((1-.47*dirt-.18*buff+.078*grain+.057*grit+.024*noise(11)),.32,1.32)
    rough=np.clip(.452+.08*grain+.04*grit+.065*dirt-.21*buff-.14*bare,.165,.68)
    data=packed(which+' surface',tone,rough,bare)
    m=mat[metal]
    t=m.node_tree
    p=craft.principled(m)
    xyz=node(t,'SeparateXYZ',node(t,'TexCoord').outputs['Generated'])
    coords=node(t,'CombineXYZ',xyz.outputs[1],xyz.outputs[2],0.)
    variation,gloss,worn=sample(t,data,coords.outputs[0])
    base_rgb=(*m.diffuse_color[:3],1.)
    mult=node(t,'VectorMath',base_rgb[:3],variation)
    mult.operation='MULTIPLY'
    surface=node(t,'MixRGB',worn,mult.outputs[0],(.464,.415,.312,1))
    t.links.new(surface.outputs[0],p.inputs['Base Color'])
    t.links.new(gloss,p.inputs['Roughness'])
    spec=mathnode(t,'ADD',.079,mathnode(t,'MULTIPLY',worn,.63))
    t.links.new(spec,p.inputs['Metallic'])
    # very low orange peel of the sprayed coating
    height=mathnode(t,'ADD',variation,mathnode(t,'MULTIPLY',worn,-.53))
    bump=node(t,'Bump')
    bump.inputs['Strength'].default_value=.56
    bump.inputs['Distance'].default_value=.000083
    t.links.new(height,bump.inputs['Height'])
    t.links.new(bump.outputs[0],p.inputs['Normal'])

def fleck(b,x,y,z,length,width,a,m):
    """Tapered irregular stroke for enamel breaks, scuffs and dust fibres."""
    h,k=cos(a),sin(a)
    points=[]
    for i,j in ((-.6,-.09),(-.22,-.46),(.42,-.28),(.49,-.05),(.31,.23),(-.23,.45)):
        along=i*length
        across=j*width*rnd.uniform(.73,1.19)
        points.append((x,y+h*along-k*across,z+k*along+h*across))
    b.patch(points,m)

def tool_marks():
    b=Metalwork()
    # Two nicks from prising off the filter retaining ring at lower port;
    # darker torn seat beside the exposed bright bottom of each cut.
    for a,angle in KNIFE_NICKS:
        r=RR+4.58
        y,z=RY+r*cos(a),RZ+r*sin(a)
        fleck(b,CLAMP_D[0]-.37,y,z,3.3,1.68,a+angle,'joint')
        fleck(b,CLAMP_D[0]-.28,y+.46,z-.53,3.05,1.14,a+angle,'bright')
        fleck(b,CLAMP_D[0]-.32,y-.8,z+.85,.94,.47,a+.78,'edge')
    # Very short abrasions in the blacking on one side only of each
    # collar, and the straight score where a screwdriver escaped a slot.
    for j,(x,y,z) in enumerate(fastener_sites()):
        if j not in WORN: continue
        a={1:.28,8:-.92,17:2.54}[j]
        for i in range(6):
            da=a+rnd.uniform(-.135,.08)
            r=rnd.uniform(5.5,8.69)
            fleck(b,x+.075,y+r*cos(da),z+r*sin(da),rnd.uniform(.54,3.8),rnd.uniform(.28,.77),
                  a+rnd.uniform(-.58,.36),rnd.choice(('nickel','primer','edge')))
    for j,(u,v,a) in enumerate(RADAR_KNOBS):
        angle=(-2.8,.39,-.92,1.78)[j]
        for i in range((7,4,3,13)[j]):
            da=angle+rnd.uniform(-.47,.35)
            rho=rnd.uniform(10.55,12.2)
            fleck(b,16.79,RY+u+rho*cos(da),RZ+v+rho*sin(da),rnd.uniform(.62,2.78),rnd.uniform(.34,.72),
                  da+pi/2+rnd.uniform(-.37,.3),rnd.choice(('pin','bead','edge','bright')))
    # When the bit skates away it skips over the bead of paint
    # before biting the softer enamel outside the washer.
    for idx,a,r in ((8,-.98,15.64),(17,2.51,13.7),(19,-.35,8.85)):
        d,y,z=fastener_sites()[idx]
        for k in range(5):
            dist=5.6+(k+.5)*(r-5.6)/5
            t=a+.09*sin(.24*dist)
            yy,zz=y+dist*cos(t),z+dist*sin(t)
            fleck(b,d+.053,yy,zz,2.87,.68,t,'baffle')
            fleck(b,d+.08,yy-.34*sin(t),zz+.34*cos(t),2.85,.66,t,'cut edge' if k%3 else 'primer')
    b.finish('Tool slips')

def raised_grit(b,d,y,z,u,v,a,m):
    """A crumb trapped against the retaining rim, rounded side to light."""
    ring=[]
    for k in range(7):
        r=u*cos(k*tau/7)*rnd.uniform(.79,1.16)
        h=v*sin(k*tau/7)*rnd.uniform(.83,1.17)
        ring.append((d-.14,y+r*cos(a)-h*sin(a),z+r*sin(a)+h*cos(a)))
    crown=[(d+.44*v+.053,y+(w-y)*.63,z+(k-z)*.71) for _,w,k in ring]
    b.turn([ring,crown],m,True)
    b.polygon(range(len(b.v)-7,len(b.v)),m,True)


def lodged_fibres(b,small,angle,depth):
    x,y,z=deck(base.RADAR if small else base.MAP)
    r,sag=(RR,RADAR_SAG) if small else (MR,MAP_SAG)
    roc=.5*(r*r/sag+sag)
    # Short fibres swept sideways by wiping the cover, caught by the
    # raised lip. Each curls in and out of the plane of the deposit.
    for i in range(7):
        a=rnd.gauss(angle,.122)
        u=rnd.uniform(1.32,2.08)
        l=rnd.uniform(2.43,7.41)
        p=rnd.uniform(.75,2.34)
        filament=[]
        for k in range(12):
            t=k/11
            bearing=a+t*l/r
            rho=r+u+.42*sin(t*5+p)+.93*t*t
            w=.23*math.sqrt(sin(pi*t)+.072)
            d=depth-.093+.25*sin(t*5)+.2*t
            filament.append([(d,y+(rho+sign*w)*cos(bearing),z+(rho+sign*w)*sin(bearing))
                               for sign in (-1,1)])
        b.turn(filament,rnd.choice(('lint','casein rim','felt','scored ivory')),True,False)
    # Chips trapped on the front surface in a tight crescent just above
    # the metal. Along the bottom the view clears the projecting shoulder.
    for i in range(47):
        a=rnd.gauss(angle,.146 if i%4 else .43)
        rho=r-1.25-abs(rnd.gauss(.34,2.23 if i%3 else 6.43))
        d=x+math.sqrt(roc*roc-rho*rho)-roc+.11
        d-=edge_drop(rho,small)
        m=rnd.choice(('felt','lint','baffle','casein rim','lint','scored ivory'))
        raised_grit(b,d,y+rho*cos(a),z+rho*sin(a),rnd.uniform(.16,.615),
                    rnd.uniform(.12,.429),a+1.45,m)


def ledge_dust():
    b=Metalwork()
    # The lower arcs have a sheltered shelf between the baffle and glass.
    for y,z,r,angle,depth in ((RY,RZ,RR,4.392,CLAMP_D[0]),(MY,MZ,MR,5.028,CLAMP_D[1])):
        lodged_fibres(b,r==RR,angle,depth)
        for i in range(DUST_PER_SIDE):
            a=rnd.gauss(angle,.127)
            rho=r+rnd.uniform(.81,2.74)
            d=depth+rnd.uniform(-.16,.041)
            l=rnd.uniform(.35,1.37) if i%17 else rnd.uniform(1.48,3.41)
            if i%2:
                raised_grit(b,d,y+rho*cos(a),z+rho*sin(a),l*.61,rnd.uniform(.29,.63),
                            a+1.57,rnd.choice(('casein rim','lint','felt','scored ivory')))
                continue
            fleck(b,d,y+rho*cos(a),z+rho*sin(a),l,rnd.uniform(.28,.71),a+rnd.uniform(1.08,1.97),
                  rnd.choice(('lint','nickel','felt','felt')))
    for i in range(N_SEAL_FLAKES):
        y=RY-82.+rnd.gauss(0.,9.)
        z=-149.23+rnd.uniform(-.38,.62)
        raised_grit(b,10.02,y,z,rnd.uniform(.18,.83),rnd.uniform(.17,.47),rnd.uniform(-.21,.53),
                    rnd.choice(('felt','lint','casein rim')))
    b.finish('Felt lint at steps')

def lay_out_optics():
    # Leave the saved shaders navigable, including the antenna animation.
    seen=set()
    for ob in group.objects:
        for m in ob.data.materials:
            if m in seen or not m.use_nodes: continue
            seen.add(m)
            t=m.node_tree
            depths={}
            def upstream(n,depth):
                if depths.get(n,-1)>=depth: return
                depths[n]=depth
                for sock in n.inputs:
                    for edge in sock.links: upstream(edge.from_node,depth+1)
            for n in t.nodes:
                if n.type=='OUTPUT_MATERIAL': upstream(n,0)
            height={}
            for n,col in depths.items():
                row=height.get(col,0.)
                n.location=(-295*col,-row)
                height[col]=row+{'BSDF_PRINCIPLED':920,'TEX_IMAGE':440,
                                 'TEX_NOISE':550,'TEX_COORD':315}.get(n.type,285)


def build():
    global group, mat, rnd
    group=bpy.data.collections.new('SCOPES')
    bpy.context.scene.collection.children.link(group)
    rnd=random.Random(SEED)
    mat={}
    finishes()
    for surface in ('receiver','selector','projector'):
        mask_finish(surface)
    mounting()
    display()
    microfilm()
    glass(True)
    glass(False)
    plate_controls()
    key_resin()
    selector_bank()
    toggles()
    map_controls()
    fasteners()
    tool_marks()
    ledge_dust()
    lay_out_optics()
