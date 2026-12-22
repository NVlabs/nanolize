"""Still open | wind, vapour, runoff. All motion stored in the file.

The three plumes use swept layers, each sampling a moving, distorted scalar
field in metres. The falling trajectories and impacts share one clock.
"""
import bpy, base, shared
from math import pi, tau, sin, cos, sqrt, exp, atan2
import random
from mathutils import Vector

FPS = 24.
RISE, DRIFT = .22, .06
RAIN_SPEED, WIND = 4., (.45,.18)
RAIN_D, EAVE_D = .0008,.004
SEED_RAIN, SEED_ROOF, SEED_POOL, SEED_MOTH = 30482, 43061, 751, 5623
SEED_SPRITZ, SEED_JETS = SEED_ROOF+39, SEED_POOL+716
MOTHS = 8
DIVING_MOTHS, CROSSING_MOTHS = (0,3,6), (0,5)
ZERO = (0.,0.,0.)

# Optical trims for integration. All shading is local to this collection.
POT_CONTRAST, RAIN_CONTRAST = 1.32, 1.43
CUT_PULSE = ((-6,.34),(18,.52),(37,.29),(62,.43),(84,.18),
             (101,.17),(110,.72),(119,1),(127,.81))

# Offset at source, fore/aft separation, height, half-width, optical weight,
# additional displacement at the top. Metres, except soup height in units
# of (WISP_CUT - WISP_POS). The first soup row controls the final curl.
STOCK_LAYERS = (
    (-.023, .019, 1.02,.34,.189, .050),
    (-.125, .091, .75, .26,.158,-.176),
    ( .090,-.084, .89, .28,.123, .112),
    ( .131, .120, .61, .16,.135,-.076),
    (-.080,-.083, .84, .19,.130, .113),
    ( .042, .054, .55, .16,.174, .104),
)
BLANCH_LAYERS = (
    (-.055,-.044,.57,.157,.184,-.075),
    ( .043, .031,.39,.129,.130,-.023),
    (-.018, .061,.46,.138,.147, .051),
    ( .023,-.056,.31,.110,.144,-.093),
)
SOUP_LAYERS = (
    (0.,0.,4.,.034,.306,0.),
    (-.018,.009,3.9,.041,.057,-.016),
    (.021,-.013,3.5,.033,.064,.007),
    (.045,.013,2.65,.030,.052,.003),
    (-.039,.004,2.92,.027,.042,.007),
)

RAIN_FLUX = 36
RAIN_H = 7.2
RAIN_AREAS = ((-6.35,7.7,-7.17,-1.34),(2.99,4.45,-1.34,11.86))
BURSTS = 15

# Runoff. Main channel x-values are troughs of the shared formed tin.
DRIP_CHANNELS = (-1.75,-1.55,-1.25,-.85,-.65,-.35,.15,.45,.75,.95,1.25,1.65,
                 -1.65,-1.45,-.75,-.45,-.15,.05,.25,.55,.65,1.05,1.45)
SEED_CAP = 6811
CHANNELS = 36
EAVE_BEADS = 71
MAIN_BURSTS = ((0,.72,1.86,3.36,4.17,8.46,9.38,14.12,17.93,18.83,20.12,21.54,28.75,31.26,32.1,33.44),
               (0,3.12,3.92,5.13,9.28,11.15,13.77,14.92,15.7,24.46,25.4,26.24,27.93,33.25,37.6,39.17))
MAIN_PERIOD = (41.3,46.8)
GRAVITY = 9.81
INACTIVE = (.0000001,)*3

# The first two footprints follow the necking liquid at the tin. For the
# other six we reserve a number of simultaneous rings, each fed by true
# GN droplet contact times. Reuse the geometry between unrelated impacts.
FIELD_COUNTS = (0,0,11,9,18,12,21,6)
WAVE_VARIANTS = 19
FAN_VARIANTS = 12
WAVE_SEGMENTS = 56


# Shared construction and optical helpers
def mesh(label, verts, faces, mat, smooth=False):
    me=bpy.data.meshes.new('LIFE_'+label)
    me.from_pydata(verts,[],faces)
    me.update()
    me.materials.append(mat)
    if smooth: me.polygons.foreach_set('use_smooth',[True]*len(faces))
    return me


def place(col, me, pos=ZERO, label=None, parent=None):
    ob=bpy.data.objects.new('LIFE_'+label if label else me.name,me)
    col.objects.link(ob)
    ob.location=pos
    ob.parent=parent
    ob.visible_shadow=False
    ob.visible_diffuse=False
    ob.visible_volume_scatter=False
    return ob


def key(ob, prop, t, value):
    setattr(ob,prop,value)
    ob.keyframe_insert(prop,frame=t)


def curves(ob,loop=False):
    for c in ob.animation_data.action.fcurves:
        for k in c.keyframe_points: k.interpolation='LINEAR'
        if loop: c.modifiers.new('CYCLES')
        c.update()


class Ink:
    """Thin scattering layers. Closed-form transparency keeps even a
    hairline trace visible over noisy interiors. No light sampling."""
    def __init__(self,name):
        self.mat=bpy.data.materials.new('LIFE_EMIT_'+name)
        self.mat.use_nodes=True
        self.mat.cycles.emission_sampling='NONE'
        self.tree=self.mat.node_tree
        self.tree.nodes.clear()
        self.rows={}
    def node(self,name,*values):
        node=self.tree.nodes.new('ShaderNode'+name)
        depth=0
        for i,a in enumerate(values):
            if a is None: continue
            if isinstance(a,bpy.types.NodeSocket):
                self.tree.links.new(a,node.inputs[i])
                depth=max(depth,a.node.location.x+220)
            else: node.inputs[i].default_value=a
        node.location=(depth,self.rows.get(depth,0))
        self.rows[depth]=node.location.y-310
        return node
    def math(self,op,*vals,clip=False):
        n=self.node('Math',*vals)
        n.operation=op
        n.use_clamp=clip
        return n.outputs[0]
    def add(self,x,y): return self.math('ADD',x,y)
    def sub(self,x,y): return self.math('SUBTRACT',x,y)
    def mul(self,x,y): return self.math('MULTIPLY',x,y)
    def mad(self,x,a,b,clip=False): return self.math('MULTIPLY_ADD',x,a,b,clip=clip)
    def xyz(self,x,y,z): return self.node('CombineXYZ',x,y,z).outputs[0]
    def val(self,name,keys):
        n=self.node('Value')
        n.label=name
        for t,v in keys: key(n.outputs[0],'default_value',t,v)
        return n.outputs[0]
    def noise(self,v,scale,detail=3,dist=.2):
        n=self.node('TexNoise',v)
        for name,a in [('Scale',scale),('Detail',detail),('Distortion',dist),('Roughness',.56)]:
            n.inputs[name].default_value=a
        return n.outputs[0]
    def veil(self,d,tint,opacity=1):
        tr=self.node('BsdfTransparent',self.mad(d,-opacity,1,True))
        color=tint if isinstance(tint,bpy.types.NodeSocket) else (*tint,1)
        gl=self.node('Emission',color,d)
        both=self.node('AddShader',tr.outputs[0],gl.outputs[0])
        self.node('OutputMaterial',both.outputs[0])
        if self.tree.animation_data: curves(self.tree)
        return self.mat


