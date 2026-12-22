"""One more portion | 18:45, a kitchen facing the last silver in the rain.
All color values here are scene-linear, before the tungsten stock correction.
"""
from math import radians, log2
from mathutils import Vector, Quaternion
import random
import bpy
import filmlook


def _sky(sc):
    w = bpy.data.worlds.new("LOOK_Indigo")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs[1].default_value = .39
    # Wide silver break below the cloud bank, just north of west. No sun.
    uv = nt.nodes.new('ShaderNodeTexCoord')
    dot = nt.nodes.new('ShaderNodeVectorMath')
    dot.operation = 'DOT_PRODUCT'
    dot.inputs[1].default_value = Vector((-1, .058, .12)).normalized()
    uv.location = (-960,0)
    dot.location = (-750,0)
    nt.links.new(uv.outputs['Generated'],dot.inputs[0])
    cloud = nt.nodes.new('ShaderNodeValToRGB')
    cloud.location = (-525,0)
    nt.links.new(dot.outputs['Value'], cloud.inputs[0])
    cr = cloud.color_ramp
    cr.interpolation = 'EASE'
    cr.elements[0].position = .67
    cr.elements[0].color = (.34,.46,.75,1)
    cr.elements[1].color = (1.86,2.15,2.45,1)
    nt.links.new(cloud.outputs[0],bg.inputs[0])


def _area(col, name, pos, target, size, watts, color, spread=150, roll=0, bounces=2):
    name = 'LOOK_' + name
    lt = bpy.data.lights.new(name, 'AREA')
    lt.shape = 'RECTANGLE'
    lt.size, lt.size_y = size
    lt.energy, lt.color, lt.spread = watts, color, radians(spread)
    lt.cycles.max_bounces = bounces
    ob = bpy.data.objects.new(name,lt)
    col.objects.link(ob)
    ob.location = pos
    q = (Vector(target)-Vector(pos)).to_track_quat('-Z','Y')
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = q @ Quaternion((0,0,1), radians(roll))
    return ob


def _rig(sc):
    col = bpy.data.collections.new("LOOK")
    sc.collection.children.link(col)
    def card(*args, **kw):
        return _area(col,*args,**kw)
    # Wet slate and the two enamel shades pick up strips of open sky.
    card('Sky break',(-3.6,-4.8,5.9),(0,-4.6,0),(4.7,2.2),236,(.45,.64,1),103)
    # Shopfront light just clears the raised steps. Break up the
    # reflections under the moving rings on the far side of the road.
    card('Open door',(-.973,-7.79,.488),(-.74,-5.68,0),(.337,.647),.842,(1,.489,.194),113,bounces=1)
    card('Under shutter',(1.021,-7.316,.419),(.87,-5.86,0),(.298,.454),.309,(.455,.785,.81),106,bounces=1)
    card('Awning',(-.63,-2.62,2.88),(.2,-.56,2.02),(3.5,.44),27,(.51,.74,1),105)
    card('Fascia',(.11,-.11,2.359),(.12,-.67,2.16),(2.21,.231),8.2,(.56,.91,.895),119,bounces=1)
    card('Rain',(-1.38,-1.28,1.80),(1.68,1.37,1.49),(.52,1.1),17,(.34,.6,1),97)
    # A warm slash on the range, colder light from the pantry at its far edge.
    card('Copper',(-.408,-.116,1.72),(-.96,1.046,.865),(.36,.238),5.16,(1,.474,.166),70)
    card('Blanch',(.719,-.867,1.81),(1.061,-.216,1.17),(.148,.12),1.9,(1,.559,.252),57,bounces=1)
    card('Steam',(-1.451,1.12,1.953),(-.829,.685,1.128),(.174,.27),1.99,(.567,.83,.94),75)
    # Seen in the narrow wet rim, the long reflection slips from one side
    # of the print to the other as the second camera moves east.
    card('Sill',(.071,.528,1.331),(.18,-.29,.91),(.015,.5),.165,(.858,.92,1),68,roll=32,bounces=1)
    card('Wireless',(1.027,2.383,1.912),(1.404,3.296,1.456),(.43,.19),1.36,(1,.78,.48),66)
    # Low, south-east return on the raw dough. A cool pin in the rinse bead.
    card('Starch',(1.685,2.11,1.125),(1.256,2.349,1.022),(.16,.065),.831,(1,.702,.495),37,bounces=1)
    card('Tile return',(1.157,2.726,1.093),(1.256,2.332,1.01),(.102,.05),.053,(.453,.733,.97),58,bounces=1)
    card('Glaze',(1.213,2.289,.958),(1.234,2.245,.984),(.057,.014),.0178,(.53,.756,1),76,bounces=1)
    card('Greens',(.776,.319,1.82),(1.376,1.64,1.024),(.334,.18),2.79,(1,.671,.414),63,bounces=1)
    card('Cold return',(.87,2.96,1.79),(-1.18,3.65,1.24),(.85,.4),11,(.32,.61,.93),110)
    card('Scullery',(.87,3.51,2.37),(.64,4.95,1.05),(.83,.41),7,(.46,.83,.71),115)
    # Diffuse bounce only. A direct reflection of this fill on the pass
    # would obscure the ring as focus moves to the pot.
    card('Aisle',(.67,2.277,2.211),(-.54,.24,1.12),(1.2,.91),17.4,(.636,.822,.94),118).visible_glossy=False
    card('Floor bounce',(.62,1.24,.33),(-.29,.18,.69),(.97,.542),.87,(.72,.67,.61),122,bounces=1)
    # Warm light falls through the moving reeds and across the wet floor.
    card('Passage',(.185,6.59,1.456),(-.09,4.68,.22),(.164,.104),2.13,(1,.49,.211),60,bounces=1)
    card('Reeds',(-.33,6.03,1.7),(-.12,7.29,1.02),(.49,.35),4.5,(1,.475,.237),87)


