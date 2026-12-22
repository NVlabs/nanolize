"""The Last Reel. L1: practical lighting and a common negative for all six cuts.
All light colours here are linear in a booth adapted to mixed tungsten light.
"""
import math
import random
import bpy
from mathutils import Vector
import base as b
import filmlook

EV = .48
# colour at the lens, nominal CCT, power trim (on top of any animation)
STOCK = {
    'landing': ((.64, 1., .653), 4700, 1.1),
    'ceiling': ((1., .667, .676), 3450, 1.13),
    'work':    ((1., .475, .178), 2750, .056),
    'witness': ((1., .426, .116), 2490, .52),
    'arc':     ((.69, .81, 1.), 6400, .335),
    'gate':    ((1., .506, .204), 2840, .323),
    'upper':   ((1., .503, .17), 2740, .88),
    'lower':   ((1., .737, .517), 3290, 1.1),
    'head':    ((.74, .82, 1.), 5400, 1.01),
    'picture': ((.775, .89, 1.), 5400, 1.00),
    'return':  ((.74, .822, 1.), 5400, 1.88),
    'house':   ((.69, .78, 1.), 5400, 1.01),
    'dial':    ((1., .385, .105), 2430, .65),
    'other':   ((1., .745, .525), 3250, .8),
}
DEFAULT = dict(BENCH='work', BREAK='work', ARC='arc', GATE='gate', REELS='upper',
               HALL='house', HEAD='head', PRINT='picture', PORT='picture',
               LIFE='picture', ROOM='ceiling', POWER='dial', STAND='other')

def _classify(pkg, tag, ob=None):
    # Open-ended cue list. Geometric fallback for lamps with generic names.
    def anyof(*words):
        return any(w in tag for w in words)
    if pkg=='PRINT' and ob: return 'return'
    if pkg=='ROOM' and (anyof('stair','door','land','hall','tube','flight')
                        or (ob and ob.matrix_world.translation.x < b.LEFT)):
        return 'landing'
    if pkg=='REELS' and (anyof('low','take','throat','bottom','slap','service')
                         or (ob and ob.matrix_world.translation.z < 1.0)):
        return 'lower'
    if pkg=='ARC' and anyof('witness','meter','amber','orange','rear','back','peep','indicat','gold'):
        return 'witness'
    if pkg=='HEAD' and anyof('amber','pilot','thread','work','excit'):
        return 'gate'
    return DEFAULT.get(pkg,'other')

def _aged(key,kind):
    # Separate, repeatable seed per fixture so additions never change old lamps.
    rgb,temp,power = STOCK[kind]
    gen = random.Random("Dyers 1978/"+key)
    t = gen.uniform(-300,300)
    scale = gen.uniform(.67,1.33)
    # A projected image, its return and lens spill come from the same arc.
    if kind in {'head','picture','house','arc','return'}:
        t*=.2
        scale = 1.0
    x = (1/temp - 1/(temp+t)) * 10000
    col = (rgb[0], rgb[1]*math.exp(.42*x), rgb[2]*math.exp(.91*x))
    return tuple(v/max(col) for v in col), power*scale

def trim(ob, stops):
    """Stack a trim in stops without breaking an animated energy curve."""
    ob.data.exposure += stops

def _practicals(scene):
    done=set()
    for ob in scene.objects:
        if ob.type!='LIGHT' or ob.data in done:
            continue
        name=ob.name.removeprefix('PROXY_')
        pkg, found, tag = name.partition('_LAMP')
        if not found: continue
        ld=ob.data
        kind=_classify(pkg,tag.lower(),ob)
        rgb, mult=_aged(name,kind)
        # The blockout has a much brighter overhead and table bulb.
        if ob.name.startswith('PROXY_'):
            if kind=='ceiling': mult*=.55
            if kind=='work': mult*=.81
            if kind=='arc' and ob.matrix_world.translation.y < -1.6:
                rgb, mult=_aged(name,'witness')
        ld.color=rgb
        trim(ob,math.log2(mult))
        if kind not in {'landing','ceiling','picture','house','return'}:
            ld.cycles.max_bounces=1
        done.add(ld)

def _strength(m, node, gain):
    # Trim the builder's signal without flattening the animation.
    if gain == 1: return
    if node.type=='EMISSION':
        s=node.inputs.get('Strength')
    else:
        s=node.inputs.get('Emission Strength')
    if s is None: return
    nt=m.node_tree
    if s.is_linked:
        src=s.links[0].from_socket
        n=nt.nodes.new("ShaderNodeMath")
        n.name=n.label='LOOK_print density'
        n.location=(node.location.x-165,node.location.y-90)
        n.operation='MULTIPLY'
        n.inputs[1].default_value=gain
        nt.links.new(src,n.inputs[0])
        nt.links.new(n.outputs[0],s)
    else:
        ad=nt.animation_data
        fc=ad.action.fcurves.find(s.path_from_id("default_value")) if ad and ad.action else None
        if fc:
            for k in fc.keyframe_points:
                k.co.y*=gain
                k.handle_left.y*=gain
                k.handle_right.y*=gain
            fc.update()
        s.default_value*=gain