# Condensation
def breath_material(name,h,w,phase,gain,tint,final=False):
    g=Ink(name)
    add,sub,mul,mad=g.add,g.sub,g.mul,g.mad
    def sine(x): return g.math('SINE',x)
    def gauss(x,s):
        return g.math('EXPONENT',mul(mul(x,x),-1./(s*s)))
    u,v,_=g.node('SeparateXYZ',g.node('TexCoord').outputs['UV']).outputs
    # Travelling texture, stretched in the updraft. The lateral drift
    # already lives in the swept shape. Time is zero right on the cut.
    x=mad(u,2,-1)
    time=g.val('seconds from cut',[(-5,-125/FPS),(126,6/FPS)])
    z=mad(time,-RISE/w,mul(v,h/w))
    # Successive refractions of a parcel's coordinates by eddies of decreasing
    # diameter. Only the large vortices are strongly coherent as they travel.
    def eddies(x0,z0,y,scale,amount,detail):
        n=g.node('TexNoise',g.xyz(x0,y,z0))
        n.inputs['Scale'].default_value=scale
        n.inputs['Roughness'].default_value=.47
        n.inputs['Detail'].default_value=detail
        a,b,c=g.node('SeparateXYZ',n.outputs['Color']).outputs
        return (mad(sub(a,.5),amount,x0),mad(sub(c,.5),amount,z0),b)

    # A train of off-axis vortices. Rotate a parcel in the slipping
    # part of the shear layer, then add the smaller disturbances.
    def roll(x,z,off,turn):
        dz=sub(g.math('FLOORED_MODULO',add(z,off),1.55),.775)
        cx=mad(sine(mad(z,1.99,phase)),.23,.08)
        dx=sub(x,cx)
        r2=mad(dx,dx,mul(dz,dz))
        cap=mad(r2,-2.26,1,True)
        angle=mul(mul(cap,cap),mad(v,turn*.62,turn*.38))
        c,s=g.math('COSINE',angle),sine(angle)
        return add(cx,sub(mul(dx,c),mul(dz,s))),add(z,mad(dz,sub(c,1),mul(dx,s)))

    axis=mad(time,.52,phase)
    unit=mul(z,.81)
    if name.startswith('soup'):
        # Three offset concentrations at each depth. Backtrace the
        # filaments through a broad shear and a slowly rolling eddy.
        # Dilute their centres with height so they merge into soft air.
        k=sub(v,.25)
        if final:
            pulse=g.val('last exhale',CUT_PULSE)
            cross=mul(sine(mad(k,16,mul(time,-10))),.242)
            cross=mad(sine(mad(k,30,mul(time,-15))),.063,cross)
            pin=mad(gauss(k,.11),-.919,1.)
        else:
            pulse=mad(sine(mad(time,4.13,phase)),.23,.98)
            cross=mul(sine(mad(z,2.09,phase)),.153)
            pin=1.
        fray=mad(v,.79,.137,True)
        p,r,shred=eddies(x,unit,add(axis,3.1),4.32,mul(fray,.65),2.65)
        q,r,haze=eddies(p,r,axis,1.31,mad(v,.58,.67),1.49)
        # Let the top of the last curl lift past the match point. Pin
        # only its waist, leaving the crest free to turn over.
        q,r=roll(q,r,.95 if final else phase*.84,5.35 if phase%2<1.1 else -4.28)
        if final:
            q,r,fleece=eddies(q,r,mad(time,.43,phase+.53),2.7,.617,2.4)
        else:
            fleece=shred
        flow=mad(sub(q,x),pin,sub(x,cross))
        small=g.noise(g.xyz(p,axis,unit),8.8,3,.05) if final else haze
        path=mad(sub(small,.5),mul(fray,.27),flow)
        detail=g.noise(g.xyz(q,axis,r),2.5,2.3,.07)
        split=mad(sub(haze,.5),.73,mad(sine(mad(z,3.13,phase)),.106,.187))
        # Restrict the sharpest scattering to the illuminated fold.
        thin=gauss(path,.038 if final else .086)
        mist=gauss(path,.131 if final else .249)
        inner=gauss(add(path,split),.077 if final else .109)
        outer=gauss(mad(sub(detail,.5),.59,sub(path,.226)),.148)
        light=mad(haze,2.95,-.69,True)
        rim=mul(mad(thin,.348,mul(mist,.439)),mad(shred,2.68,-.48,True))
        crest=mad(inner,.48,mul(outer,.32))
        trails=mad(crest,light,rim)
        # At the cooler top the same mass is distributed over a wider
        # area. Let the narrow ridges evaporate before the diffuse cloud.
        mix=mad(v,-2.47,1.95,True)
        diffuse=gauss(mad(sub(p,x),.62,sub(x,cross)),.44)
        depth=mad(gauss(path,.55),.157,mul(trails,mix))
        depth=mad(diffuse,mad(mix,-.194,.194),depth)
        # Allow a band of warmer air to punch holes through the white
        # seam as it rises. The small-scale breakup follows the same fold.
        flecks=mad(fleece,3.23,-.91,True)
        texture=mul(mad(small,.68,mad(detail,1.67,-.129)),mad(flecks,.92,.41))
        fade=mul(mad(v,6.8,0,True),mad(v,-1.27,1.27,True))
        sides=mad(g.math('ABSOLUTE',x),-2.61,2.61,True)
        wash=mad(gauss(sub(v,.369),.25),.72,.504) if final else 1.
        density=mul(mul(sides,fade),mul(mul(depth,texture),mul(wash,mul(gain,pulse))))
        d=g.math('MINIMUM',.454,density)
        colour=g.xyz(mad(v,-.203,1.02),mad(v,-.058,.927),mad(v,.14,.814))
        return g.veil(d,colour,.69)
    else:
        # Small shear from entrainment at a hot edge. Keep it in the
        # translating coordinates, so that it follows the same updraught.
        fray=mad(v,.29,.065)
        p,k,shred=eddies(x,unit,add(axis,2.6),7.48,fray,2.45)
        q,r,haze=eddies(p,k,axis,1.12,1.56,1.63)
    turn=-4.85 if phase%2<1.1 else 4.8
    q,r=roll(q,r,phase*.91,turn)
    if name.startswith('stock peel'):
        # At this depth the wire already scatters the light. Use the
        # first two scales of eddies without resampling finer structure.
        line=mad(sine(mad(z,2.7,phase)),.21,q)
        path=mad(gauss(line,.142),.84,mul(gauss(line,.48),.34))
        mist=mul(path,mul(mad(haze,3.31,-.811,True),mad(shred,2.1,-.09)))
    else:
        q,r,cloud=eddies(q,r,mad(time,.49,phase+.44),2.34,.94,1.95)
        q,r,grain=eddies(q,r,mad(time,-.32,phase-.37),4.73,.253,2.15)
        fleck=g.noise(g.xyz(q,axis,r),2.84,3,.16)
        fleck_mass=mad(fleck,5.9,-2.33,True)
        hair=gauss(sub(fleck,.504),.037)
        wave=sine(mad(z,2.72,phase))
        line=mad(wave,.19,q)
        fume=g.noise(g.xyz(q,axis,r),1.26,2,0)
        pattern=mad(fume,4.2,-1.54,True)
        turbulent=mad(haze,4.55,-1.59,True)
        # A broad softly illuminated path shared by a lace of narrow folds.
        veil=mul(gauss(line,.59),mad(turbulent,.61,.21))
        core=mul(gauss(line,.173),mad(pattern,.83,.17))
        seam=mul(gauss(mad(cloud,.95,sub(line,.63)),.081),mad(grain,4.7,-1.87,True))
        wisps=mad(seam,.53,mul(core,.68))
        depth=mad(haze,3.3,-.83,True)
        fibre=mad(hair,.39,mad(fleck_mass,.72,.53))
        mist=mul(mul(mad(veil,.68,wisps),depth),fibre)
    fade=mul(mad(v,12.,0,True),mad(v,-1.27,1.27,True))
    # Feather the jet edges asymmetrically as wisps part.
    width=mad(shred,1.06,1.66)
    sides=mul(width,sub(1,g.math('ABSOLUTE',x)))
    sides=mul(mad(sides,1,0,True),mad(sides,1.47,0,True))
    d=mul(mul(mul(sides,fade),mist),gain)
    d=mul(d,POT_CONTRAST if name.startswith('stock') else 1.58)
    # A slower heave on stock, a short bubbling pulse in blanching
    # water. Evaluate at the parcel's departure time to advect the
    # pulse upwards instead of varying the whole column in unison.
    age=mad(v,-h/RISE,time)
    rate=3.21 if name.startswith('stock') else 6.67
    surge=sine(mad(age,rate,phase*.151))
    breath=mad(surge,.188,mad(sine(mad(age,rate*1.635,phase*.48)),.154,.966))
    d=mul(d,mul(breath,mad(shred,.94,.493)))
    # Sharper airlight just where the rising folds pass under a shade.
    pos=g.node('NewGeometry').outputs['Position']
    anchor=base.WEST_BULB if name.startswith('stock') else base.EAST_BULB
    dist=g.node('VectorMath',pos,anchor)
    dist.operation='DISTANCE'
    light=mad(dist.outputs['Value'],-1.66,1.44,True)
    warm=g.xyz(mad(light,.52,tint[0]),mad(light,.26,tint[1]),mad(light,.037,tint[2]))
    return g.veil(d,warm,.72)


def billow(ob,vertices,h,w,phase):
    """Large moving folds in the rising jet, with the origin pinned.
    Two quadrature pairs carry a broad pulse upwards through the strainer
    and peel individual wisps out in different directions above it."""
    ob.shape_key_add(name='LIFE_rest')
    for i,(rate,amount) in enumerate(((2.4,.34),(4.3,.123))):
        speed=rate*(1+.12*sin(phase))
        # The larger bend is shared in a given stream of air.
        shift=(phase*.11 if not i else phase)
        for j in range(2):
            strand=ob.shape_key_add(name='LIFE_wave_%d_%d'%(i,j))
            strand.slider_min=-1.
            strand.slider_max=1.
            coords=[]
            for x,y,z in vertices:
                u=z/h
                gain=w*amount*(1-exp(-1.93*u))*min(1,u*5.4)
                a=z*speed/RISE+shift+j*pi/2
                coords.extend((x+gain*sin(a),y+.57*gain*cos(a),z))
            strand.data.foreach_set('co',coords)
            for f in range(-6,130,3):
                t=f/FPS
                strength=.79+.17*sin(t*2.6+phase)
                key(strand,'value',f,strength*cos(t*speed+j*pi/2))
    curves(ob.data.shape_keys)


