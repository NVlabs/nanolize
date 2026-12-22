"""On the frame • L2. The eclipse is a backlight. The work heads tell the story.

One rig, in east / north / up, through all three shots. All animation belongs
to the global timeline. The lens meters the visible part of the solar disc.
"""
import math
import random

import bpy
from mathutils import Vector

import base
import filmlook
import shared
import sky

# Family: power trim, nominal kelvin, working lens colour (linear).
# Slightly different lamp ages on a single 4400 K line.
_LAMPS = {
    'roof':   (1.39, 4195, (1., .812, .625)),
    'line':   (1.86, 4640, (1., .817, .738)),
    'track':  (1.18, 4340, (.97, .922, .789)),
    'seat':   (1.44, 4135, (1., .772, .544)),
    'window': (1.08, shared.LAMP_K['window'], (1., .402, .125)),
    'deck':   (.88, shared.LAMP_K['deck'], (1., .525, .23)),
    'marine': (.94, shared.LAMP_K['navigation'], (.94, .96, 1.)),
    'work':   (1., shared.LAMP_K['inspection'], (1., .828, .693)),
    'filter': (1., shared.LAMP_K['filtered'], None),
}
_DEFAULT = {'OPTICS':'work', 'WATCH':'window', 'HAB':'deck', 'LIFE':'deck',
            'SPINE':'marine', 'FRAME':'work', 'CAR':'marine', 'SIDING':'marine',
            'HOOK':'filter', 'GUIDE':'work', 'EARTH':'filter', 'SOLAR':'filter'}
# Cone and feather of the dock lamps. Don't change lamp locations or tracking.
_FIELDS = {'roof':(67,.73), 'line':(62,.79), 'track':(49,.93), 'seat':(27,.96)}


def _kind(package, name):
    n = name.lower()
    if package in ('EARTH','SOLAR') or any(k in n for k in (
            'red','mint','proof','proved','indicator','filter','signal','green','prism','warning')):
        return 'filter'
    for kind, words in (
        ('seat', ('pin','task','rake','seat','latch')),
        ('line', ('graze','alignment','align','ribbon','line','tape')),
        ('track', ('inspect','track','yoke','door','gimbal')),
        ('roof', ('roof','cap','flood','mast')),
        ('marine', ('nav','marine','white')),
        ('window', ('watch','window','cabin')),
        ('deck', ('deck','old'))):
        if any(w in n for w in words):
            return kind
    return _DEFAULT.get(package,'work')


def _lamps(s):
    # Seed by full name. Adding another lamp should never relight the rest.
    sources=set()
    for ob in s.objects:
        if ob.type!='LIGHT' or ob.data in sources:
            continue
        pkg, sep, desc=ob.name.partition('_LAMP_')
        if not sep:
            if not ob.name.startswith('BLOCK_'):
                continue
            pkg,desc='OPTICS', ob.name[6:]
        d=ob.data
        sources.add(d)
        kind=_kind(pkg,desc)
        gain,kelvin,tint=_LAMPS[kind]
        rng=random.Random('GEO_2042_' + ob.name)
        master = pkg=='OPTICS' and desc in ('Flood','Graze','Inspect','Task')
        if master:
            # Our four metered heads already have individual offsets.
            drift,output=rng.uniform(-60,60),rng.uniform(.96,1.04)
            if d.type=='SPOT':
                angle,d.spot_blend=_FIELDS[kind]
                d.spot_size=math.radians(angle)
                if kind=='track':
                    d.shadow_soft_size=.25
                elif kind=='seat':
                    d.shadow_soft_size=.073
        else:
            # Future heads, including variants of the four above, get the
            # full lamp-to-lamp variation around the type's rated white.
            if kind in _FIELDS:
                kelvin=_LAMPS['work'][1]
            drift,output=rng.uniform(-290,290),rng.uniform(.70,1.28)
        if tint:
            d.use_temperature=True
            d.temperature=kelvin+drift
            rgb=tuple(d.temperature_color)
            # Filters relative to a cool white work light balance. Keep the
            # slight green cast on the tracking head and magenta on the grazer.
            white=(.85,1.03,1.26)
            gel={'track':(.96,1.,1.), 'line':(1.,.963,1.),
                 'window':(1.,.86,.81),'marine':(.89,.96,1.)}.get(kind,(1.,1.,1.))
            d.color=tuple(a*b/1.26 for a,b in zip(white,gel))
            output*=1.26/max(a*b*c for a,b,c in zip(white,gel,rgb))
        elif pkg not in ('EARTH','SOLAR'):
            # Coloured signals retain their builder's filter. For a new
            # white source behind a labelled lens, use the common glass.
            d.use_temperature=True
            d.temperature=kelvin+drift
            if min(d.color)>.95*max(d.color):
                if any(k in desc.lower() for k in ('mint','proof','proved')):
                    d.color=shared.linear(shared.SEA_MINT)[:3]
                elif 'red' in desc.lower():
                    d.color=shared.linear(shared.SIGNAL_VERMILION)[:3]
        if d.energy>0:
            d.energy*=gain*output
        d.cycles.max_bounces=3 if d.energy>60 else 1