EMIT = dict(work=.66, ceiling=.75, landing=.78, arc=.82, witness=.93,
            head=1., dial=.75, gate=.88, upper=.85, lower=.85, picture=1.,
            house=.75, other=.80)

def _emissions():
    for mat in bpy.data.materials:
        pkg, found, tag=mat.name.partition('_EMIT_')
        if not found or not mat.use_nodes: continue
        kind=_classify(pkg,tag.lower())
        # Preserve custom spectral colours in the glass, print and pilot lights.
        # Small emitters with their own lamps need no separate light-tree entry.
        if pkg not in {'LIFE','PRINT'}: mat.cycles.emission_sampling='NONE'
        gain=EMIT[kind]
        if pkg=='GATE' and 'thread' in tag.lower(): gain=.375
        elif pkg=='ARC' and 'slit' in tag.lower(): gain=1.32
        elif pkg=='PRINT': gain=.412
        elif pkg=='PORT': gain=1.42
        elif pkg=='LIFE':
            # LIFE exposes separate controls for side scatter and forward scatter.
            # Only raise the former and the glints eroded by the denoiser.
            for key,level in (('Booth air gain',3.8), ('Fleck gain',18.0)):
                n=mat.node_tree.nodes.get(key)
                if n and n.type=='VALUE':
                    s=n.outputs[0]
                    s.default_value=max(s.default_value,level)

        for n in list(mat.node_tree.nodes):
            _strength(mat,n,gain)