def steam_sheet(col,name,src,h,w,phase,gain,tint,path,final=False):
    # A bent sheet, depth physically follows the jet through the skimmer.
    v,f,uv=[],[],[]
    steps,span=38,6
    for j in range(steps+1):
        t=j/steps
        x,y,breadth=path(t)
        for i in range(span+1):
            a=2*i/span-1
            v.append((x+a*breadth*w,y+w*a*(.22*sin(phase+t*6)+.14*a),h*t))
            uv.append((i/span,t))
            k=len(v)-1
            if i and j: f.append((k-span-2,k-span-1,k,k-1))
    m=breath_material(name,h,w,phase,gain,tint,final)
    me=mesh(name,v,f,m,True)
    layer=me.uv_layers.new(name='LIFE_flow')
    layer.data.foreach_set('uv',[n for l in me.loops for n in uv[l.vertex_index]])
    ob=place(col,me,src)
    ob.visible_glossy=False
    ob.visible_transmission=False
    if not final: billow(ob,v,h,w,phase)
    return ob


def stock_plume(col):
    pot=Vector(base.POT_RIM)
    pot.z-=.021
    delta=Vector(base.STRAINER_POS)-pot
    for i,(dx,dy,h,w,gain,drift) in enumerate(STOCK_LAYERS):
        def path(t):
            z=t*h
            run=min(z/delta.z,1.)
            jet=run*run*(3-2*run)
            if i==1: jet*=.43
            if i==3: jet*=.74
            x=dx+z*DRIFT/RISE+(delta.x-delta.z*DRIFT/RISE)*jet
            y=dy+delta.y*jet-.62*max(0,z-delta.z)
            return (x+t*drift+.041*sin(8*t+2*i)+t*.071*sin(13*t+1.7*i),y,.59+.85*t)
        steam_sheet(col,'stock %d'%i,pot,h,w,2.83*i+.4,gain,(.74,.655,.565),path)

    # A little vapour entrained by the wire bowl wraps around its west
    # edge into the pendant light. Start inside the main rising column.
    for i,(h,w,gain,phase) in enumerate(((.584,.211,.105,7.57),(.375,.147,.074,13.99))):
        def peel(t):
            swing=.5-.5*cos(pi*min(1,t*1.68))
            x=-.072+.035*i+t*h*DRIFT/RISE-(.185-.146*i)*swing
            x+=.034*sin(11*t+i)
            return x,.084-.46*t-.105*swing,.48+.96*t
        origin=Vector(base.STRAINER_POS)-Vector((0.,0.,.074))
        steam_sheet(col,'stock peel %d'%i,origin,h,w,phase,gain,(.75,.659,.568),peel)


def blanch_plume(col):
    for i,(dx,dy,h,w,gain,drift) in enumerate(BLANCH_LAYERS):
        def path(t):
            return (dx+t*h*DRIFT/RISE+.023*sin(9*t+3*i)+drift*t,dy-.12*t,.52+1.03*t)
        steam_sheet(col,'blanch %d'%i,Vector(base.SMALL_RIM)-Vector((0,0,.013)),h,w,3.9+4.73*i,gain,(.81,.74,.68),path)


def final_curl(col):
    step=Vector(base.WISP_CUT)-Vector(base.WISP_POS)
    for i,(dx,dy,h,w,gain,drift) in enumerate(SOUP_LAYERS):
        def path(t):
            return (dx+(step.x*h+drift)*t,dy+step.y*t*h,.70+.76*t)
        steam_sheet(col,'soup %d'%i,base.WISP_POS,h*step.z,w,8.1+2.6*i,gain,(.87,.82,.74),path,i==0)


# Rain aloft
def drizzle_material():
    g=Ink('drizzle')
    u,v,_=g.node('SeparateXYZ',g.node('TexCoord').outputs['UV']).outputs
    # A shutter trace with a softer tail than head.
    side=g.mad(g.math('ABSOLUTE',g.mad(u,2,-1)),-1.25,1.25,True)
    taper=g.mul(g.mad(v,6,0,True),g.mad(v,-1.55,1.55,True))
    island=g.node('NewGeometry').outputs['Random Per Island']
    cam=g.node('CameraData').outputs['View Distance']
    far=g.mad(cam,.64,-.87,True)
    pos=g.node('NewGeometry').outputs['Position']
    x,_,z=g.node('SeparateXYZ',pos).outputs
    lift=g.mad(z,13,-.045,True)
    high=g.mad(z,.49,-.58,True)
    twinkle=g.mad(g.math('POWER',island,2.61),.48,.134)
    twinkle=g.mul(twinkle,g.mad(high,.79,1.03))
    brightness=g.mul(g.mul(taper,side),g.mul(twinkle,g.mul(far,lift)))
    def proximity(a):
        dist=g.node('VectorMath',pos,a)
        dist.operation='DISTANCE'
        return g.mad(dist.outputs['Value'],-.69,1.38,True)
    near=g.math('MAXIMUM',proximity(base.WEST_BULB),proximity(base.EAST_BULB))
    tint=g.xyz(g.mad(near,1.01,.53),g.mad(near,.27,.66),g.mad(near,-.424,.82))
    # Brief specular flashes on turning beads of water.
    shine=g.math('SINE',g.mad(z,4.67,g.mad(island,48,x)))
    flare=g.math('POWER',g.mad(shine,.5,.5),6)
    brightness=g.mul(brightness,g.mad(flare,.88,.904))
    # Slanting light from the western opening catches groups of
    # drops together. Keep the veil transparent near the camera.
    y=g.node('SeparateXYZ',pos).outputs[1]
    sheet=g.mad(g.math('SINE',g.mad(y,5.92,g.mad(z,.36,x))),.28,1)
    brightness=g.mul(brightness,g.mul(sheet,g.mad(near,.47,1)))
    return g.veil(g.math('MINIMUM',g.mul(brightness,RAIN_CONTRAST),.86),tint,.48)


def drizzle(col):
    # Each trace is a .8 mm drop integrated over a half-frame. GN moves it
    # in a continuous column at 4 m/s with distant groups of closer streaks.
    rng=random.Random(SEED_RAIN)
    R=rng.uniform
    v,f,phase,speed,uv=[],[],[],[],[]
    contacts=[]
    windage=[]
    def blade(x,y,t,s):
        contacts.append((x,y,t,s))
        d=RAIN_D*R(.63,1.063)
        length=s*(R(.010,.021))
        dx=length*(WIND[0]/s+R(-.024,.021))
        dy=length*WIND[1]/s
        k=len(v)
        f.append((k,k+1,k+2,k+3))
        for a,b in ((0,0),(1,0),(1,1),(0,1)):
            v.append((x+(2*a-1)*d-dx*b,y-dy*b,length*b))
            uv.append((a,b))
            phase.append(t)
            speed.append(s/RAIN_H)
            windage.extend((-dx/length,-dy/length,1.))
    for a,b,c,d in RAIN_AREAS:
        n=round((b-a)*(d-c)*RAIN_H*RAIN_FLUX/RAIN_SPEED)
        for i in range(n):
            blade(R(a,b),R(c,d),rng.random(),RAIN_SPEED*R(.947,1.055))
    for i in range(BURSTS):
        x,y,t=R(-4,5.6),R(-5,-1.6),rng.random()
        for j in range(rng.randint(10,25)):
            blade(x+R(-.32,.32),y+R(-.24,.24),t+R(-.09,.09),RAIN_SPEED*R(.968,1.03))
    me=mesh('slant',v,f,drizzle_material())
    uvdata=me.uv_layers.new(name='LIFE_trace')
    uvdata.data.foreach_set('uv',[a for pair in uv for a in pair])
    for name,arr in [('LIFE_start',phase),('LIFE_speed',speed)]:
        me.attributes.new(name,'FLOAT','POINT').data.foreach_set('value',arr)
    me.attributes.new('LIFE_slant','FLOAT_VECTOR','POINT').data.foreach_set('vector',windage)
    ob=place(col,me)
    ob.visible_glossy=ob.visible_transmission=ob.cycles.use_motion_blur=False
    ng=bpy.data.node_groups.new('LIFE_downwind','GeometryNodeTree')
    for direction in ('INPUT','OUTPUT'):
        ng.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    def node(kind,x,y):
        a=ng.nodes.new(kind)
        a.location=(x,y)
        return a
    link=ng.links.new
    gi=node('NodeGroupInput',150,220)
    go=node('NodeGroupOutput',770,220)
    mover=node('GeometryNodeSetPosition',520,220)
    tm=node('GeometryNodeInputSceneTime',-800,80)
    rate=node('GeometryNodeInputNamedAttribute',-800,-90)
    start=node('GeometryNodeInputNamedAttribute',-800,-300)
    for n,s in ((rate,'LIFE_speed'),(start,'LIFE_start')):
        n.data_type='FLOAT'
        n.inputs['Name'].default_value=s
    clock=node('ShaderNodeMath',-520,70)
    clock.operation='MULTIPLY_ADD'
    for j,p in enumerate([tm,rate,start]): link(p.outputs[0],clock.inputs[j])
    wrap=node('ShaderNodeMath',-300,70)
    wrap.operation='FRACT'
    link(clock.outputs[0],wrap.inputs[0])
    z=node('ShaderNodeMath',-100,70)
    z.operation='MULTIPLY_ADD'
    link(wrap.outputs[0],z.inputs[0])
    z.inputs[1].default_value=-RAIN_H
    z.inputs[2].default_value=RAIN_H
    wind=node('ShaderNodeVectorMath',190,0)
    wind.operation='SCALE'
    angle=node('GeometryNodeInputNamedAttribute',-100,-175)
    angle.data_type='FLOAT_VECTOR'
    angle.inputs['Name'].default_value='LIFE_slant'
    link(angle.outputs[0],wind.inputs[0])
    link(z.outputs[0],wind.inputs['Scale'])
    link(wind.outputs[0],mover.inputs['Offset'])
    link(gi.outputs[0],mover.inputs['Geometry'])
    link(mover.outputs[0],go.inputs[0])
    ob.modifiers.new('LIFE_rain','NODES').node_group=ng
    return contacts


