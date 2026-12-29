"""The last white cloud | high sun through ice, Atlantic below.
One lighting plot for all four cameras. In ENU metres at the nose datum.
"""
from math import radians
import random
import bpy
from mathutils import Vector
import base, shared
import sky, filmlook

EXPOSURE = 1.45
SUN_SCALE = .61
ICE_RETURN = 2080.
CROWN = 427000.
LIP = 325000.
ATLANTIC = 30500.
# Luminance trims on *integrated scattering* rather than on the shell alpha.
SCATTER = dict(SEA=.103, DUST=.497, BANK=.361, SHELF=.320, BREAK=.255, LIFE=.622)


def _nodes(t):
    def node(name, kind, x, y, *args, **props):
        n = t.nodes.new('ShaderNode' + kind)
        n.name = n.label = name
        n.location = (x,y)
        for k,v in props.items():
            setattr(n,k,v)
        for i,v in enumerate(args):
            if hasattr(v,'node'):
                t.links.new(v,n.inputs[i])
            elif v is not None:
                n.inputs[i].default_value = v
        return n

    return node


def _colour(lamp,kelvin,tint):
    """Temperature in K with a small optical filter, peak normalised."""
    lamp.use_temperature = True
    lamp.temperature = kelvin
    lamp.color = tint
    lamp.energy /= max(k*v for k,v in zip(lamp.temperature_color,tint))


def _day(sc):
    # Replace the one provisional lamp. No image of the Sun on this reel.
    src = sky.daylight(sc, base.SUN_EL, base.SUN_AZ, altitude_m=base.ALTITUDE,
                       sun_disc=False, sun_scale=SUN_SCALE)['sun']
    src.name = src.data.name = 'LOOK_Partial'
    sun = src.data
    sun.angle = radians(shared.SUN_DEG)
    _colour(sun,5900,(.975,1.,.935))
    sun.specular_factor = .66

    # Tabulate the changing optical path in the last degrees of depression.
    # The low end continues through the geometric horizon to SEA's extinction.
    w = sc.world
    w.name = 'LOOK_Ten kilometres'
    t = w.node_tree
    t.nodes.clear()
    node = _nodes(t)
    ray = node('Bearing','TexCoord',-1340,400).outputs['Generated']
    z = node('Altitude','SeparateXYZ',-1140,620,ray).outputs[2]
    elev = node('Path','MapRange',-920,620,z,-.13,1.,0.,1.).outputs[0]
    r = node('Vapour to zenith','ValToRGB',-680,620,elev)
    pal = [
        (-.13,(.100,.166,.264)), (-.086,(.186,.234,.295)),
        (-.058,(.492,.493,.443)), (-.031,(.284,.531,.594)),
        ( .002,(.073,.261,.457)), (.046,(.013,.071,.199)),
        ( .105,(.008,.026,.102)), (.205,(.014,.036,.115)),
        ( .44,(.011,.038,.115)), (.76,(.009,.026,.088)),
        ( 1.,(.004,.013,.047))]
    ramp = r.color_ramp
    ramp.interpolation = 'B_SPLINE'
    for j,(h,c) in enumerate(pal):
        a = (h+.13)/1.13
        el = ramp.elements[j] if j < 2 else ramp.elements.new(a)
        el.position = a
        el.color = (*c,1)
    col = r.outputs[0]
    dot = node('Sun angle','VectorMath',-1100,150,ray,base.SUN_VECTOR,
               operation='DOT_PRODUCT').outputs[1]
    f = node('Sunward','Math',-910,150,dot,0.,operation='MAXIMUM').outputs[0]
    for i,(p,colour) in enumerate(((3.54,(.215,.189,.167)),(30.,(2.6,2.4,2.2)))):
        factor = node('Forward scatter %d'%i,'Math',-680,180-i*195,f,p,operation='POWER')
        col = node('Solar haze %d'%i,'MixRGB',-360+190*i,580,factor.outputs[0],col,
                   (*colour,1.),blend_type='ADD').outputs[0]

    # Broad silver edge of sky reflected in the laminate as the ice clears.
    polar = node('North light','VectorMath',-890,-340,ray,
                 Vector((-.31,.72,.61)).normalized(),operation='DOT_PRODUCT').outputs[1]
    soft = node('Cold arc','MapRange',-660,-340,polar,.83,1.,0.,1.,
                interpolation_type='SMOOTHSTEP').outputs[0]
    col = node('High blue','MixRGB',20,580,soft,col,(.037,.18,.36,1.),
               blend_type='ADD').outputs[0]
    # The grazing sky near the Atlantic rim is much lighter than the
    # polarised vault. The far light catches this in the last bar.
    for i,(title,direction,p,colour) in enumerate((
            ('South',(.166,-.557,.829),56.,(.368,.601,.887)),
            ('NE',( .81,.57,.060),47.,(.19,.285,.46)))):
        q = node(title+' sky','VectorMath',-890,-620-i*245,ray,
                 Vector(direction).normalized(),operation='DOT_PRODUCT').outputs[1]
        f = node(title+' rise','Math',-700,-620-i*245,q,0.,operation='MAXIMUM').outputs[0]
        gain = node(title+' fall','Math',-500,-620-i*245,f,p,operation='POWER').outputs[0]
        col = node(title+' light','MixRGB',210+195*i,580,gain,col,
                   (*colour,1.),blend_type='ADD').outputs[0]
    env = node('Daylight','Background',640,580,col,.52)
    node('Air','OutputWorld',850,580,env.outputs[0])


