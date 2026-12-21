"""North Spur 17 | passing breaks in a squall.
Shared balance for all three cameras, built entirely into the scene.
"""
from math import log2, radians
from random import Random
import bpy
from mathutils import Vector
import filmlook
import base

# One scene exposure. The lights (including moving ones) can be trimmed
# independently in stops via their data.exposure, after apply().
EXPOSURE = .185
SUNWARD = (-.719, .642, .465)


def _shading(nt):
    """Small node constructors shared by sky, local scatter and distant snow."""
    nt.nodes.clear()
    def node(typ, x, y, label=''):
        obj = nt.nodes.new('ShaderNode'+typ)
        obj.location=(x,y)
        obj.label=label
        return obj
    def connect(sock,source):
        if isinstance(source,bpy.types.NodeSocket):
            nt.links.new(source,sock)
        else:
            sock.default_value=source
    def op(kind,a,b,x,y,c=None,clamp=False):
        n=node('Math',x,y)
        n.operation=kind
        n.use_clamp=clamp
        connect(n.inputs[0],a)
        connect(n.inputs[1],b)
        if c is not None: connect(n.inputs[2],c)
        return n.outputs[0]
    def vec(kind,a,b,x,y):
        n=node('VectorMath',x,y)
        n.operation=kind
        connect(n.inputs[0],a)
        if b is not None: connect(n.inputs[3 if kind=='SCALE' else 1],b)
        return n.outputs[1 if kind in ('DOT_PRODUCT','LENGTH') else 0]
    return node,connect,op,vec


def _world(s):
    world=bpy.data.worlds.new('LOOK_North face')
    world.use_nodes=True
    s.world=world
    nt=world.node_tree
    node,connect,op,vec=_shading(nt)
    def mix(a,b,fac,x,y,mode='MIX'):
        n=node('MixRGB',x,y)
        n.blend_type=mode
        connect(n.inputs[0],fac)
        for i,col in enumerate([a,b],1):
            connect(n.inputs[i],(*col,1.) if type(col)==tuple else col)
        return n.outputs[0]
    def drift(p,scale,speed,seed,x,y):
        n=node('VectorMath',x,y,'Drift in +X')
        n.operation='ADD'
        connect(n.inputs[0],p)
        for f in (1,120):
            offset = (60-f)*speed/120
            n.inputs[1].default_value = (offset+seed, offset*.21, .071*offset)
            n.inputs[1].keyframe_insert('default_value',frame=f)
        tex=node('TexNoise',x+200,y,'Wind shear')
        connect(tex.inputs[0],n.outputs[0])
        for key,v in [('Scale',scale),('Detail',7.),('Roughness',.565),('Distortion',.47)]:
            tex.inputs[key].default_value=v
        return tex.outputs[0]

    # Project the broken ceiling into the distance. Two sheets at different
    # altitudes blow across each other, revealing a silvery, moonlit upper sky.
    ray=node('TexCoord',-1800,200).outputs['Generated']
    z=node('SeparateXYZ',-1570,50)
    connect(z.inputs[0],ray)
    h=z.outputs['Z']
    dist=op('MAXIMUM',h,.04,-1350,0)
    plan=vec('SCALE',ray,op('DIVIDE',1.,dist,-1150,40),-950,220)
    plan=vec('MULTIPLY',plan,(.73,.81,.54),-750,220)
    upper=drift(plan,1.2,.082,-4.7,-540,520)
    low=drift(plan,1.43,.29,.68,-540,40)
    thin=op('MULTIPLY_ADD',upper,-4.35,-130,520,2.63,True)
    gap=op('MULTIPLY_ADD',low,-5.25,-130,40,3.12,True)
    gap=op('POWER',gap,1.7,80,40)
    glow=vec('DOT_PRODUCT',ray,tuple(Vector(SUNWARD).normalized()),-750,800)
    glow=op('MAXIMUM',glow,0.,-530,800)
    fringe=op('POWER',glow,6.,-320,800)
    halo=op('POWER',glow,44.,-120,800)
    sky=mix((.027,.046,.10),(.12,.181,.35),thin,110,550)
    sky=mix(sky,(.135,.175,.26),fringe,300,550,'ADD')
    sky=mix(sky,(.79,.93,1.24),halo,490,550,'ADD')
    deck=mix((.003,.0036,.012),(.016,.022,.043),thin,300,280)
    sky=mix(deck,sky,gap,690,560)
    # Pale snow showers in the gaps between the low clouds.
    bright=vec('DOT_PRODUCT',ray,(-.494,.82,.274),-100,-430)
    focus=op('POWER',op('MAXIMUM',bright,0.,90,-450),15.,310,-450)
    sky=mix(sky,(.050,.086,.162),focus,880,312,'ADD')
    horizon=op('MULTIPLY_ADD',h,-2.96,520,0,1.,True)
    sky=mix(sky,(.22,.145,.189),op('POWER',horizon,2.,700,0),900,560)
    # A simple hemispheric radiance is enough for GI. No high-frequency
    # environment light to importance-sample, and no moving HDRI dependencies.
    ambient=node('Background',1110,850,'Snow bounce and soft sky')
    ambient.inputs[0].default_value=(.039,.046,.084,1.)
    cloud=node('Background',1110,560,'To camera')
    connect(cloud.inputs[0],sky)
    cloud.inputs[1].default_value=.65
    paths=node('LightPath',1100,1240)
    shade=node('MixShader',1360,730)
    for i,src in enumerate([paths.outputs['Is Camera Ray'],ambient.outputs[0],cloud.outputs[0]]):
        connect(shade.inputs[i],src)
    connect(node('OutputWorld',1580,730).inputs['Surface'],shade.outputs[0])
    for curve in nt.animation_data.action.fcurves:
        for kp in curve.keyframe_points: kp.interpolation='LINEAR'
    world.cycles.sampling_method='MANUAL'
    world.cycles.sample_map_resolution=128