# Liquid water at the tin
def lens_water(label,strength,opacity):
    # A real dielectric surface, plus a dim transmitted sliver of the pale
    # sky opposite. This last bit is deterministic even for subpixel beads.
    g=Ink(label)
    n=g.node('NewGeometry')
    normal=n.outputs['Normal']
    x,y,z=g.node('SeparateXYZ',normal).outputs
    fres=g.node('Fresnel',1.333,normal).outputs[0]
    env=g.mad(g.math('ABSOLUTE',g.mad(z,2.4,.83)),-1.7,1,True)
    rim=g.math('POWER',fres,.42)
    glint=g.mad(g.math('MAXIMUM',rim,env),strength,.013)
    if label in ('edge sky','meniscus'):
        # A narrow travelling highlight follows the wet corrugations.
        loc=n.outputs['Position']
        x=g.node('SeparateXYZ',loc).outputs[0]
        time=g.val('skipping reflection',[(-4,-4/FPS),(127,127/FPS)])
        seed=g.node('ObjectInfo').outputs['Random']
        theta=g.mad(x,8.6,g.mad(seed,2.5,g.mul(time,-6.7)))
        light=g.math('POWER',g.mad(g.math('SINE',theta),.5,.5),14)
        glint=g.mul(glint,g.mad(light,2.21,.73))
        curves(g.tree)
    p=g.node('BsdfPrincipled')
    p.inputs['Base Color'].default_value=(.022,.042,.062,1)
    p.inputs['Roughness'].default_value=.067
    p.inputs['IOR'].default_value=1.333
    lit=g.node('Emission',(.9,.91,.97,1),glint)
    gleam=g.node('AddShader',p.outputs[0],lit.outputs[0])
    mix=g.node('MixShader',opacity,g.node('BsdfTransparent').outputs[0],gleam.outputs[0])
    g.node('OutputMaterial',mix.outputs[0])
    return g.mat


def turn(label,mat,profile,N=8):
    v,f=[],[]
    for j,(z,r) in enumerate(profile):
        for i in range(N):
            a=tau*i/N
            k=len(v)
            v.append((r*cos(a),r*sin(a),z))
            if j:
                l=k+1 if i<N-1 else k+1-N
                f.append((k-N,l-N,l,k))
    f.extend([tuple(range(N-1,-1,-1)),tuple(range(len(v)-N,len(v)))])
    return mesh(label,v,f,mat,True)


def lip(x):
    return (x,base.LIP_Y-.0007,base.LIP_Z+.013*cos(x*tau/.1)-.0009)


def eave_beads(col,mat,rng):
    R=rng.uniform
    me=turn('held bead',mat,[(-1,.15),(-.85,.69),(-.49,1),(-.07,.77),(.32,.72)],7)
    for i in range(EAVE_BEADS):
        x=R(-1.79,1.79)
        if i%4: x=.1*round(x*10-.5)+.05+R(-.015,.015)
        x=max(-1.797,min(1.797,x))
        ob=place(col,me,lip(x))
        r=R(.00072,.00226)
        a,b,c=r*R(1,1.71),r*R(.78,1),r*R(1.25,3.83)
        ob.scale=(a,b,c)
        ob.rotation_euler.y=-.24*sin(tau*x/.10)
        if i%3!=1:
            p=R(22,76)
            start=R(-p,0)
            for t,d in [(0,.64),(.46,.94),(.65,.56),(.84,1.56),(.86,.29),(1,.64)]:
                key(ob,'scale',start+t*p,(a*(.69+.4*d),b*(.76+.28*d),c*d))
            curves(ob,True)


def thread(col,me,x,times,period):
    # Swell and pinch above each departing knot. First and last key
    # coincide with the pinch-off time for a continuous cyclic profile.
    ob=place(col,me,lip(x))
    a=EAVE_D/2
    for t,next_t in zip(times,times[1:]+[times[0]+period]):
        for offset,rad,h in [(0,.54,.013),(.13,.25,.002),(.5,.91,.004),(.91,1.21,.010)]:
            key(ob,'scale',t+(next_t-t)*offset,(a*rad,a*rad,h))
    key(ob,'scale',times[0]+period,(a*.54,a*.54,.013))
    curves(ob,True)


def falling(col,me,rng,x,t,period,main):
    R=rng.uniform
    start=Vector(lip(x))
    start.z-=.009
    ob=place(col,me)
    # Already drawn to the exposure length. Disable double blur and the
    # otherwise visible return stroke through the frame on a loop reset.
    ob.cycles.use_motion_blur=False
    a=EAVE_D*.50*R(.79,1.09)*(1 if main else .84)
    exposure=.011+.00345*cos(137*x+5.93*t)
    end=Vector((x+R(.003,.041),base.LIP_Y-R(.011,.055),base.WATER_SKIN_Z))
    vz0=R(.04,.24)
    duration=(sqrt(vz0**2+2*GRAVITY*(start.z-end.z))-vz0)/GRAVITY
    stop=duration*FPS
    mid=R(-.004,.004)
    for dt in (-.25,0,.5,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,stop-.02,stop+.02,period-.25):
        s=max(0,min(duration,dt/FPS)) if dt<stop+1 else 0.
        u=s/duration
        p=start.lerp(end,u)
        p.z=start.z-s*(vz0+.5*GRAVITY*s)
        p.x+=sin(pi*u)*mid
        v=vz0+GRAVITY*s
        h=min(.077,.0044+exposure*v+.003*exp(-u*35))
        k=(1-.12*sin(pi*u*5))*(1-.23*u)
        scale=(a*k,a*k,h) if 0<=dt<stop else INACTIVE
        key(ob,'location',t+dt,p)
        key(ob,'scale',t+dt,scale)
        # The early drops still carry water out from the lip. Their
        # traces become almost vertical as gravity takes over.
        vx=(end.x-start.x+pi*mid*cos(pi*u))/duration
        vy=(end.y-start.y)/duration
        speed=max(.23,v)
        key(ob,'rotation_euler',t+dt,(atan2(vy,speed),-atan2(vx,speed),0.))
    curves(ob,True)
    return end,t+stop,period


