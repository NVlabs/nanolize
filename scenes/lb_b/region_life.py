"""One more portion | steam, weather and tiny movements.
Survey coordinates in metres. Everything is keyed or shaded inside the saved file.
The three steam sources share a packed atlas built by region_life_cloud.py.
STEAM_MASS controls individual plume opacity and STEAM_HIGHLIGHT the common fill.
DROPS gives release frames at the ladle. FLOUR_PASS gives crossings in the close shot.
The rain node tree reads each contact frame, including the events returned by pools().

"""
import math
from math import sin, cos, sqrt, pi, tau, exp
import random
import bpy
import base as B
import shared
from mathutils import Vector

FPS = 24
PREFIX = 'LIFE_'
# Fractional controls for retuning against final set lighting.
STEAM_MASS={'blanch':1.,'stock':.78,'seam':.98}
STEAM_HIGHLIGHT=.94
RISE, EAST = .22, .06
STEAM_SEED, RAIN_SEED, EAVE_SEED, RING_SEED = 670, 641, 731, 702
FLOUR_SEED, BUG_SEED, LADLE_SEED = 521, 541, 607
MIN_RAIN, RAIN_RATE = 360, 36
N_EVENTS, CROWNS_PER_SHOWER, N_PAIRS, N_BROKEN = 85, 9, 12, 43
SHOWER_STARTS=(-13,23,59,95)
SPLASH_PINS=(2,2,3,3,4)
RECOIL_SEED=708
HALTING_BEADS=((4,0),(7,0),(13,0),(5,1),(12,1))
TWINS=(4,8,12)
N_GNATS, N_MOTHS, N_MOTES, N_FLAKES = 16, 3, 27, 11
DROPS = (37.8,56.4,75.6)
N_SAT = (5,4,5)
EAVES = ((-4,1,4,14,27,29,35,49,62,71,76,79,89,104,109,117),
         (-8,5,12,18,22,35,43,47,60,63,78,81,88,98,107,113))
# frame, XYZ in millimetres within FLOUR_AIR, outer flake radius in microns,
# downwind velocity and settling rate in mm/s.
FLOUR_PASS=((6,70,66,35,286,35,8),(10,81,12,16,432,45,14),(33,68,114,39,268,22,11),
            (44,89,108,34,338,26,9),(55,97,85,32,319,36,12),(64,135,10,12,528,45,15),
            (77,122,133,40,243,25,10),(95,197,12,13,381,34,11),(115,193,111,31,359,38,13),
            (36,93,21,19,331,32,17),(102,179,48,34,413,40,17))
FLOUR_SPLIT={1:(6,2), 3:(37,1), 5:(49,3), 8:(91,2), 10:(97,2)}
# Frame, local XYZ and unwrapped yaw. Northward motion is toward the hatch.
MOTH_ARCS=(
    ((-1,-.073,.097,-.071,-1.33),(9,.081,.062,-.131,-1.94),
     (18,.163,-.023,-.206,-2.45),(24,.255,-.107,-.204,-1.96),
     (29,.278,-.092,-.177,-.63),(37,.191,.066,-.195,.39),
     (47,.039,.133,-.077,1.49),(56,-.082,.145,-.057,2.1),
     (68,-.14,-.019,-.176,3.69),(75,-.015,-.102,-.081,4.39),
     (86,.107,.076,-.093,5.82),(94,.131,.125,-.067,6.92),
     (103,.064,.105,-.141,8.62),(114,.115,-.112,-.13,9.98),
     (123,.225,-.08,-.192,11.76)),
    ((-2,.046,.112,-.08,1.8),(9,-.118,.055,-.099,2.32),
     (16,-.097,-.096,-.151,3.41),(27,.056,-.136,-.108,5.52),
     (35,.113,-.017,-.063,6.07),(45,.142,.102,-.075,6.9),
     (51,.045,.146,-.146,8.37),(64,-.149,.08,-.197,7.58),
     (73,-.256,.158,-.146,7.12),(80,-.242,.175,-.115,5.45),
     (89,-.061,.142,-.065,4.84),(98,.044,.034,-.17,3.39),
     (106,.013,-.067,-.128,2.12),(115,-.147,-.093,-.058,1.76),
     (122,-.183,-.029,-.032,.37)),
    # Roost on the near lip of the western reflector, shiver, drop, bank
    # across the dark awning and double back when the bulb catches the wings.
    ((-3,0,.16285,.0415,pi),(16,0,.16285,.0415,pi),
     (20,-.001,.164,.038,3.04),(24,-.018,.192,-.035,2.39),
     (29,-.107,.191,-.122,1.86),(38,-.202,.097,-.174,2.36),
     (44,-.216,.041,-.166,3.18),(49,-.152,.017,-.139,4.79),
     (55,-.076,.079,-.128,5.46),(60,-.056,.129,-.164,6.27),
     (64,-.075,.155,-.177,7.48),(74,-.197,.033,-.129,8.88),
     (85,-.14,-.12,-.184,10.13),(97,.012,-.101,-.133,11.26),
     (107,.071,.024,-.061,12.43),(113,.039,.127,-.071,13.01),
     (123,-.104,.169,-.163,14.57)))
WIND = (.45,.18,-4)
ORIGIN=(0,0,0)


def obj(tag,me,pos=ORIGIN):
    ob=bpy.data.objects.new(PREFIX+tag,me)
    group.objects.link(ob)
    ob.location=pos
    return ob


def shape(tag,v,f,mat,smooth=True):
    me=bpy.data.meshes.new(PREFIX+tag)
    me.from_pydata(v,[],f)
    me.update()
    if smooth:
        me.polygons.foreach_set('use_smooth',[True]*len(f))
    me.materials.append(mat)
    return me


def key(ob,f,loc=None,sc=None,rot=None):
    for prop,u in (('location',loc),('scale',sc),('rotation_euler',rot)):
        if u is not None:
            setattr(ob,prop,u)
            ob.keyframe_insert(prop,frame=f)


def linear(block,cycle=False):
    for fc in block.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation='LINEAR'
        if cycle:
            fc.modifiers.new('CYCLES')


class Shader:
    """Small node tree helpers. Values for vector inputs given in object metres."""
    def __init__(self,tag):
        self.m=m=bpy.data.materials.new(PREFIX+tag)
        m.use_nodes=True
        m.cycles.emission_sampling='NONE'
        self.t=m.node_tree
        self.t.nodes.clear()
        self.out=self.node('OutputMaterial')
        self.out.location=(1100,0)

    def node(self,k):
        return self.t.nodes.new('ShaderNode'+k)

    def wire(self,n,*args):
        for j,val in enumerate(args):
            if isinstance(val,bpy.types.NodeSocket): self.t.links.new(val,n.inputs[j])
            elif val is not None: n.inputs[j].default_value=val
        return n.outputs[0] if n.outputs else None

    def calc(self,op,*args,clip=False):
        n=self.node('Math')
        n.operation=op
        n.use_clamp=clip
        return self.wire(n,*args)

    def vec(self,op,*args):
        n=self.node('VectorMath')
        n.operation=op
        return self.wire(n,*args)

    def noise(self,pt,scale,detail=3):
        n=self.node('TexNoise')
        n.inputs['Scale'].default_value=scale
        n.inputs['Roughness'].default_value=.55
        n.inputs['Detail'].default_value=detail
        self.t.links.new(pt,n.inputs[0])
        return n

    def surface(self,surf):
        self.t.links.new(surf,self.out.inputs[0])
        layers={}
        def depth(n,i):
            if i<=layers.get(n,-1): return
            layers[n]=i
            for sock in n.inputs:
                for link in sock.links: depth(link.from_node,i+1)
        depth(self.out,0)
        ypos={}
        for n,d in layers.items():
            n.location=(1100-d*235,ypos.get(d,320))
            ypos[d]=n.location.y-(490 if n.type=='TEX_NOISE' else 260)
        return self.m