# Fixed colors of the shared fittings. Other lamps are sorted by kind below.
EAST = (1,.447,.169)
WEST = (1,.389,.105)
TUBE = (.894,1,.662)
COAL = (1,.126,.008)
HALL = (1,.466,.214)
GROCER = (1,.49,.198)
REPAIR = (.82,.942,.965)


def _fixture(pkg, name, color, shape):
    """Supply color and a gain relative to builder power. Preserve animation."""
    key = name.lower()
    rng = random.Random('19860918_'+pkg+'_'+key)
    scale = rng.uniform(.67,1.33)
    # Keep the surveyed temperatures of the two steady pendants and the
    # work tube, trimming them together with the return from their shades.
    if pkg=='HATCH':
        if key in ('east','1'): return EAST, scale
        if key in ('west','0'): return WEST, scale
    if pkg=='ELM' and key in ('tube','task'):
        return TUBE, .26 if shape=='POINT' else .064
    if pkg=='REAR' and key=='passage': return HALL, 1.16
    if pkg=='FIRE' and key in ('grate','coal'): return COAL, 1.0
    if pkg=='SHOPS':
        if key in ('grocer','warm','filament'): return GROCER, 1.13
        if key in ('repair','cool','tube'): return REPAIR, .97

    # An extra window or globe in a later assembly gets the same age each
    # rebuild independent of object order. The fixed hero bulbs above are steady.
    def has(*tokens):
        return any(t in key for t in tokens)
    if pkg=='FIRE' or has('ember','coal','firebox'):
        return COAL,scale
    if has('tv','television'):
        return (.44,.59,1),scale
    tube = has('tube','fluor','strip') or pkg=='ELM'
    hot = has('warm','opal','filament','tungsten','bulb','globe')
    cool = has('cold','cool','blue') or (pkg=='SHOPS' and color[2]>.6*color[0])
    if tube:
        k=4300 if not cool else 5500
    elif hot or pkg in ('HATCH','REAR','DIAL'):
        k=2900 if pkg!='REAR' else 3200
    else:
        k=5500 if cool or (shape=='AREA' and color[2]>.57*color[0]) else 3200
    t=k+rng.uniform(-300,300)
    # Interpolate in linear RGB between the fitting colors.
    table = [(2350,(1,.304,.050)),(2700,WEST),(2950,EAST),(3200,GROCER),
             (4300,(1,.735,.49)),(5500,REPAIR),(5900,(.79,.875,1))]
    for (x,c),(y,d) in zip(table,table[1:]):
        if x <= t < y:
            rgb = tuple(a + (b-a)*(t-x)/(y-x) for a,b in zip(c,d))
            break
    else:
        rgb = tuple(color[:3])
    if tube:
        rgb=(rgb[0],rgb[1]*rng.uniform(1.07,1.24),rgb[2])
    return rgb,scale


def _cores(m,pkg,name):
    """Grade only the luminous part. Preserve linked maps and animated coals."""
    m.cycles.emission_sampling='NONE'
    if pkg=='FIRE':
        return
    key=name.lower()
    for node in m.node_tree.nodes:
        if node.type=='EMISSION':
            color=node.inputs['Color']
            power=node.inputs['Strength']
        elif node.type=='BSDF_PRINCIPLED':
            color=node.inputs['Emission Color']
            power=node.inputs['Emission Strength']
            if not power.is_linked and not power.default_value:
                continue
        else:
            continue
        rgb=None
        gain=1.
        if pkg=='LIFE':
            # Haze, glints and midges aren't practical bulbs.
            if 'stock' in key: gain=.26
            elif 'blanch' in key: gain=.66
            else: continue
        elif pkg=='HATCH' and key in ('east_opal','west_opal','east_reflector','west_reflector'):
            rgb=EAST if 'east' in key else WEST
            gain=.84 if 'reflector' in key else (.74 if 'west' in key else .8)
        elif pkg=='SHOPS' and key in ('filament','warm','cool','tube','smoke'):
            rgb={'filament':GROCER, 'warm':GROCER,'tube':REPAIR,'cool':REPAIR}.get(key)
            gain={'filament':.61,'warm':.74,'cool':.78,'tube':.39,'smoke':.62}[key]
        elif pkg=='ELM' and key=='tube':
            rgb=TUBE
            gain=.72
        elif pkg=='REAR' and 'passage' in key:
            rgb=HALL
            gain=.69
        elif pkg=='DIAL' and 'dial' in key:
            rgb=(1,.367,.088)
            gain=1.6
        else:
            rgb,gain=_fixture(pkg,key,color.default_value,'MESH')

        if rgb and not color.is_linked:
            color.default_value=(*rgb,1.)
        if gain==1.:
            continue
        if not power.is_linked and not m.node_tree.animation_data:
            power.default_value*=gain
        elif power.is_linked and pkg in ('HATCH','ELM'):
            # shared._hot_core attenuates the opal at the edges.
            ramp=power.links[0].from_node
            if ramp.type=='MAP_RANGE':
                for k in ('To Min','To Max'):
                    if not ramp.inputs[k].is_linked:
                        ramp.inputs[k].default_value*=gain


