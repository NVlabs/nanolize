"""The last drops. A break in the clouds along the street at closing time."""
import math
import random
import bpy
import filmlook


def _sky(scene):
    """Open sky, wet slate overhead, a narrow brighter western horizon and a
    second cooler break above the alley. Directions are from surface to sky."""
    world = scene.world = bpy.data.worlds.new("LOOK_rain_break")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    def node(kind, name, x, y):
        n = nt.nodes.new('ShaderNode'+kind)
        n.name = n.label = name
        n.location = (x, y)
        return n
    wire = nt.links.new
    coord = node("TexCoord", "Street bearings", -1250, 30).outputs['Generated']
    split = node("SeparateXYZ", "Elevation", -970, 490)
    wire(coord, split.inputs[0])
    ramp = node("ValToRGB", "Violet cloud bank", -680, 490)
    wire(split.outputs['Z'], ramp.inputs[0])
    cr = ramp.color_ramp
    cr.interpolation = 'EASE'
    cr.elements[0].color = (.035,.04,.065,1)
    cr.elements[1].color = (.111,.173,.38,1)
    for pos, rgb in ((.08,(.125,.15,.24)),(.24,(.32,.358,.622)),(.59,(.162,.222,.452))):
        cr.elements.new(pos).color = (*rgb,1)
    sky = ramp.outputs[0]

    # A broad elliptical patch of light, sampled by Cycles as part of the sky.
    def patch(title, direction, falloff, rgb, y, sky):
        stretch = node('VectorMath',title+' axis', -990,y)
        stretch.operation = 'SUBTRACT'
        wire(coord,stretch.inputs[0])
        stretch.inputs[1].default_value = direction
        scale = node('VectorMath',title+' width', -800,y)
        scale.operation = 'MULTIPLY'
        wire(stretch.outputs[0],scale.inputs[0])
        scale.inputs[1].default_value = falloff
        length = node('VectorMath',title+' radius',-610,y)
        length.operation='DOT_PRODUCT'
        for s in length.inputs[:2]:
            wire(scale.outputs[0],s)
        power = node("Math",title+' penumbra', -420,y)
        power.operation = 'POWER'
        power.inputs[0].default_value = math.exp(-1)
        wire(length.outputs['Value'],power.inputs[1])
        add = node("MixRGB",title,-190,y+240)
        add.blend_type='ADD'
        wire(power.outputs[0], add.inputs[0])
        wire(sky,add.inputs[1])
        add.inputs[2].default_value = (*rgb,1)
        return add.outputs[0]
    sky = patch("Last light down West St",(-.913,-.319,.258),(4.9,5.42,9.45),(39.1,22.5,14.08),100,sky)
    sky = patch("Blue opening above lane",(.27,.49,.83),(2.9,2.2,2.5),(.9,1.55,3.1),-260,sky)
    sky = patch("Open strip east of canopy",(.76,-.43,.49),(3.4,2.4,4.1),(1.11,2.01,4.22),-610,sky)

    # Ragged cloud bottoms seen between rooflines and also in glass and puddles.
    stretch = node('VectorMath','Rain cloud layers',-250,-750)
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(2.2,2.5,12.0)
    wire(coord,stretch.inputs[0])
    noise = node('TexNoise','Cloud cover',-40,-540)
    noise.inputs['Scale'].default_value=3.1
    noise.inputs['Detail'].default_value=4.0
    noise.inputs['Roughness'].default_value=.54
    wire(stretch.outputs[0],noise.inputs[0])
    clouds = node('ValToRGB','Pearl edges',180,-410)
    wire(noise.outputs['Fac'],clouds.inputs[0])
    layers=clouds.color_ramp
    layers.elements[0].position=.295
    layers.elements[0].color=(.45,.50,.66,1)
    layers.elements[1].position=.661
    layers.elements[1].color=(1.4,1.31,1.1,1)
    layers.elements.new(.485).color=(.90,.94,1,1)
    cover=node('MixRGB','Overcast',480,120)
    cover.blend_type='MULTIPLY'
    cover.inputs[0].default_value=.77
    wire(sky,cover.inputs[1])
    wire(clouds.outputs[0],cover.inputs[2])
    sky=cover.outputs[0]
    bg = node("Background","Cloud light",670,120)
    wire(sky, bg.inputs[0])
    bg.inputs[1].default_value = .95
    out = node('OutputWorld','Street',850,120)
    wire(bg.outputs[0],out.inputs['Surface'])
    world.cycles.sampling_method = 'MANUAL'
    world.cycles.sample_map_resolution = 512