def _edge(lamp):
    # Cycles supplies UV on an AREA light. Feather the whole ellipse away,
    # then break up its long edge so it gives a raking reflection on enamel.
    lamp.use_nodes = True
    t = lamp.node_tree
    t.nodes.clear()
    node = _nodes(t)
    uv = node('Ice coordinates','TexCoord',-1380,300).outputs['UV']
    pos = node('Centre','VectorMath',-1160,300,uv,(.5,.5,0.),operation='SUBTRACT').outputs[0]
    q = node('Radius','VectorMath',-950,300,pos,operation='LENGTH').outputs[1]
    edge = node('Penumbra','MapRange',-720,300,q,.035,.49,1.,0.,
                interpolation_type='SMOOTHSTEP').outputs[0]
    w = node('Aspect','VectorMath',-940,10,pos,(1.,.51,1.),operation='MULTIPLY').outputs[0]
    structure = node('Cloud','TexNoise',-725,10,w,None,6.,3.,.54).outputs[0]
    mix = node('Tears','MapRange',-500,0,structure,.25,.69,.10,1.5,
               interpolation_type='SMOOTHSTEP').outputs[0]
    amount = node('Light through ice','Math',-260,200,edge,mix,operation='MULTIPLY').outputs[0]
    em = node('Return','Emission',-50,200,amount,1.)
    node('Out','OutputLight',200,200,em.outputs[0])


def _area(sc,name,aim,offset,size,kelvin,filter_rgb,energy,station=None):
    lamp = bpy.data.lights.new('LOOK_'+name,'AREA')
    ob = bpy.data.objects.new(lamp.name,lamp)
    sc.collection.objects.link(ob)
    pos = Vector(aim)+Vector(offset)
    ob.rotation_euler = (-Vector(offset)).to_track_quat('-Z','Y').to_euler()
    if station is None:
        ob.location = pos
    else:
        ob.parent = base.air()
        ob.location = base.encounter(station,pos)
    lamp.shape = 'ELLIPSE'
    lamp.size,lamp.size_y = size
    lamp.energy = energy
    _colour(lamp,kelvin,filter_rgb)
    lamp.volume_factor = 0.
    lamp.cycles.max_bounces = 1
    return lamp