def _bounce(col,name,loc,aim,wh,color,watts,spread=180,projected=0):
    ld=bpy.data.lights.new("LOOK_"+name,'AREA')
    ld.shape='RECTANGLE'
    ld.size,ld.size_y=wh
    ld.color=color
    ld.energy=watts
    ld.spread=math.radians(spread)
    ld.cycles.max_bounces=1
    ob=bpy.data.objects.new(ld.name,ld)
    col.objects.link(ob)
    ob.location=loc
    ob.rotation_euler=(Vector(aim)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    if projected:
        b.projected_level(ld,'energy',watts,exponent=projected)
    return ob

def _reflections(scene):
    col=bpy.data.collections.new('LOOK_Reflected light')
    scene.collection.children.link(col)
    def area(*args,**kw): return _bounce(col,*args,**kw)
    def m(*v): return b.M(0,*v)
    # The unpainted landing catches the fluorescent tube. Narrow door edge on I.
    area("landing wall",(-2.89,-1.39,1.59),(-.77,-1.06,1.02),
         (.49,1.1),(.63,1.,.726),13.4).visible_glossy=False
    # The benchtop and the wall over the rewinders catch the cue light.
    area("paper return",(-.09,-3.13,1.34),(-.73,-.95,1.17),
         (1.19,.68),(1.,.58,.301),6.6)
    # Broad, low return from the warm grey upper wall on the cold machine.
    area("east plaster",(2.69,-1.95,1.83),(.12,-.81,.98),
         (1.52,1.41),(.779,.842,1.),14.5)
    # A long opal patch bounced down by the limewash above the trough.
    area("opal return",(-.21,-2.31,2.97),(-.68,-.56,1.23),
         (1.31,.52),(1.,.64,.673),18.5)
    # The slots above the carbon door send a little cold light across the aisle.
    area("across the aisle",m(.248,-.718,.169),b.M(1,-.1,-.675,-.11),
         (.287,.011),(.592,.728,1.),2.4,74)
    # Catch the edge of the footplate in the scatter below the vent lip.
    area("vent spill",m(.176,-.737,-.14),m(.24,-.733,-.35),
         (.352,.012),(.824,.896,1.),.124,103)
    # Through the annulus just before the dowser.
    area("collar",m(.081,-.205,.013),m(.107,-.292,-.018),
         (.015,.05),(.644,.77,1.),.124,129)
    # Short unfiltered spill from the arc at the condenser joint.
    area("condenser",m(-.032,-.021,.115),m(.004,0,.099),
         (.020,.007),(.62,.78,1.),.0038,102)
    # Return onto the open works from the enamel lit by the service lamp.
    area("cream enamel",m(.38,-.075,.104),m(.0,.012,-.142),
         (.147,.158),(1.,.735,.501),.53,65)
    # Stray arc light reflected up from the aperture plate into the loop.
    area("aperture return",m(-.003,.021,.049),m(.004,.001,.104),
         (.031,.014),(.785,.914,1.),.017,89)
    # The dirty illuminated glass scatters a portion back into the booth.
    area("dirty port",b.ray(0,.003),m(.03,.018,.007),
         (.118,.081),(.645,.767,1.),6.0,174,.64)
    # Light reflected by the motor shell catches the top of the take-up.
    area("motor return",m(.23,.147,-.562),m(.01,-.038,-.684),
         (.071,.131),(.45,.68,1.),.325,78,.63)
    # Same patch into the outer reveal. Keep the lamp pointed away from screen.
    area("outer lip",b.ray(0,.267),b.ray(0,.07),
         (.135,.094),(.724,.868,1.),3.4,170,.72)

def _negative(scene):
    scene.view_settings.view_transform='AgX'
    scene.view_settings.exposure=EV
    filmlook.grade(scene,saturation=1.039,look='AgX - Medium High Contrast')
    nt=scene.node_tree
    end=next(n for n in nt.nodes if n.type=='COMPOSITE')
    src=end.inputs[0].links[0].from_socket
    # A trace of base fog keeps the deep seats off digital black.
    src=filmlook._mix(nt,'LOOK_toe','ADD',src,(.00385,.00434,.00523,1),
                      x=end.location.x,y=-110)
    end.location.x+=190
    nt.links.new(src,end.inputs[0])
    # A tighter emulsion halo beneath the broad veil in the taking lens.
    glow=nt.nodes.new('CompositorNodeGlare')
    glow.name=glow.label='LOOK_emulsion'
    glow.glare_type='FOG_GLOW'
    glow.quality='MEDIUM'
    glow.location=(end.location.x,-140)
    glow.inputs['Size'].default_value=.375
    glow.inputs['Tint'].default_value=(1.,.418,.147,1.)
    glow.inputs['Threshold'].default_value=.97
    glow.inputs['Smoothness'].default_value=.43
    glow.inputs['Strength'].default_value=.33
    glow.inputs['Clamp'].default_value=True
    glow.inputs['Maximum'].default_value=18
    nt.links.new(src,glow.inputs[0])
    nt.links.new(glow.outputs[0],end.inputs[0])
    end.location.x+=185
    filmlook.lens(scene,grain=.036,grain_size=1.45,chroma=.255,halation=.241,
                  vignette=.32,chromatic=.0032,distortion=-.004)
    halo=nt.nodes['FILM_lens_halation']
    halo.inputs['Tint'].default_value=(1.,.893,.872,1.)
    halo.inputs['Threshold'].default_value=.79
    halo.inputs['Size'].default_value=.71
    halo.inputs['Clamp'].default_value=True
    halo.inputs['Maximum'].default_value=14
    # A continuous shoulder in scene linear. Keep chromaticity while letting
    # arc cores print through white. One gain per pixel, based on luminance.
    src=end.inputs[0].links[0].from_socket
    x=end.location.x
    den=filmlook._math(nt,'LOOK_density','MULTIPLY_ADD',src,.41,1.,x,-420)
    toe=filmlook._math(nt,'LOOK_compress','DIVIDE',1.098,den,x=x+175,y=-420)
    k=filmlook._math(nt,'LOOK_headroom','ADD',toe,.24,x=x+345,y=-420)
    img=filmlook._mix(nt,'LOOK_print','MULTIPLY',src,k,x=x+520,y=-120)
    nt.links.new(img,end.inputs[0])
    end.location.x+=715
    scene.render.compositor_device='CPU'

def apply():
    sc=bpy.context.scene
    sc.world=bpy.data.worlds.new('LOOK_Night')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.21,.265,.39,1)
    bg.inputs[1].default_value=.012
    sc.world.cycles.sampling_method='NONE'
    c=sc.cycles
    cap=c.samples
    try:
        filmlook.quality(sc,'medium',threshold=.038)
    finally:
        c.samples=cap
    c.max_bounces=5
    c.diffuse_bounces=2
    c.glossy_bounces=3
    c.transmission_bounces=4
    c.transparent_max_bounces=16
    c.volume_bounces=0
    c.sample_clamp_direct=48
    c.sample_clamp_indirect=5
    c.blur_glossy=.55
    # Shared short exposure keeps the fast strip legible. Widen per shot.
    filmlook.motion_blur(sc,.023)
    bpy.context.view_layer.update()
    _practicals(sc)
    _emissions()
    _reflections(sc)
    _negative(sc)