def _batch(name):
    # Stable under changes to package population or load order.
    age = random.Random("Rain 86 / "+name)
    return age.uniform(-300,300), age.uniform(.68,1.32)


def _colour(rgb, delta):
    # Local slope of blackbody RGB around the chosen stock; green and
    # magenta deviations of old tubes are kept in the base swatch.
    r,g,b = rgb
    t = delta/300
    if r > b:
        return min(r,1),min(1,g+.051*t),max(.004,min(1,b+.047*t))
    return max(.01,min(1,r-.05*t)),min(1,g-.029*t),min(1,b)


def _kind(package,label,typ):
    """Recognisable fixtures take priority over room defaults."""
    s=label.lower()
    if any(w in s for w in ('tv','televis','crt')): return 'tv'
    if any(w in s for w in ('sweep','bike','moto','headl')) or (typ=='SPOT' and package=='LIFE'):
        return 'motor'
    if any(w in s for w in ('wick','oil_lamp','candle','kerosene')): return 'oil'
    if any(w in s for w in ('lantern','paperglow')): return 'paper'
    if any(w in s for w in ('tube','strip','fluo','neon','cool')): return 'tube'
    if any(w in s for w in ('bulb','incand','tungsten','filament','pear')): return 'bulb'
    if package=='FIRE' or 'flame' in s: return 'gas'
    if package=='LIFE': return 'paper'
    if package=='FRAME': return 'tube' if typ=='AREA' else 'bulb'
    if package=='EAST' and typ=='AREA': return 'tube'
    return 'room'


# Integrated output relative to each builder's scale. Colour is scene linear.
STOCK = {
    'bulb':((1,.501,.218),1.09),
    'tube':((.568,1,.848),.79),
    'paper':((1,.218,.079),1.13),
    'oil':((1,.228,.018),1.0),
    # The reflector concentrates the output into the moving ellipse.
    # Metered on spokes at frame 40 and the yellow fruit crate at 76.
    'motor':((1,.672,.362),3.08),
    'tv':((.312,.517,1),1.0),
    'room':((1,.55,.31),1.0),
}
LOCAL = {
    ('WEST','room'):((1,.609,.484),1.75),
    ('HOUSE','room'):((1,.455,.192),1.12),
    ('EAST','tube'):((.673,1,.505),2.04),
    ('LANE','room'):((1,.491,.127),1.2),
}


def _near_field(data,smooth):
    """Approximate the falloff of a luminous shell near the shade."""
    if data.use_nodes: return
    data.use_nodes=True
    nt=data.node_tree
    em=next(n for n in nt.nodes if n.type=='EMISSION')
    fall=nt.nodes.new('ShaderNodeLightFalloff')
    fall.inputs['Strength'].default_value=em.inputs['Strength'].default_value
    fall.inputs['Smooth'].default_value=smooth
    fall.location=(em.location.x-220,em.location.y)
    nt.links.new(fall.outputs['Quadratic'],em.inputs['Strength'])