def veil(tag,h,dx,width,strength,seed,halfwidth,jet=False,halo=False):
    """Roughen a ribbon in comoving space, so small veins rise inside the large folds."""
    s=Shader('EMIT_'+tag)
    c=s.calc
    pt=s.node('TexCoord').outputs['Object']
    axes=s.wire(s.node('SeparateXYZ'),pt).node.outputs
    z=axes[2]
    u=c('DIVIDE',z,h)
    x=c('SUBTRACT',axes[0],c('MULTIPLY',z,EAST/RISE))
    p=s.node('VectorMath')
    p.operation='ADD'
    s.wire(p,pt)
    for fr in (1,121):
        t=(fr-1)/FPS
        p.inputs[1].default_value=(-EAST*t,seed+.071*t,-RISE*t)
        p.inputs[1].keyframe_insert('default_value',frame=fr)
    linear(s.t)
    s.t.animation_data.action.name=PREFIX+tag+' drift'
    jitter=s.noise(p.outputs[0],5.1/h,1.5 if halo else 2.4)
    curl=s.vec('SUBTRACT',jitter.outputs['Color'],(.5,)*3)
    field=s.vec('ADD',p.outputs[0],s.vec('MULTIPLY',curl,(h*.32,0,h*.30)))
    billow=s.noise(field,3.8/h,2.2 if halo else 3.5)
    amp=c('MULTIPLY_ADD',u,.49 if halo else .43,.19 if halo else .15)
    swing=c('MULTIPLY',c('SUBTRACT',billow.outputs[0],.5),c('MULTIPLY',amp,h))
    selvedge=c('MULTIPLY_ADD',c('ABSOLUTE',x),-6./halfwidth,6.,clip=True)
    if jet:
        x=c('SUBTRACT',x,c('MULTIPLY',.037,c('SUBTRACT',1,c('EXPONENT',c('MULTIPLY',-52,z)))))
    dist=c('SUBTRACT',c('SUBTRACT',x,dx),swing)
    radius=c('MULTIPLY',width,c('MULTIPLY_ADD',u,1.45,.55))
    d=c('DIVIDE',dist,radius)
    profile=c('EXPONENT',c('MULTIPLY',-1,c('MULTIPLY',d,d)))
    # Finer folded edge, riding inside each of the nine moving veils.
    inset=c('MULTIPLY_ADD',billow.outputs['Color'],5.4,-2.7)
    curl_d=c('MULTIPLY',c('ADD',d,inset),3.2)
    thread=c('EXPONENT',c('MULTIPLY',-1,c('MULTIPLY',curl_d,curl_d)))
    profile=c('ADD',c('MULTIPLY',profile,.76),c('MULTIPLY',thread,.84))
    density=s.noise(field,7.2/h,2.2 if halo else 4.6).outputs[0]
    torn=c('MULTIPLY_ADD',density,5.8,-2.41,clip=True)
    feet=c('MULTIPLY',u,15.,clip=True)
    fade=c('MULTIPLY_ADD',u,-1.65,1.65,clip=True)
    fade=c('MULTIPLY',fade,fade)
    if halo:
        # Fine condensate is carried higher and diffuses sideways at the
        # edge of a hot current. Catch a slow eddy before the final fade.
        profile=c('MULTIPLY_ADD',thread,.22,c('MULTIPLY',profile,.61))
        feet=c('MULTIPLY',u,12. if jet else 3.1,clip=True)
        fade=c('MULTIPLY_ADD',u,-1.85,1.85,clip=True)
        fade=c('MULTIPLY',fade,fade)
        torn=c('MULTIPLY_ADD',density,4.34,-1.51,clip=True)
    a=c('MULTIPLY',c('MULTIPLY',fade,feet),c('MULTIPLY',torn,profile))
    a=c('MULTIPLY',a,c('MULTIPLY',selvedge,strength),clip=True)
    return scatter(s,a,.19 if halo else .33)


def scatter(s,fac,glow):
    # Forward and back scattering receive real incident colour. The low white term
    # represents unresolved skylight, and never contributes to direct lighting.
    tr=s.node('BsdfTransparent').outputs[0]
    white=(.91,.94,.98,1)
    trans=s.wire(s.node('BsdfTranslucent'),white)
    diff=s.wire(s.node('BsdfDiffuse'),white)
    soft=s.wire(s.node('MixShader'),.53,diff,trans)
    light=s.wire(s.node('Emission'),(.864,.943,1.,1),glow*STEAM_HIGHLIGHT)
    combined=s.wire(s.node('AddShader'),soft,light)
    return s.surface(s.wire(s.node('MixShader'),fac,tr,combined))


