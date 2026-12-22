"""The first mark | eastern light through a break in rain at 06:06.
All corrections are in scene-linear light. No per-view switches or runtime code.
"""
import math
import random
import bpy
from mathutils import Vector
import base
import shared
import assets
import sky
import filmlook

# Scene exposure, relative source levels and colour of the haze at infinity
EXPOSURE = .53
SKY = .373
SUN = 8.12
FOG = (.076,.105,.145,1.)
DISTANCE = 15900.
AIR = True
GLASS = True

def _light(sc, name, kind, loc, dest, col, power, size, height=None, spread=None):
    d = bpy.data.lights.new('LOOK_'+name, kind)
    ob = bpy.data.objects.new(d.name,d)
    sc.collection.objects.link(ob)
    ob.location=loc
    ob.rotation_euler=(Vector(dest)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    d.energy=power
    d.color=col
    if kind=='SUN':
        d.angle=math.radians(size)
    elif kind=='AREA':
        d.shape='RECTANGLE' if height else 'DISK'
        d.size=size
        if height:
            d.size_y=height
        if spread:
            d.spread=math.radians(spread)
    return ob

def _arrange_world(tree):
    """Lay out the shader from inputs to output, exposing the moving layers."""
    sources={n:[] for n in tree.nodes}
    for link in tree.links:
        sources[link.to_node].append(link.from_node)
    depth={}
    def visit(node, rank):
        if depth.get(node,-1)>=rank:
            return
        depth[node]=rank
        for child in sources[node]:
            visit(child,rank+1)
    visit(next(n for n in tree.nodes if n.type=='OUTPUT_WORLD'),0)
    lanes={}
    for n in tree.nodes:
        rank=depth.get(n,0)
        n.hide=not n.label and n.type not in ('TEX_ENVIRONMENT','BACKGROUND','OUTPUT_WORLD')
        lanes.setdefault(rank,[]).append(n)
    for rank, nodes in lanes.items():
        heights=[82 if n.hide else 380 for n in nodes]
        y=sum(heights)/2.
        for n,height in zip(nodes,heights):
            n.location=(-268*rank,y)
            y-=height

def _daybreak(sc):
    """A low, dark edge of cloud and the underside of a higher broken layer.
    Both projected into the world so they also light the set and move in reflections.
    """
    for ob in list(bpy.data.objects):
        if ob.name=='SKY_SUN':
            bpy.data.objects.remove(ob,do_unlink=True)
    w=bpy.data.worlds.new('LOOK_Clearing at sea')
    sc.world=w
    w.use_nodes=True
    w.node_tree.nodes.clear()
    w.cycles.sampling_method='MANUAL'
    w.cycles.sample_map_resolution=768
    t=sky._T(w.node_tree,'LOOK_Sky_')
    M,V,R=t.math,t.vmath,t.ramp
    def add(x,y): return M('ADD',x,y)
    def mul(x,y): return M('MULTIPLY',x,y)
    def mad(x,y,z): return M('MULTIPLY_ADD',x,y,z)
    def tint(rgb,f): return V('MULTIPLY',rgb,f)
    def scale(rgb,f): return V('SCALE',rgb,scale=f)
    def drift(v,h):
        n=t.new('ShaderNodeVectorMath',operation='ADD')
        n.label='Cloud at %dm' % h
        t.link(v,n.inputs[0])
        n.inputs[1].default_value=(0,0,0)
        for i,speed in enumerate(base.WIND_XY):
            sky._ramp(n.inputs[1],'default_value',-speed/(base.FPS*h),i)
        return n.outputs[0]
    def sample(name,vector):
        env=t.new('ShaderNodeTexEnvironment',interpolation='Cubic')
        env.image=assets.image(assets.path(name,'hdri'),'Linear Rec.709')
        env.label=name
        t.link(vector,env.inputs[0])
        return env.outputs['Color']

    v=t.new('ShaderNodeTexCoord').outputs['Generated']
    x,_,z=t.sep(v)
    sun=sky._dir(base.SUN_APPARENT,base.SUN_AZ)
    east=V('DOT_PRODUCT',v,tuple(sun))
    # Compress the shelf in angle. Preserve the bearing of the bright patch.
    az0=60
    mu=.61
    offset=math.radians(base.SUN_AZ-az0)
    center=math.radians(-37.3)+math.atan2(math.sin(offset),math.cos(offset)-mu)
    front=V('DOT_PRODUCT',v,(*base.bearing(az0),0))
    side=V('DOT_PRODUCT',v,(*base.bearing(az0+90),0))
    theta=M('SUBTRACT',center,M('ARCTAN2',side,add(front,-mu)))
    h=mad(M('MAXIMUM',z,-.005),2.24,.025)
    low=drift(t.xyz(M('COSINE',theta),M('SINE',theta),h),6400.)
    bank=sample('belfast_sunset_puresky',low)
    low_tint=t.mix(mul(R(east,.62,1),R(z,.15,.015)),(.272,.439,.701),(1.575,.653,.186))
    bank=tint(bank,low_tint)
    # High bank ends with small scallops. Slivers of warm light under scud.
    sample_v=drift(v,10400.)
    shelf=t.noise(tint(sample_v,(1,1,3.7)),8.1,8,.58).outputs[0]
    gaps=R(add(z,mad(shelf,.156,-.08)),.012,.060)
    copper=mul(R(east,.753,.983),R(z,.098,.012))
    bank=V('ADD',bank,scale((2.84,1.115,.211),mul(copper,R(gaps,1,.15))))
    # Radiance from a torn slit in the base of the bright cloud. Grazing
    # ripples resolve the patch as dashes of reflected copper on the sea.
    slit=add(z,mad(shelf,.049,-.026))
    glint=mul(R(east,.914,.973),R(slit,.031,.011))
    bank=V('ADD',bank,scale((9.2,4.9,.86),mul(glint,R(z,.0005,.015))))
    scud=t.noise(tint(sample_v,(1.,1.,5.93)),29,7,.545).outputs[0]
    cloudlets=mul(R(scud,.512,.617),R(z,.065,.022))
    bank=t.mix(mul(cloudlets,.68),bank,t.mix(copper,(.158,.192,.30),(.56,.244,.14)))
    # The last clear line over the water approaches the marine haze colour.
    distant=t.noise(tint(sample_v,(1.,1.,1.35)),72,6,.57).outputs[0]
    fringe=add(z,mad(distant,-.026,.011))
    edge=t.mix(copper,(.087,.128,.193),(.895,.346,.141))
    edge=scale(edge,mad(distant,.62,.67))
    bank=t.mix(R(fringe,.011,-.0005),bank,edge)
    sea_line=t.mix(copper,tuple(.68*f/SKY for f in FOG[:3]),(.283,.265,.315))
    bank=t.mix(R(z,-.00214,-.00538),bank,sea_line)
    # Rain tails soften the edge of the dark shelf in the west.
    curtain_ray=drift(V('ADD',v,scale((-.16,.13,0),z)),9000.)
    streak=t.noise(tint(curtain_ray,(1,1,.084)),73,5,.54).outputs[0]
    rain=mul(R(x,-.26,-.66),R(z,.16,-.03))
    tails=mul(R(add(east,mad(streak,.22,-.11)),.823,.611),R(z,.086,.016))
    bank=t.mix(mul(tails, .67),bank,(.082,.147,.247))
    bank=t.mix(mul(rain,mad(streak,.75,.4)),bank,(.13,.23,.37))
    # Cool skylight scattered back from the western rain curtain. The
    # white sheer of the supply ship and the breakwater face this bank.
    reflected=mul(R(east,-.23,-.89),R(z,.04,.27))
    bank=V('ADD',bank,scale((.187,.271,.405),reflected))
    # Foreshorten a measured cloud field around a gap. Only the blue-side
    # clouds are sampled. Exclude the solar core from the upper deck.
    u=drift(v,1680.)
    a,b,_=t.sep(u)
    lon=mad(add(a,mul(.19,b)),-1.445,1.074)
    lat=M('TANGENT',M('MINIMUM',1.47,mad(add(b,mul(-.35,a)),-1.245,.872)))
    high=sample('kloofendal_48d_partly_cloudy_puresky',
                t.xyz(M('COSINE',lon),M('SINE',lon),lat))
    r,_,bl=t.sep(high)
    # Separate white cloud from the blue Rayleigh term. Grade the neutral
    # light at the original photograph's fine edges without thresholding.
    billow=M('MAXIMUM',0.,mad(bl,-.425,r))
    clear=V('ADD',(.094,.204,.402),scale((.45,.471,.587),R(x,-.69,.77)))
    highwisps=t.noise(tint(u,(.58,4.17,1.217)),3.2,7,.565).outputs[0]
    clear=t.mix(mul(R(highwisps,.37,.659),.295),clear,(.448,.576,.751))
    # Richer blue in the clear zenith, cooler shadows inside the cumulus.
    clear=tint(clear,t.mix(R(z,.73,.991),(1,1,1),(.505,.662,.801)))
    tone=t.mix(R(x,-.462,.333),(.8,.87,1.06),(2.32,1.174,.563))
    sunward=scale((4.34,1.604,.257),R(billow,.251,.717))
    optical=M('MINIMUM',.94,billow)
    cloud=scale(V('ADD',sunward,tone),optical)
    lid=V('ADD',scale(clear,R(optical,0,.65,1.,.28)),cloud)
    col=t.mix(R(z,.3,.68),bank,lid)
    col=t.mix(R(z,-.004,-.1),col,(.085,.13,.19))
    bg=t.new('ShaderNodeBackground')
    t.link(col,bg.inputs[0])
    bg.inputs[1].default_value=SKY
    t.link(bg.outputs[0],t.new('ShaderNodeOutputWorld').inputs[0])
    _arrange_world(w.node_tree)
    # At sea level the upper rim is just touching the horizon. A soft
    # shadow from the low eastern cloud keeps direct light off the decks.
    _light(sc,'First rim','SUN',sun*1000,(0,0,0),(1,.326,.106),SUN,base.SUN_DIAMETER)
    _shadow(sc)
    _light(sc,'Eastern cloud bank','AREA',(290,-161,184),(0,0,171),(1,.302,.076),
           187500,267,36,40)

def _shadow(sc):
    """A shadow-only flag fading the direct beam under the cloud sill."""
    name='LOOK_Horizon penumbra'
    me=bpy.data.meshes.new(name)
    me.from_pydata([(960,y,z) for y,z in [(-910,-12),(910,-12),(910,160),(-910,160)]],[],[(0,1,2,3)])
    ob=bpy.data.objects.new(name,me)
    sc.collection.objects.link(ob)
    ob.visible_camera=ob.visible_diffuse=ob.visible_glossy=False
    ob.visible_transmission=ob.visible_volume_scatter=False
    ob.display_type='WIRE'
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.node_tree.nodes.clear()
    me.materials.append(m)
    t=sky._T(m.node_tree,'LOOK_Gobo_')
    p=t.new('ShaderNodeNewGeometry')
    z=t.sep(p.outputs['Position'])[2]
    pass_through=t.ramp(z,52,153)
    tr=t.new('ShaderNodeBsdfTransparent')
    t.link(pass_through,tr.inputs[0])
    t.link(tr.outputs[0],t.new('ShaderNodeOutputMaterial').inputs[0])

def _snoot(sc):
    """Beam shutters at the south inspection bank, modelled for shadow rays.
    Cut the top of the soft pool to fall diagonally on the door and wrist."""
    name='LOOK_West shutter'
    me=bpy.data.meshes.new(name)
    def h(x): return 18.105+(x+4.65)*.44
    me.from_pydata([(x,-5.95,h(x)+offset) for bottom,top in ((.78,3.35),(-3.35,-.91))
                    for x,offset in ((-7.75,bottom),(-1.7,bottom),(-1.7,top),(-7.75,top))], [],
                    [(0,1,2,3),(4,5,6,7)])
    ob=bpy.data.objects.new(name,me)
    sc.collection.objects.link(ob)
    ob.visible_camera=ob.visible_diffuse=ob.visible_glossy=False
    ob.visible_transmission=ob.visible_volume_scatter=False
    ob.display_type='WIRE'

def _bounce(sc):
    # Extend the light entering through the open west door and the roof slot.
    _light(sc,'Open west bay','AREA',(-28.8,-1,15),(1,0,12),(.49,.71,1),1880,20,15)
    _light(sc,'Roof opening','AREA',(0,0,32.8),(-1,0,9),(.53,.76,1),5550,9,8,104)
    _light(sc,'Return from wet apron','AREA',(0,-19,10),(0,-2,15),(.56,.78,1),1040,18,6)

    # Backlight from the tubes under the north gallery. Cold spill at the shaft.
    _light(sc,'Lower platform','AREA',(1.71,20.42,15.49),(-3,1,10),(1,.445,.16),1160,1.27,.39)
    _light(sc,'Fitter stair','AREA',(-17.5,20,15.44),(-19,17,10),(1,.56,.26),225,1.18,.32)
    _light(sc,'Upper return','AREA',(8.75,20.,15.32),(7,18,10),(1,.387,.153),223,1.27,.42)
    _light(sc,'Shaft reflection','AREA',(-5.18,6.2,21.9),(-3,-1,14),(.559,.872,1),1570,4,1.65,89)
    lamp=_light(sc,'Watch window','AREA',(11,-2.88,8.31),(11,-8.2,8.14),(1,.473,.211),72,4.6,1.45,151)
    lamp.visible_transmission=False
    lamp.visible_glossy=False
    lamp.data.cycles.max_bounces=1
    bounce=_light(sc,'Apron scatter','AREA',(10,-9,6.62),(3.,0,11.9),(.55,.708,1),697,12,6,139)
    bounce.visible_glossy=False
    _light(sc,'Warm return','AREA',(13.6,7.46,18.5),(3.68,0,12.4),(1,.438,.155),488,4.2,1.83,95)
    # Two of the old quay lanterns, centered under their weather hoods.
    if bpy.data.collections.get('PORT'):
        for name,x,y,z,aim,watts,rgb in [
              ('North transfer',-63,14.37,12.88,(-68,18,6),590,(1,.539,.231)),
              ('South quay',-20,-44.37,10.88,(-24,-46,6),365,(1,.426,.157))]:
            d=_light(sc,name,'AREA',(x,y,z),aim,rgb,watts,.65,.87,144)
            d.data.cycles.max_bounces=1
    supply=bpy.data.objects.get('FLEET_Supply')
    if supply:
        for name,x,z,target,power,color in (
             ('Port flood',-6.41,11.14,(-6.55,-3.,6.),736,(1,.867,.68)),
             ('Aft flood',-7.58,7.51,(-14.,-45.,0.),174,(1,.69,.48))):
            f=_light(sc,name,'AREA',(x,8.89 if z>9 else -38.36,z),target,color,power,.5,.27,114.)
            f.parent=supply
            f.data.cycles.max_bounces=1

# White points of the luminaires, after printing for daylight
def _white(k):
    table=((1900,.22,.016),(2700,.38,.099),(3200,.475,.203),
           (3900,.625,.391),(4400,.723,.539),(5000,.8,.68),
           (5600,.9,.87),(6200,.97,1))
    for (a,g0,b0),(b,g1,b1) in zip(table,table[1:]):
        if k<=b:
            t=max(0,(k-a)/(b-a))
            return (1,g0+(g1-g0)*t,b0+(b1-b0)*t)
    return (1,.98,1.)

def _practical(name,luminaire=False):
    key=name.lower()
    pkg=key.split('_')[0]
    rng=random.Random('12 March: '+key)
    def has(*words): return any(w in key for w in words)
    filtered=has('proof','mint','proved','green','aviation','obstruction',' red',
                 '_red','portside','starboard','signal','crane','runningport')
    kind=dict(desk='window',hall='inspection',tower='inspection',pad='inspection',
              cradle='inspection',fleet='inspection',plant='window').get(pkg,'deck')
    if has('white','marine','morse','beacon','nav '): kind='navigation'
    elif has('canteen','cab','window','wheelhouse','berth','galley','watch','2800'): kind='window'
    elif has('work','inspect','flood','sock','task','jaw','board','letter','departure'): kind='inspection'
    elif has('old','foot','warm','apron','walk','deck','lantern','amber','utility','quay'): kind='deck'
    kelvin=shared.LAMP_K[kind]+rng.uniform(-300,300)
    rgb=list(_white(kelvin))
    if kind=='inspection':
        rgb[1]*=rng.uniform(.95,1.12)
    gain=rng.uniform(.7,1.30)
    if luminaire:
        gain*=dict(hall=.215 if kind=="inspection" else .78,desk=1.20,cradle=1.1,tower=3.03,port=1.1).get(pkg,1.)
    else:
        gain*=dict(hall=.63,desk=1.,cradle=1.,plant=1.25,port=1.35,fleet=1.18).get(pkg,1.)
    return (None if filtered else rgb),gain,kind

def _filtered(rgb):
    # Respect saturated gels even if a new fixture only has a number.
    r,g,b=rgb[:3]
    return (r>.04 and g<.145*r) or g>r*1.24 or b>r*1.46

def _balance(sc):
    for ob in sc.objects:
        if ob.type!='LIGHT' or '_LAMP_' not in ob.name: continue
        if ob.data.users>1:
            ob.data=ob.data.copy()
        d=ob.data
        color,gain,kind=_practical(ob.name,True)
        if color is not None and not _filtered(d.color):
            # The tint here already includes the blackbody conversion.
            d.use_temperature=False
            d.color=color
        if d.type=='AREA' and ob.name in ('HALL_LAMP_Inspect_East','HALL_LAMP_Inspect_West'):
            if ob.location.x>0:
                d.spread=math.radians(105)
                gain*=.335
            else:
                d.spread=math.radians(64)
                d.size=.95
                d.size_y=.42
                d.color=(1.,.66,.448)
                gain*=1.163
                # Approximate partial polarisation on this one lamp by
                # separating sheen from diffuse return. A quarter of the
                # specular component keeps the hinge glints and dark ink.
                ob.visible_glossy=False
                sheen=d.copy()
                sheen.name='LOOK_Inspection reflection'
                sheen.exposure+=math.log2(gain*.255)
                edge=bpy.data.objects.new(sheen.name,sheen)
                sc.collection.objects.link(edge)
                edge.parent=ob
                edge.visible_diffuse=edge.visible_transmission=edge.visible_volume_scatter=False
                _snoot(sc)
        # Exposure also scales keyed energy without altering the cue function.
        d.exposure+=math.log2(gain)
    for m in bpy.data.materials:
        if '_EMIT_' not in m.name or not m.use_nodes: continue
        color,gain,kind=_practical(m.name)
        t=m.node_tree
        for n in list(t.nodes):
            if n.type=='BSDF_PRINCIPLED':
                c,p=n.inputs['Emission Color'],n.inputs['Emission Strength']
            elif n.type=='EMISSION':
                c,p=n.inputs['Color'],n.inputs['Strength']
            else: continue
            if m.name.lower().startswith('cradle_emit_proof') and not c.is_linked:
                c.default_value=(*[q*.424 for q in shared.linear(shared.SEA_MINT)[:3]],1.)
            beacon=m.name.startswith('RING_EMIT_Marine white')
            if color is None or (t.animation_data and not beacon):
                # Preserve filtered colours and keep all proof and Morse keys.
                continue
            linked=c.is_linked
            blackbody=linked and c.links[0].from_node.type=='BLACKBODY'
            # Retain authored curtain masks, gel mixes and animated colours.
            if linked and not blackbody:
                continue
            if not linked and _filtered(c.default_value):
                continue
            grouped=m.name.startswith(('PLANT_','FLEET_','HALL_','PORT_','RING_'))
            if grouped:
                # Fixtures in batched steelwork share one material. Per-island
                # variation follows the actual mesh, even on moving ships.
                h=sky._T(t,'LOOK_Lamps_')
                seed=random.Random(m.name+' lamps')
                def varied(f):
                    return h.math('FRACT',h.math('ADD',f,seed.random()))
                def choose(x):
                    return h.math('MULTIPLY_ADD',x, .66,.67)
                identity=h.new('ShaderNodeNewGeometry').outputs['Random Per Island']
                v=varied(identity)
                level=choose(varied(h.math('MULTIPLY',identity,6.273)))
                k=shared.LAMP_K[kind]
                shade=h.mix(v,_white(k-300),_white(k+300))
                if m.name.startswith('PLANT_') and kind=='window':
                    # Occasional light from the watch monitor inside.
                    shade=h.mix(h.math('GREATER_THAN',v,.884),shade,(.50,.69,1.))
                h.link(shade,c)
                if not p.is_linked and not t.animation_data:
                    f={'FLEET_':1.43,'HALL_':.73,'PLANT_':1.17,'PORT_':1.23,'RING_':1.18}
                    h.link(h.math('MULTIPLY',level,f[m.name.split('_')[0]+'_']*p.default_value),p)
                lamps=(q for q in t.nodes if q.name.startswith('LOOK_Lamps_'))
                for idx,lamp in enumerate(lamps):
                    lamp.location=(n.location.x-1300+(idx%6)*200,n.location.y-540-(idx//6)*320)
            else:
                if blackbody:
                    kelvin=shared.LAMP_K[kind]+random.Random(m.name).uniform(-300,300)
                    bb=c.links[0].from_node.inputs[0]
                    if not bb.is_linked:
                        bb.default_value=kelvin
                else:
                    c.default_value=(*color,1)
                if not p.is_linked: p.default_value*=gain

def _air(sc):
    # Separate sky from the antialiased path length in Cycles' mist pass.
    # Keep coverage of subpixel rigging and avoid marching a km of volume.
    sc.render.film_transparent=True
    layer=sc.view_layers[0]
    layer.use_pass_environment=True
    layer.use_pass_mist=True
    fog=sc.world.mist_settings
    fog.start=0.
    fog.depth=DISTANCE
    fog.falloff='LINEAR'
    nt,out,src=filmlook._tree(sc)
    rl=next(n for n in nt.nodes if n.type=='R_LAYERS')
    a=rl.outputs['Alpha']
    m=rl.outputs['Mist']
    env=rl.outputs['Env']
    rl.location=(-180,160)
    j=0
    def mathn(op,x,y):
        nonlocal j
        j+=1
        return filmlook._math(nt,'LOOK_Air%02d'%j,op,x,y,x=j*170,y=360)
    def mix(k,mode,x,y,xx):
        return filmlook._mix(nt,'LOOK_'+k,mode,x,y,x=xx,y=50)
    dist=mathn('MAXIMUM',0.,mathn('SUBTRACT',m,mathn('SUBTRACT',1.,a)))
    d=mathn('DIVIDE',dist,a)
    # Two ranges. Moist air clinging to cold metal in the first 25 m,
    # then the long sea path. Keep the nearby loss under four percent.
    vapour=mathn('POWER',.36788, mathn('MULTIPLY',d,DISTANCE/25.))
    short=mathn('ADD',.969,mathn('MULTIPLY',.031,vapour))
    trans=mathn('MULTIPLY',short,mathn('POWER',.172,d))
    light=mathn('SUBTRACT',1.,trans)
    scatter=mathn('MULTIPLY',light,a)
    washed=mix('Transmittance','MULTIPLY',src,trans,2320)
    mist=mix('Scatter','MULTIPLY',scatter,FOG,2320)
    mist.node.location.y=-235
    both=mix('Air','ADD',washed,mist,2530)
    plate=mix('Sky','ADD',both,env,2740)
    sa=filmlook._new(nt,'SetAlpha','LOOK_Print',2950,40)
    sa.mode='REPLACE_ALPHA'
    sa.inputs[1].default_value=1.
    nt.links.new(plate,sa.inputs[0])
    out.location=(3170,40)
    nt.links.new(sa.outputs[0],out.inputs[0])

def apply():
    sc=bpy.context.scene
    sc.render.compositor_device='CPU'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.exposure=EXPOSURE
    c=sc.cycles
    c.max_bounces=6
    c.diffuse_bounces=2
    c.glossy_bounces=3
    c.transmission_bounces=5
    c.transparent_max_bounces=12
    c.sample_clamp_indirect=4
    c.sample_clamp_direct=40
    c.caustics_reflective=c.caustics_refractive=False
    c.use_light_tree=True
    c.use_adaptive_sampling=True
    c.adaptive_threshold=.032
    c.adaptive_min_samples=24
    c.use_denoising=True
    c.denoiser='OPENIMAGEDENOISE'
    c.denoising_input_passes='RGB_ALBEDO_NORMAL'
    c.denoising_prefilter='ACCURATE'
    _daybreak(sc)
    _bounce(sc)
    _balance(sc)
    filmlook.motion_blur(sc,.5)
    _print(sc)

def _print(sc):
    if AIR: _air(sc)
    # The toe of the print keeps a trace of density in unexposed areas.
    nt,out,src=filmlook._tree(sc)
    x=out.location.x
    toe=filmlook._mix(nt,'LOOK_Foot','ADD',src,(.00240,.00315,.00398,1),x=x,y=30)
    out.location.x+=230
    nt.links.new(toe,out.inputs[0])
    filmlook.grade(sc,saturation=.969,look='AgX - Medium High Contrast')
    if GLASS:
        filmlook.lens(sc,grain=.022,grain_size=1.42,chroma=.26,halation=.145,
                      chromatic=0,distortion=0,vignette=.218)