def running_mat():
    """One exposure, from the diffuse trailing smear to the sharp bead.
    A warm flare goes by when a strand passes the height of a pendant."""
    g=Ink('tin glints')
    mul,mad=g.mul,g.mad
    info=g.node('NewGeometry')
    obj=g.node('ObjectInfo')
    pos=info.outputs['Position']
    x,y,z=g.node('SeparateXYZ',pos).outputs
    q=g.node('SeparateXYZ',g.node('TexCoord').outputs['Object']).outputs[2]
    front=g.sub(1,info.outputs['Backfacing'])
    rnd=obj.outputs['Random']
    # Each exposed trace has an individual light curve. Some cross a
    # cool high window instead of catching the warm point behind.
    flash=g.math('SINE',mad(z,12,mad(rnd,21,q)))
    fade=mad(q,-.491,.50,True)
    bead=mad(g.math('ABSOLUTE',g.add(q,.862)),-10.8,1,True)
    streak=mad(g.math('ABSOLUTE',g.add(q,.52)),-1.38,1,True)
    scale=mad(rnd,.83,.319)
    window=mad(g.math('ABSOLUTE',g.sub(z,base.WEST_BULB[2])),-1.37,1,True)
    reflected=g.math('ABSOLUTE',g.sub(g.math('ABSOLUTE',x),base.EAST_BULB[0]))
    lamp=mul(window,mad(reflected,-1.24,1,True))
    tint=g.xyz(mad(lamp,.59,.68),mad(lamp,.03,.766),mad(lamp,-.49,.88))
    nx=g.node('SeparateXYZ',info.outputs['Normal']).outputs[0]
    edge=mad(g.math('ABSOLUTE',nx),.28,.19)
    spark=mad(bead,mad(rnd,.58,.22),mad(streak,.102,edge))
    flare=g.math('POWER',mad(flash,.5,.5),5)
    spark=mul(spark,mad(flare,.78,.69))
    # A short secondary glint at variable depth along the shutter trace.
    echo=mad(g.math('ABSOLUTE',g.sub(q,mad(rnd,.74,-.49))),-5.6,1,True)
    spark=mad(echo,mad(rnd,-.37,.42),spark)
    power=mul(mul(mul(fade,scale),front),mul(spark,mad(lamp,.69,.94)))
    tr=g.node('BsdfTransparent',mad(power,-.74,1,True))
    lit=g.node('Emission',tint,power)
    g.node('OutputMaterial',g.node('AddShader',tr.outputs[0],lit.outputs[0]).outputs[0])
    return g.mat


def satellites(col,drop,rng,x,times,period,main):
    # Secondary beads pinched off along a liquid bridge, strung unevenly
    # under its neck, with shorter traces as they separate from the tin.
    R=rng.uniform
    for t in times:
        if rng.random()>(.76 if main else .33): continue
        a=R(.00058,.00136)
        t0=t+R(.21,.56)
        vx=R(-.018,.057)
        vy=R(-.08,-.012)
        z0=R(.005,.011)
        speed=R(.11,.25)
        ob=place(col,drop,label='satellite')
        ob.cycles.use_motion_blur=False
        ob.rotation_euler.y=-.47*vx
        ob.rotation_euler.x=.47*vy
        for age in (-.16,0,.5,1.,2.,3.,4.,5.,6.,7.,8.,10.,12.,period-.16):
            s=0. if age<0 or age>12 else age/FPS
            p=Vector(lip(x))+Vector((vx*s,vy*s,-z0-s*(speed+.5*GRAVITY*s)))
            d=a*min(1.,(12.-age)/6.)
            key(ob,'location',t0+age,p)
            key(ob,'scale',t0+age,(d,d,d*2.2+.005*s*GRAVITY) if 0<=age<12 else INACTIVE)
        curves(ob,True)


def wet_lip(col,schedule):
    """Water creeps over the folded cut edge and gathers at the channel
    lows. The film draws inward towards an active neck before it parts."""
    rng=random.Random(SEED_CAP)
    R=rng.uniform
    water=lens_water('edge sky',.782,.66)
    for i in range(CHANNELS):
        center=round((i-(CHANNELS-1)*.5)*.1,2)
        active=center in schedule
        if not active and rng.random()<.28: continue
        v,f,swollen=[],[],[]
        # Two shoulders climb the corrugation by different amounts.
        left=R(.009,.031)
        right=R(.006,.027)
        width=R(.00169,.0031)*(1 if active else .71)
        phase=R(0,tau)
        section=((.9,.6),(-.58,.7),(-1,-.35),(-.68,-1.08),(.47,-1.21),(1.4,-.54))
        num=len(section)
        for j in range(19):
            u=(j-9)/9
            dx=u*(left if u<0 else right)
            x=center+dx
            h=lip(x)[2]
            # Thin as the capillary bridge broadens. Preserve contact even
            # at the narrow ends of each wetted part.
            bias=exp(-abs(u)*4.1)
            r=width*(1-abs(u)**1.8)*(.79+.16*cos(phase+u*9)+.11*sin(17*u))
            for l,(y,z) in enumerate(section):
                k=len(v)
                xyz=(dx,r*y-.00038,h+r*z-.00066)
                v.append(xyz)
                thick=(1-abs(u)**1.5)*(.47+1.29*bias)
                swollen.append((dx,xyz[1]+r*y*thick*.58,xyz[2]+r*min(0,z)*thick))
                if l and j: f.append((k-num-1,k-num,k,k-1))
        ob=place(col,mesh('capillary lip %02d'%i,v,f,water,True),(center,base.LIP_Y,0))
        ob.shape_key_add(name='LIFE_adhering')
        volume=ob.shape_key_add(name='LIFE_swell')
        volume.data.foreach_set('co',[a for point in swollen for a in point])
        if active:
            times,period=schedule[center]
            for t,next_t in zip(times,times[1:]+[times[0]+period]):
                for u,val in ((0,.9),(.2,.09),(.72,.54),(.88,1)):
                    key(volume,'value',t+u*(next_t-t),val)
            key(volume,'value',times[0]+period,.9)
        else:
            period=R(18,51)
            t=R(-period,0)
            for u,val in ((0,.2),(.51,.69),(.89,.49),(1,.2)):
                key(volume,'value',t+u*period,val)
        curves(ob.data.shape_keys,True)


def draw_threads(col,schedule,water):
    """Pull a beaded filament out behind a departing knot. The neck
    attenuates and parts within a few frames. The outside beads follow
    separate ballistic paths. Faster channels rejoin before they part."""
    rng=random.Random(SEED_CAP+31)
    R=rng.uniform
    for i,(x,(times,period)) in enumerate(schedule.items()):
        # Unequal knots at the neck and in the middle of the filament.
        waist=R(.37,.59)
        profile=[(-1,.33),(-.926,1),(-.87,.92),(-.765,.28),
                 (-waist-.087,.41),(-waist,.83),(-waist+.058,.38),
                 (-.165,.51),(-.079,.65),(.018,1.31)]
        me=turn('ligament %02d'%i,water,profile,5)
        for vertex in me.vertices:
            t=-vertex.co.z
            vertex.co.x+=.49*t*sin(7*t+i)
            vertex.co.y-=.58*t*t
        strand=place(col,me,lip(x))
        strand.rotation_euler=(R(-.104,-.03),R(-.079,.023),0.)
        width=R(.00126,.00207)
        # Peak vertical reach follows the early free-fall path. A broken
        # ligament recoils into the meniscus while the bead below continues.
        for t,nxt in zip(times,times[1:]+[times[0]+period]):
            gap=nxt-t
            draw=min(gap,R(2.66,4.87))
            peak=R(.76,1.07)
            for phase,rad in [(0,.79),(.19,1),(.46,.81),(.69,.63),(.79,.32),(.91,.075)]:
                a=phase*draw/FPS
                l=.007+(a*.15+4.905*a*a)*peak
                if phase>.8: l*=.52
                key(strand,'scale',t+a*FPS,(width*rad,width*rad,l))
            if gap>draw:
                key(strand,'scale',t+draw,(width*.41,width*.41,.0038))
        key(strand,'scale',times[0]+period,(width*.79,width*.79,.007))
        curves(strand,True)