def _ice(sc):
    # Integrate the diffuse light from a broad, open bank to starboard.
    # This returns a little sky colour to the red and keeps the fin legible.
    skyfill = _area(sc,'White bank',(0.,24.,-2.),(-54.,-20.,13.),
                    (73.,25.),8500,(.945,1.,.916),ICE_RETURN)
    skyfill.specular_factor = .17
    # Two silver edges east of the aircraft. Fixed to the passing shelf.
    for name,sid,station,offset,size,kelvin,filter_rgb,power in (
            ('Crown','S1',56,(116.,-52.,137.),(482.,48.),5600,(.95,1.,.976),CROWN),
            ('High lip','S2',151,(423.,-249.,122.),(450.,84.),5100,(.959,1.,.97),LIP)):
        lamp = _area(sc,name,base.SUBJECT[sid],offset,size,kelvin,filter_rgb,power,station)
        lamp.diffuse_factor = 0.
        _edge(lamp)
    # Broad reflections of ice below the starboard beam. The second one
    # walks from tip to stripe and falls away under the last cloud in S3.
    # Scale patch, distance and flux together to set the crossing time.
    for name,station,k,kelvin in (('Low ice N',56,7.3,7930),
                                  ('Low ice S',238,9.2,8290)):
        lamp = _area(sc,name,(0.,18.,-2.),(-72.*k,-41.*k,-55.*k),
                     (196.*k,97.*k),kelvin,(.824,1.,.91),ATLANTIC*k*k,station)
        lamp.diffuse_factor = 0.
        bpy.data.objects[lamp.name].visible_diffuse = False
        _edge(lamp)


# These six packages return integrated scattered light. One calibration per
# medium across all its slices, to avoid seams or flicker in the moving ice.
DYES = dict(SEA=(.937,1.064,1.145), BANK=(1.07,1.049,1.055),
            SHELF=(.944,1.01,1.076), DUST=(1.42,1.06,.775), LIFE=(.95,1.04,1.1))
# Fallbacks for physical lamp objects.
KELVIN = dict(DUST=4550,SEA=9500,BANK=8200,SHELF=8000,BREAK=7750,LIFE=8150)
PRACTICALS = ('beacon','landing','nav','reheat','strobe','lamp','lightbulb')


def _setting(pkg,role,kind):
    rng = random.Random('376.'+pkg+'.'+role)
    nominal = dict(SUN=5900,AREA=8500,POINT=3000,SPOT=3200).get(kind,5600)
    temp = KELVIN.get(pkg,nominal)
    for key,k in (('filament',3000),('meter',2400),('tube',4200),('sodium',2050)):
        if key in role.lower():
            temp = k
            break
    return temp+rng.uniform(-300.,300.), rng.uniform(.68,1.32)


def _scatter(t,trim,medium):
    """Vary only the integrated return from the ice and the marine layer."""
    n = _nodes(t)
    x,y = trim.location
    a,b,c,_ = trim.inputs[2].default_value
    if medium == 'SEA':
        # The suspended particles above the water are brighter along the
        # solar bearing. The shorter path looking down loses that warm veil.
        bearing = Vector((*base.SUN_VECTOR.xy,0.)).normalized()
        inc = n('LOOK_In','NewGeometry',x-970,y+640).outputs['Incoming']
        east = n('LOOK_East','VectorMath',x-790,y+710,inc,-bearing,
                 operation='DOT_PRODUCT').outputs[1]
        mu = n('LOOK_Offset','MapRange',x-610,y+725,east,.75,1.,0.,1.,
               interpolation_type='SMOOTHSTEP').outputs[0]
        strength = n('LOOK_Forward','Math',x-410,y+725,mu,2.75,operation='POWER').outputs[0]
        low = n('LOOK_Eastern light','MixRGB',x-190,y+725,strength,(a,b,c,1.),
                (.542,.508,.492,1.)).outputs[0]
        down = n('LOOK_Inclination','SeparateXYZ',x-640,y+350,inc).outputs[2]
        near = n('LOOK_Slant path','MapRange',x-450,y+350,down,.27,.58,0.,1.,
                 interpolation_type='SMOOTHSTEP').outputs[0]
        colour = n('LOOK_Air scatter','MixRGB',x+20,y+485,near,low,
                   (.871,.68,.433,1.)).outputs[0]
    elif medium in ('BANK','SHELF') and trim.inputs[1].is_linked:
        # Light the exposed ridges more warmly than their own skylit lee.
        # Use the builders' solved illumination including self-shadows.
        value = trim.inputs[1].links[0].from_socket
        lo,hi = (.12,.424) if medium == 'BANK' else (.23,.658)
        sun = n('LOOK_Ice','MapRange',x-450,y+340,value,lo,hi,0.,1.,
                interpolation_type='SMOOTHSTEP').outputs[0]
        colour = n('LOOK_Front','MixRGB',x-235,y+340,sun,(a*.88,b*.926,c,1.),
                   (a*1.58,b*1.48,c*1.299,1.)).outputs[0]
    else:
        return
    t.links.new(colour,trim.inputs[2])


