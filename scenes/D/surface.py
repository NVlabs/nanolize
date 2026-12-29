"""Flight 376 • a maintained flight deck, a much used worksheet.
All spatial work is either in dial millimetres, on the paper UVs or on
existing rest coordinates. Preserve the builders' light and pressure keys.
"""
import re
from collections import defaultdict
import bpy
import numpy as np


def _source(plug):
    if plug.is_linked:
        return plug.links[0].from_socket
    v = plug.default_value
    return v if isinstance(v, (int, float)) else tuple(v)


class _Layer:
    """Wire the finish over, and keep, the original surface."""
    def __init__(self, mat):
        self.tree = mat.node_tree
        self.p = self.find('BSDF_PRINCIPLED')
        self.x = min([n.location.x for n in self.tree.nodes] + [0])
        self.y = min([n.location.y for n in self.tree.nodes] + [0])-570
        self.count = 0

    def animated_finish(self):
        """A keyed upstream pigment or pressure signal still feeds the finish.
        Leave any keys directly on the BSDF or mix sockets in control.
        """
        anim = self.tree.animation_data
        if not anim:
            return False
        if anim.nla_tracks:
            return True
        curves = list(anim.drivers)
        if anim.action:
            curves.extend(anim.action.fcurves)
        guarded = tuple(n.path_from_id()+'.inputs[' for n in self.tree.nodes
                        if n.type.startswith('BSDF_') or n.type == 'MIX_SHADER')
        return any(fc.data_path.startswith(guarded) for fc in curves)

    def find(self, kind, pattern=None):
        return next((n for n in self.tree.nodes if n.type == kind and
                     (not pattern or re.search(pattern, n.name+' '+n.label, re.I))), None)

    def add(self, kind, title):
        node = self.tree.nodes.new('ShaderNode'+kind)
        node.name = node.label = 'SF • '+title
        node.location = self.x + 231*(self.count%6), self.y - 370*(self.count//6)
        self.count += 1
        return node

    def set(self, plug, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, plug)
        else:
            plug.default_value = value

    def calc(self, op, a, b, c=None, label='Variation', limit=False):
        n = self.add('Math', label)
        n.operation = op
        n.use_clamp = limit
        self.set(n.inputs[0], a)
        self.set(n.inputs[1], b)
        if c is not None:
            self.set(n.inputs[2], c)
        return n.outputs[0]

    def affine(self, value, gain, offset, label, limit=False):
        return self.calc('MULTIPLY_ADD', value, gain, offset, label, limit)

    def mix(self, mode, a, b, amount, label):
        n = self.add('MixRGB', label)
        n.blend_type = mode
        for i,v in enumerate((amount,a,b)):
            self.set(n.inputs[i], v)
        return n.outputs[0]

    def multiply(self, socket, factor, label):
        if isinstance(factor, (float,int)):
            factor = (factor, factor, factor, 1.)
        self.set(socket, self.mix('MULTIPLY',_source(socket),factor,1.,label))

    def roughen(self, variation, gain, offset, label):
        inp = self.p.inputs['Roughness']
        delta = self.affine(variation, gain, offset, label)
        self.set(inp, self.calc('ADD', _source(inp), delta, label='Surface roughness', limit=True))

    def image(self, image, co, label):
        n = self.add('TexImage',label)
        n.image = image
        n.extension = 'EXTEND'
        self.set(n.inputs[0], co)
        split = self.add('SeparateColor','Deposits • polish • wear')
        self.set(split.inputs[0], n.outputs[0])
        return split.outputs[:3]

    def scale(self, co, scale, add=(0.,0.,0.)):
        n = self.add('VectorMath','Physical scale')
        n.operation = 'MULTIPLY_ADD'
        self.set(n.inputs[0],co)
        self.set(n.inputs[1],scale)
        self.set(n.inputs[2],add)
        return n.outputs[0]

    def noise(self, co, scale, label, detail=2.):
        n = self.add('TexNoise',label)
        self.set(n.inputs['Vector'],co)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        return n.outputs['Fac']


def _pack(name, *layers):
    """Byte data, no display transform. One fetch per surface."""
    h,w = layers[0].shape
    a = np.ones((h,w,4),dtype='f')
    for i, layer in enumerate(layers):
        a[:,:,i] = np.clip(layer,0.,1.)
    im = bpy.data.images.new('SF_'+name, width=w, height=h, alpha=False, is_data=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(a.ravel())
    im.update()
    im.pack()
    return im


def _soft(x):
    x = np.clip(x,0.,1.)
    return x*x*(3.-2.*x)


def _field(rng, dims, sx, sy=None):
    """Smoothly interpolated density field, cell size in texels."""
    h,w = dims
    def bounds(n, k):
        x = np.arange(n,dtype='f')/k
        i = x.astype('i')
        return i, _soft(x-i.astype('f'))
    x,u = bounds(w,sx)
    y,v = bounds(h,sy or sx)
    g = rng.standard_normal((y[-1]+2,x[-1]+2),dtype='f')
    b = g[:,x]*(1-u)+g[:,x+1]*u
    return b[y]*(1-v[:,None])+b[y+1]*v[:,None]


def _thumb(x,y):
    """One partial impression, slanting onto the knob side of the bezel.
    Pick a single 15 mm pad from a 93 mm CC0 sheet. Below is in mm.
    """
    import assets
    path = assets.path('acg_fingerprints009','opacity')
    im = next((i for i in bpy.data.images if i.filepath == path and
               i.colorspace_settings.name == 'Non-Color'),None)
    owned = im is None
    if owned:
        im = bpy.data.images.load(path,check_existing=False)
        im.colorspace_settings.name = 'Non-Color'
    try:
        w,h = im.size
        data = np.empty(w*h*4,dtype='f')
        im.pixels.foreach_get(data)
        stamp = data.reshape(h,w,4)[:,:,0]
        u = .854*x+.52*y
        v = -.52*x+.854*y
        col = ((.158+u/93)*w).astype('i').clip(0,w-1)
        row = ((.903+v/93)*h).astype('i').clip(0,h-1)
        return stamp[row,col]*_soft(1.4-(u/8.3)**2-(v/6.2)**2)
    finally:
        if owned and not im.users:
            bpy.data.images.remove(im)


def _gauge_plate():
    """One continuous pass of a cloth across the glass, lip and screw seats.
    R scatter and contact oil, G sheltered material, B local loss of paint.
    A scalar map cannot deflect the reflected image of the moving fingers.
    """
    rng = np.random.default_rng(376219)
    px = 22
    n = 110*px
    u = (np.arange(n,dtype='f')+.5)/px-55.
    x,y = u[None,:],u[:,None]
    shape = n,n
    r = np.hypot(x,y)
    fine = rng.standard_normal(shape,dtype='f')
    tooth = _field(rng,shape,3)
    cloth = _field(rng,shape,77)
    trace = _field(rng,shape,14)
    d = r+.014*tooth+.038*trace
    # The inside of the shoulder has a protected, slightly milky band
    # broken by the weave of the wiping cloth. Most of it is at the toe.
    rim = _soft((d-40.4)/4.5)
    downward = np.clip(.56-y/91,.08,1.)
    mottled = np.clip(.44+.17*cloth+.23*trace+.18*tooth,0.,1.)
    film = (.32*rim*downward*mottled
            +.165*_soft((d-43.2)/1.3)*mottled
            +.004*np.maximum(0.,fine-1.))
    # Two glancing ends of the same stroke, fading to clear glass. Threads
    # follow eccentric arcs. A few specks catch the light beyond the arc.
    length = np.exp(-((y+12.)/17.)**2)*_soft((-x-12.)/20.)
    a = np.hypot(x-12.7,y-7.2)+.013*trace
    mask = length*np.clip(mottled+.13,0.,1.)
    ids = (x < -16.) & (abs(y+12.)<31.)
    local = a[ids]
    lines = np.zeros_like(local)
    for i in range(41):
        width = rng.uniform(.021,.082) if i%5 else rng.uniform(.13,.244)
        offset = rng.normal(52.41,1.74)
        lines += rng.uniform(.04,.24)*np.maximum(0.,1.-((local-offset)/width)**2)
    film[ids] += .55*lines*mask[ids]
    film += (.31+.49*rim)*np.clip((fine+.56*tooth-3.67)*1.47,0.,1.) * (.32+downward)
    # The thumb clearing the celadon adjuster just grazes the rim.
    right = np.s_[int(px*11):int(px*34),int(px*78):int(px*101)]
    try:
        print_ = _thumb(x[:,right[1]]-39.5,y[right[0],:]+32.33)
        film[right] += (.76+.13*cloth[right])*print_*_soft((r[right]-43.4)/2.6)
    except Exception as e:
        print('SURF thumb contact omitted',repr(e))
    # Oil darkening immediately below the folded-over ring, on the case
    # side only. Leave plenty of the grey-green coat untouched.
    relief = np.clip(.55+.15*trace+.25*cloth+.12*tooth,.12,1.05)
    seat = np.zeros_like(r)
    for xx,yy,radius in ((-49,-21,2.58),(-49,21,2.51),(-20,-49,2.62),
                         (20,-49,2.51),(49,21,2.52),(49,-21,2.51),
                         (-47.5,-47.5,4.17),(47.5,-47.5,3.99),
                         (-47.5,47.5,4.08),(47.5,47.5,3.97)):
        box = np.s_[max(0,int((yy+48)*px)):int((yy+62)*px),
                    max(0,int((xx+48)*px)):int((xx+62)*px)]
        z = np.hypot(x[:,box[1]]-xx,y[box[0],:]-yy)-radius
        seat[box] += (.55*np.exp(-abs(z-.1)*1.2)+.28*np.exp(-(z/2.7)**2))
    edge = np.minimum(52.45-np.maximum(abs(x),abs(y)),
                      .707*(86.8-abs(x)-abs(y))-.72)
    trap = seat + .69*np.exp(-abs(d-46.78)*1.07)
    trap += np.clip(.31-.33*edge,0.,.39)
    oil = _soft((20.-np.hypot(x-44.,y+37.))/11.)
    trap = .85*trap*relief + .25*oil*mottled
    # Below the central wipe, residue survives in the shelter of the
    # lower rim. Use the green channel inside the glass too, well away
    # from the case metal. Only the spread of the reflection changes.
    toe = _soft((d-26.)/13.)*_soft((-y-20.)/17.5)*_soft((45.9-d)/1.45)
    trap += toe*(.92+.10*mottled)
    # Small broken patches on the thin paint line. The primer remains
    # visible in the transition between the exposed metal and the enamel.
    bare = _soft((.48-edge+.105*trace+.033*tooth)/.5)
    bare += .53*np.exp(-abs(d-46.94)*4.3)
    wear = _soft((.38*cloth+.31*trace+.29*tooth+.10*fine-.42)/.6)
    bare *= wear*(.28+.64*downward)*_soft(1.+edge/.43)
    return _pack('90 mm glass and case',film,trap,bare)


def _dial_maps(s, cache):
    import base
    if 'datum' not in cache:
        # Match a common local frame even if a retainer has its own axis.
        datum = next((o for o in bpy.context.scene.objects if o.type == 'EMPTY'
                      and o.name.startswith('MACH_') and not o.parent and
                      (o.location-base.MACH).length < .0005),None)
        cache['datum'] = datum
    if cache['datum'] is None:
        return None
    if 'plate' not in cache:
        cache['plate'] = _gauge_plate()
    tc = s.add('TexCoord','Machmeter datum')
    tc.object = cache['datum']
    uv = s.scale(tc.outputs['Object'], (1/.110,1/.110,1.),(.5,.5,0.))
    return s.image(cache['plate'],uv,'90 mm crystal • 108 mm bezel')


def _optic(s,cache):
    # Keep the existing single reflection, absorption, dust and normal.
    reflected = s.find('BSDF_GLOSSY') or s.find('BSDF_ANISOTROPIC')
    dirt = s.find('BSDF_DIFFUSE')
    mix = s.find('MIX_SHADER','refl')
    if not (reflected and dirt and mix):
        return
    maps = _dial_maps(s,cache)
    if not maps:
        return
    haze = maps[0]
    if s.find('TEX_IMAGE','skin oil|thumb|finger'):
        # Later panes already carry prints at the adjuster.
        haze = s.calc('MULTIPLY',haze,.47,label='Keep existing oil film')
    sc = s.affine(haze,.145,0.,'Residual bloom')
    color = dirt.inputs['Color']
    s.set(color,s.mix('ADD',_source(color),(.83,.874,.84,1.),sc,'Scatter at the shoulder'))
    rough = reflected.inputs['Roughness']
    floor = s.affine(_source(rough),.67,0.,'Clear centre')
    floor = s.calc('MAXIMUM',floor,.013,label='Polished finish')
    film = s.affine(maps[1],.017,floor,'Soft return near lower seal')
    s.set(rough,s.affine(haze,.21,film,'Dried arcs',True))
    fraction = mix.inputs[0]
    # The builder also supplies a more highly polished pane. Retain
    # the existing modulation and avoid compounding its clean reflectance.
    gain = max(1.,min(1.106,.116/max(.001,fraction.default_value)))
    scatter = s.affine(haze,-.52,gain,'Wiped fraction')
    s.set(fraction,s.calc('MULTIPLY',_source(fraction),scatter,label='Reflected energy',limit=True))
    s.multiply(reflected.inputs['Color'],(.993,.997,1.,1.),'Cool return')
    return 'instrument cover glass'


def _case(s,cache):
    maps = _dial_maps(s,cache)
    if not maps:
        return
    film,grime,wear = maps
    p = s.p.inputs
    c = p['Base Color']
    stain = s.mix('MULTIPLY',_source(c),(.334,.267,.192,1.),grime,'Under the flange')
    s.set(c,s.mix('MIX',stain,(.52,.5,.406,1.),wear,'Worn through to primer'))
    s.set(p['Metallic'],s.affine(wear,.55,_source(p['Metallic']),'Rubbed metal',True))
    clean = s.affine(grime,.185,_source(p['Roughness']),'Dust in corners')
    clean = s.affine(wear,-.18,clean,'Exposed alloy')
    s.set(p['Roughness'],s.affine(film,-.09,clean,'Thumb grease',True))
    return 'gauge enamel'


def _dial(s):
    # A shadow under the projecting counter hood and a falloff at the
    # light guide. Use the shell's local axes, independent of the camera.
    co = s.add('TexCoord','Gauge plate').outputs['Object']
    xy = s.scale(co,(1000.,1000.,0.),(20.,-7.63,0.))
    ab = s.add('VectorMath','Counter mouth')
    ab.operation = 'ABSOLUTE'
    s.set(ab.inputs[0],xy)
    pos = s.scale(ab.outputs[0],(1.,1.,0.),(-12.73,-5.39,0.))
    clip = s.add('VectorMath','Rounded corners')
    clip.operation = 'MAXIMUM'
    s.set(clip.inputs[0],pos)
    s.set(clip.inputs[1],(0.,0.,0.))
    dist = s.add('VectorMath','Distance to ferrule')
    dist.operation = 'LENGTH'
    s.set(dist.inputs[0],clip.outputs[0])
    hood = s.affine(dist.outputs['Value'],.28,.02,'Projected lip',True)
    hood = s.affine(hood,.41,.59,'Penumbra')
    fall = s.add('VectorMath','Edge of dial')
    fall.operation = 'LENGTH'
    s.set(fall.inputs[0],s.scale(co,(1000.,1000.,0.)))
    inset = s.affine(fall.outputs['Value'],-.062,3.21,'Inside the return',True)
    value = s.calc('MULTIPLY',hood,inset,label='Depth of dial')
    for k in ('Base Color','Emission Color'):
        s.multiply(s.p.inputs[k],value,'Shielded lacquer')
    return 'dial stock'


def _print(s):
    # The fine grains of the luminous paint have a duller binder
    # between them. Increase local contrast of the existing pigments.
    tex = s.find('TEX_NOISE','pigment')
    if not tex:
        return
    factor = s.affine(tex.outputs['Fac'],.297,.8515,'Silkscreen tooth')
    for name in ('Base Color','Emission Color'):
        s.multiply(s.p.inputs[name],factor,'Luminous paint')
    return 'silkscreen'


def _chart(s):
    chart = s.find('TEX_IMAGE','chart')
    ink = s.find('MIX_RGB','ink density')
    if not (chart and ink and ink.inputs[2].is_linked):
        return
    # Change the contrast of the silver image before the ground glass.
    # The clear base, keyed film advance and lamp power stay the same.
    a = s.add('Gamma','Density of microfilm')
    a.inputs[1].default_value = 1.46
    s.set(a.inputs[0],_source(ink.inputs[2]))
    s.set(ink.inputs[2],a.outputs[0])
    return 'projected chart'


def _bond():
    """Lengths in sheet mm. The stock was rolled in the long direction.
    R formation, G faint carbon offset, B low ridges in the surface.
    This travels with the curling corner, independent of the printed plate.
    """
    rng = np.random.default_rng(1049376)
    px = 12
    w,h = 210*px,148*px
    shape = h,w
    x = ((np.arange(w,dtype='f')+.5)/px-105.)[None,:]
    y = ((np.arange(h,dtype='f')+.5)/px-74.)[:,None]
    fine = _field(rng,shape,4.2,1.7)
    clump = _field(rng,shape,9,6)
    sheet = _field(rng,shape,47,24)
    flow = _field(rng,shape,84,69)
    fibre = .5+.081*fine+.052*clump+.038*sheet+.037*flow
    # Carbon grazes the edges of the copy under pressure. Keep the central
    # rectangle free of grime. The crest of the fold catches the most.
    margin = np.minimum(105.-abs(x),74.-abs(y))
    dragged = np.exp(-margin/2.6)*np.clip(.46-.17*flow+.14*sheet,0.,1.)
    dragged += .54*np.exp(-((x+30.-.022*y+.11*sheet)/.67)**2)*_soft((-y+33.)/98.)
    dragged += .265*np.exp(-((x+75.)/17.)**2-((y-51.)/10.)**2)
    transfer = _soft(.5+.16*sheet+.27*fine+.32*clump)*dragged
    # Shallow flutes pressed into the sheet across the grain, including
    # the flat patch under the lead. Normals only. No lifted paper geometry.
    base = .49+.069*sheet+.058*flow+.035*clump
    for x0,y0,run,width,slope,gain in (
            (-11.,-10.,19.,1.41,-.13,.23),(17.,26.,28.,1.01,-.21,.17),
            (-12.,-7.,17.,.78,-.142,-.131),(-47.,4.,36.,1.5,.28,.26),
            (-66.,-32.,27.,.55,.19,-.23),(51.,-43.,25.,1.72,-.23,.25),
            (-17.,47.,14.,.39,.42,.24),(5.,-20.,16.,.51,.15,-.15)):
        dist = y-y0-(x-x0)*slope+.17*flow
        base += gain*np.exp(-(dist/width)**2-((x-x0)/run)**2)
    return _pack('Rolled bond',fibre,transfer,base)


def _sheet(s,cache):
    p = s.p.inputs
    pulp = s.find('TEX_IMAGE','pulp|tooth')
    bs = s.find('BSDF_TRANSLUCENT')
    bump = s.find('BUMP','paper texture')
    if not pulp or not bs or not bump:
        return
    if 'leaf' not in cache:
        cache['leaf'] = _bond()
    formation,carbon,ridge = s.image(cache['leaf'],s.add('TexCoord','Sheet stock').outputs['UV'],
                                    '210 × 148 mm • unprinted stock')
    # Use the builder's photograph of actual paper in register with its
    # relief map. Pull more of the short fibres through the sizing.
    sizing = s.find('MATH','LOG_Sizing')
    delta = .105 if sizing and sizing.inputs[1].default_value>.41 else .179
    tooth = s.affine(pulp.outputs[0],delta,.832-.73*delta,'Cellulose')
    tone = s.affine(formation,.295,tooth,'Fibre density')
    c = s.mix('MULTIPLY',_source(p['Base Color']),tone,1.,'Waterleaf')
    c = s.mix('MULTIPLY',c,(.59,.65,.81,1.),carbon,'Offset from the copy')
    # Very slight darkening and graphite sheen on the downstrokes.
    press = s.find('MIX_RGB','carbon')
    if press and press.inputs[0].is_linked:
        mask = _source(press.inputs[0])
        c = s.mix('MULTIPLY',c,(.746,.797,.851,1.),mask,'Burnished graphite')
    s.set(p['Base Color'],c)
    s.set(bs.inputs['Color'],c)
    height = bump.inputs['Height']
    s.set(height,s.affine(ridge,2.19,_source(height),'Stock undulation'))
    if not bump.inputs['Distance'].is_linked:
        bump.inputs['Distance'].default_value = min(.000089,1.44*bump.inputs['Distance'].default_value)
    s.roughen(formation,.39,-.206,'Uncoated bond')
    return 'worksheet'


def _skin(s,pack):
    # Preserve the pressure and refill in the source. Skin on the dorsal
    # side is cool, but there's still warm light scattered out of the pads.
    p = s.p.inputs
    if not p['Base Color'].is_linked:
        return
    engineer = pack == 'PENCIL'
    tint = (1.103,1.035,.875,1.) if engineer else (.904,.876,.862,1.)
    s.multiply(p['Base Color'],tint,'Capillary colour')
    rough = p['Roughness']
    if rough.is_linked:
        s.set(rough,s.affine(_source(rough),1.108,-.088 if engineer else -.016,'Fine and creased skin',True))
    if not p['Specular IOR Level'].is_linked:
        p['Specular IOR Level'].default_value = .422 if engineer else .344
    return 'working hands'


def _horn(s):
    p = s.p.inputs
    # Part of the bed is visible through the ridged nail plate. Keep the
    # cold strip in reflection, but avoid the flat grey of a porcelain nail.
    s.multiply(p['Base Color'],(1.104,1.018,.841,1.),'Warm nail bed')
    noise = s.find('TEX_NOISE')
    if noise:
        s.roughen(noise.outputs['Fac'],.071,-.063,'Grain of keratin')
    if not p['Specular IOR Level'].is_linked:
        p['Specular IOR Level'].default_value = .41
    return 'keratin'


def _pencil(s,kind):
    p = s.p.inputs
    tex = s.find('TEX_NOISE')
    if not tex:
        return
    if re.search('cedar|wood',kind):
        fold = s.affine(tex.outputs['Fac'],.48,.734,'End grain')
        s.multiply(p['Base Color'],fold,'Knife cuts')
        return 'cut wood'
    if re.search('lacquer|barrel',kind):
        s.roughen(tex.outputs['Fac'],.19,-.071,'Slight bloom')
        if not p['Coat Roughness'].is_linked:
            s.set(p['Coat Roughness'],s.affine(tex.outputs['Fac'],.31,.076,'Shellac'))
        return 'pencil lacquer'


def _fabric(s,pack,kind):
    """Let all the red suits share a dyed nap. The cut/polish attributes
    and the pigments underneath it stay specific to each person's clothing.
    """
    p = s.p.inputs
    tint = p['Sheen Tint']
    sheen = p['Sheen Weight']
    if sheen.is_linked or tint.is_linked:
        return
    if 'twill' in kind or 'coverall' in kind:
        # A sheen close to white turns the cuffs pink at grazing angles.
        tint.default_value = (.52,.265,.226,1.)
        p['Sheen Roughness'].default_value = .59
        w = sheen.default_value
        if pack == 'REACH':
            s.multiply(p['Base Color'],(.875,.914,.872,1.),'Deep folds')
        amount = min(.325,max(.19,.58*w+.108))
        # Anchor nap to existing pattern pieces, not the moving surface.
        threads = next((n for n in s.tree.nodes if n.type=='ATTRIBUTE' and
                        re.search(r'_(cut|aux)$',n.attribute_name,re.I)),None)
        if threads:
            fleecy = s.noise(threads.outputs['Vector'],.052 if pack=='REACH' else 52.,
                              'Raised nap',1.5)
            s.set(sheen,s.affine(fleecy,amount*1.6,.2*amount,'Scattered light from nap',True))
        else:
            sheen.default_value = amount
        return 'red twill'
    if re.search('linen|pale cotton|shirting',kind):
        tint.default_value = (.95,.79,.623,1.)
        s.multiply(p['Base Color'],(.958,.911,.841,1.),'Unbleached shirt')
        return 'shirt cotton'
    if 'webbing' in kind:
        tint.default_value = (.59,.56,.53,1.)
        sheen.default_value = .164
        s.multiply(p['Base Color'],(.89,.90,.91,1.),'Harness dye')
        return 'harness webbing'


def _enamel(s, pack):
    """Age of the lacquer varies by panel. The common lacquer is warmer
    and slightly dull on ledges, deeper on the panel faces. Let the existing
    chips and wear in each casting show through.
    """
    p = s.p.inputs
    normal = s.add('NewGeometry','Direction of exposed face').outputs['Normal']
    up = s.add('SeparateXYZ','Upper faces')
    s.set(up.inputs[0],normal)
    top = s.affine(up.outputs[2],1.22,-.18,'Dust on upper surfaces',True)
    tint = {
        'PANEL':(.884,.841,.78,1.), 'POWER':(1.036,1.,.932,1.),
        'SHELL':(1.068,1.045,.987,1.), 'FLIGHT':(1.104,1.062,.986,1.),
        'SCOPES':(1.044,1.,.954,1.)}.get(pack,(1.,1.,1.,1.))
    unpainted = not p['Base Color'].is_linked
    finish = s.mix('MIX',tint,(tint[0]*1.027,tint[1]*.993,tint[2]*.941,1.),top,'Warm ledges')
    s.multiply(p['Base Color'],finish,'Baked grey')
    r = p['Roughness']
    if not r.is_linked or unpainted:
        # Some of the stock mounting plates still have only the base
        # sprayed finish, especially below the receiver and on the bridges.
        co = s.add('TexCoord','Casting').outputs['Object']
        cast = s.noise(co,83.,'Sprayed enamel')
        s.multiply(p['Base Color'],s.affine(cast,.435,.783,'Coverage'),'Coating thickness')
        s.roughen(cast,.43,-.212,'Worn paint')
    clean = s.affine(_source(r),1.04,-.022,'Lacquered face',True)
    s.set(r,s.affine(top,.091 if pack != 'SHELL' else .05,clean,'Flatting of exposed enamel',True))
    return 'grey instrument enamel' if pack != 'SHELL' else 'lacquered frames'


def _steel(s, cache):
    """A 62 mm field of fine hairlines on bare screw heads and alloy.
    Keep the anisotropy of each builder's lathe. No additional BSDF.
    """
    import assets
    if 'hairlines' not in cache:
        im = bpy.data.images.load(assets.path('acg_metal035','rough'),check_existing=False)
        im.name = 'SF_Hairlines on alloy'
        im.colorspace_settings.name = 'Non-Color'
        im.pack()
        cache['hairlines'] = im
    v = s.add('TexCoord','Fitting').outputs['Object']
    random = s.add('ObjectInfo','Offset on stock').outputs['Random']
    offset = s.scale(random,(.596,.637,.387),(.018,.14,.12))
    u = s.scale(v,(1/.062,)*3,offset)
    photo = s.add('TexImage','Polishing marks • 62 mm')
    photo.image = cache['hairlines']
    photo.projection = 'BOX'
    photo.projection_blend = .09
    s.set(photo.inputs[0],u)
    s.roughen(photo.outputs[0],1.17,-.326,'Hairline scuffs')
    return 'bare alloy and steel'


def _moulding(s, pack, kind):
    p = s.p.inputs
    # Coherent dark vulcanite and phenolic. Retain existing finger
    # pressure, mould seams, scratches and variation between castings.
    if pack == 'COLUMN':
        strength = p['Specular IOR Level']
        if not strength.is_linked:
            strength.default_value = min(.41,strength.default_value)
        s.multiply(p['Base Color'],(.786,.738,.683,1.),'Black moulding')
    elif pack == 'MACH' or 'jade' in kind:
        # Jade-coloured early plastic becomes warmer where polished.
        s.multiply(p['Base Color'],(1.19,1.061,.89,1.),'Aged cellulose')
        return 'celadon adjusters'
    else:
        s.multiply(p['Base Color'],(1.076,.968,.885,1.),'Brown-black filler')
    r = p['Roughness']
    if not r.is_linked:
        v = s.add('TexCoord','Mould').outputs['Object']
        streak = s.noise(v,143.,'Finger contact')
        s.roughen(streak,.47,-.186,'Rubbed resin')
    else:
        s.set(r,s.affine(_source(r),1.147,-.05,'Buffed resin',True))
    return 'phenolic grips and switches'


def _soft_trim(s,pack,kind):
    p = s.p.inputs
    r = p['Roughness']
    # The brittle vinyl on the chair catches a much broader return
    # than the headset shells. Let the nip of window light articulate it.
    if re.search('bolster|vinyl|leather',kind):
        s.set(r,s.affine(_source(r),1.176,.027,'Stamped grain',True))
        s.multiply(p['Base Color'],(1.024,.997,.918,1.),'Black vinyl')
        return 'seat and headset vinyl'
    if pack == 'LIFE' and 'jacket' in kind:
        s.set(r,s.affine(_source(r),1.134,-.084,'Rubbed jacket',True))
        s.multiply(p['Base Color'],(.89,.92,.908,1.),'Cord stock')
        return 'rubber jacket'
    if pack == 'STATION' and re.search('putty|laminate',kind):
        if not s.find('BUMP'):
            return
        s.multiply(p['Base Color'],(1.015,1.003,.896,1.),'Putty-coloured laminate')
        s.set(r,s.affine(_source(r),1.094,-.052,'Pressure gloss',True))
        return 'desk laminate'


def _general(s,pack,kind,cache):
    if pack in {'CREW','REACH','PENCIL'} and re.search('twill|coverall|linen|pale cotton|shirting|webbing',kind):
        return _fabric(s,pack,kind)
    if pack in {'SHELL','FLIGHT','POWER','PANEL','SCOPES'} and re.search(
            r'\b(enamel|rack|baked|slate|casing|bluegrey|shield|doubler|frame|cast|console|replacement|face)\b',kind):
        if pack != 'POWER' or 'cast' not in kind:
            return _enamel(s,pack)
    if pack in {'PANEL','COLUMN','MACH','FLIGHT','POWER','SCOPES'} and re.search(
            r'bakelite|phenolic|palm buff|grip(inner|outer)|bargloss|stoved gloss|vulcanite|jade|cellulose|polished',kind):
        return _moulding(s,pack,kind)
    if pack in {'MACH','POWER','PANEL','FLIGHT','SCOPES','COLUMN'}:
        metal = s.p.inputs['Metallic']
        if (not metal.is_linked and metal.default_value >= .5 and re.search(
                'steel|nickel|chrome|alloy|retainer|case head|edge|blued|cadmium|cast|bright|plated|metal|rail',kind)):
            return _steel(s,cache)
    if pack in {'CREW','LIFE','STATION'}:
        return _soft_trim(s,pack,kind)


def _finish(s, pack, kind, cache):
    if s.animated_finish():
        return
    if pack == 'MACH' and (re.search('glass|crystal|optic',kind)
                           or (not s.p and s.find('BSDF_TRANSPARENT'))):
        return _optic(s,cache)
    if not s.p:
        return
    if pack == 'LOG' and (re.search('offset|paper|progress|bond',kind)
                          or s.find('TEX_IMAGE','pulp|tooth')):
        return _sheet(s,cache)
    if pack in {'PENCIL','REACH'}:
        if re.search('keratin|nail',kind):
            return _horn(s)
        SSS = s.p.inputs['Subsurface Weight']
        if (re.search('dermis|skin|epidermis|flesh',kind) or
                (not SSS.is_linked and SSS.default_value>.15 and
                 s.find('ATTRIBUTE') and s.find('BUMP') and
                 s.p.inputs['Roughness'].is_linked)):
            return _skin(s,pack)
        if pack == 'PENCIL' and re.search('wood|cedar|lacquer|barrel',kind):
            return _pencil(s,kind)
    if pack == 'MACH':
        if re.match(r'(paint|diecast|enamel)\b',kind):
            return _case(s,cache)
        if re.match(r'emit (lacquer|face|dial)\b',kind):
            return _dial(s)
        if re.match(r'emit (scale|hairline|ink|oldink|legend|blade)\b',kind):
            return _print(s)
    if pack == 'SCOPES' and (re.search('opal|microfilm',kind)
                             or s.find('TEX_IMAGE','chart')):
        return _chart(s)
    if not kind.startswith('emit '):
        return _general(s,pack,kind,cache)


_PACKS = frozenset('AIR LOG MACH REACH PENCIL CREW STATION SHELL FLIGHT POWER '
                   'PANEL SCOPES COLUMN LIFE'.split())


def _identify(mat, objects):
    owner, _, body = mat.name.partition('_')
    owner = owner.upper()
    if owner not in _PACKS:
        # Some replacements use a shared shader without the region prefix.
        # Only specialise a material if the users agree about provenance.
        owners = {o.name.partition('_')[0].upper() for o in objects}
        if not owners <= _PACKS:
            owners = {c.name.upper() for o in objects for c in o.users_collection
                      if c.name.upper() in _PACKS}
        owner = next(iter(owners)) if len(owners)==1 else ''
        body = mat.name
    return owner, re.sub('[_. -]+',' ',body.lower()).strip()


def apply():
    """Improve the materials of the set that is in the scene."""
    users = defaultdict(set)
    for obj in bpy.context.scene.objects:
        if obj.type not in {'MESH','CURVE','FONT','SURFACE','CURVES'}:
            continue
        for slot in obj.material_slots:
            if slot.material:
                users[slot.material].add(obj)
    changed, cache, other = defaultdict(set), {}, []
    for mat, objects in sorted(users.items(),key=lambda pair:pair[0].name):
        if mat.get('SF_376'):
            continue
        try:
            pack, kind = _identify(mat, objects)
            if not mat.use_nodes or not mat.node_tree:
                other.append(mat.name)
                continue
            layer = _Layer(mat)
            group = _finish(layer,pack,kind,cache)
            if group:
                changed[group].update(objects)
                mat['SF_376'] = True
            else:
                other.append(mat.name)
        except Exception as exc:
            print('SURF skipped',mat.name,repr(exc))
            other.append(mat.name)
    for group,names in sorted(changed.items()):
        print('SURF',group,len(names),'objects')
    print('SURF unrecognised or left as supplied',len(other))
    for i in range(0,len(other),12):
        print('SURF kept',', '.join(other[i:i+12]))