def runnels(col,schedule):
    """Troughs carrying several successive drops have a short interval
    of connected flow. In the sheet UV, v measures free fall in frames.
    Evaluate at departure to advect a finite length of water out of the
    fold and split it into short, glinting necks above the separate beads."""
    rng=random.Random(451122)
    R=rng.uniform
    for j,x in enumerate((-.55,1.35,-1.25,-.85,-.35,.45,.75,1.25,-1.45,-.15,1.05)):
        times,period=schedule[x]
        primary=j<2
        g=Ink('run of water %02d'%j)
        frame=g.val('travel',[(-6,-6),(127,127)])
        u,v,_=g.node('SeparateXYZ',g.node('TexCoord').outputs['UV']).outputs
        age=g.sub(frame,v)
        t=g.math('FLOORED_MODULO',g.sub(age,times[0]-.61),period)
        gates=[]
        for a,b in zip(times,times[1:]):
            if b-a>2.85: continue
            low=g.mad(g.sub(t,a-times[0]),2.9,-.18,True)
            high=g.mad(g.sub(b-times[0]+1.28,t),2.41,0,True)
            gates.append(g.mul(low,high))
        flow=gates[0] if gates else 0.
        for gate in gates[1:]: flow=g.math('MAXIMUM',flow,gate)
        # The thin centre catches less sky than the two tangent edges.
        chatter=g.math('SINE',g.mad(age,6.13,g.mad(v,.48,j)))
        beads=g.math('SINE',g.mad(age,3.29,g.mul(chatter,.84)))
        stripe=g.mad(beads,.56,g.mad(v,-.118,.92),True)
        thickness=g.mad(g.math('ABSOLUTE',u),-1.67,g.mad(stripe,.93,.92),True)
        d=g.mul(flow,g.mul(thickness,g.mul(stripe,g.mad(v,-.17,1.09,True))))
        glint=g.math('POWER',g.mad(chatter,.5,.5),5)
        d=g.mul(d,g.mad(glint,.66,.319 if primary else .24))
        mat=g.veil(d,(.93,.858,.79) if abs(abs(x)-.83)<.36 else (.68,.785,.96),.61)
        points,faces,uv=[],[],[]
        slope=R(-.004,.029)
        vy=R(-.072,-.028)
        for i in range(29):
            tick=i*6.5/28
            t=tick/FPS
            r=(.00257 if primary else .00214)*(1.-tick*.073)
            centre=slope*t+.00043*sin(j+tick*2.76)
            for side in (-1,1):
                points.append((centre+r*side,t*vy,-.154*t-.5*GRAVITY*t*t))
                uv.append((side,tick))
            if i:
                k=i*2
                faces.append((k-2,k-1,k+1,k))
        me=mesh('connected flow %02d'%j,points,faces,mat)
        layer=me.uv_layers.new(name='LIFE_fall')
        layer.data.foreach_set('uv',[c for loop in me.loops for c in uv[loop.vertex_index]])
        ob=place(col,me,lip(x))
        ob.visible_glossy=ob.visible_transmission=False


def roofwater(col):
    rng=random.Random(SEED_ROOF)
    R=rng.uniform
    mat=lens_water('meniscus',.83,.73)
    eave_beads(col,mat,rng)
    roots=turn('necking tin',mat,[(-1,.32),(-.91,.74),(-.71,.88),(-.43,.48),(-.16,.59),(.03,1.39)],9)
    sparks=random.Random(SEED_SPRITZ)
    streak=turn('runoff',running_mat(),
                [(-1,.045),(-.955,.73),(-.885,1),(-.781,.92),(-.58,.82),(-.23,.78),(.21,.59),(.74,.39),(1,.07)],6)
    impacts,side_hits=[],[]
    schedule={}
    for j,x in enumerate(base.DRIP_X+DRIP_CHANNELS):
        main=j<2
        period=MAIN_PERIOD[j] if main else R(37,68)
        start=R(-period,0)
        seq=MAIN_BURSTS[j] if main else (0,R(.91,1.88),R(3.22,7.1),R(13.2,19),R(22,28))
        if j>=14:
            period=R(43,81)
            seq=(0,R(.62,1.37),R(1.86,4.82),R(18,33))
        times=[t+start for t in seq]
        schedule[x]=times,period
        thread(col,roots,x,times,period)
        satellites(col,streak,sparks,x,times,period,main)
        for t in times:
            hit=falling(col,streak,rng,x+R(-.0009,.0009),t,period,main)
            if main: impacts.append(hit)
            elif any(((hit[0].x-px)/rx)**2+((hit[0].y-py)/ry)**2 < .70**2
                     for px,py,rx,ry in base.POOLS[:2]):
                side_hits.append(hit)
    wet_lip(col,schedule)
    draw_threads(col,schedule,mat)
    runnels(col,schedule)
    return impacts,side_hits


# Street water and impacts
def ripple_mat():
    g=Ink('reflected sky')
    p=g.node('BsdfPrincipled')
    p.inputs['Base Color'].default_value=(.043,.047,.052,1)
    p.inputs['Roughness'].default_value=.139
    p.inputs['IOR'].default_value=1.333
    n=g.node('NewGeometry')
    z=g.node('SeparateXYZ',g.node('TexCoord').outputs['Object']).outputs[2]
    # A travelling cross-ripple only a fraction of a millimetre deep
    # breaks a lamp reflection into little splinters along the main ring.
    x,y,_=g.node('SeparateXYZ',n.outputs['Position']).outputs
    drift=g.val('pavement current',[(-4,-4/FPS),(127,127/FPS)])
    texture=g.xyz(g.mad(drift,-.041,x),g.mad(drift,-.014,y),g.mul(drift,.029))
    micro=g.noise(texture,47,2.5,.24)
    bump=g.node('Bump')
    bump.inputs['Distance'].default_value=.00051
    bump.inputs['Strength'].default_value=.73
    g.tree.links.new(micro,bump.inputs['Height'])
    normal=bump.outputs['Normal']
    g.tree.links.new(normal,p.inputs['Normal'])
    curves(g.tree)
    # Tip of a crest borrows a narrow sliver of the open sky. Actual
    # moving specular trails come from the two practicals on the GGX lobes.
    approach=g.node('SeparateXYZ',normal).outputs[1]
    skim=g.mad(approach,-10.5,.38,True)
    glint=g.mul(g.mad(z,2.04,-.29,True),g.mad(skim,.171,.028))
    # Isolated chips of brighter sky slip down the crest. A broad back
    # slope breaks up the reflected practical on the sheltered side.
    chop=g.noise(texture,11.4,1,.08)
    glitter=g.mul(g.mad(micro,3.08,-.46),g.mad(chop,3.17,-.92,True))
    glint=g.mul(glint,g.mad(glitter,1.79,.19))
    # Warm streaks break up a predominantly cool reflected skylight.
    bands=g.mad(g.math('ABSOLUTE',g.sub(g.math('ABSOLUTE',x),.79)),-1.76,1.,True)
    shade=g.xyz(g.mad(bands,.337,.416),g.mad(bands,.031,.567),g.mad(bands,-.301,.772))
    light=g.node('Emission',shade,glint)
    # Limit the width of projected area-source glints at grazing angles.
    spec=g.node('MixShader',.45,g.node('BsdfTransparent').outputs[0],p.outputs[0])
    mirror=g.node('AddShader',spec.outputs[0],light.outputs[0])
    active=g.node('ObjectInfo').outputs['Alpha']
    alpha=g.mul(active,g.mad(z,2.34,-.045,True))
    energy=g.mad(g.node('ObjectInfo').outputs['Random'],.43,.42)
    alpha=g.mul(alpha,g.mul(energy,g.mad(chop,1.54,.246,True)))
    mix=g.node('MixShader',alpha,g.node('BsdfTransparent').outputs[0],mirror.outputs[0])
    g.node('OutputMaterial',mix.outputs[0])
    return g.mat


def ripple_mesh(rng,m,j,small=False):
    R=rng.uniform
    v,f=[],[]
    N=WAVE_SEGMENTS
    phi=R(0,tau)
    fraction=R(.58,.93) if j%3 else 1.
    N=round(N*fraction)
    spread=R(.092,.161)
    # Damp the smaller trailing wave on the inside and leave gaps.
    profile=[(1-2.24*spread,.002),(1-2.03*spread,.23),(1-1.78*spread,.043),
             (1-1.47*spread,.51),(1-1.19*spread,.066),(1-.88*spread,.037),
             (1-.58*spread,.69),(1-.35*spread,.99),(1-.13*spread,.31),(1,0)]
    if small:
        # Narrow side runnels have shorter waves under the stall.
        N=round(26*fraction)
        profile=[(.63,.002),(.71,.57),(.78,.03),(.94,.96),(1.,0.)]
    w=len(profile)
    for i in range(N+1):
        a=tau*i/N*fraction
        d=1+.005*sin(a*4+phi)+.006*cos(a*7-phi)+.003*cos(18*a)
        scale=.72+.21*cos(a*5+phi)+.10*sin(a*16+phi)
        if fraction<1: scale*=min(1,i/6,(N-i)/6)
        tick=i*WAVE_SEGMENTS/N
        if j%2: scale*=min(1,max(0,(abs(tick-15.5)-1.5)/3),max(0,(abs(tick-43)-1)/4))
        undulation=.115*cos(a*4+phi)+.062*sin(a*8-phi)
        for l,(r,z) in enumerate(profile):
            rad=d*(r+(r-1)*undulation)
            k=len(v)
            v.append((rad*cos(a),rad*sin(a),z*scale))
            if i and l and not (j%2 and (15<=tick<=17 or 42<tick<45)):
                f.append((k-w-1,k-w,k,k-1))
    return mesh(('wash %02d' if small else 'capillary wave %02d')%j,v,f,m,True)


