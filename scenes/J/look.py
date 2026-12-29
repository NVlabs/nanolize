"""J / Fort-Lamy.  A last opening in the west.  All radiances are scene-linear."""
import math
import random
import bpy
from mathutils import Vector
import base
import filmlook

DIRECT = 13.75
GLARE = 9.75
CLOUD = .63
SILVER = 18.75
EXPOSURE = -.024
STOCK = dict(grain=.033, grain_size=1.42, chroma=.24, halation=.165,
             chromatic=.0025, distortion=-.0045, vignette=.315)


# All the stands and all the machinery in J are switched off. Keep matching
# emitters dark too if an additional round of detailing adds any fixtures.
STAND = {key: 0.0 for key in base.REGIONS}
KELVIN = ((1750,1.,.18,.004),(2050,1.,.25,.017),(2400,1.,.313,.063),
          (3000,1.,.44,.16),(3500,1.,.53,.27),(4200,1.,.655,.439),
          (5000,1.,.78,.62),(6200,1.,.97,.921),(8500,.70,.77,1.),
          (8800,.68,.75,1.))


def _fixture(package, label):
    """Pair practical and glass by name. A missing or added one can't reshuffle the rest."""
    r=random.Random('19730630/'+package+'/'+label)
    kinds=(('SOD',2050),('CLOCK',2100),('METER',2400),('LAND',3200),
           ('TUBE',4200),('FLUOR',4200),('SKY',8500))
    k=next((t for name,t in kinds if name in label.upper()),3000)
    temp=k+r.uniform(-300.,300.)
    lo,hi=next((a,b) for a,b in zip(KELVIN,KELVIN[1:]) if a[0]<=temp<=b[0])
    f=(temp-lo[0])/(hi[0]-lo[0])
    rgb=tuple(a+(b-a)*f for a,b in zip(lo[1:],hi[1:]))
    return rgb,STAND.get(package,1.0)*r.uniform(.68,1.32)


def _practicals(scene):
    for ob in scene.objects:
        if ob.type!='LIGHT' or '_LAMP_' not in ob.name:
            continue
        colour,factor=_fixture(*ob.name.split('_LAMP_',1))
        if not factor:
            ob.hide_render=True
            continue
        d=ob.data
        if d.users>1:
            d=ob.data=d.copy()
        d.color=colour
        d.energy*=factor
    for m in bpy.data.materials:
        if not m.use_nodes or '_EMIT_' not in m.name:
            continue
        colour,factor=_fixture(*m.name.split('_EMIT_',1))
        t=m.node_tree
        for n in list(t.nodes):
            if n.type not in ('EMISSION','BSDF_PRINCIPLED'):
                continue
            bs=n.type=='BSDF_PRINCIPLED'
            color=n.inputs['Emission Color' if bs else 'Color']
            strength=n.inputs['Emission Strength' if bs else 'Strength']
            if not color.is_linked and factor:
                color.default_value=(*colour,1.)
            if strength.is_linked:
                gain=Field(t).op('MULTIPLY',strength.links[0].from_socket,factor,name='Dimmer')
                t.links.new(gain,strength)
            else:
                strength.default_value*=factor


def _bearing(a,e):
    a,e=map(math.radians,(a,e))
    return (math.sin(a)*math.cos(e),math.cos(a)*math.cos(e),math.sin(e))