def _glass():
    for m in bpy.data.materials:
        pkg,sep,desc=m.name.partition('_EMIT_')
        if not sep or not m.use_nodes or not m.users:
            continue
        kind=_kind(pkg,desc)
        # The coast, air and backlit cell gaps have their own exposure curves.
        # Preserve coloured filters. Reduce the peak on the safety glass via
        # its colour, so the switch timing on the strength socket is untouched.
        signal=pkg=='HOOK' and kind=='filter'
        if kind=='filter' and not signal:
            continue
        rng=random.Random('GEO_glass_' + m.name)
        factor=rng.uniform(.86,1.14)*(1.52 if kind=='window' else 1.)
        tint=_LAMPS[kind][2]
        for n in m.node_tree.nodes:
            if n.type=='BSDF_PRINCIPLED':
                color,power=n.inputs['Emission Color'],n.inputs['Emission Strength']
            elif n.type=='EMISSION':
                color,power=n.inputs['Color'],n.inputs['Strength']
            else:
                continue
            if signal and color.is_linked and 'proof' in desc.lower():
                nt=m.node_tree
                attenuate=nt.nodes.new('ShaderNodeVectorMath')
                attenuate.operation='SCALE'
                attenuate.name=attenuate.label='LOOK_Proof density'
                attenuate.inputs['Scale'].default_value=.555
                attenuate.location=(n.location.x-180,n.location.y-700)
                nt.links.new(color.links[0].from_socket,attenuate.inputs[0])
                nt.links.new(attenuate.outputs[0],color)
            elif not color.is_linked and max(color.default_value[:3])>.01:
                old=color.default_value[:3]
                if signal:
                    if old[1]>old[0]*1.8:
                        color.default_value=(*[v*.405 for v in old],1.)
                elif min(old)>.57*max(old) or kind=='window' and old[0]>=max(old):
                    ratio=rng.uniform(.90,1.09)
                    color.default_value=(*[max(old)*tint[i]*ratio**(i/2) for i in range(3)],1.)
            if not signal and not power.is_linked and not m.node_tree.animation_data:
                power.default_value*=factor
        if pkg=='OPTICS':
            m.cycles.emission_sampling='NONE'