def _cast(t,em,socket,gain,dye,medium):
    # Scale the radiance, leaving opacity, shadow transmission, the material
    # strength control and its keys intact. Re-use our trim on a later pass.
    colour = em.inputs[socket]
    mult = colour.links[0].from_node if colour.is_linked else None
    if mult is None or not mult.name.startswith('LOOK_Radiance.'):
        mult = t.nodes.new('ShaderNodeMixRGB')
        mult.name = 'LOOK_Radiance.' + em.name[:40]
        mult.label = 'LOOK · scatter'
        mult.blend_type = 'MULTIPLY'
        mult.inputs[0].default_value = 1.
        mult.location = (em.location.x-180,em.location.y+170)
        if colour.is_linked:
            t.links.new(colour.links[0].from_socket,mult.inputs[1])
        else:
            mult.inputs[1].default_value = colour.default_value
        t.links.new(mult.outputs[0],colour)
    mult.inputs[2].default_value = (*(gain*k for k in dye),1.)
    if not mult.inputs[2].is_linked:
        _scatter(t,mult,medium)


def _balance(sc):
    # The practical inventory for C is empty. Allow new lamps at assembly,
    # always keeping the aircraft navigation and landing lights switched off.
    sources = {}
    for ob in sc.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name:
            continue
        pkg, role = ob.name.split('_LAMP_',1)
        lamp = ob.data
        temp, mul = _setting(pkg,role,lamp.type)
        if 'LOOK_nominal' not in lamp:
            lamp['LOOK_nominal'] = lamp.energy
        if pkg in base.PLANE_BOX:
            mul = 0.
        lamp.energy = lamp['LOOK_nominal']*mul
        _colour(lamp,temp,(1.,1.,1.))
        k = lamp.temperature_color
        sources[pkg,role] = (mul,tuple(c/max(k) for c in k))

    for m in bpy.data.materials:
        if '_EMIT_' not in m.name or not m.use_nodes:
            continue
        pkg, role = m.name.split('_EMIT_',1)
        tint = (1.,1.,1.)
        medium = None
        if (pkg,role) in sources:
            gain, tint = sources[pkg,role]
        elif pkg in SCATTER:
            medium = pkg
            m.cycles.emission_sampling = 'NONE'
            gain, tint = SCATTER[pkg], DYES.get(pkg,tint)
        elif pkg in base.PLANE_BOX:
            # Reflective optics may have a second return without a lamp.
            if not any(s in role.lower() for s in PRACTICALS):
                continue
            gain = 0.
        else:
            temp, gain = _setting(pkg,role,'EMISSION')
            # Emitting surface with no companion object. Use the same
            # blackbody conversion as a physical lamp, respecting its dye.
            ref = bpy.data.lights.new('LOOK_Temperature','POINT')
            try:
                ref.use_temperature = True
                ref.temperature = temp
                k = ref.temperature_color
                tint = tuple(c/max(k) for c in k)
            finally:
                bpy.data.lights.remove(ref)
        for n in list(m.node_tree.nodes):
            if n.type == 'EMISSION':
                _cast(m.node_tree,n,'Color',gain,tint,medium)
            if n.type == 'BSDF_PRINCIPLED':
                power = n.inputs['Emission Strength']
                if power.is_linked or power.default_value:
                    _cast(m.node_tree,n,'Emission Color',gain,tint,medium)