def _lamps(scene):
    processed=set()
    for ob in scene.objects:
        if ob.type!='LIGHT' or '_LAMP_' not in ob.name: continue
        la=ob.data
        if la in processed: continue
        processed.add(la)
        pkg,label=ob.name.split('_LAMP_',1)
        kind=_kind(pkg,label,la.type)
        dt,gain=_batch(ob.name)
        rgb,strength=LOCAL.get((pkg,kind), STOCK.get(kind,(tuple(la.color),1)))
        if not la.animation_data or not la.animation_data.action or not any(
                f.data_path=='color' for f in la.animation_data.action.fcurves):
            la.color=_colour(rgb,dt)
        if pkg=='FRAME' and kind=='bulb' and la.type=='POINT':
            _near_field(la,.046)
        # Keep keyed energy, including failing ballasts and the headlight sweep.
        la.exposure += math.log2(gain*strength)
        if kind=='motor' or (not la.animation_data and la.energy*gain < 4):
            la.cycles.max_bounces = 1
        print('LOOK',ob.name,kind, 'RGB',tuple(round(x,3) for x in la.color),
              'W at setup',round(la.energy*2**la.exposure,2))


def _frosted(nt,socket,tube):
    """At grazing angles one looks through much more opal glass.
    Retain a bright center with warmer edges and worn tube ends."""
    if socket.is_linked: return
    link=nt.links.new
    def add(kind,x,y):
        n=nt.nodes.new("ShaderNode"+kind)
        n.location=(x,y)
        return n
    facing=add("LayerWeight",-1030,-860)
    facing.inputs['Blend'].default_value=.50
    profile=add("ValToRGB",-790,-850)
    profile.name=profile.label='LOOK_Opal'
    link(facing.outputs['Facing'],profile.inputs[0])
    ramp=profile.color_ramp
    ramp.interpolation='EASE'
    rgb=socket.default_value[:3]
    def stop(position,strength):
        n=ramp.elements[0] if position==0 else ramp.elements[-1] if position==1 else ramp.elements.new(position)
        n.color=(*(a*b for a,b in zip(rgb,strength)),1)
    if tube:
        stop(0,(1,1,1))
        stop(.58,(.77,.88,.84))
        stop(1,(.36,.47,.40))
        import base
        geometry=add("NewGeometry",-1210,-1250)
        sep=add("SeparateXYZ",-1030,-1250)
        link(geometry.outputs['Position'],sep.inputs[0])
        dist=add("Math",-850,-1250)
        dist.operation='SUBTRACT'
        dist.inputs[1].default_value=base.TUBE[0]
        link(sep.outputs['X'],dist.inputs[0])
        ab=add("Math",-670,-1250)
        ab.operation='ABSOLUTE'
        link(dist.outputs[0],ab.inputs[0])
        ends=add("MapRange",-490,-1250)
        link(ab.outputs[0],ends.inputs[0])
        ends.inputs['From Min'].default_value=base.TUBE_LEN*.439
        ends.inputs['From Max'].default_value=base.TUBE_LEN*.491
        ends.inputs['To Min'].default_value=1.
        ends.inputs['To Max'].default_value=.32
        ends.clamp=True
        scale=add("VectorMath",-238,-910)
        scale.operation='SCALE'
        link(profile.outputs[0],scale.inputs[0])
        link(ends.outputs[0],scale.inputs['Scale'])
        link(scale.outputs[0],socket)
    else:
        stop(0,(1.2,1.18,1))
        stop(.45,(.55,.42,.32))
        stop(1,(.135,.08,.047))
        link(profile.outputs[0],socket)


