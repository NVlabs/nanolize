"""Still open / The last bowl. One wet-evening negative for all three lenses."""
import math
import random
import sys
import bpy
from mathutils import Vector
import filmlook
import shared

EXPOSURE = .39
WEST = (1., .389, .105)
EAST = (1., .447, .169)
TUBE = (.743, 1., .686)
MERCURY = (.608, 1., .911)
TV = (.49, .632, 1.)

def _sky(sc):
    # The slit below the storm bank runs along the road behind the camera's left.
    w = sc.world = bpy.data.worlds.new("LOOK_Rain clearing to west")
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes.get('Background')
    bg.inputs['Strength'].default_value = .42
    co = nt.nodes.new('ShaderNodeTexCoord')
    co.location = (-980, 80)
    axis = nt.nodes.new('ShaderNodeVectorMath')
    axis.operation = 'DOT_PRODUCT'
    axis.location = (-755,80)
    nt.links.new(co.outputs['Normal'], axis.inputs[0])
    axis.inputs[1].default_value = Vector((1,.2,-.26)).normalized()
    cut = nt.nodes.new('ShaderNodeMath')
    cut.location = (-550,80)
    cut.operation = 'MAXIMUM'
    cut.inputs[1].default_value = 0.
    nt.links.new(axis.outputs['Value'], cut.inputs[0])
    slit = nt.nodes.new('ShaderNodeMath')
    slit.location = (-365,80)
    slit.operation = 'POWER'
    slit.inputs[1].default_value = 13.
    nt.links.new(cut.outputs[0], slit.inputs[0])
    mix = nt.nodes.new('ShaderNodeMixRGB')
    mix.location = (-175,80)
    nt.links.new(slit.outputs[0], mix.inputs[0])
    mix.inputs[1].default_value = (.23,.364,.753,1.)
    mix.inputs[2].default_value = (1.68,2.05,2.53,1.)
    nt.links.new(mix.outputs[0], bg.inputs['Color'])