def ring_track(col,me,rng,events,period):
    ob=place(col,me)
    R=rng.uniform
    for pos,t,duration,radius in events:
        p=pos.copy()
        p.z+=R(.000037,.00014)
        drift=Vector((R(.001,.009),R(-.002,.004),0))
        angle=R(0,tau)
        h=R(.0013,.0024)*(1.48 if period else 1.)
        aspect=R(.956,1.048)
        for dt in (0,duration):
            key(ob,'location',t+dt,p+drift*(dt/duration))
            key(ob,'rotation_euler',t+dt,(0,0,angle))
        for dt,r,b,a in [(0,.04,.02,0),(.076,.16,.40,.89),(.21,.32,.92,.98),(.45,.56,.83,.87),(.74,.82,.49,.63),(1,1,.049,0)]:
            key(ob,'scale',t+dt*duration,(r*radius,r*radius*aspect,b*h))
            key(ob,'color',t+dt*duration,(1,1,1,a))
    # A transparent surface is still a path interaction, so shrink hidden
    # rings down between impacts. Nothing crosses the exposure during reset.
    for pos,t,duration,radius in events:
        key(ob,'scale',t-.21,INACTIVE)
        key(ob,'scale',t+duration+.21,INACTIVE)
    if period:
        key(ob,'location',t+period,p)
        key(ob,'scale',t+period-.21,INACTIVE)
        key(ob,'color',t+period,(1,1,1,0))
    curves(ob,bool(period))


def splash_mesh(rng,mat,j):
    v,f=[],[]
    N=24
    for i in range(N):
        a=tau*i/N
        # A lopsided rim erupts first on the lee side. Each tongue
        # has a different breadth and height, with one missing sector.
        h=rng.uniform(.59,1.23) if i%3==1 else rng.uniform(.13,.49)
        h*=.98+.24*sin(a+j*2.44)
        d=rng.uniform(.84,1.14)
        for r,z in [(.43,.015),(.63,.28),(d,1.)]:
            k=len(v)
            v.append((r*cos(a),r*sin(a),h*z))
            if z>.02 and i!=4 and not (j%2 and 13<i<17):
                f.append((k-1,k,(k+3)%(N*3),(k+2)%(N*3)))
    return mesh('coronet %02d'%j,v,f,mat,True)


def spray(col,crown,bead,rng,events,period,small=False):
    R=rng.uniform
    ob=place(col,crown)
    count=rng.randint(4,7) if period else rng.randint(2,4)
    jets=[place(col,bead) for _ in range(2 if small else count)]
    for pos,t,duration,radius in events:
        r=R(.011,.021) if period else R(.007,.016)
        h=R(.018,.034) if period else R(.010,.02)
        theta=R(0,tau)
        for dt in [0,2.96]:
            key(ob,'location',t+dt,pos)
            key(ob,'rotation_euler',t+dt,(0,0,theta))
        for dt,k,b in [(0,0,0),(.36,.44,.79),(.95,.78,1),(1.68,1,.66),(2.39,1.18,.15),(2.92,1.3,.002),(2.96,0,0)]:
            key(ob,'scale',t+dt,(k*r,k*r*.88,b*h) if k else INACTIVE)
        for i,jet in enumerate(jets):
            a=R(theta-1.4,theta+1.4) if i else theta+pi
            d=R(.00075,.00157) if period else R(.00067,.0013)
            vz=R(.49,1.13) if period else R(.34,.78)
            sp=R(.16,.61)
            vel=Vector((cos(a)*sp,sin(a)*sp,vz))
            start=t+R(.11,.64)
            dur=2*vz/GRAVITY
            for j in range(8):
                s=j/7*dur
                p=pos+vel*s-Vector((0,0,GRAVITY*s*s*.5))
                key(jet,'location',start+s*FPS,p)
                key(jet,'scale',start+s*FPS,(d,d,d*(1+.31*abs(j-3))) if 0<j<7 else INACTIVE)
            if period:
                key(jet,'location',start+period,pos)
                key(jet,'scale',start+period,INACTIVE)
    if period: key(ob,'scale',t+period,INACTIVE)
    curves(ob,bool(period))
    for jet in jets: curves(jet,bool(period))


def pool_events(rng,drops):
    R=rng.uniform
    for count,(x,y,rx,ry) in zip(FIELD_COUNTS,base.POOLS):
        if not count: continue
        contacts=[]
        for a,b,phase,velocity in drops:
            rho=((a-x)/rx)**2+((b-y)/ry)**2
            if rho>.68**2: continue
            cycle=RAIN_H/velocity*FPS
            for i in range(-1,6):
                t=(i-phase)*cycle
                if -27<t<126:
                    contacts.append((t,a,b,rho))
        slots=[[] for _ in range(count)]
        for t,a,b,rho in sorted(contacts):
            free=[s for s in slots if not s or t>s[-1][1]+s[-1][2]+1.]
            if not free: continue
            slot=min(free,key=len)
            radius=min(R(.176,.314),ry*(.90-.63*sqrt(rho)))
            pos=Vector((a,b,base.WATER_SKIN_Z))
            duration=radius/R(.287,.392)*FPS
            slot.append((pos,t,duration,radius))
        for events in slots:
            if events: yield events


def rebound(col,spindle,pearl,rng,events,period):
    """Short upward jet on cavity collapse. A slow bead breaks free from
    its tip, lands and is swallowed inside the fading capillary rings."""
    R=rng.uniform
    jet=place(col,spindle)
    bead=place(col,pearl,label='rebound pearl')
    for pos,t,duration,radius in events:
        h=R(.013,.026) if period else R(.006,.016)
        w=R(.0012,.0022)*(1.4 if period else 1.)
        tilt=R(-.29,.29)
        onset=t+R(.49,1.16)
        for age,sh,sw in ((0,.0,.0),(.49,.58,1.13),(.92,1.,.89),(1.46,.48,.68),(2.1,.018,1.3),(2.29,0,0)):
            key(jet,'scale',onset+age,(sw*w,sw*w,sh*h) if sw else INACTIVE)
        for age in (0,2.29):
            key(jet,'location',onset+age,pos)
            key(jet,'rotation_euler',onset+age,(.08,tilt,0))
        r=R(.00076,.00153)*(1.14 if period else 1.)
        v=R(.23,.57) if period else R(.19,.42)
        origin=pos+Vector((h*sin(tilt),-.08*h,.96*h))
        vel=Vector((v*tilt,-.08*v,v))
        air=(v+sqrt(v*v+2*GRAVITY*h*.96))/GRAVITY
        for j in range(8):
            dt=air*j/7
            coord=origin+dt*vel-Vector((0,0,.5*GRAVITY*dt*dt))
            key(bead,'location',onset+.79+dt*FPS,coord)
            key(bead,'scale',onset+.79+dt*FPS,INACTIVE if j==0 or j==7 else (r,r,r*(1+.05*(j-3)**2)))
    if period:
        key(jet,'scale',onset+period,INACTIVE)
        key(bead,'location',onset+.79+period,origin)
        key(bead,'scale',onset+.79+period,INACTIVE)
    for ob in (jet,bead): curves(ob,bool(period))


def impacts(col,hits,drops):
    hits,side_hits=hits
    rng=random.Random(SEED_POOL)
    R=rng.uniform
    wave=ripple_mat()
    rings=[ripple_mesh(rng,wave,i) for i in range(WAVE_VARIANTS)]
    ice=lens_water('spattered sky',.73,.62)
    crowns=[splash_mesh(rng,ice,i) for i in range(FAN_VARIANTS)]
    bead=turn('flying droplet',ice,[(-1,.17),(-.21,1),(.45,.89),(1,.12)],5)
    jets=random.Random(SEED_JETS)
    spindle=turn("return spire",ice,[(0,2.3),(.27,.93),(.78,.39),(.91,.61),(1,.16)],6)
    def event_group(events,period=None):
        ring_track(col,rng.choice(rings),rng,events,period)
        spray(col,rng.choice(crowns),bead,rng,events,period)
        if jets.random() < (.82 if period else .43):
            rebound(col,spindle,bead,jets,events,period)
    for pos,t,period in hits:
        radius=R(.114,.195)
        event_group([(pos,t,radius/R(.272,.369)*FPS,radius)],period)
    for events in pool_events(rng,drops): event_group(events)
    # Secondary troughs whose knots land in either full-depth pool
    # use a separate clock and smaller interrupted leading arcs.
    washes=[ripple_mesh(rng,wave,i,True) for i in range(7)]
    for pos,t,period in side_hits:
        radius=R(.059,.121)
        events=[(pos,t,radius/R(.30,.37)*FPS,radius)]
        ring_track(col,rng.choice(washes),rng,events,period)
        spray(col,rng.choice(crowns),bead,rng,events,period,True)


# Lamp visitors
def silk(name,hue,back):
    g=Ink(name)
    g.mat.name='LIFE_'+name
    col=(*(v*(.367 if name=='down' else .217) for v in shared.linear(hue)),1)
    matte=g.node('BsdfDiffuse',col,.56)
    membrane=g.node('BsdfTranslucent',col)
    mix=g.node('MixShader',back,matte.outputs[0],membrane.outputs[0])
    g.node('OutputMaterial',mix.outputs[0])
    return g.mat