def thermal(tag,pos,index,atlas,field):
    h=field.COLUMNS[index][0]
    w=field.SPAN*h
    shift=h*EAST/RISE
    name=tag+' rolls'
    s=Shader('EMIT_'+name)
    coord=s.node('TexCoord').outputs['UV']
    pt=s.node('TexCoord').outputs['Object']
    # Entrained street air, finer than the density grid.
    p=s.node('VectorMath')
    p.operation='ADD'
    s.wire(p,pt)
    for fr in (1,121):
        t=(fr-1)/FPS
        p.inputs[1].default_value=(-EAST*t,index*4+t*.13,-RISE*t)
        p.inputs[1].keyframe_insert('default_value',frame=fr)
    flecks=s.noise(p.outputs[0],13/h,3.8)
    warp=s.vec('SUBTRACT',flecks.outputs['Color'],(.5,.5,.5))
    # Curl the fine seams across the coarser rising density field. Keep the
    # second scale of noise coherent, so edges unravel instead of boiling.
    q=s.vec('ADD',p.outputs[0],s.vec('MULTIPLY',warp,(.086*h,.027*h,.091*h)))
    fracture=s.noise(q,20./h,2.5)
    wrinkle=s.vec('SUBTRACT',fracture.outputs['Color'],(.5,.5,.5))
    ruffle=s.vec('MULTIPLY',wrinkle,(.018,.017,0))
    uv=s.vec('ADD',coord,s.vec('MULTIPLY',warp,(.042,.043,0)))
    uv=s.vec('ADD',uv,ruffle)
    uv=s.vec('MINIMUM',s.vec('MAXIMUM',uv,(.003,.004,0)),(.997,.996,0))
    off=s.node('VectorMath')
    off.operation='ADD'
    s.wire(off,uv)
    cols,rows=field.COLS,field.ROWS
    for i in range(rows*cols):
        off.inputs[1].default_value=(i%cols,i//cols,0)
        off.inputs[1].keyframe_insert('default_value',frame=i+1)
    s.t.animation_data.action.name=PREFIX+name+' drift'
    for fc in s.t.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation='CONSTANT' if len(fc.keyframe_points)>2 else 'LINEAR'
    packed=s.vec('MULTIPLY',off.outputs[0],(1/cols,1/rows,1))
    tex=s.node('TexImage')
    tex.image=atlas
    tex.interpolation='Cubic'
    s.t.links.new(packed,tex.inputs[0])
    mask=s.wire(s.node('SeparateXYZ'),tex.outputs[0]).node.outputs[index]
    strength=(.64,.495,.58)[index]*STEAM_MASS[tag]
    soft=s.calc('MULTIPLY_ADD',flecks.outputs[0],strength*2.53,-strength*.265)
    notch=s.calc('MULTIPLY_ADD',fracture.outputs[0],2.17,-.108)
    a=s.calc('MULTIPLY',mask,s.calc('MULTIPLY',soft,notch),clip=True)
    # No hard cutoff or wrapped texels where turbulence meets the pot.
    feet=s.calc('MULTIPLY',s.wire(s.node('SeparateXYZ'),coord).node.outputs[1],44.,clip=True)
    a=s.calc('MULTIPLY',feet,a)
    mat=scatter(s,a,(.31,.26,.33)[index])
    v=[(-w*.5,0,0),(w*.5,0,0),(w*.5+shift,0,h),(-w*.5+shift,0,h)]
    me=shape(name,v,[(0,1,2,3)],mat)
    uv=me.uv_layers.new()
    for data,xy in zip(uv.data,((0,0),(1,0),(1,1),(0,1))):
        data.uv=xy
    ob=obj(name,me,pos)
    ob.visible_shadow=False
    ob.visible_diffuse=False


def plumes():
    import region_life_cloud as field
    atlas=field.atlas(PREFIX,RISE,STEAM_SEED)
    rng=random.Random(STEAM_SEED)
    for index,(tag,pos,h,w,parts) in enumerate([
       ('blanch',B.SMALL_RIM,.644,.22,[(-.046,.023,.24),(.033,.012,.18),(-.041,.048,.12)]),
       ('stock',B.POT_RIM,.86,.376,[(-.127,.022,.22),(-.057,.014,.16),(.079,.017,.17),(-.05,.072,.088)]),
       ('seam',B.SEAM,.316,.126,[(0,.006,.145),(.004,.015,.15)])]):
        thermal(tag,pos,index,atlas,field)
        for i,(dx,r,a) in enumerate(parts):
            name=tag+' filament '+str(i)
            mat=veil(name,h,dx,r,a*STEAM_MASS[tag],rng.uniform(1,62),w,tag=='seam')
            y=(i-(len(parts)-1)*.5)*(.007 if tag=='seam' else .038)
            x=h*EAST/RISE
            v=[(-w,0,0),(w,0,0),(w+x,0,h),(-w+x,0,h)]
            ob=obj(name,shape(name,v,[(0,1,2,3)],mat),Vector(pos)+Vector((0,y,-.002)))
            ob.rotation_euler.z=rng.uniform(-.12,.12)
            ob.visible_shadow=False
            ob.visible_diffuse=False
        # Out-of-plane vapour, much fainter than the individual curls. Keep
        # the core clear through the middle so the shelf reads behind it.
        height,width,radius,dx,weight,y,yaw=(
            (1.04,.286,.083,-.113,.105,.033,.23),
            (1.19,.354,.128,-.047,.131,.104,-.28),
            (.445,.154,.035,-.004,.176,-.024,-.38))[index]
        name=tag+' thin air'
        mat=veil(name,height,dx,radius,weight,25.71+index,width,tag=='seam',True)
        shear=height*EAST/RISE
        verts=[(-width,0,0),(width,0,0),(width+shear,0,height),(-width+shear,0,height)]
        ob=obj(name,shape(name,verts,[(0,1,2,3)],mat),Vector(pos)+Vector((0,y,0)))
        ob.rotation_euler.z=yaw
        ob.visible_shadow=False
        ob.visible_diffuse=False


# ------------ water on the move
def water(tag,shine=.075,rough=.06,transmission=.92):
    mat=shared._mat(PREFIX+'EMIT_'+tag,'#B2C4C8',rough)
    t=mat.node_tree
    p=t.nodes.get('Principled BSDF')
    p.inputs['IOR'].default_value=1.333
    p.inputs['Transmission Weight'].default_value=transmission
    p.inputs['Coat Weight'].default_value=.23
    p.inputs['Coat Roughness'].default_value=.048
    # A small, asymmetric glancing reflection on subpixel droplets.
    mat.cycles.emission_sampling='NONE'
    p.inputs['Emission Color'].default_value=(.9,.95,1.,1.)
    dot=t.nodes.new('ShaderNodeVectorMath')
    dot.operation='DOT_PRODUCT'
    dot.location=(-630,-55)
    dot.inputs[1].default_value=(.62,-.42,.66)
    ng=t.nodes.new('ShaderNodeNewGeometry')
    ng.location=(-850,-50)
    t.links.new(ng.outputs['Normal'],dot.inputs[0])
    hot=t.nodes.new('ShaderNodeMath')
    hot.location=(-420,-60)
    hot.operation='MULTIPLY_ADD'
    hot.use_clamp=True
    hot.inputs[1].default_value=2.6
    hot.inputs[2].default_value=-1.2
    t.links.new(dot.outputs[1],hot.inputs[0])
    add=t.nodes.new('ShaderNodeMath')
    add.location=(-220,-50)
    add.operation='MULTIPLY_ADD'
    t.links.new(hot.outputs[0],add.inputs[0])
    add.inputs[1].default_value=shine*3.
    add.inputs[2].default_value=shine*.55
    t.links.new(add.outputs[0],p.inputs['Emission Strength'])
    return mat


def spindle(tag,mat,profile,n):
    v,f=[],[]
    for j,(r,z) in enumerate(profile):
        k=j*n
        for i in range(n):
            a=tau*i/n
            v.append((r*cos(a),r*sin(a),z))
            if j:
                h=k+(i+1)%n
                f.append((k+i-n,h-n,h,k+i))
    f.extend([tuple(reversed(range(n))),tuple(range(k,k+n))])
    return shape(tag,v,f,mat)


def drizzle(impacts):
    """Each streak has an impact time including the hero impacts on the pools.
    No loop or discontinuity at the shutter. At either end it shrinks to a point.
    """
    rng=random.Random(RAIN_SEED)
    mats=[]
    for i,a in enumerate((.069,.153,.30,.52,.74)):
        s=Shader('EMIT_drizzle %d'%i)
        # Droplets cross the bright spaces near the opals and shop windows.
        # Blue-silver in ambient light, brief warmer glints under the shades.
        point=s.node('NewGeometry').outputs['Position']
        def halo(where,reach):
            dist=s.node('VectorMath')
            dist.operation='DISTANCE'
            s.wire(dist,point,where)
            q=s.calc('MULTIPLY_ADD',dist.outputs['Value'],-1./reach,1.,clip=True)
            return s.calc('MULTIPLY',q,q)
        c=s.calc
        warm=c('ADD',halo(B.WEST,3.12),halo(B.EAST,3.54))
        window=c('ADD',halo((-.74,-7.54,1.74),4.83),halo((1.89,-7.6,1.32),3.6))
        catch=c('MULTIPLY_ADD',warm,2.3,c('MULTIPLY_ADD',window,2.71,1.52))
        colour=s.wire(s.node('MixRGB'),c('MULTIPLY',warm,1.42,clip=True),
                      (.73,.875,1.,1),(1.,.832,.61,1))
        sky=s.wire(s.node('Emission'),colour,catch)
        pane=s.node('BsdfTransparent').outputs[0]
        mirror=s.node('BsdfAnisotropic')
        mirror.inputs['Roughness'].default_value=.24
        lit=s.wire(s.node('AddShader'),sky,mirror.outputs[0])
        mats.append(s.surface(s.wire(s.node('MixShader'),a,pane,lit)))
    # Resolved sheet of rain within the hatch sightline. Leave sheltered space
    # at the front and under the opposite awnings.
    ymin,ymax=B.SHOPS_Y+1.53,B.HOOD_LIP_Y-.38
    duration=3.46/abs(WIND[2])
    v,f,m,when,tips=[],[],[],[],[]
    rate=RAIN_RATE
    n=max(MIN_RAIN,round((120/FPS+duration)*rate*(ymax-ymin)*(1-(ymax+ymin)*.105)*2.54))
    hits=list(impacts)
    # Sample a trapezoid by area to keep the rain rate constant at depth.
    for j in range(n-len(impacts)):
        a=1-ymin*.21
        b=1-ymax*.21
        y=(1-sqrt(rng.uniform(b*b,a*a)))/.21
        l=1-y*.21
        x=rng.uniform(-1.47*l,1.07*l)
        hits.append((x,y,rng.uniform(0,121+FPS*duration)))
    for j,(x,y,t) in enumerate(hits):
        p=(x,y,B.POOL_Z if j<len(impacts) else B.ROAD_Z)
        # 0.8 mm cores with a short taper for the shutter.
        d=Vector(WIND)*rng.uniform(.0058,.0102)
        w=Vector((.0004,0,0))*rng.uniform(.92,1.14)
        k=len(v)
        v.extend([p]*6)
        tips.extend([-d,-.5*d+w,.55*d+w,d,.55*d-w,-.5*d-w])
        when.extend([t]*6)
        f.append(tuple(range(k,k+6)))
        m.append(rng.choices(range(5),[32,30,15,7,2] if j>=len(impacts) else [0,0,6,4,2])[0])
    me=shape('rain paths',v,f,mats[0],False)
    for mat in mats[1:]: me.materials.append(mat)
    me.polygons.foreach_set('material_index',m)
    me.attributes.new('LIFE_contact','FLOAT','POINT').data.foreach_set('value',when)
    me.attributes.new('LIFE_taper','FLOAT_VECTOR','POINT').data.foreach_set('vector',[v for p in tips for v in p])
    ob=obj('rain crossing hatch',me)
    ob.visible_shadow=False
    ob.visible_diffuse=False
    ng=bpy.data.node_groups.new(PREFIX+'terminal velocity','GeometryNodeTree')
    ng.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    def new(type,x,y):
        n=ng.nodes.new(type)
        n.location=(x,y)
        return n
    link=ng.links.new
    def put(v,sock):
        if isinstance(v,bpy.types.NodeSocket): link(v,sock)
        else: sock.default_value=v
    def op(x,y,kind,v,w,vector=False,clamp=False):
        n=new('ShaderNodeVectorMath' if vector else 'ShaderNodeMath',x,y)
        n.operation=kind
        if clamp: n.use_clamp=True
        put(v,n.inputs[0])
        put(w,n.inputs['Scale'] if kind=='SCALE' else n.inputs[1])
        return n.outputs[0]
    def attr(name,dtype,y):
        n=new('GeometryNodeInputNamedAttribute',-1180,y)
        n.data_type=dtype
        n.inputs['Name'].default_value='LIFE_'+name
        return n.outputs[0]
    before=op(-935,140,'SUBTRACT',attr('contact','FLOAT',160),
              new('GeometryNodeInputSceneTime',-1180,-55).outputs['Frame'])
    u=op(-730,140,'DIVIDE',before,duration*FPS,clamp=True)
    drift=op(-515,260,'SCALE',tuple(-a*duration for a in WIND),u,True)
    back=op(-515,-215,'SUBTRACT',1,u)
    fringe=op(-302,-150,'MINIMUM',u,back)
    taper=op(-98,-135,'MULTIPLY',fringe,36.,clamp=True)
    geometry=op(113,-85,'SCALE',attr('taper','FLOAT_VECTOR',-420),taper,True)
    total=op(326,18,'ADD',drift,geometry,True)
    move=new('GeometryNodeSetPosition',550,320)
    link(total,move.inputs['Offset'])
    link(new('NodeGroupInput',311,365).outputs[0],move.inputs[0])
    link(move.outputs[0],new('NodeGroupOutput',801,360).inputs[0])
    ob.modifiers.new(PREFIX+'fall','NODES').node_group=ng


def drop_train(name,source,release,zfloor,rad,motion,bead,bead_delay=7):
    """Grow the neck separately and collapse it into a recoiling lens."""
    x,y,z=source
    dx,dy=motion
    bulb=obj(name+' bead',bead[0],source)
    bulb.visible_shadow=False
    for f,r,length in [(-bead_delay,0,0),(-bead_delay*.62,.64,.33),
                       (-bead_delay*.28,.95,.74),(-min(.38,bead_delay*.19),1.,1.08),(0,.95,1.33),
                       (.34,.53,.21),(.62,.27,.085),(1.4,0,0)]:
        key(bulb,release+f,sc=(r*rad,r*rad,rad*length))
    linear(bulb)
    ob=obj(name+' bead in flight',bead[1])
    ob.visible_shadow=False
    z-=rad*2.62
    duration=sqrt(2*(z-zfloor)/9.81)
    stop=duration*FPS
    key(ob,release-.12,(x,y,z),ORIGIN)
    for f in [0,.42]+list(range(1,math.ceil(stop)))+[stop]:
        t=f/FPS
        dist=4.905*t*t
        tail=1.0+.58*exp(-19*t)+min(.018,9.81*t*.0031)/rad
        r=rad*(.98+.054*sin(55*t))
        # Flatten the bottom at contact to keep the last sample above the floor.
        vertical=min(tail*rad,max(.00014,(z-dist-zfloor)*.87))
        key(ob,release+f,(x+dx*t,y+dy*t,max(z-dist,zfloor+vertical)),(r,r,vertical))
    key(ob,release+stop+.12,(x+dx*duration,y+dy*duration,zfloor),ORIGIN)
    linear(ob)
    return release+stop,(x+dx*duration,y+dy*duration,zfloor)


def crown(name,pos,fr,mat,rng,rad,peak,skew=False):
    # A crown spreads, thins, shreds and retreats as the rim turns inside out.
    n=40
    v,f=[],[]
    spikes=rng.randint(6,10)
    phi=rng.random()*tau
    for i in range(n):
        a=i*tau/n
        h=(.22+rng.uniform(.26,.92)*(.5+.5*cos(spikes*a+phi))**2)
        if skew: h*=1+.47*sin(a+.7)
        for r,z in ((.31,0),(.69,.19),(.83+.19*h,h),(1.09,.04),(1.28,0)):
            v.append((r*cos(a),r*sin(a),z))
        for j in range(4):
            k=i*5+j
            nx=((i+1)%n)*5+j
            f.append((k,k+1,nx+1,nx))
    ob=obj(name,shape(name,v,f,mat),pos)
    ob.visible_shadow=False
    for dt,r,h in [(-.1,0,0),(0,.15,.28),(.42,.56,1.),(1.05,.83,.64),(1.87,1,.07),(2.22,1.1,.01),(2.44,0,0)]:
        key(ob,fr+dt,sc=(r*rad,r*rad,peak*h))
    linear(ob)
    return ob


def bead_optics(tag,energy,anchor):
    """Refraction plus two extended-source reflections for the tiny moving lenses.
    The additive glint is restricted to first-hit rays so it can't bounce inside
    the bead or cast light. Keep a dark crescent and a clear transmitted centre.
    """
    s=Shader('EMIT_'+tag)
    c=s.calc
    geo=s.node('NewGeometry')
    view=geo.outputs['Incoming']
    normal=geo.outputs['Normal']
    def half_vector(source):
        light=s.vec('NORMALIZE',s.vec('SUBTRACT',source,geo.outputs['Position']))
        return s.vec('NORMALIZE',s.vec('ADD',view,light))
    def highlight(direction,exponent):
        n=s.node('VectorMath')
        n.operation='DOT_PRODUCT'
        s.wire(n,normal,direction)
        cosine=c('MAXIMUM',0.,n.outputs[1])
        return c('POWER',cosine,exponent)
    direct=highlight(half_vector(anchor),24.)
    edge=highlight(half_vector(B.TUBE_POS),49.)
    t=c('MULTIPLY',s.node('LightPath').outputs['Is Camera Ray'],energy)
    glint=c('MULTIPLY',c('MULTIPLY_ADD',direct,1.86,.052),t)
    hot=s.wire(s.node('Emission'),(1.,.815,.59,1.),glint)
    line=s.wire(s.node('Emission'),(.76,.895,1.,1.),c('MULTIPLY',c('MULTIPLY',t,edge),4.))
    glass=s.node('BsdfGlass')
    glass.inputs['Roughness'].default_value=.036
    glass.inputs['Color'].default_value=(.95,.993,1.,1.)
    glass.inputs['IOR'].default_value=1.333
    return s.surface(s.wire(s.node('AddShader'),glass.outputs[0],s.wire(s.node('AddShader'),hot,line)))


def afterdrops(name,start,fr,mat,rng):
    """A short lived daughter drop from the retracting neck, chasing the main fall."""
    neck=[(.08,-1.),(.6,-.71),(.98,-.28),(.86,.31),(.37,.74),(.08,.99)]
    seed=spindle(name+' castoff',mat,neck,9)
    ob=obj(name+' castoff',seed)
    ob.visible_shadow=False
    r=rng.uniform(.00114,.00155)
    for f,k in [(-.1,0),(.38,1.),(.88,1.),(1.55,.94),(2.28,.91),(3.63,.83),(4.72,.66),(6.5,0)]:
        t=f/FPS
        pos=Vector(start)+Vector((.016*t,-.013*t,-.0025-.042*t-4.905*t*t))
        key(ob,fr+f+.89,pos,(k*r,k*r,k*(r+.023*t)))
    linear(ob)


def ladle_meniscus(mat):
    """A thin lens left at the lowest spot between releases."""
    meniscus=[(.14,-.94),(.62,-.63),(.96,-.25),(1.,.36),(.62,.77)]
    ob=obj('ladle meniscus',spindle('clinging lens',mat,meniscus,18),B.LADLE_TIP)
    ob.visible_shadow=False
    for fr in DROPS:
        for f,z,w in [(-8,.00175,.00306),(-.1,.00241,.00382),(.64,.00079,.00195),
                      (1.27,.00104,.00214),(2.8,.00074,.00182)]:
            key(ob,fr+f,sc=(1.08*w,w,z))


def feed_ladle(mat):
    """Runoff collects on the rolled edge before spilling over its low point.
    Use the cross section of the hammered lip, centred on the survey anchor.
    """
    film=spindle('beaded rim',mat,[(.08,-1.),(.62,-.84),(.97,-.29),
                                  (1.,.18),(.68,.63),(.08,.86)],12)
    rng=random.Random(LADLE_SEED+70)
    def contact(x):
        # Lower arc in mm. A shallow dent holds the film to the near edge.
        z=71.15*(1-sqrt(1-(x/72.6)**2))-.018*x*exp(-(x/24)**2)
        y=-.88+.076*x*exp(-(x/17)**2)-1.52*(1-exp(-(x/23)**2))
        return Vector(B.LADLE_TIP)+.001*Vector((x*cos(.63)-y*sin(.63),x*sin(.63)+y*cos(.63),z))
    for i,x in enumerate((-47,-36,-31.5,-13,8.4,18.6,39,43.2)):
        ob=obj('rim dew %02d'%i,film,contact(x))
        ob.visible_shadow=False
        r=rng.uniform(.00065,.00148)
        ob.scale=(r*rng.uniform(1.23,1.83),.91*r,r)
        ob.rotation_euler=(.1,-math.asin(x/72.6),.63)
    for i,(fr,x) in enumerate(zip(DROPS,(-40.,31.,-29.))):
        ob=obj('feeding bead %02d'%i,film)
        ob.visible_shadow=False
        for dt,u,k in [(-21,1.,0),(-16,.9,.62),(-12,.65,1.),(-10,.61,1.),
                       (-8,.54,1.),(-4,.17,.94),(-2,0,.45),(-1,0.,0)]:
            a=x*u
            r=(.00187+.00029*sin(i*1.67))*k
            key(ob,fr+dt,contact(a),(r*(1.44+.38*cos(dt)),r,r*1.14),
                (0,-math.asin(a/72.6),.63))
    # The neck thins, stretches, pinches, and recoils towards the ladle.
    neck=spindle('thin water bridge',mat,[(.39,-1.),(.25,-.94),(.111,-.75),
                    (.094,-.52),(.137,-.22),(.38,-.04),(.81,0.)],10)
    for fr in DROPS:
        ob=obj('capillary bridge',neck,B.LADLE_TIP)
        ob.visible_shadow=False
        for dt,r,h in [(-.36,0.,0.),(0.,.0029,.007),(.32,.0027,.0084),
                       (.54,.0023,.0099),(.67,.0017,.0085),(.93,.00155,.003),(1.2,0.,0.)]:
            key(ob,fr+dt,sc=(r,r,h))
        linear(ob)


def drops():
    rng=random.Random(LADLE_SEED)
    waterdrop=bead_optics('ladle drip',2.4,B.WEST)
    ladle_meniscus(waterdrop)
    feed_ladle(waterdrop)
    neck=[(.04,-3.24),(.65,-3.),(.94,-2.61),(1,-2.21),(.89,-1.72),(.57,-1.17),
          (.36,-.61),(.49,-.21),(1.25,.15),(.92,.45),(.04,.48)]
    ball=[(.05,-1),(.54,-.84),(.88,-.47),(1,-.08),(.93,.33),(.74,.62),(.47,.855),(.08,1.04)]
    bead=spindle('neck',waterdrop,neck,16),spindle('flight',waterdrop,ball,16)
    seed=spindle('spray',waterdrop,ball,7)
    for i,fr in enumerate(DROPS):
        hit,pos=drop_train('ladle %d'%i,B.LADLE_TIP,fr,B.FLOOR+.00025,
                           (.00282,.00308,.00265)[i],(.012+i*.008,-.016+i*.023),bead,(16,11,15)[i])
        afterdrops('ladle %d'%i,B.LADLE_TIP,fr,waterdrop,rng)
        crown('kick %d'%i,pos,hit,waterdrop,rng,.014,.013,True)
        for j in range(N_SAT[i]):
            ob=obj('splash seed',seed)
            ob.visible_shadow=False
            a=rng.uniform(0,tau)
            u=rng.uniform(.26,.92)
            vz=rng.uniform(.25,.74)
            r=rng.uniform(.00027,.00094)
            for k in range(9):
                t=k/8.*2*vz/9.81
                xy=.005+u*t
                loc=Vector(pos)+Vector((xy*cos(a),xy*sin(a),vz*t-4.905*t*t))
                key(ob,hit+t*FPS,loc,(r,r,1.2*r) if k not in (0,8) else ORIGIN)
            linear(ob)
    rng=random.Random(EAVE_SEED)
    for j,x in enumerate(B.EAVE_X):
        out=bead_optics('tin runoff '+str(j),1.34,(B.WEST,B.EAST)[j])
        bead=spindle('eave neck',out,neck,8),spindle('eave drop',out,ball,9)
        for i,fr in enumerate(EAVES[j]):
            # The corrugated sheet is 13 mm lower in the trough.
            start=(x+rng.uniform(-.004,.004),B.HOOD_LIP_Y,B.HOOD_LIP_Z-.0135)
            delay=10 if (i,j) in HALTING_BEADS else rng.uniform(2,5)
            drop_train('lip %d.%02d'%(j,i),start,fr,B.ROAD_Z,.002*rng.uniform(.86,1.1),
                       (rng.uniform(.035,.132),rng.uniform(-.32,-.05)),bead,delay)
            if i in TWINS:
                drop_train('twin %d.%d'%(j,i),start,fr+.82,B.ROAD_Z,.00128,
                           (-.042,-.08),bead,1.34)


# ------------ pools
def travelling_wave(tag,rng,mat,broken,echo):
    """Parallel specular lips either side of a trough. The next ripple runs inside."""
    v,f=[],[]
    n=62 if not broken else 70
    phi=rng.uniform(0,tau)
    h=rng.uniform(.7,1.18)
    ecc=rng.uniform(.96,1.025)
    for i in range(n):
        u=i*tau/n
        wiggle=.013*sin(5*u+phi)+.011*sin(3*u-phi)+rng.uniform(-.008,.008)
        q=h*(.80+.21*cos(7*u+2*phi)+.15*cos(15*u)+.18*sin(4*u-phi)+.095*cos(22*u-phi))
        if broken:
            q*=max(0.,min(1.,.8+sin(3*u+phi)+.53*sin(7*u-phi)))
        # The slower trailing wavelets catch different parts of the sky.
        shift=.031*sin(3*u+phi)+.015*cos(5*u-phi)
        profile=[(.627,-.26),(.684,.46),(.737,.63),(.811,-.31),
                 (.859,-.22),(.915,.83),(.957,1.02),(.998,-.32)]
        if echo:
            profile[:0]=[(.386,-.13),(.478,.37+.23*cos(4*u+phi)),(.566,-.26)]
        m=len(profile)
        for r,z in profile:
            rr=r+wiggle+(1-r)*shift
            v.append((rr*cos(u),rr*sin(u)*ecc,z*q))
        for j in range(m-1):
            a=i*m+j
            b=((i+1)%n)*m+j
            f.append((a,a+1,b+1,b))
    return shape(tag,v,f,mat)


def rain_film():
    """Reflect where the crest is steep, let the undisturbed pool show between."""
    s=Shader('EMIT_sky on a wave')
    # Cutting off both sides of each crest keeps the appearance consistent
    # across shallow, uneven puddles. The cool edge is scattered skylight.
    local=s.node('TexCoord').outputs['Object']
    height=s.wire(s.node('SeparateXYZ'),local).node.outputs[2]
    crest=s.calc('MULTIPLY_ADD',height,1.67,.054,clip=True)
    fading=s.node('ObjectInfo').outputs['Alpha']
    f=s.calc('MULTIPLY',fading,crest)
    normal=s.node('NewGeometry').outputs['Normal']
    ny=s.wire(s.node('SeparateXYZ'),normal).node.outputs[1]
    tilt=s.calc('MULTIPLY_ADD',ny,-5.6,.38,clip=True)
    fac=s.calc('MULTIPLY',f,.91)
    reflect=s.node('BsdfAnisotropic')
    reflect.inputs['Roughness'].default_value=.066
    reflect.inputs['Color'].default_value=(.53,.57,.61,1.)
    rim=s.wire(s.node('Emission'),(.67,.82,1.,1),s.calc('MULTIPLY_ADD',tilt,.39,.018))
    lit=s.wire(s.node('AddShader'),rim,reflect.outputs[0])
    pas=s.node('BsdfTransparent').outputs[0]
    return s.surface(s.wire(s.node('MixShader'),fac,pas,lit))


def rebound_meshes():
    # Only the largest hits throw a return jet after the crown collapses.
    film=water('rebound',.18,.05)
    column=spindle('capillary spike',film,[(1.,-.03),(.74,.16),(.34,.35),(.24,.66),
                    (.34,.84),(.22,.966),(.04,1.)],10)
    pin=spindle('splash pin',film,[(.08,-1.),(.83,-.73),(.99,-.24),(.82,.41),(.06,1.)],7)
    return column,pin


def rebound(pos,fr,rng,forms):
    # Normal recoil, then two or three beads peel off the tilted jet.
    column,pin=forms
    start=fr+rng.uniform(.36,.82)
    az=rng.uniform(0,tau)
    h=rng.uniform(.008,.018)
    spine=obj('recoil',column,pos)
    spine.visible_shadow=False
    spine.rotation_euler=(.115,.028,az)
    for f,r,z in [(-.1,0,0),(.22,.0033,.48),(.61,.0047,1),(.85,.0048,.82),
                  (1.13,.0052,.26),(1.74,.0067,.02),(1.84,0,0)]:
        key(spine,start+f,sc=(r,r,z*h))
    linear(spine)
    for i in range(rng.choice(SPLASH_PINS)):
        seed=obj('needle spray',pin)
        seed.visible_shadow=False
        angle=az+(i-1)*rng.uniform(1.,2.8)
        radial=rng.uniform(.085,.42)
        vz=rng.uniform(.17,.48)
        z0=.79*h
        flight=(vz+sqrt(vz*vz+19.62*z0))/9.81
        rad=rng.uniform(.00051,.00112)
        for k in range(8):
            t=flight*k/7
            xy=radial*t+.002*i
            loc=Vector(pos)+Vector((cos(angle)*xy,sin(angle)*xy,z0+t*(vz-4.905*t)))
            key(seed,start+.45+.079*i+t*FPS,loc,(rad,rad,rad*1.44) if 0<k<7 else ORIGIN)
        linear(seed)


def pools():
    """Fire staggered packets at different sites on each sweep."""
    rng=random.Random(RING_SEED)
    jets=rebound_meshes()
    splash_rng=random.Random(RECOIL_SEED)
    film=rain_film()
    splash=water('white caps',.084,.082)
    variants=[travelling_wave('wave packets',rng,film,i<5,i in (0,2,5,7,10,14)) for i in range(15)]
    ripples=[]
    for i in range(N_EVENTS):
        v=rng.randrange(5) if i<N_BROKEN else rng.randrange(5,15)
        ob=obj('break %02d'%i,variants[v])
        ob.visible_shadow=False
        ob.visible_diffuse=False
        ob.rotation_euler.z=tau*rng.random()
        ripples.append(ob)
    impacts=[]
    # No moving sheets or extra water plane. All crests fit inside .70 of
    # the contracted pool ellipse. Pair a few hits in each cloud.
    ends=[]
    for step,onset in enumerate(SHOWER_STARTS):
        centres=[]
        for i in range(N_EVENTS-N_PAIRS):
            ix=rng.choices(range(len(B.POOLS)),[5,11,6,1,2,6])[0]
            x,y,rx,ry=B.POOLS[ix]
            a=rng.uniform(0,tau)
            d=sqrt(rng.random())*.547
            dx,dy=rx*d*cos(a),ry*d*sin(a)
            if ix==5 and i%5==1:
                dx=-abs(dx)
            if ix in (1,2,5):
                # Spread the projected scatter across more than one course
                # of paving, including the narrow band just over the sill.
                dy=ry*.55*math.sin(a)*math.sqrt(1.-(dx/(rx*.59))**2)
            t0=onset+rng.uniform(0,31.8)
            centres.append((x+dx,y+dy,rx,ry,abs(dx),abs(dy),t0))
            if i<N_PAIRS:
                sign=-1 if dx>0 else 1
                dx+=sign*rng.uniform(.071,.184)
                dy+=.029*cos(a)
                centres.append((x+dx,y+dy,rx,ry,abs(dx),abs(dy),t0+rng.uniform(.46,3.8)))
        for i,(x,y,rx,ry,dx,dy,t0) in enumerate(centres):
            ob=ripples[i]
            span=rng.uniform(13.5,20.4)
            # Avoid resetting a still-travelling wave if the bursts coincide.
            if step: t0=max(t0,ends[i]+1.)
            if t0>120.5: continue
            if not step: ends.append(t0+span)
            else: ends[i]=t0+span
            reach=rng.uniform(.116,.219)
            while math.hypot((dx+reach*1.076+.005)/rx,(dy+reach*1.076)/ry)>.70 and reach>.01:
                reach*=.96
            magnitude=rng.uniform(.00116,.00274)
            if i<CROWNS_PER_SHOWER:
                rebound((x,y,B.POOL_Z),t0,splash_rng,jets)
                crown('spout',(x,y,B.POOL_Z),t0,splash,rng,
                      rng.uniform(.012,.021),rng.uniform(.013,.026),i<3)
            impacts.append((x,y,t0))
            for dt,r,h in [(-.01,0,0),(0,.055,.42),(.08,.18,1.),(.29,.43,.71),
                           (.58,.714,.43),(.86,.928,.202),(.985,1,.014),(1,1,0),(1.01,0,0)]:
                ob.color=(1,1,1,min(1.,h*2.85))
                ob.keyframe_insert("color",frame=t0+dt*span,index=3)
                a=reach*r
                dz=-.000045 if h else -.00034
                key(ob,t0+dt*span,(x+.004*dt,y,B.POOL_Z+dz),(a,a,magnitude*h))
    for o in ripples: linear(o)
    return impacts


# ------------ insects
def wing_surface(name,root,side,size,hind,palette):
    """Cupped, scalloped wings. The cream band breaks above a small discal mark."""
    v,f,m=[],[],[]
    nu,nv=26,14
    for i in range(nu+1):
        u=i/nu
        width=(.3+3.9*u)*max(.003,1.-u**5)**.52
        if hind: width=(.29+2.96*u)*max(.001,1-u**3)**.46
        for j in range(nv+1):
            t=j/nv
            if hind:
                x=.28+4.55*u-.61*t*t*u
                y=-.32-1.15*u+(.39-t)*width*1.7
            else:
                x=.28+7.85*u-.94*t*t*u+.07*sin(j*2.67)*u**3
                y=.81+1.46*u+(.44-t)*width*1.47
            z=(.095 if not hind else -.21)+.36*sin(pi*u)*sin(pi*t)+.46*u*u*(.8-t)+.035*sin(t*33)*u
            v.append((x*side*size,y*size,z*size))
            if i and j:
                k=i*(nv+1)+j
                f.append((k-nv-2,k-nv-1,k,k-1))
                a=0 if not hind else 1
                if u>.915+.044*sin(j): a=2
                elif .67+.035*sin(.8*j)<u<.755+.052*sin(.83*j): a=1
                elif u<.16: a=2
                if not hind and ((u-.56)/.105)**2+((t-.39)/.185)**2<1.: a=2
                m.append(a)
    me=shape(name,v,f,palette[0])
    for mat in palette[1:]: me.materials.append(mat)
    me.polygons.foreach_set('material_index',m)
    wing=obj(name,me)
    wing.parent=root
    return wing


def moth(i,palette,bodymat):
    rng=random.Random(BUG_SEED+323*i)
    root=obj('lappet moth %d'%i,None)
    root.empty_display_size=.013
    lamp=(B.WEST,B.EAST)[i%2]
    size=(.00242,.00221,.00164)[i]
    scales=shared._mat(PREFIX+'pile '+str(i),'#977446' if not i else '#997D54',.88)
    eye=shared._mat(PREFIX+'compound eye','#281E16',.163)
    profile=[(.1,-3.68),(.55,-3.19),(.81,-1.75),(.68,-.25),(.96,.33),(1.06,.94),
             (.77,1.65),(.49,1.81),(.7,1.98),(.62,2.48),(.33,2.74)]
    trunk=obj('tufted thorax',spindle('fur',scales,profile,14))
    trunk.parent=root
    trunk.rotation_euler.x=-1.42
    trunk.scale=(size,)*3
    period=(1.58,1.39,1.71)[i]
    for side in (-1,1):
        facet=obj('ocellus',spindle('facet',eye,[(.14,-1.),(.86,-.48),(1,0),(.87,.49),(.14,1.)],8))
        facet.parent=root
        facet.location=Vector((.52*side,2.39,.24))*size
        facet.scale=(size*.284,)*3
        feeler=[(side*size*(.42+1.86*t),size*(2.41+3.87*t),size*(.28+1.15*sin(t*2.69))) for t in [0,.22,.48,.75,1]]
        shared._wire(PREFIX+'feeler',root,bodymat,feeler,size*.048)
        for j in range(3):
            tip=(1.55+.39*j,2.53-2.5*j,-1.71-.3*j)
            pts=[(.41,.88-.71*j,-.19),(.96,.56-.82*j,-1.1),(tip[0]*.76,tip[1]*.87,-1.48),tip]
            shared._wire(PREFIX+'tarsus',root,bodymat,[(side*size*x,size*y,size*z) for x,y,z in pts],size*.058)
        for hind in (False,True):
            wing=wing_surface('hindwing' if hind else 'forewing',root,side,size,hind,palette)
            for j in range(-4,333):
                fr=j*.38
                # Forewings lead. Include pauses in the downbeat while banking.
                phase=tau*(fr/period-.024*hind)+.43*sin(fr*.28+i)+.83*i
                u=.5+.5*cos(.21*fr+i*5)
                opening=.255+.77*sin(phase)*(.65+.51*u)
                stroke=.13+.22*cos(phase)
                flight=max(0.,min(1.,(fr-16.)/4.)) if i==2 else 1.
                if i==2:
                    opening=opening*flight+(1.-flight)*(1.21+.027*sin(fr*1.31))
                    stroke=stroke*flight-.36*(1.-flight)
                key(wing,fr,rot=(flight*.17*cos(phase),-side*opening,side*(stroke-.16*hind)))
            linear(wing)
    # Pause and dive past the opal. Distances here are in lamp-local metres.
    for f,x,y,z,a in MOTH_ARCS[i]:
        rot=(pi/2,0,pi) if i==2 and f<=16 else (rng.uniform(.36,.92),rng.uniform(-.61,.64),a)
        key(root,f,Vector(lamp)+Vector((x,y,z)),rot=rot)


def insects():
    rng=random.Random(BUG_SEED)
    bodymat=shared._mat(PREFIX+'thorax','#53362A',.53)
    powder=shared._mat(PREFIX+'EMIT_pale scales','#EEE1BE',.83,emit=((1,.84,.63),.23))
    cream=shared._mat(PREFIX+'moth buff','#B79165',.88)
    line=shared._mat(PREFIX+'moth umber','#765438',.81)
    dust=shared._mat(PREFIX+'EMIT_midge wing','#C7B28B',.43,emit=((1,.84,.65),1.05))
    tawny=shared._mat(PREFIX+'tawny margin','#C88654',.73)
    for i in range(N_MOTHS):
        moth(i,[powder,cream,line] if i<2 else [cream,powder,tawny],bodymat)
    body=spindle('abdomen',bodymat,[(.12,-1),(.73,-.52),(.56,.07),(1,.4),(.82,.65),(.47,1)],8)
    for i in range(N_GNATS):
        lamp=(B.WEST,B.EAST)[i%2]
        root=obj('midge %02d'%i,None)
        root.empty_display_size=.004
        r=rng.uniform(.00047,.00078)
        abdomen=obj('midge hull',body)
        abdomen.parent=root
        abdomen.rotation_euler.x=-1.28
        abdomen.scale=(r,r,3.85*r)
        for side in (-1,1):
            pts=[(.51,1.,0),(3.9,1.34,.37),(6.43,1.22,.13),(7.07,.55,.01),
                 (6.4,-.51,.09),(4.86,-1.29,.23),(2.66,-.85,.41),(.56,-.26,0)]
            v=[(side*r*x,r*y,r*z) for x,y,z in pts]
            wing=obj('midge foil',shape('wing',v,[tuple(range(len(v)))],dust))
            wing.parent=root
            for f,d in [(0,-.46),(.61,1.09),(1.19,-.46)]:
                key(wing,f+.17*i,rot=(0,side*d,-.28*side))
            linear(wing,True)
        phi=rng.uniform(0,tau)
        speed=rng.uniform(4.25,8.36)*(-1 if i%3 else 1)
        for f in range(-1,125,2):
            t=(f-1)/FPS
            # Brief hovers interrupt each orbit.
            chase=t-.132*sin(5.9*t+.83*phi)
            a=phi+speed*chase+.25*sin(8.21*t-phi)
            sally=exp(-((f-24-i*7)/10)**2) if i in (1,3,7,10,12) else 0
            size=.147+.054*cos(4*t-phi)+.029*cos(12*t+phi)+.157*sally
            d=Vector((size*cos(a),size*.71*sin(a),-.124+.056*sin(7*t+phi)+.03*sin(12*t-phi)-.168*sally))
            d.x+=.013*sin(t*19.24+phi)
            d.z+=.009*sin(t*25.1+.81*phi)
            key(root,f,Vector(lamp)+d,rot=(.32*sin(4*a),.42*cos(a*1.4),a+(pi if speed<0 else 0)))

# ------------ drifting flour
def flour_light(tag,grain,glint):
    """Scattering by dry flour. Hot sides turn up as a flake banks under the tube."""
    s=Shader('EMIT_'+tag)
    chalk=shared.linear(grain)+(1.,)
    dot=s.node('VectorMath')
    dot.operation='DOT_PRODUCT'
    side=Vector(B.TUBE_POS)-Vector((B.FOLDS[2][0],B.FOLDS[2][1],B.FOLD_Z+.04))
    s.wire(dot,s.node('NewGeometry').outputs['Normal'],tuple(side.normalized()))
    inc=s.calc('ABSOLUTE',dot.outputs[1])
    lobe=s.calc('POWER',inc,2.4)
    lift=s.calc('MULTIPLY_ADD',lobe,glint,.055)
    edge=s.wire(s.node('Emission'),(1.,.87,.63,1.),lift)
    back=s.wire(s.node('BsdfTranslucent'),chalk)
    front=s.wire(s.node('BsdfDiffuse'),chalk)
    lit=s.wire(s.node('MixShader'),.35,front,back)
    visible=s.node('ObjectInfo').outputs['Alpha']
    pas=s.node('BsdfTransparent').outputs[0]
    return s.surface(s.wire(s.node('MixShader'),visible,pas,s.wire(s.node('AddShader'),lit,edge)))


def flour_clump(label,mat,grain,rng,flake):
    # Creased wafer with an asymmetric crust of clinging granules.
    v,f,indices=[],[],[]
    def lobe(pos,rx,ry,rz,n,material):
        k=len(v)
        x,y,z=pos
        v.extend([(x+rx*.22,y-ry*.13,z+rz),(x-.12*rx,y,z-rz*.77)])
        for j in range(n):
            a=tau*(j+.24*rng.random())/n
            r=rng.uniform(.69,1.14)
            v.append((x+rx*r*cos(a),y+ry*r*sin(a),z+rz*(.42*cos(a*3)+rng.uniform(-.31,.35))))
            f.extend([(k,k+j+2,k+(j+1)%n+2),(k+1,k+(j+1)%n+2,k+j+2)])
            indices.extend([material,material])
    if flake:
        # Compression makes a darker crumb, with a loose, brighter edge.
        # Pack clusters on a curve, then adhere smaller grains to their
        # exposed vertices. Vary the spacing and fracture on one side.
        bend=rng.uniform(-.61,.57)
        for j in range(4):
            dx=(j-1.5)*.444
            dy=dx*dx*bend+rng.uniform(-.12,.13)
            dz=.16*sin(4.*dx)
            r=rng.uniform(.34,.55)
            lobe((dx,dy,dz),r,r*rng.uniform(.7,1.45),r*.73,10,0)
        for pt in rng.sample(v,rng.randint(13,21)):
            r=rng.uniform(.115,.307)
            lobe(pt,r,r*rng.uniform(.71,1.34),r*.85,rng.randint(5,8),rng.choice((1,1,0)))
        for pt in rng.sample(v,17):
            r=rng.uniform(.068,.157)
            lobe(pt,r,r*.84,r*.73,5,1)
    else:
        lobe((0,0,0),1.,.78,.82,7,0)
        lobe((.52,.36,.14),.52,.71,.49,6,1)
    me=shape(label,v,f,mat,False)
    me.materials.append(grain)
    me.polygons.foreach_set('material_index',indices)
    return me


def dust_position(t,phase,vx,vy,fall,w):
    # Loose skin rocks on a light convection current, periodically checking
    # its descent. Two components of the gust are shared across the board.
    return Vector((vx*t+.0049*sin(t*3.64*w+phase)+.0043*cos(t*2.41),
                   vy*t+.0057*sin(t*2.31*w+phase)+.003*sin(t*3.3),
                   -fall*t+.0039*cos(t*3.66*w+phase)+.0027*cos(2.42*t)))


def flour():
    rng=random.Random(FLOUR_SEED)
    grain_rng=random.Random(FLOUR_SEED+1)
    bran=flour_light('dusting flour','#E3C99C',.46)
    starch=flour_light('suspended starch','#F7ECDC',.45)
    grain=flour_light('powdered edge','#F1DFC7',.42)
    low,high=B.FLOUR_AIR
    # Preferred passages through the moving focal plane. Local offsets (mm)
    # from the near, low corner of the permitted air. Height stays clear of
    # the skins, lower paths fall into the slot between board and china.
    original=rng,grain_rng
    for i in range(N_FLAKES+N_MOTES):
        if i==9:
            rng,grain_rng=random.Random(FLOUR_SEED+4),random.Random(FLOUR_SEED+5)
        elif i==N_FLAKES:
            rng,grain_rng=original
        flake=i<N_FLAKES
        label='shard' if flake else 'starch'
        me=flour_clump(label,bran if flake else starch,grain,grain_rng,flake)
        ob=obj(label+' %02d'%i,me)
        ob.visible_shadow=False
        ph=rng.uniform(0,tau)
        w=rng.uniform(.75,1.39)
        r=rng.uniform(.000067,.00015)
        motion=(ph,rng.uniform(.014,.039),rng.uniform(-.004,.004),rng.uniform(.007,.016),w)
        if flake:
            frame,dx,dy,dz,radius,wind,sink=FLOUR_PASS[i]
            motion=(ph,.001*wind,motion[2],.001*sink,w)
            aim=Vector(low)+Vector((dx,dy,dz))*.001
            r=radius*1.e-6
        else:
            frame=rng.randint(1,110)
            aim=Vector((rng.uniform(1.205,1.345),rng.uniform(low[1]+.009,high[1]-.016),rng.uniform(1.017,1.059)))
        paths=[]
        offset=aim-dust_position((frame-1)/FPS,*motion)
        for fr in range(-2,124,2):
            t=(fr-1)/FPS
            x,y,z=offset+dust_position(t,*motion)
            if flake and i in (1,5,7,9):
                # Air passing through the narrow slot rolls back up the board edge.
                y=low[1]+.012+.010*math.tanh((y-low[1]-.012)*94)
                clear=low[2]
            else:
                clear=B.BOARD_TOP+.036
            # Dissolve into the quieter air gradually, no hard boundary at the edge.
            y=max(y,low[1]+.009) if not flake else y
            border=min(high[2]-z,z-clear,x-low[0],(y-low[1])*3.,high[0]-x,high[1]-y)
            fade=min(1,max(0.,border/.009))
            alpha=fade*fade*(3.-2.*fade)
            size=(.83+.17*alpha)*r
            ob.color=(1.,1.,1.,alpha)
            ob.keyframe_insert('color',frame=fr,index=3)
            pos=[max(a+.00048,min(b-.00048,q)) for q,a,b in zip((x,y,z),low,high)]
            paths.append((fr,pos,alpha))
            # Large scraps rock more slowly, speed up briefly as they shed.
            spin=3.26 if flake else 4.1
            a=ph+w*t*spin+.42*sin(6.*t+ph)
            if i in FLOUR_SPLIT:
                a+=.57*math.tanh((fr-FLOUR_SPLIT[i][0])*.61)
            key(ob,fr,pos,(size,)*3,(a,.51*a+.94*sin(4.6*t+ph),ph-t*1.88))

        if i in FLOUR_SPLIT: shed(i,paths,grain)


def shed(parent_no,paths,mat):
    """Finer grains shaken off a few larger clumps. Travel in the same draft
    then separate, with the lighter grains settling less rapidly.
    """
    rng=random.Random(FLOUR_SEED+parent_no+100)
    begin,count=FLOUR_SPLIT[parent_no]
    for k in range(count):
        me=flour_clump('sift',mat,mat,rng,False)
        flake=obj('shed %d.%d'%(parent_no,k),me)
        flake.visible_shadow=False
        radius=rng.uniform(.000098,.000162)
        rate=Vector((rng.uniform(-.007,.0006),rng.uniform(-.006,.005),rng.uniform(.002,.009)))
        for fr,pos,light in paths:
            t=max(0.,(fr-begin-k*2.)/FPS)
            p=Vector(pos)+rate*t
            p.y+=.00082*sin(t*7.2)
            p.z+=.00096*sin(t*5.27)
            for j,(lo,hi) in enumerate(zip(*B.FLOUR_AIR)):
                p[j]=max(lo+.00028,min(hi-.00028,p[j]))
            visibility=min(1.,9.*t,max(0.,1.86-t*1.35))*light
            flake.color=(1,1,1,visibility)
            flake.keyframe_insert('color',frame=fr,index=3)
            key(flake,fr,p,(radius,)*3,(k+t*5,t*4,4*t))


def air():
    """Very fine lint passing through the opal light and crossing the thermals.
    A few glint on the turn, most are well below a pixel. Bake a separate
    stream for each source, avoiding hundreds of individual object actions.
    """
    from mathutils import Euler
    rng=random.Random(7931)
    mats=[]
    for i,(color,power) in enumerate((('#C7AC8C',.043),('#E5D8C4',.12),('#F2DEB8',.47))):
        s=Shader('EMIT_suspended lint '+str(i))
        chalk=shared.linear(color)+(1.,)
        trans=s.wire(s.node('BsdfTranslucent'),chalk)
        front=s.wire(s.node('BsdfDiffuse'),chalk)
        scattering=s.wire(s.node('MixShader'),.57,front,trans)
        light=s.wire(s.node('Emission'),(1.,.86,.66,1.),power)
        mats.append(s.surface(s.wire(s.node('AddShader'),scattering,light)))
    for k,(source,n,width,depth,h) in enumerate((
           (B.WEST,112,.34,.27,.55),(B.EAST,108,.32,.26,.49),
           (B.POT_RIM,43,.29,.22,.54),(B.SEAM,37,.19,.13,.33))):
        faces,indices,particles=[],[],[]
        thermal=k>=2
        for i in range(n):
            m=rng.choices(range(3),[54,36,10])[0]
            a=rng.uniform(0,tau)
            r=sqrt(rng.random())
            z=rng.uniform(.21 if thermal else .118,h)
            p=Vector((r*width*cos(a),r*depth*sin(a),z if thermal else -z))
            if k==3: p.x+=.152
            rad=rng.uniform(.00024,.00072)*(1.34 if m==2 else 1.)
            length=rng.uniform(.74,1.43)*rad
            corners=[Vector(q) for q in ((length,0,0),(.11*rad,.72*rad,0),(-length,0,0),
                          (0,-.54*rad,0),(.18*rad,0,rad*.52),(-.13*rad,.2*rad,-rad*.47))]
            start=i*6
            for j in range(4):
                j1=start+j
                j2=start+(j+1)%4
                faces.extend(((j1,j2,start+4),(j2,j1,start+5)))
                indices.extend([m,m])
            speed=Vector((rng.uniform(.011,.035),rng.uniform(-.009,.011),
                          rng.uniform(.018,.053) if thermal else rng.uniform(-.012,.021)))
            particles.append((p,speed,corners,rng.uniform(0,tau),rng.uniform(1.71,5.41)))
        def pose(fr):
            verts=[]
            t=(fr-60)/FPS
            for pos,velocity,corners,ph,spin in particles:
                eddy=Vector((.022*sin(2.65*t+ph),.018*sin(t*1.86+ph),.015*cos(t*2.31+ph)))
                loc=pos+t*velocity+eddy
                rot=Euler((ph+t*spin,2*ph+.87*t*spin,t*.73+ph)).to_matrix()
                for v in corners: verts.append(loc+rot@v)
            return verts
        name='sidelit air '+str(k)
        me=shape(name,pose(0),faces,mats[0],False)
        for m in mats[1:]: me.materials.append(m)
        me.polygons.foreach_set('material_index',indices)
        ob=obj(name,me,source)
        ob.visible_shadow=False
        ob.visible_diffuse=False
        ob.shape_key_add(name=PREFIX+'rest',from_mix=False)
        me.shape_keys.name=PREFIX+name
        for fr in range(4,125,4):
            sk=ob.shape_key_add(name=PREFIX+'drift '+str(fr),from_mix=False)
            sk.data.foreach_set('co',[q for v in pose(fr) for q in v])
            for f,w in ((fr-4,0.),(fr,1.),(fr+4,0.)):
                sk.value=w
                sk.keyframe_insert('value',frame=f)
        linear(me.shape_keys)


def build():
    global group
    group=bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(group)
    plumes()
    drops()
    drizzle(pools())
    insects()
    air()
    flour()