def _source(name, p, aim, rgb, power, width, height=None, angle=180, bounces=2, spot=False):
    ld = bpy.data.lights.new("LOOK_"+name, 'SPOT' if spot else 'AREA')
    ld.energy, ld.color = power, rgb
    if spot:
        ld.spot_size = math.radians(angle)
        ld.spot_blend = .88
        ld.shadow_soft_size = width * .5
    else:
        ld.shape = 'RECTANGLE' if height else 'DISK'
        ld.size = width
        if height:
            ld.size_y = height
        ld.spread = math.radians(angle)
    ld.cycles.max_bounces = bounces
    ob = bpy.data.objects.new(ld.name,ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = p
    ob.rotation_euler = (Vector(aim)-Vector(p)).to_track_quat('-Z','Y').to_euler()
    return ob

def _flag(ob, *packages):
    # The narrow cards stop at the pot rims and crockery. No second reflection
    # of the cards on a wet flagstone or on the wet wood seen behind the steam.
    mask = bpy.data.collections.new(ob.name+' flags')
    for pkg in packages:
        rec = bpy.data.collections.get(pkg) or bpy.data.collections.get('PROXY_'+pkg)
        if rec:
            mask.children.link(rec)
    if len(mask.children):
        ob.light_linking.receiver_collection = mask
    else:
        ob.hide_render=True
    return ob

def _return(ob):
    # Taper both axes so the breaking surface catches slivers of light.
    ld = ob.data
    ld.shape='ELLIPSE'
    ld.use_nodes = True
    nt = ld.node_tree
    emit = next(n for n in nt.nodes if n.type=='EMISSION')
    coord = nt.nodes.new('ShaderNodeNewGeometry')
    coord.location=(-1060,260)
    dist = nt.nodes.new('ShaderNodeVectorMath')
    dist.location=(-850,260)
    dist.operation='DISTANCE'
    nt.links.new(coord.outputs['Parametric'],dist.inputs[0])
    dist.inputs[1].default_value=(.5,.5,0.)
    fall = nt.nodes.new('ShaderNodeMapRange')
    fall.location=(-590,260)
    fall.inputs['From Min'].default_value=0.
    fall.inputs['From Max'].default_value=.5
    fall.inputs['To Min'].default_value=1.4
    fall.inputs['To Max'].default_value=.01
    nt.links.new(dist.outputs['Value'],fall.inputs[0])
    nt.links.new(fall.outputs[0],emit.inputs['Strength'])

def _rig():
    # Cloud slit, light through the alley and reflection from shuttered shops opposite.
    _source('West silver',(-6.5,-2.64,4.4),(-.8,-.5,2),(.53,.708,1),86,4.8,1.6)
    _source('Lane sky',(3.4,4.32,4.8),(3.26,.66,.52),(.265,.584,1),43,1.84,3.2,99)
    _source('Blue shop',(3.9,-5.7,2.8),(1,-.72,1.8),(.427,.591,1.),55,1.8,3.4,97)
    _source('Opposite transom',(-3.26,-3.5,2.3),shared.SIGN_POS,(1,.635,.423),126,.39,angle=30,spot=True)
    _source('Bounce off flags',(-.4,-2.9,.26),(0,-.15,.83),(1,.589,.341),3.85,2.6,.68,110,1)
    _flag(_source('Reflected pendant',(-.33,-.73,1.82),(-.97,-1.86,.6),(1,.544,.211),4.1,.42,.29,70,1),'SEATS')
    _flag(_source('Nickel line',(-2.92,-3.88,1.53),(-1.53,-5.32,.62),
                  (.584,.846,1.),8.1,.38,1.42,92,1),'BIKE')
    # The last of the sky grazes metal and the sagging wet cotton.
    _flag(_source('Verandah light',(1.96,-2.23,5.35),(-1.21,-.77,3.39),(.517,.732,1),15,1.8,.65,103,1),'UPPER','WEST')
    _source('Tin bounce',(-1.52,-1.96,1.83),(-.43,-.96,2.57),(1.,.524,.207),2.23,.73,.26,95,1)
    # Vertical returns from the two lamps, flagged down to the road. Their
    # centres are off the bottom of frame at basket height, only the long tails read.
    for x, y, z, rgb, watts in ((-.86,-.94,1.31,(1.,.304,.054),5.65),
                               (.82,-.9,1.18,(1.,.392,.103),4.50)):
        trail = _source('West return' if x < 0 else 'East return',(x,y,z),
                        (x,-4.,0.),rgb,watts,.241 if x < 0 else .265,1.94,105,1)
        _return(trail)
        _flag(trail,'ROAD','LIFE')

    edge = _source('Enamel sky',(-.46,-2.25,2.75),(.03,-.68,2.17),
                   (.27,.87,.84),19,2.95,.32,90,1)
    rec = bpy.data.collections.new('LOOK_Under tin')
    for ob in bpy.context.scene.objects:
        if ob.name.startswith(('STALL_', 'PROXY_STALL_')) and ob.type=='MESH' and 'shade' in ob.name:
            rec.objects.link(ob)
    if len(rec.objects):
        edge.light_linking.receiver_collection = rec
    else:
        edge.hide_render = True

    # Rose from a lamp behind an old blind, cold spill behind the other jamb.
    _flag(_source('West window',(-4.9,-1.04,2.7),(-3.13,-.26,1.2),(1.,.41,.235),11,.57,1.02,95,1),'WEST','ROAD')
    # A little of the TV comes back off the wet balcony onto the far shutters.
    tv = next((o.data for o in bpy.context.scene.objects
               if o.type=='LIGHT' and o.name.upper().startswith('UPPER_LAMP_') and 'TV' in o.name.upper()),None)
    if tv:
        spill = _flag(_source('TV across lane',(2.15,-1.65,3.74),(5.31,-.23,1.22),
                             (.51,.634,1.),15.,1.34,.85,82,1),'EAST','LANE','ROAD')
        action = tv.animation_data and tv.animation_data.action
        if action:
            curve = next((f for f in action.fcurves if f.data_path=='energy'),None)
            if curve:
                for key in curve.keyframe_points:
                    frame, power = key.co
                    spill.data.energy = 8.+1.84*max(0.,min(power,10.))
                    spill.data.keyframe_insert('energy',frame=frame)
    # Narrow raking light through the wire and steam, sour green spill in the back.
    _flag(_source('Steam edge',(.34,1.53,2.21),(-.72,.12,1.45),(.735,1,.842),14,.156,1.13,69),'FIRE','PASS','LIFE')
    _source('High vent',(-1.11,3.33,2.69),(.34,5.2,1.94),(.439,.718,1),6.2,.93,.56,98)
    _source('Blue tiles',(.78,2.73,1.25),(-.12,3.47,.143),(.21,.46,1.),13,1.27,.57,123,1)
    _flag(_source('Dusk on china',(1.14,-.83,1.21),(.19,-.31,.935),(.283,.552,1.),1.09,.21,.52,74,1),'BOWL','PASS')
    _flag(_source('Skimmer',(-1.20,-.44,1.70),(-.58,.00,1.62),
                  (1.,.723,.409),1.29,.12,.55,65,1),'PASS')
    # Just a strip of street reflected on the curved drops below the rim.
    rain = _flag(_source('Rain line',(.519,-.804,1.122),(.23,-.35,.952),
                         (.896,.942,1.),.58,.04,.27,94,1),'BOWL')
    rain.visible_diffuse = False
    # Soft gold from the reflected shade and the thin line of the tube seen in soup.
    _flag(_source('Shaded gold',(-.41,.423,1.34),(.18,-.29,.958),(1.,.851,.533),6.4,.187,.112,57),'BOWL','LIFE')
    _flag(_source('Broth silk',(.177,.68,1.39),(.18,-.29,.957),(.644,.88,1.),.15,.437,.033,57,1),'BOWL')

# White-point anchors in scene linear, as in the shared opals. The change across
# each 600 K band tints the existing glass, including the colour of old curtains.
_WHITE = ((2200,1,.29,.035),(2700,*WEST),(2950,*EAST),(3200,1,.494,.21),
          (4000,1,.62,.38),(5000,1,.78,.62),(5500,1,.858,.765),
          (6500,1,1,1),(9000,.661,.75,1.))

def _white(k):
    for (a,*low),(b,*high) in zip(_WHITE,_WHITE[1:]):
        if k <= b:
            u = max(0.,(k-a)/(b-a))
            return tuple(x+(y-x)*u for x,y in zip(low,high))
    return _WHITE[-1][1:]

def _variation(name, rgb, kelvin):
    rng = random.Random('Guangdong_19860918_'+name)
    base, aged = _white(kelvin), _white(kelvin + rng.uniform(-300,300))
    out = tuple(c*b/a for c,a,b in zip(rgb,base,aged))
    scale = max(1.,max(out)/max(1.,max(rgb)))
    return tuple(x/scale for x in out), rng.uniform(2/3,4/3)

def _practical(pkg, tag, rgb):
    # Fixed hero fixtures. Keep their stock temperatures across the cut.
    if pkg=='STALL' and any(word in tag for word in ('filament','opal','reflector')):
        east = 'east' in tag or ('west' not in tag and rgb[1]>.42)
        return (EAST if east else WEST), 1.
    if pkg=='KITCHEN' and ('task' in tag or 'tube' in tag):
        return TUBE, 1.
    if any(word in tag for word in ('grate','coal','ember','dial')):
        # Leave the keyed blackbody and station gauge alone.
        if max(rgb)-min(rgb)<.05 and 'dial' not in tag:
            rgb = tuple(t*max(rgb) for t in (1.,.148,.003))
        return rgb, 1.
    # New and peripheral fixtures. Respect authored colours on unknown glass.
    key = pkg+'_'+tag
    temperature = 3200 if rgb[2]<.48*rgb[0] else 5500
    if 'tv' in tag or 'television' in tag or pkg=='UPPER' and ('gauze' in tag or 'screen' in tag):
        key,temperature = pkg+'_TV',5500
        rgb = tuple(t*max(rgb) for t in TV)
    elif pkg=='LANE' and any(word in tag for word in ('alley','service','bulb')):
        rgb,temperature,key = MERCURY,5500,'LANE_service'
    elif pkg=='EAST' and any(s in tag for s in ('3200','opal0','room0','gauze0')):
        rgb,temperature,key = (1.,.484,.244),3200,'EAST_parlour'
    elif pkg=='EAST' and any(s in tag for s in ('5500','opal1','room1','gauze1')):
        rgb,temperature,key = (.831,.807,1.),5500,'EAST_landing'
    elif pkg=='WEST' and 'dust' in tag:
        rgb = (.84,.384,.244)
    elif 'tube' in tag:
        rgb,temperature = TUBE,4300
    elif 'bulb' in tag or 'opal' in tag:
        rgb,temperature = EAST,2950
    elif max(rgb)-min(rgb) < .05:
        # The default Blender light is white. Use the district's stock for
        # an unpainted fixture, preserving the peak value of the glass.
        if any(s in tag for s in ('amber','tungsten','lantern','warm')):
            tint,temperature = WEST,2700
        elif 'cool' in tag or '5500' in tag:
            tint,temperature = (.82,.89,1.),5500
        elif pkg in {'STALL','PASS','SEATS','FIRE','WEST'}:
            tint,temperature = (1.,.494,.21),3200
        elif pkg=='LANE':
            tint,temperature = MERCURY,5500
        elif pkg=='KITCHEN':
            tint,temperature = TUBE,4300
        else:
            tint,temperature = (.87,.914,1.),5500
        rgb = tuple(t*max(rgb) for t in tint)
    return _variation(key,rgb,temperature)

def _reflector(mat, glow, watts):
    nt = mat.node_tree
    n = nt.nodes.new
    coord = n('ShaderNodeTexCoord')
    coord.location = (-570,-620)
    rad = n('ShaderNodeVectorMath')
    rad.operation = 'LENGTH'
    rad.location = (-355,-620)
    nt.links.new(coord.outputs['Object'],rad.inputs[0])
    fall = n('ShaderNodeMapRange')
    fall.location = (-140,-620)
    fall.inputs['From Min'].default_value = .105
    fall.inputs['From Max'].default_value = .162
    fall.inputs['To Min'].default_value = watts*1.32
    fall.inputs['To Max'].default_value = watts*.083
    nt.links.new(rad.outputs['Value'],fall.inputs[0])
    nt.links.new(fall.outputs[0],glow.inputs['Strength'])

def _balance():
    seen=set()
    for ob in bpy.context.scene.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name or ob.data in seen:
            continue
        ld = ob.data
        seen.add(ld)
        pkg, _, label = ob.name.removeprefix('PROXY_').partition('_')
        tag = label.lower()
        rgb, factor = _practical(pkg,tag,tuple(ld.color))
        ld.color = rgb
        if pkg=='STALL' and 'filament' in tag:
            ld.energy = 35 if rgb==EAST else 47
        elif pkg=='KITCHEN' and 'task' in tag:
            ld.energy = 21
            # The opal cylinder itself should appear in wet highlights once.
            ob.visible_glossy = False
        elif ld.animation_data:
            # Apply the trim after the builder's energy animation.
            ld.exposure += math.log2(factor)
        else:
            ld.energy *= factor
        if ld.energy < 5:
            ld.cycles.max_bounces = 1

    for m in bpy.data.materials:
        if not (m.users and '_EMIT_' in m.name and m.use_nodes):
            continue
        pkg, _, label = m.name.removeprefix('PROXY_').partition('_')
        tag = label.lower()
        for node in list(m.node_tree.nodes):
            if node.type=='EMISSION':
                color, strength = node.inputs['Color'], node.inputs['Strength']
            elif node.type=='BSDF_PRINCIPLED':
                color, strength = node.inputs['Emission Color'],node.inputs['Emission Strength']
                if not strength.is_linked and not strength.default_value:
                    continue
            else:
                continue
            if pkg=='LIFE':
                # Thin transparent scattering layers. Only the rain catches the slit.
                if 'drizzle' in tag and not color.is_linked:
                    color.default_value = (.894,1.153,1.50,1.)
                continue
            rgb, factor = _practical(pkg,tag,tuple(color.default_value[:3]))
            if pkg=='STALL' and 'opal' in tag: factor = .69
            elif pkg=='KITCHEN' and 'tube' in tag: factor = .63
            elif pkg=='WEST': factor *= .78
            elif pkg=='EAST': factor *= .75
            if not color.is_linked:
                color.default_value = (*rgb,1)
            if 'reflector' in tag and pkg=='STALL' and node.type=='EMISSION' and not strength.is_linked:
                _reflector(m,node,strength.default_value)
            elif not strength.is_linked:
                strength.default_value *= factor
            elif pkg in {'KITCHEN','STALL'}:
                ramp=strength.links[0].from_node
                if ramp.type=='MAP_RANGE':
                    for key in ('To Min','To Max'):
                        ramp.inputs[key].default_value *= factor

def _paths(sc):
    c = sc.cycles
    keep = c.samples
    filmlook.quality(sc,'medium')
    c.samples = keep
    c.max_bounces,c.diffuse_bounces,c.glossy_bounces = 9,2,4
    c.transmission_bounces,c.transparent_max_bounces = 8,16
    c.sample_clamp_direct,c.sample_clamp_indirect = 35,5
    c.blur_glossy = .7
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = EXPOSURE
    sc.render.compositor_device = 'CPU'

def _finish(sc):
    # Depth from rain confined to the far part of the street. Keep the close air clear.
    sc.view_layers[0].use_pass_mist = True
    mist = sc.world.mist_settings
    mist.start, mist.depth, mist.falloff = 4.64,26.,'QUADRATIC'
    sc.use_nodes = True
    nt = sc.node_tree
    rl = next(n for n in nt.nodes if n.type=='R_LAYERS')
    out = next(n for n in nt.nodes if n.type=='COMPOSITE')
    mix = nt.nodes.new('CompositorNodeMixRGB')
    mix.name = 'LOOK_Distant rain'
    mix.inputs[2].default_value = (.092,.151,.278,1.)
    mix.location = (40,260)
    nt.links.new(rl.outputs['Mist'],mix.inputs[0])
    nt.links.new(rl.outputs['Image'],mix.inputs[1])
    nt.links.new(mix.outputs[0],out.inputs[0])
    bloom = nt.nodes.new('CompositorNodeGlare')
    bloom.name = 'LOOK_Humid glass'
    bloom.glare_type = 'BLOOM'
    bloom.quality = 'MEDIUM'
    bloom.inputs['Threshold'].default_value = 1.44
    bloom.inputs['Smoothness'].default_value = .42
    bloom.inputs['Size'].default_value = .88
    bloom.inputs['Strength'].default_value = .335
    bloom.location = (270,260)
    nt.links.new(mix.outputs[0],bloom.inputs[0])
    toe = nt.nodes.new('CompositorNodeMixRGB')
    toe.name = 'LOOK_Print blacks'
    toe.blend_type = 'ADD'
    toe.inputs[0].default_value = 1.
    toe.inputs[2].default_value = (.0022,.00235,.00285,1.)
    toe.location = (525,260)
    nt.links.new(bloom.outputs[0],toe.inputs[1])
    nt.links.new(toe.outputs[0],out.inputs[0])
    out.location = (780,260)
    filmlook.grade(sc, saturation=1.015, look='AgX - Medium High Contrast')
    filmlook.motion_blur(sc,.5)
    filmlook.lens(sc, grain=.027, grain_size=1.28, chroma=.32, halation=.29,
                  chromatic=.0017,distortion=-.003,vignette=.267)
    nt.nodes['FILM_lens_halation'].inputs['Threshold'].default_value = 1.16

def apply():
    sc = bpy.context.scene
    _sky(sc)
    _paths(sc)
    _balance()
    _rig()
    _finish(sc)