def wings(i,side,mats,rng):
    # Fore and hind wing together, shallow pleats down each vein and an
    # irregular transverse marginal band. Local +Y points forward.
    v,f,idx=[],[],[]
    edge=[(.0025,-.0054),(.0047,-.0059),(.0071,-.0052),(.0077,-.0031),(.0069,-.0015),
          (.0093,-.0029),(.0115,-.0018),(.0121,.0004),(.0110,.0034),(.0097,.0053),(.0041,.0031)]
    for j,(x,y) in enumerate(edge):
        x*=rng.uniform(.95,1.05)
        y*=rng.uniform(.88,1.11)
        for k,t in enumerate((0,.48,.58,.76,.85,.95,1.)):
            v.append((side*(.0006+x*t),y*t+.00078*(1-t)+.00037*sin(t*6+j),.00071*sin(t*pi)+.0001*cos(pi*j)-.00038*t*t))
            l=len(v)-1
            if j and k:
                f.append((l-8,l-1,l,l-7))
                idx.append(2 if k==6 else 1 if k==4 or (k==2 and j in (2,7,8)) else 0)
    me=mesh('lace wing %02d'%i,v,f,mats[0],True)
    for m in mats[1:]: me.materials.append(m)
    me.polygons.foreach_set('material_index',idx)
    return me


def separate_flights(points,neighbours):
    """Steer away before a close pass. Test closest approach between
    frames too, since wing spans are often shorter than a frame of flight."""
    for _ in range(5):
        changed=False
        for other in neighbours:
            for j in range(len(points)-1):
                start=points[j]-other[j]
                delta=(points[j+1]-other[j+1])-start
                t=min(1.,max(0.,-start.dot(delta)/max(1e-9,delta.length_squared)))
                gap=start+delta*t
                if gap.length>.032: continue
                changed=True
                steer=gap.normalized()*(.036-gap.length)
                for k in range(max(0,j-6),min(len(points),j+6)):
                    points[k]+=steer*exp(-((k-j-t+.18)/2.4)**2)
        if not changed: break


def hanging_moisture(col):
    """Rare specular points in the humid air under each pendant. One
    soft footprint per mote. Only those in the shaft light up, and
    nothing drifts out into the kitchen or over the food."""
    rng=random.Random(3554)
    R=rng.uniform
    g=Ink('scattered gold')
    x,y,_=g.node('SeparateXYZ',g.node('TexCoord').outputs['UV']).outputs
    r2=g.mad(x,x,g.mul(y,y))
    fall=g.mad(r2,-1.,1.,True)
    island=g.node('NewGeometry').outputs['Random Per Island']
    pos=g.node('NewGeometry').outputs['Position']
    x,y,z=g.node('SeparateXYZ',pos).outputs
    height=g.sub(2.1,z)
    gap=g.sub(g.math('ABSOLUTE',x),.83)
    depth=g.add(y,.66)
    shaft=g.mad(g.mad(gap,gap,g.mul(depth,depth)),-10.36,1.,True)
    shaft=g.mul(shaft,g.mad(height,-1.87,1,True))
    t=g.val('turning',[(-5,-5/FPS),(126,126/FPS)])
    phase=g.mad(t,g.mad(island,4.6,2.1),g.mul(island,131))
    glint=g.math('POWER',g.mad(g.math('SINE',phase),.5,.5),3.8)
    light=g.mul(g.mad(glint,1.71,.085),g.mul(fall,shaft))
    mat=g.veil(light,(1.,.681,.347),.39)
    for j,lamp in enumerate([base.WEST_BULB,base.EAST_BULB]):
        v,f,uv,ph=[],[],[],[]
        for i in range(102):
            az=R(0,tau)
            radius=R(.102,.286)
            a,b,c=radius*cos(az),radius*sin(az),-R(.095,.465)
            size=R(.00039,.00153)
            theta=R(0,tau)
            k=len(v)
            f.append((k,k+1,k+2,k+3))
            for u,w in ((-1,-1),(1,-1),(1,1),(-1,1)):
                v.append((a+u*size,b,c+w*size))
                ph.append(theta)
                uv.append((u,w))
        me=mesh('entrained moisture %d'%j,v,f,mat)
        layer=me.uv_layers.new(name='LIFE_falloff')
        layer.data.foreach_set('uv',[n for l in me.loops for n in uv[l.vertex_index]])
        ob=place(col,me,lamp)
        ob.visible_glossy=ob.visible_transmission=False
        ob.shape_key_add(name='LIFE_ambient')
        for i,rate in enumerate((1.32,2.36,4.67)):
            keyblock=ob.shape_key_add(name='LIFE_drift')
            keyblock.slider_min=-1.
            data=[]
            for (x,y,z),a in zip(v,ph):
                k=a*(i+1.17)
                rr=.064/rate
                data.extend((x+rr*cos(k),y+rr*sin(k),z+rr*sin(k*.82)))
            keyblock.data.foreach_set('co',data)
            for t in range(-6,130,4):
                key(keyblock,'value',t,cos(t*rate/FPS+j+i))
        curves(ob.data.shape_keys)


def moths(col):
    rng=random.Random(SEED_MOTH)
    R=rng.uniform
    thorax=shared._mat('LIFE_fuzz','#291A10',.71,grain=730,depth=.00009)
    thorax.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.13
    body=turn('moth',thorax,[(-.0055,.00026),(-.002,.00092),(.0008,.0013),(.0021,.0012),(.0023,.0009),(.0032,.00108),(.004,.00055)])
    # Rotate the body mesh from the lathe axis onto the flight axis.
    for point in body.vertices:
        x,y,z=point.co
        point.co=(x,z,-y)
    scales=[silk('oat','#D6B881',.56),silk('rust spot','#6E513C',.24),silk('down','#E4DEBC',.44)]
    opal=silk('silver scales','#DCD5B7',.61)
    paths=[[],[]]
    for i in range(MOTHS):
        pos=Vector(base.EAST_BULB if i%2 else base.WEST_BULB)
        root=place(col,body,label='visitor %02d'%i)
        size=R(.82,1.22) if i<5 else R(.64,.86)
        root.scale=(size,)*3
        phi=R(-pi,pi)
        drift=R(.123,.24)*(-1 if i%3 else 1)
        radius=R(.07,.153)
        freq=R(.19,.45)
        dive=R(17,103)
        clock=R(-1,1)
        points,bank=[],[]
        for frame in range(-6,128):
            a=phi+drift*frame+.53*sin(.31*frame+phi)+.18*cos(frame*.62)
            peel=exp(-((frame-dive)/10.2)**2) if i in DIVING_MOTHS else 0
            d=radius*(1+.31*sin(.28*frame+phi)+.188*sin(.51*frame-clock))+.167*peel
            dz=.078+(.5+.5*sin(freq*frame+phi))*.096+.019*cos(.69*frame)+.161*peel
            if i in CROSSING_MOTHS:
                # On the street-facing arc skim just under the shade.
                crest=max(0,-sin(a))**6
                d+=.059*crest
                dz=dz*(1-.87*crest)+.007*crest
            if i in (3,6): dz+=.057*(.5+.5*sin(.198*frame-clock))
            points.append(pos+Vector((d*cos(a),d*sin(a),-dz)))
            bank.append(.54*sin(a+clock))
        separate_flights(points,paths[i%2])
        paths[i%2].append(points)
        previous=None
        for frame,(xyz,roll) in enumerate(zip(points,bank),-6):
            if previous is not None:
                vel=xyz-previous
                yaw=atan2(-vel.x,vel.y)
                yaw+=tau*round((old-yaw)/tau) if frame>-5 else 0
                old=yaw
                key(root,'rotation_euler',frame,(atan2(vel.z,sqrt(vel.x**2+vel.y**2))*.61,roll,yaw))
            key(root,'location',frame,xyz)
            previous=xyz
        curves(root)
        for side in (-1,1):
            me=wings(i,side,([opal]+scales[1:]) if i%3==0 else scales,rng)
            wing=place(col,me,parent=root)
            for j in range(-15,384):
                t=j/3
                flap=.21+1.02*sin((3.26+.083*i)*t+phi+.35*sin(.63*t))
                key(wing,'rotation_euler',t,(-.1*cos(t*2),-side*flap,side*.13*sin(t*3+phi)))
            curves(wing)
            shared._wire('LIFE_feeler',root,thorax,[(.00055*side,.0036,.00015),(.0014*side,.0057,.0015),(.003*side,.0064,.0021)],.000097)


def build():
    with base.package('LIFE') as col:
        stock_plume(col)
        blanch_plume(col)
        final_curl(col)
        contacts=drizzle(col)
        impacts(col,roofwater(col),contacts)
        moths(col)
        hanging_moisture(col)