def _shoulder(sc,knee=1.10,width=1.55):
    # The lens has already bloomed the strongest reflections. Leave grain
    # downstream of the dye shoulder, and preserve the ratios between RGB.
    t = sc.node_tree
    target = t.nodes['FILM_lens_grain'].inputs[1]
    src = target.links[0].from_socket
    x,y = t.nodes['FILM_lens_vignette'].location
    def make(tag,kind,u,v,vals,**kw):
        n = t.nodes.new('CompositorNode'+kind)
        n.name = n.label = 'FILM_lens_stock_'+tag
        n.location = (x+u, y+v)
        for k,value in kw.items():
            setattr(n,k,value)
        for i,value in enumerate(vals):
            if hasattr(value,'node'): t.links.new(value,n.inputs[i])
            else: n.inputs[i].default_value=value
        return n.outputs[0]
    lum = make('Silver','RGBToBW',165,360,[src])
    delta = make('Knee','Math',350,360,[lum,knee],operation='SUBTRACT')
    pos = make('Excess','Math',520,360,[delta,0.],operation='MAXIMUM')
    div = make('Density','Math',710,360,[pos,width],operation='ADD')
    a = make('Compress','Math',880,360,[pos,div],operation='DIVIDE')
    b = make('Weight','Math',1050,360,[pos,lum],operation='DIVIDE')
    d = make('Screen','Math',1220,360,[a,b],operation='MULTIPLY')
    gain = make('Transmittance','Math',1390,360,[1.,d],operation='SUBTRACT')
    col = make('Shoulder','MixRGB',1560,360,[1.,src,gain],blend_type='MULTIPLY')
    t.links.new(col,target)


def _stock(sc):
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.exposure = EXPOSURE
    filmlook.grade(sc,saturation=.929,look='AgX - Medium High Contrast')
    t = sc.node_tree
    output = next(n for n in t.nodes if n.type == 'COMPOSITE')
    film = t.nodes.new('CompositorNodeColorBalance')
    film.name = 'LOOK_Stock'
    film.correction_method = 'OFFSET_POWER_SLOPE'
    film.offset = (.0038,.0043,.0066)
    film.power = (1.206,1.196,1.18)
    film.slope = (1.202,1.156,1.101)
    film.location = (output.location.x,-120)
    output.location.x += 450
    t.links.new(output.inputs[0].links[0].from_socket,film.inputs['Image'])
    t.links.new(film.outputs[0],output.inputs[0])
    filmlook.lens(sc,grain=.028,grain_size=1.47,chroma=.31,halation=.235,
                  softness=0.,chromatic=.003,distortion=-.0045,vignette=.39)
    glare = sc.node_tree.nodes['FILM_lens_halation']
    glare.inputs['Threshold'].default_value = .76
    glare.inputs['Tint'].default_value = (1.,.5,.28,1.)
    glare.inputs['Size'].default_value = .48
    _shoulder(sc)
    sc.render.compositor_device = 'CPU'


def apply():
    sc = bpy.context.scene
    if not bpy.data.objects.get('LOOK_Partial'):
        _day(sc)
        _ice(sc)
    _balance(sc)
    filmlook.motion_blur(sc,shutter=.5)
    c = sc.cycles
    # Keep the shot's time limit and sample cap, use the kit's path defaults.
    c.use_light_tree = True
    c.caustics_reflective = c.caustics_refractive = False
    c.max_bounces,c.diffuse_bounces,c.glossy_bounces,c.transmission_bounces = 6,2,3,4
    c.transparent_max_bounces = 32
    c.sample_clamp_direct,c.sample_clamp_indirect = 13.,2.5
    c.use_adaptive_sampling = True
    c.adaptive_threshold = .027
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    c.denoising_use_gpu = True
    if not sc.use_nodes or not sc.node_tree.nodes.get('LOOK_Stock'):
        _stock(sc)