class Field:
    """Small shader graph helpers. Rows follow dependency depth, left to right."""
    def __init__(self,nt):
        self.nt=nt
        self.rows={}

    def put(self,item,v):
        if isinstance(v,bpy.types.NodeSocket):
            self.nt.links.new(v,item)
        else:
            if item.type=='RGBA' and len(v)==3:
                v=(*v,1.)
            item.default_value=v

    def node(self,kind,*args,name=None):
        n=self.nt.nodes.new('ShaderNode'+kind)
        if name:
            n.name=n.label='LOOK_'+name
        for i,v in enumerate(args):
            if v is not None:
                self.put(n.inputs[i],v)
        x=240+max((v.node.location.x for v in args if isinstance(v,bpy.types.NodeSocket)),default=-240)
        n.location=(x,self.rows.get(x,0))
        self.rows[x]=n.location.y-340
        return n

    def op(self,mode,*args,name=None):
        n=self.node('Math',*args,name=name)
        n.operation=mode
        return n.outputs[0]

    def vec(self,mode,*args):
        n=self.node('VectorMath',*args)
        n.operation=mode
        return n.outputs[1 if mode in ('DOT_PRODUCT','DISTANCE') else 0]

    def lobe(self,ray,az,el,power):
        dot=self.vec('DOT_PRODUCT',ray,_bearing(az,el))
        return self.op('POWER',self.op('MAXIMUM',0.,dot),power)

    def mix(self,f,a,b,mode='MIX',name=None):
        n=self.node('MixRGB',f,a,b,name=name)
        n.blend_type=mode
        return n.outputs[0]

    def band(self,v,points,name):
        band=self.node('ValToRGB',v,name=name)
        cr=band.color_ramp
        cr.interpolation='B_SPLINE'
        for i,(p,c) in enumerate(points):
            el=cr.elements[0] if not i else cr.elements[-1] if i==len(points)-1 else cr.elements.new(p)
            el.position=p
            el.color=(*c,1.)
        return band.outputs[0]

    def key(self,val,floor,name):
        out=self.node('Value',name=name).outputs[0]
        out.default_value=val
        base.cloud_fade(out,'default_value',floor)
        return out

    def noise(self,v,scale,detail,rough,warp,name):
        n=self.node('TexNoise',v,name=name)
        for k,x in zip(('Scale','Detail','Roughness','Distortion'),(scale,detail,rough,warp)):
            n.inputs[k].default_value=x
        return n.outputs[0]


def _distant(g,ray):
    umber=(.431,.316,.27)
    hot=g.lobe(ray,base.SUN_AZ,1.0,134.)
    field=g.lobe(ray,base.SUN_AZ,2.0,18.)
    horizon=g.mix(field,umber,(.36,.211,.079),'ADD')
    return g.mix(hot,horizon,(1.958,1.04,.433),'ADD')


def _air():
    """Approximate the dust column beyond the apron by depth along its
    normal. Evaluate on primary rays before compositing, per sample,
    so out-of-focus branches keep clean edges."""
    nt=bpy.data.node_groups.new('LOOK_Far dust','ShaderNodeTree')
    nt.interface.new_socket(name='In',in_out='INPUT',socket_type='NodeSocketShader')
    nt.interface.new_socket(name='Out',in_out='OUTPUT',socket_type='NodeSocketShader')
    start=nt.nodes.new('NodeGroupInput')
    start.location=(-250.,180.)
    end=nt.nodes.new('NodeGroupOutput')
    g=Field(nt)
    geo=g.node('NewGeometry').outputs
    path=g.node('LightPath').outputs
    ray=g.vec('SCALE',geo['Incoming'],None,None,-1.)
    xy=geo['Position']
    v=g.vec('DOT_PRODUCT',xy,base.V)
    depth=g.node('MapRange',v,40.,1050.,0.,1.).outputs[0]
    depth=g.op('POWER',depth,.74)
    # Closes to the sky through a deeper layer behind the trees.
    mottle=g.noise(g.vec('MULTIPLY',xy,(1.,1.,6.)),.014,3.,.56,.24,'Suspended dust')
    stratum=g.op('MULTIPLY_ADD',mottle,.204,.105)
    veil=g.op('MULTIPLY',depth,stratum)
    bank=g.node('MapRange',v,812.,1044.,0.,1.).outputs[0]
    bank.node.interpolation_type='SMOOTHERSTEP'
    k=g.op('MULTIPLY_ADD',bank,g.op('SUBTRACT',1.,veil),veil)
    k=g.op('MULTIPLY',path['Is Camera Ray'],k)
    # The dense, sunlit silt is low. Through the thinner layer above it
    # the olive tops read a little cooler than the dust around the boles.
    z=g.node('SeparateXYZ',xy).outputs[2]
    above=g.node('MapRange',z,-.45,7.5,0.,1.,name='Dust height').outputs[0]
    above.node.interpolation_type='SMOOTHSTEP'
    horizon=g.mix(above,_distant(g,ray),(.508,.783,1.01),'MULTIPLY')
    scatter=g.node('Emission',horizon,1.)
    blend=g.node('MixShader',k,start.outputs['In'],scatter.outputs[0])
    nt.links.new(blend.outputs[0],end.inputs['Out'])
    end.location=blend.location+Vector((225,0))
    for m in bpy.data.materials:
        if not (m.use_nodes and m.name.startswith(('GROVE_','VISITOR_','PLAIN_'))):
            continue
        t=m.node_tree
        for out in list(t.nodes):
            if out.type!='OUTPUT_MATERIAL' or not out.inputs['Surface'].is_linked:
                continue
            source=out.inputs['Surface'].links[0].from_socket
            mist=t.nodes.new('ShaderNodeGroup')
            mist.name=mist.label='LOOK_Dust'
            mist.node_tree=nt
            mist.location=out.location.copy()
            out.location.x+=230
            t.links.new(source,mist.inputs['In'])
            t.links.new(mist.outputs[0],out.inputs['Surface'])
            m.cycles.emission_sampling='NONE'