def _emissions():
    # Multipliers preserve authored texture, filament variation and keyed glow.
    # Each is independent of the effective wattage of the corresponding source.
    for mat in bpy.data.materials:
        if not mat.users or '_EMIT_' not in mat.name or not mat.use_nodes: continue
        pkg,label=mat.name.split('_EMIT_',1)
        kind=_kind(pkg,label,None)
        dt,gain=_batch(mat.name)
        gain *= {'WEST':.74,'HOUSE':.92,'LANE':.69,'EAST':.63,'FIRE':1.0,
                 'LIFE':1.11,'FRAME':1.22}.get(pkg,1)
        if kind=='tv': gain*=.93
        if pkg=='FRAME' and kind=='tube': gain*=.52
        t=dt/300
        tint=(1-.058*t,1+.019*t,1+.152*t)
        if kind=='paper': tint=(1,.406,.42)
        if kind=='gas': tint=(1,1,1)
        if pkg=='FRAME' and kind=='tube': tint=(.79,1,.96)
        if pkg=='FRAME' and kind=='bulb': tint=(1,.9,.73)
        if kind=='tv': tint=(.94,.91,1.1)
        nt=mat.node_tree
        action=nt.animation_data.action if nt.animation_data else None
        for node in list(nt.nodes):
            if node.type=='BSDF_PRINCIPLED':
                color=node.inputs['Emission Color']
            elif node.type=='EMISSION':
                color=node.inputs['Color']
            else: continue
            factor=tuple(x*gain for x in tint)
            if color.is_linked:
                before=color.links[0].from_socket
                scale=nt.nodes.new('ShaderNodeVectorMath')
                scale.operation='MULTIPLY'
                scale.name=scale.label='LOOK_Transmission'
                scale.location=(node.location.x-180,node.location.y-260)
                scale.inputs[1].default_value=factor
                nt.links.new(before,scale.inputs[0])
                nt.links.new(scale.outputs[0],color)
            elif not action or not any(f.data_path==color.path_from_id('default_value') for f in action.fcurves):
                rgb=color.default_value[:3]
                color.default_value=(*(v*f for v,f in zip(rgb,factor)),1)
                if mat.name in ('FRAME_EMIT_Opal','FRAME_EMIT_Fluorescent'):
                    _frosted(nt,color,kind=='tube')


def _east_globe(scene):
    """Find the actual bottom of the spun glass. The length and height
    of the replacement arm can change independently of the pole."""
    from mathutils import Vector
    import base
    x,y,_=base.POLES[1]
    for ob in scene.objects:
        if ob.type!='MESH' or ob.hide_render or not ob.name.startswith('WIRE_'):
            continue
        me=ob.data
        slot=me.materials.find('WIRE_milk')
        if slot<0: continue
        verts={i for f in me.polygons if f.material_index==slot for i in f.vertices}
        coords=(ob.matrix_world @ me.vertices[i].co for i in verts)
        glass=[p for p in coords if x-1.65<p.x<x-.31 and abs(p.y-y)<.6 and 3.7<p.z<5.2]
        if len(glass)<32: continue
        bottom=min(p.z for p in glass)
        tip=[p for p in glass if p.z < bottom+.064]
        mean=sum(tip,Vector())/len(tip)
        return Vector((mean.x,mean.y,bottom))


def _street(scene):
    # Only the eastern porcelain streetlight still works.
    if any(o.type=='LIGHT' and o.name.startswith('WIRE_LAMP_') for o in scene.objects): return
    from mathutils import Vector
    bottom=_east_globe(scene)
    if bottom is None: return
    data=bpy.data.lights.new("LOOK_East_ceramic",'POINT')
    data.energy=65
    data.color=(.595,1.0,.841)
    data.shadow_soft_size=.186
    # Limit irradiance within a handspan of the filament, otherwise
    # the whole enamel shade and service box turn white.
    _near_field(data,.102)
    ob=bpy.data.objects.new(data.name,data)
    ob.location=bottom-Vector((0,0,.023))
    print("LOOK east milk glass",tuple(round(v,3) for v in bottom))
    scene.collection.objects.link(ob)
    return ob


def _windows(scene):
    from mathutils import Vector
    def window(label,pos,direction,size,rgb,power,bounces):
        data=bpy.data.lights.new("LOOK_"+label,'AREA')
        data.energy=power
        data.color=rgb
        data.shape='RECTANGLE'
        data.size,data.size_y=size
        data.cycles.max_bounces=bounces
        ob=bpy.data.objects.new(data.name,data)
        ob.location=pos
        ob.rotation_euler=Vector(direction).to_track_quat('-Z','Y').to_euler()
        scene.collection.objects.link(ob)

    # A dim pinkish window across the street. Seen as a vertical line
    # in rolled tin, polished steel, glass and the wet backs of the bikes.
    window("opposite_window",(-5.22,-16.35,1.99),(0,1,0),
           (1.20,2.15),(1,.673,.62),67,2)
    # The luminous panels in these openings are out of light sampling.
    # Return some of their light to hanging clothes and wet pavers.
    shop=bpy.data.materials.get('LANE_EMIT_shop')
    if shop and shop.users:
        window("lattice",(5.609,5.01,4.96),(-1,0,-.05),
               (.77,1.23),(1,.633,.333),10.5,1)
        window("sundries",(4.10,24.36,1.47),(0,-1,0),
               (1.88,1.95),(1,.535,.285),8.5,1)