def _space(s):
    # Fresh world so the proxy animation never shares an action with our sky.
    s.world=bpy.data.worlds.new('LOOK_Orbital night')
    sun=base.space_key(s,1.10)
    sun.name=sun.data.name='LOOK_SUN'
    sun.data.color=(1.,.89,.758)
    # Geometric area above a locally straight horizon. The visible world
    # disc is independently cut off by the real Earth and the moving car.
    flux=sun.data.energy
    with base.timeline():
        # Blender may otherwise place light data and object motion in
        # different slots of one action. setup_shot offsets one slot per
        # action, so give irradiance its own single-owner clip.
        sun.data.animation_data_create().action=bpy.data.actions.new('LOOK_Eclipse')
        for g in (1,85,169,253,337):
            h=math.degrees(math.acos(-base.sun_dir(g).z))-base.RIM_DEG
            x=min(1.,max(-1.,h/(.5*base.SUN_DIAM)))
            segment=(math.acos(-x)+x*math.sqrt(1.-x*x))/math.pi
            sun.data.energy=flux*segment
            sun.data.keyframe_insert('energy',frame=g)
    for fc in sun.data.animation_data.action.fcurves:
        for pt in fc.keyframe_points:
            pt.interpolation='LINEAR'
    nt=s.world.node_tree
    bg=nt.nodes['SKY_bg_sky']
    bg.inputs['Color'].default_value=(1.,.888,.745,1.)
    bg.inputs['Strength'].links[0].from_node.inputs[1].default_value=308.
    # Dim broad return from the west service side, invisible on primary rays.
    # There is no air or star field between the lens and the machine.
    t=sky._T(nt,'LOOK_Return_')
    ray=t.new('ShaderNodeTexCoord').outputs['Generated']
    dot=t.vmath('DOT_PRODUCT',ray,t.vec(Vector((-.84,.37,.51)).normalized()))
    level=t.ramp(dot,-.06,1.,.024,.295)
    strength=t.math('MULTIPLY',level,t.math('SUBTRACT',1.,sky._view_only(t,False)))
    sky._background(t,'return',(.422,.652,1.),strength)
    sky._chain(s)
    s.world.cycles.sampling_method='NONE'