def _sun(scene):
    old=bpy.data.objects.get('BASE_SUN')
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    # One low source. Split out the grazing return for a partial polariser
    # without altering the apparent diameter, footprint or direction.
    sun=Vector(base.SUN_VEC)
    for name,gloss,power,colour in (
           ('LOOK_West',False,DIRECT,(1.,.547,.278)),
           ('LOOK_Return',True,GLARE,(1.,.485,.196))):
        light=bpy.data.lights.new(name,'SUN')
        ob=bpy.data.objects.new(light.name,light)
        scene.collection.objects.link(ob)
        ob.rotation_euler=sun.to_track_quat('Z','Y').to_euler()
        ob.location=sun*300.
        ob.visible_glossy=gloss
        ob.visible_diffuse=not gloss
        ob.visible_volume_scatter=not gloss
        ob.visible_transmission=not gloss
        light.angle=math.radians(base.SUN_ANGLE)
        light.color=colour
        light.energy=power
        # A little of the low sun returns from the sunlit concrete into the
        # intake and strut. Keep the shaded belly dominated by skylight.
        light.cycles.max_bounces=1
        light.use_nodes=True
        t=light.node_tree
        g=Field(t)
        depth=g.node('LightPath').outputs['Ray Depth']
        bounce=g.op('GREATER_THAN',depth,1.)
        gain=.28 if gloss else .18
        weight=g.mix(bounce,(1.,1.,1.),(gain,gain,gain),name='First bounce')
        emission=next(n for n in t.nodes if n.type=='EMISSION')
        emission.location=(720.,0.)
        next(n for n in t.nodes if n.type=='OUTPUT_LIGHT').location=(960.,0.)
        t.links.new(weight,emission.inputs['Color'])
        base.cloud_fade(light,'energy',CLOUD)


def _upper(g,ray,height):
    # A photographed high broken deck above the dusty boundary layer.
    import assets
    uv=g.vec('MULTIPLY',ray,(1.,-1.,1.))
    zrot=math.radians((90.-base.SUN_AZ)-37.62)
    m=g.node('Mapping',uv)
    m.inputs['Rotation'].default_value=(0,0,zrot)
    atlas=g.node('TexEnvironment',m.outputs[0],name='Cloud detail')
    atlas.image=assets.image('hdri/belfast_sunset_puresky.exr','Linear Rec.709')
    atlas.interpolation='Cubic'
    grade=g.band(height,[(0.,(.33,.226,.161)),(.057,(.29,.23,.205)),(.13,(.134,.158,.186)),
                  (.34,(.078,.14,.217)),(.61,(.08,.13,.218)),(1.,(.056,.089,.147))],'Cool tops')
    return g.vec('MULTIPLY',grade,atlas.outputs[0])