def _air(scene):
    # The lane traps moisture under the washing. One homogeneous slab
    # out of the cameras' way, with no global volume over the street.
    filmlook.haze(scene, density=.014, box=((2.35,.10,-.1),(5.85,22.2,7.7)),
                  layers=1, anisotropy=.25, color=(.79,.88,1))
    # A very light veil confined to distant surfaces, chiefly up the lane.
    # Cycles' mist pass respects transparent details and soft silhouettes.
    scene.view_layers[0].use_pass_mist=True
    mist=scene.world.mist_settings
    mist.start=4.3
    mist.depth=35
    mist.falloff='QUADRATIC'
    scene.use_nodes=True
    nt=scene.node_tree
    rl=next(n for n in nt.nodes if n.type=='R_LAYERS')
    out=next(n for n in nt.nodes if n.type=='COMPOSITE')
    fac=nt.nodes.new('CompositorNodeMath')
    fac.name=fac.label='LOOK_distance'
    fac.operation='MULTIPLY_ADD'
    fac.inputs[2].default_value=.006
    fac.inputs[1].default_value=.159
    fac.location=(rl.location.x+245,rl.location.y-220)
    nt.links.new(rl.outputs['Mist'],fac.inputs[0])
    mix=nt.nodes.new('CompositorNodeMixRGB')
    mix.name=mix.label='LOOK_damp_air'
    mix.inputs[2].default_value=(.178,.228,.344,1)
    mix.location=(rl.location.x+440,rl.location.y)
    nt.links.new(fac.outputs[0],mix.inputs[0])
    nt.links.new(rl.outputs['Image'],mix.inputs[1])
    # Short-range diffusion at lamp cores. A separate, wider red
    # halation comes from filmlook.lens at the end of the chain.
    glow=nt.nodes.new('CompositorNodeGlare')
    glow.name=glow.label="LOOK_lamp_diffusion"
    glow.glare_type='FOG_GLOW'
    glow.quality='MEDIUM'
    glow.inputs['Strength'].default_value=.265
    glow.inputs['Threshold'].default_value=.75
    glow.inputs['Size'].default_value=.53
    glow.inputs['Smoothness'].default_value=.22
    glow.inputs['Tint'].default_value=(1,.9,.845,1)
    glow.location=(mix.location.x+230,mix.location.y)
    out.location.x=glow.location.x+230
    nt.links.new(mix.outputs[0],glow.inputs[0])
    nt.links.new(glow.outputs[0],out.inputs[0])


def apply():
    scene=bpy.context.scene
    scene.render.compositor_device='CPU'
    scene.view_settings.view_transform='AgX'
    c=scene.cycles
    cap=c.samples
    filmlook.quality(scene,'wide')
    c.samples=cap
    c.max_bounces=6
    c.diffuse_bounces=2
    c.glossy_bounces=3
    c.transmission_bounces=5
    c.transparent_max_bounces=14
    c.sample_clamp_direct=40
    c.sample_clamp_indirect=6
    c.blur_glossy=.65
    c.filter_width=1.22
    _sky(scene)
    _lamps(scene)
    _emissions()
    _street(scene)
    _windows(scene)
    _air(scene)
    filmlook.grade(scene,saturation=.955,look='AgX - Medium High Contrast',exposure=.415)
    filmlook.lens(scene,grain=.032,grain_size=1.45,chroma=.24,halation=.245,
                  softness=0,chromatic=.003,distortion=-.004,vignette=.205)