def _practicals(sc):
    done=set()
    for ob in sc.objects:
        if ob.type!='LIGHT' or '_LAMP_' not in ob.name or ob.data in done:
            continue
        done.add(ob.data)
        pkg,name=ob.name.removeprefix('PROXY_').split('_LAMP_',1)
        lt=ob.data
        rgb,gain=_fixture(pkg,name,lt.color,lt.type)
        lt.color=rgb
        if lt.animation_data:
            lt.exposure+=log2(gain)
        else:
            lt.energy*=gain
        if pkg=='FIRE' or lt.energy<5:
            lt.cycles.max_bounces=2
    for m in bpy.data.materials:
        if m.use_nodes and '_EMIT_' in m.name:
            _cores(m,*m.name.split('_EMIT_',1))


def _finish(sc):
    # Thin blue air across the lane. Keep the working surfaces optically clear.
    nt,out,src = filmlook._tree(sc)
    for vl in sc.view_layers:
        vl.use_pass_mist = True
    mist = sc.world.mist_settings
    mist.start = 2.45
    mist.depth = 24.
    mist.falloff = 'QUADRATIC'
    rl = next(n for n in nt.nodes if n.type=='R_LAYERS')
    air = filmlook._mix(nt,'LOOK_wet air','MIX',src,(.043,.056,.097,1),
                        fac=1.,x=out.location.x,y=-130)
    nt.links.new(rl.outputs['Mist'],air.node.inputs[0])
    out.location.x += 200
    # Scattered practical highlights from damp air, with the red stock
    # halation applied separately. No broad softening of the negative.
    bloom=filmlook._new(nt,'Glare','LOOK_opal',out.location.x,-180)
    bloom.glare_type='BLOOM'
    bloom.quality='HIGH'
    filmlook._set(bloom,1.33,'Threshold')
    filmlook._set(bloom,.45,'Smoothness')
    filmlook._set(bloom,.77,'Size')
    filmlook._set(bloom,.46,'Strength')
    filmlook._set(bloom,(1.,.91,.83,1.),'Tint')
    nt.links.new(air,bloom.inputs[0])
    floor=filmlook._mix(nt,'LOOK_print','ADD',bloom.outputs[0],(.0027,.0032,.0042,1),x=out.location.x+230,y=-170)
    out.location.x+=500
    nt.links.new(floor,out.inputs[0])
    filmlook.grade(sc, saturation=1.03, look='AgX - Medium High Contrast')
    filmlook.lens(sc,grain=.029,grain_size=1.35,chroma=.32,halation=.46,
                  chromatic=.0018,distortion=-.0028,vignette=.23)


def apply():
    sc = bpy.context.scene
    _sky(sc)
    _practicals(sc)
    _rig(sc)
    vs = sc.view_settings
    vs.view_transform = 'AgX'
    vs.look = 'AgX - Medium High Contrast'
    vs.use_white_balance=True
    vs.white_balance_temperature=4880
    vs.white_balance_tint=4.
    vs.exposure = .16
    c = sc.cycles
    samples = c.samples
    c.max_bounces,c.diffuse_bounces,c.glossy_bounces,c.transmission_bounces = 5,2,3,4
    c.transparent_max_bounces = 16
    c.volume_bounces=0
    c.sample_clamp_indirect,c.sample_clamp_direct = 5,35
    # Restore the exact incoming cap after taking only the path,
    # denoiser and adaptive settings from the kit.
    filmlook.quality(sc,'wide')
    c.samples = samples
    filmlook.motion_blur(sc)
    # Ease both edges of the 180 degree shutter. Retain the full length
    # of a moving droplet but weight the middle of a moving exposure.
    curve=sc.render.motion_blur_shutter_curve
    curve.initialize()
    pts=curve.curves[0].points
    pts[0].location=(0,.055)
    pts[2].location=(1,.055)
    pts.new(.24,.24)
    pts.new(.76,.24)
    curve.update()
    _finish(sc)