def _reflections(scene):
    """Broad returns. Linking keeps the sky reflection on the chalk from
    filling the crack and leaves ground shadows to the single solar angle."""
    def area(name,receivers,position,rotation,width,power,rgb,floor,depth=None):
        d=bpy.data.lights.new('LOOK_'+name,'AREA')
        ob=bpy.data.objects.new(d.name,d)
        scene.collection.objects.link(ob)
        ob.location=position
        ob.rotation_euler=rotation
        ob.visible_transmission=(name=='Opening')
        ob.visible_volume_scatter=False
        d.shape='RECTANGLE' if depth else 'DISK'
        d.size=width
        if depth:
            d.size_y=depth
        d.energy=power
        d.color=rgb
        d.cycles.max_bounces=0
        ob.light_linking.receiver_collection=receivers
        base.cloud_fade(d,'energy',floor)

    # Broken white line. Keep the same light across the two hand-offs.
    chalk=[o for o in scene.objects if o.type=='MESH' and
           o.name.startswith(('PAINT_','APRON_Chalk guide','PB_PAINT_','PB_APRON_Stripe'))]
    if chalk:
        r=bpy.data.collections.new('LOOK_Chalk')
        for o in chalk:
            r.objects.link(o)
        weeds=bpy.data.collections.get('WEEDS')
        if weeds:
            r.children.link(weeds)
        source=Vector(_bearing(302,16))
        area('Opening',r,Vector(base.at(*base.FLAKE))+source*18.,source.to_track_quat('Z','Y').to_euler(),
             6.95,1880.,(.70,.864,1.),.35)

    # Up from the strip of apron picking up blue sky beneath the wing.
    under=bpy.data.collections.new('LOOK_Return from the stand')
    for key in ('JET','BLOCKS'):
        c=bpy.data.collections.get(key)
        if c:
            under.children.link(c)
    if under.children:
        area('Paving',under,base.at(30.,-7.65,.022),(math.pi,0.,base.YAW),
             42.,276.,(.612,.84,.905),.81,depth=5.5)

    # A more oblique, pinker part of the sky grazes the moving shirt folds.
    backs=bpy.data.collections.get('BACKS')
    if backs:
        pos=Vector(base.at(-8.,-38.,7.8))
        direction=pos-Vector(base.at(6.,-36.,1.4))
        area('Linen',backs,pos,direction.to_track_quat('Z','Y').to_euler(),
             10.2,615.,(1.,.778,.644),.79)