def _area(s,name,pos,aim,watts,size,color,spread,roll):
    d=bpy.data.lights.new('LOOK_'+name,'AREA')
    d.shape='RECTANGLE'
    d.size,d.size_y=size
    d.energy=watts
    d.color=color
    d.spread=math.radians(spread)
    d.cycles.max_bounces=1
    ob=bpy.data.objects.new(d.name,d)
    s.collection.objects.link(ob)
    ob.location=pos
    ob.rotation_euler=(Vector(aim)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    ob.rotation_euler.rotate_axis('Z',math.radians(roll))
    return ob


def _returns(s):
    # Rectangles stand in for the strongest reflections. The cool stripe
    # of the west camera boom crosses the folded receiver as it rises.
    _area(s,'West boom',(-18,-4.3,1.42),(-3,.1,-5.1),289,(10.3,.72),
          (.54,.725,1.),134,36)
    _area(s,'Gantry',(-7.1,6.4,9.6),(-2,14,3),219,(3.2,1.12),(.65,.745,1.),136,14)
    # Spill off the underside of the mast baffle. Keep it on the guide
    # faces to separate the near cross truss from the dark blanket behind.
    _area(s,'Flood skirt',(-5.58,4.127,10.59),(1.2,4.48,4.5),109,(1.49,.46),
          (1.,.752,.549),81,13)
    _area(s,'South rail',(-6.35,-8.98,5.6),(-2.65,-12.,4.6),82,(2.18,.52),
          (.675,.871,1.),136,21)
    _area(s,'Along rail',(-6.1,-5.1,6.9),(-6.54,1.92,5.28),69,(1.85,.48),
          (.705,.846,1.),88,42)
    # Cross-light in the shoe. A strip of cool metal in the fast moving
    # bevel and warmer scatter off the inside of the task lamp's louvre.
    _area(s,'Guide lip',(-1.53,-4.61,5.675),(-2.32,-3.82,4.39),25,(1.78,.08),
          (.462,.729,1.),113,-12)
    _area(s,'Sill',(-4.4,-3.3,4.105),(-2.4,-4.6,4.63),1.43,(.8,.105),
          (.712,.849,1.),78,-41)
    _area(s,'Louvre',(-4.68,-5.56,5.13),(-2.31,-4.904,4.59),9.9,(1.3,.09),
          (1.,.575,.382),88,99)
    # A narrow band in the pin. The entering jaw cuts off the upper image
    # of the rail, leaving its sunward edge in the last part of the cylinder.
    _area(s,'Cross rail',(-.18,-5.12,3.2),(-2.1,-3.85,4.25),5.4,(.78,.128),
          (.598,.798,1.),100,-18)
    # The sunlit underside returns a little light to the witness line just
    # below the machine. Follow the moving plate, including the 4 cm cushion.
    with base.timeline():
        belly=_area(s,'Lower plate',(-2.4,1.91,-6.05),(0,.64,-12.6),45,(2.11,.35),
                    (1.,.891,.715),63,-14)
        for g in (*range(1,265,4),265):
            belly.location.z=base.car_z(g)-6.05
            belly.keyframe_insert('location',index=2,frame=g)


def _process(s):
    s.render.compositor_device='CPU'
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=.28
    filmlook.motion_blur(s,.5)
    # Use filmlook's adaptive sampling, paths and denoiser. Retain the cap
    # selected by the caller and leave the farm's time budget untouched.
    c=s.cycles
    count=c.samples
    filmlook.quality(s,'medium',threshold=.035)
    c.samples=count
    c.max_bounces=6
    c.diffuse_bounces=2
    c.glossy_bounces=3
    c.transmission_bounces=5
    c.volume_bounces=0
    c.sample_clamp_direct=108.
    c.sample_clamp_indirect=4.5
    c.blur_glossy=.52


def _stock(s):
    filmlook.grade(s,look='AgX - Medium High Contrast',saturation=1.004)
    nt,out,src=filmlook._tree(s)
    # At extreme brightness only, a trace of diffraction and broader veiling
    # glare. Neither the bead nor its shape or movement is painted on screen.
    x=out.location.x
    rays=filmlook._new(nt,'Glare','LOOK_Iris',x,-140)
    rays.glare_type='STREAKS'
    rays.quality='MEDIUM'
    for key,val in [('Strength',.014),('Threshold',34.),('Smoothness',.28),('Streaks',6),
                    ('Color Modulation',.048),('Streaks Angle',math.radians(17.8)),
                    ('Fade',.925),('Iterations',4),('Tint',(1.,.921,.753,1.))]:
        rays.inputs[key].default_value=val
    nt.links.new(src,rays.inputs[0])
    scatter=filmlook._new(nt,'Glare','LOOK_Bead',x+200,-140)
    scatter.glare_type='BLOOM'
    scatter.quality='MEDIUM'
    for key,val in [('Strength',.93),('Threshold',24.),('Smoothness',.4),('Size',.858),
                    ('Saturation',.88),('Tint',(1.,.897,.779,1.))]:
        scatter.inputs[key].default_value=val
    nt.links.new(rays.outputs[0],scatter.inputs[0])
    # Measure only the exposed high-radiance core. At most a third of a
    # stop down. This follows parallax through changes of framing or timing.
    meter=filmlook._new(nt,'Levels','LOOK_Core',x+410,-560)
    nt.links.new(scatter.outputs['Highlights'],meter.inputs[0])
    delta=filmlook._math(nt,'LOOK_Attenuation','MULTIPLY',meter.outputs['Mean'],-9.,x=x+590,y=-570)
    ride=filmlook._math(nt,'LOOK_Limit','MAXIMUM',delta,-.33,x=x+770,y=-570)
    aperture=filmlook._new(nt,'Exposure','LOOK_Aperture',x+975,-140)
    nt.links.new(ride,aperture.inputs['Exposure'])
    nt.links.new(scatter.outputs[0],aperture.inputs[0])
    nt.links.new(aperture.outputs[0],out.inputs[0])
    out.location.x+=1180
    filmlook.lens(s,grain=.028,grain_size=1.36,chroma=.235,chromatic=.0021,
                  distortion=-.0035,vignette=.249,halation=.128)
    bloom=nt.nodes['FILM_lens_halation']
    bloom.inputs['Tint'].default_value=(1.,.66,.52,1.)
    bloom.inputs['Threshold'].default_value=.73
    bloom.inputs['Size'].default_value=.675


def apply():
    s=bpy.context.scene
    _space(s)
    _lamps(s)
    _glass()
    _returns(s)
    _process(s)
    _stock(s)