def _light(name,pos,to,rgb,power,width,height=0.,spread=180.,bounces=1,only=(),flakes=False):
    kind='AREA' if height else 'SUN'
    name='LOOK_'+name
    d=bpy.data.lights.new(name,kind)
    o=bpy.data.objects.new(name,d)
    bpy.context.scene.collection.objects.link(o)
    o.location=pos
    o.rotation_euler=(Vector(to)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    if only:
        receive=bpy.data.collections.new(name+' receivers')
        for package in only:
            c=bpy.data.collections.get(package) or bpy.data.collections.get('PROXY_'+package)
            if not c: continue
            if flakes and package=='LIFE' and c.name=='LIFE':
                # The spray immediately below the hood already receives the
                # practical. Stop the extra backlight at the individual flakes.
                for item in c.all_objects:
                    if any(md.type=='NODES' for md in item.modifiers):
                        receive.objects.link(item)
            else:
                receive.children.link(c)
        if receive.children or receive.objects: o.light_linking.receiver_collection=receive
        else: o.hide_render=True
    d.energy=power
    d.cycles.max_bounces=bounces
    d.color=rgb
    if kind=='AREA':
        d.shape='RECTANGLE'
        d.size=width
        d.size_y=height
        d.spread=radians(spread)
    else:
        d.angle=radians(width)
    return d


def _exterior():
    moon=_light('Moon',Vector(SUNWARD)*40,(0,0,0),(.445,.658,1.),.91,6.7)
    for f,p in [(1,.84),(29,.97),(54,.94),(78,.73),(107,.9),(120,.94)]:
        moon.energy=.984*p
        moon.keyframe_insert('energy',frame=f)
    # A second patch of high cloud above the distant ridges. Keep the
    # modelling across the gullies as they recede through the drifting snow.
    col=_light('High cirque',(-133,-28,79),(0,0,0),(.537,.652,1.),.368,12.,only=('RIDGE',))
    # Long returns from other openings in the overcast. Low angles pull fine
    # scratches out of brushed metal, and take a line off the wet ice.
    _light('East drift',(11,-4,5),(1,-.6,1.5),(.47,.70,1.),165,6.,2.15)
    _light('Sky return',(-5,-6,7),(-1,0,2.3),(.698,.74,1.),84,5.8,3.7)
    _light('Ice rim',(7.8,6.1,10.2),(4.8,1.3,5.4),(.64,.795,1.),402,3.6,1.1)
    _light('Zinc',(10.66,-7.75,4.51),(5.,-1.,1.36),(.615,.76,1.),30.,1.41,3.51,98.,only=('PLANT','FENCE','MAST'))
    # Cross-light the ice from the sill. The warm edge follows the
    # sodium light bouncing off the left edge of the frame.
    edge=_light('Casing bounce',(.365,.055,1.411),(.32,-.04,1.19),(1.,.55,.312),.31,.052,.099,132.,bounces=0,only=('GLASS',))
    _light('Ledge',(.53,-.292,1.135),(.37,-.047,1.151),(.41,.637,1.),.145,.097,.013,131.,bounces=0,only=('GLASS','FRAME'))
    _light('Snow card',(.75,-1.2,.27),(.68,-.04,1.44),(.49,.73,1.),3.56,1.24,.39,only=('RACK','FRAME','GLASS'))
    _light('Hoar',(.86,-.465,1.43),(.32,-.04,1.23),(.48,.74,1.),1.17,.114,.023,only=('GLASS',))
    _light('Contact strip',(.34,-.29,1.19),(.66,.13,1.14),(.468,.76,1.),1.23,.062,.34,only=('RACK',))
    _light('Edge spill',(1.14,-.298,1.19),(.636,.123,1.17),(.598,.885,1.),.765,.084,.31,only=('RACK','GLASS'))
    front=_light('Cold front',(-9,9,11),(1,-7,4),(.574,.725,1.),12.44,8.,only=('LIFE',))
    tower=_light('Tower',(-1,-2,9),(5.,3.,8.2),(.4,.668,1.),85.,1.65,5.2,117.,only=('MAST','RIG'))
    _light('Approach',(1.5,-13,4.4),(-4,-5,1.5),(1.,.754,.712),106.,4.,1.8,only=('TRUCK','FENCE','FEED'))
    _light('Second return',(5,-2.6,3.1),(1.9,-.12,1.8),(.28,.51,1.),21.,.73,2.2,95.,only=('FEED','FRAME','SHELL'))
    cut=_light('Over the cut',(-6,-8.6,3.4),(-.2,-4,.3),(.43,.617,1.),39.,2.9,.85,122.,only=('YARD','FENCE','TRUCK','PLANT'))
    _light('Gutter light',(-6.18,-1.12,3.13),(-.64,-.27,2.76),(.53,.68,1.),25.,.52,.202,83.,only=('SHELL','FEED','DOOR'))
    # A moving patch of high light crosses the cut before the mast.
    # The ragged ceiling is much higher, and moves more slowly in projection.
    for d,delay,amount in ((col,-6,.65),(front,-3,.69),(tower,5,.66),(cut,0,1.)):
        peak=d.energy
        for f,k in [(-12,.79),(19,1.21),(32,.86),(57,1.),(74,.61),(103,1.05),(131,.84)]:
            d.energy=peak*(1.+amount*(k-1.))
            d.keyframe_insert('energy',frame=f+delay)
    pool=_light('Sodium reflector',(-1,-.53,2.61),(-.9,-.935,0),(1.,.31,.04),24.,.24,.167,81.,bounces=0)
    scatter=_light('Suspended crystals',(-1.,-.59,2.60),(-1.,-2.8,1.2),(1.,.332,.081),142.,.28,.21,123.,bounces=0,only=('LIFE','TRUCK','PLANT'),flakes=True)
    spill=_light('Window return',(1.04,-.125,1.7),(1.5,-.87,.06),(.434,1.,.688),4.28,1.32,.98,152.,bounces=0,only=('YARD','SHELL','FEED','LIFE'))
    for f,k in base.POWER_KEYS:
        spill.energy=4.28*(.75+.25*k)
        spill.keyframe_insert('energy',frame=f)
    # Preserve the extra high-frequency buzz on snow as well as steel.
    supply=base.POWER_KEYS
    for o in bpy.context.scene.objects:
        if o.type!='LIGHT' or not o.name.startswith('DOOR_LAMP_') or _kind(o.name)!='sodium':
            continue
        anim=o.data.animation_data
        curve=anim.action.fcurves.find('energy') if anim and anim.action else None
        if curve and curve.evaluate(60)>.01:
            supply=[(f,max(0.,curve.evaluate(f)/curve.evaluate(60))) for f in range(1,121)]
            break
    for f,k in supply:
        edge.energy=.31*k
        edge.keyframe_insert('energy',frame=f)
        scatter.energy=142*k
        scatter.keyframe_insert('energy',frame=f)
        pool.energy=24*k
        pool.keyframe_insert('energy',frame=f)
    for light in (edge,scatter,pool):
        for fc in light.animation_data.action.fcurves:
            for pt in fc.keyframe_points: pt.interpolation='LINEAR'


def _roll(key):
    # Per-name seed keeps the fixtures independent of build order and of new lamps.
    r=Random('NorthSpur.17/'+key)
    return r.uniform(-300,300),r.uniform(.67,1.33)


def _kind(name):
    area,desc=name.lower().split('_',1)
    if 'beacon' in desc: return 'red'
    if 'sodium' in desc: return 'sodium'
    if any(k in desc for k in ('led','pilot','status','signal')): return 'led'
    if 'tube' in desc or 'strip' in desc or 'cabinet' in desc or 'fluorescent' in desc: return 'tube'
    if 'meter' in desc or 'dial' in desc or 'cream' in desc: return 'dial'
    if area=='rig': return 'red'
    if area=='door': return 'sodium'
    if '_lamp_' in name.lower(): return {'rack':'dial','frame':'tube'}.get(area,'white')
    return 'led'


def _colour(kind,delta):
    t=delta/300
    return {
        'red':(1.,.012+.004*t,.004+.003*t),
        'sodium':(1.,.304+.055*t,.039+.025*t),
        'tube':(.471+.032*t,1.,.68+.065*t),
        'dial':(1.,.362+.05*t,.091+.06*t),
        'white':(.93,.88+.04*t,.78+.09*t),
    }.get(kind)


def _scale_socket(tree,sock,factor):
    # Insert a multiplier after any texture. Leave keyed sockets in place.
    if sock.is_linked:
        prior=sock.links[0].from_socket
        n=tree.nodes.new('ShaderNodeMath')
        n.label='LOOK trim'
        n.location=(sock.node.location.x-175,sock.node.location.y-300)
        n.operation='MULTIPLY'
        n.inputs[1].default_value=factor
        tree.links.new(prior,n.inputs[0])
        tree.links.new(n.outputs[0],sock)
        return
    anim=tree.animation_data
    if anim and anim.action:
        fc=anim.action.fcurves.find(sock.path_from_id('default_value'))
        if fc:
            for pt in fc.keyframe_points:
                pt.co.y*=factor
                pt.handle_right.y*=factor
                pt.handle_left.y*=factor
            fc.update()
    sock.default_value*=factor


def trim_emit(mat,gain):
    if not mat.use_nodes: return
    for n in list(mat.node_tree.nodes):
        if n.type=='BSDF_PRINCIPLED': socket=n.inputs['Emission Strength']
        elif n.type=='EMISSION': socket=n.inputs['Strength']
        else: continue
        _scale_socket(mat.node_tree,socket,gain)


def _corona(s,ob,kind):
    """Single scattering near a lamp in optically thin air.

    The integral of 1/r² down a sight line past a light falls as 1/b,
    where b is the perpendicular miss distance. Evaluate it once, on the
    front of a bounding sphere. Taper the ends and soften at the bulb
    radius. The lamp's own keyed output lights this wisp of blowing snow.
    """
    from math import sin,cos,pi
    is_red=kind=='red'
    center=ob.location.copy()
    if not is_red: center.z+=.063
    radius=.95 if is_red else 1.68
    label='LOOK_Scatter_'+ob.name
    verts=[]
    faces=[]
    n=24
    for j in range(13):
        t=(j-6)*pi/12
        for i in range(n):
            a=i*2*pi/n
            verts.append((cos(a)*cos(t)*radius,sin(a)*cos(t)*radius,sin(t)*radius))
            if j>0:
                p=(j-1)*n+i
                q=(j-1)*n+(i+1)%n
                faces.append((p,q,q+n,p+n))
    me=bpy.data.meshes.new(label)
    me.from_pydata(verts,[],faces)
    ball=bpy.data.objects.new(label,me)
    ball.location=center
    ball.visible_diffuse=ball.visible_glossy=ball.visible_shadow=False
    ball.visible_transmission=ball.visible_volume_scatter=False
    ball.hide_select=True
    ball.display_type='WIRE'
    s.collection.objects.link(ball)
    m=bpy.data.materials.new(label)
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    me.materials.append(m)
    nt=m.node_tree
    node,put,calc,vec=_shading(nt)
    g=node('NewGeometry',-1130,0)
    ray=g.outputs['Incoming']
    r=vec('SUBTRACT',g.outputs['Position'],center,-925,235)
    cr=vec('CROSS_PRODUCT',ray,r,-715,235)
    impact=vec('LENGTH',cr,None,-524,235)
    falloff=calc('MULTIPLY_ADD',impact,-1./radius,-320,235,1.,True)
    chord=calc('POWER',falloff,1.6,-125,235)
    soft=calc('ADD',impact,.069,-150,12)
    brightness=calc('DIVIDE',chord,soft,70,235)
    if not is_red:
        # Light baffles above the arc. Include a soft penumbra.
        closest=vec('CROSS_PRODUCT',cr,ray,-520,-285)
        z=vec('DOT_PRODUCT',closest,(0,0,1),-315,-285)
        hood=calc('MULTIPLY_ADD',z,-3.5,-125,-240,.76,True)
        brightness=calc('MULTIPLY',brightness,hood,277,235)
    front=calc('SUBTRACT',1.,g.outputs['Backfacing'],274,-30)
    brightness=calc('MULTIPLY',brightness,front,480,235)
    flux=node('Value',491,10).outputs[0]
    light=ob.data
    anim=light.animation_data
    curve=anim.action.fcurves.find('energy') if anim and anim.action else None
    coeff=(.0034 if is_red else .000645)*2.**light.exposure
    if curve:
        for pt in curve.keyframe_points:
            flux.default_value=pt.co.y*coeff
            flux.keyframe_insert('default_value',frame=pt.co.x)
        for fc in nt.animation_data.action.fcurves:
            for pt in fc.keyframe_points: pt.interpolation='LINEAR'
    else: flux.default_value=light.energy*coeff
    source=node('Emission',885,312)
    source.inputs[0].default_value=(*light.color,1.)
    put(source.inputs[1],calc('MULTIPLY',brightness,flux,690,235))
    surf=node('AddShader',1065,310)
    put(surf.inputs[0],node('BsdfTransparent',885,54).outputs[0])
    put(surf.inputs[1],source.outputs[0])
    put(node('OutputMaterial',1250,310).inputs['Surface'],surf.outputs[0])


def _instruments():
    # A sliver of tungsten from above left gives the needle its own
    # shadow on the backlit scale, and picks out the turned brass pivot.
    dial=_light('Dial return',(.54,.018,1.295),(.641,.134,1.226),(1.,.494,.228),
                .065,.041,.014,97.,bounces=0,only=('RACK',))
    dial.specular_factor=.17
    for f,k in base.POWER_KEYS:
        dial.energy=.065*k
        dial.keyframe_insert('energy',frame=f)

    # The glow on the jamb and frost tracks the rack channels, even as
    # new pilot lenses are added or the order of the materials changes.
    for tags,x,z,watts,label in [(('bar',),.424,1.26,.025,'Ladder'),
                                  (('link','fault','aged','lock'),base.LED_FIELD[0],1.23,.021,'Traffic')]:
        sources=[]
        for m in bpy.data.materials:
            if not m.users or not m.name.lower().startswith(tuple('rack_emit_'+t for t in tags)): continue
            if not m.use_nodes: continue
            for n in m.node_tree.nodes:
                if n.type!='BSDF_PRINCIPLED': continue
                st=n.inputs['Emission Strength']
                anim=m.node_tree.animation_data
                fc=anim.action.fcurves.find(st.path_from_id('default_value')) if anim and anim.action else None
                if not fc: continue
                # The source colour can be connected to a procedural lens.
                # Use its nominal blue-green or amber filter in that case.
                col=n.inputs['Emission Color'].default_value
                sources.append((Vector(col[:3]),fc))
        if not sources: continue
        d=_light(label,(x,.105,z),(x,-.12,z-.075),(.15,1.,.318),watts,.083,.089,
                 146.,bounces=0,only=('GLASS','FRAME'))
        for f in range(base.FRAMES[0],base.FRAMES[1]+1):
            c=sum((rgb*max(0.,fc.evaluate(f)) for rgb,fc in sources), Vector((0.,0.,0.)))
            scale=max(.0001,*c)
            d.energy=watts*scale/(2.*len(sources))
            d.color=c/scale
            d.keyframe_insert('energy',frame=f)
            d.keyframe_insert('color',frame=f)
        for curve in d.animation_data.action.fcurves:
            for pt in curve.keyframe_points: pt.interpolation='LINEAR'


def _practicals(s):
    used=set()
    for ob in list(s.objects):
        if ob.type!='LIGHT' or '_LAMP_' not in ob.name or ob.data in used: continue
        d=ob.data
        used.add(d)
        kind=_kind(ob.name)
        delta,gain=_roll(ob.name)
        factor={'sodium':1.042,'red':6.4,'tube':.78,'dial':.968}.get(kind,1.)
        if kind=='led':
            d.color=(d.color[0]*(1.-delta*.00036),d.color[1],d.color[2]*(1.+delta*.00053))
        else:
            d.color=_colour(kind,delta)
        d.exposure+=log2(gain*factor)
        d.cycles.max_bounces=2 if kind=='sodium' else 1
        if kind in ('sodium','red') and d.type=='POINT':
            _corona(s,ob,kind)
    for mat in bpy.data.materials:
        if '_EMIT_' not in mat.name or not mat.users or not mat.use_nodes: continue
        kind=_kind(mat.name)
        delta,gain=_roll(mat.name)
        factor={'red':.75,'sodium':.67,'tube':1.12,'dial':1.22}.get(kind,1.08)
        mat.cycles.emission_sampling='NONE'
        if mat.name=='RACK_EMIT_dial': factor*=.817
        if mat.name.startswith(('RACK_EMIT_bar','RACK_EMIT_link')): factor*=1.21
        trim_emit(mat,factor*gain)
        for n in mat.node_tree.nodes:
            if n.type=='BSDF_PRINCIPLED': col=n.inputs['Emission Color']
            elif n.type=='EMISSION': col=n.inputs['Color']
            else: continue
            if col.is_linked: continue
            if kind in ('sodium','red','tube'):
                col.default_value=(*_colour(kind,delta),1.)
            elif kind=='dial':
                col.default_value=(1.,.515,.168,1.)
            elif kind=='led':
                rgb=col.default_value
                rgb[0]*=1-delta*.00036
                rgb[2]*=1+delta*.00053


def _squall(s):
    """Windblown ice hanging in the two valleys below the aerial.

    A pair of depth-separated sheets integrate single scattering along
    shallow sight lines. Transmittance 1-a and air colour times a. No
    refraction or shadow rays, no volume sampling in front of the lamps.
    """
    def sheet(name,distance,amount,rgb,yaw,velocity,seed):
        name='LOOK_'+name
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        m.cycles.emission_sampling='NONE'
        nt=m.node_tree
        node,val,calc,_=_shading(nt)
        def texture(vector,stretch,frequency,speed,distort,x,y):
            skew=node('VectorMath',x,y)
            skew.operation='MULTIPLY'
            val(skew.inputs[0],vector)
            val(skew.inputs[1],stretch)
            trail=node('VectorMath',x+180,y)
            trail.operation='ADD'
            val(trail.inputs[0],skew.outputs[0])
            for f in (1,120):
                advect=(60-f)/24*speed
                trail.inputs[1].default_value=(stretch[0]*advect,seed,-.03*advect*stretch[2])
                trail.inputs[1].keyframe_insert('default_value',frame=f)
            tex=node('TexNoise',x+360,y)
            val(tex.inputs[0],trail.outputs[0])
            tex.inputs['Scale'].default_value=frequency
            tex.inputs['Detail'].default_value=6.3
            tex.inputs['Roughness'].default_value=.57
            tex.inputs['Distortion'].default_value=distort
            return tex.outputs[0]
        pos=node('NewGeometry',-1300,30).outputs['Position']
        v=node('VectorRotate',-1110,30)
        v.rotation_type='Y_AXIS'
        val(v.inputs[0], pos)
        v.inputs['Angle'].default_value=yaw
        mode=v.outputs[0]
        curl=texture(mode,(.158,.15,.88),12./distance,velocity,.34,-860,370)
        dust=texture(mode,(.28,.5,1.),38./distance,velocity*1.33,.18,-860,-140)
        ribbon=calc('MULTIPLY_ADD',curl,.76,-200,250,calc('MULTIPLY',dust,.24,-250,-80))
        ribbon=calc('MULTIPLY_ADD',ribbon,3.18,0,250,-1.12,True)
        sp=node('SeparateXYZ',-440,-580)
        val(sp.inputs[0],pos)
        altitude=calc('MULTIPLY_ADD',sp.outputs[2],-2.75/distance,-140,-410,1.06,True)
        taper=calc('MULTIPLY_ADD',altitude,amount,150,-170,0.)
        a=calc('MULTIPLY',ribbon,taper,380,80)
        t=node('BsdfTransparent',520,420)
        e=node('Emission',520,-210)
        e.inputs[0].default_value=(*rgb,1.)
        q=node('MixShader',760,260)
        for i,val0 in enumerate((a,t.outputs[0],e.outputs[0])):
            val(q.inputs[i],val0)
        val(node('OutputMaterial',960,260).inputs['Surface'],q.outputs[0])
        for fc in nt.animation_data.action.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'
        me=bpy.data.meshes.new(name)
        d=distance
        me.from_pydata([(.95*x-.31*d+5,.31*x+.95*d-16,z) for x,z in
                         [(-1.3*d,-40),(1.3*d,-40),(1.3*d,d),(-1.3*d,d)]],[],[(0,1,2,3)])
        me.materials.append(m)
        ob=bpy.data.objects.new(name,me)
        ob.visible_diffuse=ob.visible_glossy=ob.visible_shadow=False
        ob.visible_transmission=ob.visible_volume_scatter=False
        ob.hide_select=True
        ob.display_type='WIRE'
        s.collection.objects.link(ob)
    sheet('Cirque',122.,.92,(.108,.16,.244),-.185,6.1,7.5)
    sheet('Scree',42.,.43,(.144,.184,.258),.083,3.2,-2.4)


def _air(s):
    _squall(s)
    # Mist beyond the aerials only. Preserve the near planes pixel-for-pixel.
    layer=s.view_layers[0]
    layer.use_pass_mist=True
    mist=s.world.mist_settings
    mist.start=21.
    mist.depth=235.
    mist.falloff='LINEAR'
    nt,out,src=filmlook._tree(s)
    rl=next(n for n in nt.nodes if n.type=='R_LAYERS')
    w=filmlook._math(nt,'LOOK_depth','MULTIPLY',rl.outputs['Mist'],.232,x=0,y=-300)
    sky=filmlook._mix(nt,'LOOK_scatter','MIX',src,(.064,.091,.167,1.),x=200,y=100)
    nt.links.new(w,sky.node.inputs[0])
    glow=filmlook._new(nt,'Glare','LOOK_aerosol',420,100)
    glow.glare_type='BLOOM'
    glow.quality='HIGH'
    for k,v in [('Threshold',.71),('Smoothness',.33),('Size',.81),
                ('Strength',.29),('Saturation',1.12)]:
        glow.inputs[k].default_value=v
    nt.links.new(sky,glow.inputs[0])
    nt.links.new(glow.outputs[0],out.inputs[0])
    out.location=(660,100)


def _finish(s):
    s.render.compositor_device='CPU'
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=EXPOSURE
    c=s.cycles
    c.use_denoising=True
    c.denoiser='OPENIMAGEDENOISE'
    c.denoising_input_passes='RGB_ALBEDO_NORMAL'
    c.denoising_prefilter='ACCURATE'
    c.denoising_use_gpu=True
    c.use_light_tree=True
    c.max_bounces=7
    c.filter_width=1.24
    c.diffuse_bounces=2
    c.glossy_bounces=3
    c.transmission_bounces=6
    c.transparent_max_bounces=14
    c.caustics_reflective=c.caustics_refractive=False
    c.sample_clamp_indirect=5.
    c.sample_clamp_direct=35.
    _air(s)
    filmlook.motion_blur(s,.24)
    filmlook.grade(s,saturation=.982,look=s.view_settings.look)
    filmlook.lens(s,grain=.025,grain_size=1.3,chroma=.29,halation=.206,
                  softness=0.,chromatic=.0017,distortion=-.002,vignette=.36)


def apply():
    s=bpy.context.scene
    _world(s)
    _practicals(s)
    _exterior()
    _instruments()
    _finish(s)