def _sky(scene):
    w=bpy.data.worlds.new('LOOK_Chad')
    w.use_nodes=True
    scene.world=w
    nt=w.node_tree
    nt.nodes.clear()
    g=Field(nt)
    ray=g.node('TexCoord').outputs['Generated']
    path=g.node('LightPath').outputs
    height=g.op('MAXIMUM',0.,g.node('SeparateXYZ',ray).outputs['Z'])
    west=base.SUN_AZ
    # Dust near the horizon and small-angle forward scattering through it.
    wide=g.lobe(ray,west,2,24.)
    halo=g.lobe(ray,west,2,246.)
    core=g.lobe(ray,west,2,2100.)
    haze=g.band(height,[
        (0.,(.95,.50,.29)),(.023,(1.09,.752,.526)),(.065,(.78,.65,.64)),
        (.15,(.29,.395,.56)),(.32,(.10,.22,.415)),(.6,(.045,.093,.217)),
        (1.,(.028,.057,.15))],'Dust to high blue')
    haze=g.mix(wide,haze,(.56,.41,.215),'ADD')
    haze=g.mix(halo,haze,(1.707,1.26,.589),'ADD')
    haze=g.mix(g.op('MULTIPLY',core,g.key(1.,.31,'Veil')),haze,(12.,7.94,2.86),'ADD')

    # Perspective along a thin deck. Compress the clouds vertically towards
    # grazing incidence. Two bands of fibres drift in the wind from 200°.
    # The veil thins out, but the cirrus keeps travelling through bar 80.
    # Its steady component crosses about six pixels in the long lens.
    drift=g.node('Value',name='Ice drift').outputs[0]
    for frame in (-30,246):
        drift.default_value=(76-frame)*.0000032
        drift.keyframe_insert('default_value',frame=frame)
    curve=nt.animation_data.action.fcurves.find(drift.path_from_id('default_value'))
    for point in curve.keyframe_points:
        point.interpolation='LINEAR'
    travel=g.op('ADD',g.key(.00056,0.,'Passing edge'),drift)
    skew=g.vec('ADD',ray,g.vec('SCALE',_bearing(base.WIND_FROM+180,0.),None,None,travel))
    projected=g.vec('MULTIPLY',skew,(1.,1.,4.))
    coord=g.vec('SCALE',projected,None,None,g.op('DIVIDE',1.,g.op('ADD',height,.104)))
    strata=g.noise(coord,1.87,7.,.615,.283,'Ice')
    wisps=g.noise(g.vec('MULTIPLY',coord,(1.56,1.23,.749)),6.25,5.2,.62,.51,'Spindrift')
    density=g.op('MULTIPLY_ADD',wisps,.445,strata)
    tau=g.op('MULTIPLY_ADD',density,-24.,16.32)
    clouds=g.op('DIVIDE',1.,g.op('ADD',1.,g.op('POWER',2.,tau)))
    under=g.band(height,[(0.,(.234,.243,.383)),(.055,(.305,.281,.35)),
           (.135,(.34,.32,.43)),(.35,(.175,.20,.30)),(1.,(.08,.111,.215))],'Violet shelf')
    under=g.mix(wide,under,(.344,.198,.102),'ADD')
    under=g.mix(halo,under,(.443,.273,.143),'ADD')
    disc=g.mix(clouds,haze,under,name='Western gap')
    openings=g.node('MapRange',height,.043,.163,0.,.84).outputs[0]
    openings.node.interpolation_type='SMOOTHSTEP'
    disc=g.mix(openings,disc,_upper(g,skew,height))
    low=g.node('MapRange',height,.00001,.028,0.,1.).outputs[0]
    low.node.interpolation_type='SMOOTHSTEP'
    disc=g.mix(low,_distant(g,ray),disc)
    # Sky away from the gap. Blue skylight on the long shaded cheek.
    ambient=g.band(height,[
        (0.,(.116,.21,.292)),(.26,(.052,.136,.224)),
        (.60,(.057,.116,.211)),(1.,(.078,.095,.18))],'Skylight')
    ambient=g.mix(g.lobe(ray,106,12,5.),ambient,(.065,.217,.219),'ADD')
    # Luminous opening above the sun. The finite vertical angle is reflected
    # in a much finer line on the cylindrical crown. Pass the edge across it.
    east=g.lobe(ray,121.,11.,3.)
    twilight=g.band(height,[
        (0.,(1.14,.55,.41)),(.043,(1.3,.99,.81)),(.106,(.415,.685,1.05)),
        (.36,(.14,.33,.6)),(.7,(.115,.23,.42)),(1.,(.042,.079,.211))],'Belt of Venus')
    glossy=g.mix(.385,ambient,g.mix(east,disc,twilight))
    # Light leaking under the eastern ceiling reflected in the windows.
    cool=g.lobe(ray,108.,7.9,15.)
    glossy=g.mix(cool,glossy,(.249,.538,.761),'ADD')
    # A thinner patch catches the two side panes at different angles.
    ice=g.op('MULTIPLY',g.lobe(ray,121.,65.,81.),g.op('MULTIPLY_ADD',clouds,-.75,1.13))
    glossy=g.mix(ice,glossy,(1.01,1.188,1.36),'ADD',name='High ice')
    gleam=g.lobe(ray,302,36.,254.)
    left=g.key(1.,0.,'Clear fraction')
    trail=g.vec('DOT_PRODUCT',ray,base.U)
    # A trailing corner of the opening remains over the ports a few
    # frames longer than over the forward cabin.
    leeward=g.node('MapRange',trail,.007,.128,1.46,.50).outputs[0]
    leeward.node.interpolation_type='SMOOTHSTEP'
    taper=g.node('MapRange',left,0.,.008,0.,1.).outputs[0]
    taper.node.interpolation_type='SMOOTHSTEP'
    aperture=g.op('MULTIPLY',taper,g.op('POWER',left,leeward))
    power=g.op('MULTIPLY',gleam,g.op('MULTIPLY_ADD',aperture,SILVER,.23))
    glossy=g.mix(g.op('MULTIPLY',power,.04),glossy,(25.,22.55,19.85),'ADD',name='Silver')
    colour=g.mix(path['Is Glossy Ray'],ambient,glossy)
    colour=g.mix(path['Is Camera Ray'],colour,disc)
    bg=g.node('Background',colour)
    g.node('OutputWorld',bg.outputs[0])
    w.cycles.sampling_method='MANUAL'
    w.cycles.sample_map_resolution=512


def _low_air(scene):
    # The thin layer from the lens to the edge of the stand. Mist integrates
    # over the shutter, the aperture and the pixel, unlike an unfiltered Z.
    settings=scene.world.mist_settings
    settings.falloff='LINEAR'
    settings.start=2.
    settings.depth=329.
    scene.view_layers[0].use_pass_mist=True
    scene.use_nodes=True
    t=scene.node_tree
    render=next(n for n in t.nodes if n.type=='R_LAYERS')
    out=next(n for n in t.nodes if n.type=='COMPOSITE')
    air=t.nodes.new('CompositorNodeMixRGB')
    air.name=air.label='LOOK_Low air'
    air.blend_type='ADD'
    air.location=out.location.copy()
    out.location.x+=230.
    air.inputs[2].default_value=(.0038,.0035,.0035,1.)
    t.links.new(render.outputs['Mist'],air.inputs[0])
    t.links.new(out.inputs[0].links[0].from_socket,air.inputs[1])
    t.links.new(air.outputs[0],out.inputs[0])


def _optics(scene):
    filmlook.grade(scene,saturation=.977,look='AgX - Medium High Contrast')
    filmlook.lens(scene,**STOCK)
    glow=scene.node_tree.nodes.get('FILM_lens_halation')
    if glow:
        glow.inputs['Threshold'].default_value=.831
        glow.inputs['Size'].default_value=.85
        glow.inputs['Tint'].default_value=(1.,.49,.204,1.)


def _negative(scene):
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=EXPOSURE
    scene.render.compositor_device='CPU'
    filmlook.motion_blur(scene)
    c=scene.cycles
    c.max_bounces=6
    c.diffuse_bounces=2
    c.glossy_bounces=3
    c.transmission_bounces=4
    c.transparent_max_bounces=12
    c.caustics_reflective=c.caustics_refractive=False
    c.sample_clamp_direct=32.
    c.sample_clamp_indirect=4.0
    c.use_adaptive_sampling=True
    c.adaptive_threshold=.036
    c.adaptive_min_samples=32
    c.use_denoising=True
    c.denoiser='OPENIMAGEDENOISE'
    c.denoising_input_passes='RGB_ALBEDO_NORMAL'
    c.denoising_prefilter='ACCURATE'


def apply():
    scene=bpy.context.scene
    _practicals(scene)
    _sun(scene)
    _sky(scene)
    _reflections(scene)
    _negative(scene)
    _air()
    _low_air(scene)
    _optics(scene)
